export function truncateLabel(label: string, maxLength = 22): string {
  const text = String(label || "").trim();
  if (text.length <= maxLength) return text;
  return `${text.slice(0, Math.max(0, maxLength - 3)).trim()}...`;
}

export function formatChartPercent(value?: number | null, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "No disponible";
  const parsed = Number(value);
  const percent = parsed <= 1 ? parsed * 100 : parsed;
  return `${percent.toFixed(digits)}%`;
}

export function getResponsiveChartHeight(rowCount: number, isMobile = false): number {
  const rows = Math.max(1, rowCount);
  const rowHeight = isMobile ? 42 : 34;
  const padding = isMobile ? 72 : 64;
  return Math.min(Math.max(rows * rowHeight + padding, isMobile ? 260 : 320), isMobile ? 560 : 760);
}

export function getChartDisplayLimit(isMobile = false, expanded = false): number {
  if (expanded) return isMobile ? 20 : 40;
  return isMobile ? 10 : 20;
}
