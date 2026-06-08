from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_backend_accepts_new_feedback_categories() -> None:
    source = (PROJECT_ROOT / "backend" / "feedback" / "routes.py").read_text(encoding="utf-8")

    for category in [
        "visual_error",
        "strange_model_result",
        "mobile_issue",
        "hard_to_read_chart",
        "content_suggestion",
        "other",
    ]:
        assert category in source

    assert "device" in source
    assert "severity" in source


def test_frontend_feedback_copy_is_beta_friendly() -> None:
    source = (
        PROJECT_ROOT
        / "frontend"
        / "react_app"
        / "src"
        / "components"
        / "feedback"
        / "FeedbackButton.tsx"
    ).read_text(encoding="utf-8")

    for label in [
        "Error visual",
        "Resultado extrano del modelo",
        "Problema en celular",
        "Grafica dificil de leer",
        "Sugerencia de contenido",
        "Otro",
    ]:
        assert label in source
