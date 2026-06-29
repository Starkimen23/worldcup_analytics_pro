from pathlib import Path

import pandas as pd
import pytest

from scripts.odds.build_international_odds_feature_store import (
    load_international_adapter_outputs,
)
from scripts.odds.discover_public_worldcup_odds_sources import discover_sources
from scripts.odds.import_worldcup_1x2_quick_capture import (
    validate_and_normalize_quick_capture,
)
from scripts.odds.import_kaggle_odds_dataset import import_kaggle_dataset
from scripts.reports.build_worldcup_ev_candidates_report import (
    build_paper_tracking_seed,
    render_candidate_report,
)
from src.odds.international.club_detection import detect_possible_club_team
from src.odds.international.public_sources.betexplorer_adapter import (
    normalize_betexplorer_html,
)
from src.odds.international.public_sources.common import classify_discovery_result
from src.odds.international.public_sources.common import read_html_tables
from src.odds.international.public_sources.footiqo_adapter import normalize_footiqo_frame
from src.odds.international.public_sources.football_data_worldcup_adapter import (
    load_football_data_worldcup_exports,
)
from src.odds.international.public_sources.generic_table_scraper import (
    scrape_public_odds_table,
)
from src.odds.international.public_sources.oddsportal_adapter import normalize_oddsportal_html
from src.odds.international.public_sources.onexbet_adapter import normalize_onexbet_html
from src.odds.international.public_sources.targeted_1x2 import MANUAL_EXPORT_NEEDED
from src.odds.international.worldcup_schema import canonicalize_worldcup_odds


def test_discovery_generates_statuses_with_local_html(tmp_path) -> None:
    html = tmp_path / "source.html"
    html.write_text(
        "<html><body><a href='worldcup_odds.csv'>csv</a>"
        "<table><tr><th>home_team</th><th>away_team</th><th>odds_home</th>"
        "<th>odds_draw</th><th>odds_away</th></tr>"
        "<tr><td>Brazil</td><td>Argentina</td><td>2.1</td><td>3.2</td><td>3.8</td></tr>"
        "</table></body></html>",
        encoding="utf-8",
    )
    config = tmp_path / "sources.yml"
    config.write_text(
        f"""
sources:
  - name: local_mock
    base_url: "{html}"
    allowed_modes:
      - direct_download
      - html_table
    requires_login: false
    requires_api_key: false
    robots_required: false
    enabled: true
    notes: "mock"
  - name: manual_mock
    base_url: "https://example.com"
    allowed_modes:
      - manual_export
    requires_login: false
    requires_api_key: false
    robots_required: false
    enabled: true
    notes: "manual"
""",
        encoding="utf-8",
    )

    rows = discover_sources(config, output_dir=tmp_path / "out", dry_run=True)

    statuses = {row["name"]: row["status"] for row in rows}
    assert statuses["local_mock"] == "usable_now"
    assert statuses["manual_mock"] == "manual_export_needed"


def test_footiqo_mock_html_table_normalizes_1x2(tmp_path) -> None:
    html = tmp_path / "footiqo.html"
    html.write_text(
        "<table><tr><th>Match Date</th><th>Home</th><th>Away</th>"
        "<th>1xBet 1</th><th>1xBet X</th><th>1xBet 2</th></tr>"
        "<tr><td>2022-12-18</td><td>Argentina</td><td>France</td>"
        "<td>2.50</td><td>3.10</td><td>2.90</td></tr></table>",
        encoding="utf-8",
    )
    table = read_html_tables(html.read_text(encoding="utf-8"))[0]

    frame, warnings = normalize_footiqo_frame(table, source_file=str(html))

    assert len(frame) == 1
    assert frame.iloc[0]["source"] == "footiqo"
    assert frame.iloc[0]["bookmaker"] == "1xbet"
    assert frame.iloc[0]["odds_home"] == 2.50
    assert warnings.empty


