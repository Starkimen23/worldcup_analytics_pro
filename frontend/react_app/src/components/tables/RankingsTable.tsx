"use client";

import { useMemo, useState } from "react";
import { ArrowUpDown } from "lucide-react";
import { clsx } from "clsx";
import { Badge } from "@/components/ui/Badge";
import { eurCompact, formatRank, formatScore, num } from "@/lib/formatters";
import type { UiRankingRow } from "@/lib/adapters";

type SortKey =
  | "position"
  | "teamName"
  | "modelScore"
  | "squadMarketValue"
  | "fifaRank"
  | "fifaPoints"
  | "eloRating"
  | "historicalScore"
  | "groupName"
  | "modelStatusLabel";

type SortDirection = "asc" | "desc";

const columns: Array<{
  key: SortKey;
  label: string;
  className?: string;
  render: (row: UiRankingRow) => React.ReactNode;
  sortValue: (row: UiRankingRow) => string | number | null;
}> = [
  {
    key: "position",
    label: "Posicion",
    className: "hidden sm:table-cell",
    render: (row) => row.position,
    sortValue: (row) => Number(row.position) || null
  },
  {
    key: "teamName",
    label: "Seleccion",
    render: (row) => <span className="font-bold text-cyan-100">{row.teamName}</span>,
    sortValue: (row) => row.teamName
  },
  {
    key: "modelScore",
    label: "Indice",
    render: (row) => <span className="data-mono">{formatScore(row.modelScore)}</span>,
    sortValue: (row) => row.modelScore
  },
  {
    key: "squadMarketValue",
    label: "Valor de plantilla",
    render: (row) => (
      <span title="Valor estimado de plantilla segun cobertura disponible." className="data-mono text-gold">
        {eurCompact(marketValue(row))}
      </span>
    ),
    sortValue: (row) => marketValue(row)
  },
  {
    key: "groupName",
    label: "Grupo",
    render: (row) => row.groupName || "No disponible",
    sortValue: (row) => row.groupName || ""
  },
  {
    key: "fifaRank",
    label: "Ranking ref.",
    className: "hidden md:table-cell",
    render: (row) => formatRank(row.fifaRank),
    sortValue: (row) => row.fifaRank
  },
  {
    key: "fifaPoints",
    label: "Puntos ref.",
    className: "hidden lg:table-cell",
    render: (row) => num(row.fifaPoints),
    sortValue: (row) => row.fifaPoints
  },
  {
    key: "eloRating",
    label: "Rating Elo",
    className: "hidden lg:table-cell",
    render: (row) => num(row.eloRating, 0),
    sortValue: (row) => row.eloRating
  },
  {
    key: "historicalScore",
    label: "Historico",
    className: "hidden xl:table-cell",
    render: (row) => num(row.historicalScore),
    sortValue: (row) => row.historicalScore
  },
  {
    key: "modelStatusLabel",
    label: "Cobertura",
    className: "hidden xl:table-cell",
    render: (row) => <Badge variant={row.modelStatus === "fifa_dominant_full_data" ? "green" : "gold"}>{row.modelStatusLabel}</Badge>,
    sortValue: (row) => row.modelStatusLabel
  }
];

export function RankingsTable({ rows }: { rows: UiRankingRow[] }) {
  const [sortKey, setSortKey] = useState<SortKey>("modelScore");
  const [sortDirection, setSortDirection] = useState<SortDirection>("desc");

  const sortedRows = useMemo(() => {
    const column = columns.find((item) => item.key === sortKey) || columns[2];
    return [...rows].sort((a, b) => {
      const aValue = column.sortValue(a);
      const bValue = column.sortValue(b);
      if (aValue === null || aValue === undefined || aValue === "") return 1;
      if (bValue === null || bValue === undefined || bValue === "") return -1;
      const result =
        typeof aValue === "number" && typeof bValue === "number"
          ? aValue - bValue
          : String(aValue).localeCompare(String(bValue), "es");
      return sortDirection === "asc" ? result : -result;
    });
  }, [rows, sortDirection, sortKey]);

  function toggleSort(key: SortKey) {
    if (key === sortKey) {
      setSortDirection((current) => (current === "asc" ? "desc" : "asc"));
      return;
    }
    setSortKey(key);
    setSortDirection(key === "teamName" || key === "groupName" || key === "modelStatusLabel" ? "asc" : "desc");
  }

  if (!rows.length) {
    return <div className="rounded-2xl border border-line bg-white/[0.03] p-8 text-center text-sm leading-6 text-slate-400">No hay rankings disponibles.</div>;
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-line">
      <div className="border-b border-line bg-white/[0.03] px-4 py-3 text-xs leading-5 text-slate-400">
        Valor estimado de plantilla segun cobertura disponible.
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-line">
          <thead className="bg-white/[0.04]">
            <tr>
              {columns.map((column) => (
                <th
                  key={column.key}
                  className={clsx(
                    "px-3 py-3 text-left text-xs font-bold uppercase leading-4 tracking-[0.08em] text-slate-500 md:px-4 md:tracking-[0.14em]",
                    column.className
                  )}
                >
                  <button
                    type="button"
                    onClick={() => toggleSort(column.key)}
                    className="inline-flex items-center gap-1 text-left transition hover:text-cyan-100"
                  >
                    {column.label}
                    <ArrowUpDown className={clsx("h-3.5 w-3.5", sortKey === column.key ? "text-cyan-200" : "text-slate-600")} />
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line bg-command-950/30">
            {sortedRows.map((row, index) => (
              <tr key={`${row.teamName}-${index}`} className={clsx("transition hover:bg-white/[0.04]", index % 2 ? "bg-white/[0.015]" : "")}>
                {columns.map((column) => (
                  <td
                    key={column.key}
                    className={clsx("max-w-[18rem] whitespace-normal break-words px-3 py-3 text-sm leading-5 text-slate-200 md:px-4", column.className)}
                  >
                    {column.render(row)}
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

function marketValue(row: UiRankingRow) {
  return row.raw.squad_market_value_eur ?? row.raw.top26_market_value_eur ?? row.raw.avg_player_market_value_eur ?? null;
}
