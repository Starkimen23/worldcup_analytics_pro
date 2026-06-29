import { MODEL_DESCRIPTIONS, MODEL_LABELS } from "@/lib/displayLabels";
import { AUTHOR_NAME, PRODUCT_NAME, SUPPORT_EMAIL } from "@/lib/brand";
import { API_BASE_URL } from "@/lib/apiConfig";

export { API_BASE_URL };

export const MODEL_OPTIONS = [
  {
    value: "ensemble_v3_1",
    label: `${MODEL_LABELS.ensemble_v3_1} (ensemble_v3_1)`,
    description: MODEL_DESCRIPTIONS.ensemble_v3_1
  },
  {
    value: "ensemble_v3",
    label: `${MODEL_LABELS.ensemble_v3} (ensemble_v3)`,
    description: MODEL_DESCRIPTIONS.ensemble_v3
  },
  {
    value: "fifa_weighted_v2",
    label: `${MODEL_LABELS.fifa_weighted_v2} (fifa_weighted_v2)`,
    description: MODEL_DESCRIPTIONS.fifa_weighted_v2
  },
  {
    value: "baseline_v1",
    label: `${MODEL_LABELS.baseline_v1} (baseline_v1)`,
    description: MODEL_DESCRIPTIONS.baseline_v1
  }
] as const;

export const DEFAULT_MODEL_VERSION = "ensemble_v3_1";
export const MATCH_PREDICTOR_MODEL_VERSION = "v4_1_weighted_softmax_elo_form";
export const SCORELINE_MODEL_VERSION = "p3h_2026_06_29";
export const SCORELINE_FALLBACK_MODEL_VERSION = SCORELINE_MODEL_VERSION;
export const TOURNAMENT_MODEL_VERSION = MATCH_PREDICTOR_MODEL_VERSION;
export const TOURNAMENT_SIMULATION_MODE = "remaining_conditional";

export const BRAND = {
  name: PRODUCT_NAME,
  author: AUTHOR_NAME,
  supportEmail: SUPPORT_EMAIL,
  disclaimer:
    "Analisis probabilistico. No garantiza resultados deportivos y no constituye asesoria financiera ni recomendacion de apuestas."
};

export const NAV_SECTIONS = {
  platform: "Experiencia",
  tournament: "Mundial 2026",
  data: "Archivo y datos",
  product: "Acceso"
} as const;

export const NAV_ITEMS = [
  { href: "/dashboard", label: "Inicio", labelKey: "nav.home", icon: "Home", section: "platform", feature: "home" },
  { href: "/rankings", label: "Rankings", labelKey: "nav.rankings", icon: "ListOrdered", section: "platform", feature: "rankings_limited" },
  { href: "/teams", label: "Selecciones", labelKey: "nav.teams", icon: "Shield", section: "platform", feature: "teams_explorer" },
  { href: "/match-center", label: "Simulador de Partido", labelKey: "nav.matchCenter", icon: "Swords", section: "platform", feature: "match_center" },
  { href: "/simulator", label: "Simulador Mundial 2026", labelKey: "nav.simulator", icon: "Trophy", section: "tournament", feature: "simulator_full" },
  { href: "/results", label: "Resultados", labelKey: "nav.results", icon: "CalendarCheck", section: "tournament", feature: "rankings_limited" },
  { href: "/groups", label: "Grupos Oficiales", labelKey: "nav.groups", icon: "Network", section: "tournament", feature: "rankings_limited" },
  { href: "/data-explorer", label: "Explorador de Datos", labelKey: "nav.dataExplorer", icon: "Database", section: "data", feature: "data_explorer" },
  { href: "/players", label: "Jugadores", labelKey: "nav.players", icon: "Users", section: "data", feature: "players_explorer" },
  { href: "/matches", label: "Historial de Partidos", labelKey: "nav.matches", icon: "History", section: "data", feature: "data_explorer" },
  { href: "/goals", label: "Goles", labelKey: "nav.goals", icon: "Target", section: "data", feature: "data_explorer" },
  { href: "/model-features", label: "Señales y Contexto", labelKey: "nav.signals", icon: "SlidersHorizontal", section: "data", feature: "data_explorer" },
  { href: "/methodology", label: "Metodología", labelKey: "nav.methodology", icon: "BookOpen", section: "product", feature: "methodology" },
  { href: "/developers", label: "API para desarrolladores", labelKey: "nav.developers", icon: "Database", section: "product", feature: "api_access" },
  { href: "/pricing", label: "World Cup Pass", labelKey: "nav.pricing", icon: "CreditCard", section: "product", feature: "home" },
  { href: "/account", label: "Cuenta", labelKey: "nav.account", icon: "UserCircle", section: "product", feature: "home" },
  { href: "/admin/feedback", label: "Sugerencias", labelKey: "nav.feedback", icon: "MessageSquare", section: "product", feature: "home" }
] as const;
