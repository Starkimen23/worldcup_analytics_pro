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
  const boundedProbability = Math.max(0, Math.min(1, probability ?? 0));
  const styles = {
    blue: {
      shell: "border-blue-500/20 bg-blue-50",
      bar: "bg-blue-600",
      text: "text-blue-700"
    },
    gold: {
      shell: "border-gold/40 bg-gold/10",
      bar: "bg-gold",
      text: "text-slate-950"
    },
    green: {
      shell: "border-pitch-500/25 bg-pitch-500/10",
      bar: "bg-pitch-500",
      text: "text-pitch-600"
    }
  };
  const style = styles[variant];
  return (
    <div className={clsx("rounded-lg border p-5 shadow-sm transition duration-300 hover:-translate-y-1", style.shell)}>
      <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{label}</p>
      <p className="mt-2 text-lg font-semibold text-[rgb(var(--ink))]">{team}</p>
      <p className={clsx("mt-4 text-4xl font-black", style.text)}>{pct(probability)}</p>
      <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/70">
        <div className={clsx("h-full rounded-full transition-[width] duration-700", style.bar)} style={{ width: `${boundedProbability * 100}%` }} />
      </div>
    </div>
  );
}
