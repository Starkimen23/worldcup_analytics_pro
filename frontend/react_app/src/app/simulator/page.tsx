"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, CircleAlert, CircleStop, Download, Mail, Network, Play, Shuffle, Trophy, Users } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Tabs } from "@/components/ui/Tabs";
import { Alert } from "@/components/ui/Alert";
import { MetricCard } from "@/components/cards/MetricCard";
import { ModelContextPanel } from "@/components/cards/ModelContextPanel";
import { DataTable } from "@/components/tables/DataTable";
import { BarChartCard } from "@/components/charts/BarChartCard";
import { BracketView } from "@/components/tournament/BracketView";
import { BrandWatermark } from "@/components/brand/BrandWatermark";
import {
  DEFAULT_MODEL_VERSION,
  MATCH_PREDICTOR_MODEL_VERSION,
  TOURNAMENT_SIMULATION_MODE
} from "@/lib/constants";
import {
  getRoundOf32Bracket,
  simulateOfficialWorldCupMonteCarlo,
  simulateOfficialWorldCupOnce,
  simulateWorldCupSample,
  type RoundOf32Response,
  type TournamentOnceSummary,
  type WorldCupSummary
} from "@/lib/api";
import {
  adaptBracketRound,
  adaptTournamentSimulation,
  adaptWorldCupSummary,
  type UiBracketMatch
} from "@/lib/adapters";
import { csvFromRows, downloadText, safeValue, topEntries } from "@/lib/formatters";
import { SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";

const tabs = ["16avos", "Probabilidades", "Final", "Detalle"];
const PUBLIC_FAST_TOURNAMENTS = 1000;
const PUBLIC_FAST_MATCH_SIMULATIONS = 1000;

type SimpleSimulationType = "realistic" | "conservative" | "upsets";

export default function SimulatorPage() {
  const [active, setActive] = useState(tabs[0]);
  const [simpleType, setSimpleType] = useState<SimpleSimulationType>("realistic");
  const [roundOf32Raw, setRoundOf32Raw] = useState<RoundOf32Response | null>(null);
  const [summaryRaw, setSummaryRaw] = useState<WorldCupSummary | null>(null);
  const [onceRaw, setOnceRaw] = useState<TournamentOnceSummary | null>(null);
  const [loadingMonteCarlo, setLoadingMonteCarlo] = useState(false);
  const [loadingOnce, setLoadingOnce] = useState(false);
  const [elapsedLoadingSeconds, setElapsedLoadingSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [usedFallbackEndpoint, setUsedFallbackEndpoint] = useState(false);
  const [lastSeed, setLastSeed] = useState<number | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    getRoundOf32Bracket()
      .then(setRoundOf32Raw)
      .catch(() => setRoundOf32Raw(null));
  }, []);

  useEffect(() => {
    if (!loadingMonteCarlo && !loadingOnce) {
      setElapsedLoadingSeconds(0);
      return;
    }
    const startedAt = Date.now();
    const timer = window.setInterval(() => {
      setElapsedLoadingSeconds(Math.round((Date.now() - startedAt) / 1000));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [loadingMonteCarlo, loadingOnce]);

  const summary = useMemo(() => adaptWorldCupSummary(summaryRaw), [summaryRaw]);
  const once = useMemo(() => adaptTournamentSimulation(onceRaw), [onceRaw]);
  const liveRoundOf32 = useMemo(() => adaptBracketRound(roundOf32Raw?.round_of_32 || []), [roundOf32Raw]);
  const roundOf32Matches = once?.roundOf32.length ? once.roundOf32 : liveRoundOf32;
  const qualifiedRows = useMemo(() => qualifiedRowsForTable(roundOf32Raw?.qualified_teams || []), [roundOf32Raw]);
  const thirdPlaceCount = qualifiedRows.filter((row) => row.via === "Mejor tercero").length;
  const bracketValidation = roundOf32Raw?.validation;
  const isSimulating = loadingMonteCarlo || loadingOnce;
  const estimatedProgress = isSimulating
    ? Math.min(92, Math.max(8, Math.round((1 - Math.exp(-(elapsedLoadingSeconds + 1) / 8)) * 100)))
    : 0;

  async function runMonteCarlo() {
    const controller = new AbortController();
    abortControllerRef.current = controller;
    setLoadingMonteCarlo(true);
    setError(null);
    setUsedFallbackEndpoint(false);
    const config = resolveSimulationConfig(simpleType);
    setLastSeed(config.random_seed);
    try {
      const payload = await simulateOfficialWorldCupMonteCarlo(config, controller.signal);
      setSummaryRaw(payload);
      setActive("Probabilidades");
      scrollToSimulationResults();
    } catch (err) {
      if (isAbortError(err)) return;
      try {
        const fallbackPayload = await simulateWorldCupSample({
          n_tournaments: config.n_tournaments,
          n_match_simulations: config.n_match_simulations,
          random_seed: config.random_seed,
          model_version: DEFAULT_MODEL_VERSION
        }, controller.signal);
        setSummaryRaw(fallbackPayload);
        setUsedFallbackEndpoint(true);
        setActive("Probabilidades");
        scrollToSimulationResults();
      } catch (fallbackError) {
        if (isAbortError(fallbackError)) return;
        setError(err instanceof Error ? err.message : "Error desconocido");
      }
    } finally {
      setLoadingMonteCarlo(false);
      abortControllerRef.current = null;
    }
  }

  async function runSingleTournament() {
    const controller = new AbortController();
    abortControllerRef.current = controller;
    setLoadingOnce(true);
    setError(null);
    const seed = Math.floor(Math.random() * 1_000_000_000);
    setLastSeed(seed);
    try {
      const payload = await simulateOfficialWorldCupOnce({
        random_seed: seed,
        model_version: MATCH_PREDICTOR_MODEL_VERSION,
        sampling_mode: "favorite",
        calibration_mode: "favorite_path",
        max_goals: 10,
        simulation_mode: TOURNAMENT_SIMULATION_MODE
      }, controller.signal);
      setOnceRaw(payload);
      setActive("16avos");
      scrollToSimulationResults();
    } catch (err) {
      if (isAbortError(err)) return;
      setError(err instanceof Error ? err.message : "Error desconocido");
    } finally {
      setLoadingOnce(false);
      abortControllerRef.current = null;
    }
  }

  function cancelSimulation() {
    abortControllerRef.current?.abort();
    setError(null);
  }

  return (
    <FeatureGate feature="simulator_full">
      <div className="space-y-7">
        <PageHeader
          badge="Simulador Mundial 2026"
          title="Bracket de 16avos"
          subtitle="La vista principal muestra solo las selecciones clasificadas a 16avos y su llave actual. El Monte Carlo queda como analisis complementario."
        />
        <BrandWatermark variant="badge" />

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <MetricCard title="Clasificados" value={roundOf32Raw?.count || qualifiedRows.length || "No disponible"} subtitle="top 2 de grupo + mejores terceros" />
          <MetricCard title="Cruces de 16avos" value={roundOf32Matches.length || "No disponible"} subtitle="bracket conectado a slots locales" />
          <MetricCard title="Mejores terceros" value={thirdPlaceCount || "No disponible"} subtitle="ordenados por puntos, diferencia y goles" />
          <MetricCard title="Limite publico" value={PUBLIC_FAST_TOURNAMENTS.toLocaleString("es-MX")} subtitle="corridas Monte Carlo por ejecucion" />
        </div>

        <ModelContextPanel compact />

        <Card>
          <CardHeader
            title="Panel de simulacion"
            subtitle="Genera una lectura probabilistica del torneo o un camino probable desde la llave de 16avos."
          />
          <div className="grid gap-5 xl:grid-cols-[1fr_1.2fr]">
            <div>
              <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Modo Monte Carlo</p>
              <div className="mt-2 grid gap-2 sm:grid-cols-3">
                <ModeButton active={simpleType === "realistic"} onClick={() => setSimpleType("realistic")}>Realista</ModeButton>
                <ModeButton active={simpleType === "conservative"} onClick={() => setSimpleType("conservative")}>Conservador</ModeButton>
                <ModeButton active={simpleType === "upsets"} onClick={() => setSimpleType("upsets")}>Sorpresas</ModeButton>
              </div>
              <div className="mt-4 rounded-lg border border-line bg-command-900 p-3 text-sm text-[rgb(var(--muted))]">
                <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Semilla</p>
                <p className="mt-1 font-semibold text-[rgb(var(--ink))]">{lastSeed ? lastSeed.toLocaleString("es-MX") : "Se genera al simular"}</p>
              </div>
            </div>
            <div className="flex flex-col gap-3">
              <div className="flex flex-wrap gap-3">
                <Button onClick={runMonteCarlo} disabled={isSimulating}>
                  <Play className="h-4 w-4" />
                  {loadingMonteCarlo ? "Simulando..." : "Simular probabilidades"}
                </Button>
                <Button variant="gold" onClick={runSingleTournament} disabled={isSimulating}>
                  <Trophy className="h-4 w-4" />
                  {loadingOnce ? "Simulando camino..." : "Camino probable"}
                </Button>
                {isSimulating ? (
                  <Button variant="secondary" onClick={cancelSimulation}>
                    <CircleStop className="h-4 w-4" />
                    Cancelar
                  </Button>
                ) : null}
              </div>
              {isSimulating ? (
                <div className="rounded-lg border border-blue-500/20 bg-blue-50 p-4" role="status" aria-live="polite">
                  <div className="flex items-center justify-between gap-3 text-sm">
                    <span className="font-semibold text-blue-700">Simulando caminos del torneo</span>
                    <span className="font-semibold text-[rgb(var(--ink))]">{estimatedProgress}% / {elapsedLoadingSeconds}s</span>
                  </div>
                  <div className="mt-3 h-2 overflow-hidden rounded-full bg-white" role="progressbar" aria-label="Progreso estimado de simulacion" aria-valuemin={0} aria-valuemax={100} aria-valuenow={estimatedProgress}>
                    <div className="h-full rounded-full bg-blue-600 transition-[width] duration-500" style={{ width: `${estimatedProgress}%` }} />
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        </Card>

        <div id="simulation-results" className="scroll-mt-32" />
        <Tabs tabs={tabs} active={active} onChange={setActive} className="sticky top-20 z-20" />
        {error ? <Alert title="Error de simulacion" kind="error">{error}</Alert> : null}
        {usedFallbackEndpoint ? (
          <Alert title="Simulacion de respaldo" kind="warning">
            El endpoint oficial no respondio y se uso el escenario base disponible.
          </Alert>
        ) : null}

        {active === "16avos" ? (
          <div className="space-y-6">
            <Card>
              <CardHeader
                title="Llave de 16avos"
                subtitle={once ? "Camino generado por la ultima simulacion unica." : "Cruces actuales a partir de tablas live y slots locales."}
                action={<Shuffle className="h-5 w-5 text-cyan-200" />}
              />
              <BracketIntegrityStrip
                validation={bracketValidation}
                matches={roundOf32Matches}
                qualifiedCount={qualifiedRows.length}
                simulated={Boolean(once)}
              />
              <BracketView rounds={[{ title: "16avos", matches: roundOf32Matches }]} champion={once?.champion} />
            </Card>
            <Card>
              <CardHeader title="Selecciones en 16avos" subtitle="Clasificados actuales usados para poblar la llave." />
              <DataTable
                rows={qualifiedRows}
                columns={[
                  { key: "slot", label: "Slot" },
                  { key: "team", label: "Seleccion" },
                  { key: "group", label: "Grupo" },
                  { key: "position", label: "Pos." },
                  { key: "points", label: "Pts" },
                  { key: "goalDifference", label: "Dif." },
                  { key: "via", label: "Via" }
                ]}
                empty="No hay tabla live de clasificados disponible."
              />
            </Card>
          </div>
        ) : null}

        {active === "Probabilidades" ? (
          <div className="space-y-6">
            {!summary ? <Alert title="No hay Monte Carlo ejecutado">Ejecuta una simulacion de probabilidades para ver favoritos por ronda.</Alert> : null}
            {summary ? (
              <>
                <div className="grid gap-4 md:grid-cols-4">
                  <MetricCard title="Campeon mas frecuente" value={summary.mostCommonChampion} subtitle="mayor probabilidad simulada" />
                  <MetricCard title="Escenarios" value={summary.nTournaments || "No disponible"} subtitle="corridas Monte Carlo" />
                  <MetricCard title="Modelo activo" value="v4.1/P2F + P3H" subtitle="probabilidad y marcadores separados" />
                  <MetricCard title="Engine" value={summary.runtimeStats?.engine || summary.raw.engine || "fast"} subtitle={summary.runtimeStats?.backendUsed || "cache probabilistico"} />
                </div>
                <BarChartCard
                  title="Probabilidad de campeon"
                  data={topEntries(summary.championProbabilities, 15).map((row) => ({ team: row.team, probability: row.probability }))}
                  xKey="probability"
                  yKey="team"
                  layout="vertical"
                    color="#D4AF37"
                />
                <div className="grid gap-6 xl:grid-cols-2">
                  <BarChartCard
                    title="Probabilidad de llegar a la final"
                    data={topEntries(summary.finalProbabilities, 12).map((row) => ({ team: row.team, probability: row.probability }))}
                    xKey="probability"
                    yKey="team"
                    layout="vertical"
                    color="#06B6D4"
                  />
                  <BarChartCard
                    title="Probabilidad de sobrevivir 16avos"
                    data={topEntries(summary.roundOf16Probabilities, 12).map((row) => ({ team: row.team, probability: row.probability }))}
                    xKey="probability"
                    yKey="team"
                    layout="vertical"
                    color="#16A34A"
                  />
                </div>
              </>
            ) : null}
          </div>
        ) : null}

        {active === "Final" ? (
          <div className="space-y-6">
            {once ? (
              <>
                <div className="grid gap-4 md:grid-cols-3">
                  <MetricCard title="Campeon simulado" value={once.champion} subtitle={once.modelLabel} />
                  <MetricCard title="Finalista" value={once.runnerUp} subtitle="subcampeon de la corrida unica" />
                  <MetricCard title="Senal auxiliar" value={once.ratingSignalLabel} subtitle="columna usada por el motor" />
                </div>
                <Card>
                  <CardHeader title="Camino del campeon" subtitle="Partidos ganados por el campeon en eliminatorias." />
                  <DataTable
                    rows={once.championPath as unknown as Record<string, unknown>[]}
                    columns={[
                      { key: "round", label: "Ronda" },
                      { key: "teamA", label: "Seleccion A" },
                      { key: "teamB", label: "Seleccion B" },
                      { key: "score", label: "Marcador" },
                      { key: "decidedBy", label: "Definicion" }
                    ]}
                    empty="No hay camino disponible para esta simulacion."
                  />
                </Card>
              </>
            ) : (
              <Alert title="No hay camino simulado">Ejecuta Camino probable para ver campeon, final y ruta desde 16avos.</Alert>
            )}
          </div>
        ) : null}

        {active === "Detalle" ? (
          <div className="space-y-6">
            <Card>
              <CardHeader title="Descargas" subtitle="Los botones se habilitan cuando hay datos en la sesion." />
              <div className="flex flex-wrap gap-3">
                <Button variant="secondary" disabled={!roundOf32Raw} onClick={() => roundOf32Raw && downloadText("wc2026_round_of_32.json", JSON.stringify(roundOf32Raw, null, 2), "application/json")}>
                  <Download className="h-4 w-4" />
                  16avos JSON
                </Button>
                <Button variant="secondary" disabled={!summary} onClick={() => summary && downloadText("wc2026_official_summary.json", JSON.stringify(summary.raw, null, 2), "application/json")}>
                  <Download className="h-4 w-4" />
                  Monte Carlo JSON
                </Button>
                <Button variant="secondary" disabled={!once} onClick={() => once && downloadText("wc2026_tournament_once.json", JSON.stringify(once.raw, null, 2), "application/json")}>
                  <Download className="h-4 w-4" />
                  Camino JSON
                </Button>
                <Button variant="secondary" disabled={!qualifiedRows.length} onClick={() => downloadText("wc2026_16avos_clasificados.csv", csvFromRows(qualifiedRows), "text/csv")}>
                  <Download className="h-4 w-4" />
                  Clasificados CSV
                </Button>
              </div>
            </Card>
            <Card>
              <CardHeader title="Estado de datos" subtitle="Fuente actual del bracket de 16avos." />
              <div className="grid gap-3 text-sm text-[rgb(var(--muted))] md:grid-cols-2">
                <InfoRow label="Fuente" value={safeValue(roundOf32Raw?.source_file)} />
                <InfoRow label="Clasificados" value={`${qualifiedRows.length || 0} selecciones cargadas.`} />
                <InfoRow label="Cruces" value={`${roundOf32Matches.length || 0} partidos de 16avos.`} />
                <InfoRow label="Ultimo campeon simulado" value={safeValue(once?.champion || summary?.mostCommonChampion)} />
              </div>
            </Card>
            <Alert title="Analisis personalizado" kind="info">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <span>Para reportes con mas corridas o cortes editoriales, contactanos.</span>
                <a className="inline-flex items-center gap-2 font-bold text-blue-700 hover:text-blue-900" href={SUPPORT_MAILTO}>
                  <Mail className="h-4 w-4" />
                  {SUPPORT_EMAIL}
                </a>
              </div>
            </Alert>
          </div>
        ) : null}
      </div>
    </FeatureGate>
  );
}

function resolveSimulationConfig(simpleType: SimpleSimulationType) {
  const typeConfig = {
    realistic: { sampling_mode: "monte_carlo", calibration_mode: "fifa_strict" },
    conservative: { sampling_mode: "favorite", calibration_mode: "fifa_strict" },
    upsets: { sampling_mode: "monte_carlo", calibration_mode: "balanced" }
  }[simpleType];
  return {
    n_tournaments: PUBLIC_FAST_TOURNAMENTS,
    n_match_simulations: PUBLIC_FAST_MATCH_SIMULATIONS,
    random_seed: Math.floor(Math.random() * 1_000_000_000),
    model_version: MATCH_PREDICTOR_MODEL_VERSION,
    performance_backend: "auto",
    batch_size: 500,
    engine: "fast",
    max_goals: 10,
    simulation_mode: TOURNAMENT_SIMULATION_MODE,
    ...typeConfig
  };
}

function qualifiedRowsForTable(rows: Record<string, unknown>[]) {
  return rows.map((row) => ({
    slot: String(row.slot || ""),
    team: safeValue(row.team_name),
    group: safeValue(row.group_name),
    position: Number(row.group_rank || 0) || "",
    points: Number(row.points || 0),
    goalDifference: Number(row.goal_difference || 0),
    via: row.qualification_route === "best_third" ? "Mejor tercero" : "Top 2",
    thirdPlaceRank: row.third_place_rank || ""
  }));
}

function scrollToSimulationResults() {
  window.setTimeout(() => {
    document.getElementById("simulation-results")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 80);
}

function isAbortError(error: unknown) {
  return error instanceof DOMException && error.name === "AbortError";
}

function BracketIntegrityStrip({
  validation,
  matches,
  qualifiedCount,
  simulated
}: {
  validation?: RoundOf32Response["validation"];
  matches: UiBracketMatch[];
  qualifiedCount: number;
  simulated: boolean;
}) {
  const unresolved = validation?.unresolved_match_ids?.length ?? matches.filter((match) => !match.teamA || !match.teamB).length;
  const duplicateTeams = validation?.duplicate_teams?.length ?? 0;
  const isValid = simulated || validation?.is_valid || (matches.length === 16 && qualifiedCount === 32 && unresolved === 0 && duplicateTeams === 0);
  const statusLabel = simulated ? "Camino simulado" : isValid ? "16avos validados" : "Revisar bracket";

  const items = [
    {
      label: "Cruces",
      value: `${matches.length}/16`,
      ok: matches.length === 16,
      icon: Network
    },
    {
      label: "Clasificados",
      value: `${validation?.qualified_count ?? qualifiedCount}/32`,
      ok: (validation?.qualified_count ?? qualifiedCount) === 32,
      icon: Users
    },
    {
      label: "Pendientes",
      value: String(unresolved),
      ok: unresolved === 0,
      icon: CircleAlert
    },
    {
      label: "Duplicados",
      value: String(duplicateTeams),
      ok: duplicateTeams === 0,
      icon: CheckCircle2
    }
  ];

  return (
    <div className="mb-5 rounded-lg border border-line bg-command-900 p-3">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex items-center gap-2 text-sm font-bold text-[rgb(var(--ink))]">
          {isValid ? <CheckCircle2 className="h-4 w-4 text-pitch-500" /> : <CircleAlert className="h-4 w-4 text-gold" />}
          {statusLabel}
        </div>
        {validation?.missing_slots?.length ? (
          <span className="text-xs font-semibold text-gold">{validation.missing_slots.length} slots faltantes</span>
        ) : null}
      </div>
      <div className="grid gap-2 sm:grid-cols-4">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="rounded-lg border border-line bg-command-850 p-3">
              <div className="flex items-center gap-2 text-[10px] font-bold uppercase text-[rgb(var(--muted))]">
                <Icon className={item.ok ? "h-3.5 w-3.5 text-pitch-500" : "h-3.5 w-3.5 text-gold"} />
                {item.label}
              </div>
              <p className="mt-1 text-lg font-black text-[rgb(var(--ink))]">{item.value}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function ModeButton({
  active,
  onClick,
  children
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={
        active
          ? "min-h-10 rounded-lg border border-blue-600 bg-blue-600 px-3 py-2 text-sm font-bold text-white"
          : "min-h-10 rounded-lg border border-line bg-command-850 px-3 py-2 text-sm font-bold text-[rgb(var(--muted))] transition hover:border-blue-500/30 hover:text-[rgb(var(--ink))]"
      }
    >
      {children}
    </button>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-command-900 p-3">
      <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{label}</p>
      <p className="mt-1 text-[rgb(var(--ink))]">{value}</p>
    </div>
  );
}
