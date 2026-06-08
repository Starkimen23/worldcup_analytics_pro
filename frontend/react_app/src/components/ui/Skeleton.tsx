import { clsx } from "clsx";

export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx("animate-pulse rounded-xl bg-white/10", className)} />;
}

export function LoadingPanel({ label = "Cargando datos..." }: { label?: string }) {
  return (
    <div className="glass-card rounded-2xl p-6">
      <div className="mb-4 text-sm font-semibold text-slate-300">{label}</div>
      <div className="space-y-3">
        <Skeleton className="h-5 w-3/5" />
        <Skeleton className="h-5 w-4/5" />
        <Skeleton className="h-40 w-full" />
      </div>
    </div>
  );
}
