from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import pytest

from scripts.update_worldcup_results_from_open_data import (
    OUTPUT_COLUMNS,
    parse_wikipedia_worldcup_html,
    validate_open_results,
)


def test_wikipedia_open_data_parser_extracts_real_scores() -> None:
    html = """
    <html>
      <body>
        <table>
          <tr><th>Date</th><th>Match</th><th>Venue</th></tr>
          <tr>
            <td>11 June 2026</td>
            <td>Mexico 2-1 South Africa</td>
            <td>Mexico City Stadium</td>
          </tr>
          <tr>
            <td>11 June 2026</td>
            <td>Korea Republic 0-0 Czechia</td>
            <td>Estadio Guadalajara</td>
          </tr>
        </table>
      </body>
    </html>
    """

    rows = parse_wikipedia_worldcup_html(html, source_url="unit-test")

    assert len(rows) == 2
    mexico = next(row for row in rows if row["home_team"] == "Mexico")
    assert mexico["away_team"] == "South Africa"
    assert mexico["home_score"] == 2
    assert mexico["away_score"] == 1
    assert mexico["match_date"] == "2026-06-11"
    assert mexico["source"] == "wikipedia_open_data"


def test_wikipedia_open_data_parser_extracts_stadium_and_scorers_from_footballbox() -> None:
    html = """
    <html>
      <body>
        <div class="footballbox">
          <div class="fleft">
            <time>
              <div class="fdate">June 11, 2026<span class="bday dtstart published updated itvstart">2026-06-11</span></div>
            </time>
          </div>
          <table class="fevent">
            <tbody>
              <tr>
                <th class="fhome"><span itemprop="name"><a>Mexico</a></span></th>
                <th class="fscore"><a>2-0</a></th>
                <th class="faway"><span itemprop="name"><a>South Africa</a></span></th>
              </tr>
              <tr class="fgoals">
                <td class="fhgoal">
                  <ul>
                    <li><a>Quinones</a> <span>9'</span></li>
                    <li><a>Jimenez</a> <span>67'</span></li>
                  </ul>
                </td>
                <td>Report</td>
                <td class="fagoal"></td>
              </tr>
            </tbody>
          </table>
          <div class="fright">
            <div itemprop="location"><span itemprop="name address"><a>Estadio Azteca</a>, <a>Mexico City</a></span></div>
          </div>
        </div>
      </body>
    </html>
    """

    rows = parse_wikipedia_worldcup_html(html, source_url="unit-test")

    assert len(rows) == 1
    row = rows[0]
    assert row["home_team"] == "Mexico"
    assert row["away_team"] == "South Africa"
    assert row["home_score"] == 2
    assert row["away_score"] == 0
    assert row["venue"] == "Estadio Azteca, Mexico City"
    assert row["home_scorers"] == "Quinones 9'; Jimenez 67'"
    assert row["away_scorers"] is None


def test_wikipedia_open_data_parser_ignores_long_non_match_tables() -> None:
    html = """
    <html>
      <body>
        <table>
          <tr>
            <th>Team</th><th>Pts</th><th>Notes</th><th>Last</th><th>Next</th>
          </tr>
          <tr>
            <td>South Africa</td>
            <td>1-2</td>
            <td>Table metadata, not a match row</td>
            <td>Korea Republic</td>
            <td>Estadio Akron</td>
          </tr>
        </table>
      </body>
    </html>
    """

    rows = parse_wikipedia_worldcup_html(html, source_url="unit-test")

    assert rows == []


