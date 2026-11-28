"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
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
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis
} from "recharts";
import { ArrowRight, ArrowUpRight, BarChart3, BrainCircuit, Database, LineChart as LineChartIcon, Play, Sparkles } from "lucide-react";
import { AUDIO_FOREIGNER_URL } from "@/lib/brand";
import {
  BBVA_CLUSTER_SEGMENTS,
  BBVA_FEATURE_IMPORTANCE,
  CLIVI_COHORT_DATA,
  CLIVI_REVENUE_FORECAST,
  WC2026_BENCHMARK_MODELS
} from "@/lib/portfolioData";
import { predictMatch, type MatchPrediction } from "@/lib/api";

type LabTab = "ml_wc2026" | "bbva_spark" | "clivi_bi" | "growth_ga4";

const SAMPLE_TEAMS = ["Argentina", "France", "Spain", "Brazil", "Mexico", "Germany", "England", "Colombia"];

const GROWTH_CHANNEL_DATA = [
  { canal: "Organico", sesiones: 4200, conversion: 4.8 },
  { canal: "Directo", sesiones: 3100, conversion: 6.2 },
  { canal: "Social / LinkedIn", sesiones: 2450, conversion: 5.4 },
  { canal: "Referido", sesiones: 1380, conversion: 7.1 }
];

