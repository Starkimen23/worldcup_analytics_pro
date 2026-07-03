"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { pct } from "@/lib/formatters";

export function ProbabilityBarChart({ data }: { data: { label: string; probability: number; color?: string }[] }) {
  return (
    <div className="h-72 rounded-2xl border border-line bg-white/[0.03] p-4">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ left: 6, right: 16, top: 20, bottom: 6 }}>
          <CartesianGrid stroke="rgba(148,163,184,0.13)" vertical={false} />
          <XAxis dataKey="label" stroke="#94a3b8" fontSize={12} />
          <YAxis stroke="#94a3b8" fontSize={12} tickFormatter={(value) => pct(Number(value), 0)} />
          <Tooltip
            formatter={(value) => pct(Number(value))}
            contentStyle={{
              background: "rgb(var(--surface) / 0.96)",
              border: "1px solid rgb(var(--line) / 0.80)",
              borderRadius: 14,
              color: "rgb(var(--ink))"
            }}
          />
          <Bar dataKey="probability" fill="#2563EB" radius={[10, 10, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
