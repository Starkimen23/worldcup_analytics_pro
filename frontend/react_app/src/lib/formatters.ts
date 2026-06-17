import { getFieldLabel, getModelLabel, getStatusLabel } from "@/lib/displayLabels";

export function pct(value?: number | null, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "No disponible";
  return `${(value * 100).toFixed(digits)}%`;
}

export function num(value?: number | string | null, digits = 2): string {
  if (value === null || value === undefined || value === "") return "No disponible";
  const parsed = typeof value === "number" ? value : Number(value);
  if (Number.isNaN(parsed)) return String(value);
  return parsed.toLocaleString("es-MX", {
    maximumFractionDigits: digits,
    minimumFractionDigits: parsed % 1 === 0 ? 0 : Math.min(digits, 2)
  });
}

export function eur(value?: number | string | null): string {
  if (value === null || value === undefined || value === "") return "No disponible";
  const parsed = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(parsed)) return "No disponible";
  return new Intl.NumberFormat("es-MX", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0
  }).format(parsed);
}

export function eurCompact(value?: number | string | null): string {
  if (value === null || value === undefined || value === "") return "No disponible";
  const parsed = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(parsed)) return "No disponible";
  const abs = Math.abs(parsed);
  if (abs >= 1_000_000) {
    return `EUR ${formatCompactUnit(parsed / 1_000_000)}M`;
  }
  if (abs >= 1_000) {
    return `EUR ${formatCompactUnit(parsed / 1_000)}K`;
  }
  return `EUR ${formatCompactUnit(parsed)}`;
}

export function csvFromRows<T extends Record<string, unknown>>(rows: T[]): string {
  if (!rows.length) return "";
  const headers = Object.keys(rows[0]);
  const escape = (value: unknown) => `"${String(value ?? "").replace(/"/g, '""')}"`;
  const csv = [headers.join(","), ...rows.map((row) => headers.map((header) => escape(row[header])).join(","))].join("\n");
  return `\uFEFF${csv}`;
}

export function downloadText(filename: string, text: string, mime = "text/plain") {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export function topEntries(probabilities?: Record<string, number>, limit = 10) {
  return Object.entries(probabilities || {})
    .map(([team, probability]) => ({ team, probability }))
    .sort((a, b) => b.probability - a.probability)
    .slice(0, limit);
}

export function formatPercent(value?: number | null, digits = 1): string {
  return pct(value, digits);
}

export function formatProbability(value?: number | null, digits = 1): string {
  return pct(value, digits);
}

export function formatScore(value?: number | string | null, digits = 1): string {
  return num(value, digits);
}

export function formatRank(value?: number | string | null): string {
  if (value === null || value === undefined || value === "") return "No disponible";
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return "No disponible";
  return `#${Math.round(parsed)}`;
}

export function formatNumber(value?: number | string | null, digits = 2): string {
  return num(value, digits);
}

export function formatModelName(modelVersion?: string | null): string {
  return getModelLabel(modelVersion);
}

export function formatModelStatus(status?: string | null): string {
  return getStatusLabel(status);
}

export function formatFieldLabel(field?: string | null): string {
  return getFieldLabel(field);
}

export function formatTeamName(teamName?: unknown): string {
  if (teamName === null || teamName === undefined || teamName === "") return "No disponible";
  const raw = String(teamName).trim();
  const fixes: Record<string, string> = {
    "TÃ¼rkiye": "Türkiye",
    "CuraÃ§ao": "Curaçao",
    "CÃ´te d'Ivoire": "Côte d'Ivoire",
    USA: "United States"
  };
  return fixes[raw] || raw;
}

export function formatGroupName(groupName?: unknown): string {
  if (groupName === null || groupName === undefined || groupName === "") return "No disponible";
  const raw = String(groupName).trim();
  return raw.startsWith("Group ") ? `Grupo ${raw.replace("Group ", "")}` : raw;
}

export function safeValue(value?: unknown, fallback = "No disponible"): string {
  if (value === null || value === undefined || value === "") return fallback;
  if (typeof value === "number" && !Number.isFinite(value)) return fallback;
  const text = String(value);
  if (["undefined", "null", "NaN", "{}"].includes(text)) return fallback;
  return text;
}

function formatCompactUnit(value: number): string {
  const digits = Math.abs(value) >= 1000 || Number.isInteger(value) ? 0 : 1;
  return value.toLocaleString("es-MX", {
    maximumFractionDigits: digits,
    minimumFractionDigits: 0
  });
}
