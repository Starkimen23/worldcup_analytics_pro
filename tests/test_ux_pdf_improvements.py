from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REACT_SRC = PROJECT_ROOT / "frontend" / "react_app" / "src"


def read(path: str) -> str:
    return (REACT_SRC / path).read_text(encoding="utf-8")


def test_accessibility_preferences_load_before_paint_and_are_user_controllable() -> None:
    layout = read("app/layout.tsx")
    controls = read("components/layout/AccessibilityControls.tsx")
    styles = (REACT_SRC.parent / "src" / "styles" / "globals.css").read_text(encoding="utf-8")

    assert "accessibilityBootstrap" in layout
    assert "draft_analytica_theme" in layout
    assert "draft_analytica_high_contrast" in layout
    assert "draft_analytica_font_size" in layout
    assert "suppressHydrationWarning" in layout
    assert 't("accessibility.light")' in controls
    assert 't("accessibility.contrast")' in controls
    assert 't("accessibility.fontSize")' in controls
    assert 'html[data-theme="light"]' in styles
    assert 'html[data-contrast="high"]' in styles
    assert ":focus-visible" in styles
    assert "prefers-reduced-motion" in styles


def test_data_tables_support_core_find_compare_and_mobile_tasks() -> None:
    table = read("components/tables/DataTable.tsx")

    assert "searchSuggestions" in table
    assert "<datalist" in table
    assert "HighlightedValue" in table
    assert "aria-sort" in table
    assert "sticky top-0" in table
    assert "sticky left-0" in table
    assert "serverPagination" in table
    assert "pageSizeOptions" in table
    assert "md:hidden" in table
    assert "exportFileName" in table


def test_results_are_deduplicated_filterable_sorted_and_progressive() -> None:
    results = read("app/results/page.tsx")

    assert "deduplicateMatches" in results
    assert "matchIdentity" in results
    assert ".sort()" in results
    assert "compareMatchDates" in results
    assert "groupFilter" in results
    assert "teamFilter" in results
    assert "RESULTS_BATCH_SIZE" in results
    assert "visibleMatches" in results
    assert 't("common.loadMore")' in results
    assert "No hay fecha disponible" in results


def test_simulators_offer_feedback_cancel_and_internal_navigation() -> None:
    tournament = read("app/simulator/page.tsx")
    match = read("app/match-center/page.tsx")
    api = read("lib/api.ts")

    assert "AbortController" in tournament
    assert "estimatedProgress" in tournament
    assert 'role="progressbar"' in tournament
    assert "cancelSimulation" in tournament
    assert "scrollToSimulationResults" in tournament
    assert "AbortController" in match
    assert "match-probabilities" in match
    assert "match-scorelines" in match
    assert "match-reading" in match
    assert "scrollIntoView" in match
    assert "controller.signal" in match
    assert "signal?: AbortSignal" in api


def test_group_detail_is_reachable_without_long_scroll_and_traps_focus() -> None:
    groups = read("app/groups/page.tsx")

    assert "detailOpen" in groups
    assert 'role="dialog"' in groups
    assert 'aria-modal="true"' in groups
    assert "detailPanelRef" in groups
    assert 'event.key === "Tab"' in groups
    assert 'document.body.style.overflow = "hidden"' in groups
    assert "md:grid-cols-2 xl:grid-cols-3" in groups


def test_model_context_explains_terms_sources_and_limits() -> None:
    panel = read("components/cards/ModelContextPanel.tsx")
    translations = read("lib/i18n.tsx")

    assert 'term: "xG"' in panel
    assert 'term: "Elo"' in panel
    assert 'term: "Índice estimado"' in panel
    assert 't("model.sourcesTitle")' in panel
    assert '"model.sourcesBody"' in translations
    assert "no fixed margin of error" in translations


def test_favorites_exports_and_developer_api_are_discoverable() -> None:
    favorites = read("lib/favorites.ts")
    teams = read("app/teams/page.tsx")
    developers = read("app/developers/page.tsx")
    formatters = read("lib/formatters.ts")
    navigation = read("lib/constants.ts")

    assert "draft_analytica_favorite_teams" in favorites
    assert "useFavoriteTeams" in teams
    assert "/results?team=" in teams
    assert "/players?team=" in teams
    assert "/match-center?team=" in teams
    assert 'FeatureGate feature="api_access"' in developers
    assert "/openapi.json" in developers
    assert "/docs" in developers
    assert 'href: "/developers"' in navigation
    assert "\\uFEFF" in formatters
