export const MODEL_LABELS: Record<string, string> = {
  ensemble_v3: "Modelo legacy v3",
  ensemble_v3_1: "Ancla Poisson v3.1",
  p3h_2026_06_29: "P3H marcadores",
  fifa_weighted_v2: "Benchmark FIFA/Forma",
  baseline_v1: "Benchmark historico",
  v4_1_weighted_softmax_elo_form: "Draft Analytica v4.1",
  v4_trained_softmax_elo_form: "Draft Analytica v4",
};

export const MODEL_DESCRIPTIONS: Record<string, string> = {
  ensemble_v3: "Motor legacy de referencia para comparativas historicas del producto.",
  ensemble_v3_1: "Ancla Poisson v3.1 usada como baseline de lambdas y comparativas legacy.",
  p3h_2026_06_29: "Modelo estabilizado de lambdas para marcadores probables, goles esperados, Over/Under y simulacion de torneo.",
  fifa_weighted_v2: "Benchmark tecnico que combina ranking de referencia y forma historica reciente.",
  baseline_v1: "Referencia historica basada en desempeno mundialista previo.",
  v4_1_weighted_softmax_elo_form: "Modelo 1X2 ponderado para reducir sesgo home/draw, calibrado con temperatura en validation y simetrizado en partidos neutrales.",
  v4_trained_softmax_elo_form: "Modelo entrenado con Elo dinamico, forma reciente, fuerza de rivales, descanso y tipo de partido. En partidos neutrales aplica simetrizacion para evitar sesgo por orden.",
};

export const FIELD_LABELS: Record<string, string> = {
  model_score_v3: "Indice de referencia",
  model_score_v31: "Indice base v3.1",
  model_score_v31_rank: "Ranking auxiliar",
  model_score_v31_status: "Cobertura auxiliar",
  advanced_signal_component: "Senal avanzada",
  model_score_v2: "Score de referencia",
  ranking_score: "Indice historico auxiliar",
  fifa_rank: "Ranking de referencia",
  fifa_points: "Puntos de referencia",
  elo_rating: "Rating Elo",
  elo_rank: "Ranking Elo",
  team_name: "Seleccion",
  model_team_name: "Seleccion",
  group_name: "Grupo",
  tournament_id: "ID torneo",
  tournament_name: "Torneo",
  match_id: "ID partido",
  match_name: "Partido",
  match: "Partido",
  match_date: "Fecha del partido",
  date: "Fecha",
  stage_name: "Fase",
  phase: "Fase",
  home_team_name: "Seleccion local",
  home_team: "Local",
  away_team_name: "Seleccion visitante",
  away_team: "Visitante",
  team_1_name: "Seleccion A",
  team_2_name: "Seleccion B",
  home_team_score: "Goles local",
  away_team_score: "Goles visitante",
  team_1_score: "Goles seleccion A",
  team_2_score: "Goles seleccion B",
  scoreline: "Marcador",
  home_goals: "Goles local",
  away_goals: "Goles visitante",
  result: "Resultado",
  winner: "Ganador",
  knockout_match: "Eliminacion directa",
  player_name: "Jugador",
  player_id: "ID jugador",
  display_name: "Jugador",
  teams: "Seleccion",
  position: "Posicion",
  tournaments_played: "Torneos",
  tournament_list: "Lista de torneos",
  matches_played: "Partidos",
  starts: "Titularidades",
  substitute_appearances: "Ingresos como suplente",
  goals: "Goles",
  scorer: "Goleador",
  yellow_cards: "Tarjetas amarillas",
  red_cards: "Tarjetas rojas",
  minutes: "Minutos",
  data_coverage_status: "Cobertura de datos",
  family_name: "Apellido",
  given_name: "Nombre",
  shirt_number: "Numero",
  position_name: "Posicion",
  minute_label: "Minuto",
  minute: "Minuto",
  minute_regulation: "Minuto reglamentario",
  own_goal: "Autogol",
  penalty: "Penal",
  score_impact: "Impacto en marcador",
  city_name: "Ciudad",
  stadium_name: "Estadio",
  country_name: "Pais",
  confederation_name: "Confederacion",
  champion_probabilities: "Probabilidad de campeon",
  final_probabilities: "Probabilidad de llegar a la final",
  final_appearance_probabilities: "Probabilidad de llegar a la final",
  semifinal_probabilities: "Probabilidad de llegar a semifinales",
  semifinal_appearance_probabilities: "Probabilidad de llegar a semifinales",
  quarterfinal_probabilities: "Probabilidad de llegar a cuartos",
  quarterfinal_appearance_probabilities: "Probabilidad de llegar a cuartos",
  round_of_16_probabilities: "Probabilidad de llegar a octavos",
  round_of_32_probabilities: "Probabilidad de llegar a ronda de 32",
  group_winner_probabilities: "Probabilidad de ganar grupo",
  group_runner_up_probabilities: "Probabilidad de quedar segundo",
  group_elimination_probabilities: "Riesgo de eliminacion en grupos",
  expected_goals_team_a: "Goles esperados P3H equipo A",
  expected_goals_team_b: "Goles esperados P3H equipo B",
  expected_goals_team_a_model: "Goles esperados P3H equipo A",
  expected_goals_team_b_model: "Goles esperados P3H equipo B",
  prob_team_a_win: "Probabilidad equipo A",
  prob_draw: "Probabilidad de empate",
  prob_team_b_win: "Probabilidad equipo B",
  fifa_component: "Componente de referencia",
  supporting_data_component: "Soporte de datos",
  recent_xg_score: "Score xG reciente",
  market_value_score: "Score de valor de plantilla",
  market_value_eur: "Valor de mercado",
  market_value_source: "Fuente valor",
  market_value_as_of_date: "Fecha valor",
  enrichment_coverage_score: "Cobertura contextual",
  matches_with_xg: "Partidos con xG",
  xg_for_per_match: "xG a favor por partido",
  xg_against_per_match: "xG en contra por partido",
  xg_diff_per_match: "Diferencial xG por partido",
  squad_total_market_value: "Valor total de plantilla",
  squad_avg_market_value: "Valor promedio de jugador",
  player_count_with_value: "Jugadores con valor disponible",
  elo_component: "Componente Elo",
  historical_component: "Componente historico",
  reliability_component: "Confiabilidad",
  data_quality_component: "Calidad de datos"
};

