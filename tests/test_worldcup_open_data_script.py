from scripts.update_worldcup_results_from_open_data import parse_wikipedia_worldcup_html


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
