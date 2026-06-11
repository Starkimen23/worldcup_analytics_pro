from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REACT_SRC = PROJECT_ROOT / "frontend" / "react_app" / "src"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_root_route_renders_public_landing_without_app_shell() -> None:
    page = read(REACT_SRC / "app" / "page.tsx")
    shell = read(REACT_SRC / "components" / "layout" / "AppShell.tsx")

    assert "LanguageToggle" in page
    assert "/register?next=/pricing" in page
    assert '"/"' in shell
    assert '"/login"' in shell


def test_private_auth_redirect_and_logout_return_to_root() -> None:
    auth_guard = read(REACT_SRC / "components" / "auth" / "AuthGuard.tsx")
    topbar = read(REACT_SRC / "components" / "layout" / "Topbar.tsx")
    mobile_drawer = read(REACT_SRC / "components" / "layout" / "MobileNavDrawer.tsx")

    assert 'router.replace("/")' in auth_guard
    assert 'window.location.href = "/"' in topbar
    assert 'window.location.href = "/"' in mobile_drawer


def test_topbar_keeps_access_cta_and_mobile_drawer_opens_simulator() -> None:
    topbar = read(REACT_SRC / "components" / "layout" / "Topbar.tsx")
    mobile_drawer = read(REACT_SRC / "components" / "layout" / "MobileNavDrawer.tsx")

    assert 'href="/pricing"' in topbar
    assert 'href="/simulator"' in mobile_drawer


def test_inicio_navigation_does_not_point_to_root() -> None:
    constants = read(REACT_SRC / "lib" / "constants.ts")
    sidebar = read(REACT_SRC / "components" / "layout" / "Sidebar.tsx")

    assert '{ href: "/dashboard", label: "Inicio"' in constants
    assert '{ href: "/", label: "Inicio"' not in constants
    assert 'href="/dashboard"' in sidebar


def test_mobile_drawer_has_premium_responsive_structure() -> None:
    drawer = read(REACT_SRC / "components" / "layout" / "MobileNavDrawer.tsx")
    constants = read(REACT_SRC / "lib" / "constants.ts")

    assert "Acciones rapidas" in drawer
    assert "NAV_SECTIONS" in drawer
    assert 'platform: "Experiencia"' in constants
    assert 'tournament: "Mundial 2026"' in constants
    assert 'data: "Archivo y datos"' in constants
    assert 'product: "Acceso"' in constants
    assert 'href: "/results"' in constants
    assert "h-[100dvh]" in drawer
    assert "overflow-y-auto" in drawer
    assert "min-h-11" in drawer
    assert "Escape" in drawer
    assert "wc2026:open-feedback" in drawer


def test_mobile_drawer_derives_navigation_from_central_nav_items() -> None:
    drawer = read(REACT_SRC / "components" / "layout" / "MobileNavDrawer.tsx")

    assert "NAV_ITEMS.map" in drawer
    assert "const platformItems" not in drawer
    assert "const tournamentItems" not in drawer
    assert "const dataItems" not in drawer
    assert "const productItems" not in drawer
