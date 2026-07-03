"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Activity, ArrowRightLeft, CircleStop, Gauge, Play, Radar, ShieldCheck, Trophy, Zap, type LucideIcon } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { ProbabilityCard } from "@/components/cards/ProbabilityCard";
import { MetricCard } from "@/components/cards/MetricCard";
import { ModelContextPanel } from "@/components/cards/ModelContextPanel";
import { ComparisonRadarChart } from "@/components/charts/ComparisonRadarChart";
import { ProbabilityBarChart } from "@/components/charts/ProbabilityBarChart";
import { ScorelineHeatmap } from "@/components/charts/ScorelineHeatmap";
import { DataTable } from "@/components/tables/DataTable";
import { getOfficialGroups, getRankings, predictMatch, simulateMatch, type MatchPrediction, type SimulationSummary, type TeamEnrichment } from "@/lib/api";
import { adaptOfficialGroups, adaptPrediction, adaptRankings, type UiOfficialGroup, type UiPrediction, type UiRankingRow } from "@/lib/adapters";
import { MATCH_PREDICTOR_MODEL_VERSION, SCORELINE_FALLBACK_MODEL_VERSION } from "@/lib/constants";
import { eurCompact, formatRank, num, pct } from "@/lib/formatters";
import { buildComparisonRadar, coverageBadges, findRankingByTeam, profileFromRanking, profilesFromRankings, type TeamSignalProfile } from "@/lib/teamSignals";
import { SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";

type MatchCenterPayload = (MatchPrediction & Partial<SimulationSummary>) | (SimulationSummary & Partial<MatchPrediction>);
type MatchTeam = { displayName: string; apiTeamName: string; groupLabel: string; aliases: string[] };

const MATCH_SIMULATIONS = 1000;

export default function MatchCenterPage() {
  const [teams, setTeams] = useState<UiRankingRow[]>([]);
  const [matchTeams, setMatchTeams] = useState<MatchTeam[]>([]);
  const [teamA, setTeamA] = useState("France");
  const [teamB, setTeamB] = useState("Brazil");
  const [prediction, setPrediction] = useState<MatchPrediction | null>(null);
  const [simulation, setSimulation] = useState<SimulationSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    Promise.all([getRankings(500, false), getOfficialGroups()])
      .then(([rankingsPayload, groupsPayload]) => {
        const rankings = adaptRankings(rankingsPayload.rankings || []);
        const groups = adaptOfficialGroups(groupsPayload);
        const officialTeams = buildOfficialMatchTeams(groups, rankings);
        const officialApiNames = new Set(officialTeams.map((team) => team.apiTeamName));
        const officialDisplayNames = new Set(officialTeams.map((team) => team.displayName));

        setMatchTeams(officialTeams);
        setTeams(rankings.filter((team) => officialApiNames.has(team.apiTeamName) || officialDisplayNames.has(team.teamName)));
        const requestedTeam = new URLSearchParams(window.location.search).get("team") || "France";
        const preferredA = preferredTeam(officialTeams, requestedTeam, 0);
        setTeamA(preferredA);
        setTeamB(preferredTeam(officialTeams.filter((team) => team.apiTeamName !== preferredA), "Brazil", 0));
      })
      .catch(() => {
        setTeams([]);
        setMatchTeams([]);
      });
  }, []);

  async function run() {
    const controller = new AbortController();
    abortControllerRef.current = controller;
    setLoading(true);
    setError(null);
    try {
      const [pred, sim] = await Promise.all([
        predictMatch({
          team_a: teamA,
          team_b: teamB,
          model_version: MATCH_PREDICTOR_MODEL_VERSION
        }, controller.signal),
        simulateMatch({
          team_a: teamA,
          team_b: teamB,
          model_version: SCORELINE_FALLBACK_MODEL_VERSION,
          n_simulations: MATCH_SIMULATIONS
        }, controller.signal)
      ]);
      setPrediction(pred);
      setSimulation(sim);
      window.setTimeout(() => document.getElementById("match-results")?.scrollIntoView({ behavior: "smooth", block: "start" }), 80);
    } catch (err) {
      if (isAbortError(err)) return;
      setError(err instanceof Error ? err.message : "Error desconocido");
    } finally {
      setLoading(false);
      abortControllerRef.current = null;
    }
  }

  function cancel() {
    abortControllerRef.current?.abort();
    setError(null);
  }

  const activeRaw = useMemo<MatchCenterPayload | null>(() => {
    if (!prediction && !simulation) return null;
    if (!prediction) return simulation as MatchCenterPayload;
    if (!simulation) return prediction as MatchCenterPayload;

    return {
      ...simulation,
      ...prediction,

      // Probabilidades 1X2: siempre v4 / predictMatch.
      prob_team_a_win: prediction.prob_team_a_win,
      prob_draw: prediction.prob_draw,
      prob_team_b_win: prediction.prob_team_b_win,

      // Marcadores, heatmap, goles esperados y Over/Under: P3H / simulateMatch.
      expected_goals_team_a: simulation.expected_goals_team_a ?? prediction.expected_goals_team_a,
      expected_goals_team_b: simulation.expected_goals_team_b ?? prediction.expected_goals_team_b,
      total_expected_goals: simulation.total_expected_goals ?? prediction.total_expected_goals,
      most_likely_score: simulation.most_likely_score ?? prediction.most_likely_score,
      top_scorelines: simulation.top_scorelines ?? prediction.top_scorelines,
      score_matrix: simulation.score_matrix ?? prediction.score_matrix,
      prob_over_2_5: simulation.prob_over_2_5 ?? prediction.prob_over_2_5,
      prob_under_2_5: simulation.prob_under_2_5 ?? prediction.prob_under_2_5,
      over_under: simulation.over_under ?? prediction.over_under,
      scoreline_model_version: simulation.scoreline_model_version ?? prediction.scoreline_model_version,
      goal_model_version: simulation.goal_model_version ?? prediction.goal_model_version
    } as MatchCenterPayload;
  }, [prediction, simulation]);

  const active = useMemo(() => adaptPrediction(activeRaw), [activeRaw]);
  const populationProfiles = useMemo(() => profilesFromRankings(teams), [teams]);
  const activeTeamAProfile = useMemo(() => {
    const ranking = findRankingByTeam(teams, active?.teamA || teamA);
    return profileFromRanking(ranking, active?.teamAEnrichment);
  }, [active?.teamA, active?.teamAEnrichment, teamA, teams]);
  const activeTeamBProfile = useMemo(() => {
    const ranking = findRankingByTeam(teams, active?.teamB || teamB);
    return profileFromRanking(ranking, active?.teamBEnrichment);
  }, [active?.teamB, active?.teamBEnrichment, teamB, teams]);
  const radarData = useMemo(
    () => (active ? buildComparisonRadar(activeTeamAProfile, activeTeamBProfile, populationProfiles) : []),
    [active, activeTeamAProfile, activeTeamBProfile, populationProfiles]
  );
  const selectableTeams = useMemo(() => {
    if (matchTeams.length) return matchTeams;
    return Array.from(new Set([teamA, teamB])).map((team) => ({
      displayName: team,
      apiTeamName: team,
      groupLabel: "Fallback",
      aliases: [team]
    }));
  }, [matchTeams, teamA, teamB]);

  return (
    <FeatureGate feature="match_center">
    <div className="space-y-8">
      <PageHeader
        badge="Simulador de Partido"
        title="Simulador de Partido"
        subtitle="Centro visual para enfrentar selecciones, leer el 1X2 de v4.1 y abrir la distribucion P3H de marcadores."
      />

      <MatchSimulatorStage
        teams={selectableTeams}
        teamA={teamA}
        teamB={teamB}
        onTeamAChange={setTeamA}
        onTeamBChange={setTeamB}
        onRun={run}
        onCancel={cancel}
        loading={loading}
        active={active}
      />


      <ModelContextPanel compact />

      {error ? <Alert title="No se pudo simular" kind="error">{error}</Alert> : null}
      {!active ? <Alert title="No hay simulacion ejecutada todavia">Ejecuta una simulacion para explorar probabilidades, goles esperados y marcadores.</Alert> : null}

      {active ? (
        <>
          <nav className="sticky top-20 z-20 flex flex-wrap gap-2 rounded-lg border border-line bg-command-950/95 p-2 backdrop-blur-xl" aria-label="NavegaciÃ³n de resultados">
            <a className="rounded-lg px-3 py-2 text-sm font-semibold text-slate-200 hover:bg-white/10 hover:text-white" href="#match-probabilities">Probabilidades</a>
            <a className="rounded-lg px-3 py-2 text-sm font-semibold text-slate-200 hover:bg-white/10 hover:text-white" href="#match-scorelines">Marcadores</a>
            <a className="rounded-lg px-3 py-2 text-sm font-semibold text-slate-200 hover:bg-white/10 hover:text-white" href="#match-reading">Lectura del modelo</a>
          </nav>
          <div id="match-results" className="scroll-mt-32" />
          <div id="match-probabilities" className="grid scroll-mt-32 gap-4 md:grid-cols-5">
            <ProbabilityCard team={active.teamA} label="Probabilidad local" probability={active.probTeamAWin || 0} variant="blue" />
            <ProbabilityCard team="Empate" label="Empate" probability={active.probDraw || 0} variant="green" />
            <ProbabilityCard team={active.teamB} label="Probabilidad visitante" probability={active.probTeamBWin || 0} variant="gold" />
            <MetricCard title={`xG estimado ${active.teamA}`} value={num(active.expectedGoalsA)} subtitle={active.scorelineModelLabel || "P3H"} />
            <MetricCard title={`xG estimado ${active.teamB}`} value={num(active.expectedGoalsB)} subtitle={active.scorelineModelLabel || "P3H"} />
          </div>

          <div className="grid gap-6 xl:grid-cols-[0.85fr_1.15fr]">
            <Card>
              <CardHeader title="Goles esperados" subtitle="P3H para marcadores, heatmap y Over/Under auxiliar" />
              <div className="grid gap-3 md:grid-cols-5">
                <MetricCard title={active.teamA} value={num(active.expectedGoalsA)} subtitle="Goles esperados" />
                <MetricCard title={active.teamB} value={num(active.expectedGoalsB)} subtitle="Goles esperados" />
                <MetricCard title="Total esperado" value={num(active.totalExpectedGoals)} subtitle="Suma de ambos equipos" />
                <MetricCard title="Over 2.5" value={pct(activeRaw?.prob_over_2_5)} subtitle="P3H auxiliar" />
                <MetricCard title="Under 2.5" value={pct(activeRaw?.prob_under_2_5)} subtitle="P3H auxiliar" />
              </div>
            </Card>
            <ProbabilityBarChart
              data={[
                { label: active.teamA, probability: active.probTeamAWin || 0 },
                { label: "Empate", probability: active.probDraw || 0 },
                { label: active.teamB, probability: active.probTeamBWin || 0 }
              ]}
            />
          </div>

          <ComparisonRadarChart
            title="Radar comparativo"
            subtitle="Poder relativo de ambas selecciones en seÃ±ales disponibles"
            data={radarData}
            teamA={active.teamA}
            teamB={active.teamB}
            note="Radar normalizado 0-100 con seÃ±ales disponibles. No todas las selecciones tienen la misma cobertura."
          />

          <div id="match-scorelines" className="grid scroll-mt-32 gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader title="Marcadores mas probables" subtitle="Distribucion de marcadores P3H" />
              <DataTable
                rows={active.topScorelines}
                columns={[
                  { key: "scoreline", label: "Marcador" },
                  { key: "probability", label: "Probabilidad", render: (row) => pct(Number(row.probability)) }
                ]}
              />
            </Card>
            <ScorelineHeatmap scorelines={activeRaw?.top_scorelines} scoreMatrix={active.scoreMatrix} />
          </div>

          <Card id="match-reading" className="scroll-mt-32">
            <CardHeader title="Comparativo de seÃ±ales" subtitle="Datos cruzados por seleccion; xG y mercado son contexto, no seÃ±ales centrales de v4" />
            <SignalComparison teamA={active.teamA} teamB={active.teamB} a={active.teamAEnrichment} b={active.teamBEnrichment} ratingA={active.ratingValueA} ratingB={active.ratingValueB} />
          </Card>

          <Card>
            <CardHeader title="Lectura del modelo" subtitle="Interpretacion automatica, no afirmacion absoluta" />
            <ModelReading active={active} teamAProfile={activeTeamAProfile} teamBProfile={activeTeamBProfile} />
            <p className="mt-5 text-xs leading-5 text-slate-500">
              Para soporte o analisis personalizados:{" "}
              <a className="font-bold text-cyan-100 hover:text-white" href={SUPPORT_MAILTO}>{SUPPORT_EMAIL}</a>
            </p>
          </Card>
        </>
      ) : null}
    </div>
    </FeatureGate>
  );
}

