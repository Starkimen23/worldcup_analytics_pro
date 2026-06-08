from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_chart_formatter_exports_required_helpers() -> None:
    source = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "lib" / "chartFormatters.ts").read_text(
        encoding="utf-8"
    )

    assert "truncateLabel" in source
    assert "formatChartPercent" in source
    assert "getResponsiveChartHeight" in source
    assert "getChartDisplayLimit" in source


def test_responsive_chart_has_mobile_limit_and_toggle_copy() -> None:
    source = (
        PROJECT_ROOT
        / "frontend"
        / "react_app"
        / "src"
        / "components"
        / "charts"
        / "ResponsiveHorizontalBarChart.tsx"
    ).read_text(encoding="utf-8")

    assert "Ver mas" in source
    assert "Ver menos" in source
    assert "overflow-x-auto" in source
    assert "title={`${row.label}: ${formatter(row.value)}`}" in source
