import { clsx } from "clsx";
import { BRAND_SIGNATURE, COMPANY_NAME } from "@/lib/brand";

export function BrandWatermark({
  variant = "subtle",
  className
}: {
  variant?: "subtle" | "badge" | "footer";
  className?: string;
}) {
  if (variant === "badge") {
    return (
      <div className={clsx("inline-flex items-center gap-2 rounded-full border border-gold/35 bg-gold/10 px-3 py-1 text-xs font-bold text-slate-950", className)}>
        <span className="h-1.5 w-1.5 rounded-full bg-gold" />
        {COMPANY_NAME}
      </div>
    );
  }

  if (variant === "footer") {
    return (
      <div className={clsx("rounded-lg border border-line bg-command-850/80 px-4 py-3 text-xs text-[rgb(var(--muted))]", className)}>
        {BRAND_SIGNATURE}. Una experiencia especial para seguir el Mundial 2026 con mas contexto.
      </div>
    );
  }

  return (
    <p className={clsx("text-xs font-bold uppercase text-[rgb(var(--muted))]", className)}>
      {BRAND_SIGNATURE}
    </p>
  );
}
