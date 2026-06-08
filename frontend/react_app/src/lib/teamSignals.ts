import type { TeamEnrichment } from "@/lib/api";
import type { UiRankingRow } from "@/lib/adapters";

export type TeamSignalProfile = {
  teamName: string;
  modelScore: number | null;
  fifaRank: number | null;
  fifaComponent: number | null;
  eloRating: number | null;
  xgFor: number | null;
  xgAgainst: number | null;
  xgDiff: number | null;
  marketValue: number | null;
  playersWithMarketValue: number | null;
  hasXg: boolean;
  hasMarketValue: boolean;
  modelStatusLabel?: string;
};

export type SingleRadarDatum = {
  metric: string;
  value: number;
};

export type ComparisonRadarDatum = {
  metric: string;
  teamA: number;
  teamB: number;
};

type SignalSpec = {
  metric: string;
  get: (profile: TeamSignalProfile) => number | null;
  invert?: boolean;
  requiresBoth?: boolean;
};

const SIGNALS: SignalSpec[] = [
  { metric: "Indice", get: (profile) => profile.modelScore },
  { metric: "Ranking ref.", get: (profile) => profile.fifaRank, invert: true },
  { metric: "Elo", get: (profile) => profile.eloRating },
  { metric: "Ataque xG", get: (profile) => profile.xgFor, requiresBoth: true },
  { metric: "Defensa xG", get: (profile) => profile.xgAgainst, invert: true, requiresBoth: true },
  { metric: "xG diff", get: (profile) => profile.xgDiff, requiresBoth: true },
  { metric: "Valor", get: (profile) => profile.marketValue, requiresBoth: true },
  { metric: "Profundidad", get: (profile) => profile.playersWithMarketValue, requiresBoth: true }
];

export function findRankingByTeam(rows: UiRankingRow[], teamName?: string | null) {
  if (!teamName) return undefined;
  const normalized = normalizeName(teamName);
  return rows.find((row) => normalizeName(row.teamName) === normalized || normalizeName(row.apiTeamName) === normalized);
}

export function profileFromRanking(row?: UiRankingRow, enrichment?: TeamEnrichment): TeamSignalProfile {
  const raw = row?.raw;
  const xgFor = firstNumber(enrichment?.xg_for_per_match, raw?.xg_for_per_match);
  const xgAgainst = firstNumber(enrichment?.xg_against_per_match, raw?.xg_against_per_match);
  const xgDiff = firstNumber(enrichment?.xg_diff_per_match, raw?.xg_diff_per_match);
  const marketValue = firstNumber(enrichment?.squad_market_value_eur, raw?.squad_market_value_eur, raw?.top26_market_value_eur);
  const playersWithMarketValue = firstNumber(enrichment?.players_with_market_value, raw?.players_with_market_value);
  return {
    teamName: row?.teamName || enrichment?.team || "Seleccion",
    modelScore: toNumber(row?.modelScore),
    fifaRank: toNumber(row?.fifaRank),
    fifaComponent: toNumber(raw?.fifa_component),
    eloRating: toNumber(row?.eloRating),
    xgFor,
    xgAgainst,
    xgDiff,
    marketValue,
    playersWithMarketValue,
    hasXg: Boolean(enrichment?.has_xg) || xgFor !== null || xgAgainst !== null || xgDiff !== null,
    hasMarketValue: Boolean(enrichment?.has_market_value) || marketValue !== null,
    modelStatusLabel: row?.modelStatusLabel
  };
}

export function profilesFromRankings(rows: UiRankingRow[]) {
  return rows.map((row) => profileFromRanking(row));
}

export function buildSingleRadar(profile: TeamSignalProfile, population: TeamSignalProfile[]): SingleRadarDatum[] {
  return SIGNALS.flatMap((signal) => {
    const rawValue = signal.get(profile);
    if (rawValue === null) return [];
    return [{ metric: signal.metric, value: normalizeSignal(rawValue, population.map(signal.get), signal.invert) }];
  });
}

export function buildComparisonRadar(
  teamA: TeamSignalProfile,
  teamB: TeamSignalProfile,
  population: TeamSignalProfile[]
): ComparisonRadarDatum[] {
  return SIGNALS.flatMap((signal) => {
    const valueA = signal.get(teamA);
    const valueB = signal.get(teamB);
    if (valueA === null || valueB === null) return [];
    return [
      {
        metric: signal.metric,
        teamA: normalizeSignal(valueA, population.map(signal.get), signal.invert),
        teamB: normalizeSignal(valueB, population.map(signal.get), signal.invert)
      }
    ];
  });
}

export function coverageBadges(profile: TeamSignalProfile): string[] {
  if (profile.hasXg && profile.hasMarketValue) return ["xG y mercado"];
  if (profile.hasMarketValue) return ["solo mercado"];
  if (profile.hasXg) return ["solo xG"];
  return ["fallback"];
}

export function coverageFilterValue(profile: TeamSignalProfile) {
  if (profile.hasXg && profile.hasMarketValue) return "xg_market";
  if (profile.hasXg) return "xg";
  if (profile.hasMarketValue) return "market";
  return "fallback";
}

export function normalizeName(value: string) {
  return value.trim().toLowerCase();
}

function normalizeSignal(value: number, values: Array<number | null>, invert = false) {
  const finiteValues = values.filter((item): item is number => item !== null && Number.isFinite(item));
  if (!finiteValues.length) return 50;
  const min = Math.min(...finiteValues);
  const max = Math.max(...finiteValues);
  if (max === min) return 50;
  const normalized = ((value - min) / (max - min)) * 100;
  const score = invert ? 100 - normalized : normalized;
  return Math.max(0, Math.min(100, Math.round(score)));
}

function firstNumber(...values: unknown[]) {
  for (const value of values) {
    const parsed = toNumber(value);
    if (parsed !== null) return parsed;
  }
  return null;
}

function toNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}
