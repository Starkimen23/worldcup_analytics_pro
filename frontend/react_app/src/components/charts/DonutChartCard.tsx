"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { Card, CardHeader } from "@/components/ui/Card";

const COLORS = ["#2563EB", "#06B6D4", "#D4AF37", "#16A34A", "#94A3B8"];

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
                background: "rgb(var(--surface) / 0.96)",
                border: "1px solid rgb(var(--line) / 0.80)",
                borderRadius: 14,
                color: "rgb(var(--ink))"
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}