function isAbortError(error: unknown) {
  return error instanceof DOMException && error.name === "AbortError";
}

function MatchSimulatorStage({
  teams,
  teamA,
  teamB,
  onTeamAChange,
  onTeamBChange,
  onRun,
  onCancel,
  loading,
  active
}: {
  teams: MatchTeam[];
  teamA: string;
  teamB: string;
  onTeamAChange: (value: string) => void;
  onTeamBChange: (value: string) => void;
  onRun: () => void;
  onCancel: () => void;
  loading: boolean;
  active: UiPrediction | null;
}) {
  const selectedA = displayMatchTeam(teams, teamA);
  const selectedB = displayMatchTeam(teams, teamB);
  const outcomes = [
    { label: selectedA.displayName, short: "A", value: active?.probTeamAWin ?? null, tone: "cyan" },
    { label: "Empate", short: "X", value: active?.probDraw ?? null, tone: "green" },
    { label: selectedB.displayName, short: "B", value: active?.probTeamBWin ?? null, tone: "gold" }
  ];
  const leader = active ? outcomes.reduce((best, row) => ((row.value ?? 0) > (best.value ?? 0) ? row : best), outcomes[0]) : null;

  return (
    <section className="simulator-stage-surface relative overflow-hidden rounded-lg border border-cyan-300/24 bg-command-900/72 shadow-glass">
      <div className="relative z-10 grid gap-5 p-4 lg:grid-cols-[1.15fr_0.85fr] lg:p-5 xl:p-6">
        <div className="relative min-h-[390px] overflow-hidden rounded-lg border border-white/10 bg-command-950/36 p-4">
          <PitchMotionLayer loading={loading} />
          <div className="relative z-10 flex min-h-[350px] flex-col justify-between gap-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-cyan-200">Match Lab</p>
                <h2 className="mt-1 text-2xl font-black text-white sm:text-3xl">{selectedA.displayName} vs {selectedB.displayName}</h2>
              </div>
              <div className="inline-flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.05] px-3 py-2 text-xs font-bold uppercase tracking-[0.14em] text-slate-300">
                <Activity className="h-4 w-4 text-pitch-500" />
                {loading ? "Corriendo" : active ? "Listo" : "Preparado"}
              </div>
            </div>

            <div className="grid items-center gap-4 md:grid-cols-[1fr_auto_1fr]">
              <TeamSpotlight team={selectedA} sideLabel="Seleccion A" align="left" active={active?.teamA === selectedA.displayName} />
              <motion.div
                className="mx-auto flex h-24 w-24 items-center justify-center rounded-lg border border-white/10 bg-white/[0.05] text-center"
                animate={{ scale: loading ? [1, 1.04, 1] : 1 }}
                transition={{ duration: 1.4, repeat: loading ? Infinity : 0, ease: "easeInOut" }}
              >
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500">Score</p>
                  <p className="mt-1 data-mono text-2xl font-black text-white">{active?.mostLikelyScore || "vs"}</p>
                </div>
              </motion.div>
              <TeamSpotlight team={selectedB} sideLabel="Seleccion B" align="right" active={active?.teamB === selectedB.displayName} />
            </div>

            <div className="grid gap-3 md:grid-cols-3">
              {outcomes.map((row, index) => (
                <OutcomePulse key={row.short} label={row.label} short={row.short} value={row.value} tone={row.tone} delay={index * 0.08} />
              ))}
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-white/10 bg-command-950/72 p-4 shadow-glow">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-slate-500">Panel</p>
              <h3 className="mt-1 text-lg font-black text-white">Simulacion</h3>
            </div>
            <div className="rounded-lg border border-cyan-300/24 bg-cyan-400/10 p-2 text-cyan-100">
              <Radar className="h-5 w-5" />
            </div>
          </div>

          <div className="grid gap-3">
            <TeamCombobox label="Seleccion A" teams={teams} value={teamA} onChange={onTeamAChange} />
            <TeamCombobox label="Seleccion B" teams={teams} value={teamB} onChange={onTeamBChange} />
          </div>

          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            <SignalChip icon={Gauge} label="1X2" value="v4.1 / P2F" />
            <SignalChip icon={Zap} label="Marcadores" value={`${MATCH_SIMULATIONS.toLocaleString("es-MX")} P3H`} />
            <SignalChip icon={ShieldCheck} label="Contexto" value="Elo + forma" />
            <SignalChip icon={Trophy} label="Lider" value={leader ? leader.label : "Pendiente"} />
          </div>

          <div className="mt-5 flex flex-wrap gap-2">
            <Button onClick={onRun} disabled={loading} className="min-h-11">
              <Play className="h-4 w-4" />
              {loading ? "Simulando..." : "Simular partido"}
            </Button>
            {loading ? (
              <Button variant="secondary" onClick={onCancel} className="min-h-11">
                <CircleStop className="h-4 w-4" />
                Cancelar
              </Button>
            ) : (
              <Button
                type="button"
                variant="secondary"
                className="min-h-11"
                onClick={() => {
                  onTeamAChange(teamB);
                  onTeamBChange(teamA);
                }}
              >
                <ArrowRightLeft className="h-4 w-4" />
                Cambiar
              </Button>
            )}
          </div>

          <AnimatePresence>
            {loading ? (
              <motion.div
                className="mt-4 rounded-lg border border-cyan-300/30 bg-cyan-400/10 p-4"
                role="status"
                aria-live="polite"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
              >
                <div className="h-2 overflow-hidden rounded-full bg-command-950">
                  <motion.div
                    className="h-full rounded-full bg-cyan-400"
                    animate={{ x: ["-35%", "105%"] }}
                    transition={{ duration: 1.1, repeat: Infinity, ease: "easeInOut" }}
                    style={{ width: "48%" }}
                  />
                </div>
                <p className="mt-2 text-xs text-slate-300">Calculando 1X2, xG, Over/Under y distribucion de marcadores.</p>
              </motion.div>
            ) : null}
          </AnimatePresence>
        </div>
      </div>
    </section>
  );
}

