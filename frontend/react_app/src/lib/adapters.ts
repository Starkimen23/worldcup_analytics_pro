import type {
  ApiHealth,
  MatchPrediction,
  RankingRow,
  Scoreline,
  SimulationSummary,
  TeamEnrichment,
  TournamentOnceSummary,
  WorldCupSummary
} from "@/lib/api";
import { formatGroupName, formatModelName, formatModelStatus, formatTeamName } from "@/lib/formatters";

export type UiRankingRow = {
  position: number | string;
  teamName: string;
  apiTeamName: string;
  modelScore: number | null;
  fifaRank: number | null;
  fifaPoints: number | null;
  eloRating: number | null;
  eloRank: number | null;
  historicalScore: number | null;
  modelStatus: string;
  modelStatusLabel: string;
  confederation: string | null;
  sampleSizeLabel: string | null;
  groupName?: string;
  raw: RankingRow;
};

export type UiOfficialTeam = {
  groupName: string;
  groupLabel: string;
  teamName: string;
  canonicalTeamName: string;
  confederation?: string | null;
  isHost: boolean;
  fifaRank: number | null;
  fifaPoints: number | null;
  eloRating: number | null;
  eloRank: number | null;
  modelScore: number | null;
  modelStatusLabel: string;
  seed?: number | null;
  raw: Record<string, unknown>;
};

export type UiOfficialGroup = {
  groupName: string;
  groupLabel: string;
  teams: UiOfficialTeam[];
};

export type UiPrediction = {
  teamA: string;
  teamB: string;
  expectedGoalsA: number | null;
  expectedGoalsB: number | null;
  totalExpectedGoals: number | null;
  probTeamAWin: number | null;
  probDraw: number | null;
  probTeamBWin: number | null;
  mostLikelyScore?: string;
  topScorelines: { scoreline: string; probability: number }[];
  scoreMatrix: Scoreline[];
  teamAEnrichment?: TeamEnrichment;
  teamBEnrichment?: TeamEnrichment;
  explanationBullets: string[];
  methodologyDisclaimer?: string;
  modelVersion: string;
  modelLabel: string;
  scorelineModelVersion: string;
  scorelineModelLabel: string;
  goalDerived1x2Usage?: string;
  overUnder?: Record<string, number>;
  ratingSignalLabel: string;
  ratingValueA: number | null;
  ratingValueB: number | null;
};

export type UiWorldCupSummary = {
  nTournaments: number | null;
  modelVersion: string;
  modelLabel: string;
  ratingSignalLabel: string;
  mostCommonChampion: string;
  championProbabilities: Record<string, number>;
  finalProbabilities: Record<string, number>;
  semifinalProbabilities: Record<string, number>;
  quarterfinalProbabilities: Record<string, number>;
  roundOf16Probabilities: Record<string, number>;
  roundOf32Probabilities: Record<string, number>;
  groupWinnerProbabilities: Record<string, number>;
  groupRunnerUpProbabilities: Record<string, number>;
  groupThirdPlaceProbabilities: Record<string, number>;
  groupEliminationProbabilities: Record<string, number>;
  latestGroupStandings: Record<string, unknown>[];
  latestKnockoutResults: Record<string, unknown>[];
  latestThirdPlaceRanking: Record<string, unknown>[];
  sampleTournament?: UiTournamentSimulation;
  runtimeStats?: {
    backendRequested?: string;
    backendUsed?: string;
    gpuAvailable?: boolean;
    gpuName?: string | null;
    cudaAvailable?: boolean;
    nTournaments?: number;
    nMatchSimulations?: number;
    batchSize?: number;
    elapsedSeconds?: number;
    tournamentsPerSecond?: number;
    averageSecondsPerTournament?: number;
    groupStageSeconds?: number;
    bracketSeconds?: number;
    memoryStrategy?: string;
    engine?: string;
    samplingMode?: string;
    effectiveSamplingMode?: string;
    calibrationMode?: string;
    cacheSize?: number;
    maxGoals?: number;
    nMatchSimulationsNote?: string;
    nMatchSimulationsRequested?: number;
  };
  raw: WorldCupSummary;
};

export type UiGroupMatch = {
  groupName: string;
  groupLabel: string;
  matchNumber: number | null;
  teamA: string;
  teamB: string;
  score: string | null;
  winner: string;
  resultType: string;
  probabilityA: number | null;
  probabilityDraw: number | null;
  probabilityB: number | null;
  expectedGoalsA: number | null;
  expectedGoalsB: number | null;
  samplingMode: string;
  upsetLabel: string;
  raw: Record<string, unknown>;
};

