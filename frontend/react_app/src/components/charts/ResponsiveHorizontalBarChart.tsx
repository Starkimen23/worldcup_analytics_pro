"use client";

import { useEffect, useMemo, useState } from "react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import {
  formatChartPercent,
  getChartDisplayLimit,
  getResponsiveChartHeight,
  truncateLabel
} from "@/lib/chartFormatters";
import { num } from "@/lib/formatters";

export type ResponsiveBarRow = {
  label: string;
  value: number;
  detail?: string;
};

export function ResponsiveHorizontalBarChart({
  title,
  subtitle,
  data,
  color = "#22d3ee",
  valueMode = "score",
  valueFormatter
}: {
  title: string;
  subtitle?: string;
  data: ResponsiveBarRow[];
  color?: string;
  valueMode?: "score" | "percent";
  valueFormatter?: (value: number) => string;
}) {
  const [isMobile, setIsMobile] = useState(false);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    const update = () => setIsMobile(window.innerWidth < 768);
    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);

  const cleanData = useMemo(
    () =>
      data
        .filter((row) => Number.isFinite(row.value))
        .sort((a, b) => b.value - a.value),
    [data]
  );
  const limit = getChartDisplayLimit(isMobile, expanded);
  const visibleData = cleanData.slice(0, limit);
  const maxValue = Math.max(...visibleData.map((row) => row.value), 1);
  const chartHeight = getResponsiveChartHeight(visibleData.length, isMobile);
  const formatter = valueFormatter || ((value: number) => (valueMode === "percent" ? formatChartPercent(value) : num(value, 1)));

  return (
    <Card className="overflow-hidden">
      <CardHeader
        title={title}
        subtitle={subtitle}
        action={
          cleanData.length > getChartDisplayLimit(isMobile, false) ? (
            <Button variant="ghost" onClick={() => setExpanded((value) => !value)}>
              {expanded ? "Ver menos" : "Ver mas"}
            </Button>
          ) : null
        }
      />
      <div className="overflow-x-auto pb-1">
        <div className="min-w-[360px] space-y-3 pr-1 sm:min-w-[460px]" style={{ minHeight: chartHeight }}>
          {visibleData.map((row, index) => {
            const width = `${Math.max(5, (row.value / maxValue) * 100)}%`;
            return (
              <div key={`${row.label}-${index}`} className="grid grid-cols-[112px_1fr_64px] items-center gap-2 sm:grid-cols-[150px_1fr_76px] md:grid-cols-[190px_1fr_88px] md:gap-3">
                <div title={row.label} className="min-w-0">
                  <p className="text-xs font-semibold leading-4 text-white sm:text-sm">{truncateLabel(row.label, isMobile ? 16 : 26)}</p>
                  {row.detail ? <p className="truncate text-xs text-slate-500">{row.detail}</p> : null}
                </div>
                <div className="h-8 rounded-full border border-white/5 bg-white/[0.04] p-1">
                  <div
                    title={`${row.label}: ${formatter(row.value)}`}
                    className="h-full rounded-full shadow-glow"
                    style={{ width, background: `linear-gradient(90deg, ${color}, rgba(34,211,238,0.72))` }}
                  />
                </div>
                <div className="data-mono text-right text-sm font-black text-cyan-100">{formatter(row.value)}</div>
              </div>
            );
          })}
          {!visibleData.length ? (
            <div className="rounded-2xl border border-line bg-white/[0.04] p-5 text-sm text-slate-400">
              Datos no disponibles todavia.
            </div>
          ) : null}
        </div>
      </div>
    </Card>
  );
}
