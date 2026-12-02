from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_portfolio_brand_constants_exist() -> None:
    source = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "lib" / "brand.ts").read_text(encoding="utf-8")

    assert 'AUTHOR_NAME = "Harold Castro Chávez"' in source
    assert 'PORTFOLIO_URL = "https://harold.draftanalytica.com"' in source
    assert 'GITHUB_URL = "https://github.com/Starkimen23"' in source
    assert 'LINKEDIN_URL = "https://www.linkedin.com/in/haroldcc/"' in source
    assert "SUPPORT_EMAIL" not in source
    assert "MISSION_STATEMENT" in source
    assert "VISION_STATEMENT" in source


def test_watermark_component_has_required_variants() -> None:
    source = (
        PROJECT_ROOT
        / "frontend"
        / "react_app"
        / "src"
        / "components"
        / "brand"
        / "BrandWatermark.tsx"
    ).read_text(encoding="utf-8")

    assert '"subtle" | "badge" | "footer"' in source
    assert "BRAND_SIGNATURE" in source
