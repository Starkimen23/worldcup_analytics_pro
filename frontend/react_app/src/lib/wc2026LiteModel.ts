import liteData from "@/data/wc2026_lite_model.json";
import type { MatchPrediction, Scoreline } from "@/lib/api";

type LiteTeamEntry = {
  name: string;
  elo: number;
  last_date: string;
  matches: number;
  pts10: number;
  gd10: number;
  opp_elo10: number;
  gf_avg: number;
  ga_avg: number;
  rating: number;
  fifa_rank?: number | null;
  conf?: string | null;
  xg_for?: number | null;
  xg_against?: number | null;
};

type LiteModelPayload = {
  schema_version: string;
  feature_store_cutoff: string;
  model_version: string;
  model_name: string;
  temperature: number;
  means: number[];
  stds: number[];
  weights_matrix: number[][];
  poisson: {
    baseline_goals: number;
    attack_weight: number;
    defense_weight: number;
    rating_weight: number;
    min_expected_goals: number;
    max_expected_goals: number;
    min_rating_adjustment: number;
    max_rating_adjustment: number;
    global_avg_goals_for: number;
  };
  teams: Record<string, LiteTeamEntry>;
};

const MODEL = liteData as unknown as LiteModelPayload;

const PRIORITY_TEAMS = [
  "France",
  "Mexico",
  "Argentina",
  "Spain",
  "Brazil",
  "Germany",
  "England",
  "Colombia",
  "Portugal",
  "Netherlands",
  "USA",
  "Canada",
  "Uruguay",
  "Japan",
  "Morocco",
  "Belgium",
  "Croatia",
  "Italy",
  "Switzerland",
  "Ecuador",
  "South Korea",
  "Senegal"
];

export const LITE_SELECTABLE_TEAMS: string[] = (() => {
  const byName = new Map<string, LiteTeamEntry>();
  for (const entry of Object.values(MODEL.teams)) {
    if (entry.matches >= 20) {
      byName.set(entry.name, entry);
    }
  }
  const topByElo = Array.from(byName.values())
    .sort((a, b) => b.elo - a.elo)
    .slice(0, 56)
    .map((t) => t.name);

  const ordered = new Set<string>();
  for (const name of PRIORITY_TEAMS) {
    if (byName.has(name)) ordered.add(name);
  }
  for (const name of topByElo) {
    ordered.add(name);
  }
  return Array.from(ordered);
})();

function normKey(team: string): string {
  return team.trim().toLowerCase();
}

export function getLiteTeamEntry(team: string): LiteTeamEntry | null {
  return MODEL.teams[normKey(team)] || null;
}

