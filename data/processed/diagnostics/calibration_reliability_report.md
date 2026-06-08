# Calibration Reliability Report

Reliability buckets were generated for home/team_a win, draw, away/team_b win and max predicted probability.

## Global summary

- Max-probability buckets with data: 7
- Draw buckets with data: 4

Worst global bucket gaps:

- global / draw / 0.30-0.40: n=1, predicted=0.3155, observed=1.0, gap=0.6845
- global / away_win / 0.60-0.70: n=95, predicted=0.648496, observed=0.368421, gap=0.280075
- global / home_win / 0.10-0.20: n=132, predicted=0.150205, observed=0.416667, gap=0.266462
- global / away_win / 0.50-0.60: n=106, predicted=0.543935, observed=0.311321, gap=0.232614
- global / away_win / 0.80-0.90: n=4, predicted=0.82645, observed=1.0, gap=0.17355

Plots generated with a dependency-free PNG writer:

- `plots/reliability_global.png`
- `plots/reliability_xg_segment.png`
- `plots/reliability_fallback_segment.png`
- `plots/reliability_draws.png`

Important caveat: these reliability curves evaluate current static v3.1 probabilities on historical matches. They are useful for calibration diagnosis, but feature snapshots are not fully temporal-safe yet.
