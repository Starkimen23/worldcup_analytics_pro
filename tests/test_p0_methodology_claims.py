from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_react_claims_describe_hybrid_without_integral_overclaim() -> None:
    simulator = (PROJECT_ROOT / "frontend/react_app/src/app/simulator/page.tsx").read_text(encoding="utf-8")
    methodology = (PROJECT_ROOT / "frontend/react_app/src/app/methodology/page.tsx").read_text(encoding="utf-8")
    assert "Modelo predictivo integral" not in simulator
    assert "calendario oficial" not in simulator
    assert "v4.1 + Poisson v3.1" in simulator
    assert "1X2 v4.1" in methodology

