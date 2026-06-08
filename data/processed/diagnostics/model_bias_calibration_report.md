# Model Bias And Calibration Report

## Bias checks

- Average predicted draw probability: 0.2250
- Actual draw rate: 0.2220
- Predicted draw as top class rate: 0.0000
- Draw probability bias (predicted - observed): 0.0030
- Global exact-result accuracy: 0.5239
- Favorite win rate in non-draw outcomes: 0.6733
- Average max predicted probability: 0.5582
- Max-probability minus exact-result accuracy: 0.0343
- Favorite confidence diagnosis: mild exact-result overconfidence
- Draw diagnosis: subestima empates como clase ganadora

## Coverage bias

- Enriched both xG+market: n=512, log_loss=0.984512, brier=0.586063.
- Pure fallback v3: n=12, log_loss=0.738126, brier=0.41591.
- both_teams_have_xg: n=555, log_loss=0.989434, brier=0.588568.
- no_team_has_xg: n=77, log_loss=0.998061, brier=0.600408.
- both_teams_have_market: n=745, log_loss=0.962393, brier=0.571814.
- one_team_has_market: n=202, log_loss=1.1268, brier=0.682363.
- xG diagnosis: xG-covered matchups have better Log Loss/Brier than no-xG matchups.
- fallback diagnosis: no evidence fallback drags aggregate metrics, but n is too small for a strong claim.

## Strength bias

- Heavy favorites: n=422, upset_rate=0.262537, avg_max_prob=0.665127.
- Balanced matchups: n=252, draw_rate=0.261905, avg_entropy=1.074672.
- Heavy favorites are overconfident as exact 1X2 predictions when average max probability is materially above their accuracy; they can still win often in non-draw outcomes.
- Balanced matches are not too sharp; entropy is high and average max probability is low.

## Recommendations

- Do not change production weights from this audit alone.
- Test a draw adjustment and global temperature scaling in shadow mode; only promote if log loss and Brier improve in expanding and recent-era windows.
- Avoid segment calibrators when segment train count is small; fallback/enriched calibration needs guardrails.
- Do not claim xG improves all teams; use coverage-aware claims only.
- Do not apply a fallback-only calibrator yet; pure fallback sample size is too small.
- Build rolling FIFA/xG/market snapshots before claiming leakage-free temporal performance.
