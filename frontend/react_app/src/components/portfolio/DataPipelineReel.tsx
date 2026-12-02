"use client";

import { useEffect, useRef, useState } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Player, type PlayerRef } from "@remotion/player";
import { Film, Pause, Play } from "lucide-react";
import { useSfx } from "@/lib/sfx";

export const PIPELINE_CHAPTERS = [
  { label: "01. Ingesta Big Data", frame: 0, tag: "PySpark + BigQuery" },
  { label: "02. Feature Eng. & ML", frame: 95, tag: "K-Means + XGBoost + Softmax" },
  { label: "03. Validación & BI", frame: 185, tag: "Backtesting + Looker" },
  { label: "04. Producción Cloud", frame: 275, tag: "FastAPI + Next.js + R2" }
] as const;

export function CareerPipelineComposition() {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const stage = frame < 90 ? 0 : frame < 180 ? 1 : frame < 270 ? 2 : 3;
  const stageLocalFrame = frame % 90;
  const enter = spring({ frame: stageLocalFrame, fps, config: { damping: 16, stiffness: 120 } });
  const slideY = interpolate(enter, [0, 1], [28, 0]);
  const opacity = interpolate(enter, [0, 1], [0, 1]);
  const progressPct = interpolate(frame, [0, 359], [0, 100]);

  const stages = [
    {
      kicker: "FASE 01 · DATA ENGINEERING & GOBERNANZA",
      title: "+100M Registros Transaccionales Diarios",
      subtitle: "Limpieza, calidad bancaria y tablas maestras en PySpark, Google BigQuery y SQL.",
      cards: [
        { label: "BBVA / Bluetab", metric: "100M+ TPV/día", desc: "Pipelines ETL/ELT en PySpark" },
        { label: "Clivi BI", metric: "BigQuery SQL", desc: "Gobernanza comercial y financiera" },
        { label: "Auditorías", metric: "Entrega Día 1", desc: "Automatización mensual Python + SQL" }
      ],
      accent: "#2563eb"
    },
    {
      kicker: "FASE 02 · MACHINE LEARNING & MODELADO",
      title: "Modelos Predictivos & Segmentación",
      subtitle: "Feature engineering orientado a riesgo, churn, forecasting y probabilidades deportivas.",
      cards: [
        { label: "Clustering & Riesgo", metric: "K-Means + XGBoost", desc: "Retail, e-commerce y PyMEs" },
        { label: "WC2026 1X2", metric: "Softmax v4.1", desc: "Elo dinámico as-of y forma reciente" },
        { label: "Marcadores", metric: "Poisson P3H", desc: "Lambdas estabilizadas y Monte Carlo" }
      ],
      accent: "#0284c7"
    },
    {
      kicker: "FASE 03 · VALIDACIÓN TEMPORAL & BUSINESS INTELLIGENCE",
      title: "Métricas Auditables y Dashboards Ejecutivos",
      subtitle: "Sin fuga temporal: backtesting histórico riguroso y lectura ejecutiva en Looker.",
      cards: [
        { label: "Backtesting v4", metric: "49,339 partidos", desc: "Test Acc 59.99% · Log Loss 0.8747" },
        { label: "Calibración", metric: "ECE 0.0243", desc: "Brier Score 0.5146 leakage-free" },
        { label: "Executive BI", metric: "Looker + Cohortes", desc: "MRR, Churn y Due Diligence" }
      ],
      accent: "#059669"
    },
    {
      kicker: "FASE 04 · PRODUCTO END-TO-END & MOTION EN PRODUCCIÓN",
      title: "De Datos Crudos a APIs, Three.js y Motion Design",
      subtitle: "Arquitectura cloud automatizada con GitHub Actions, Cloudflare R2, Render y Next.js.",
      cards: [
        { label: "Serving API", metric: "FastAPI + R2", desc: "Artefactos .json.gz de baja latencia" },
        { label: "Frontend & 3D", metric: "Next.js + Three.js", desc: "Visualizaciones Data Art & Remotion" },
        { label: "Brand & Growth", metric: "Motion + GA4", desc: "Identidad y analítica en audioforeigner.com" }
      ],
      accent: "#2563eb"
    }
  ];

  const current = stages[stage];

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#ffffff",
        fontFamily: "Inter, system-ui, sans-serif",
        padding: "56px 64px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        backgroundImage:
          "linear-gradient(rgba(15,23,42,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(15,23,42,0.03) 1px, transparent 1px)",
        backgroundSize: "48px 48px"
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <div
            style={{
              width: 44,
              height: 44,
              borderRadius: 12,
              backgroundColor: current.accent,
              color: "#ffffff",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontWeight: 900,
              fontSize: 18
            }}
          >
            HC
          </div>
          <div>
            <div style={{ fontSize: 14, fontWeight: 800, color: "#0f172a" }}>HAROLD CASTRO CHÁVEZ</div>
            <div style={{ fontSize: 13, fontWeight: 600, color: "#64748b" }}>
              Data Analyst · Associate Data Scientist · Motion & 3D Designer
            </div>
          </div>
        </div>
        <div
          style={{
            padding: "8px 16px",
            borderRadius: 999,
            border: "1px solid #cbd5e1",
            backgroundColor: "#f8fafc",
            fontSize: 13,
            fontWeight: 700,
            color: current.accent
          }}
        >
          harold.draftanalytica.com
        </div>
      </div>

      <div style={{ transform: `translateY(${slideY}px)`, opacity }}>
        <div style={{ fontSize: 15, fontWeight: 800, letterSpacing: "0.08em", color: current.accent }}>{current.kicker}</div>
        <div style={{ marginTop: 12, fontSize: 48, fontWeight: 900, lineHeight: 1.08, color: "#0f172a" }}>{current.title}</div>
        <div style={{ marginTop: 14, fontSize: 22, lineHeight: 1.4, color: "#475569", maxWidth: 960 }}>{current.subtitle}</div>

        <div style={{ marginTop: 34, display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 20 }}>
          {current.cards.map((card, index) => {
            const cardSpring = spring({
              frame: Math.max(0, stageLocalFrame - index * 6),
              fps,
              config: { damping: 15, stiffness: 130 }
            });
            return (
              <div
                key={card.label}
                style={{
                  borderRadius: 20,
                  border: "1px solid #e2e8f0",
                  backgroundColor: "#f8fafc",
                  padding: "24px",
                  transform: `translateY(${interpolate(cardSpring, [0, 1], [18, 0])}px)`,
                  opacity: interpolate(cardSpring, [0, 1], [0, 1])
                }}
              >
                <div style={{ fontSize: 13, fontWeight: 800, textTransform: "uppercase", color: "#64748b" }}>{card.label}</div>
                <div style={{ marginTop: 10, fontSize: 28, fontWeight: 900, color: current.accent }}>{card.metric}</div>
                <div style={{ marginTop: 8, fontSize: 16, fontWeight: 500, color: "#334155" }}>{card.desc}</div>
              </div>
            );
          })}
        </div>
      </div>

      <div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, fontWeight: 700, color: "#64748b", marginBottom: 10 }}>
          <span>PIPELINE DE EVIDENCIA TÉCNICA (REMOTION)</span>
          <span>Fase {stage + 1} / 4</span>
        </div>
        <div style={{ height: 8, borderRadius: 999, backgroundColor: "#e2e8f0", overflow: "hidden" }}>
          <div style={{ height: "100%", width: `${progressPct}%`, backgroundColor: current.accent, borderRadius: 999 }} />
        </div>
      </div>
    </AbsoluteFill>
  );
}

