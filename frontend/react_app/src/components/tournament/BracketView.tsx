import { Trophy } from "lucide-react";
import type { UiBracketMatch } from "@/lib/adapters";
import { pct } from "@/lib/formatters";
import { Badge } from "@/components/ui/Badge";

export function BracketView({
  rounds,
  champion
}: {
  rounds: { title: string; matches: UiBracketMatch[] }[];
  champion?: string;
}) {
  const hasMatches = rounds.some((round) => round.matches.length > 0);
  if (!hasMatches) {
    return (
      <div className="rounded-2xl border border-line bg-white/[0.03] p-8 text-center text-sm text-slate-400">
        Ejecuta una simulacion unica para visualizar la llave completa hasta la final.
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {champion ? (
        <div className="flex items-center justify-between rounded-2xl border border-gold/30 bg-gold/10 p-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-gold">Campeon simulado</p>
            <h3 className="mt-1 text-2xl font-black text-white">{champion}</h3>
          </div>
          <Trophy className="h-9 w-9 text-gold" />
        </div>
      ) : null}
      <div className="grid gap-4 overflow-x-auto xl:grid-cols-5">
        {rounds.map((round) => (
          <section key={round.title} className="min-w-[220px] rounded-2xl border border-line bg-command-950/40 p-3">
            <div className="mb-3 flex items-center justify-between">
              <h4 className="text-sm font-black text-white">{round.title}</h4>
              <Badge variant="slate">{round.matches.length}</Badge>
            </div>
            <div className="space-y-3">
              {round.matches.map((match, index) => (
                <BracketMatchCard key={`${round.title}-${match.matchId || index}`} match={match} />
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}

function BracketMatchCard({ match }: { match: UiBracketMatch }) {
  return (
    <div className="rounded-xl border border-line bg-white/[0.035] p-3">
      <div className="mb-2 flex items-center justify-between text-[11px] text-slate-500">
        <span>{match.matchId || "Partido"}</span>
        {match.score ? <span>{match.decidedBy}</span> : <span>Pendiente</span>}
      </div>
      <TeamLine
        team={match.teamA}
        score={match.score?.split("-")[0]}
        probability={match.probabilityA}
        regularWinProbability={match.regularWinProbabilityA}
        advanceProbability={match.advanceProbabilityA}
        winner={match.winner === match.teamA}
      />
      <TeamLine
        team={match.teamB}
        score={match.score?.split("-")[1]}
        probability={match.probabilityB}
        regularWinProbability={match.regularWinProbabilityB}
        advanceProbability={match.advanceProbabilityB}
        winner={match.winner === match.teamB}
      />
      {match.upsetLabel ? (
        <div className="mt-2 rounded-lg border border-gold/30 bg-gold/10 px-2 py-1 text-xs text-gold">
          {match.upsetLabel}
        </div>
      ) : null}
      {match.winner && match.winner !== "No disponible" ? (
        <div className="mt-2 rounded-lg border border-pitch-500/20 bg-pitch-500/10 px-2 py-1 text-xs text-pitch-500">
          Avanza: {match.winner}
        </div>
      ) : null}
    </div>
  );
}

function TeamLine({
  team,
  score,
  probability,
  regularWinProbability,
  advanceProbability,
  winner
}: {
  team: string;
  score?: string;
  probability?: number | null;
  regularWinProbability?: number | null;
  advanceProbability?: number | null;
  winner?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-3 border-t border-line/60 py-2 first:border-t-0">
      <span className={winner ? "font-bold text-white" : "text-slate-300"}>{team}</span>
      <div className="flex flex-col items-end gap-1 text-xs">
        {advanceProbability !== null && advanceProbability !== undefined ? (
          <span className="text-cyan-200">Avanza: {pct(advanceProbability)}</span>
        ) : null}
        {regularWinProbability !== null && regularWinProbability !== undefined ? (
          <span className="text-slate-500">Gana en 90&apos;: {pct(regularWinProbability)}</span>
        ) : probability !== null && probability !== undefined ? (
          <span className="text-slate-500">{pct(probability)}</span>
        ) : null}
        {score ? <span className={winner ? "font-black text-gold" : "font-semibold text-slate-300"}>{score}</span> : null}
      </div>
    </div>
  );
}
