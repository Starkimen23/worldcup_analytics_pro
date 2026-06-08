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
    info: "border-cyan-400/30 bg-cyan-400/10 text-cyan-100",
    success: "border-pitch-500/30 bg-pitch-500/10 text-pitch-500",
    warning: "border-gold/40 bg-gold/10 text-gold",
    error: "border-red-400/30 bg-red-400/10 text-red-200"
  };
  const Icon = kind === "success" ? CheckCircle2 : kind === "info" ? Info : AlertTriangle;
  return (
    <div className={clsx("rounded-2xl border p-4", styles[kind])}>
      <div className="flex items-start gap-3">
        <Icon className="mt-0.5 h-5 w-5 shrink-0" />
        <div>
          <p className="font-semibold">{title}</p>
          {children ? <div className="mt-1 text-sm text-slate-300">{children}</div> : null}
        </div>
      </div>
    </div>
  );
}