function PitchMotionLayer({ loading }: { loading: boolean }) {
  return (
    <div className="pointer-events-none absolute inset-0">
      <div className="absolute inset-0 opacity-80" />
      <motion.div
        className="absolute left-[8%] top-[22%] h-2 w-2 rounded-full bg-white shadow-[0_0_20px_rgba(255,255,255,0.78)]"
        animate={{
          x: loading ? [0, 180, 420, 220, 0] : [0, 90, 180, 90, 0],
          y: loading ? [0, 72, 12, 154, 0] : [0, 22, 0, -12, 0]
        }}
        transition={{ duration: loading ? 3.2 : 6.4, repeat: Infinity, ease: "easeInOut" }}
      />
      {[12, 32, 52, 72].map((left, index) => (
        <motion.span
          key={left}
          className="absolute top-[48%] h-2 w-2 rounded-full border border-cyan-200/70 bg-cyan-300/35"
          style={{ left: `${left}%` }}
          animate={{ opacity: [0.28, 0.9, 0.28], scale: [0.86, 1.16, 0.86] }}
          transition={{ duration: 2.4, repeat: Infinity, delay: index * 0.28, ease: "easeInOut" }}
        />
      ))}
    </div>
  );
}

function TeamSpotlight({
  team,
  sideLabel,
  align,
  active
}: {
  team: MatchTeam;
  sideLabel: string;
  align: "left" | "right";
  active: boolean;
}) {
  return (
    <motion.div
      className={`rounded-lg border border-white/10 bg-white/[0.055] p-4 ${align === "right" ? "text-right" : "text-left"}`}
      initial={{ opacity: 0, x: align === "right" ? 18 : -18 }}
      animate={{ opacity: 1, x: 0, borderColor: active ? "rgba(34,211,238,0.42)" : "rgba(255,255,255,0.10)" }}
      transition={{ duration: 0.35 }}
    >
      <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500">{sideLabel}</p>
      <h3 className="mt-2 text-xl font-black text-white">{team.displayName}</h3>
      <p className="mt-1 text-xs font-semibold uppercase tracking-[0.14em] text-cyan-200">{team.groupLabel}</p>
    </motion.div>
  );
}