def test_footiqo_mock_csv_normalizes_1x2(tmp_path) -> None:
    frame, _warnings = normalize_footiqo_frame(
        pd.DataFrame(
            [
                {
                    "date": "2022-12-18",
                    "team1": "Argentina",
                    "team2": "France",
                    "1": 2.5,
                    "x": 3.1,
                    "2": 2.9,
                }
            ]
        )
    )

    assert len(frame) == 1
    assert frame.iloc[0]["odds_draw"] == 3.1


def test_betexplorer_mock_match_detail_with_1x2_normalizes() -> None:
    html = """
    <html><body>
      <h1>Mexico - Canada</h1><span>11.06.2026</span>
      <table>
        <tr><th>Bookmaker</th><th>1</th><th>X</th><th>2</th></tr>
        <tr><td>Bet365</td><td>2.20</td><td>3.10</td><td>3.50</td></tr>
      </table>
    </body></html>
    """

    frame, audit = normalize_betexplorer_html(html, source_url="https://example.test/match")

    assert len(frame) == 1
    assert frame.iloc[0]["source"] == "betexplorer"
    assert frame.iloc[0]["home_team_raw"] == "Mexico"
    assert frame.iloc[0]["odds_draw"] == 3.10
    assert audit.iloc[0]["audit_reason"] == "parsed_success"


def test_oddsportal_mock_page_with_1x2_normalizes() -> None:
    html = """
    <table>
      <tr><th>Date</th><th>Home Team</th><th>Away Team</th><th>Bookmaker</th><th>1</th><th>X</th><th>2</th></tr>
      <tr><td>2026-06-11</td><td>Mexico</td><td>Canada</td><td>oddsportal_best</td><td>2.15</td><td>3.20</td><td>3.60</td></tr>
    </table>
    """

    frame, audit = normalize_oddsportal_html(html, source_url="https://example.test/odds")

    assert len(frame) == 1
    assert frame.iloc[0]["source"] == "oddsportal"
    assert frame.iloc[0]["bookmaker"] == "oddsportal_best"
    assert frame.iloc[0]["odds_away"] == 3.60
    assert audit.iloc[0]["audit_reason"] == "parsed_success"


def test_onexbet_mock_page_with_1x2_normalizes() -> None:
    html = """
    <table>
      <tr><th>Match</th><th>1</th><th>X</th><th>2</th></tr>
      <tr><td>Brazil vs France</td><td>2.05</td><td>3.25</td><td>3.80</td></tr>
    </table>
    """

    frame, audit = normalize_onexbet_html(html, source_url="https://example.test/1xbet")

    assert len(frame) == 1
    assert frame.iloc[0]["source"] == "1xbet"
    assert frame.iloc[0]["bookmaker"] == "1xbet"
    assert bool(frame.iloc[0]["diagnostic_only"]) is True
    assert audit.iloc[0]["audit_reason"] == "parsed_success"


def test_football_data_worldcup_mock_xlsx_imports(tmp_path) -> None:
    xlsx = tmp_path / "worldcup_mock.xlsx"
    pd.DataFrame(
        [
            {
                "Date": "2022-12-18",
                "Home Team": "Argentina",
                "Away Team": "France",
                "FTHG": 3,
                "FTAG": 3,
                "B365H": 2.5,
                "B365D": 3.1,
                "B365A": 2.9,
            }
        ]
    ).to_excel(xlsx, sheet_name="WorldCup", index=False)

    frame, warnings = load_football_data_worldcup_exports(xlsx)

    assert len(frame) == 1
    assert frame.iloc[0]["source"] == "football_data_worldcup"
    assert not bool(frame.iloc[0]["results_only"])
    assert warnings.empty


