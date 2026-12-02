import { clsx } from "clsx";
import { AUTHOR_ROLE, BRAND_SIGNATURE } from "@/lib/brand";

export function BrandWatermark({
  variant = "subtle",
  className
}: {
  variant?: "subtle" | "badge" | "footer";
  className?: string;
}) {
  if (variant === "badge") {
    return (
      <div className={clsx("inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold text-blue-800", className)}>
        <span className="h-1.5 w-1.5 rounded-full bg-blue-600" />
        {AUTHOR_ROLE}
      </div>
    );
  }

  if (variant === "footer") {
    return (
      <div className={clsx("rounded-2xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600 shadow-sm", className)}>
        {BRAND_SIGNATURE}. Caso de estudio interactivo en Ciencia de Datos y Diseño Visual desplegado en harold.draftanalytica.com.
      </div>
    );
  }

  return (
    <p className={clsx("text-xs font-bold uppercase text-slate-500", className)}>
      {BRAND_SIGNATURE}
    </p>
  );
}
