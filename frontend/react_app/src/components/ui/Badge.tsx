import { clsx } from "clsx";

type BadgeVariant = "blue" | "gold" | "green" | "slate" | "red";

export function Badge({
  children,
  variant = "slate",
  className
}: {
  children: React.ReactNode;
  variant?: BadgeVariant;
  className?: string;
}) {
  const variants = {
    blue: "border-cyan-400/30 bg-cyan-400/10 text-cyan-200",
    gold: "border-gold/40 bg-gold/10 text-gold",
    green: "border-pitch-500/30 bg-pitch-500/10 text-pitch-500",
    slate: "border-slate-500/30 bg-slate-500/10 text-slate-200",
    red: "border-red-400/30 bg-red-400/10 text-red-200"
  };
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-bold uppercase tracking-[0.16em]",
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  );
}