def test_kaggle_manual_csv_with_clubs_is_excluded_in_worldcup_mode(tmp_path) -> None:
    csv = tmp_path / "clubs.csv"
    pd.DataFrame(
        [
            {
                "match_date": "2022-01-01",
                "competition": "Premier League",
                "home_team": "Arsenal",
                "away_team": "Chelsea",
                "bookmaker": "test",
                "market": "1x2",
                "odds_home": 2.0,
                "odds_draw": 3.2,
                "odds_away": 3.8,
            }
        ]
    ).to_csv(csv, index=False)

    frame, audit = import_kaggle_dataset(
        tmp_path,
        competition_scope="worldcup",
        aliases_path=Path("data/mappings/national_team_aliases.yml"),
    )

    assert frame.empty
    assert int(audit.iloc[0]["possible_club_rows"]) == 1


def test_kaggle_manual_csv_with_national_teams_is_accepted(tmp_path) -> None:
    csv = tmp_path / "nations.csv"
    pd.DataFrame(
        [
            {
                "match_date": "2022-12-18",
                "competition": "FIFA World Cup",
                "home_team": "Argentina",
                "away_team": "France",
                "bookmaker": "test",
                "market": "1x2",
                "odds_home": 2.5,
                "odds_draw": 3.1,
                "odds_away": 2.9,
            }
        ]
    ).to_csv(csv, index=False)

    frame, audit = import_kaggle_dataset(
        tmp_path,
        competition_scope="worldcup",
        aliases_path=Path("data/mappings/national_team_aliases.yml"),
    )

    assert len(frame) == 1
    assert int(audit.iloc[0]["normalized_rows"]) == 1


def test_generic_table_scraper_extracts_simple_local_table(tmp_path) -> None:
    html = tmp_path / "table.html"
    html.write_text(
        "<table><tr><th>match_date</th><th>competition</th><th>home_team</th>"
        "<th>away_team</th><th>bookmaker</th><th>market</th><th>odds_home</th>"
        "<th>odds_draw</th><th>odds_away</th></tr>"
        "<tr><td>2026-06-11</td><td>FIFA World Cup 2026</td><td>Mexico</td>"
        "<td>Canada</td><td>test</td><td>1x2</td><td>2.2</td><td>3.1</td>"
        "<td>3.5</td></tr></table>",
        encoding="utf-8",
    )

    frame, warnings, manifest = scrape_public_odds_table(
        str(html),
        source_name="custom_public_table",
        output_dir=tmp_path / "out",
        robots_required=False,
    )

    assert len(frame) == 1
    assert manifest["table_count"] == 1
    assert "possible_login_captcha_or_antibot_block" not in warnings.to_string()


def test_generic_table_scraper_does_not_attempt_login_or_captcha() -> None:
    frame, warnings, manifest = scrape_public_odds_table(
        "https://example.com/login",
        source_name="blocked",
        output_dir=Path("unused"),
        robots_required=False,
    )

    assert frame.empty
    assert "login_or_captcha_url_not_scraped" in manifest["warnings"]
    assert "login_or_captcha_url_not_scraped" in warnings.to_string()


def test_manual_template_validates_columns() -> None:
    template = pd.read_csv("data/templates/worldcup_odds_manual_template.csv")

    for column in (
        "match_date",
        "competition",
        "home_team",
        "away_team",
        "bookmaker",
        "market",
        "odds_home",
        "odds_draw",
        "odds_away",
    ):
        assert column in template.columns


def test_build_feature_store_combines_footiqo_and_manual_exports(tmp_path) -> None:
    footiqo_dir = tmp_path / "footiqo"
    manual_dir = tmp_path / "manual_exports"
    footiqo_dir.mkdir()
    manual_dir.mkdir()
    pd.DataFrame(
        [
            {
                "date": "2022-12-18",
                "team1": "Argentina",
                "team2": "France",
                "1": 2.5,
                "x": 3.1,
                "2": 2.9,
            }
        ]
    ).to_csv(footiqo_dir / "footiqo.csv", index=False)
    pd.DataFrame(
        [
            {
                "match_date": "2026-06-11",
                "competition": "FIFA World Cup 2026",
                "home_team": "Mexico",
                "away_team": "Canada",
                "bookmaker": "test",
                "market": "1x2",
                "odds_home": 2.2,
                "odds_draw": 3.1,
                "odds_away": 3.5,
            }
        ]
    ).to_csv(manual_dir / "manual.csv", index=False)

    raw, warnings, audit = load_international_adapter_outputs(tmp_path)
    store = canonicalize_worldcup_odds(raw)

    assert len(raw) == 2
    assert len(store) == 2
    assert {"footiqo", "local_csv"}.issubset(set(raw["source"]))
    assert not audit.empty


