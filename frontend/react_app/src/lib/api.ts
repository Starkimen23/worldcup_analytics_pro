import {
  API_BASE_URL,
  DEFAULT_MODEL_VERSION,
  MATCH_PREDICTOR_MODEL_VERSION,
  SCORELINE_MODEL_VERSION,
  TOURNAMENT_MODEL_VERSION,
  TOURNAMENT_SIMULATION_MODE
} from "@/lib/constants";
import { getStoredToken } from "@/lib/auth";
import { logApiDiagnostic } from "@/lib/apiConfig";

export type RankingRow = {
  team_name?: string;
  model_team_name?: string;
  model_score_v3?: number;
  model_score_v3_rank?: number;
  model_score_v3_status?: string;
  model_score_v31?: number;
  model_score_v31_rank?: number;
  model_score_v31_status?: string;
  advanced_signal_component?: number;
  fifa_rank?: number;
  fifa_points?: number;
  fifa_confederation?: string;
  fifa_team_name?: string;
  elo_rating?: number;
  elo_rank?: number;
  model_score_v2?: number;
  model_score_v2_status?: string;
  ranking_score?: number;
  sample_size_label?: string;
  fifa_component?: number;
  recent_xg_score?: number;
  market_value_score?: number;
  xg_for_per_match?: number;
  xg_against_per_match?: number;
  xg_diff_per_match?: number;
  shots_for_per_match?: number;
  goals_for_per_match?: number;
  xg_matches?: number;
  squad_market_value_eur?: number;
  top26_market_value_eur?: number;
  avg_player_market_value_eur?: number;
  median_player_market_value_eur?: number;
  players_with_market_value?: number;
  xg_source?: string;
  market_source?: string;
  enrichment_coverage_score?: number;
  elo_component?: number;
  historical_component?: number;
  reliability_component?: number;
  data_quality_component?: number;
};

export type OfficialGroupsResponse = {
  groups: Record<string, unknown>[];
  teams: Record<string, unknown>[];
  validation?: Record<string, unknown>;
  source_file?: string;
};

export type Wc2026ResultMatch = {
  match_id?: string | null;
  fixture_id?: string | number | null;
  datetime?: string | null;
  date?: string | null;
  time?: string | null;
  home_team: string;
  away_team: string;
  home_score?: number | null;
  away_score?: number | null;
  score?: string | null;
  status: "pending" | "live" | "final" | string;
  status_label?: string;
  phase?: string | null;
  group_name?: string | null;
  venue?: string | null;
  stadium?: string | null;
  home_scorers?: string | null;
  away_scorers?: string | null;
  source?: string | null;
  updated_at?: string | null;
  advanced_stats?: Record<string, unknown>;
};

export type Wc2026ResultsResponse = {
  matches: Wc2026ResultMatch[];
  count: number;
  sources?: Record<string, number>;
  disclaimer?: string;
};

export type RoundOf32Response = {
  qualified_teams: Record<string, unknown>[];
  round_of_32: Record<string, unknown>[];
  count: number;
  source_file?: string;
  disclaimer?: string;
  validation?: RoundOf32Validation;
};

export type RoundOf32Validation = {
  is_valid: boolean;
  qualified_count: number;
  round_of_32_match_count: number;
  expected_qualified_count: number;
  expected_match_count: number;
  unresolved_match_ids: string[];
  duplicate_teams: string[];
  duplicate_slots: string[];
  missing_slots: string[];
};

export type ApiHealth = {
  status?: string;
  project?: string;
  version?: string;
  engine?: string;
  environment?: string;
  timestamp?: string;
};

