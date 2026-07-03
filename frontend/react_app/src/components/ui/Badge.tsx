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
    blue: "border-blue-500/20 bg-blue-50 text-blue-700",
    gold: "border-gold/40 bg-gold/10 text-slate-950",
    green: "border-pitch-500/25 bg-pitch-500/10 text-pitch-600",
    slate: "border-line bg-command-850/80 text-[rgb(var(--muted))]",
    red: "border-red-500/25 bg-red-50 text-red-700"
  };
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-[11px] font-bold uppercase",
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  );
}
