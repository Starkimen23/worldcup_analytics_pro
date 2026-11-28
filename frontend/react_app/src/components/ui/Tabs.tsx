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
    <div
      className={clsx(
        "flex flex-wrap gap-1.5 rounded-2xl border border-slate-200 bg-slate-100/80 p-1.5 shadow-sm",
        className
      )}
      role="tablist"
    >
      {tabs.map((tab) => (
        <button
          key={tab}
          onClick={() => onChange(tab)}
          role="tab"
          aria-selected={active === tab}
          className={clsx(
            "rounded-xl px-3.5 py-2 text-sm font-semibold transition",
            active === tab
              ? "bg-white text-blue-700 shadow-sm ring-1 ring-slate-200"
              : "text-slate-600 hover:bg-white/60 hover:text-slate-900"
          )}
        >
          {tab}
        </button>
      ))}
    </div>
  );
}
