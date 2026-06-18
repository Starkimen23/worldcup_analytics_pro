from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes import billing as billing_routes
from backend.auth.security import create_access_token
from backend.billing import repository
from backend.services import stripe_service
from backend.services.stripe_service import StripeBillingError, StripeBillingProcessingError

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolate_stripe_event_side_effects(monkeypatch):
    monkeypatch.delenv("ENABLE_FUTURE_PLATFORM_BENEFIT", raising=False)
    monkeypatch.setattr(stripe_service, "claim_stripe_event", lambda event_id, event_type: True)
    monkeypatch.setattr(stripe_service, "finish_stripe_event", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        stripe_service,
        "get_user_by_id",
        lambda user_id: {
            "id": user_id,
            "email": "buyer@example.com",
            "display_name": "Buyer",
            "username": "buyer",
            "role": "user",
        },
    )
    monkeypatch.setattr(stripe_service, "get_user_by_stripe_session_id", lambda _value: None)
    monkeypatch.setattr(stripe_service, "get_user_by_stripe_customer_id", lambda _value: None)
    monkeypatch.setattr(stripe_service, "get_user_by_email", lambda _value: None)
    monkeypatch.setattr(
        stripe_service,
        "reserve_world_cup_pass_benefit",
        lambda *args, **kwargs: {"created": True},
    )
    monkeypatch.setattr(
        stripe_service,
        "enqueue_email",
        lambda *args, **kwargs: {"created": True},
    )


def _future() -> str:
    return (datetime.now(UTC) + timedelta(days=30)).isoformat()


def _past() -> str:
    return (datetime.now(UTC) - timedelta(days=1)).isoformat()


def _token(plan: str = "pro_world_cup_pass", role: str = "beta", expires_at: str | None = None) -> str:
    return create_access_token(
        {
            "user_id": "11111111-1111-1111-1111-111111111111",
            "username": "beta1",
            "display_name": "Usuario Beta 1",
            "role": role,
            "plan": plan,
            "plan_status": "active",
            "access_expires_at": expires_at if expires_at is not None else _future(),
        }
    )


def _auth_headers(token: str | None = None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token or _token()}"}


