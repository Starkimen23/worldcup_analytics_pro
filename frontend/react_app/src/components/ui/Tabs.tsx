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
    <div className={clsx("flex flex-wrap gap-2 rounded-xl border border-line bg-command-950/95 p-1 backdrop-blur-xl", className)} role="tablist">
      {tabs.map((tab) => (
        <button
          key={tab}
          onClick={() => onChange(tab)}
          role="tab"
          aria-selected={active === tab}
          className={clsx(
            "rounded-xl px-3 py-2 text-sm font-semibold transition",
            active === tab
              ? "bg-cyan-400/15 text-cyan-100 shadow-glow"
              : "text-slate-400 hover:bg-white/5 hover:text-white"
          )}
        >
          {tab}
        </button>
      ))}
    </div>
  );
}
