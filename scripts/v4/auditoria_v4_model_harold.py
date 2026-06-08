from backend.services.simulation_service import predict_match
from backend.services.model_service import ENSEMBLE_V31_MODEL_VERSION

payload = predict_match("France", "Spain", model_version=ENSEMBLE_V31_MODEL_VERSION)

print("=== KEYS ===")
for k in sorted(payload.keys()):
    print(k)

print("\n=== SELECTED PAYLOAD ===")
important = [
    "team_a",
    "team_b",
    "prob_team_a_win",
    "prob_draw",
    "prob_team_b_win",
    "expected_goals_team_a",
    "expected_goals_team_b",
    "estimated_xg_team_a",
    "estimated_xg_team_b",
    "most_likely_score",
    "top_scorelines",
    "score_matrix",
    "model_name",
    "model_version",
    "rating_column_used",
    "methodology",
    "methodology_note",
    "disclaimer",
    "explanation_bullets",
    "team_a_enrichment",
    "team_b_enrichment",
]
for k in important:
    v = payload.get(k)
    if k in {"score_matrix", "top_scorelines"} and isinstance(v, list):
        print(f"{k}: list[{len(v)}] first={v[:3]}")
    else:
        print(f"{k}: {v}")