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
  BarChart3,
  BookOpen,
  BrainCircuit,
  Database,
  LineChart as LineChartIcon,
  Play,
  Sparkles,
  Swords,
  Trophy
} from "lucide-react";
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

const TEAM_BASE_RATINGS: Record<string, { defense: number; elo: number; form: number }> = {
  Argentina: { defense: 86, elo: 94, form: 90 },
  France: { defense: 84, elo: 93, form: 86 },
  Spain: { defense: 85, elo: 92, form: 91 },
  Brazil: { defense: 80, elo: 88, form: 79 },
  Mexico: { defense: 74, elo: 77, form: 76 },
  Germany: { defense: 81, elo: 89, form: 84 },
  England: { defense: 83, elo: 90, form: 85 },
  Colombia: { defense: 79, elo: 84, form: 87 }
};

const GROWTH_CHANNEL_DATA = [
  { canal: "Orgánico", sesiones: 4200 },
  { canal: "Directo", sesiones: 3100 },
  { canal: "Social", sesiones: 2450 },
  { canal: "Referido", sesiones: 1380 }
];

const QUICK_WC_LINKS = [
  { label: "Dashboard", href: "/dashboard", icon: BarChart3 },
  { label: "Match Center", href: "/match-center", icon: Swords },
  { label: "Simulador 48", href: "/simulator", icon: Trophy },
  { label: "Whitepaper", href: "/methodology", icon: BookOpen }
] as const;

