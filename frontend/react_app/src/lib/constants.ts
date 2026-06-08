import { MODEL_DESCRIPTIONS, MODEL_LABELS } from "@/lib/displayLabels";
import { AUTHOR_NAME, PRODUCT_NAME } from "@/lib/brand";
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
export const MATCH_PREDICTOR_MODEL_VERSION = "v4_trained_softmax_elo_form";
export const SCORELINE_FALLBACK_MODEL_VERSION = "ensemble_v3_1";

export const BRAND = {
  name: PRODUCT_NAME,
  author: AUTHOR_NAME,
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
  { href: "/dashboard", label: "Inicio", icon: "Home", section: "platform", feature: "home" },
  { href: "/rankings", label: "Rankings", icon: "ListOrdered", section: "platform", feature: "rankings_limited" },
  { href: "/teams", label: "Selecciones", icon: "Shield", section: "platform", feature: "teams_explorer" },
  { href: "/match-center", label: "Simulador de Partido", icon: "Swords", section: "platform", feature: "match_center" },
  { href: "/simulator", label: "Simulador Mundial 2026", icon: "Trophy", section: "tournament", feature: "simulator_full" },
  { href: "/groups", label: "Grupos Oficiales", icon: "Network", section: "tournament", feature: "rankings_limited" },
  { href: "/reports", label: "Reportes", icon: "Download", section: "tournament", feature: "pdf_reports" },
  { href: "/data-explorer", label: "Explorador de Datos", icon: "Database", section: "data", feature: "data_explorer" },
  { href: "/players", label: "Jugadores", icon: "Users", section: "data", feature: "players_explorer" },
  { href: "/matches", label: "Historial de Partidos", icon: "History", section: "data", feature: "data_explorer" },
  { href: "/goals", label: "Goles", icon: "Target", section: "data", feature: "data_explorer" },
  { href: "/model-features", label: "Senales y Contexto", icon: "SlidersHorizontal", section: "data", feature: "data_explorer" },
  { href: "/methodology", label: "Metodologia", icon: "BookOpen", section: "product", feature: "methodology" },
  { href: "/pricing", label: "World Cup Pass", icon: "CreditCard", section: "product", feature: "home" },
  { href: "/account", label: "Cuenta", icon: "UserCircle", section: "product", feature: "home" },
  { href: "/admin/feedback", label: "Sugerencias", icon: "MessageSquare", section: "product", feature: "home" }
] as const;
