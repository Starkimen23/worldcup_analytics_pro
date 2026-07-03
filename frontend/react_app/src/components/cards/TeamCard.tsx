import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { formatRank, formatScore, num } from "@/lib/formatters";

export function TeamCard({
  team,
  group,
  fifaRank,
  elo,
  modelScore,
  badges = []
}: {
  team: string;
  group?: string;
  fifaRank?: number;
  elo?: number;
  modelScore?: number;
  badges?: string[];
}) {
  return (
    <Card className="transition hover:-translate-y-1 hover:border-gold/40 hover:shadow-glass">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xl font-black text-[rgb(var(--ink))]">{team}</p>
          <p className="mt-1 text-sm text-[rgb(var(--muted))]">{group || "Sin grupo cargado"}</p>
        </div>
        {badges.map((badge) => (
          <Badge key={badge} variant={badge.toLowerCase().includes("host") ? "gold" : "blue"}>
            {badge}
          </Badge>
        ))}
      </div>
      <div className="mt-5 grid grid-cols-3 gap-3">
        <MiniMetric label="Ranking ref." value={formatRank(fifaRank)} />
        <MiniMetric label="Rating Elo" value={num(elo, 0)} />
        <MiniMetric label="Indice" value={formatScore(modelScore)} />
      </div>
    </Card>
  );
}

function MiniMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-command-900/70 p-3">
      <p className="text-[10px] font-bold uppercase text-[rgb(var(--muted))]">{label}</p>
      <p className="mt-1 text-sm font-bold text-[rgb(var(--ink))]">{value}</p>
    </div>
  );
}
