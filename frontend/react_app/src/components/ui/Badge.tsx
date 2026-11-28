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
    blue: "border-blue-200 bg-blue-50 text-blue-700",
    gold: "border-amber-200 bg-amber-50 text-amber-800",
    green: "border-emerald-200 bg-emerald-50 text-emerald-700",
    slate: "border-slate-200 bg-slate-100 text-slate-700",
    red: "border-rose-200 bg-rose-50 text-rose-700"
  };
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-bold uppercase tracking-wide",
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  );
}
