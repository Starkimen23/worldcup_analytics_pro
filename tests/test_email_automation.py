from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes import email as email_routes
from backend.auth import routes as auth_routes
from backend.services import email_queue_service
from backend.services.email_templates import (
    REGISTERED_WELCOME_CAMPAIGN,
    WORLD_CUP_PASS_THANK_YOU_CAMPAIGN,
    render_email,
)
from scripts.backfill_email_campaigns import is_eligible, run_backfill


class FakeClient:
    def __init__(self, *, users=None, queue=None):
        self.tables = {
            "app_users": list(users or []),
            "email_queue": list(queue or []),
            "email_send_logs": [],
            "user_benefits": [],
            "data_catalog": [],
        }

    def table(self, name):
        return FakeQuery(self, name)

    def rpc(self, name, params):
        assert name == "claim_email_queue"
        rows = []
        for row in self.tables["email_queue"]:
            if row.get("status") != "pending" or int(row.get("attempts", 0)) >= 5:
                continue
            if params.get("campaign_filter") and row.get("campaign_key") != params["campaign_filter"]:
                continue
            row["status"] = "processing"
            row["attempts"] = int(row.get("attempts", 0)) + 1
            rows.append(dict(row))
            if len(rows) >= params["batch_size"]:
                break
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=rows))


class FakeQuery:
    def __init__(self, client, table):
        self.client = client
        self.table = table
        self.operation = "select"
        self.filters = []
        self.payload = None
        self.max_rows = None
        self.slice = None

    def select(self, _columns="*"):
        self.operation = "select"
        return self

    def insert(self, payload):
        self.operation = "insert"
        self.payload = dict(payload)
        return self

    def update(self, payload):
        self.operation = "update"
        self.payload = dict(payload)
        return self

    def upsert(self, payload, on_conflict=None):
        self.operation = "upsert"
        self.payload = dict(payload)
        self.on_conflict = on_conflict
        return self

    def eq(self, key, value):
        self.filters.append(("eq", key, value))
        return self

    def lt(self, key, value):
        self.filters.append(("lt", key, value))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, value):
        self.max_rows = value
        return self

    def range(self, start, end):
        self.slice = (start, end + 1)
        return self

    def _matches(self, row):
        for operator, key, value in self.filters:
            if operator == "eq" and row.get(key) != value:
                return False
            if operator == "lt" and not int(row.get(key, 0)) < value:
                return False
        return True

    def execute(self):
        rows = self.client.tables[self.table]
        if self.operation == "select":
            result = [dict(row) for row in rows if self._matches(row)]
            if self.slice:
                result = result[slice(*self.slice)]
            if self.max_rows is not None:
                result = result[: self.max_rows]
            return SimpleNamespace(data=result)
        if self.operation == "insert":
            row = dict(self.payload)
            row.setdefault("id", f"{self.table}-{len(rows) + 1}")
            rows.append(row)
            return SimpleNamespace(data=[dict(row)])
        if self.operation == "update":
            updated = []
            for row in rows:
                if self._matches(row):
                    row.update(self.payload)
                    updated.append(dict(row))
            return SimpleNamespace(data=updated)
        if self.operation == "upsert":
            conflict = getattr(self, "on_conflict", None)
            existing = next((row for row in rows if conflict and row.get(conflict) == self.payload.get(conflict)), None)
            if existing:
                existing.update(self.payload)
                return SimpleNamespace(data=[dict(existing)])
            rows.append(dict(self.payload))
            return SimpleNamespace(data=[dict(self.payload)])
        raise AssertionError(self.operation)


def _user(**overrides):
    row = {
        "id": "11111111-1111-1111-1111-111111111111",
        "email": "fan@example.com",
        "username": "fan",
        "display_name": "Fan",
        "role": "user",
        "marketing_opt_in": True,
        "unsubscribed_at": None,
        "email_unsubscribe_token": "token-1234567890123456",
    }
    row.update(overrides)
    return row


