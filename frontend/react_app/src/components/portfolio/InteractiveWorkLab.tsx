"use client";

import Link from "next/link";
import { useMemo, useRef, useState } from "react";
import gsap from "gsap";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis
} from "recharts";
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  BrainCircuit,
  Database,
  LineChart as LineChartIcon,
  Play,
  Sparkles
} from "lucide-react";
import { AUDIO_FOREIGNER_URL } from "@/lib/brand";
import {
  BBVA_CLUSTER_SEGMENTS,
  BBVA_FEATURE_IMPORTANCE,
  CLIVI_COHORT_DATA,
  CLIVI_REVENUE_FORECAST,
  WC2026_BENCHMARK_MODELS
} from "@/lib/portfolioData";
import { predictMatch, type MatchPrediction } from "@/lib/api";
import { useSfx } from "@/lib/sfx";

type LabTab = "ml_wc2026" | "bbva_spark" | "clivi_bi" | "growth_ga4";

const SAMPLE_TEAMS = ["Argentina", "France", "Spain", "Brazil", "Mexico", "Germany", "England", "Colombia"];

const TEAM_THEMES: Record<string, { primary: string; softBg: string; border: string; badge: string }> = {
  Argentina: { primary: "#0284c7", softBg: "from-sky-50/85", border: "border-sky-300", badge: "bg-sky-100 text-sky-800" },
  France: { primary: "#1d4ed8", softBg: "from-blue-50/85", border: "border-blue-300", badge: "bg-blue-100 text-blue-800" },
  Spain: { primary: "#dc2626", softBg: "from-rose-50/80", border: "border-rose-300", badge: "bg-rose-100 text-rose-800" },
  Brazil: { primary: "#ca8a04", softBg: "from-amber-50/85", border: "border-amber-300", badge: "bg-amber-100 text-amber-800" },
  Mexico: { primary: "#059669", softBg: "from-emerald-50/85", border: "border-emerald-300", badge: "bg-emerald-100 text-emerald-800" },
  Germany: { primary: "#0f172a", softBg: "from-slate-100/85", border: "border-slate-300", badge: "bg-slate-200 text-slate-900" },
  England: { primary: "#2563eb", softBg: "from-indigo-50/80", border: "border-indigo-300", badge: "bg-indigo-100 text-indigo-800" },
  Colombia: { primary: "#d97706", softBg: "from-yellow-50/85", border: "border-yellow-300", badge: "bg-yellow-100 text-yellow-900" }
};

const TEAM_BASE_RATINGS: Record<string, { attack: number; defense: number; elo: number; form: number }> = {
  Argentina: { attack: 88, defense: 86, elo: 94, form: 90 },
  France: { attack: 90, defense: 84, elo: 93, form: 86 },
  Spain: { attack: 87, defense: 85, elo: 92, form: 91 },
  Brazil: { attack: 85, defense: 80, elo: 88, form: 79 },
  Mexico: { attack: 73, defense: 74, elo: 77, form: 76 },
  Germany: { attack: 86, defense: 81, elo: 89, form: 84 },
  England: { attack: 85, defense: 83, elo: 90, form: 85 },
  Colombia: { attack: 82, defense: 79, elo: 84, form: 87 }
};

const GROWTH_CHANNEL_DATA = [
  { canal: "Orgánico", sesiones: 4200, conversion: 4.8 },
  { canal: "Directo", sesiones: 3100, conversion: 6.2 },
  { canal: "Social / LinkedIn", sesiones: 2450, conversion: 5.4 },
  { canal: "Referido", sesiones: 1380, conversion: 7.1 }
];

