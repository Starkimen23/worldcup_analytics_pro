"use client";

import { clsx } from "clsx";

export function Tabs({
  tabs,
  active,
  onChange
}: {
  tabs: string[];
  active: string;
  onChange: (tab: string) => void;
}) {
  return (
    <div className="flex flex-wrap gap-2 rounded-2xl border border-line bg-white/[0.03] p-1">
      {tabs.map((tab) => (
        <button
          key={tab}
          onClick={() => onChange(tab)}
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
