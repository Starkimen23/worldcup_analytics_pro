from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REACT_SRC = PROJECT_ROOT / "frontend" / "react_app" / "src"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_simulator_has_simple_presets_and_primary_actions() -> None:
    page = read(REACT_SRC / "app" / "simulator" / "page.tsx")

    assert "resolveSimulationConfig" in page
    assert "Realista" in page
    assert "Conservadora" in page
    assert "Sorpresas activadas" in page
    assert "Rapida" in page
    assert "Estandar" in page
    assert "Profesional" in page
    assert "Simular Mundial" in page
    assert "Ver camino mas probable" in page


def test_simulator_advanced_config_is_pro_or_admin_only() -> None:
    page = read(REACT_SRC / "app" / "simulator" / "page.tsx")
    plans = read(REACT_SRC / "lib" / "plans.ts")

    assert "isAdvancedPlan(plan)" in page
    assert 'plan === "pro" || plan === "pro_world_cup_pass" || plan === "admin"' in page
    assert 'export type PlanName = "free" | "premium" | "pro" | "pro_world_cup_pass" | "admin"' in plans
    assert 'stored === "admin"' in plans
    assert "Modelo exacto" in page
    assert "Batch size" in page


def test_match_center_heatmap_uses_score_matrix_and_explains_model() -> None:
    page = read(REACT_SRC / "app" / "match-center" / "page.tsx")
    heatmap = read(REACT_SRC / "components" / "charts" / "ScorelineHeatmap.tsx")

    assert "scoreMatrix={active.scoreMatrix}" in page
    assert "Comparativo de señales" in page or "Comparativo de se" in page
    assert "explanationBullets" in page
    assert "methodologyDisclaimer" in page
    assert "normalizeScoreline" in heatmap
    assert "scoreMatrix?.length ? scoreMatrix : scorelines" in heatmap
