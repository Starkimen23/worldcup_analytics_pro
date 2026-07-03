import { clsx } from "clsx";

export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx("animate-pulse rounded-lg bg-slate-200/80", className)} />;
}

export function LoadingPanel({ label = "Leyendo senales del partido..." }: { label?: string }) {
  return (
    <div className="glass-card rounded-lg p-6">
      <div className="mb-4 text-sm font-semibold text-[rgb(var(--muted))]">{label}</div>
      <div className="space-y-3">
        <Skeleton className="h-5 w-3/5" />
        <Skeleton className="h-5 w-4/5" />
        <Skeleton className="h-40 w-full" />
      </div>
    </div>
  );
}