def _queue_row(**overrides):
    row = {
        "id": "queue-1",
        "user_id": _user()["id"],
        "email": "fan@example.com",
        "campaign_key": REGISTERED_WELCOME_CAMPAIGN,
        "template_key": REGISTERED_WELCOME_CAMPAIGN,
        "payload": {},
        "status": "pending",
        "attempts": 0,
    }
    row.update(overrides)
    return row


def test_enqueue_email_is_idempotent() -> None:
    fake = FakeClient(users=[_user()])
    first = email_queue_service.enqueue_email(
        _user()["id"], "Fan@Example.com", REGISTERED_WELCOME_CAMPAIGN,
        REGISTERED_WELCOME_CAMPAIGN, client=fake,
    )
    second = email_queue_service.enqueue_email(
        _user()["id"], "fan@example.com", REGISTERED_WELCOME_CAMPAIGN,
        REGISTERED_WELCOME_CAMPAIGN, client=fake,
    )
    assert first["created"] is True
    assert second["created"] is False
    assert len(fake.tables["email_queue"]) == 1


def test_current_email_templates_do_not_promise_free_benefits() -> None:
    for campaign in (REGISTERED_WELCOME_CAMPAIGN, WORLD_CUP_PASS_THANK_YOU_CAMPAIGN):
        rendered = render_email(
            campaign,
            {"display_name": "Harold", "unsubscribe_token": "test-token"},
            "harold@example.com",
        )
        content = f"{rendered.subject}\n{rendered.text_body}\n{rendered.html_body}".lower()
        assert "primer mes gratis" not in content
        assert "gratis" not in content
        assert "acceso regalado" not in content

    purchase = render_email(
        WORLD_CUP_PASS_THANK_YOU_CAMPAIGN,
        {"display_name": "Harold", "unsubscribe_token": "test-token"},
        "harold@example.com",
    ).text_body
    assert "SportMonks" in purchase
    assert "construir desde México" in purchase
    assert "Esto apenas empieza." in purchase


def test_process_dry_run_does_not_send_or_mutate() -> None:
    fake = FakeClient(users=[_user()], queue=[_queue_row()])
    called = []
    result = email_queue_service.process_pending_emails(
        dry_run=True, client=fake, sender=lambda **kwargs: called.append(kwargs),
    )
    assert result["pending"] == 1
    assert called == []
    assert fake.tables["email_queue"][0]["status"] == "pending"
    assert fake.tables["email_queue"][0]["attempts"] == 0


def test_process_marks_sent_with_sender_mock() -> None:
    fake = FakeClient(users=[_user()], queue=[_queue_row()])
    result = email_queue_service.process_pending_emails(
        client=fake, sender=lambda **kwargs: {"sent": True},
    )
    assert result["sent"] == 1
    assert fake.tables["email_queue"][0]["status"] == "sent"
    assert fake.tables["email_send_logs"][0]["status"] == "sent"


def test_process_increments_attempts_when_sender_fails() -> None:
    fake = FakeClient(users=[_user()], queue=[_queue_row()])

    def fail(**_kwargs):
        raise RuntimeError("smtp unavailable")

    result = email_queue_service.process_pending_emails(client=fake, sender=fail)
    assert result["failed"] == 1
    assert fake.tables["email_queue"][0]["attempts"] == 1
    assert fake.tables["email_queue"][0]["status"] == "pending"


@pytest.mark.parametrize(
    "user_overrides",
    ({"marketing_opt_in": False}, {"unsubscribed_at": "2026-06-17T00:00:00Z"}),
)
def test_opted_out_or_unsubscribed_user_is_skipped(user_overrides) -> None:
    fake = FakeClient(users=[_user(**user_overrides)], queue=[_queue_row()])
    result = email_queue_service.process_pending_emails(
        client=fake,
        sender=lambda **kwargs: (_ for _ in ()).throw(AssertionError("must not send")),
    )
    assert result["skipped"] == 1
    assert fake.tables["email_queue"][0]["status"] == "skipped"


def test_mark_unsubscribed_changes_preferences() -> None:
    fake = FakeClient(users=[_user()])
    assert email_queue_service.mark_unsubscribed(_user()["email_unsubscribe_token"], client=fake)
    assert fake.tables["app_users"][0]["marketing_opt_in"] is False
    assert fake.tables["app_users"][0]["unsubscribed_at"]


