import type { LucideIcon } from "lucide-react";
import { ArrowUpRight } from "lucide-react";
import { Card } from "@/components/ui/Card";

export function MetricCard({
  title,
  value,
  subtitle,
  trend,
  icon: Icon
}: {
  title: string;
  value: string | number;
  subtitle?: string;
  trend?: string;
  icon?: LucideIcon;
}) {
  return (
    <Card className="group transition duration-300 hover:-translate-y-1 hover:border-blue-500/25 hover:shadow-glass">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{title}</p>
          <p className="mt-3 text-3xl font-black text-[rgb(var(--ink))]">{value}</p>
          {subtitle ? <p className="mt-2 text-sm text-[rgb(var(--muted))]">{subtitle}</p> : null}
        </div>
        {Icon ? (
          <div className="rounded-lg border border-cyan-400/25 bg-cyan-500/10 p-2 text-cyan-400">
            <Icon className="h-5 w-5" />
          </div>
        ) : null}
      </div>
      {trend ? (
        <div className="mt-4 inline-flex items-center gap-1 rounded-full bg-pitch-500/10 px-2 py-1 text-xs font-semibold text-pitch-600">
          <ArrowUpRight className="h-3 w-3" />
          {trend}
        </div>
      ) : null}
    </Card>
  );
}