def test_manual_quick_capture_valid_imports(tmp_path) -> None:
    csv = tmp_path / "worldcup_1x2_quick_capture.csv"
    pd.DataFrame(
        [
            {
                "match_date": "2026-06-11",
                "home_team": "Mexico",
                "away_team": "Canada",
                "bookmaker": "testbook",
                "odds_home": 2.2,
                "odds_draw": 3.1,
                "odds_away": 3.5,
                "collected_at": "2026-06-01T12:00:00Z",
                "source_url": "https://example.test/odds",
            }
        ]
    ).to_csv(csv, index=False)
    draft = tmp_path / "draft.csv"
    pd.DataFrame([{"home_team": "Mexico", "away_team": "Canada"}]).to_csv(draft, index=False)

    normalized, audit = validate_and_normalize_quick_capture(csv, draft_matches_path=draft)

    assert len(normalized) == 1
    assert normalized.iloc[0]["source"] == "manual_quick_capture"
    assert normalized.iloc[0]["overround_check"] > 1.0
    assert "accepted" in set(audit["status"])


def test_manual_quick_capture_invalid_odds_fails(tmp_path) -> None:
    csv = tmp_path / "worldcup_1x2_quick_capture.csv"
    pd.DataFrame(
        [
            {
                "match_date": "2026-06-11",
                "home_team": "Mexico",
                "away_team": "Canada",
                "bookmaker": "testbook",
                "odds_home": 1.0,
                "odds_draw": 3.1,
                "odds_away": 3.5,
                "collected_at": "2026-06-01T12:00:00Z",
                "source_url": "https://example.test/odds",
            }
        ]
    ).to_csv(csv, index=False)

    with pytest.raises(ValueError, match="invalid_or_missing_1x2_odds"):
        validate_and_normalize_quick_capture(csv, draft_matches_path=tmp_path / "missing.csv")


def test_manual_quick_capture_club_team_is_excluded(tmp_path) -> None:
    csv = tmp_path / "worldcup_1x2_quick_capture.csv"
    pd.DataFrame(
        [
            {
                "match_date": "2026-06-11",
                "home_team": "Arsenal",
                "away_team": "Chelsea",
                "bookmaker": "testbook",
                "odds_home": 2.0,
                "odds_draw": 3.2,
                "odds_away": 3.8,
                "collected_at": "2026-06-01T12:00:00Z",
                "source_url": "https://example.test/odds",
            }
        ]
    ).to_csv(csv, index=False)

    normalized, audit = validate_and_normalize_quick_capture(csv, draft_matches_path=tmp_path / "missing.csv")

    assert normalized.empty
    assert "possible_club_team" in set(audit["reason"])


def test_build_feature_store_includes_quick_capture(tmp_path) -> None:
    manual_dir = tmp_path / "manual_exports"
    manual_dir.mkdir()
    pd.DataFrame(
        [
            {
                "source": "manual_quick_capture",
                "match_date": "2026-06-11",
                "competition": "FIFA World Cup 2026",
                "home_team_raw": "Mexico",
                "away_team_raw": "Canada",
                "bookmaker": "testbook",
                "market": "1x2",
                "odds_type": "current_snapshot",
                "odds_home": 2.2,
                "odds_draw": 3.1,
                "odds_away": 3.5,
                "collected_at": "2026-06-01T12:00:00Z",
            }
        ]
    ).to_csv(manual_dir / "normalized_worldcup_1x2_quick_capture.csv", index=False)

    raw, _warnings, audit = load_international_adapter_outputs(tmp_path)
    store = canonicalize_worldcup_odds(raw)

    assert "manual_quick_capture" in set(raw["source"])
    assert int((store["market"] == "1x2").sum()) == 1
    assert not audit.empty