export type UiStandingRow = {
  groupName: string;
  groupLabel: string;
  position: number | null;
  teamName: string;
  played: number | null;
  wins: number | null;
  draws: number | null;
  losses: number | null;
  goalsFor: number | null;
  goalsAgainst: number | null;
  goalDifference: number | null;
  points: number | null;
  modelScore: number | null;
  status: string;
  statusLabel: string;
  raw: Record<string, unknown>;
};

export type UiBracketMatch = {
  round: string;
  matchId: string;
  teamA: string;
  teamB: string;
  score: string | null;
  winner: string;
  decidedBy: string;
  probabilityA: number | null;
  probabilityB: number | null;
  regularWinProbabilityA: number | null;
  regularWinProbabilityB: number | null;
  advanceProbabilityA: number | null;
  advanceProbabilityB: number | null;
  upsetLabel: string;
  dominanceLabel: string;
  slotALabel?: string;
  slotBLabel?: string;
  raw: Record<string, unknown>;
};

export type UiTournamentSimulation = {
  modelVersion: string;
  modelLabel: string;
  ratingSignalLabel: string;
  champion: string;
  runnerUp: string;
  groupMatches: UiGroupMatch[];
  groupStandings: UiStandingRow[];
  thirdPlaceTable: UiStandingRow[];
  roundOf32: UiBracketMatch[];
  roundOf16: UiBracketMatch[];
  quarterfinals: UiBracketMatch[];
  semifinals: UiBracketMatch[];
  final: UiBracketMatch[];
  championPath: UiBracketMatch[];
  raw: TournamentOnceSummary;
};

export function adaptRankings(rows: RankingRow[] = []): UiRankingRow[] {
  return rows
    .map((row, index) => {
      const modelScore = firstNumber(row.model_score_v31, row.model_score_v3, row.model_score_v2, row.ranking_score);
      return {
        position: row.model_score_v31_rank ?? row.model_score_v3_rank ?? index + 1,
        teamName: formatTeamName(row.model_team_name || row.team_name),
        apiTeamName: String(row.model_team_name || row.team_name || ""),
        modelScore,
        fifaRank: toNumberOrNull(row.fifa_rank),
        fifaPoints: toNumberOrNull(row.fifa_points),
        eloRating: toNumberOrNull(row.elo_rating),
        eloRank: toNumberOrNull(row.elo_rank),
        historicalScore: toNumberOrNull(row.ranking_score),
        modelStatus: row.model_score_v31_status || row.model_score_v3_status || row.model_score_v2_status || "",
        modelStatusLabel: formatModelStatus(row.model_score_v31_status || row.model_score_v3_status || row.model_score_v2_status),
        confederation: row.fifa_confederation || null,
        sampleSizeLabel: row.sample_size_label || null,
        raw: row
      };
    })
    .sort((a, b) => (b.modelScore || 0) - (a.modelScore || 0));
}

export function adaptOfficialGroups(payload?: {
  groups?: Record<string, unknown>[];
}): UiOfficialGroup[] {
  const groups = payload?.groups || [];
  return groups.map((group) => {
    const rawTeams = Array.isArray(group.teams) ? (group.teams as Record<string, unknown>[]) : [];
    const groupName = String(group.group_name || "");
    const groupLabel = String(group.group_label || formatGroupName(groupName));
    return {
      groupName,
      groupLabel,
      teams: rawTeams.map((team) => adaptOfficialTeam(team, groupName, groupLabel))
    };
  });
}

export function adaptOfficialTeam(
  team: Record<string, unknown>,
  fallbackGroupName = "",
  fallbackGroupLabel = ""
): UiOfficialTeam {
  const groupName = String(team.group_name || fallbackGroupName);
  const status = String(team.model_score_v31_status || team.model_score_v3_status || "");
  return {
    groupName,
    groupLabel: String(team.group_label || fallbackGroupLabel || formatGroupName(groupName)),
    teamName: formatTeamName(team.team_name || team.canonical_team_name),
    canonicalTeamName: formatTeamName(team.canonical_team_name || team.team_name),
    confederation: typeof team.confederation === "string" ? team.confederation : null,
    isHost: Boolean(team.is_host),
    fifaRank: toNumberOrNull(team.fifa_rank),
    fifaPoints: toNumberOrNull(team.fifa_points),
    eloRating: toNumberOrNull(team.elo_rating),
    eloRank: toNumberOrNull(team.elo_rank),
    modelScore: firstNumber(team.model_score_v31, team.model_score_v3, team.model_score_v2, team.ranking_score),
    modelStatusLabel: formatModelStatus(status),
    seed: toNumberOrNull(team.seed),
    raw: team
  };
}

