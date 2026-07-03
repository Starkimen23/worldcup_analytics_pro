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
    info: "border-blue-500/20 bg-blue-50 text-blue-800",
    success: "border-pitch-500/25 bg-pitch-500/10 text-pitch-600",
    warning: "border-gold/40 bg-gold/10 text-slate-950",
    error: "border-red-500/25 bg-red-50 text-red-700"
  };
  const Icon = kind === "success" ? CheckCircle2 : kind === "info" ? Info : AlertTriangle;
  return (
    <div className={clsx("rounded-lg border p-4 shadow-sm", styles[kind])}>
      <div className="flex items-start gap-3">
        <Icon className="mt-0.5 h-5 w-5 shrink-0" />
        <div>
          <p className="font-semibold">{title}</p>
          {children ? <div className="mt-1 text-sm text-current/80">{children}</div> : null}
        </div>
      </div>
    </div>
  );
}
