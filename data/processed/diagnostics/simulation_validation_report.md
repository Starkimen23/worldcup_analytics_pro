# Simulation Validation Report

Validated matchups: 5

Findings:

- No critical probability-sum issue found in sampled matchups.

Checks performed:

- 1X2 probabilities sum to approximately 1.
- score_matrix rows exist and use the same scoreline fields consumed by the heatmap.
- draw probabilities are recorded for review.
- total expected goals are bounded by PoissonGoalModel caps.
- tail probability from max_goals truncation is estimated.

Limitations:

- This is a deterministic sample validation, not exhaustive over all team pairs.
- Score matrix probabilities in API payload are rounded, so sums can be slightly below 1.