def test_unsubscribe_endpoint_uses_token(monkeypatch) -> None:
    captured = []
    monkeypatch.setattr(
        email_routes,
        "mark_unsubscribed",
        lambda token: captured.append(token) or True,
    )
    response = TestClient(app).get(
        "/email/unsubscribe",
        params={"token": "token-1234567890123456"},
    )
    assert response.status_code == 200
    assert "baja correctamente" in response.json()["message"]
    assert captured == ["token-1234567890123456"]


def test_registration_enqueues_welcome_and_enqueue_failure_is_non_blocking(monkeypatch) -> None:
    safe_user = {
        "user_id": _user()["id"],
        "email": "fan@example.com",
        "username": "fan",
        "display_name": "Fan",
        "role": "user",
        "plan": "free",
        "plan_status": "active",
        "access_expires_at": None,
    }
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")
    monkeypatch.setattr(auth_routes, "create_app_user", lambda **kwargs: safe_user)
    captured = []
    monkeypatch.setattr(auth_routes, "enqueue_email", lambda *args, **kwargs: captured.append(args))
    test_client = TestClient(app)
    response = test_client.post(
        "/auth/register",
        json={"username": "fan", "email": "fan@example.com", "password": "password-123"},
    )
    assert response.status_code == 200
    assert captured[0][2] == REGISTERED_WELCOME_CAMPAIGN

    monkeypatch.setattr(
        auth_routes,
        "enqueue_email",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("queue down")),
    )
    response = test_client.post(
        "/auth/register",
        json={"username": "fan2", "email": "fan2@example.com", "password": "password-123"},
    )
    assert response.status_code == 200


def test_backfill_campaigns_separate_buyers_and_do_not_duplicate() -> None:
    free = _user(plan="free", stripe_session_id=None, created_at="2026-01-01")
    buyer = _user(
        id="22222222-2222-2222-2222-222222222222",
        email="buyer@example.com",
        plan="pro",
        stripe_session_id="cs_paid",
        created_at="2026-01-02",
    )
    assert is_eligible(free, REGISTERED_WELCOME_CAMPAIGN)
    assert not is_eligible(buyer, REGISTERED_WELCOME_CAMPAIGN)
    assert is_eligible(buyer, WORLD_CUP_PASS_THANK_YOU_CAMPAIGN)

    fake = FakeClient(users=[free, buyer])
    first = run_backfill(REGISTERED_WELCOME_CAMPAIGN, enqueue=True, client=fake)
    second = run_backfill(REGISTERED_WELCOME_CAMPAIGN, enqueue=True, client=fake)
    assert first["enqueued"] == 1
    assert second["already_existing"] == 1
    assert len(fake.tables["email_queue"]) == 1


def test_buyer_backfill_does_not_create_benefits_when_flag_is_false(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_FUTURE_PLATFORM_BENEFIT", "false")
    buyer = _user(
        plan="pro",
        stripe_session_id="cs_paid",
        created_at="2026-01-02",
    )
    fake = FakeClient(users=[buyer])

    summary = run_backfill(
        WORLD_CUP_PASS_THANK_YOU_CAMPAIGN,
        enqueue=True,
        client=fake,
    )

    assert summary["enqueued"] == 1
    assert summary["benefits_created"] == 0
    assert summary["benefits_would_create"] == 0
    assert summary["future_benefit_enabled"] is False
    assert summary["future_benefit_note"] == "future benefit disabled; no benefits created"
    assert fake.tables["user_benefits"] == []


def test_buyer_backfill_can_create_benefit_when_flag_is_true(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_FUTURE_PLATFORM_BENEFIT", "true")
    buyer = _user(
        plan="pro",
        stripe_session_id="cs_paid",
        created_at="2026-01-02",
    )
    fake = FakeClient(users=[buyer])

    summary = run_backfill(
        WORLD_CUP_PASS_THANK_YOU_CAMPAIGN,
        enqueue=True,
        client=fake,
    )

    assert summary["benefits_created"] == 1
    assert summary["future_benefit_enabled"] is True
    assert len(fake.tables["user_benefits"]) == 1