def test_wikipedia_open_data_parser_matches_footballbox_teams_only() -> None:
    html = """
    <html>
      <body>
        <div class="footballbox">
          <p>Adjacent fixture text: South Africa v Korea Republic</p>
          <table class="fevent">
            <tbody>
              <tr>
                <th class="fhome"><span itemprop="name"><a>Korea Republic</a></span></th>
                <th class="fscore"><a>2-1</a></th>
                <th class="faway"><span itemprop="name"><a>Czechia</a></span></th>
              </tr>
              <tr class="fgoals">
                <td class="fhgoal">
                  <ul><li><a>Hwang In-beom</a> <span>67'</span></li></ul>
                </td>
                <td>Report</td>
                <td class="fagoal"><a>Krejci</a> <span>12'</span></td>
              </tr>
            </tbody>
          </table>
          <div itemprop="location"><span itemprop="name address"><a>Estadio Akron</a>, <a>Zapopan</a></span></div>
        </div>
      </body>
    </html>
    """

    rows = parse_wikipedia_worldcup_html(html, source_url="unit-test")

    assert len(rows) == 1
    row = rows[0]
    assert row["home_team"] == "Korea Republic"
    assert row["away_team"] == "Czechia"
    assert row["home_score"] == 2
    assert row["away_score"] == 1
    assert row["away_scorers"] == "Krejci 12'"


def test_wikipedia_open_data_parser_matches_ivory_coast_alias() -> None:
    html = """
    <html>
      <body>
        <div class="footballbox">
          <table class="fevent">
            <tbody>
              <tr>
                <th class="fhome"><span itemprop="name"><a>Ivory Coast</a></span></th>
                <th class="fscore"><a>2-1</a></th>
                <th class="faway"><span itemprop="name"><a>Ecuador</a></span></th>
              </tr>
            </tbody>
          </table>
          <div itemprop="location"><span itemprop="name address"><a>Arrowhead Stadium</a>, <a>Kansas City</a></span></div>
        </div>
      </body>
    </html>
    """

    rows = parse_wikipedia_worldcup_html(html, source_url="unit-test")

    assert len(rows) == 1
    row = rows[0]
    assert row["home_team"] == "Côte d'Ivoire"
    assert row["away_team"] == "Ecuador"
    assert row["home_score"] == 2
    assert row["away_score"] == 1


def test_wikipedia_open_data_validation_rejects_result_regression() -> None:
    with TemporaryDirectory() as temp_dir:
        existing_path = Path(temp_dir) / "live_worldcup_open_results.csv"
        existing = pd.DataFrame(
            [
                _open_result_row("WC2026-GA-001", "Mexico", "South Africa", 2, 0),
                _open_result_row("WC2026-GA-002", "Mexico", "Korea Republic", 1, 0),
            ],
            columns=OUTPUT_COLUMNS,
        )
        existing.to_csv(existing_path, index=False)
        current = pd.DataFrame(
            [_open_result_row("WC2026-GA-001", "Mexico", "South Africa", 2, 0)],
            columns=OUTPUT_COLUMNS,
        )

        with pytest.raises(ValueError, match="parse regression"):
            validate_open_results(current, existing_path=existing_path)


def test_wikipedia_open_data_validation_accepts_non_regression() -> None:
    with TemporaryDirectory() as temp_dir:
        existing_path = Path(temp_dir) / "live_worldcup_open_results.csv"
        existing = pd.DataFrame(
            [_open_result_row("WC2026-GA-001", "Mexico", "South Africa", 2, 0)],
            columns=OUTPUT_COLUMNS,
        )
        existing.to_csv(existing_path, index=False)
        current = pd.DataFrame(
            [
                _open_result_row("WC2026-GA-001", "Mexico", "South Africa", 2, 0),
                _open_result_row("WC2026-GA-002", "Mexico", "Korea Republic", 1, 0),
            ],
            columns=OUTPUT_COLUMNS,
        )

        validate_open_results(current, existing_path=existing_path)


def _open_result_row(
    match_id: str,
    home: str,
    away: str,
    home_score: int,
    away_score: int,
) -> dict[str, object]:
    return {
        "match_id": match_id,
        "match_date": "2026-06-11",
        "status": "FT",
        "home_team": home,
        "away_team": away,
        "home_score": home_score,
        "away_score": away_score,
        "tournament": "FIFA World Cup",
        "phase": "Fase de grupos",
        "group_name": "Group A",
        "venue": "Estadio Azteca",
        "home_scorers": None,
        "away_scorers": None,
        "source": "wikipedia_open_data",
        "source_url": "unit-test",
        "updated_at": "2026-06-24T00:00:00+00:00",
    }
