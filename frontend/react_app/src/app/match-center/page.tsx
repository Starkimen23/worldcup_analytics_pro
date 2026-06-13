"use client";

import { useEffect, useMemo, useState } from "react";
import { Download, Share2 } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { ProbabilityCard } from "@/components/cards/ProbabilityCard";
import { MetricCard } from "@/components/cards/MetricCard";
import { ComparisonRadarChart } from "@/components/charts/ComparisonRadarChart";
import { ProbabilityBarChart } from "@/components/charts/ProbabilityBarChart";
import { ScorelineHeatmap } from "@/components/charts/ScorelineHeatmap";
import { DataTable } from "@/components/tables/DataTable";
import { getRankings, matchupPdfReportUrl, predictMatch, simulateMatch, type MatchPrediction, type SimulationSummary, type TeamEnrichment } from "@/lib/api";
import { adaptPrediction, adaptRankings, type UiPrediction, type UiRankingRow } from "@/lib/adapters";
import { MATCH_PREDICTOR_MODEL_VERSION, SCORELINE_FALLBACK_MODEL_VERSION } from "@/lib/constants";
import { eurCompact, formatRank, num, pct } from "@/lib/formatters";
import { buildComparisonRadar, coverageBadges, findRankingByTeam, profileFromRanking, profilesFromRankings, type TeamSignalProfile } from "@/lib/teamSignals";

type MatchCenterPayload = (MatchPrediction & Partial<SimulationSummary>) | (SimulationSummary & Partial<MatchPrediction>);

