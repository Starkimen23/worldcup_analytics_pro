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
    <Card className="group transition duration-300 hover:-translate-y-1 hover:border-cyan-400/35">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-slate-500">{title}</p>
          <p className="mt-3 data-mono text-3xl font-black text-white">{value}</p>
          {subtitle ? <p className="mt-2 text-sm text-slate-400">{subtitle}</p> : null}
        </div>
        {Icon ? (
          <div className="rounded-xl border border-cyan-400/20 bg-cyan-400/10 p-2 text-cyan-200">
            <Icon className="h-5 w-5" />
          </div>
        ) : null}
      </div>
      {trend ? (
        <div className="mt-4 inline-flex items-center gap-1 rounded-full bg-pitch-500/10 px-2 py-1 text-xs font-semibold text-pitch-500">
          <ArrowUpRight className="h-3 w-3" />
          {trend}
        </div>
      ) : null}
    </Card>
  );
}
