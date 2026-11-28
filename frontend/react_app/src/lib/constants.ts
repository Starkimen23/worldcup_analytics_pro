import { MODEL_DESCRIPTIONS, MODEL_LABELS } from "@/lib/displayLabels";
import { AUTHOR_NAME, GITHUB_URL, LINKEDIN_URL, PORTFOLIO_URL, PRODUCT_NAME } from "@/lib/brand";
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
  portfolioUrl: PORTFOLIO_URL,
  githubUrl: GITHUB_URL,
  linkedinUrl: LINKEDIN_URL,
  disclaimer:
    "Caso de estudio interactivo en Ciencia de Datos. Las probabilidades y simulaciones se generan con modelos estadisticos para analisis tecnico."
};

export const NAV_SECTIONS = {
  portfolio: "Portafolio",
  platform: "WC2026 Live Lab",
  tournament: "Simulacion & Datos"
} as const;

export const NAV_ITEMS = [
  { href: "/", label: "Presentacion", labelKey: "nav.portfolio", icon: "Home", section: "portfolio", feature: "home" },
  { href: "/cv", label: "Curriculum Vitae", labelKey: "nav.cv", icon: "BookOpen", section: "portfolio", feature: "home" },
  { href: "/dashboard", label: "Dashboard WC2026", labelKey: "nav.home", icon: "LayoutDashboard", section: "platform", feature: "home" },
  { href: "/match-center", label: "Simulador de Partido", labelKey: "nav.matchCenter", icon: "Swords", section: "platform", feature: "match_center" },
  { href: "/rankings", label: "Rankings Elo / FIFA", labelKey: "nav.rankings", icon: "ListOrdered", section: "platform", feature: "rankings_limited" },
  { href: "/simulator", label: "Simulador Mundial 2026", labelKey: "nav.simulator", icon: "Trophy", section: "tournament", feature: "simulator_full" },
  { href: "/results", label: "Resultados", labelKey: "nav.results", icon: "CalendarCheck", section: "tournament", feature: "rankings_limited" },
  { href: "/groups", label: "Grupos Oficiales", labelKey: "nav.groups", icon: "Network", section: "tournament", feature: "rankings_limited" },
  { href: "/methodology", label: "Metodologia ML", labelKey: "nav.methodology", icon: "Database", section: "tournament", feature: "methodology" }
] as const;