def test_create_checkout_session_requires_auth(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")
    monkeypatch.setenv("BILLING_ENABLED", "true")

    response = client.post("/billing/create-checkout-session", json={})

    assert response.status_code == 401


def test_create_checkout_session_route_returns_url(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")
    monkeypatch.setenv("BILLING_ENABLED", "true")
    monkeypatch.setattr(
        billing_routes,
        "create_checkout_session",
        lambda user: {"id": "cs_test_123", "url": "https://checkout.stripe.com/pay/cs_test_123"},
    )

    response = client.post("/billing/create-checkout-session", json={}, headers=_auth_headers())

    assert response.status_code == 200
    assert response.json()["session_id"] == "cs_test_123"
    assert response.json()["url"].startswith("https://checkout.stripe.com/")


def test_create_checkout_session_uses_configured_price_id(monkeypatch) -> None:
    captured = {}

    class FakeSession:
        @staticmethod
        def create(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(id="cs_test", url="https://checkout.stripe.com/pay/cs_test")

    class FakeStripe:
        api_key = None
        checkout = SimpleNamespace(Session=FakeSession)

    monkeypatch.setattr(stripe_service, "stripe", FakeStripe)
    monkeypatch.setattr(
        stripe_service,
        "get_user_by_id",
        lambda user_id: {
            "id": user_id,
            "email": "buyer@example.com",
            "stripe_customer_id": None,
        },
    )
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_not_real")
    monkeypatch.setenv("STRIPE_PRICE_PRO", "price_worldcup_pass")
    monkeypatch.delenv("STRIPE_PRICE_WORLD_CUP_PASS", raising=False)

    session = stripe_service.create_checkout_session(
        {"user_id": "11111111-1111-1111-1111-111111111111", "username": "beta1"}
    )

    assert session["url"].startswith("https://checkout.stripe.com/")
    assert captured["mode"] == "payment"
    assert captured["line_items"][0]["price"] == "price_worldcup_pass"
    assert captured["metadata"]["plan"] == "pro"
    assert captured["metadata"]["product"] == "world_cup_pass"
    assert captured["metadata"]["expires_at"] == "2026-07-20"
    assert captured["success_url"].endswith("/billing/success?session_id={CHECKOUT_SESSION_ID}")


def test_webhook_invalid_signature_fails(monkeypatch) -> None:
    monkeypatch.setattr(
        billing_routes,
        "construct_webhook_event",
        lambda payload, sig: (_ for _ in ()).throw(StripeBillingError("Invalid Stripe webhook signature.")),
    )

    response = client.post("/billing/webhook", content=b"{}", headers={"Stripe-Signature": "bad"})

    assert response.status_code == 400


def test_checkout_session_completed_grants_pro(monkeypatch) -> None:
    captured = {}

    def fake_grant(user_id, stripe_data):
        captured["user_id"] = user_id
        captured["stripe_data"] = stripe_data
        return {"after": {"has_pro_access": True}}

    monkeypatch.setattr(stripe_service, "grant_world_cup_pass_access", fake_grant)
    event = {
        "id": "evt_1",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_1",
                "payment_status": "paid",
                "customer": "cus_1",
                "payment_intent": "pi_1",
                "metadata": {"user_id": "11111111-1111-1111-1111-111111111111"},
            }
        },
    }

    result = stripe_service.handle_checkout_session_completed(event)

    assert result["status"] == "access_granted"
    assert captured["user_id"] == "11111111-1111-1111-1111-111111111111"
    assert captured["stripe_data"]["stripe_session_id"] == "cs_1"


def test_checkout_session_completed_reserves_benefit_when_flag_enabled(monkeypatch) -> None:
    captured = {"benefits": [], "emails": [], "finished": []}
    monkeypatch.setenv("ENABLE_FUTURE_PLATFORM_BENEFIT", "true")
    monkeypatch.setattr(
        stripe_service,
        "grant_world_cup_pass_access",
        lambda *args, **kwargs: {"after": {"has_pro_access": True}},
    )
    monkeypatch.setattr(
        stripe_service,
        "reserve_world_cup_pass_benefit",
        lambda *args, **kwargs: captured["benefits"].append((args, kwargs)) or {"created": True},
    )
    monkeypatch.setattr(
        stripe_service,
        "enqueue_email",
        lambda *args, **kwargs: captured["emails"].append((args, kwargs)) or {"created": True},
    )
    monkeypatch.setattr(
        stripe_service,
        "finish_stripe_event",
        lambda *args, **kwargs: captured["finished"].append((args, kwargs)),
    )
    event = {
        "id": "evt_benefit",
        "type": "checkout.session.completed",
        "data": {"object": {
            "id": "cs_benefit",
            "payment_status": "paid",
            "customer": "cus_1",
            "metadata": {"user_id": "11111111-1111-1111-1111-111111111111"},
        }},
    }
    result = stripe_service.handle_checkout_session_completed(event)
    assert result["status"] == "access_granted"
    assert len(captured["benefits"]) == 1
    assert captured["emails"][0][0][2] == "worldcup_pass_purchase_thank_you_2026"
    assert captured["finished"][0][0][1] == "processed"


def test_checkout_session_completed_skips_benefit_when_flag_disabled(monkeypatch) -> None:
    captured = {"emails": []}
    monkeypatch.setenv("ENABLE_FUTURE_PLATFORM_BENEFIT", "false")
    monkeypatch.setattr(
        stripe_service,
        "grant_world_cup_pass_access",
        lambda *args, **kwargs: {"after": {"has_pro_access": True}},
    )
    monkeypatch.setattr(
        stripe_service,
        "reserve_world_cup_pass_benefit",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("benefit must stay disabled")),
    )
    monkeypatch.setattr(
        stripe_service,
        "enqueue_email",
        lambda *args, **kwargs: captured["emails"].append((args, kwargs)) or {"created": True},
    )
    event = {
        "id": "evt_benefit_disabled",
        "type": "checkout.session.completed",
        "data": {"object": {
            "id": "cs_benefit_disabled",
            "payment_status": "paid",
            "customer": "cus_1",
            "metadata": {"user_id": "11111111-1111-1111-1111-111111111111"},
        }},
    }

    result = stripe_service.handle_checkout_session_completed(event)

    assert result["status"] == "access_granted"
    assert result["future_benefit_enabled"] is False
    assert len(captured["emails"]) == 1
    email_payload = captured["emails"][0][0][4]
    assert "benefit_key" not in email_payload
    assert "future_leagues" not in email_payload


