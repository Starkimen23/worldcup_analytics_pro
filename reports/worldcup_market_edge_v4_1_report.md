# World Cup / International Market Edge v4.1

## Executive Summary

Conclusion: **future odds only, no realized backtest**.

- Competition scope: `international`
- Market source: `all`
- No-vig method: `shin`
- diagnostic_only: `True`
- leakage_checks_passed: `True`

This report is offline research. It does not call candidates bets, does not automate betting, and does not change `/predict/match`.

## Data Sources Detected

- `football_data_worldcup`
- `theoddsapi`

## Coverage

| metric | value |
| --- | --- |
| odds_rows_selected | 2099 |
| prediction_matches | 16 |
| joined_matches | 16 |
| joined_opportunities | 48 |
| ev_candidate_count | 19 |
| unmatched_rows | 1002 |
| manual_review_rows | 0 |
| ambiguous_rows | 10 |

## Coverage By Competition

| competition | rows |
| --- | --- |
| FIFA World Cup | 2099 |

## Coverage By Bookmaker

| bookmaker | rows |
| --- | --- |
| football_data_worldcup | 1129 |
| smarkets | 32 |
| matchbook | 32 |
| betfair_ex_uk | 32 |
| betfair_ex_eu | 32 |
| betfair_ex_au | 32 |
| unibet | 16 |
| pmu_fr | 16 |
| virginbet | 16 |
| leovegas | 16 |
| casumo | 16 |
| livescorebet | 16 |
| unibet_nl | 16 |
| leovegas_se | 16 |
| betrivers | 16 |
| grosvenor | 16 |
| unibet_se | 16 |
| tabtouch | 16 |
| unibet_fr | 16 |
| betclic_fr | 16 |
| marathonbet | 16 |
| tipico_de | 16 |
| unibet_uk | 16 |
| betway | 16 |
| betfred_uk | 16 |
| coolbet | 16 |
| mybookieag | 16 |
| betr_au | 16 |
| betright | 16 |
| playup | 16 |
| coral | 16 |
| ladbrokes_uk | 16 |
| betmgm | 16 |
| gtbets | 16 |
| winamax_fr | 16 |
| winamax_de | 16 |
| onexbet | 16 |
| draftkings | 16 |
| sport888 | 16 |
| williamhill | 16 |
| everygame | 16 |
| pinnacle | 16 |
| sportsbet | 16 |
| bovada | 16 |
| fanduel | 16 |
| paddypower | 16 |
| skybet | 16 |
| boylesports | 16 |
| betus | 16 |
| betanysports | 16 |
| betonlineag | 16 |
| codere_it | 15 |
| pointsbetau | 15 |
| betsson | 15 |
| nordicbet | 15 |
| betvictor | 11 |
| tab | 10 |
| betfair_sb_uk | 9 |

## Coverage By Market

| market | rows |
| --- | --- |
| results_only | 1129 |
| 1x2 | 890 |
| h2h_lay | 80 |

## Historical vs Future

| metric | value |
| --- | --- |
| results_available | False |
| future_pre_match_only | True |
| diagnostic_only | True |

## Leakage Checks

- no_results_yet
- sample_insufficient_lt_400_opportunities

## Model Metrics

| metric | value |
| --- | --- |
| number_of_matches | 0 |
| log_loss |  |
| brier_score |  |
| ranked_probability_score |  |
| ece |  |

## Candidate Disagreement

| metric | value |
| --- | --- |
| number_of_opportunities | 48 |
| ev_candidate_count | 19 |
| average_edge_prob | -0.0 |
| average_ev | 0.043271 |

## Realized Backtest

No realized ROI is calculated because the joined odds do not include final results.

## CLV

CLV is not interpreted because valid opening/current vs closing separation was not available.

## Figures

- `reports\figures\worldcup_market_edge_v4_1\ev_candidates.html`

## Interpretation

- `edge_prob` is model probability minus no-vig market probability.
- `EV` is model-estimated expected value at the displayed decimal odds.
- `CLV` is a process metric only when odds taken and closing odds are distinct timestamps.
- `ROI` is shown only for historical rows with final results.
- Current 2026 prices can produce candidates and disagreement, not realized edge.