export type MatchPrediction = {
  team_a: string;
  team_b: string;
  expected_goals_team_a: number;
  expected_goals_team_b: number;
  expected_goals_team_a_model?: number;
  expected_goals_team_b_model?: number;
  total_expected_goals: number;
  prob_team_a_win: number;
  prob_draw: number;
  prob_team_b_win: number;
  most_likely_score?: string;
  most_common_scoreline?: string;
  top_scorelines?: Scoreline[];
  score_matrix?: Scoreline[];
  team_a_enrichment?: TeamEnrichment;
  team_b_enrichment?: TeamEnrichment;
  estimated_xg_team_a?: number;
  estimated_xg_team_b?: number;
  explanation_bullets?: string[];
  methodology_disclaimer?: string;
  model_version?: string;
  "1x2_model_version"?: string;
  scoreline_model_version?: string;
  goal_model_version?: string;
  base_poisson_model_version?: string;
  p3g_source_model_version?: string;
  over_under_model_version?: string;
  goal_derived_1x2?: Record<string, number>;
  goal_derived_1x2_usage?: string;
  over_under?: Record<string, number>;
  prob_over_2_5?: number;
  prob_under_2_5?: number;
  scoreline_matrix_source?: string;
  model_name?: string;
  model_family?: string;
  probability_mode?: string;
  temperature?: number;
  forecast_date?: string;
  wc2026_live_overlay?: Record<string, unknown>;
  v4_features?: Record<string, unknown>;
  v4_feature_summary?: string[];
  rating_column_used?: string;
  rating_value_team_a?: number;
  rating_value_team_b?: number;
  disclaimer?: string;
};

export type TeamEnrichment = {
  team?: string;
  team_normalized?: string;
  has_xg?: boolean;
  xg_for_per_match?: number;
  xg_against_per_match?: number;
  xg_diff_per_match?: number;
  shots_for_per_match?: number;
  goals_for_per_match?: number;
  xg_matches?: number;
  has_market_value?: boolean;
  squad_market_value_eur?: number;
  top26_market_value_eur?: number;
  avg_player_market_value_eur?: number;
  median_player_market_value_eur?: number;
  players_with_market_value?: number;
  xg_source?: string;
  market_source?: string;
  last_updated?: string;
  recent_xg_score?: number;
  market_value_score?: number;
};

export type Scoreline = {
  scoreline: string;
  team_a_goals?: number;
  team_b_goals?: number;
  probability: number;
};

export type SimulationSummary = MatchPrediction & {
  avg_total_goals_simulated?: number;
  avg_goals_team_a_simulated?: number;
  avg_goals_team_b_simulated?: number;
  prob_over_2_5?: number;
  prob_under_2_5?: number;
  prob_both_teams_score?: number;
  most_common_scoreline?: string;
};

export type WorldCupSummary = {
  n_tournaments?: number;
  model_version?: string;
  "1x2_model_version"?: string;
  scoreline_model_version?: string;
  goal_model_version?: string;
  base_poisson_model_version?: string;
  tournament_engine_version?: string;
  simulation_mode?: string;
  as_of?: string;
  engine?: string;
  sampling_mode?: string;
  effective_sampling_mode?: string;
  calibration_mode?: string;
  rating_column_used?: string;
  most_common_champion?: string;
  champion_probabilities?: Record<string, number>;
  final_probabilities?: Record<string, number>;
  final_appearance_probabilities?: Record<string, number>;
  semifinal_probabilities?: Record<string, number>;
  semifinal_appearance_probabilities?: Record<string, number>;
  quarterfinal_probabilities?: Record<string, number>;
  quarterfinal_appearance_probabilities?: Record<string, number>;
  round_of_32_probabilities?: Record<string, number>;
  round_of_16_probabilities?: Record<string, number>;
  group_winner_probabilities?: Record<string, number>;
  group_runner_up_probabilities?: Record<string, number>;
  group_third_place_probabilities?: Record<string, number>;
  group_elimination_probabilities?: Record<string, number>;
  best_third_place_probabilities?: Record<string, number>;
  average_points_by_team?: Record<string, number>;
  average_goal_difference_by_team?: Record<string, number>;
  latest_group_standings?: Record<string, unknown>[];
  latest_knockout_results?: Record<string, unknown>[];
  latest_third_place_ranking?: Record<string, unknown>[];
  latest_champion_path?: Record<string, unknown>[];
  sample_tournament?: TournamentOnceSummary;
  runtime_stats?: RuntimeStats;
  bracket_note?: string;
  disclaimer?: string;
};

export type RuntimeStats = {
  performance_backend_requested?: string;
  performance_backend_used?: string;
  gpu_available?: boolean;
  gpu_name?: string | null;
  cuda_available?: boolean;
  n_tournaments?: number;
  n_match_simulations?: number;
  batch_size?: number;
  elapsed_seconds?: number;
  tournaments_per_second?: number;
  average_seconds_per_tournament?: number;
  group_stage_seconds?: number;
  bracket_seconds?: number;
  memory_strategy?: string;
  engine?: string;
  sampling_mode?: string;
  effective_sampling_mode?: string;
  calibration_mode?: string;
  cache_size?: number;
  max_goals?: number;
  n_match_simulations_note?: string;
  n_match_simulations_requested?: number;
};