function OutcomePulse({
  label,
  short,
  value,
  tone,
  delay
}: {
  label: string;
  short: string;
  value: number | null;
  tone: string;
  delay: number;
}) {
  const width = `${Math.max(8, Math.round((value ?? 0.33) * 100))}%`;
  const color = tone === "gold" ? "bg-gold" : tone === "green" ? "bg-pitch-500" : "bg-cyan-400";
  return (
    <motion.div
      className="rounded-lg border border-white/10 bg-command-950/72 p-3"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay }}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="truncate text-sm font-bold text-white">{label}</span>
        <span className="data-mono text-xs font-black text-slate-400">{short}</span>
      </div>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/10">
        <motion.div className={`h-full rounded-full ${color}`} initial={{ width: "8%" }} animate={{ width }} transition={{ duration: 0.7, ease: "easeOut" }} />
      </div>
      <p className="mt-2 data-mono text-lg font-black text-white">{value === null ? "--" : pct(value)}</p>
    </motion.div>
  );
}

function SignalChip({
  icon: Icon,
  label,
  value
}: {
  icon: LucideIcon;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg border border-line/70 bg-white/[0.035] p-3">
      <div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500">
        <Icon className="h-3.5 w-3.5 text-cyan-200" />
        {label}
      </div>
      <p className="mt-1 truncate text-sm font-bold text-white">{value}</p>
    </div>
  );
}

