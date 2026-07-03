from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REACT_SRC = PROJECT_ROOT / "frontend" / "react_app" / "src"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_match_center_uses_visual_stage_and_1000_scoreline_runs() -> None:
    page = read(REACT_SRC / "app" / "match-center" / "page.tsx")
    globals_css = read(REACT_SRC / "styles" / "globals.css")

    assert "MatchSimulatorStage" in page
    assert "PitchMotionLayer" in page
    assert "MATCH_SIMULATIONS = 1000" in page
    assert "simulator-stage-surface" in globals_css
    assert "10,000" not in page


def test_world_cup_simulator_uses_1000_public_runs_and_bracket_integrity() -> None:
    page = read(REACT_SRC / "app" / "simulator" / "page.tsx")
    bracket = read(REACT_SRC / "components" / "tournament" / "BracketView.tsx")

    assert "PUBLIC_FAST_TOURNAMENTS = 1000" in page
    assert "PUBLIC_FAST_MATCH_SIMULATIONS = 1000" in page
    assert "BracketIntegrityStrip" in page
    assert "roundOf32Raw?.validation" in page
    assert "Cruces" in page
    assert "Clasificados" in page
    assert "slotALabel" in bracket
    assert "slotBLabel" in bracket
