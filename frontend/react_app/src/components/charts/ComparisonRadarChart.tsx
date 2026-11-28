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
              <PolarGrid stroke="rgba(100,116,139,0.22)" />
              <PolarAngleAxis dataKey="metric" tick={{ fill: "#334155", fontSize: 12 }} />
              <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fill: "#64748b", fontSize: 11 }} />
              <Radar name={teamA} dataKey="teamA" stroke="#2563eb" fill="#2563eb" fillOpacity={0.18} />
              <Radar name={teamB} dataKey="teamB" stroke="#d97706" fill="#d97706" fillOpacity={0.16} />
              <Tooltip
                contentStyle={{
                  background: "#ffffff",
                  border: "1px solid #cbd5e1",
                  borderRadius: 12,
                  color: "#0f172a"
                }}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="rounded-2xl border border-slate-200 bg-slate-50 p-8 text-center text-sm leading-6 text-slate-600">
          No hay suficientes senales comunes para dibujar el radar.
        </div>
      )}
      {note ? <p className="mt-4 text-xs leading-6 text-slate-500">{note}</p> : null}
      <div className="mt-4 flex flex-wrap gap-3 text-xs font-bold">
        <span className="inline-flex items-center gap-2 text-blue-700">
          <span className="h-2.5 w-2.5 rounded-full bg-blue-600" />
          {teamA}
        </span>
        <span className="inline-flex items-center gap-2 text-amber-700">
          <span className="h-2.5 w-2.5 rounded-full bg-amber-600" />
          {teamB}
        </span>
      </div>
    </Card>
  );
}