function displayMatchTeam(teams: MatchTeam[], value: string): MatchTeam {
  return teams.find((team) => team.apiTeamName === value) || {
    displayName: value,
    apiTeamName: value,
    groupLabel: "Seleccion",
    aliases: [value]
  };
}

function TeamCombobox({
  label,
  teams,
  value,
  onChange
}: {
  label: string;
  teams: MatchTeam[];
  value: string;
  onChange: (value: string) => void;
}) {
  const selected = useMemo(() => teams.find((team) => team.apiTeamName === value), [teams, value]);
  const [query, setQuery] = useState(selected?.displayName || value);
  const [open, setOpen] = useState(false);
  const filteredTeams = useMemo(() => {
    const search = normalizeTeamSearch(query);
    if (!search) return teams;
    return teams.filter((team) => team.aliases.some((alias) => normalizeTeamSearch(alias).includes(search)));
  }, [query, teams]);

  useEffect(() => {
    setQuery(selected?.displayName || value);
  }, [selected?.displayName, value]);

  function selectTeam(team: MatchTeam) {
    onChange(team.apiTeamName);
    setQuery(team.displayName);
    setOpen(false);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" && filteredTeams[0]) {
      event.preventDefault();
      selectTeam(filteredTeams[0]);
    }
    if (event.key === "Escape") {
      setOpen(false);
      setQuery(selected?.displayName || value);
    }
  }

  return (
    <div className="relative">
      <label className="mb-1 block text-[11px] font-bold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </label>
      <Input
        role="combobox"
        aria-expanded={open}
        aria-autocomplete="list"
        value={query}
        placeholder="Buscar seleccion"
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => {
          setTimeout(() => {
            setOpen(false);
            setQuery(selected?.displayName || value);
          }, 120);
        }}
        onKeyDown={handleKeyDown}
      />
      {open ? (
        <div className="absolute z-30 mt-2 max-h-72 w-full overflow-y-auto rounded-xl border border-line bg-command-950 shadow-xl shadow-black/30">
          {filteredTeams.length ? (
            filteredTeams.map((team) => (
              <button
                key={team.apiTeamName}
                type="button"
                className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm text-slate-200 transition hover:bg-white/10 hover:text-white"
                onMouseDown={(event) => {
                  event.preventDefault();
                  selectTeam(team);
                }}
              >
                <span className="font-semibold">{team.displayName}</span>
                <span className="shrink-0 text-[10px] font-bold uppercase tracking-[0.14em] text-slate-500">
                  {team.groupLabel}
                </span>
              </button>
            ))
          ) : (
            <div className="px-3 py-3 text-sm text-slate-500">Sin coincidencias</div>
          )}
        </div>
      ) : null}
    </div>
  );
}

