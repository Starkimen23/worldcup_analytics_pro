from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REACT_SRC = PROJECT_ROOT / "frontend" / "react_app" / "src"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_root_route_renders_light_portfolio_with_interactive_stack() -> None:
    page = read(REACT_SRC / "app" / "page.tsx")
    creative = read(REACT_SRC / "components" / "portfolio" / "CreativeShowcaseBento.tsx")
    shell = read(REACT_SRC / "components" / "layout" / "AppShell.tsx")

    assert "ThreeDataManifold" in page
    assert "ArchitecturalGridField" in page
    assert "CreativeShowcaseBento" in page
    assert "SfxToggle" in page
    assert "DataPipelineReel" in creative
    assert "InteractiveWorkLab" in page
    assert "ExperienceTimeline" in page
    assert "gsap" in page
    assert "LanguageToggle" in page
    assert "/cv" in page
    assert '"/"' in shell
    assert '"/cv"' in shell


def test_topbar_and_mobile_drawer_surface_portfolio_links_without_pricing() -> None:
    topbar = read(REACT_SRC / "components" / "layout" / "Topbar.tsx")
    mobile_drawer = read(REACT_SRC / "components" / "layout" / "MobileNavDrawer.tsx")

    assert 'href="/"' in topbar
    assert 'href="/cv"' in topbar
    assert 'href="/pricing"' not in topbar
    assert 'href="/simulator"' in mobile_drawer
    assert 'href="/pricing"' not in mobile_drawer


def test_mobile_drawer_has_responsive_structure_from_nav_items() -> None:
    drawer = read(REACT_SRC / "components" / "layout" / "MobileNavDrawer.tsx")
    constants = read(REACT_SRC / "lib" / "constants.ts")

    assert "NAV_SECTIONS" in drawer
    assert "NAV_ITEMS.map" in drawer
    assert 'portfolio: "Portafolio"' in constants
    assert 'platform: "WC2026 Live Lab"' in constants
    assert 'tournament: "Simulacion & Datos"' in constants
    assert "h-[100dvh]" in drawer
    assert "overflow-y-auto" in drawer
    assert "Escape" in drawer
