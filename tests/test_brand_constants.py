from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_draftanalytica_brand_constants_exist() -> None:
    source = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "lib" / "brand.ts").read_text(encoding="utf-8")

    assert 'PRODUCT_NAME = "Copa del Mundo 2026"' in source
    assert 'COMPANY_NAME = "Draft Analytica"' in source
    assert 'AUTHOR_NAME = "Harold Castro Chavez"' in source
    assert 'BRAND_SIGNATURE = "Copa del Mundo 2026 by Draft Analytica"' in source
    assert 'SUPPORT_EMAIL = "support@draftanalytica.com"' in source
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