function daysSinceLastMatch(lastDate: string): number {
  const parsed = Date.parse(`${lastDate.slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(parsed)) return 30;
  const diffDays = Math.floor((Date.now() - parsed) / 86_400_000);
  return Math.max(0, diffDays);
}

function softmax(logits: number[]): [number, number, number] {
  const maxLogit = Math.max(logits[0], logits[1], logits[2]);
  const e0 = Math.exp(logits[0] - maxLogit);
  const e1 = Math.exp(logits[1] - maxLogit);
  const e2 = Math.exp(logits[2] - maxLogit);
  const sum = e0 + e1 + e2;
  return [e0 / sum, e1 / sum, e2 / sum];
}

function predictOrdered(
  home: LiteTeamEntry,
  away: LiteTeamEntry,
  restHome: number,
  restAway: number,
  neutral = true
): [number, number, number] {
  const homeAdv = neutral ? 0 : 50;
  const raw = [
    (home.elo + homeAdv - away.elo) / 400,
    (home.pts10 - away.pts10) / 30,
    (home.gd10 - away.gd10) / 30,
    (home.opp_elo10 - away.opp_elo10) / 400,
    (Math.log1p(restHome) - Math.log1p(restAway)) / 4,
    neutral ? 1 : 0,
    0,
    0,
    1
  ];

  const standardized = raw.map((val, idx) => (val - MODEL.means[idx]) / MODEL.stds[idx]);
  const xAug = [1, ...standardized];
  const temp = Math.max(MODEL.temperature || 1, 1e-6);

  const logits = [0, 0, 0];
  for (let row = 0; row < xAug.length; row += 1) {
    const w = MODEL.weights_matrix[row];
    logits[0] += xAug[row] * w[0];
    logits[1] += xAug[row] * w[1];
    logits[2] += xAug[row] * w[2];
  }
  return softmax([logits[0] / temp, logits[1] / temp, logits[2] / temp]);
}

function poissonPmf(goals: number, lambda: number): number {
  let fact = 1;
  for (let i = 2; i <= goals; i += 1) fact *= i;
  return (Math.exp(-lambda) * Math.pow(lambda, goals)) / fact;
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

export function predictMatchLite(teamA: string, teamB: string): MatchPrediction & {
  elo_team_a: number;
  elo_team_b: number;
  pts10_team_a: number;
  pts10_team_b: number;
  defense_score_a: number;
  defense_score_b: number;
  form_score_a: number;
  form_score_b: number;
  elo_score_a: number;
  elo_score_b: number;
  latency_ms: number;
} {
  const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
  const stateA = getLiteTeamEntry(teamA) || {
    name: teamA,
    elo: 1500,
    last_date: "2026-06-01",
    matches: 0,
    pts10: 0,
    gd10: 0,
    opp_elo10: 1500,
    gf_avg: 1.28,
    ga_avg: 1.28,
    rating: 50
  };
  const stateB = getLiteTeamEntry(teamB) || {
    name: teamB,
    elo: 1500,
    last_date: "2026-06-01",
    matches: 0,
    pts10: 0,
    gd10: 0,
    opp_elo10: 1500,
    gf_avg: 1.28,
    ga_avg: 1.28,
    rating: 50
  };

  const restA = daysSinceLastMatch(stateA.last_date);
  const restB = daysSinceLastMatch(stateB.last_date);

  const probsAB = predictOrdered(stateA, stateB, restA, restB, true);
  const probsBA = predictOrdered(stateB, stateA, restB, restA, true);

  const rawA = (probsAB[0] + probsBA[2]) / 2;
  const rawD = (probsAB[1] + probsBA[1]) / 2;
  const rawB = (probsAB[2] + probsBA[0]) / 2;
  const sum = rawA + rawD + rawB;

  const probA = Number((rawA / sum).toFixed(4));
  const probDraw = Number((rawD / sum).toFixed(4));
  const probB = Number((rawB / sum).toFixed(4));

  const p = MODEL.poisson;
  const globalAvg = p.global_avg_goals_for || p.baseline_goals;
  const atkA = Math.max(stateA.gf_avg || globalAvg, 0.01) / globalAvg;
  const atkB = Math.max(stateB.gf_avg || globalAvg, 0.01) / globalAvg;
  const defA = Math.max(stateA.ga_avg || globalAvg, 0.01) / globalAvg;
  const defB = Math.max(stateB.ga_avg || globalAvg, 0.01) / globalAvg;
  const ratingDiff = (stateA.rating || 50) - (stateB.rating || 50);

  const adjA = clamp(1 + (ratingDiff / 100) * p.rating_weight, p.min_rating_adjustment, p.max_rating_adjustment);
  const adjB = clamp(1 + (-ratingDiff / 100) * p.rating_weight, p.min_rating_adjustment, p.max_rating_adjustment);

  const xgA = Number(
    clamp(
      p.baseline_goals * Math.pow(atkA, p.attack_weight) * Math.pow(defB, p.defense_weight) * adjA,
      p.min_expected_goals,
      p.max_expected_goals
    ).toFixed(4)
  );
  const xgB = Number(
    clamp(
      p.baseline_goals * Math.pow(atkB, p.attack_weight) * Math.pow(defA, p.defense_weight) * adjB,
      p.min_expected_goals,
      p.max_expected_goals
    ).toFixed(4)
  );

  const topScorelines: Scoreline[] = [];
  for (let ga = 0; ga <= 5; ga += 1) {
    const pa = poissonPmf(ga, xgA);
    for (let gb = 0; gb <= 5; gb += 1) {
      topScorelines.push({
        scoreline: `${ga}-${gb}`,
        team_a_goals: ga,
        team_b_goals: gb,
        probability: Number((pa * poissonPmf(gb, xgB)).toFixed(4))
      });
    }
  }
  topScorelines.sort((x, y) => y.probability - x.probability);

  const t1 = typeof performance !== "undefined" ? performance.now() : Date.now();

  return {
    team_a: stateA.name,
    team_b: stateB.name,
    prob_team_a_win: probA,
    prob_draw: probDraw,
    prob_team_b_win: probB,
    expected_goals_team_a: xgA,
    expected_goals_team_b: xgB,
    total_expected_goals: Number((xgA + xgB).toFixed(4)),
    most_likely_score: topScorelines[0]?.scoreline || "1-1",
    top_scorelines: topScorelines.slice(0, 5),
    model_version: MODEL.model_version,
    model_name: MODEL.model_name,
    temperature: MODEL.temperature,
    elo_team_a: stateA.elo,
    elo_team_b: stateB.elo,
    pts10_team_a: stateA.pts10,
    pts10_team_b: stateB.pts10,
    elo_score_a: Math.round(clamp((stateA.elo - 1350) / 8.5, 25, 98)),
    elo_score_b: Math.round(clamp((stateB.elo - 1350) / 8.5, 25, 98)),
    form_score_a: Math.round(clamp((stateA.pts10 / 30) * 100, 20, 98)),
    form_score_b: Math.round(clamp((stateB.pts10 / 30) * 100, 20, 98)),
    defense_score_a: Math.round(clamp(100 - stateA.ga_avg * 26, 30, 96)),
    defense_score_b: Math.round(clamp(100 - stateB.ga_avg * 26, 30, 96)),
    latency_ms: Math.max(0.1, Number((t1 - t0).toFixed(2)))
  };
}