export function adaptPrediction(raw?: MatchPrediction | SimulationSummary | null): UiPrediction | null {
  if (!raw) return null;
  const expectedGoalsA = firstNumber(raw.expected_goals_team_a, raw.expected_goals_team_a_model);
  const expectedGoalsB = firstNumber(raw.expected_goals_team_b, raw.expected_goals_team_b_model);
  return {
    teamA: formatTeamName(raw.team_a),
    teamB: formatTeamName(raw.team_b),
    expectedGoalsA,
    expectedGoalsB,
    totalExpectedGoals: firstNumber(raw.total_expected_goals, expectedGoalsA !== null && expectedGoalsB !== null ? expectedGoalsA + expectedGoalsB : null),
    probTeamAWin: toNumberOrNull(raw.prob_team_a_win),
    probDraw: toNumberOrNull(raw.prob_draw),
    probTeamBWin: toNumberOrNull(raw.prob_team_b_win),
    mostLikelyScore: raw.most_likely_score || raw.most_common_scoreline,
    topScorelines: (raw.top_scorelines || []).map((row) => ({
      scoreline: row.scoreline,
      probability: row.probability
    })),
    scoreMatrix: raw.score_matrix || [],
    teamAEnrichment: raw.team_a_enrichment,
    teamBEnrichment: raw.team_b_enrichment,
    explanationBullets: raw.explanation_bullets || [],
    methodologyDisclaimer: raw.methodology_disclaimer,
    modelVersion: raw.model_version || "",
    modelLabel: formatModelName(raw.model_version),
    scorelineModelVersion: raw.scoreline_model_version || raw.goal_model_version || "",
    scorelineModelLabel: formatModelName(raw.scoreline_model_version || raw.goal_model_version),
    goalDerived1x2Usage: raw.goal_derived_1x2_usage,
    overUnder: raw.over_under,
    ratingSignalLabel: ratingColumnLabel(raw.rating_column_used),
    ratingValueA: toNumberOrNull(raw.rating_value_team_a),
    ratingValueB: toNumberOrNull(raw.rating_value_team_b)
  };
}

export function adaptHealth(raw?: ApiHealth | null) {
  return {
    status: raw?.status === "ok" ? "Online" : "Offline",
    project: raw?.project || "WC2026",
    version: raw?.version || "No disponible",
    engine: raw?.engine || "No disponible",
    environment: raw?.environment || "No disponible",
    timestamp: raw?.timestamp || null
  };
}

export function adaptWorldCupSummary(raw?: WorldCupSummary | null): UiWorldCupSummary | null {
  if (!raw) return null;
  return {
    nTournaments: toNumberOrNull(raw.n_tournaments),
    modelVersion: raw.model_version || "",
    modelLabel: formatModelName(raw.model_version),
    ratingSignalLabel: ratingColumnLabel(raw.rating_column_used),
    mostCommonChampion: formatTeamName(raw.most_common_champion),
    championProbabilities: raw.champion_probabilities || {},
    finalProbabilities: raw.final_probabilities || raw.final_appearance_probabilities || {},
    semifinalProbabilities: raw.semifinal_probabilities || raw.semifinal_appearance_probabilities || {},
    quarterfinalProbabilities: raw.quarterfinal_probabilities || raw.quarterfinal_appearance_probabilities || {},
    roundOf16Probabilities: raw.round_of_16_probabilities || {},
    roundOf32Probabilities: raw.round_of_32_probabilities || {},
    groupWinnerProbabilities: raw.group_winner_probabilities || {},
    groupRunnerUpProbabilities: raw.group_runner_up_probabilities || {},
    groupThirdPlaceProbabilities: raw.group_third_place_probabilities || raw.best_third_place_probabilities || {},
    groupEliminationProbabilities: raw.group_elimination_probabilities || {},
    latestGroupStandings: raw.latest_group_standings || [],
    latestKnockoutResults: raw.latest_knockout_results || [],
    latestThirdPlaceRanking: raw.latest_third_place_ranking || [],
    sampleTournament: raw.sample_tournament ? adaptTournamentSimulation(raw.sample_tournament) : undefined,
    runtimeStats: raw.runtime_stats
      ? {
          backendRequested: raw.runtime_stats.performance_backend_requested,
          backendUsed: raw.runtime_stats.performance_backend_used,
          gpuAvailable: raw.runtime_stats.gpu_available,
          gpuName: raw.runtime_stats.gpu_name,
          cudaAvailable: raw.runtime_stats.cuda_available,
          nTournaments: raw.runtime_stats.n_tournaments,
          nMatchSimulations: raw.runtime_stats.n_match_simulations,
          batchSize: raw.runtime_stats.batch_size,
          elapsedSeconds: raw.runtime_stats.elapsed_seconds,
          tournamentsPerSecond: raw.runtime_stats.tournaments_per_second,
          averageSecondsPerTournament: raw.runtime_stats.average_seconds_per_tournament,
          groupStageSeconds: raw.runtime_stats.group_stage_seconds,
          bracketSeconds: raw.runtime_stats.bracket_seconds,
          memoryStrategy: raw.runtime_stats.memory_strategy,
          engine: raw.runtime_stats.engine,
          samplingMode: raw.runtime_stats.sampling_mode,
          effectiveSamplingMode: raw.runtime_stats.effective_sampling_mode,
          calibrationMode: raw.runtime_stats.calibration_mode,
          cacheSize: raw.runtime_stats.cache_size,
          maxGoals: raw.runtime_stats.max_goals,
          nMatchSimulationsNote: raw.runtime_stats.n_match_simulations_note,
          nMatchSimulationsRequested: raw.runtime_stats.n_match_simulations_requested
        }
      : undefined,
    raw
  };
}

