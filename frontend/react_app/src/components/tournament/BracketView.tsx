"use client";

import { motion } from "framer-motion";
import { ChevronRight, Trophy } from "lucide-react";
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
      <div className="rounded-lg border border-line bg-white/[0.03] p-8 text-center text-sm text-slate-400">
        Ejecuta una simulacion unica para visualizar la llave completa hasta la final.
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {champion ? (
        <motion.div
          className="flex items-center justify-between rounded-lg border border-gold/30 bg-gold/10 p-4"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-gold">Campeon simulado</p>
            <h3 className="mt-1 text-2xl font-black text-white">{champion}</h3>
          </div>
          <Trophy className="h-9 w-9 text-gold" />
        </motion.div>
      ) : null}
      <div className="grid gap-4 overflow-x-auto xl:grid-cols-5">
        {rounds.map((round, roundIndex) => (
          <motion.section
            key={round.title}
            className="min-w-[260px] rounded-lg border border-line bg-command-950/40 p-3"
            initial={{ opacity: 0, x: 18 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.35, delay: roundIndex * 0.08 }}
          >
            <div className="mb-3 flex items-center justify-between">
              <h4 className="text-sm font-black text-white">{round.title}</h4>
              <Badge variant="slate">{round.matches.length}</Badge>
            </div>
            <div className="space-y-3">
              {round.matches.map((match, index) => (
                <BracketMatchCard key={`${round.title}-${match.matchId || index}`} match={match} index={index} />
              ))}
            </div>
          </motion.section>
        ))}
      </div>
    </div>
  );
}

function BracketMatchCard({ match, index }: { match: UiBracketMatch; index: number }) {
  const side = String(match.raw?.bracket_side || "");
  return (
    <motion.div
      className="relative overflow-hidden rounded-lg border border-line bg-white/[0.035] p-3 transition hover:border-cyan-300/35 hover:bg-white/[0.055]"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, delay: index * 0.025 }}
    >
      <div className="mb-3 flex items-center justify-between gap-3 text-[11px] text-slate-500">
        <span className="data-mono font-bold text-slate-400">{match.matchId || "Partido"}</span>
        <span className="inline-flex items-center gap-1 uppercase tracking-[0.12em]">
          {side || match.round}
          <ChevronRight className="h-3 w-3" />
        </span>
      </div>
      <TeamLine
        team={match.teamA}
        slot={match.slotALabel}
        score={match.score?.split("-")[0]}
        probability={match.probabilityA}
        regularWinProbability={match.regularWinProbabilityA}
        advanceProbability={match.advanceProbabilityA}
        winner={match.winner === match.teamA}
      />
      <TeamLine
        team={match.teamB}
        slot={match.slotBLabel}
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
        <div className="mt-2 rounded-lg border border-pitch-500/20 bg-pitch-500/10 px-2 py-1 text-xs font-semibold text-pitch-500">
          Avanza: {match.winner}
        </div>
      ) : null}
    </motion.div>
  );
}

function TeamLine({
  team,
  slot,
  score,
  probability,
  regularWinProbability,
  advanceProbability,
  winner
}: {
  team: string;
  slot?: string;
  score?: string;
  probability?: number | null;
  regularWinProbability?: number | null;
  advanceProbability?: number | null;
  winner?: boolean;
}) {
  const visibleProbability = advanceProbability ?? regularWinProbability ?? probability ?? null;
  return (
    <div className="border-t border-line/60 py-2 first:border-t-0">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className={winner ? "truncate font-bold text-white" : "truncate font-semibold text-slate-300"}>{team}</p>
          {slot ? <p className="mt-0.5 truncate text-[10px] font-bold uppercase tracking-[0.12em] text-slate-500">{slot}</p> : null}
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1 text-xs">
          {score ? <span className={winner ? "data-mono font-black text-gold" : "data-mono font-semibold text-slate-300"}>{score}</span> : null}
          {advanceProbability !== null && advanceProbability !== undefined ? (
            <span className="text-cyan-200">Avanza {pct(advanceProbability)}</span>
          ) : regularWinProbability !== null && regularWinProbability !== undefined ? (
            <span className="text-slate-500">90&apos; {pct(regularWinProbability)}</span>
          ) : probability !== null && probability !== undefined ? (
            <span className="text-slate-500">{pct(probability)}</span>
          ) : (
            <span className="text-slate-500">Pendiente</span>
          )}
        </div>
      </div>
      {visibleProbability !== null ? (
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
          <motion.div
            className={winner ? "h-full rounded-full bg-gold" : "h-full rounded-full bg-cyan-400"}
            initial={{ width: "8%" }}
            animate={{ width: `${Math.max(8, Math.round(visibleProbability * 100))}%` }}
            transition={{ duration: 0.55, ease: "easeOut" }}
          />
        </div>
      ) : null}
    </div>
  );
}