def test_checkout_session_completed_deduplicates_stripe_event(monkeypatch) -> None:
    monkeypatch.setattr(stripe_service, "claim_stripe_event", lambda *args: False)
    monkeypatch.setattr(
        stripe_service,
        "grant_world_cup_pass_access",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not reprocess")),
    )
    result = stripe_service.handle_checkout_session_completed({
        "id": "evt_duplicate",
        "type": "checkout.session.completed",
        "data": {"object": {"id": "cs_1", "payment_status": "paid", "metadata": {}}},
    })
    assert result["status"] == "duplicate"
    assert not hasattr(stripe_service, "send_email")


def test_checkout_session_completed_accepts_stripe_object_metadata(monkeypatch) -> None:
    captured = {}

    class FakeStripeObject:
        def __init__(self, payload):
            self.payload = payload

        def __iter__(self):
            return iter([0])

        def __getitem__(self, key):
            raise KeyError(key)

        def to_dict_recursive(self):
            return dict(self.payload)

    def fake_grant(user_id, stripe_data):
        captured["user_id"] = user_id
        captured["stripe_data"] = stripe_data
        return {"after": {"has_pro_access": True}}

    monkeypatch.setattr(stripe_service, "grant_world_cup_pass_access", fake_grant)
    event = {
        "id": "evt_stripe_object_metadata",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_stripe_object_metadata",
                "payment_status": "paid",
                "customer": "cus_1",
                "payment_intent": "pi_1",
                "metadata": FakeStripeObject(
                    {
                        "user_id": "11111111-1111-1111-1111-111111111111",
                        "email": "buyer@example.com",
                    }
                ),
            }
        },
    }

    result = stripe_service.handle_checkout_session_completed(event)

    assert result["status"] == "access_granted"
    assert captured["user_id"] == "11111111-1111-1111-1111-111111111111"
    assert captured["stripe_data"]["stripe_session_id"] == "cs_stripe_object_metadata"


def test_checkout_session_completed_missing_user_id_fails_clearly(monkeypatch) -> None:
    monkeypatch.setattr(
        stripe_service,
        "grant_world_cup_pass_access",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not grant")),
    )
    event = {
        "id": "evt_missing_user",
        "type": "checkout.session.completed",
        "data": {"object": {"id": "cs_missing_user", "payment_status": "paid", "metadata": {}}},
    }

    try:
        stripe_service.handle_checkout_session_completed(event)
    except StripeBillingError as exc:
        assert "metadata.user_id" in str(exc)
    else:
        raise AssertionError("Expected StripeBillingError")


def test_checkout_session_completed_supabase_failure_raises_processing_error(monkeypatch) -> None:
    monkeypatch.setattr(
        stripe_service,
        "grant_world_cup_pass_access",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("supabase failed")),
    )
    event = {
        "id": "evt_supabase_fail",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_supabase_fail",
                "payment_status": "paid",
                "metadata": {"user_id": "11111111-1111-1111-1111-111111111111"},
            }
        },
    }

    try:
        stripe_service.handle_checkout_session_completed(event)
    except StripeBillingProcessingError as exc:
        assert "Could not grant World Cup Pass access." in str(exc)
    else:
        raise AssertionError("Expected StripeBillingProcessingError")


