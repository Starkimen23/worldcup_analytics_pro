export type PlanName = "free" | "premium" | "pro" | "pro_world_cup_pass" | "admin";

export type FeatureKey =
  | "home"
  | "methodology"
  | "rankings_limited"
  | "predictor_demo"
  | "match_center"
  | "simulator_full"
  | "data_explorer"
  | "players_explorer"
  | "teams_explorer"
  | "pdf_reports"
  | "scenarios"
  | "api_access"
  | "batch_simulations"
  | "exports"
  | "custom_reports";

export const PLAN_ORDER: Record<PlanName, number> = {
  free: 0,
  premium: 1,
  pro: 2,
  pro_world_cup_pass: 2,
  admin: 3
};

export const PLAN_LABELS: Record<PlanName, string> = {
  free: "Free",
  premium: "Premium",
  pro: "Pro",
  pro_world_cup_pass: "World Cup Pass",
  admin: "Admin"
};

export const FEATURE_MIN_PLAN: Record<FeatureKey, PlanName> = {
  home: "free",
  methodology: "free",
  rankings_limited: "free",
  predictor_demo: "free",
  match_center: "premium",
  simulator_full: "premium",
  data_explorer: "premium",
  players_explorer: "premium",
  teams_explorer: "premium",
  pdf_reports: "premium",
  scenarios: "premium",
  api_access: "pro",
  batch_simulations: "pro",
  exports: "pro",
  custom_reports: "pro"
};

export const PLAN_FEATURES: Record<PlanName, FeatureKey[]> = {
  free: ["home", "methodology", "rankings_limited", "predictor_demo"],
  premium: [
    "home",
    "methodology",
    "rankings_limited",
    "predictor_demo",
    "match_center",
    "simulator_full",
    "data_explorer",
    "players_explorer",
    "teams_explorer",
    "pdf_reports",
    "scenarios"
  ],
  pro: [
    "home",
    "methodology",
    "rankings_limited",
    "predictor_demo",
    "match_center",
    "simulator_full",
    "data_explorer",
    "players_explorer",
    "teams_explorer",
    "pdf_reports",
    "scenarios",
    "api_access",
    "batch_simulations",
    "exports",
    "custom_reports"
  ],
  pro_world_cup_pass: [
    "home",
    "methodology",
    "rankings_limited",
    "predictor_demo",
    "match_center",
    "simulator_full",
    "data_explorer",
    "players_explorer",
    "teams_explorer",
    "pdf_reports",
    "scenarios",
    "api_access",
    "batch_simulations",
    "exports",
    "custom_reports"
  ],
  admin: [
    "home",
    "methodology",
    "rankings_limited",
    "predictor_demo",
    "match_center",
    "simulator_full",
    "data_explorer",
    "players_explorer",
    "teams_explorer",
    "pdf_reports",
    "scenarios",
    "api_access",
    "batch_simulations",
    "exports",
    "custom_reports"
  ]
};

export function getMockPlan(): PlanName {
  if (typeof window !== "undefined") {
    const stored = window.localStorage.getItem("wc2026_mock_plan")?.toLowerCase();
    if (stored === "free" || stored === "premium" || stored === "pro" || stored === "pro_world_cup_pass" || stored === "admin") return stored;
  }
  const envPlan = process.env.NEXT_PUBLIC_MOCK_PLAN?.toLowerCase();
  if (envPlan === "free" || envPlan === "premium" || envPlan === "pro" || envPlan === "pro_world_cup_pass" || envPlan === "admin") return envPlan;
  return "premium";
}

export function canAccessFeature(plan: PlanName, feature: FeatureKey) {
  return PLAN_ORDER[plan] >= PLAN_ORDER[FEATURE_MIN_PLAN[feature]];
}

export function normalizePlanName(plan?: string | null): PlanName {
  const value = (plan || "free").toLowerCase();
  if (value === "free" || value === "premium" || value === "pro" || value === "pro_world_cup_pass" || value === "admin") {
    return value;
  }
  return "free";
}
