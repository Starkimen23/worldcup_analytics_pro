from fastapi.testclient import TestClient

from backend.api.main import app
from src.reports.pdf_report_generator import build_simple_pdf

client = TestClient(app)


def test_build_simple_pdf_returns_pdf_bytes() -> None:
    pdf = build_simple_pdf("Reporte WC2026", ["Linea 1", "Linea 2"])

    assert pdf.startswith(b"%PDF")
    assert b"Reporte WC2026" in pdf


def test_team_pdf_endpoint_returns_application_pdf() -> None:
    response = client.get("/reports/team/France/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_matchup_pdf_endpoint_returns_application_pdf() -> None:
    response = client.get("/reports/matchup/pdf?home=France&away=Brazil")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