export const STATUS_LABELS: Record<string, string> = {
  fifa_dominant_full_data: "Cobertura de referencia completa",
  fallback_v3_no_advanced_coverage: "Fallback legacy sin contexto avanzado",
  v31_xg_market_enriched: "Contexto xG y mercado disponible",
  v31_xg_enriched_missing_market: "Contexto xG disponible",
  v31_market_enriched_missing_xg: "Contexto mercado disponible",
  fifa_dominant_full_enrichment: "Cobertura contextual completa",
  fifa_dominant_partial_enrichment: "Cobertura contextual parcial",
  fifa_dominant_missing_xg: "Sin xG reciente",
  fifa_dominant_missing_market_value: "Sin valor de mercado",
  fifa_dominant_missing_elo: "Sin Elo disponible",
  fifa_dominant_missing_history: "Sin historial completo",
  fifa_dominant_fifa_only: "Solo ranking de referencia",
  insufficient_fifa_data: "Referencia insuficiente",
  full_ensemble: "Cobertura completa",
  fifa_v2_no_elo_fallback: "Sin Elo disponible",
  historical_elo_fallback: "Fallback historico + Elo",
  fifa_enhanced: "Enriquecido con referencia",
  historical_fallback: "Fallback historico",
  historical_fallback_no_fifa: "Fallback historico sin referencia",
  model_eligible: "Elegible para modelo",
  not_model_eligible: "No elegible",
  matched: "Dato de referencia encontrado",
  unmatched: "Sin match de referencia",
  qualified_direct: "Clasifica directo",
  qualified_best_third: "Clasifica como mejor tercero",
  third_pending: "Compite por mejores terceros",
  eliminated: "Eliminado",
  regular_time: "Tiempo regular",
  extra_time_or_penalties: "Tiempo extra o penales"
};

export const PLAN_LABELS: Record<string, string> = {
  Free: "Gratis",
  Basic: "Basico",
  Pro: "Pro",
  Admin: "Admin"
};

export function getModelLabel(modelVersion?: string | null): string {
  if (!modelVersion) return "Modelo no disponible";
  return MODEL_LABELS[modelVersion] || modelVersion;
}

export function getModelDescription(modelVersion?: string | null): string {
  if (!modelVersion) return "Modelo no disponible.";
  return MODEL_DESCRIPTIONS[modelVersion] || "Modelo analitico probabilistico.";
}

export function getFieldLabel(field?: string | null): string {
  if (!field) return "Dato";
  return FIELD_LABELS[field] || field.replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function getStatusLabel(status?: string | null): string {
  if (!status) return "No disponible";
  return STATUS_LABELS[status] || status;
}
