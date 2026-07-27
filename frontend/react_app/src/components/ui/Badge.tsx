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
    blue: "border-blue-400/30 bg-blue-500/10 text-cyan-400",
    gold: "border-gold/45 bg-gold/10 text-gold",
    green: "border-pitch-500/30 bg-pitch-500/10 text-pitch-500",
    slate: "border-line bg-command-900/80 text-[rgb(var(--muted))]",
    red: "border-red-400/30 bg-red-500/10 text-red-300"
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