def test_possible_club_detector_does_not_mark_united_states() -> None:
    assert detect_possible_club_team("United States")[0] is False
    assert detect_possible_club_team("Manchester United")[0] is True


def test_candidate_report_does_not_declare_bets() -> None:
    report = render_candidate_report(pd.DataFrame(), odds_rows=0, prediction_rows=0)

    assert "not realized edge" in report
    assert "No candidate rows" in report


def test_no_source_with_zero_rows_declares_edge() -> None:
    report = render_candidate_report(pd.DataFrame(), odds_rows=0, prediction_rows=10)

    assert "diagnostic_only" in report
    assert "not realized edge" in report


def test_ev_candidates_report_generates_with_current_odds_rows() -> None:
    rows = _candidate_rows_for_report()

    report = render_candidate_report(rows, odds_rows=1, prediction_rows=1)

    assert "current_snapshot" in report
    assert "paper tracking" in report
    assert "not realized edge" in report
    assert "source_quality_score" in report


def test_paper_tracking_seed_generated_without_results() -> None:
    paper = build_paper_tracking_seed(_candidate_rows_for_report())

    assert len(paper) == 1
    assert paper.iloc[0]["clv_status"] == "not_started"
    assert paper.iloc[0]["result_status"] == "pending"


def test_current_snapshot_report_does_not_declare_realized_edge() -> None:
    report = render_candidate_report(_candidate_rows_for_report(), odds_rows=1, prediction_rows=1)

    assert "realized edge" in report
    assert "preliminary signal" not in report


def test_captcha_login_page_produces_manual_export_needed() -> None:
    _frame, audit = normalize_oddsportal_html("<html><body>captcha login required</body></html>")

    assert audit.iloc[0]["audit_reason"] == MANUAL_EXPORT_NEEDED


def test_no_production_endpoint_touched_by_p2d_scripts() -> None:
    scripts = [
        Path("scripts/odds/fetch_betexplorer_worldcup_2026_odds.py"),
        Path("scripts/odds/fetch_oddsportal_worldcup_2026_odds.py"),
        Path("scripts/odds/fetch_1xbet_worldcup_2026_snapshot.py"),
        Path("scripts/odds/import_worldcup_1x2_quick_capture.py"),
    ]
    text = "\n".join(path.read_text(encoding="utf-8") for path in scripts)

    assert "/predict/match" not in text
    assert "place_bet" not in text
    assert "betslip" not in text


def test_robots_blocked_source_classified_blocked() -> None:
    status = classify_discovery_result(
        {
            "requires_login": False,
            "requires_api_key": False,
            "robots_allowed": False,
            "warnings": [],
            "allowed_modes": ["html_table"],
        }
    )

    assert status == "blocked_or_disallowed"


def _candidate_rows_for_report() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "match_id": 49406,
                "match_date": "2026-06-11",
                "home_team": "Mexico",
                "away_team": "Canada",
                "outcome": "home",
                "bookmaker": "1xbet",
                "source": "1xbet",
                "odds_taken": 2.2,
                "model_prob": 0.52,
                "market_prob_novig": 0.45,
                "edge_prob": 0.07,
                "ev": 0.144,
                "candidate_flag": True,
                "has_result": False,
                "clv_status": "missing_closing_odds",
                "odds_type": "current_snapshot",
                "collected_at": "2026-06-28T12:00:00Z",
                "source_quality_score": 0.6,
                "diagnostic_only": True,
            }
        ]
    )
