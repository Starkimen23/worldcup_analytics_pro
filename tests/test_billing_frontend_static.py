from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend" / "react_app" / "src"


def _read(path: str) -> str:
    return (FRONTEND / path).read_text(encoding="utf-8")


def test_commercial_routes_redirect_to_portfolio() -> None:
    for route in ["app/pricing/page.tsx", "app/wc2026-pass/page.tsx", "app/login/page.tsx", "app/register/page.tsx", "app/account/page.tsx"]:
        content = _read(route)
        assert 'router.replace("/")' in content
        assert "createCheckoutSession" not in content


def test_billing_routes_do_not_expose_checkout_or_email() -> None:
    for route in ["app/billing/success/page.tsx", "app/billing/cancel/page.tsx"]:
        content = _read(route)
        assert 'router.replace("/")' in content
        assert "createCheckoutSession" not in content
        assert "SUPPORT_EMAIL" not in content


def test_feature_gate_and_auth_guard_are_open_for_portfolio() -> None:
    feature_gate = _read("components/auth/FeatureGate.tsx")
    auth_guard = _read("components/auth/AuthGuard.tsx")

    assert "return <>{children}</>" in feature_gate
    assert "return <>{children}</>" in auth_guard
    assert "/pricing" not in feature_gate
    assert "SUPPORT_EMAIL" not in feature_gate
