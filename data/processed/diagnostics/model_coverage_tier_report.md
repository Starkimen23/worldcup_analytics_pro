# Model Metrics By Coverage Tier

## Coverage findings

- both_teams_have_xg: n=555, log_loss=0.989434, brier=0.588568.
- no_team_has_xg: n=77, log_loss=0.998061, brier=0.600408.
- both_teams_have_xg_and_market: n=512, log_loss=0.984512, brier=0.586063.
- pure_fallback_v3: n=12, log_loss=0.738126, brier=0.41591.

## Strength findings

- heavy_favorites: n=422, favorite win rate=0.737463, upset rate=0.262537.
- balanced_matchups: n=252, draw rate=0.261905, entropy=1.074672.

Interpretation: compare segment log loss/Brier against global before claiming xG or market value improves predictive quality. Coverage is partial, so segment n matters as much as the metric value.