export function DataPipelineReel() {
  const { playPhaseShift, playClick } = useSfx();
  const playerRef = useRef<PlayerRef | null>(null);
  const [mounted, setMounted] = useState(false);
  const [playing, setPlaying] = useState(true);

  useEffect(() => {
    setMounted(true);
  }, []);

  function jumpTo(frame: number, index: number) {
    playPhaseShift(index);
    playerRef.current?.seekTo(frame);
    playerRef.current?.play();
    setPlaying(true);
  }

  function togglePlayback() {
    playClick();
    if (!playerRef.current) return;
    if (playing) {
      playerRef.current.pause();
      setPlaying(false);
    } else {
      playerRef.current.play();
      setPlaying(true);
    }
  }

  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-[0_20px_50px_rgba(15,23,42,0.06)] sm:p-7">
      <div className="flex flex-col gap-4 border-b border-slate-100 pb-5 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-blue-700">
            <Film className="h-3.5 w-3.5" />
            Remotion Interactive Architecture Reel
          </div>
          <h3 className="mt-2 text-2xl font-black text-slate-900">Cómo trabajo de punta a punta</h3>
          <p className="mt-1 text-sm text-slate-600">
            Video programático interactivo en React + Remotion. Haz clic en cualquier etapa para saltar al detalle.
          </p>
        </div>

        <button
          type="button"
          onClick={togglePlayback}
          className="inline-flex items-center gap-2 self-start rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-bold text-slate-900 transition hover:border-blue-300 hover:bg-blue-50"
        >
          {playing ? <Pause className="h-4 w-4 text-blue-600" /> : <Play className="h-4 w-4 text-blue-600" />}
          {playing ? "Pausar reel" : "Reproducir reel"}
        </button>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {PIPELINE_CHAPTERS.map((ch, idx) => (
          <button
            key={ch.label}
            type="button"
            onClick={() => jumpTo(ch.frame, idx)}
            className="rounded-2xl border border-slate-200 bg-slate-50/70 p-3 text-left transition hover:border-blue-300 hover:bg-blue-50/60"
          >
            <p className="text-xs font-black text-slate-900">{ch.label}</p>
            <p className="mt-1 text-[11px] font-semibold text-blue-600">{ch.tag}</p>
          </button>
        ))}
      </div>

      <div className="mt-5 overflow-hidden rounded-2xl border border-slate-200 bg-slate-50">
        {mounted ? (
          <Player
            ref={playerRef}
            component={CareerPipelineComposition}
            durationInFrames={360}
            compositionWidth={1280}
            compositionHeight={720}
            fps={30}
            autoPlay
            loop
            controls
            style={{ width: "100%", aspectRatio: "16 / 9" }}
          />
        ) : (
          <div className="grid aspect-video place-items-center text-sm font-semibold text-slate-500">
            Inicializando reproductor interactivo Remotion...
          </div>
        )}
      </div>
    </div>
  );
}
