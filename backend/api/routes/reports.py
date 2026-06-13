"""Report routes.

PDF generation is intentionally disabled by default in production because it
loads heavier reporting dependencies and competes with the simulation API.
Set PDF_REPORTS_ENABLED=true only when the server is sized for that workload.
"""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from backend.auth.plans import require_feature

router = APIRouter(prefix="/reports", tags=["reports"])

SUPPORT_EMAIL = "support@draftanalytica.com"
PDF_REPORTS_ENABLED = os.getenv("PDF_REPORTS_ENABLED", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
DISABLED_DETAIL = (
    "PDF reports are disabled to keep the live backend fast. "
    f"Use lightweight CSV/JSON exports or contact {SUPPORT_EMAIL} for custom reports."
)


@router.get("/status")
def reports_status() -> dict[str, object]:
    """Return the current reports capability without loading the PDF stack."""
    return {
        "pdf_reports_enabled": PDF_REPORTS_ENABLED,
        "lightweight_exports": True,
        "support_email": SUPPORT_EMAIL,
    }


if PDF_REPORTS_ENABLED:

    @router.get("/team/{team}/pdf")
    def team_pdf_report(
        team: str,
        plan: None = Depends(require_feature("pdf_reports")),
    ) -> Response:
        """Download a compact PDF team report."""
        from src.reports.pdf_report_generator import generate_team_report_pdf

        return _pdf_response(generate_team_report_pdf(team), f"wc2026_team_{_safe_filename(team)}.pdf")

    @router.get("/matchup/pdf")
    def matchup_pdf_report(
        plan: None = Depends(require_feature("pdf_reports")),
        home: str = Query(...),
        away: str = Query(...),
    ) -> Response:
        """Download a compact PDF matchup report."""
        from src.reports.pdf_report_generator import generate_matchup_report_pdf

        filename = f"wc2026_matchup_{_safe_filename(home)}_vs_{_safe_filename(away)}.pdf"
        return _pdf_response(generate_matchup_report_pdf(home, away), filename)

    @router.get("/tournament-summary/pdf")
    def tournament_summary_pdf_report(
        plan: None = Depends(require_feature("pdf_reports")),
    ) -> Response:
        """Download a compact PDF tournament summary."""
        from src.reports.pdf_report_generator import generate_tournament_summary_pdf

        return _pdf_response(generate_tournament_summary_pdf(), "wc2026_tournament_summary.pdf")

    @router.get("/group/{group}/pdf")
    def group_pdf_report(
        group: str,
        plan: None = Depends(require_feature("pdf_reports")),
    ) -> Response:
        """Download a compact PDF group report."""
        from src.reports.pdf_report_generator import generate_group_report_pdf

        return _pdf_response(generate_group_report_pdf(group), f"wc2026_group_{_safe_filename(group)}.pdf")

else:

    @router.get("/team/{team}/pdf")
    def team_pdf_report_disabled(team: str) -> None:
        """Explain why PDF team reports are unavailable."""
        raise HTTPException(status_code=503, detail=DISABLED_DETAIL)

    @router.get("/matchup/pdf")
    def matchup_pdf_report_disabled(home: str = Query(...), away: str = Query(...)) -> None:
        """Explain why PDF matchup reports are unavailable."""
        raise HTTPException(status_code=503, detail=DISABLED_DETAIL)

    @router.get("/tournament-summary/pdf")
    def tournament_summary_pdf_report_disabled() -> None:
        """Explain why PDF tournament reports are unavailable."""
        raise HTTPException(status_code=503, detail=DISABLED_DETAIL)

    @router.get("/group/{group}/pdf")
    def group_pdf_report_disabled(group: str) -> None:
        """Explain why PDF group reports are unavailable."""
        raise HTTPException(status_code=503, detail=DISABLED_DETAIL)


def _pdf_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _safe_filename(value: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in value).strip("_") or "report"