def test_checkout_session_duplicate_does_not_rewrite() -> None:
    row = {
        "id": "11111111-1111-1111-1111-111111111111",
        "username": "beta1",
        "role": "beta",
        "plan": "pro_world_cup_pass",
        "plan_status": "active",
        "access_expires_at": _future(),
        "stripe_session_id": "cs_existing",
    }
    fake = FakeSupabaseClient([row])

    result = repository.grant_world_cup_pass_access(
        row["id"],
        {"stripe_session_id": "cs_existing"},
        client=fake,
    )

    assert result["duplicate_session"] is True
    assert result["updates"] == {}
    assert fake.updates == []


def test_payment_failed_does_not_grant_access(monkeypatch) -> None:
    monkeypatch.setattr(
        stripe_service,
        "grant_world_cup_pass_access",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not grant")),
    )

    result = stripe_service.handle_payment_failed({"type": "payment_intent.payment_failed"})

    assert result["status"] == "payment_failed_recorded"


def test_billing_status_route_returns_has_pro_access(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")
    monkeypatch.setattr(
        billing_routes,
        "get_user_checkout_status",
        lambda user: {
            "plan": "pro_world_cup_pass",
            "plan_status": "active",
            "has_pro_access": True,
            "access_expires_at": _future(),
            "billing_enabled": True,
        },
    )

    response = client.get("/billing/status", headers=_auth_headers())

    assert response.status_code == 200
    assert response.json()["has_pro_access"] is True


def test_premium_endpoint_blocks_missing_user_when_beta_enabled(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.get("/data/matches/summary?page_size=1")

    assert response.status_code == 401


def test_premium_endpoint_blocks_free_user(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.get("/data/matches/summary?page_size=1", headers=_auth_headers(_token(plan="free", role="member")))

    assert response.status_code == 403


def test_premium_endpoint_allows_pro_admin_and_beta(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    pro = client.get("/data/matches/summary?page_size=1", headers=_auth_headers(_token(plan="pro_world_cup_pass", role="member")))
    admin = client.get("/data/matches/summary?page_size=1", headers=_auth_headers(_token(plan="admin", role="admin", expires_at=None)))
    beta = client.get("/data/matches/summary?page_size=1", headers=_auth_headers(_token(plan="free", role="beta")))

    assert pro.status_code == 200
    assert admin.status_code == 200
    assert beta.status_code == 200


def test_premium_endpoint_blocks_expired_pro(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.get(
        "/data/matches/summary?page_size=1",
        headers=_auth_headers(_token(plan="pro_world_cup_pass", role="member", expires_at=_past())),
    )

    assert response.status_code == 403


class FakeSupabaseClient:
    def __init__(self, rows):
        self.rows = rows
        self.updates = []

    def table(self, table_name):
        assert table_name == "app_users"
        return FakeSupabaseQuery(self)


class FakeSupabaseQuery:
    def __init__(self, client):
        self.client = client
        self.operation = "select"
        self.filters = {}
        self.payload = {}

    def select(self, _columns):
        self.operation = "select"
        return self

    def update(self, payload):
        self.operation = "update"
        self.payload = payload
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, _limit):
        return self

    def execute(self):
        if self.operation == "select":
            row_id = self.filters.get("id")
            email = self.filters.get("email")
            data = [
                row
                for row in self.client.rows
                if (row_id and row.get("id") == row_id) or (email and row.get("email") == email)
            ]
            return SimpleNamespace(data=data[:1])
        if self.operation == "update":
            row_id = self.filters.get("id")
            for row in self.client.rows:
                if row.get("id") == row_id:
                    row.update(self.payload)
                    self.client.updates.append(dict(self.payload))
                    return SimpleNamespace(data=[row])
            return SimpleNamespace(data=[])
        raise AssertionError("unsupported operation")