export function InteractiveWorkLab() {
  const { playTabSwitch, playSimulatePulse, playSimulateResolve } = useSfx();
  const [activeTab, setActiveTab] = useState<LabTab>("ml_wc2026");
  const [cliviMode, setCliviMode] = useState<"cohorts" | "forecast">("forecast");
  const [selectedSegment, setSelectedSegment] = useState<string>("Todos");

  // Live WC2026 model demo state
  const [teamA, setTeamA] = useState("France");
  const [teamB, setTeamB] = useState("Mexico");
  const [liveResult, setLiveResult] = useState<MatchPrediction | null>(null);
  const [liveLoading, setLiveLoading] = useState(false);
  const [liveNote, setLiveNote] = useState<string | null>(null);
  const [simPulseKey, setSimPulseKey] = useState(0);
  const dataArtCardRef = useRef<HTMLDivElement | null>(null);

  function animateDataArtCard() {
    setSimPulseKey((prev) => prev + 1);
    if (!dataArtCardRef.current) return;
    gsap.fromTo(
      dataArtCardRef.current.querySelectorAll(".data-art-animate"),
      { y: 10, opacity: 0.45, scale: 0.98 },
      { y: 0, opacity: 1, scale: 1, duration: 0.52, stagger: 0.06, ease: "power3.out" }
    );
  }

  async function runLivePrediction() {
    if (teamA === teamB) {
      setLiveNote("Selecciona dos selecciones distintas.");
      return;
    }
    playSimulatePulse();
    setLiveLoading(true);
    setLiveNote(null);
    try {
      const result = await predictMatch({ team_a: teamA, team_b: teamB });
      setLiveResult(result);
      const pA = result.prob_team_a_win || 0;
      const pD = result.prob_draw || 0;
      const pB = result.prob_team_b_win || 0;
      const fav = pA >= pB && pA >= pD ? "teamA" : pB >= pA && pB >= pD ? "teamB" : "draw";
      playSimulateResolve(fav);
      animateDataArtCard();
    } catch {
      setLiveNote(
        "API FastAPI en reposo o sin conexión en este entorno; se muestra vista previa calibrada y puedes probar los módulos completos en /match-center."
      );
      playSimulateResolve("teamA");
      animateDataArtCard();
    } finally {
      setLiveLoading(false);
    }
  }

  const probA = liveResult ? Math.round((liveResult.prob_team_a_win || 0) * 100) : 49;
  const probDraw = liveResult ? Math.round((liveResult.prob_draw || 0) * 100) : 27;
  const probB = liveResult ? Math.round((liveResult.prob_team_b_win || 0) * 100) : 24;

  const xgA = liveResult ? Number(liveResult.expected_goals_team_a ?? 1.68) : 1.68;
  const xgB = liveResult ? Number(liveResult.expected_goals_team_b ?? 0.96) : 0.96;

  const favoredSide: "teamA" | "draw" | "teamB" =
    probA >= probB && probA >= probDraw ? "teamA" : probB >= probA && probB >= probDraw ? "teamB" : "draw";

  const activeTheme =
    favoredSide === "teamA"
      ? TEAM_THEMES[teamA] || TEAM_THEMES.France
      : favoredSide === "teamB"
        ? TEAM_THEMES[teamB] || TEAM_THEMES.Mexico
        : { primary: "#059669", softBg: "from-emerald-50/85", border: "border-emerald-300", badge: "bg-emerald-100 text-emerald-800" };

  const teamAColor = (TEAM_THEMES[teamA] || TEAM_THEMES.France).primary;
  const teamBColor =
    (TEAM_THEMES[teamB] || TEAM_THEMES.Mexico).primary === teamAColor
      ? "#d97706"
      : (TEAM_THEMES[teamB] || TEAM_THEMES.Mexico).primary;

  const favoriteLabel =
    favoredSide === "teamA" ? `Favorito: ${teamA}` : favoredSide === "teamB" ? `Favorito: ${teamB}` : "Tendencia: Empate";

  const radarComparisonData = useMemo(() => {
    const baseA = TEAM_BASE_RATINGS[teamA] || { attack: 80, defense: 78, elo: 84, form: 82 };
    const baseB = TEAM_BASE_RATINGS[teamB] || { attack: 78, defense: 76, elo: 80, form: 78 };

    return [
      { metric: "Ataque xG", teamA: Math.min(98, Math.round(xgA * 38 + 20)), teamB: Math.min(98, Math.round(xgB * 38 + 20)) },
      { metric: "Prob. 1X2", teamA: Math.min(98, Math.max(15, probA + 18)), teamB: Math.min(98, Math.max(15, probB + 18)) },
      { metric: "Elo Dinámico", teamA: baseA.elo, teamB: baseB.elo },
      { metric: "Forma", teamA: baseA.form, teamB: baseB.form },
      { metric: "Solidez Def.", teamA: baseA.defense, teamB: baseB.defense }
    ];
  }, [teamA, teamB, xgA, xgB, probA, probB]);

  const filteredClusters = useMemo(
    () =>
      selectedSegment === "Todos"
        ? BBVA_CLUSTER_SEGMENTS
        : BBVA_CLUSTER_SEGMENTS.filter((item) => item.segment === selectedSegment),
    [selectedSegment]
  );

  return (
    <section id="lab-modelos" className="mx-auto max-w-7xl px-5 py-16">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-blue-700">
            <BrainCircuit className="h-3.5 w-3.5" />
            Evidencia Explícita: Gráficos, Modelos & Data Art
          </span>
          <h2 className="editorial-display mt-3 text-3xl font-black tracking-tight text-slate-900 md:text-5xl">
            Qué he construido y cómo funcionan los modelos.
          </h2>
        </div>
        <p className="max-w-xl text-sm leading-7 text-slate-600">
          Explora de forma interactiva las arquitecturas, métricas reales de validación y visualizaciones de los proyectos que he liderado y desplegado.
        </p>
      </div>

      <div className="mt-8 flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-slate-100/75 p-2">
        {(
          [
            ["ml_wc2026", "ML Predictivo & Data Art (WC2026)", Sparkles],
            ["bbva_spark", "Big Data & K-Means / XGBoost (BBVA)", Database],
            ["clivi_bi", "BI, Cohortes & Forecasting (Clivi)", LineChartIcon],
            ["growth_ga4", "Analítica Digital GA4 + BigQuery", BarChart3]
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => {
              playTabSwitch();
              setActiveTab(id);
            }}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-bold transition ${
              activeTab === id
                ? "bg-white text-blue-700 shadow-sm ring-1 ring-slate-200"
                : "text-slate-600 hover:bg-white/70 hover:text-slate-900"
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {activeTab === "ml_wc2026" ? (
        <div className="mt-6 grid gap-6 lg:grid-cols-[1.08fr_0.92fr]">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Validación temporal leakage-free</p>
                <h3 className="mt-1 text-xl font-black text-slate-900">Benchmark real: Softmax v4 vs Baseline v3.1</h3>
                <p className="mt-1 text-xs text-slate-500">Datos auditados en docs/V4_MODEL_CARD.md (49,339 partidos históricos)</p>
              </div>
              <Link
                href="/methodology"
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
              >
                Ver Whitepaper
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="mt-5 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={[...WC2026_BENCHMARK_MODELS]} margin={{ top: 10, right: 16, left: 0, bottom: 10 }}>
                  <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                  <XAxis dataKey="model" tick={{ fill: "#475569", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#475569", fontSize: 12 }} />
                  <Tooltip
                    contentStyle={{
                      background: "#ffffff",
                      border: "1px solid #cbd5e1",
                      borderRadius: 12,
                      color: "#0f172a"
                    }}
                  />
                  <Legend />
                  <Bar dataKey="accuracy" name="Accuracy (%)" fill="#2563eb" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="mt-4 overflow-x-auto rounded-2xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 font-bold uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2.5">Modelo</th>
                    <th className="px-3 py-2.5">Muestra</th>
                    <th className="px-3 py-2.5">Acc</th>
                    <th className="px-3 py-2.5">Log Loss</th>
                    <th className="px-3 py-2.5">Brier</th>
                    <th className="px-3 py-2.5">ECE</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {WC2026_BENCHMARK_MODELS.map((row) => (
                    <tr key={row.model} className="hover:bg-slate-50/70">
                      <td className="px-3 py-2.5 font-bold text-slate-900">{row.model}</td>
                      <td className="px-3 py-2.5 data-mono">{row.matches}</td>
                      <td className="px-3 py-2.5 data-mono font-bold text-blue-700">{row.accuracy.toFixed(2)}%</td>
                      <td className="px-3 py-2.5 data-mono">{row.logLoss.toFixed(4)}</td>
                      <td className="px-3 py-2.5 data-mono">{row.brier.toFixed(4)}</td>
                      <td className="px-3 py-2.5 data-mono">{row.ece.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* WC2026 Data Art Piece */}
          <div
            ref={dataArtCardRef}
            className={`flex flex-col justify-between rounded-3xl border bg-gradient-to-b ${activeTheme.softBg} to-white p-6 shadow-sm transition-colors duration-500 ${activeTheme.border}`}
          >
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-bold uppercase tracking-wider" style={{ color: activeTheme.primary }}>
                  Data Art · Demo conectada a FastAPI
                </p>
                <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold transition-colors duration-500 ${activeTheme.badge}`}>
                  {favoriteLabel}
                </span>
              </div>

              <h3 className="mt-1 text-xl font-black text-slate-900">Simulador WC2026 v4.1 en vivo</h3>
              <p className="mt-1 text-sm text-slate-600">
                Ejecuta inferencia real 1X2 (`v4_1_weighted_softmax_elo_form`) + goles esperados (`P3H`) con radar táctico y transición cromática dinámica.
              </p>

              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <span className="text-xs font-bold uppercase text-slate-500">Selección A</span>
                  <select
                    value={teamA}
                    onChange={(e) => {
                      playTabSwitch();
                      setTeamA(e.target.value);
                    }}
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-semibold text-slate-900"
                  >
                    {SAMPLE_TEAMS.map((team) => (
                      <option key={team} value={team}>
                        {team}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <span className="text-xs font-bold uppercase text-slate-500">Selección B</span>
                  <select
                    value={teamB}
                    onChange={(e) => {
                      playTabSwitch();
                      setTeamB(e.target.value);
                    }}
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-semibold text-slate-900"
                  >
                    {SAMPLE_TEAMS.map((team) => (
                      <option key={team} value={team}>
                        {team}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <button
                type="button"
                onClick={runLivePrediction}
                disabled={liveLoading}
                style={{ backgroundColor: activeTheme.primary }}
                className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-bold text-white shadow-sm transition-all duration-300 hover:brightness-110 disabled:opacity-60"
              >
                <Play className="h-4 w-4" />
                {liveLoading ? "Consultando modelo FastAPI..." : "Calcular probabilidades 1X2 + xG"}
              </button>

              {liveNote ? (
                <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs font-medium text-amber-900">
                  {liveNote}
                </p>
              ) : null}

              <div className="mt-4 rounded-2xl border border-slate-200 bg-white/95 p-4 shadow-sm">
                <div className="flex items-center justify-between text-xs font-bold uppercase text-slate-500">
                  <span>
                    {teamA} vs {teamB}
                  </span>
                  <span style={{ color: activeTheme.primary }}>
                    {liveResult ? "Respuesta API real (FastAPI)" : "Vista previa calibrada"}
                  </span>
                </div>

                {/* Probability bars */}
                <div className="data-art-animate mt-3 space-y-2.5">
                  {[
                    { label: `${teamA} gana`, val: probA, color: teamAColor },
                    { label: "Empate", val: probDraw, color: "#10b981" },
                    { label: `${teamB} gana`, val: probB, color: teamBColor }
                  ].map((bar) => (
                    <div key={bar.label}>
                      <div className="mb-1 flex justify-between text-xs font-bold text-slate-700">
                        <span>{bar.label}</span>
                        <span className="data-mono">{bar.val}%</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full transition-all duration-700 ease-out"
                          style={{ width: `${bar.val}%`, backgroundColor: bar.color }}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                {/* xG P3H telemetry */}
                <div className="data-art-animate mt-3 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <span className="text-slate-500">xG P3H {teamA}</span>
                    <p className="data-mono text-base font-black text-slate-900">{xgA.toFixed(2)}</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <span className="text-slate-500">xG P3H {teamB}</span>
                    <p className="data-mono text-base font-black text-slate-900">{xgB.toFixed(2)}</p>
                  </div>
                </div>

                {/* Animated Data Art Radar Chart */}
                <div className="data-art-animate mt-3 border-t border-slate-100 pt-3">
                  <div className="flex items-center justify-between text-[11px] font-bold uppercase text-slate-500">
                    <span>Radar Comparativo Data Art</span>
                    <div className="flex items-center gap-3">
                      <span className="inline-flex items-center gap-1" style={{ color: teamAColor }}>
                        <span className="h-2 w-2 rounded-full" style={{ backgroundColor: teamAColor }} />
                        {teamA}
                      </span>
                      <span className="inline-flex items-center gap-1" style={{ color: teamBColor }}>
                        <span className="h-2 w-2 rounded-full" style={{ backgroundColor: teamBColor }} />
                        {teamB}
                      </span>
                    </div>
                  </div>
                  <div className="mt-1 h-48 w-full">
                    <ResponsiveContainer width="100%" height="100%" key={simPulseKey}>
                      <RadarChart data={radarComparisonData} margin={{ top: 10, right: 24, bottom: 10, left: 24 }}>
                        <PolarGrid stroke="#e2e8f0" />
                        <PolarAngleAxis dataKey="metric" tick={{ fill: "#475569", fontSize: 10, fontWeight: 700 }} />
                        <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
                        <Radar
                          name={teamA}
                          dataKey="teamA"
                          stroke={teamAColor}
                          fill={teamAColor}
                          fillOpacity={0.24}
                          strokeWidth={2}
                          animationDuration={650}
                        />
                        <Radar
                          name={teamB}
                          dataKey="teamB"
                          stroke={teamBColor}
                          fill={teamBColor}
                          fillOpacity={0.18}
                          strokeWidth={2}
                          animationDuration={650}
                        />
                        <Tooltip
                          contentStyle={{
                            background: "#ffffff",
                            border: "1px solid #cbd5e1",
                            borderRadius: 12,
                            fontSize: 12
                          }}
                        />
                      </RadarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2.5">
              <Link
                href="/match-center"
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-bold text-slate-900 transition hover:border-blue-300 hover:text-blue-700"
              >
                Abrir Match Center
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <Link
                href="/simulator"
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-bold text-slate-900 transition hover:border-blue-300 hover:text-blue-700"
              >
                Simulador 48 Equipos
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        </div>
      ) : null}

      {activeTab === "bbva_spark" ? (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Bluetab / BBVA — PySpark + K-Means</p>
                <h3 className="mt-1 text-xl font-black text-slate-900">Mapa de Segmentos TPV (+100M registros/día)</h3>
              </div>
              <select
                value={selectedSegment}
                onChange={(e) => {
                  playTabSwitch();
                  setSelectedSegment(e.target.value);
                }}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-800"
                aria-label="Filtrar segmento TPV"
              >
                <option value="Todos">Todos los giros</option>
                {BBVA_CLUSTER_SEGMENTS.map((s) => (
                  <option key={s.segment} value={s.segment}>
                    {s.segment}
                  </option>
                ))}
              </select>
            </div>
            <p className="mt-3 text-xs text-slate-500">
              Representación ilustrativa de la metodología aplicada: índice de ticket promedio (X), score relativo de riesgo (Y) y volumen transaccional (tamaño).
            </p>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 15, right: 20, bottom: 15, left: 0 }}>
                  <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                  <XAxis type="number" dataKey="ticketIdx" name="Índice Ticket" domain={[0, 100]} tick={{ fill: "#475569", fontSize: 12 }} />
                  <YAxis type="number" dataKey="riesgo" name="Índice Riesgo" domain={[0, 45]} tick={{ fill: "#475569", fontSize: 12 }} />
                  <ZAxis type="number" dataKey="volumenM" range={[220, 950]} name="Volumen (M)" />
                  <Tooltip
                    cursor={{ strokeDasharray: "3 3" }}
                    contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12 }}
                  />
                  <Scatter data={filteredClusters} fill="#2563eb">
                    {filteredClusters.map((entry, idx) => (
                      <Cell key={entry.segment} fill={["#2563eb", "#0ea5e9", "#10b981", "#f59e0b"][idx % 4]} />
                    ))}
                  </Scatter>
                </ScatterChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {filteredClusters.map((item) => (
                <div key={item.segment} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                  <p className="font-black text-slate-900">{item.segment}</p>
                  <p className="mt-0.5 text-slate-600">
                    {item.cluster} · Volumen rel. <span className="data-mono">{item.volumenM}M</span>
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="border-b border-slate-100 pb-4">
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Feature Engineering & XGBoost</p>
              <h3 className="mt-1 text-xl font-black text-slate-900">Señales clave en modelos de riesgo y comportamiento</h3>
              <p className="mt-1 text-xs text-slate-500">
                Pipeline PySpark → EDA → Feature Engineering → Árboles de Decisión & XGBoost bajo estándares bancarios.
              </p>
            </div>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={BBVA_FEATURE_IMPORTANCE} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                  <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                  <XAxis type="number" domain={[0, 100]} tick={{ fill: "#475569", fontSize: 12 }} />
                  <YAxis type="category" dataKey="feature" width={155} tick={{ fill: "#0f172a", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12 }} />
                  <Bar dataKey="importance" name="Peso de señal (índice)" fill="#0284c7" radius={[0, 8, 8, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-4 rounded-2xl border border-blue-100 bg-blue-50/70 p-4 text-xs leading-6 text-slate-700">
              <strong className="text-slate-900">Impacto comprobado:</strong> Validación de calidad, consistencia y seguridad informática diaria sobre +100M transacciones, logrando reconocimiento por excelencia y rol como evaluador técnico de nuevos ingresos en Bluetab.
            </div>
          </div>
        </div>
      ) : null}

      {activeTab === "clivi_bi" ? (
        <div className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">
                Clivi — Responsable de BI & Data Storytelling (BigQuery + Looker + Python)
              </p>
              <h3 className="mt-1 text-xl font-black text-slate-900">
                {cliviMode === "forecast"
                  ? "Modelo de Forecasting de Revenue vs Real (Índice Base 100)"
                  : "Retención por Cohortes Mensuales (%)"}
              </h3>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  playTabSwitch();
                  setCliviMode("forecast");
                }}
                className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                  cliviMode === "forecast" ? "bg-blue-600 text-white" : "border border-slate-200 bg-slate-50 text-slate-700"
                }`}
              >
                Revenue Forecasting
              </button>
              <button
                type="button"
                onClick={() => {
                  playTabSwitch();
                  setCliviMode("cohorts");
                }}
                className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                  cliviMode === "cohorts" ? "bg-blue-600 text-white" : "border border-slate-200 bg-slate-50 text-slate-700"
                }`}
              >
                Cohortes & Churn
              </button>
            </div>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-[1.25fr_0.75fr]">
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                {cliviMode === "forecast" ? (
                  <AreaChart data={CLIVI_REVENUE_FORECAST} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                    <XAxis dataKey="periodo" tick={{ fill: "#475569", fontSize: 12 }} />
                    <YAxis tick={{ fill: "#475569", fontSize: 12 }} />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12 }} />
                    <Legend />
                    <Area type="monotone" dataKey="forecast" name="Proyección Forecasting" stroke="#2563eb" fill="#dbeafe" strokeWidth={2.5} />
                    <Line type="monotone" dataKey="real" name="Revenue Observado" stroke="#059669" strokeWidth={3} dot={{ r: 4 }} />
                  </AreaChart>
                ) : (
                  <LineChart data={CLIVI_COHORT_DATA} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                    <XAxis dataKey="mes" tick={{ fill: "#475569", fontSize: 12 }} />
                    <YAxis domain={[50, 105]} tick={{ fill: "#475569", fontSize: 12 }} />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12 }} />
                    <Legend />
                    <Line type="monotone" dataKey="cohorteQ3" name="Cohorte Q3 (%)" stroke="#94a3b8" strokeWidth={2.5} />
                    <Line type="monotone" dataKey="cohorteQ4" name="Cohorte Q4 (%)" stroke="#0284c7" strokeWidth={2.5} />
                    <Line type="monotone" dataKey="cohorteQ1" name="Cohorte Q1 (%)" stroke="#059669" strokeWidth={3} />
                  </LineChart>
                )}
              </ResponsiveContainer>
            </div>

            <div className="space-y-3">
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase text-blue-600">Gobernanza SQL en BigQuery</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">Monitoreo diario de KPIs</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">
                  Consultas estructuradas para MRR, revenue, churn, retención por cohortes y desempeño operativo alimentando Looker.
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase text-emerald-600">Automatización Python + SQL</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">Auditorías de medicamentos Día 1</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">
                  Reducción del error operativo a 0% en cierres mensuales, asegurando entregables puntuales el primer día de cada mes.
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase text-amber-700">Due Diligence Internacional</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">Validación ante inversionistas</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">
                  Consolidación y depuración auditable de métricas financieras, comerciales y operativas clave.
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {activeTab === "growth_ga4" ? (
        <div className="mt-6 grid gap-6 lg:grid-cols-[1.15fr_0.85fr]">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-blue-600">
                  Audio Foreigner — Brand Identity, Motion & Growth Analytics
                </p>
                <h3 className="mt-1 text-xl font-black text-slate-900">Esquema de eventos GA4 + Clarity hacia BigQuery</h3>
              </div>
              <a
                href={AUDIO_FOREIGNER_URL}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
              >
                audioforeigner.com
                <ArrowUpRight className="h-3.5 w-3.5" />
              </a>
            </div>
            <div className="mt-5 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={GROWTH_CHANNEL_DATA} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                  <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                  <XAxis dataKey="canal" tick={{ fill: "#475569", fontSize: 12 }} />
                  <YAxis tick={{ fill: "#475569", fontSize: 12 }} />
                  <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12 }} />
                  <Bar dataKey="sesiones" name="Sesiones (muestra arquitectura)" fill="#2563eb" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="space-y-3 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Flujo creativo & datos en producción</p>
            <h3 className="text-xl font-black text-slate-900">Identidad visual lista para Machine Learning</h3>
            {[
              [
                "01. Identidad & Motion + SFX",
                "Ecosistema Visual de Marca",
                "Dirección de arte, cartelería tipográfica y piezas audiovisuales con diseño sonoro para eventos y campañas."
              ],
              [
                "02. Captura & Modelado SQL",
                "GA4 + Microsoft Clarity + BigQuery",
                "Eventos de sesión, retención, mapas de calor y tablas normalizadas para modelos de propensión y segmentación."
              ],
              [
                "03. Visualización & Deploy",
                "Looker Studio + Vercel + Cloudflare",
                "Monitoreo ejecutivo de tráfico, atribución y conversión en tiempo real sobre audioforeigner.com."
              ]
            ].map(([step, title, desc]) => (
              <div key={step} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <span className="text-[11px] font-black uppercase text-blue-600">{step}</span>
                <p className="mt-1 text-sm font-bold text-slate-900">{title}</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
