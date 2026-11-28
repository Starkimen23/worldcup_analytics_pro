from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_nav_config_routes_to_portfolio_and_wc2026_lab() -> None:
    constants = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "lib" / "constants.ts").read_text(encoding="utf-8")

    assert 'href: "/"' in constants
    assert 'href: "/cv"' in constants
    assert 'href: "/dashboard"' in constants
    assert 'href: "/pricing"' not in constants
    assert 'href: "/reports"' not in constants


def test_sidebar_uses_flex_scroll_layout_not_absolute_footer() -> None:
    sidebar = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "components" / "layout" / "Sidebar.tsx").read_text(encoding="utf-8")

    assert "h-[100dvh]" in sidebar
    assert "overflow-y-auto" in sidebar
    assert "shrink-0" in sidebar
    assert "absolute bottom" not in sidebar
    assert "LINKEDIN_URL" in sidebar
    assert "GITHUB_URL" in sidebar
    constants = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "lib" / "constants.ts").read_text(encoding="utf-8")
    assert 'href: "/results"' in constants
