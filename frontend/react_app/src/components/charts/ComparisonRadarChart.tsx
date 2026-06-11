"use client";

import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip } from "recharts";
import { Card, CardHeader } from "@/components/ui/Card";

export function ComparisonRadarChart({
  title,
  subtitle = "Radar normalizado 0-100",
  data,
  teamA,
  teamB,
  note
}: {
  title: string;
  subtitle?: string;
  data: { metric: string; teamA: number; teamB: number }[];
  teamA: string;
  teamB: string;
  note?: string;
}) {
  return (
    <Card>
      <CardHeader title={title} subtitle={subtitle} />
      {data.length ? (
        <div className="h-80 sm:h-96">
          <ResponsiveContainer width="100%" height="100%">
            <RadarChart data={data} margin={{ top: 18, right: 24, bottom: 18, left: 24 }}>
              <PolarGrid stroke="rgba(148,163,184,0.22)" />
              <PolarAngleAxis dataKey="metric" tick={{ fill: "#cbd5e1", fontSize: 12 }} />
              <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <Radar name={teamA} dataKey="teamA" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.2} />
              <Radar name={teamB} dataKey="teamB" stroke="#C4A84B" fill="#C4A84B" fillOpacity={0.18} />
              <Tooltip
                contentStyle={{
                  background: "#07111f",
                  border: "1px solid rgba(148, 163, 184, 0.22)",
                  borderRadius: 12,
                  color: "#e2e8f0"
                }}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="rounded-2xl border border-line bg-white/[0.03] p-8 text-center text-sm leading-6 text-slate-400">
          No hay suficientes señales comunes para dibujar el radar.
        </div>
      )}
      {note ? <p className="mt-4 text-xs leading-6 text-slate-500">{note}</p> : null}
      <div className="mt-4 flex flex-wrap gap-3 text-xs font-bold">
        <span className="inline-flex items-center gap-2 text-cyan-200">
          <span className="h-2.5 w-2.5 rounded-full bg-cyan-400" />
          {teamA}
        </span>
        <span className="inline-flex items-center gap-2 text-gold">
          <span className="h-2.5 w-2.5 rounded-full bg-gold" />
          {teamB}
        </span>
      </div>
    </Card>
  );
}
