import { clsx } from "clsx";
import type { ReactNode } from "react";
import { safeValue } from "@/lib/formatters";

export function DataTable<T extends Record<string, unknown>>({
  rows,
  columns,
  empty = "No hay datos disponibles."
}: {
  rows: T[];
  columns: { key: keyof T | string; label: string; render?: (row: T) => ReactNode }[];
  empty?: string;
}) {
  if (!rows.length) {
    return <div className="rounded-2xl border border-line bg-white/[0.03] p-8 text-center text-sm leading-6 text-slate-400">{empty}</div>;
  }
  return (
    <div className="overflow-hidden rounded-2xl border border-line">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-line">
          <thead className="bg-white/[0.04]">
            <tr>
              {columns.map((column) => (
                <th key={String(column.key)} className="max-w-[10rem] px-3 py-3 text-left text-xs font-bold uppercase leading-4 tracking-[0.08em] text-slate-500 md:px-4 md:tracking-[0.14em]">
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line bg-command-950/30">
            {rows.map((row, index) => (
              <tr key={index} className={clsx("transition hover:bg-white/[0.04]", index % 2 ? "bg-white/[0.015]" : "")}>
                {columns.map((column) => (
                  <td key={String(column.key)} className="max-w-[18rem] whitespace-normal break-words px-3 py-3 text-sm leading-5 text-slate-200 md:px-4">
                    {column.render ? column.render(row) : safeValue(row[column.key as keyof T])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
