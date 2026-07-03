"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardHeader } from "@/components/ui/Card";
import { ResponsiveHorizontalBarChart } from "@/components/charts/ResponsiveHorizontalBarChart";

type Row = Record<string, string | number | undefined>;

export function BarChartCard({
  title,
  subtitle,
  data,
  xKey,
  yKey,
  color = "#22d3ee",
  layout = "horizontal"
}: {
  title: string;
  subtitle?: string;
  data: Row[];
  xKey: string;
  yKey: string;
  color?: string;
  layout?: "horizontal" | "vertical";
}) {
  if (layout === "vertical") {
    return (
      <ResponsiveHorizontalBarChart
        title={title}
        subtitle={subtitle}
        color={color}
        data={data.map((row) => ({
          label: String(row[yKey] || "No disponible"),
          value: Number(row[xKey] || 0)
        }))}
      />
    );
  }

  return (
    <Card className="min-h-[380px]">
      <CardHeader title={title} subtitle={subtitle} />
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="horizontal" margin={{ left: 8, right: 18, top: 10, bottom: 6 }}>
            <CartesianGrid stroke="rgba(148,163,184,0.13)" vertical />
            <XAxis dataKey={xKey} stroke="#94a3b8" fontSize={12} />
            <YAxis stroke="#94a3b8" fontSize={12} />
            <Bar dataKey={yKey} fill={color} radius={[8, 8, 0, 0]} />
            <Tooltip
              contentStyle={{
                background: "rgb(var(--surface) / 0.96)",
                border: "1px solid rgb(var(--line) / 0.80)",
                borderRadius: 14,
                color: "rgb(var(--ink))"
              }}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}
