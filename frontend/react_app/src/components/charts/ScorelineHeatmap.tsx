import { pct } from "@/lib/formatters";
import type { Scoreline } from "@/lib/api";

export function ScorelineHeatmap({ scorelines = [], scoreMatrix }: { scorelines?: Scoreline[]; scoreMatrix?: Scoreline[] }) {
  const matrixRows = (scoreMatrix?.length ? scoreMatrix : scorelines).map(normalizeScoreline);
  const cells = Array.from({ length: 36 }, (_, index) => {
    const a = index % 6;
    const b = Math.floor(index / 6);
    const found = matrixRows.find((row) => row.team_a_goals === a && row.team_b_goals === b);
    const probability = found?.probability || 0;
    return { a, b, probability };
  });
  const max = Math.max(...cells.map((cell) => cell.probability), 0.01);

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <p className="font-semibold text-slate-900">Heatmap marcador 0-0 a 5-5</p>
        <p className="text-xs text-slate-500">A horizontal / B vertical</p>
      </div>
      <div className="grid grid-cols-6 gap-2">
        {cells.map((cell) => (
          <div
            key={`${cell.a}-${cell.b}`}
            className="rounded-xl border border-slate-200 p-2 text-center"
            style={{ background: `rgb(37 99 235 / ${0.04 + (cell.probability / max) * 0.22})` }}
          >
            <p className="text-xs font-bold text-slate-900">
              {cell.a}-{cell.b}
            </p>
            <p className="mt-1 text-[10px] text-slate-600">{pct(cell.probability)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function normalizeScoreline(row: Scoreline): Scoreline {
  if (row.team_a_goals !== undefined && row.team_b_goals !== undefined) return row;
  const [a, b] = String(row.scoreline || "0-0")
    .split("-")
    .map((part) => Number(part));
  return {
    ...row,
    team_a_goals: Number.isFinite(a) ? a : 0,
    team_b_goals: Number.isFinite(b) ? b : 0
  };
}