export function InteractiveWorkLab() {
  const [activeTab, setActiveTab] = useState<LabTab>("ml_wc2026");
  const [cliviMode, setCliviMode] = useState<"cohorts" | "forecast">("forecast");
  const [selectedSegment, setSelectedSegment] = useState<string>("Todos");

  // Live WC2026 model demo state
  const [teamA, setTeamA] = useState("France");
  const [teamB, setTeamB] = useState("Mexico");
  const [liveResult, setLiveResult] = useState<MatchPrediction | null>(null);
  const [liveLoading, setLiveLoading] = useState(false);
  const [liveNote, setLiveNote] = useState<string | null>(null);

  async function runLivePrediction() {
    if (teamA === teamB) {
      setLiveNote("Selecciona dos selecciones distintas.");
      return;
    }
    setLiveLoading(true);
    setLiveNote(null);
    try {
      const result = await predictMatch({ team_a: teamA, team_b: teamB });
      setLiveResult(result);
    } catch {
      setLiveNote("API FastAPI en reposo o sin conexion en este entorno; puedes probar los modulos completos en /match-center.");
    } finally {
      setLiveLoading(false);
    }
  }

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
            Evidencia Explicita: Graficos & Modelos
          </span>
          <h2 className="mt-3 text-3xl font-black tracking-tight text-slate-900 md:text-5xl">
            Que he construido y como funcionan los modelos.
          </h2>
        </div>
        <p className="max-w-xl text-sm leading-7 text-slate-600">
          Explora de forma interactiva las arquitecturas, metricas reales de validacion y visualizaciones de los proyectos que he liderado y desplegado.
        </p>
      </div>

      <div className="mt-8 flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-slate-100/75 p-2">
        {(
          [
            ["ml_wc2026", "ML Predictivo (WC2026 En Vivo)", Sparkles],
            ["bbva_spark", "Big Data & K-Means / XGBoost (BBVA)", Database],
            ["clivi_bi", "BI, Cohortes & Forecasting (Clivi)", LineChartIcon],
            ["growth_ga4", "Analitica Digital GA4 + BigQuery", BarChart3]
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setActiveTab(id)}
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
        <div className="mt-6 grid gap-6 lg:grid-cols-[1.15fr_0.85fr]">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Validacion temporal leakage-free</p>
                <h3 className="mt-1 text-xl font-black text-slate-900">Benchmark real: Softmax v4 vs Baseline v3.1</h3>
                <p className="mt-1 text-xs text-slate-500">Datos auditados en docs/V4_MODEL_CARD.md (49,339 partidos historicos)</p>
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

          <div className="flex flex-col justify-between rounded-3xl border border-blue-200 bg-gradient-to-b from-blue-50/60 to-white p-6 shadow-sm">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-blue-700">Demo conectada a FastAPI</p>
              <h3 className="mt-1 text-xl font-black text-slate-900">Prueba el modelo v4.1 en vivo</h3>
              <p className="mt-1 text-sm text-slate-600">
                Ejecuta una prediccion real 1X2 (`v4_1_weighted_softmax_elo_form`) + goles esperados (`P3H`) contra la API en produccion.
              </p>

              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <span className="text-xs font-bold uppercase text-slate-500">Seleccion A</span>
                  <select
                    value={teamA}
                    onChange={(e) => setTeamA(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-semibold text-slate-900"
                  >
                    {SAMPLE_TEAMS.map((team) => (
                      <option key={team} value={team}>{team}</option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <span className="text-xs font-bold uppercase text-slate-500">Seleccion B</span>
                  <select
                    value={teamB}
                    onChange={(e) => setTeamB(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-semibold text-slate-900"
                  >
                    {SAMPLE_TEAMS.map((team) => (
                      <option key={team} value={team}>{team}</option>
                    ))}
                  </select>
                </label>
              </div>

              <button
                type="button"
                onClick={runLivePrediction}
                disabled={liveLoading}
                className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-60"
              >
                <Play className="h-4 w-4" />
                {liveLoading ? "Consultando modelo FastAPI..." : "Calcular probabilidades 1X2 + xG"}
              </button>

              {liveNote ? (
                <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs font-medium text-amber-900">
                  {liveNote}
                </p>
              ) : null}

              <div className="mt-5 space-y-3 rounded-2xl border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between text-xs font-bold uppercase text-slate-500">
                  <span>{teamA} vs {teamB}</span>
                  <span className="text-blue-600">{liveResult ? "Respuesta API real" : "Ejemplo de salida"}</span>
                </div>
                {[
                  {
                    label: `${teamA} gana`,
                    val: liveResult ? Math.round((liveResult.prob_team_a_win || 0) * 100) : 49,
                    color: "bg-blue-600"
                  },
                  {
                    label: "Empate",
                    val: liveResult ? Math.round((liveResult.prob_draw || 0) * 100) : 27,
                    color: "bg-emerald-500"
                  },
                  {
                    label: `${teamB} gana`,
                    val: liveResult ? Math.round((liveResult.prob_team_b_win || 0) * 100) : 24,
                    color: "bg-amber-500"
                  }
                ].map((bar) => (
                  <div key={bar.label}>
                    <div className="mb-1 flex justify-between text-xs font-bold text-slate-700">
                      <span>{bar.label}</span>
                      <span className="data-mono">{bar.val}%</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                      <div className={`h-full rounded-full ${bar.color}`} style={{ width: `${bar.val}%` }} />
                    </div>
                  </div>
                ))}
                {liveResult ? (
                  <div className="grid grid-cols-2 gap-2 pt-2 text-xs">
                    <div className="rounded-xl bg-slate-50 p-2.5">
                      <span className="text-slate-500">xG P3H {teamA}</span>
                      <p className="data-mono font-black text-slate-900">
                        {Number(liveResult.expected_goals_team_a ?? 0).toFixed(2)}
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-2.5">
                      <span className="text-slate-500">xG P3H {teamB}</span>
                      <p className="data-mono font-black text-slate-900">
                        {Number(liveResult.expected_goals_team_b ?? 0).toFixed(2)}
                      </p>
                    </div>
                  </div>
                ) : null}
              </div>
            </div>

            <div className="mt-5 grid grid-cols-2 gap-2.5">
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
                <h3 className="mt-1 text-xl font-black text-slate-900">Mapa de Segmentos TPV (+100M registros/dia)</h3>
              </div>
              <select
                value={selectedSegment}
                onChange={(e) => setSelectedSegment(e.target.value)}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-800"
                aria-label="Filtrar segmento TPV"
              >
                <option value="Todos">Todos los giros</option>
                {BBVA_CLUSTER_SEGMENTS.map((s) => (
                  <option key={s.segment} value={s.segment}>{s.segment}</option>
                ))}
              </select>
            </div>
            <p className="mt-3 text-xs text-slate-500">
              Representacion ilustrativa de la metodologia aplicada: indice de ticket promedio (X), score relativo de riesgo (Y) y volumen transaccional (tamano).
            </p>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 15, right: 20, bottom: 15, left: 0 }}>
                  <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                  <XAxis type="number" dataKey="ticketIdx" name="Indice Ticket" domain={[0, 100]} tick={{ fill: "#475569", fontSize: 12 }} />
                  <YAxis type="number" dataKey="riesgo" name="Indice Riesgo" domain={[0, 45]} tick={{ fill: "#475569", fontSize: 12 }} />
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
                  <p className="mt-0.5 text-slate-600">{item.cluster} · Volumen rel. {item.volumenM}M</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="border-b border-slate-100 pb-4">
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Feature Engineering & XGBoost</p>
              <h3 className="mt-1 text-xl font-black text-slate-900">Senales clave en modelos de riesgo y comportamiento</h3>
              <p className="mt-1 text-xs text-slate-500">
                Pipeline PySpark -&gt; EDA -&gt; Feature Engineering -&gt; Arboles de Decision & XGBoost bajo estandares bancarios.
              </p>
            </div>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={BBVA_FEATURE_IMPORTANCE} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                  <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                  <XAxis type="number" domain={[0, 100]} tick={{ fill: "#475569", fontSize: 12 }} />
                  <YAxis type="category" dataKey="feature" width={150} tick={{ fill: "#0f172a", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12 }} />
                  <Bar dataKey="importance" name="Peso de senal (indice)" fill="#0284c7" radius={[0, 8, 8, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-4 rounded-2xl border border-blue-100 bg-blue-50/70 p-4 text-xs leading-6 text-slate-700">
              <strong className="text-slate-900">Impacto comprobado:</strong> Validacion de calidad, consistencia y seguridad informatica diaria sobre +100M transacciones, logrando reconocimiento por excelencia y rol como evaluador tecnico de nuevos ingresos en Bluetab.
            </div>
          </div>
        </div>
      ) : null}

      {activeTab === "clivi_bi" ? (
        <div className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Clivi — Responsable de BI (BigQuery + Looker + Python)</p>
              <h3 className="mt-1 text-xl font-black text-slate-900">
                {cliviMode === "forecast"
                  ? "Modelo de Forecasting de Revenue vs Real (Indice Base 100)"
                  : "Retencion por Cohortes Mensuales (%)"}
              </h3>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setCliviMode("forecast")}
                className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                  cliviMode === "forecast" ? "bg-blue-600 text-white" : "border border-slate-200 bg-slate-50 text-slate-700"
                }`}
              >
                Revenue Forecasting
              </button>
              <button
                type="button"
                onClick={() => setCliviMode("cohorts")}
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
                    <Area type="monotone" dataKey="forecast" name="Proyeccion Forecasting" stroke="#2563eb" fill="#dbeafe" strokeWidth={2.5} />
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
                  Consultas estructuradas para revenue, churn, retencion por cohortes y desempeno operativo alimentando Looker.
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase text-emerald-600">Automatizacion Python + SQL</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">Auditorias de medicamentos dia 1</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">
                  Eliminacion total de errores manuales en cierres mensuales, garantizando entregables puntuales el primer dia de cada mes.
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase text-amber-700">Due Diligence Internacional</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">Validacion ante inversionistas</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">
                  Consolidacion y depuracion auditable de metricas financieras, comerciales y operativas clave.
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
                <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Audio Foreigner — Growth Analytics</p>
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
            <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Flujo de datos en produccion</p>
            <h3 className="text-xl font-black text-slate-900">Listo para entrenar Machine Learning</h3>
            {[
              ["01. Captura", "Google Analytics 4 (GA4) + Microsoft Clarity", "Eventos de sesion, retencion, mapas de calor y conversion."],
              ["02. Modelado SQL", "Google BigQuery", "Tablas de eventos normalizadas para modelos de propension y segmentacion."],
              ["03. Visualizacion & Deploy", "Looker Studio + Vercel + Cloudflare", "Monitoreo ejecutivo en tiempo real sobre audioforeigner.com."]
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