export function InteractiveWorkLab() {
  const { playTabSwitch, playSimulatePulse, playSimulateResolve } = useSfx();
  const [activeTab, setActiveTab] = useState<LabTab>("ml_wc2026");
  const [cliviMode, setCliviMode] = useState<"cohorts" | "forecast">("forecast");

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
      { y: 8, opacity: 0.45, scale: 0.985 },
      { y: 0, opacity: 1, scale: 1, duration: 0.48, stagger: 0.05, ease: "power3.out" }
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
      setLiveNote("API en reposo; vista calibrada local activa. Módulos completos en /match-center.");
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
    favoredSide === "teamA" ? `Favorito: ${teamA}` : favoredSide === "teamB" ? `Favorito: ${teamB}` : "Empate probable";

  const radarComparisonData = useMemo(() => {
    const baseA = TEAM_BASE_RATINGS[teamA] || { defense: 78, elo: 84, form: 82 };
    const baseB = TEAM_BASE_RATINGS[teamB] || { defense: 76, elo: 80, form: 78 };

    return [
      { metric: "Ataque xG", teamA: Math.min(98, Math.round(xgA * 38 + 20)), teamB: Math.min(98, Math.round(xgB * 38 + 20)) },
      { metric: "Prob. 1X2", teamA: Math.min(98, Math.max(15, probA + 18)), teamB: Math.min(98, Math.max(15, probB + 18)) },
      { metric: "Elo", teamA: baseA.elo, teamB: baseB.elo },
      { metric: "Forma", teamA: baseA.form, teamB: baseB.form },
      { metric: "Defensa", teamA: baseA.defense, teamB: baseB.defense }
    ];
  }, [teamA, teamB, xgA, xgB, probA, probB]);

  return (
    <section
      id="lab-modelos"
      className="flex h-full flex-col justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-[0_20px_50px_rgba(15,23,42,0.06)]"
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3.5">
          <div>
            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-700">
              <BrainCircuit className="h-3.5 w-3.5" />
              Data Science, BI &amp; ML Lab en Vivo
            </span>
            <h2 className="editorial-display mt-0.5 text-xl font-black text-slate-900">
              Modelos Predictivos, PySpark &amp; Data Art
            </h2>
          </div>
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
            WC2026 Abierto
          </span>
        </div>

        <div className="mt-3.5 grid grid-cols-2 gap-1.5 rounded-2xl border border-slate-200 bg-slate-100/80 p-1 sm:grid-cols-4">
          {(
            [
              ["ml_wc2026", "WC2026 Data Art", Sparkles],
              ["bbva_spark", "BBVA PySpark", Database],
              ["clivi_bi", "Clivi BI", LineChartIcon],
              ["growth_ga4", "GA4 BigQuery", BarChart3]
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                playTabSwitch();
                setActiveTab(id);
              }}
              className={`inline-flex items-center justify-center gap-1.5 rounded-xl px-2 py-2 text-[11px] font-bold transition ${
                activeTab === id
                  ? "bg-white text-blue-700 shadow-sm ring-1 ring-slate-200"
                  : "text-slate-600 hover:bg-white/70 hover:text-slate-900"
              }`}
            >
              <Icon className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{label}</span>
            </button>
          ))}
        </div>

        {/* TAB 1: WC2026 Data Art */}
        {activeTab === "ml_wc2026" ? (
          <div
            ref={dataArtCardRef}
            className={`mt-4 rounded-2xl border bg-gradient-to-b ${activeTheme.softBg} to-white p-4 transition-colors duration-500 ${activeTheme.border}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider" style={{ color: activeTheme.primary }}>
                FastAPI Softmax v4.1 · 59.99% Acc (49k+ partidos)
              </span>
              <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold transition-colors duration-500 ${activeTheme.badge}`}>
                {favoriteLabel}
              </span>
            </div>

            <div className="mt-3 grid grid-cols-[1fr_1fr_auto] items-end gap-2">
              <label className="block">
                <span className="text-[10px] font-bold uppercase text-slate-500">Selección A</span>
                <select
                  value={teamA}
                  onChange={(e) => {
                    playTabSwitch();
                    setTeamA(e.target.value);
                  }}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs font-bold text-slate-900"
                >
                  {SAMPLE_TEAMS.map((team) => (
                    <option key={team} value={team}>
                      {team}
                    </option>
                  ))}
                </select>
              </label>

              <label className="block">
                <span className="text-[10px] font-bold uppercase text-slate-500">Selección B</span>
                <select
                  value={teamB}
                  onChange={(e) => {
                    playTabSwitch();
                    setTeamB(e.target.value);
                  }}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs font-bold text-slate-900"
                >
                  {SAMPLE_TEAMS.map((team) => (
                    <option key={team} value={team}>
                      {team}
                    </option>
                  ))}
                </select>
              </label>

              <button
                type="button"
                onClick={runLivePrediction}
                disabled={liveLoading}
                style={{ backgroundColor: activeTheme.primary }}
                className="inline-flex h-[34px] items-center justify-center gap-1.5 rounded-xl px-3.5 text-xs font-bold text-white shadow-sm transition hover:brightness-110 disabled:opacity-60"
              >
                <Play className="h-3.5 w-3.5" />
                {liveLoading ? "..." : "Calcular 1X2"}
              </button>
            </div>

            {liveNote ? (
              <p className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-900">
                {liveNote}
              </p>
            ) : null}

            <div className="mt-3 grid gap-3 rounded-2xl border border-slate-200 bg-white/95 p-3.5 sm:grid-cols-[0.95fr_1.05fr] sm:items-center">
              <div className="data-art-animate space-y-2">
                <div className="flex items-center justify-between text-[10px] font-bold uppercase text-slate-500">
                  <span>
                    {teamA} vs {teamB}
                  </span>
                  <span style={{ color: activeTheme.primary }}>{liveResult ? "API FastAPI" : "Calibrado"}</span>
                </div>

                {[
                  { label: `${teamA}`, val: probA, color: teamAColor },
                  { label: "Empate", val: probDraw, color: "#10b981" },
                  { label: `${teamB}`, val: probB, color: teamBColor }
                ].map((bar) => (
                  <div key={bar.label}>
                    <div className="mb-0.5 flex justify-between text-[11px] font-bold text-slate-700">
                      <span>{bar.label}</span>
                      <span className="data-mono">{bar.val}%</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full transition-all duration-700 ease-out"
                        style={{ width: `${bar.val}%`, backgroundColor: bar.color }}
                      />
                    </div>
                  </div>
                ))}

                <div className="grid grid-cols-2 gap-1.5 pt-1 text-[11px]">
                  <div className="rounded-lg bg-slate-50 px-2 py-1.5">
                    <span className="text-[10px] text-slate-500">xG {teamA}</span>
                    <p className="data-mono font-black text-slate-900">{xgA.toFixed(2)}</p>
                  </div>
                  <div className="rounded-lg bg-slate-50 px-2 py-1.5">
                    <span className="text-[10px] text-slate-500">xG {teamB}</span>
                    <p className="data-mono font-black text-slate-900">{xgB.toFixed(2)}</p>
                  </div>
                </div>
              </div>

              <div className="data-art-animate h-44 w-full">
                <ResponsiveContainer width="100%" height="100%" key={simPulseKey}>
                  <RadarChart data={radarComparisonData} margin={{ top: 8, right: 16, bottom: 8, left: 16 }}>
                    <PolarGrid stroke="#e2e8f0" />
                    <PolarAngleAxis dataKey="metric" tick={{ fill: "#475569", fontSize: 10, fontWeight: 700 }} />
                    <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
                    <Radar name={teamA} dataKey="teamA" stroke={teamAColor} fill={teamAColor} fillOpacity={0.24} strokeWidth={2} animationDuration={600} />
                    <Radar name={teamB} dataKey="teamB" stroke={teamBColor} fill={teamBColor} fillOpacity={0.18} strokeWidth={2} animationDuration={600} />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 10, fontSize: 11 }} />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
              <span className="data-mono">
                Benchmark v4: Acc <strong>{WC2026_BENCHMARK_MODELS[0].accuracy}%</strong> · LogLoss{" "}
                <strong>{WC2026_BENCHMARK_MODELS[0].logLoss}</strong> · ECE <strong>{WC2026_BENCHMARK_MODELS[0].ece}</strong>
              </span>
            </div>
          </div>
        ) : null}

        {/* TAB 2: BBVA PySpark */}
        {activeTab === "bbva_spark" ? (
          <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50/50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-black text-slate-900">Bluetab / BBVA — 100M+ registros TPV diarios</p>
              <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-[10px] font-bold text-blue-800">
                PySpark · K-Means · XGBoost
              </span>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <div className="h-52 rounded-xl border border-slate-200 bg-white p-2">
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 10, right: 12, bottom: 8, left: -12 }}>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                    <XAxis type="number" dataKey="ticketIdx" name="Ticket" domain={[0, 100]} tick={{ fill: "#475569", fontSize: 10 }} />
                    <YAxis type="number" dataKey="riesgo" name="Riesgo" domain={[0, 40]} tick={{ fill: "#475569", fontSize: 10 }} />
                    <ZAxis type="number" dataKey="volumenM" range={[140, 580]} name="Volumen (M)" />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 10, fontSize: 11 }} />
                    <Scatter data={BBVA_CLUSTER_SEGMENTS} fill="#2563eb">
                      {BBVA_CLUSTER_SEGMENTS.map((entry, idx) => (
                        <Cell key={entry.segment} fill={["#2563eb", "#0ea5e9", "#10b981", "#f59e0b"][idx % 4]} />
                      ))}
                    </Scatter>
                  </ScatterChart>
                </ResponsiveContainer>
              </div>

              <div className="h-52 rounded-xl border border-slate-200 bg-white p-2">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={BBVA_FEATURE_IMPORTANCE} layout="vertical" margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fill: "#475569", fontSize: 10 }} />
                    <YAxis type="category" dataKey="feature" width={112} tick={{ fill: "#0f172a", fontSize: 10 }} />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 10, fontSize: 11 }} />
                    <Bar dataKey="importance" name="Peso señal" fill="#0284c7" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <p className="mt-2.5 text-xs text-slate-600">
              Pipelines ETL/ELT bancarios diarios, EDA y modelos de riesgo/segmentación con reconocimiento como Tech Reviewer.
            </p>
          </div>
        ) : null}

        {/* TAB 3: Clivi BI */}
        {activeTab === "clivi_bi" ? (
          <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50/50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-black text-slate-900">Clivi — BI, BigQuery, Looker &amp; Due Diligence</p>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    playTabSwitch();
                    setCliviMode("forecast");
                  }}
                  className={`rounded-lg px-2.5 py-1 text-[10px] font-bold ${
                    cliviMode === "forecast" ? "bg-blue-600 text-white" : "border border-slate-200 bg-white text-slate-700"
                  }`}
                >
                  Forecast
                </button>
                <button
                  type="button"
                  onClick={() => {
                    playTabSwitch();
                    setCliviMode("cohorts");
                  }}
                  className={`rounded-lg px-2.5 py-1 text-[10px] font-bold ${
                    cliviMode === "cohorts" ? "bg-blue-600 text-white" : "border border-slate-200 bg-white text-slate-700"
                  }`}
                >
                  Cohortes
                </button>
              </div>
            </div>

            <div className="mt-3 h-52 rounded-xl border border-slate-200 bg-white p-2">
              <ResponsiveContainer width="100%" height="100%">
                {cliviMode === "forecast" ? (
                  <AreaChart data={CLIVI_REVENUE_FORECAST} margin={{ top: 10, right: 16, left: -10, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                    <XAxis dataKey="periodo" tick={{ fill: "#475569", fontSize: 10 }} />
                    <YAxis tick={{ fill: "#475569", fontSize: 10 }} />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 10, fontSize: 11 }} />
                    <Area type="monotone" dataKey="forecast" name="Forecast" stroke="#2563eb" fill="#dbeafe" strokeWidth={2} />
                    <Line type="monotone" dataKey="real" name="Real" stroke="#059669" strokeWidth={2.5} dot={{ r: 3 }} />
                  </AreaChart>
                ) : (
                  <LineChart data={CLIVI_COHORT_DATA} margin={{ top: 10, right: 16, left: -10, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                    <XAxis dataKey="mes" tick={{ fill: "#475569", fontSize: 10 }} />
                    <YAxis domain={[50, 105]} tick={{ fill: "#475569", fontSize: 10 }} />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 10, fontSize: 11 }} />
                    <Line type="monotone" dataKey="cohorteQ3" name="Q3 (%)" stroke="#94a3b8" strokeWidth={2} />
                    <Line type="monotone" dataKey="cohorteQ4" name="Q4 (%)" stroke="#0284c7" strokeWidth={2} />
                    <Line type="monotone" dataKey="cohorteQ1" name="Q1 (%)" stroke="#059669" strokeWidth={2.5} />
                  </LineChart>
                )}
              </ResponsiveContainer>
            </div>
            <p className="mt-2.5 text-xs text-slate-600">
              Gobernanza en BigQuery y Looker (MRR, Churn, Cohortes) para Due Diligence internacional y auditorías Día 1 con 0% error.
            </p>
          </div>
        ) : null}

        {/* TAB 4: Audio Foreigner GA4 + BigQuery */}
        {activeTab === "growth_ga4" ? (
          <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50/50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-black text-slate-900">Audio Foreigner — GA4 + Microsoft Clarity → BigQuery</p>
              <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-bold text-emerald-800">
                Brand + Growth
              </span>
            </div>
            <div className="mt-3 h-52 rounded-xl border border-slate-200 bg-white p-2">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={GROWTH_CHANNEL_DATA} margin={{ top: 10, right: 12, left: -10, bottom: 5 }}>
                  <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                  <XAxis dataKey="canal" tick={{ fill: "#475569", fontSize: 10 }} />
                  <YAxis tick={{ fill: "#475569", fontSize: 10 }} />
                  <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 10, fontSize: 11 }} />
                  <Bar dataKey="sesiones" name="Sesiones" fill="#2563eb" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2.5 text-xs text-slate-600">
              Identidad visual, Motion + SFX y captura conductual en BigQuery/Looker Studio para optimizar conversión y alcance.
            </p>
          </div>
        ) : null}
      </div>

      {/* Compact WC2026 Live Modules Strip */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <span className="text-[11px] font-bold text-slate-500">Explorar plataforma WC2026:</span>
        <div className="flex flex-wrap gap-1.5">
          {QUICK_WC_LINKS.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-bold text-slate-800 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
              >
                <Icon className="h-3 w-3 text-blue-600" />
                {item.label}
                <ArrowRight className="h-2.5 w-2.5 text-slate-400" />
              </Link>
            );
          })}
        </div>
      </div>
    </section>
  );
}
