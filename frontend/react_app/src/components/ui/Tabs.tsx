"use client";

import { clsx } from "clsx";

export function Tabs({
  tabs,
  active,
  onChange,
  className
}: {
  tabs: string[];
  active: string;
  onChange: (tab: string) => void;
  className?: string;
}) {
  return (
    <div className={clsx("flex flex-wrap gap-2 rounded-lg border border-line bg-command-850/90 p-1 shadow-sm backdrop-blur-xl", className)} role="tablist">
      {tabs.map((tab) => (
        <button
          key={tab}
          onClick={() => onChange(tab)}
          role="tab"
          aria-selected={active === tab}
          className={clsx(
            "rounded-xl px-3 py-2 text-sm font-semibold transition",
            active === tab
              ? "bg-blue-600 text-white shadow-glow"
              : "text-[rgb(var(--muted))] hover:bg-command-900 hover:text-[rgb(var(--ink))]"
          )}
        >
          {tab}
        </button>
      ))}
    </div>
  );
}
