import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import { clsx } from "clsx";

type AlertKind = "info" | "success" | "warning" | "error";

export function Alert({
  title,
  children,
  kind = "info"
}: {
  title: string;
  children?: React.ReactNode;
  kind?: AlertKind;
}) {
  const styles = {
    info: "border-blue-200 bg-blue-50/80 text-blue-950",
    success: "border-emerald-200 bg-emerald-50/80 text-emerald-950",
    warning: "border-amber-200 bg-amber-50/80 text-amber-950",
    error: "border-rose-200 bg-rose-50/80 text-rose-950"
  };
  const Icon = kind === "success" ? CheckCircle2 : kind === "info" ? Info : AlertTriangle;
  return (
    <div className={clsx("rounded-2xl border p-4 shadow-sm", styles[kind])}>
      <div className="flex items-start gap-3">
        <Icon className="mt-0.5 h-5 w-5 shrink-0" />
        <div>
          <p className="font-semibold">{title}</p>
          {children ? <div className="mt-1 text-sm opacity-85">{children}</div> : null}
        </div>
      </div>
    </div>
  );
}