export function adaptGroupMatches(rows: Record<string, unknown>[] = []): UiGroupMatch[] {
  return rows.map((row) => {
    const groupName = String(row.group_name || "");
    const goalsA = toNumberOrNull(row.team_a_goals);
    const goalsB = toNumberOrNull(row.team_b_goals);
    return {
      groupName,
      groupLabel: formatGroupName(groupName),
      matchNumber: toNumberOrNull(row.match_number_in_group),
      teamA: formatTeamName(row.team_a_original_name || row.team_a),
      teamB: formatTeamName(row.team_b_original_name || row.team_b),
      score: goalsA !== null && goalsB !== null ? `${goalsA}-${goalsB}` : null,
      winner: formatTeamName(row.winner),
      resultType: String(row.result_type || ""),
      probabilityA: toNumberOrNull(row.team_a_win_probability),
      probabilityDraw: toNumberOrNull(row.draw_probability),
      probabilityB: toNumberOrNull(row.team_b_win_probability),
      expectedGoalsA: toNumberOrNull(row.expected_goals_team_a),
      expectedGoalsB: toNumberOrNull(row.expected_goals_team_b),
      samplingMode: String(row.sampling_mode || ""),
      upsetLabel: String(row.upset_label || ""),
      raw: row
    };
  });
}

export function adaptGroupStandings(rows: Record<string, unknown>[] = []): UiStandingRow[] {
  return rows.map((row) => {
    const groupName = String(row.group_name || "");
    const status = String(row.qualification_status || "");
    return {
      groupName,
      groupLabel: formatGroupName(groupName),
      position: firstNumber(row.group_position, row.group_rank),
      teamName: formatTeamName(row.team_name),
      played: toNumberOrNull(row.played),
      wins: toNumberOrNull(row.wins),
      draws: toNumberOrNull(row.draws),
      losses: toNumberOrNull(row.losses),
      goalsFor: toNumberOrNull(row.goals_for),
      goalsAgainst: toNumberOrNull(row.goals_against),
      goalDifference: toNumberOrNull(row.goal_difference),
      points: toNumberOrNull(row.points),
      modelScore: toNumberOrNull(row.model_score),
      status,
      statusLabel: formatModelStatus(status),
      raw: row
    };
  });
}

export function adaptThirdPlaceTable(rows: Record<string, unknown>[] = []): UiStandingRow[] {
  return rows.map((row) => {
    const qualified = Boolean(row.qualified_as_third_place);
    const normalized = {
      ...row,
      group_position: row.third_place_rank,
      qualification_status: qualified ? "qualified_best_third" : "eliminated"
    };
    return adaptGroupStandings([normalized])[0];
  });
}