export type SystemRuntime = {
  cpu_logical_cores?: number;
  cpu_physical_cores?: number | null;
  gpu_available?: boolean;
  gpu_name?: string | null;
  cuda_available?: boolean;
  cupy_available?: boolean;
  torch_cuda_available?: boolean;
  nvidia_smi_available?: boolean;
  recommended_backend?: string;
  python_version?: string;
  platform?: string;
};

export type DataCatalogResponse = {
  datasets: Record<string, unknown>[];
  integrity?: Record<string, unknown>;
  allowlist_note?: string;
};

export type DataTableResponse = {
  table_name: string;
  page: number;
  page_size: number;
  total_rows: number;
  filtered_rows: number;
  columns: string[];
  rows: Record<string, unknown>[];
};

export type DataTableSchemaResponse = {
  table_name: string;
  rows: number;
  columns: Record<string, unknown>[];
};

export type SummaryTableResponse = {
  rows: Record<string, unknown>[];
  columns: string[];
  total_rows: number;
  filtered_rows: number;
  page: number;
  page_size: number;
  scoreline_source?: string;
  position_source?: string;
  missing_fields_note?: string;
};

export type PlayerDetailResponse = {
  player: Record<string, unknown>;
  goals: Record<string, unknown>[];
  matches: Record<string, unknown>[];
  coverage_note?: string;
};

export type TournamentOnceSummary = {
  model_version?: string;
  "1x2_model_version"?: string;
  scoreline_model_version?: string;
  goal_model_version?: string;
  base_poisson_model_version?: string;
  rating_column_used?: string;
  sampling_mode?: string;
  effective_sampling_mode?: string;
  calibration_mode?: string;
  groups?: Record<string, unknown>[];
  group_matches?: Record<string, unknown>[];
  group_standings?: Record<string, unknown>[];
  third_place_table?: Record<string, unknown>[];
  qualified_teams?: Record<string, unknown>[];
  eliminated_teams?: Record<string, unknown>[];
  round_of_32?: Record<string, unknown>[];
  round_of_16?: Record<string, unknown>[];
  quarterfinals?: Record<string, unknown>[];
  semifinals?: Record<string, unknown>[];
  final?: Record<string, unknown>[];
  champion?: string;
  runner_up?: string;
  champion_path?: Record<string, unknown>[];
  tournament_summary?: Record<string, unknown>;
  disclaimer?: string;
};

export type BillingStatus = {
  user_id?: string;
  username?: string;
  display_name?: string;
  role?: string;
  plan?: string;
  plan_status?: string;
  has_pro_access?: boolean;
  access_expires_at?: string | null;
  billing_enabled?: boolean;
};

export type CheckoutSessionResponse = {
  url: string;
  session_id: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(getStoredToken() ? { Authorization: `Bearer ${getStoredToken()}` } : {}),
        ...(init?.headers || {})
      },
      cache: "no-store"
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    logApiDiagnostic("fetch_error", { path, url, error });
    throw new Error(`No se pudo conectar con FastAPI en ${API_BASE_URL}. Verifica backend, CORS y NEXT_PUBLIC_API_BASE_URL.`);
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch {
      // Keep HTTP status text.
    }
    logApiDiagnostic("http_error", { path, url, status: response.status });
    throw new Error(`API ${response.status}: ${detail}`);
  }
  return response.json() as Promise<T>;
}

export async function getHealth() {
  return request<ApiHealth>("/health");
}

export async function getRankings(limit = 200, eligibleOnly = false) {
  return request<{ rankings: RankingRow[]; count: number; disclaimer?: string }>(
    `/rankings/model?limit=${limit}&eligible_only=${eligibleOnly}`
  );
}

export async function predictMatch(payload: {
  team_a: string;
  team_b: string;
  model_version?: string;
  prediction_mode?: string;
  forecast_date?: string;
  live_overlay_enabled?: boolean;
}, signal?: AbortSignal) {
  return request<MatchPrediction>("/predict/match", {
    method: "POST",
    signal,
    body: JSON.stringify({ model_version: MATCH_PREDICTOR_MODEL_VERSION, ...payload })
  });
}