function buildOfficialMatchTeams(groups: UiOfficialGroup[], rankings: UiRankingRow[]): MatchTeam[] {
  const rankingsByAlias = new Map<string, UiRankingRow>();
  rankings.forEach((ranking) => {
    teamSearchAliases(ranking.teamName, ranking.apiTeamName, ranking.raw.team_name, ranking.raw.fifa_team_name).forEach((alias) => {
      const key = normalizeTeamSearch(alias);
      if (key && !rankingsByAlias.has(key)) rankingsByAlias.set(key, ranking);
    });
  });

  const teams = new Map<string, MatchTeam>();
  groups.forEach((group) => {
    group.teams.forEach((team) => {
      const aliases = teamSearchAliases(
        team.teamName,
        team.canonicalTeamName,
        team.raw.team_name,
        team.raw.canonical_team_name
      );
      const ranking = aliases.map((alias) => rankingsByAlias.get(normalizeTeamSearch(alias))).find(Boolean);
      const apiTeamName = ranking?.apiTeamName || team.canonicalTeamName || team.teamName;
      const displayName = ranking?.teamName || team.teamName || apiTeamName;
      const key = normalizeTeamSearch(apiTeamName);

      if (!key || teams.has(key)) return;
      teams.set(key, {
        displayName,
        apiTeamName,
        groupLabel: team.groupLabel || group.groupLabel,
        aliases: uniqueText([displayName, apiTeamName, group.groupLabel, team.groupLabel, ...aliases])
      });
    });
  });

  return Array.from(teams.values()).sort((a, b) =>
    a.displayName.localeCompare(b.displayName, "es", { sensitivity: "base" })
  );
}

function preferredTeam(teams: MatchTeam[], name: string, fallbackIndex: number) {
  return teams.find((team) => normalizeTeamSearch(team.apiTeamName) === normalizeTeamSearch(name))?.apiTeamName
    || teams[fallbackIndex]?.apiTeamName
    || name;
}

function teamSearchAliases(...values: unknown[]) {
  const base = uniqueText(values);
  const aliases = new Set<string>(base);
  base.forEach((value) => {
    (TEAM_ALIASES[normalizeTeamSearch(value)] || []).forEach((alias) => aliases.add(alias));
  });
  return Array.from(aliases);
}

function uniqueText(values: unknown[]) {
  const seen = new Set<string>();
  const result: string[] = [];
  values.forEach((value) => {
    const text = String(value ?? "").trim();
    const key = normalizeTeamSearch(text);
    if (!text || !key || seen.has(key)) return;
    seen.add(key);
    result.push(text);
  });
  return result;
}

function normalizeTeamSearch(value?: unknown) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

const TEAM_ALIASES: Record<string, string[]> = {
  algeria: ["Argelia"],
  argentina: ["Arg"],
  australia: ["Australia"],
  austria: ["Austria"],
  belgium: ["Belgica"],
  bosnia: ["Bosnia and Herzegovina", "Bosnia Herzegovina"],
  "bosnia and herzegovina": ["Bosnia", "Bosnia Herzegovina"],
  brazil: ["Brasil"],
  canada: ["Canada"],
  "cape verde": ["Cabo Verde"],
  colombia: ["Colombia"],
  croatia: ["Croacia"],
  curacao: ["Curacao"],
  "cote d ivoire": ["Ivory Coast", "Costa de Marfil"],
  "czech republic": ["Czechia", "Republica Checa", "Chequia"],
  czechia: ["Czech Republic", "Republica Checa", "Chequia"],
  "dr congo": ["Congo DR", "RD Congo", "Republica Democratica del Congo"],
  ecuador: ["Ecuador"],
  egypt: ["Egipto"],
  england: ["Inglaterra"],
  france: ["Francia"],
  germany: ["Alemania"],
  haiti: ["Haiti"],
  iran: ["Iran"],
  iraq: ["Irak"],
  "ivory coast": ["Cote d Ivoire", "Costa de Marfil"],
  japan: ["Japon"],
  jordan: ["Jordania"],
  "korea republic": ["South Korea", "Corea del Sur", "Republic of Korea"],
  mexico: ["Mexico"],
  morocco: ["Marruecos"],
  netherlands: ["Paises Bajos", "Holanda", "Holland"],
  "new zealand": ["Nueva Zelanda"],
  norway: ["Noruega"],
  panama: ["Panama"],
  paraguay: ["Paraguay"],
  portugal: ["Portugal"],
  qatar: ["Catar"],
  "saudi arabia": ["Arabia Saudita"],
  scotland: ["Escocia"],
  senegal: ["Senegal"],
  "south africa": ["Sudafrica"],
  "south korea": ["Korea Republic", "Corea del Sur", "Republic of Korea"],
  spain: ["Espana"],
  sweden: ["Suecia"],
  switzerland: ["Suiza"],
  tunisia: ["Tunez"],
  turkey: ["Turkiye", "Turquia"],
  turkiye: ["Turkey", "Turquia"],
  "united states": ["USA", "USMNT", "Estados Unidos", "EEUU", "EUA", "United States of America"],
  usa: ["United States", "Estados Unidos", "EEUU", "EUA"],
  uruguay: ["Uruguay"],
  uzbekistan: ["Uzbekistan"]
};