export default function MatchCenterPage() {
  const [teams, setTeams] = useState<UiRankingRow[]>([]);
  const [teamA, setTeamA] = useState("France");
  const [teamB, setTeamB] = useState("Brazil");
  const [nSimulations, setNSimulations] = useState(1000);
  const [prediction, setPrediction] = useState<MatchPrediction | null>(null);
  const [simulation, setSimulation] = useState<SimulationSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [shareCopied, setShareCopied] = useState(false);

  useEffect(() => {
    getRankings(500, false)
      .then((payload) => {
        const names = adaptRankings(payload.rankings || []);
        setTeams(names);
        if (names[0]) setTeamA(names[0].apiTeamName);
        if (names[1]) setTeamB(names[1].apiTeamName);
      })
      .catch(() => setTeams([]));
  }, []);

  async function run() {
    setLoading(true);
    setError(null);
    try {
      const [pred, sim] = await Promise.all([
        predictMatch({
          team_a: teamA,
          team_b: teamB,
          model_version: MATCH_PREDICTOR_MODEL_VERSION
        }),
        simulateMatch({
          team_a: teamA,
          team_b: teamB,
          model_version: SCORELINE_FALLBACK_MODEL_VERSION,
          n_simulations: nSimulations
        })
      ]);
      setPrediction(pred);
      setSimulation(sim);
      setShareCopied(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error desconocido");
    } finally {
      setLoading(false);
    }
  }

  async function shareMatchInsight() {
    if (!active) return;
    const text = [
      `Analisis Draft Analytica: ${active.teamA} vs ${active.teamB}`,
      `${active.teamA}: ${pct(active.probTeamAWin || 0)} | Empate: ${pct(active.probDraw || 0)} | ${active.teamB}: ${pct(active.probTeamBWin || 0)}`,
      `Modelo principal: Draft Analytica v4.1. Scorelines y xG auxiliar: Poisson v3.1.`,
      `Copa del Mundo 2026 by Draft Analytica: menos ruido, mas contexto.`,
      `${window.location.origin}/match-center`
    ].join("\n");
    if (navigator.share) {
      await navigator.share({ title: `${active.teamA} vs ${active.teamB}`, text, url: `${window.location.origin}/match-center` });
      return;
    }
    await navigator.clipboard.writeText(text);
    setShareCopied(true);
    window.setTimeout(() => setShareCopied(false), 2200);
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

      // Marcadores, heatmap y goles esperados: fallback Poisson / simulateMatch.
      expected_goals_team_a: simulation.expected_goals_team_a ?? prediction.expected_goals_team_a,
      expected_goals_team_b: simulation.expected_goals_team_b ?? prediction.expected_goals_team_b,
      total_expected_goals: simulation.total_expected_goals ?? prediction.total_expected_goals,
      most_likely_score: simulation.most_likely_score ?? prediction.most_likely_score,
      top_scorelines: simulation.top_scorelines ?? prediction.top_scorelines,
      score_matrix: simulation.score_matrix ?? prediction.score_matrix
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

  return (
    <FeatureGate feature="match_center">
    <div className="space-y-8">
      <PageHeader
        badge="Simulador de Partido"
        title="Simulador de Partido"
        subtitle="Simula enfrentamientos, compara señales de ambas selecciones y revisa como Draft Analytica v4 distribuye sus probabilidades."
      />

      <Card>
        <CardHeader title="Simulacion" subtitle="Selecciona equipos reales. Las probabilidades usan Draft Analytica v4; el volumen controla el motor auxiliar de marcadores." />
        <div className="grid gap-3 lg:grid-cols-[1fr_1fr_1.4fr_180px_auto]">
          <Select value={teamA} onChange={(event) => setTeamA(event.target.value)}>
            {(teams.length ? teams : [{ teamName: teamA, apiTeamName: teamA } as UiRankingRow]).map((team) => (
              <option key={team.apiTeamName} value={team.apiTeamName}>
                {team.teamName}
              </option>
            ))}
          </Select>
          <Select value={teamB} onChange={(event) => setTeamB(event.target.value)}>
            {(teams.length ? teams : [{ teamName: teamB, apiTeamName: teamB } as UiRankingRow]).map((team) => (
              <option key={team.apiTeamName} value={team.apiTeamName}>
                {team.teamName}
              </option>
            ))}
          </Select>
          <div className="rounded-xl border border-cyan-400/30 bg-cyan-400/10 px-4 py-3 text-sm text-cyan-100">
            <div className="text-[11px] uppercase tracking-[0.22em] text-cyan-300">
              Modelo de predicción
            </div>
            <div className="mt-1 font-semibold text-white">
              Draft Analytica v4 · Elo dinámico + forma reciente
            </div>
            <div className="mt-1 text-xs text-slate-300">
              Probabilidades 1X2 generadas con Draft Analytica v4. Marcadores, xG y heatmap con motor Poisson auxiliar v3.1.
            </div>
          </div>
          <Input type="number" min={100} max={10000} value={nSimulations} onChange={(event) => setNSimulations(Number(event.target.value))} />
          <Button onClick={run} disabled={loading}>{loading ? "Simulando..." : "Simular partido"}</Button>
        </div>
      </Card>

      {error ? <Alert title="No se pudo simular" kind="error">{error}</Alert> : null}
      {!active ? <Alert title="No hay simulacion ejecutada todavia">Ejecuta una simulacion para explorar probabilidades, goles esperados y marcadores.</Alert> : null}

      {active ? (
        <>
          <div className="grid gap-4 md:grid-cols-5">
            <ProbabilityCard team={active.teamA} label="Probabilidad local" probability={active.probTeamAWin || 0} variant="blue" />
            <ProbabilityCard team="Empate" label="Empate" probability={active.probDraw || 0} variant="green" />
            <ProbabilityCard team={active.teamB} label="Probabilidad visitante" probability={active.probTeamBWin || 0} variant="gold" />
            <MetricCard title={`xG estimado ${active.teamA}`} value={num(active.expectedGoalsA)} subtitle="Poisson v3.1 auxiliar" />
            <MetricCard title={`xG estimado ${active.teamB}`} value={num(active.expectedGoalsB)} subtitle="Poisson v3.1 auxiliar" />
          </div>

          <div className="grid gap-6 xl:grid-cols-[0.85fr_1.15fr]">
            <Card>
              <CardHeader title="Goles esperados" subtitle="Motor Poisson auxiliar v3.1 para scorelines y heatmap" />
              <div className="grid gap-3 md:grid-cols-3">
                <MetricCard title={active.teamA} value={num(active.expectedGoalsA)} subtitle="Goles esperados" />
                <MetricCard title={active.teamB} value={num(active.expectedGoalsB)} subtitle="Goles esperados" />
                <MetricCard title="Total esperado" value={num(active.totalExpectedGoals)} subtitle="Suma de ambos equipos" />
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
            subtitle="Poder relativo de ambas selecciones en señales disponibles"
            data={radarData}
            teamA={active.teamA}
            teamB={active.teamB}
            note="Radar normalizado 0-100 con señales disponibles. No todas las selecciones tienen la misma cobertura."
          />

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader title="Marcadores mas probables" subtitle="Distribucion de marcadores del motor Poisson auxiliar v3.1" />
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

          <Card>
            <CardHeader title="Comparativo de señales" subtitle="Datos cruzados por seleccion; xG y mercado son contexto, no señales centrales de v4" />
            <SignalComparison teamA={active.teamA} teamB={active.teamB} a={active.teamAEnrichment} b={active.teamBEnrichment} ratingA={active.ratingValueA} ratingB={active.ratingValueB} />
          </Card>

          <Card>
            <CardHeader title="Lectura del modelo" subtitle="Interpretacion automatica, no afirmacion absoluta" />
            <ModelReading active={active} teamAProfile={activeTeamAProfile} teamBProfile={activeTeamBProfile} />
            <div className="mt-5">
              <div className="flex flex-wrap gap-3">
                <Button variant="secondary" onClick={shareMatchInsight}>
                  <Share2 className="h-4 w-4" />
                  {shareCopied ? "Texto copiado" : "Compartir analisis"}
                </Button>
                <Button variant="secondary" onClick={() => window.open(matchupPdfReportUrl(teamA, teamB), "_blank")}>
                  <Download className="h-4 w-4" />
                  Descargar reporte PDF del partido
                </Button>
              </div>
            </div>
          </Card>
        </>
      ) : null}
    </div>
    </FeatureGate>
  );
}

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
    return `El empate aparece como el resultado individual mas probable por la distribucion de goles esperados y la cercania entre ambas selecciones.`;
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
  rows.push("Draft Analytica v4 prioriza Elo dinamico, forma reciente, fuerza de rivales, descanso y tipo de partido para el 1X2.");
  if (active.probDraw !== null && active.probDraw >= 0.22) rows.push("El empate mantiene probabilidad relevante aunque no sea el resultado principal.");
  return rows.length ? rows : ["No hay suficientes señales comunes para una comparacion directa amplia."];
}

function riskNotes(active: UiPrediction, a: TeamSignalProfile, b: TeamSignalProfile) {
  const outcomes = [active.probTeamAWin ?? 0, active.probDraw ?? 0, active.probTeamBWin ?? 0].sort((x, y) => y - x);
  const risks: string[] = [];
  if (outcomes[0] - outcomes[1] <= 0.06) risks.push("Partido cerrado: las probabilidades principales estan muy cercanas.");
  if (!a.hasXg || !b.hasXg) risks.push("La cobertura xG proviene de StatsBomb Open Data y no esta disponible para todas las selecciones.");
  if (!a.hasMarketValue || !b.hasMarketValue) risks.push("Al menos una seleccion tiene cobertura incompleta de valor de plantilla.");
  if (coverageBadges(a).includes("fallback") || coverageBadges(b).includes("fallback")) risks.push("Una seleccion depende de fallback en parte de las señales disponibles.");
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
