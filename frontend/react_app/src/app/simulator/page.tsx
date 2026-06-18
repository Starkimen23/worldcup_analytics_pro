"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { CircleStop, Download, Mail, Play, Trophy } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Input";
import { Tabs } from "@/components/ui/Tabs";
import { Alert } from "@/components/ui/Alert";
import { MetricCard } from "@/components/cards/MetricCard";
import { ModelContextPanel } from "@/components/cards/ModelContextPanel";
import { GroupTable } from "@/components/tables/GroupTable";
import { DataTable } from "@/components/tables/DataTable";
import { BarChartCard } from "@/components/charts/BarChartCard";
import { BracketView } from "@/components/tournament/BracketView";
import { BrandWatermark } from "@/components/brand/BrandWatermark";
import {
  MATCH_PREDICTOR_MODEL_VERSION,
  SCORELINE_FALLBACK_MODEL_VERSION,
  TOURNAMENT_SIMULATION_MODE
} from "@/lib/constants";
import {
  getBracketSlots,
  getOfficialGroupMatches,
  getOfficialGroups,
  simulateOfficialWorldCupMonteCarlo,
  simulateOfficialWorldCupOnce,
  simulateWorldCupSample,
  type TournamentOnceSummary,
  type WorldCupSummary
} from "@/lib/api";
import {
  adaptBracketRound,
  adaptGroupMatches,
  adaptOfficialGroups,
  adaptTournamentSimulation,
  adaptWorldCupSummary,
  type UiBracketMatch,
  type UiGroupMatch,
  type UiOfficialGroup,
  type UiStandingRow
} from "@/lib/adapters";
import { csvFromRows, downloadText, num, pct, safeValue, topEntries } from "@/lib/formatters";
import { getMockPlan, type PlanName } from "@/lib/plans";
import { useI18n } from "@/lib/i18n";
import { SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";

const tabs = [
  "Configuracion",
  "Fase de Grupos",
  "Tablas de Grupo",
  "Mejores Terceros",
  "Bracket",
  "Final",
  "Probabilidades",
  "Detalle Completo"
];

const PUBLIC_FAST_TOURNAMENTS = 1000;
const PUBLIC_FAST_MATCH_SIMULATIONS = 500;
const CONTACT_EMAIL = SUPPORT_EMAIL;

type SimpleSimulationType = "realistic" | "conservative" | "upsets";

export default function SimulatorPage() {
  const { t } = useI18n();
  const [active, setActive] = useState(tabs[0]);
  const [plan, setPlan] = useState<PlanName>("premium");
  const [simpleType, setSimpleType] = useState<SimpleSimulationType>("realistic");
  const advancedOpen = false;
  const modelVersion = MATCH_PREDICTOR_MODEL_VERSION;
  const nTournaments = PUBLIC_FAST_TOURNAMENTS;
  const nMatchSimulations = PUBLIC_FAST_MATCH_SIMULATIONS;
  const performanceBackend = "auto";
  const batchSize = 500;
  const simulationEngine = "fast";
  const samplingMode = "monte_carlo";
  const calibrationMode = "fifa_strict";
  const maxGoals = 10;
  const [summaryRaw, setSummaryRaw] = useState<WorldCupSummary | null>(null);
  const [onceRaw, setOnceRaw] = useState<TournamentOnceSummary | null>(null);
  const [groups, setGroups] = useState<UiOfficialGroup[]>([]);
  const [fixtures, setFixtures] = useState<UiGroupMatch[]>([]);
  const [bracketTemplate, setBracketTemplate] = useState<UiBracketMatch[]>([]);
  const [usedFallbackEndpoint, setUsedFallbackEndpoint] = useState(false);
  const [loadingMonteCarlo, setLoadingMonteCarlo] = useState(false);
  const [loadingOnce, setLoadingOnce] = useState(false);
  const [elapsedLoadingSeconds, setElapsedLoadingSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [lastSeed, setLastSeed] = useState<number | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    setPlan(getMockPlan());
    getOfficialGroups()
      .then((payload) => setGroups(adaptOfficialGroups(payload)))
      .catch(() => setGroups([]));
    getOfficialGroupMatches()
      .then((payload) => setFixtures(adaptGroupMatches(payload.matches)))
      .catch(() => setFixtures([]));
    getBracketSlots()
      .then((payload) => setBracketTemplate(adaptBracketRound(payload.bracket_slots || [])))
      .catch(() => setBracketTemplate([]));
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

  const isSimulating = loadingMonteCarlo || loadingOnce;
  const estimatedProgress = isSimulating
    ? Math.min(92, Math.max(8, Math.round((1 - Math.exp(-(elapsedLoadingSeconds + 1) / 8)) * 100)))
    : 0;

  const summary = useMemo(() => adaptWorldCupSummary(summaryRaw), [summaryRaw]);
  const once = useMemo(() => adaptTournamentSimulation(onceRaw), [onceRaw]);
  const tournament = once || summary?.sampleTournament;
  const displayMatches = tournament?.groupMatches.length ? tournament.groupMatches : fixtures;
  const matchesByGroup = useMemo(() => groupBy(displayMatches, "groupName"), [displayMatches]);
  const standingsByGroup = useMemo(() => groupBy(tournament?.groupStandings || [], "groupName"), [tournament]);
  const templateByRound = useMemo(() => groupBy(bracketTemplate, "round"), [bracketTemplate]);
  const bracketRounds = useMemo(
    () => [
      { title: "Ronda de 32", matches: tournament?.roundOf32.length ? tournament.roundOf32 : templateByRound["Round of 32"] || [] },
      { title: "Octavos", matches: tournament?.roundOf16.length ? tournament.roundOf16 : templateByRound["Round of 16"] || [] },
      { title: "Cuartos", matches: tournament?.quarterfinals.length ? tournament.quarterfinals : templateByRound["Quarter-finals"] || [] },
      { title: "Semifinales", matches: tournament?.semifinals.length ? tournament.semifinals : templateByRound["Semi-finals"] || [] },
      { title: "Final", matches: tournament?.final.length ? tournament.final : templateByRound.Final || [] }
    ],
    [tournament, templateByRound]
  );

  async function runMonteCarlo() {
    const controller = new AbortController();
    abortControllerRef.current = controller;
    setLoadingMonteCarlo(true);
    setError(null);
    setUsedFallbackEndpoint(false);
    const runSeed = Math.floor(Math.random() * 1_000_000_000);
    const config = resolveSimulationConfig({
      plan,
      advancedOpen,
      simpleType,
      current: {
        modelVersion,
        nTournaments,
        nMatchSimulations,
        randomSeed: runSeed,
        performanceBackend,
        batchSize,
        simulationEngine,
        samplingMode,
        calibrationMode,
        maxGoals
      }
    });
    setLastSeed(config.randomSeed);
    try {
      const payload = await simulateOfficialWorldCupMonteCarlo({
        n_tournaments: config.nTournaments,
        n_match_simulations: config.nMatchSimulations,
        random_seed: config.randomSeed,
        model_version: config.modelVersion,
        performance_backend: config.performanceBackend,
        batch_size: config.batchSize,
        engine: config.simulationEngine,
        sampling_mode: config.samplingMode,
        calibration_mode: config.calibrationMode,
        max_goals: config.maxGoals,
        simulation_mode: TOURNAMENT_SIMULATION_MODE
      }, controller.signal);
      setSummaryRaw(payload);
      setActive("Probabilidades");
      scrollToSimulationResults();
    } catch (err) {
      if (isAbortError(err)) return;
      try {
        const fallbackPayload = await simulateWorldCupSample({
          n_tournaments: config.nTournaments,
          n_match_simulations: config.nMatchSimulations,
          random_seed: config.randomSeed,
          model_version: SCORELINE_FALLBACK_MODEL_VERSION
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
    const runSeed = Math.floor(Math.random() * 1_000_000_000);
    const config = resolveSimulationConfig({
      plan,
      advancedOpen,
      simpleType,
      forceMostLikelyPath: true,
      current: {
        modelVersion,
        nTournaments,
        nMatchSimulations,
        randomSeed: runSeed,
        performanceBackend,
        batchSize,
        simulationEngine,
        samplingMode,
        calibrationMode,
        maxGoals
      }
    });
    setLastSeed(config.randomSeed);
    try {
      const payload = await simulateOfficialWorldCupOnce({
        random_seed: config.randomSeed,
        model_version: config.modelVersion,
        sampling_mode: config.samplingMode,
        calibration_mode: config.calibrationMode,
        max_goals: config.maxGoals,
        simulation_mode: TOURNAMENT_SIMULATION_MODE
      }, controller.signal);
      setOnceRaw(payload);
      setActive("Fase de Grupos");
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
    <div className="space-y-8">
      <PageHeader
        badge={t("simulator.badge")}
        title={t("simulator.title")}
        subtitle={t("simulator.subtitle")}
      />
      <BrandWatermark variant="badge" />

      <Alert title="Modelo activo" kind="info">
  El simulador combina v4.1 para probabilidades 1X2 con Poisson v3.1 para lambdas y marcadores auxiliares. Los resultados completados se fijan en modo condicional.
</Alert>

      <Alert title="Como leer esta simulacion" kind="info">
        Cada corrida usa una semilla distinta y visible. La pestaña <strong>Probabilidades</strong> es la lectura principal
        del Monte Carlo; las pestañas de grupos, bracket y final son escenarios de una corrida posible. Para analisis
        partido a partido con 1X2, marcador probable, xG auxiliar y heatmap, usa el{" "}
        <Link href="/match-center" className="font-bold text-cyan-100 hover:text-white">
          Simulador de Partido
        </Link>.
      </Alert>

      <ModelContextPanel compact />

<div className="grid gap-4 md:grid-cols-3">
  <MetricCard title="Grupos oficiales" value={groups.length || "No disponible"} subtitle="A-L, 4 selecciones por grupo" />
  <MetricCard title="Partidos de grupo" value={fixtures.length || "No disponible"} subtitle="72 cruces generados desde los grupos oficiales" />
  <MetricCard title="Modelo de torneo" value="v4.1 + Poisson v3.1" subtitle="Sistema híbrido con capas identificadas" />
</div>

      <Tabs tabs={tabs} active={active} onChange={setActive} className="sticky top-20 z-20" />
      <div id="simulation-results" className="scroll-mt-32" />
      {error ? <Alert title="Error de simulacion" kind="error">{error}</Alert> : null}
      {usedFallbackEndpoint ? (
        <Alert title="Simulacion de respaldo" kind="warning">
          El endpoint oficial no respondio y se uso el escenario base disponible. Los resultados no corresponden al endpoint de grupos oficiales.
        </Alert>
      ) : null}

      {active === "Configuracion" ? (
        <div className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
          <Card>
            <CardHeader title="Simulación rápida" subtitle={t("simulator.fastOnly")} />
            <div className="grid gap-4 lg:grid-cols-2">
              <LabeledControl label="Tipo de simulacion">
                <Select value={simpleType} onChange={(event) => setSimpleType(event.target.value as SimpleSimulationType)}>
                  <option value="realistic">Realista</option>
                  <option value="conservative">Conservadora</option>
                  <option value="upsets">Sorpresas activadas</option>
                </Select>
              </LabeledControl>
              <div className="rounded-xl border border-line bg-white/[0.04] px-4 py-3 text-sm text-slate-200">
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">Modo</p>
                <p className="mt-1 font-black text-white">Rápida / Fast</p>
                <p className="mt-1 text-xs leading-5 text-slate-400">{PUBLIC_FAST_TOURNAMENTS.toLocaleString("es-MX")} corridas máximo público.</p>
              </div>
            </div>
            <div className="mt-4 rounded-xl border border-cyan-300/20 bg-cyan-400/10 px-4 py-3 text-sm text-cyan-100">
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-200">Semilla de corrida</p>
              <p className="mt-1 font-semibold text-white">
                {lastSeed ? lastSeed.toLocaleString("es-MX") : "Se generara automaticamente al correr el simulador"}
              </p>
              <p className="mt-1 text-xs leading-5 text-slate-300">
                Si corres el simulador de nuevo, la semilla cambia y el escenario puede variar. Compara resultados desde Probabilidades.
              </p>
            </div>
            <div className="mt-5 flex flex-wrap gap-3">
              <Button onClick={runMonteCarlo} disabled={isSimulating}>
                <Play className="h-4 w-4" />
                {loadingMonteCarlo ? t("simulator.running") : t("simulator.run")}
              </Button>
              <Button variant="gold" onClick={runSingleTournament} disabled={isSimulating}>
                <Trophy className="h-4 w-4" />
                {loadingOnce ? "Simulando camino..." : t("simulator.path")}
              </Button>
              {isSimulating ? (
                <Button variant="secondary" onClick={cancelSimulation}>
                  <CircleStop className="h-4 w-4" />
                  Cancelar
                </Button>
              ) : null}
            </div>
            {isSimulating ? (
              <div className="mt-4 rounded-xl border border-cyan-300/30 bg-cyan-400/10 p-4" role="status" aria-live="polite">
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="font-semibold text-cyan-100">Procesando escenarios</span>
                  <span className="data-mono text-slate-200">{estimatedProgress}% · {elapsedLoadingSeconds}s</span>
                </div>
                <div className="mt-3 h-2 overflow-hidden rounded-full bg-command-950" role="progressbar" aria-label="Progreso estimado de simulación" aria-valuemin={0} aria-valuemax={100} aria-valuenow={estimatedProgress}>
                  <div className="h-full rounded-full bg-cyan-400 transition-[width] duration-500" style={{ width: `${estimatedProgress}%` }} />
                </div>
                <p className="mt-2 text-xs leading-5 text-slate-300">Progreso estimado según el tiempo transcurrido. Puedes cancelar sin perder resultados anteriores.</p>
              </div>
            ) : null}
            <Alert title="Análisis personalizado" kind="info">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <span>{t("simulator.ctaCustom")}</span>
                <a className="inline-flex items-center gap-2 font-bold text-cyan-100 hover:text-white" href={SUPPORT_MAILTO}>
                  <Mail className="h-4 w-4" />
                  {CONTACT_EMAIL}
                </a>
              </div>
            </Alert>
          </Card>
          <Card>
  <CardHeader
    title="Lectura del torneo"
    subtitle="El simulador proyecta el camino completo desde fase de grupos hasta la final."
  />
  <div className="space-y-3 text-sm text-slate-300">
    <InfoRow label="Formato" value="12 grupos de 4 selecciones" />
    <InfoRow label="Fase inicial" value="72 partidos de grupos oficiales" />
    <InfoRow label="Clasificación" value="Avanzan líderes, segundos lugares y mejores terceros" />
    <InfoRow label="Eliminatorias" value="Bracket completo hasta la final" />
    <InfoRow label="Modelo activo" value="Draft Analytica v4.1" />
    <InfoRow label="Uso recomendado" value="Comparar escenarios, favoritos y rutas probables" />
  </div>
</Card>
        </div>
      ) : null}

      {active === "Fase de Grupos" ? (
        <div className="grid gap-6 xl:grid-cols-3">
          {groups.map((group) => (
            <Card key={group.groupName}>
              <GroupTable groupName={group.groupName} groupLabel={group.groupLabel} teams={group.teams} />
              <GroupMatchesList matches={matchesByGroup[group.groupName] || []} />
              {summary ? (
                <div className="mt-4 rounded-2xl border border-line bg-white/[0.03] p-3 text-sm text-slate-300">
                  Mayor probabilidad de ganar grupo: {pct(Math.max(...group.teams.map((team) => summary.groupWinnerProbabilities[team.canonicalTeamName] || summary.groupWinnerProbabilities[team.teamName] || 0)))}
                </div>
              ) : null}
            </Card>
          ))}
          {!groups.length ? <Alert title="Grupos oficiales no disponibles">Verifica que el backend tenga cargados los grupos oficiales 2026.</Alert> : null}
        </div>
      ) : null}

      {active === "Tablas de Grupo" ? (
        <div className="grid gap-6 xl:grid-cols-3">
          {groups.map((group) => (
            <Card key={group.groupName}>
              <CardHeader title={group.groupLabel} subtitle="Tabla de la simulacion unica" />
              <StandingsTable rows={standingsByGroup[group.groupName] || []} />
            </Card>
          ))}
          {!tournament ? (
            <Alert title="No hay simulacion unica todavia">Ejecuta &quot;Simular torneo unico&quot; para generar puntos, goles y clasificacion por grupo.</Alert>
          ) : null}
        </div>
      ) : null}

      {active === "Mejores Terceros" ? (
        <Card>
          <CardHeader title="Ranking de mejores terceros" subtitle="Los 8 mejores terceros avanzan a ronda de 32." />
          {tournament ? <ThirdPlaceTable rows={tournament.thirdPlaceTable} /> : <Alert title="No hay simulacion unica todavia">Ejecuta una simulacion unica para construir la tabla de terceros.</Alert>}
        </Card>
      ) : null}

      {active === "Bracket" ? (
        <Card>
          <CardHeader title="Llave del torneo" subtitle="La ronda de 32 se resuelve con top 2 de grupo y mejores terceros; las rondas siguientes usan ganadores de la ronda anterior." />
          <BracketView rounds={bracketRounds} champion={tournament?.champion} />
        </Card>
      ) : null}

      {active === "Final" ? (
        <div className="space-y-6">
          {tournament ? (
            <>
              <div className="grid gap-4 md:grid-cols-3">
                <MetricCard title="Campeon simulado" value={tournament.champion} subtitle={tournament.modelLabel} />
                <MetricCard title="Finalista" value={tournament.runnerUp} subtitle="subcampeon de la corrida unica" />
                <MetricCard title="Senal auxiliar" value={tournament.ratingSignalLabel} subtitle="columna usada por el motor de torneo" />
              </div>
              <Card>
                <CardHeader title="Camino del campeon" subtitle="Partidos ganados por el campeon en rondas eliminatorias." />
                <DataTable
                  rows={tournament.championPath as unknown as Record<string, unknown>[]}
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
            <Alert title="No hay simulacion unica todavia">Ejecuta una simulacion unica para ver campeon, final y camino del campeon.</Alert>
          )}
        </div>
      ) : null}

      {active === "Probabilidades" ? (
        <div className="space-y-6">
          <Alert title="Lectura principal" kind="info">
            Esta vista resume el Monte Carlo. Dale mas peso a probabilidades por ronda, final y campeonato; los marcadores y brackets de otras pestañas son ejemplos de escenarios.
          </Alert>
          {!summary ? <Alert title="No hay Monte Carlo ejecutado todavia">Ejecuta una simulacion de probabilidades para explorar avance por ronda.</Alert> : null}
          {summary ? (
            <>
              <div className="grid gap-4 md:grid-cols-4">
  <MetricCard
    title="Campeon mas frecuente"
    value={summary.mostCommonChampion}
    subtitle="seleccion con mayor probabilidad simulada"
  />
  <MetricCard
    title="Escenarios simulados"
    value={summary.nTournaments || "No disponible"}
    subtitle="corridas Monte Carlo"
  />
  <MetricCard
    title="Modelo activo"
    value="Draft Analytica v4.1"
    subtitle="proyeccion integral del torneo"
  />
  <MetricCard
    title="Bracket"
    value={summary.raw.bracket_note ? "Configurado" : "Estimado"}
    subtitle="ruta completa hasta la final"
  />
</div>

<div className="grid gap-4 md:grid-cols-3">
  <MetricCard
    title="Lectura principal"
    value="Probabilidades por ronda"
    subtitle="avance, final y campeonato"
  />
  <MetricCard
    title="Formato"
    value="Mundial 2026"
    subtitle="grupos oficiales y mejores terceros"
  />
  <MetricCard
    title="Uso recomendado"
    value="Comparar escenarios"
    subtitle="favoritos, rutas y posibles sorpresas"
  />
</div>
              <BarChartCard
                title="Probabilidad de campeon"
                data={topEntries(summary.championProbabilities, 15).map((row) => ({ team: row.team, probability: row.probability }))}
                xKey="probability"
                yKey="team"
                layout="vertical"
                color="#C4A84B"
              />
              <div className="grid gap-6 xl:grid-cols-2">
                <BarChartCard
                  title="Probabilidad de llegar a la final"
                  data={topEntries(summary.finalProbabilities, 12).map((row) => ({ team: row.team, probability: row.probability }))}
                  xKey="probability"
                  yKey="team"
                  layout="vertical"
                  color="#22d3ee"
                />
                <BarChartCard
                  title="Probabilidad de ganar grupo"
                  data={topEntries(summary.groupWinnerProbabilities, 12).map((row) => ({ team: row.team, probability: row.probability }))}
                  xKey="probability"
                  yKey="team"
                  layout="vertical"
                />
              </div>
              <div className="grid gap-6 xl:grid-cols-2">
                <BarChartCard
                  title="Probabilidad de ser mejor tercero"
                  data={topEntries(summary.groupThirdPlaceProbabilities, 12).map((row) => ({ team: row.team, probability: row.probability }))}
                  xKey="probability"
                  yKey="team"
                  layout="vertical"
                  color="#94a3b8"
                />
                <BarChartCard
                  title="Riesgo de eliminacion en grupos"
                  data={topEntries(summary.groupEliminationProbabilities, 12).map((row) => ({ team: row.team, probability: row.probability }))}
                  xKey="probability"
                  yKey="team"
                  layout="vertical"
                  color="#f87171"
                />
              </div>
            </>
          ) : null}
        </div>
      ) : null}

      {active === "Detalle Completo" ? (
        <div className="space-y-6">
          <Card>
            <CardHeader title="Descargas reales" subtitle="Los botones se habilitan solo con datos cargados en esta sesion." />
            <div className="flex flex-wrap gap-3">
              <Button variant="secondary" disabled={!summary} onClick={() => summary && downloadText("wc2026_official_summary.json", JSON.stringify(summary.raw, null, 2), "application/json")}>
                <Download className="h-4 w-4" />
                Resumen Monte Carlo JSON
              </Button>
              <Button variant="secondary" disabled={!tournament} onClick={() => tournament && downloadText("wc2026_tournament_once.json", JSON.stringify(tournament.raw, null, 2), "application/json")}>
                <Download className="h-4 w-4" />
                Torneo unico JSON
              </Button>
              <Button variant="secondary" disabled={!summary} onClick={() => summary && downloadText("wc2026_champion_probabilities.csv", csvFromRows(topEntries(summary.championProbabilities, 48)), "text/csv")}>
                <Download className="h-4 w-4" />
                Campeon CSV
              </Button>
              <Button variant="secondary" disabled={!tournament} onClick={() => tournament && downloadText("wc2026_group_standings.csv", csvFromRows(tournament.groupStandings.map(standingToCsvRow)), "text/csv")}>
                <Download className="h-4 w-4" />
                Tablas de grupo CSV
              </Button>
              <Button variant="secondary" disabled={!fixtures.length} onClick={() => downloadText("wc2026_group_fixtures.csv", csvFromRows(fixtures.map(matchToCsvRow)), "text/csv")}>
                <Download className="h-4 w-4" />
                Fixtures de grupo CSV
              </Button>
            </div>
          </Card>
          <Card>
            <CardHeader title="Estado de datos" subtitle="Lectura actual de grupos, partidos y bracket cargados." />
            <div className="grid gap-3 text-sm text-slate-300 md:grid-cols-2">
              <InfoRow label="Grupos" value={`${groups.length || 0} grupos cargados desde CSV oficial local.`} />
              <InfoRow label="Fixtures" value={`${fixtures.length || 0} partidos de grupo disponibles para simulacion.`} />
              <InfoRow label="Bracket" value={`${bracketTemplate.length || 0} slots cargados desde configuracion local.`} />
              <InfoRow label="Ultimo campeon" value={safeValue(tournament?.champion || summary?.mostCommonChampion)} />
            </div>
          </Card>
        </div>
      ) : null}
    </div>
    </FeatureGate>
  );
}

function scrollToSimulationResults() {
  window.setTimeout(() => {
    document.getElementById("simulation-results")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 80);
}

function isAbortError(error: unknown) {
  return error instanceof DOMException && error.name === "AbortError";
}

function LabeledControl({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="space-y-2">
      <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{label}</span>
      {children}
    </label>
  );
}

type TechnicalConfig = {
  modelVersion: string;
  nTournaments: number;
  nMatchSimulations: number;
  randomSeed: number;
  performanceBackend: string;
  batchSize: number;
  simulationEngine: string;
  samplingMode: string;
  calibrationMode: string;
  maxGoals: number;
};

function resolveSimulationConfig({
  plan,
  advancedOpen,
  simpleType,
  current,
  forceMostLikelyPath = false
}: {
  plan: PlanName;
  advancedOpen: boolean;
  simpleType: SimpleSimulationType;
  current: TechnicalConfig;
  forceMostLikelyPath?: boolean;
}): TechnicalConfig {
  if (isAdvancedPlan(plan) && advancedOpen && !forceMostLikelyPath) return current;
  const intensityConfig = { nTournaments: 1000, nMatchSimulations: 500, batchSize: 500 };
  const typeConfig = {
    realistic: { samplingMode: "monte_carlo", calibrationMode: "fifa_strict" },
    conservative: { samplingMode: "favorite", calibrationMode: "fifa_strict" },
    upsets: { samplingMode: "monte_carlo", calibrationMode: "balanced" }
  }[simpleType];
  return {
    modelVersion: MATCH_PREDICTOR_MODEL_VERSION,
    nTournaments: intensityConfig.nTournaments,
    nMatchSimulations: intensityConfig.nMatchSimulations,
    randomSeed: forceMostLikelyPath
      ? current.randomSeed
      : Math.floor(Math.random() * 1_000_000_000),
    performanceBackend: "auto",
    batchSize: intensityConfig.batchSize,
    simulationEngine: "fast",
    samplingMode: forceMostLikelyPath ? "favorite" : typeConfig.samplingMode,
    calibrationMode: forceMostLikelyPath ? "favorite_path" : typeConfig.calibrationMode,
    maxGoals: 10
  };
}

function isAdvancedPlan(plan: PlanName) {
  return plan === "pro" || plan === "pro_world_cup_pass" || plan === "admin";
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-white/[0.03] p-3">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{label}</p>
      <p className="mt-1 text-slate-200">{value}</p>
    </div>
  );
}

function GroupMatchesList({ matches }: { matches: UiGroupMatch[] }) {
  if (!matches.length) {
    return <p className="mt-4 text-sm text-slate-500">Fixtures no disponibles para este grupo.</p>;
  }
  return (
    <div className="mt-5 space-y-2">
      <div>
  <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">
    Ejemplo de corrida simulada
  </p>
  <p className="mt-1 text-xs leading-5 text-slate-400">
    Los marcadores pertenecen a una simulación individual. Las probabilidades debajo de cada partido reflejan la fuerza agregada del modelo.
  </p>
</div>
      {matches.map((match, index) => (
        <div key={`${match.groupName}-${match.matchNumber || index}`} className="rounded-xl border border-line bg-white/[0.03] p-3 text-sm">
          <div className="flex items-center justify-between gap-3">
            <span className="font-semibold text-white">{match.teamA}</span>
            <span className="data-mono rounded-lg bg-command-950 px-2 py-1 text-slate-200">{match.score || "vs"}</span>
            <span className="font-semibold text-white">{match.teamB}</span>
          </div>
          {match.probabilityA !== null || match.probabilityDraw !== null || match.probabilityB !== null ? (
            <div className="mt-2 grid grid-cols-3 gap-2 text-center text-xs text-slate-400">
              <span>{pct(match.probabilityA)}</span>
              <span>{pct(match.probabilityDraw)}</span>
              <span>{pct(match.probabilityB)}</span>
            </div>
          ) : null}
          {match.score && match.upsetLabel ? (
            <div className={upsetBadgeClass(match.upsetLabel)}>{match.upsetLabel}</div>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function StandingsTable({ rows }: { rows: UiStandingRow[] }) {
  if (!rows.length) {
    return <div className="rounded-2xl border border-line bg-white/[0.03] p-5 text-sm text-slate-400">Tabla pendiente. Ejecuta una simulacion unica.</div>;
  }
  return (
    <DataTable
      rows={rows as unknown as Record<string, unknown>[]}
      columns={[
        { key: "position", label: "Pos." },
        { key: "teamName", label: "Seleccion" },
        { key: "points", label: "Pts" },
        { key: "wins", label: "G" },
        { key: "draws", label: "E" },
        { key: "losses", label: "P" },
        { key: "goalDifference", label: "Dif." },
        { key: "statusLabel", label: "Estado" }
      ]}
    />
  );
}

function ThirdPlaceTable({ rows }: { rows: UiStandingRow[] }) {
  if (!rows.length) {
    return <div className="rounded-2xl border border-line bg-white/[0.03] p-5 text-sm text-slate-400">Ranking de terceros pendiente.</div>;
  }
  return (
    <DataTable
      rows={rows as unknown as Record<string, unknown>[]}
      columns={[
        { key: "position", label: "Rank" },
        { key: "groupLabel", label: "Grupo" },
        { key: "teamName", label: "Seleccion" },
        { key: "points", label: "Pts" },
        { key: "goalDifference", label: "Dif." },
        { key: "goalsFor", label: "GF" },
        { key: "statusLabel", label: "Estado" }
      ]}
    />
  );
}

function groupBy<T>(rows: T[], key: keyof T): Record<string, T[]> {
  return rows.reduce<Record<string, T[]>>((acc, row) => {
    const value = String(row[key] || "");
    if (!acc[value]) acc[value] = [];
    acc[value].push(row);
    return acc;
  }, {});
}

function matchToCsvRow(match: UiGroupMatch) {
  return {
    grupo: match.groupLabel,
    partido: match.matchNumber,
    seleccion_a: match.teamA,
    seleccion_b: match.teamB,
    marcador: match.score || "",
    probabilidad_a: match.probabilityA ?? "",
    probabilidad_empate: match.probabilityDraw ?? "",
    probabilidad_b: match.probabilityB ?? ""
  };
}

function standingToCsvRow(row: UiStandingRow) {
  return {
    grupo: row.groupLabel,
    posicion: row.position,
    seleccion: row.teamName,
    puntos: row.points,
    jugados: row.played,
    ganados: row.wins,
    empatados: row.draws,
    perdidos: row.losses,
    goles_favor: row.goalsFor,
    goles_contra: row.goalsAgainst,
    diferencia: row.goalDifference,
    score_modelo: row.modelScore !== null ? num(row.modelScore, 2) : "",
    estado: row.statusLabel
  };
}

function upsetBadgeClass(label: string) {
  const base = "mt-2 inline-flex rounded-full border px-2 py-1 text-[11px] font-bold uppercase tracking-[0.14em]";
  if (label === "Alta sorpresa") return `${base} border-red-400/30 bg-red-400/10 text-red-200`;
  if (label === "Sorpresa") return `${base} border-gold/40 bg-gold/10 text-gold`;
  return `${base} border-pitch-500/30 bg-pitch-500/10 text-pitch-500`;
}