function SignalComparison({
  teamA,
  teamB,
  a,
  b,
  ratingA,
  ratingB
}: {
  teamA: string;
  teamB: string;
  a?: TeamEnrichment;
  b?: TeamEnrichment;
  ratingA: number | null;
  ratingB: number | null;
}) {
  const rows = [
    { label: "Indice auxiliar", a: num(ratingA), b: num(ratingB) },
    { label: "xG for", a: num(a?.xg_for_per_match), b: num(b?.xg_for_per_match) },
    { label: "xG against", a: num(a?.xg_against_per_match), b: num(b?.xg_against_per_match) },
    { label: "xG diff", a: num(a?.xg_diff_per_match), b: num(b?.xg_diff_per_match) },
    { label: "Valor de plantilla", a: eurCompact(a?.squad_market_value_eur), b: eurCompact(b?.squad_market_value_eur) },
    { label: "Jugadores con valor", a: num(a?.players_with_market_value, 0), b: num(b?.players_with_market_value, 0) }
  ];
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-sm">
        <thead>
          <tr className="border-b border-line text-left text-xs uppercase tracking-[0.16em] text-slate-500">
            <th className="py-2">Senal</th>
            <th className="py-2">{teamA}</th>
            <th className="py-2">{teamB}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className="border-b border-line/60">
              <td className="py-3 text-slate-400">{row.label}</td>
              <td className="py-3 data-mono text-white">{row.a}</td>
              <td className="py-3 data-mono text-white">{row.b}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-xs text-slate-500">
        Fuentes: {a?.xg_source || b?.xg_source || "xG no disponible"} / {a?.market_source || b?.market_source || "market value no disponible"}
      </p>
    </div>
  );
}