export function adaptBracketRound(rows: Record<string, unknown>[] = []): UiBracketMatch[] {
  return rows.map((row) => {
    const goalsA = toNumberOrNull(row.team_a_goals);
    const goalsB = toNumberOrNull(row.team_b_goals);
    const decidedBy = String(row.decided_by || "");
    return {
      round: String(row.round_name || row.round || ""),
      matchId: String(row.match_id || ""),
      teamA: formatTeamName(row.team_a || row.slot_a_label || slotLabel(row.slot_a)),
      teamB: formatTeamName(row.team_b || row.slot_b_label || slotLabel(row.slot_b)),
      score: goalsA !== null && goalsB !== null ? `${goalsA}-${goalsB}` : null,
      winner: formatTeamName(row.winner),
      decidedBy: decidedBy ? formatModelStatus(decidedBy) : "Pendiente",
      probabilityA: toNumberOrNull(row.team_a_win_probability),
      probabilityB: toNumberOrNull(row.team_b_win_probability),
      regularWinProbabilityA: toNumberOrNull(row.team_a_regular_win_probability || row.team_a_win_probability),
      regularWinProbabilityB: toNumberOrNull(row.team_b_regular_win_probability || row.team_b_win_probability),
      advanceProbabilityA: toNumberOrNull(row.team_a_advance_probability),
      advanceProbabilityB: toNumberOrNull(row.team_b_advance_probability),
      upsetLabel: String(row.upset_label || ""),
      dominanceLabel: String(row.dominance_label || ""),
      slotALabel: typeof row.slot_a_label === "string" ? row.slot_a_label : slotLabel(row.slot_a),
      slotBLabel: typeof row.slot_b_label === "string" ? row.slot_b_label : slotLabel(row.slot_b),
      raw: row
    };
  });
}

export function adaptTournamentSimulation(raw?: TournamentOnceSummary | null): UiTournamentSimulation | undefined {
  if (!raw) return undefined;
  return {
    modelVersion: raw.model_version || "",
    modelLabel: formatModelName(raw.model_version),
    ratingSignalLabel: ratingColumnLabel(raw.rating_column_used),
    champion: formatTeamName(raw.champion),
    runnerUp: formatTeamName(raw.runner_up),
    groupMatches: adaptGroupMatches(raw.group_matches || []),
    groupStandings: adaptGroupStandings(raw.group_standings || []),
    thirdPlaceTable: adaptThirdPlaceTable(raw.third_place_table || []),
    roundOf32: adaptBracketRound(raw.round_of_32 || []),
    roundOf16: adaptBracketRound(raw.round_of_16 || []),
    quarterfinals: adaptBracketRound(raw.quarterfinals || []),
    semifinals: adaptBracketRound(raw.semifinals || []),
    final: adaptBracketRound(raw.final || []),
    championPath: adaptBracketRound(raw.champion_path || []),
    raw
  };
}

export function attachGroupsToRankings(rankings: UiRankingRow[], groups: UiOfficialGroup[]): UiRankingRow[] {
  const lookup = new Map<string, string>();
  groups.forEach((group) => {
    group.teams.forEach((team) => {
      lookup.set(team.teamName, group.groupLabel);
      lookup.set(team.canonicalTeamName, group.groupLabel);
    });
  });
  return rankings.map((row) => ({
    ...row,
    groupName: lookup.get(row.teamName)
  }));
}

function ratingColumnLabel(column?: string | null): string {
  if (!column) return "Senal de rating no disponible";
  if (column === "model_score_v31") return "Indice base v3.1";
  if (column === "model_score_v3") return "Indice de referencia";
  if (column === "model_score_v2") return "Score de referencia";
  if (column === "ranking_score") return "Indice historico auxiliar";
  if (column === "adjusted_power_rating") return "Rating historico ajustado";
  return column;
}

function slotLabel(slot?: unknown): string | undefined {
  if (slot === null || slot === undefined || slot === "") return undefined;
  const text = String(slot);
  if (text.startsWith("W_")) return `Ganador ${text.replace("W_", "").replace(/_/g, " ")}`;
  if (text.startsWith("3BEST")) return `Mejor tercero #${text.replace("3BEST", "")}`;
  if (/^[123][A-L]$/.test(text)) {
    const place = text[0] === "1" ? "Ganador" : text[0] === "2" ? "Segundo" : "Tercero";
    return `${place} Grupo ${text.slice(1)}`;
  }
  return text;
}

function firstNumber(...values: unknown[]): number | null {
  for (const value of values) {
    const parsed = toNumberOrNull(value);
    if (parsed !== null) return parsed;
  }
  return null;
}

function toNumberOrNull(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}
