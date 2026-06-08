import { clsx } from "clsx";
import { pct } from "@/lib/formatters";

export function ProbabilityCard({
  team,
  probability,
  label,
  variant = "blue"
}: {
  team: string;
  probability?: number;
  label: string;
  variant?: "blue" | "gold" | "green";
}) {
  const styles = {
    blue: "from-blue-600/22 to-cyan-400/12 border-cyan-400/28",
    gold: "from-gold/22 to-gold/8 border-gold/40",
    green: "from-pitch-500/18 to-pitch-500/8 border-pitch-500/30"
  };
  return (
    <div className={clsx("rounded-2xl border bg-gradient-to-br p-5", styles[variant])}>
      <p className="text-xs font-bold uppercase tracking-[0.18em] text-slate-400">{label}</p>
      <p className="mt-2 text-lg font-semibold text-white">{team}</p>
      <p className="mt-4 data-mono text-4xl font-black text-white">{pct(probability)}</p>
    </div>
  );
}
