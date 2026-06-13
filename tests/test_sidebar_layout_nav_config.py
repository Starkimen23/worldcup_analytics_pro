from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_nav_config_keeps_inicio_on_dashboard() -> None:
    constants = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "lib" / "constants.ts").read_text(encoding="utf-8")

    assert '{ href: "/dashboard", label: "Inicio"' in constants
    assert '{ href: "/", label: "Inicio"' not in constants
    assert 'href: "/reports"' not in constants


def test_sidebar_uses_flex_scroll_layout_not_absolute_footer() -> None:
    sidebar = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "components" / "layout" / "Sidebar.tsx").read_text(encoding="utf-8")

    assert "h-[100dvh]" in sidebar
    assert "overflow-y-auto" in sidebar
    assert "shrink-0" in sidebar
    assert "absolute bottom" not in sidebar
    constants = (PROJECT_ROOT / "frontend" / "react_app" / "src" / "lib" / "constants.ts").read_text(encoding="utf-8")
    assert "Señales y Contexto" in constants
    assert 'href: "/results"' in constants
