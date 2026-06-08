from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend" / "react_app" / "src"


def _read(path: str) -> str:
    return (FRONTEND / path).read_text(encoding="utf-8")


def test_pricing_page_sells_free_and_world_cup_pass() -> None:
    content = _read("app/pricing/page.tsx")

    assert "Free" in content
    assert "World Cup Pass" in content
    assert "$149" in content
    assert "createCheckoutSession" in content
    assert "/login?next=/pricing" in content


def test_billing_success_does_not_grant_access_directly() -> None:
    content = _read("app/billing/success/page.tsx")

    assert "getBillingStatus" in content
    assert "no otorga acceso directamente" in content
    assert "createCheckoutSession" not in content
    assert "grant_world_cup_pass_access" not in content


def test_account_page_shows_plan_and_expiration() -> None:
    content = _read("app/account/page.tsx")

    assert "getBillingStatus" in content
    assert "Plan actual" in content
    assert "Expira" in content
    assert "World Cup Pass activo" in content


def test_feature_gate_uses_real_billing_status_for_premium_lock() -> None:
    content = _read("components/auth/FeatureGate.tsx")

    assert "getBillingStatus" in content
    assert "billingStatus?.has_pro_access" in content
    assert "/pricing" in content
    assert "Activar mock" not in content

