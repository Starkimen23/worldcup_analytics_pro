"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { Card, CardHeader } from "@/components/ui/Card";

const COLORS = ["#22d3ee", "#2563eb", "#C4A84B", "#2dd46f", "#94a3b8"];

export function DonutChartCard({
  title,
  subtitle,
  data
}: {
  title: string;
  subtitle?: string;
  data: { name: string; value: number }[];
}) {
  return (
    <Card>
      <CardHeader title={title} subtitle={subtitle} />
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius={70} outerRadius={104} paddingAngle={3}>
              {data.map((_, index) => (
                <Cell key={index} fill={COLORS[index % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                background: "rgba(7,17,31,0.94)",
                border: "1px solid rgba(148,163,184,0.25)",
                borderRadius: 14,
                color: "#e5edf7"
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}