export async function simulateMatch(payload: {
  team_a: string;
  team_b: string;
  n_simulations?: number;
  random_seed?: number;
  model_version?: string;
  performance_backend?: string;
}, signal?: AbortSignal) {
  return request<SimulationSummary>("/simulate/match", {
    method: "POST",
    signal,
    body: JSON.stringify({
      n_simulations: 1000,
      random_seed: 42,
      model_version: SCORELINE_MODEL_VERSION,
      ...payload
    })
  });
}

export async function simulateWorldCupOfficial(payload: {
  n_tournaments?: number;
  n_match_simulations?: number;
  random_seed?: number;
  model_version?: string;
  performance_backend?: string;
  batch_size?: number;
  sampling_mode?: string;
  calibration_mode?: string;
  engine?: string;
  max_goals?: number;
  simulation_mode?: string;
  as_of?: string;
}, signal?: AbortSignal) {
  return request<WorldCupSummary>("/simulate/world-cup-2026/official", {
    method: "POST",
    signal,
    body: JSON.stringify({
      n_tournaments: 1000,
      n_match_simulations: 1000,
      random_seed: 42,
      model_version: TOURNAMENT_MODEL_VERSION,
      performance_backend: "auto",
      batch_size: 500,
      sampling_mode: "monte_carlo",
      calibration_mode: "fifa_strict",
      engine: "fast",
      max_goals: 10,
      simulation_mode: TOURNAMENT_SIMULATION_MODE,
      ...payload
    })
  });
}

export async function simulateOfficialWorldCupMonteCarlo(payload: {
  n_tournaments?: number;
  n_match_simulations?: number;
  random_seed?: number;
  model_version?: string;
  performance_backend?: string;
  batch_size?: number;
  sampling_mode?: string;
  calibration_mode?: string;
  engine?: string;
  max_goals?: number;
  simulation_mode?: string;
  as_of?: string;
}, signal?: AbortSignal) {
  return simulateWorldCupOfficial(payload, signal);
}

export async function simulateOfficialWorldCupOnce(payload: {
  random_seed?: number;
  model_version?: string;
  sampling_mode?: string;
  calibration_mode?: string;
  max_goals?: number;
  simulation_mode?: string;
  as_of?: string;
}, signal?: AbortSignal) {
  return request<TournamentOnceSummary>("/simulate/world-cup-2026/official/once", {
    method: "POST",
    signal,
    body: JSON.stringify({
      random_seed: 42,
      model_version: TOURNAMENT_MODEL_VERSION,
      sampling_mode: "monte_carlo",
      calibration_mode: "fifa_strict",
      max_goals: 10,
      simulation_mode: TOURNAMENT_SIMULATION_MODE,
      ...payload
    })
  });
}

export async function simulateWorldCupSample(payload: {
  n_tournaments?: number;
  n_match_simulations?: number;
  random_seed?: number;
  model_version?: string;
}, signal?: AbortSignal) {
  return request<WorldCupSummary>("/simulate/world-cup-2026/sample", {
    method: "POST",
    signal,
    body: JSON.stringify({
      n_tournaments: 50,
      n_match_simulations: 200,
      random_seed: 42,
      model_version: DEFAULT_MODEL_VERSION,
      ...payload
    })
  });
}

export async function simulateWorldCupCustom(payload: {
  teams: Record<string, unknown>[];
  n_tournaments?: number;
  n_match_simulations?: number;
  random_seed?: number;
  model_version?: string;
}) {
  return request<WorldCupSummary>("/simulate/world-cup-2026/custom", {
    method: "POST",
    body: JSON.stringify({
      n_tournaments: 50,
      n_match_simulations: 200,
      random_seed: 42,
      model_version: DEFAULT_MODEL_VERSION,
      ...payload
    })
  });
}

export async function getDataCatalog() {
  return request<DataCatalogResponse>("/data/catalog");
}

export async function getDataTable(
  tableName: string,
  options: { page?: number; page_size?: number; search?: string; sort_by?: string; sort_dir?: "asc" | "desc" } = {}
) {
  const params = new URLSearchParams();
  params.set("page", String(options.page || 1));
  params.set("page_size", String(options.page_size || 50));
  if (options.search) params.set("search", options.search);
  if (options.sort_by) params.set("sort_by", options.sort_by);
  if (options.sort_dir) params.set("sort_dir", options.sort_dir);
  return request<DataTableResponse>(`/data/table/${encodeURIComponent(tableName)}?${params.toString()}`);
}

