"""PDF report routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response

from backend.auth.plans import require_feature

from src.reports.pdf_report_generator import (
    generate_group_report_pdf,
    generate_matchup_report_pdf,
    generate_team_report_pdf,
    generate_tournament_summary_pdf,
)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/team/{team}/pdf")
def team_pdf_report(
    team: str,
    plan: None = Depends(require_feature("pdf_reports")),
) -> Response:
    """Download a compact PDF team report."""
    return _pdf_response(generate_team_report_pdf(team), f"wc2026_team_{_safe_filename(team)}.pdf")


@router.get("/matchup/pdf")
def matchup_pdf_report(
    plan: None = Depends(require_feature("pdf_reports")),
    home: str = Query(...),
    away: str = Query(...),
) -> Response:
    """Download a compact PDF matchup report."""
    filename = f"wc2026_matchup_{_safe_filename(home)}_vs_{_safe_filename(away)}.pdf"
    return _pdf_response(generate_matchup_report_pdf(home, away), filename)


@router.get("/tournament-summary/pdf")
def tournament_summary_pdf_report(
    plan: None = Depends(require_feature("pdf_reports")),
) -> Response:
    """Download a compact PDF tournament summary."""
    return _pdf_response(generate_tournament_summary_pdf(), "wc2026_tournament_summary.pdf")


@router.get("/group/{group}/pdf")
def group_pdf_report(
    group: str,
    plan: None = Depends(require_feature("pdf_reports")),
) -> Response:
    """Download a compact PDF group report."""
    return _pdf_response(generate_group_report_pdf(group), f"wc2026_group_{_safe_filename(group)}.pdf")


def _pdf_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _safe_filename(value: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in value).strip("_") or "report"
