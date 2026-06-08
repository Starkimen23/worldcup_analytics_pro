# Model Card: DraftAnalytica WC2026 v3.2 Audit

## Architecture

Production remains v3.1: weighted rating features plus Poisson 1X2 probabilities. v3.2 is an audit/wrapper layer with standardized prediction metadata, uncertainty, data freshness and monitoring.

## Version history

- v3.1: base_v3=0.78, xG=0.14, market=0.08.
- v3.2 audit: no production weight change; no calibrator passed robust gates.

## Data sources

FIFA/rating artifacts, StatsBomb Open Data xG where available, dcaribou/transfermarkt-derived market values, local WC2026 official groups.

## Known limitations

- Current snapshots still limit strict historical claims.
- xG coverage is partial.
- Draws are not selected as top class by argmax, even when draw probability is meaningful.
- Draw post-processing was evaluated without weight changes; no requested strategy met draw_F1, Brier and ECE gates together.
- Fallback-only validation sample is small.

## Intended use

Probabilistic football analytics for WC2026 exploration. Not betting advice.

## v3.2 decisions

- Calibration accepted: False
- Draw baseline documented: yes.
- Heavy favorite adjustment promoted: False
- WC2026 team coverage rows: 48
- Simulation rows: 48