export async function getDataTableSchema(tableName: string) {
  return request<DataTableSchemaResponse>(`/data/table/${encodeURIComponent(tableName)}/schema`);
}

export async function getMatchHistory(options: {
  page?: number;
  page_size?: number;
  search?: string;
  tournament?: string;
  team?: string;
  phase?: string;
  result?: string;
  venue?: string;
  year?: string;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
} = {}) {
  const params = new URLSearchParams();
  params.set("page", String(options.page || 1));
  params.set("page_size", String(options.page_size || 50));
  Object.entries(options).forEach(([key, value]) => {
    if (value !== undefined && value !== "" && !["page", "page_size"].includes(key)) params.set(key, String(value));
  });
  return request<SummaryTableResponse>(`/data/matches/summary?${params.toString()}`);
}

export async function getPlayerSummary(options: {
  page?: number;
  page_size?: number;
  search?: string;
  team?: string;
  position?: string;
  tournament?: string;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
} = {}) {
  const params = new URLSearchParams();
  params.set("page", String(options.page || 1));
  params.set("page_size", String(options.page_size || 50));
  Object.entries(options).forEach(([key, value]) => {
    if (value !== undefined && value !== "" && !["page", "page_size"].includes(key)) params.set(key, String(value));
  });
  return request<SummaryTableResponse>(`/data/players/summary?${params.toString()}`);
}

export async function getPlayerDetail(playerId: string) {
  return request<PlayerDetailResponse>(`/data/players/${encodeURIComponent(playerId)}`);
}

export async function getGoalSummary(options: {
  page?: number;
  page_size?: number;
  search?: string;
  team?: string;
  tournament?: string;
} = {}) {
  const params = new URLSearchParams();
  params.set("page", String(options.page || 1));
  params.set("page_size", String(options.page_size || 50));
  Object.entries(options).forEach(([key, value]) => {
    if (value !== undefined && value !== "" && !["page", "page_size"].includes(key)) params.set(key, String(value));
  });
  return request<SummaryTableResponse>(`/data/goals/summary?${params.toString()}`);
}

export async function getEnrichmentStatus() {
  return request<Record<string, unknown>>("/data/enrichment/status");
}

export async function getTeamProfile(team: string) {
  return request<Record<string, unknown>>(`/data/team/${encodeURIComponent(team)}/profile`);
}

export async function getTeamHistoricalProfiles() {
  return request<{ teams: Record<string, unknown>[] }>("/analytics/teams/historical");
}

export async function getOfficialGroups() {
  return request<OfficialGroupsResponse>("/world-cup-2026/official-groups");
}

export async function getOfficialGroupMatches() {
  return request<{ matches: Record<string, unknown>[]; count: number; disclaimer?: string }>(
    "/world-cup-2026/group-matches"
  );
}

export async function getWc2026Results() {
  return request<Wc2026ResultsResponse>("/world-cup-2026/results");
}

export async function getBracketSlots() {
  return request<{
    bracket_slots: Record<string, unknown>[];
    validation?: Record<string, unknown>;
    disclaimer?: string;
  }>("/world-cup-2026/bracket-slots");
}

export async function getRoundOf32Bracket() {
  return request<RoundOf32Response>("/world-cup-2026/round-of-32");
}

export async function getSystemRuntime() {
  return request<SystemRuntime>("/system/runtime");
}

export async function createCheckoutSession() {
  return request<CheckoutSessionResponse>("/billing/create-checkout-session", {
    method: "POST",
    body: JSON.stringify({})
  });
}

export async function getBillingStatus() {
  return request<BillingStatus>("/billing/status");
}

export async function submitFeedback(payload: {
  page: string;
  type:
    | "bug"
    | "suggestion"
    | "model_feedback"
    | "design_feedback"
    | "visual_error"
    | "strange_model_result"
    | "mobile_issue"
    | "hard_to_read_chart"
    | "content_suggestion"
    | "other";
  message: string;
  rating?: number | null;
  device?: "Desktop" | "Celular" | "Tablet" | null;
  severity?: "Baja" | "Media" | "Alta" | null;
}) {
  return request<{ status: string; message: string }>("/feedback", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export async function getFeedback(limit = 100) {
  return request<{ feedback: Record<string, unknown>[]; count: number }>(`/feedback?limit=${limit}`);
}
