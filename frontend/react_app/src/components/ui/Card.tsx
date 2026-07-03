import { clsx } from "clsx";
import type { HTMLAttributes } from "react";

export function Card({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={clsx("glass-card rounded-lg p-5 premium-ring transition duration-300", className)} {...props}>
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  subtitle,
  action
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex items-start justify-between gap-4 border-b border-line/80 pb-4">
      <div>
        <h3 className="text-lg font-semibold text-[rgb(var(--ink))]">{title}</h3>
        {subtitle ? <p className="mt-1 text-sm text-[rgb(var(--muted))]">{subtitle}</p> : null}
      </div>
      {action}
    </div>
  );
}