function ModelReading({
  active,
  teamAProfile,
  teamBProfile
}: {
  active: UiPrediction;
  teamAProfile: TeamSignalProfile;
  teamBProfile: TeamSignalProfile;
}) {
  const summary = modelSummary(active, teamAProfile, teamBProfile);
  const drivers = directDrivers(active, teamAProfile, teamBProfile);
  const risks = riskNotes(active, teamAProfile, teamBProfile);

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-cyan-300/20 bg-cyan-400/10 p-4">
        <p className="text-sm leading-6 text-cyan-50">{summary}</p>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <TeamDriverCard team={active.teamA} profile={teamAProfile} rating={active.ratingValueA} />
        <TeamDriverCard team={active.teamB} profile={teamBProfile} rating={active.ratingValueB} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div>
          <p className="mb-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-500">Comparacion directa</p>
          <ul className="space-y-2 text-sm leading-6 text-slate-300">
            {drivers.map((driver) => (
              <li key={driver} className="rounded-xl border border-line bg-white/[0.03] px-3 py-2">{driver}</li>
            ))}
          </ul>
        </div>
        <div>
          <p className="mb-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-500">Riesgos e incertidumbre</p>
          <ul className="space-y-2 text-sm leading-6 text-slate-300">
            {risks.map((risk) => (
              <li key={risk} className="rounded-xl border border-line bg-white/[0.03] px-3 py-2">{risk}</li>
            ))}
          </ul>
        </div>
      </div>

      {active.explanationBullets.length ? (
        <div>
          <p className="mb-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-500">Notas del motor</p>
          <ul className="space-y-2 text-sm leading-6 text-slate-400">
            {active.explanationBullets.slice(0, 3).map((bullet) => (
              <li key={bullet} className="rounded-xl border border-line bg-white/[0.02] px-3 py-2">{bullet}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <p className="text-xs leading-6 text-slate-500">
        {active.methodologyDisclaimer || "Las probabilidades son estimaciones y no garantizan resultados."}
      </p>
    </div>
  );
}

function TeamDriverCard({
  team,
  profile,
  rating
}: {
  team: string;
  profile: TeamSignalProfile;
  rating: number | null;
}) {
  const badges = coverageBadges(profile);
  return (
    <div className="rounded-2xl border border-line bg-white/[0.03] p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h3 className="text-lg font-black text-white">{team}</h3>
        <div className="flex flex-wrap gap-2">
          {badges.map((badge) => (
            <Badge key={badge} variant={badge === "fallback" ? "gold" : "blue"}>{badge}</Badge>
          ))}
        </div>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <DriverMetric label="Indice" value={num(rating ?? profile.modelScore)} />
        <DriverMetric label="Ranking ref." value={formatRank(profile.fifaRank)} />
        <DriverMetric label="Elo" value={num(profile.eloRating, 0)} />
        <DriverMetric label="xG for" value={num(profile.xgFor)} />
        <DriverMetric label="xG against" value={num(profile.xgAgainst)} />
        <DriverMetric label="xG diff" value={num(profile.xgDiff)} />
        <DriverMetric label="Valor" value={eurCompact(profile.marketValue)} />
        <DriverMetric label="Jugadores valor" value={num(profile.playersWithMarketValue, 0)} />
      </div>
    </div>
  );
}

function DriverMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-command-950/50 p-3">
      <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-500">{label}</p>
      <p className="mt-1 data-mono text-sm font-bold text-white">{value}</p>
    </div>
  );
}

function modelSummary(active: UiPrediction, teamAProfile: TeamSignalProfile, teamBProfile: TeamSignalProfile) {
  const outcomes = [
    { label: active.teamA, probability: active.probTeamAWin ?? 0, team: "a" },
    { label: "el empate", probability: active.probDraw ?? 0, team: "draw" },
    { label: active.teamB, probability: active.probTeamBWin ?? 0, team: "b" }
  ].sort((a, b) => b.probability - a.probability);
  const leader = outcomes[0];
  const gap = leader.probability - outcomes[1].probability;
  if (gap <= 0.06) {
    return `El partido se proyecta parejo porque las probabilidades principales estan separadas por solo ${pct(gap, 1)}. El empate mantiene probabilidad relevante aunque no sea necesariamente el resultado principal.`;
  }
  if (leader.team === "draw") {
    return `El empate aparece como el resultado servido por la decision P2F sobre la distribucion 1X2 v4.1; los marcadores siguen como lectura P3H auxiliar.`;
  }
  const favoredProfile = leader.team === "a" ? teamAProfile : teamBProfile;
  const otherProfile = leader.team === "a" ? teamBProfile : teamAProfile;
  const reason = strongestReason(favoredProfile, otherProfile);
  return `El modelo favorece a ${leader.label} principalmente por ${reason}. La probabilidad principal es ${pct(leader.probability)}.`;
}

function strongestReason(favored: TeamSignalProfile, other: TeamSignalProfile) {
  const reasons = [
    edgeReason("mayor indice auxiliar", favored.modelScore, other.modelScore, true),
    edgeReason("mejor ranking de referencia", favored.fifaRank, other.fifaRank, false),
    edgeReason("mayor Elo de referencia", favored.eloRating, other.eloRating, true),
    edgeReason("mejor diferencial xG contextual en la cobertura disponible", favored.xgDiff, other.xgDiff, true),
    edgeReason("mayor valor de plantilla contextual", favored.marketValue, other.marketValue, true)
  ].filter(Boolean);
  return reasons[0] || "la combinacion de Elo dinamico, forma reciente y fuerza de rivales";
}

function directDrivers(active: UiPrediction, a: TeamSignalProfile, b: TeamSignalProfile) {
  const rows = [
    compareDriver(active.teamA, active.teamB, "indice auxiliar", active.ratingValueA ?? a.modelScore, active.ratingValueB ?? b.modelScore, num, true),
    compareDriver(active.teamA, active.teamB, "ranking de referencia", a.fifaRank, b.fifaRank, formatRank, false),
    compareDriver(active.teamA, active.teamB, "Elo de referencia", a.eloRating, b.eloRating, (value) => num(value, 0), true),
    compareDriver(active.teamA, active.teamB, "xG for", a.xgFor, b.xgFor, num, true),
    compareDriver(active.teamA, active.teamB, "xG against", a.xgAgainst, b.xgAgainst, num, false),
    compareDriver(active.teamA, active.teamB, "diferencial xG historico", a.xgDiff, b.xgDiff, num, true),
    compareDriver(active.teamA, active.teamB, "valor de plantilla agregado", a.marketValue, b.marketValue, eurCompact, true),
    compareDriver(active.teamA, active.teamB, "jugadores con valor disponible", a.playersWithMarketValue, b.playersWithMarketValue, (value) => num(value, 0), true)
  ].filter(Boolean) as string[];
  rows.push("Draft Analytica v4.1/P2F prioriza Elo dinamico, forma reciente, fuerza de rivales, descanso y tipo de partido para el 1X2.");
  if (active.probDraw !== null && active.probDraw >= 0.22) rows.push("El empate mantiene probabilidad relevante aunque no sea el resultado principal.");
  return rows.length ? rows : ["No hay suficientes seÃ±ales comunes para una comparacion directa amplia."];
}

function riskNotes(active: UiPrediction, a: TeamSignalProfile, b: TeamSignalProfile) {
  const outcomes = [active.probTeamAWin ?? 0, active.probDraw ?? 0, active.probTeamBWin ?? 0].sort((x, y) => y - x);
  const risks: string[] = [];
  if (outcomes[0] - outcomes[1] <= 0.06) risks.push("Partido cerrado: las probabilidades principales estan muy cercanas.");
  if (!a.hasXg || !b.hasXg) risks.push("La cobertura xG proviene de StatsBomb Open Data y no esta disponible para todas las selecciones.");
  if (!a.hasMarketValue || !b.hasMarketValue) risks.push("Al menos una seleccion tiene cobertura incompleta de valor de plantilla.");
  if (coverageBadges(a).includes("fallback") || coverageBadges(b).includes("fallback")) risks.push("Una seleccion depende de fallback en parte de las seÃ±ales disponibles.");
  risks.push("Las probabilidades son estimaciones, no certezas, y no garantizan resultados.");
  return risks;
}

function compareDriver(
  teamA: string,
  teamB: string,
  label: string,
  a: number | null,
  b: number | null,
  formatter: (value: number | null) => string,
  higherIsBetter: boolean
) {
  if (a === null || b === null) return null;
  const leader = higherIsBetter ? (a >= b ? teamA : teamB) : (a <= b ? teamA : teamB);
  return `${leader} tiene mejor ${label}: ${formatter(leader === teamA ? a : b)} vs ${formatter(leader === teamA ? b : a)}.`;
}

function edgeReason(label: string, a: number | null, b: number | null, higherIsBetter: boolean) {
  if (a === null || b === null || a === b) return null;
  const favoredLeads = higherIsBetter ? a > b : a < b;
  return favoredLeads ? label : null;
}
