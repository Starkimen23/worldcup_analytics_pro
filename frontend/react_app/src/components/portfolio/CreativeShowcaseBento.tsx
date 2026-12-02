"use client";

import { useEffect, useRef, useState } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Player, type PlayerRef } from "@remotion/player";
import {
  ArrowUpRight,
  AudioWaveform,
  Box,
  Check,
  Film,
  Grid3X3,
  Layers,
  Palette,
  Pause,
  Play,
  Sparkles,
  Volume2,
  VolumeX
} from "lucide-react";
import { AUDIO_FOREIGNER_URL } from "@/lib/brand";
import { useSfx } from "@/lib/sfx";

type EpisodeId = "ep1" | "ep2";
type BrandTab = "poster" | "palette" | "lighting";

const EPISODES: Record<
  EpisodeId,
  {
    code: string;
    title: string;
    hook: string;
    formula: string;
    accent: string;
    points: number[];
    caption: string;
  }
> = {
  ep1: {
    code: "EP. 01",
    title: "El mito de la regresión lineal en eventos discretos",
    hook: "Por qué el mundo real necesita distribuciones no lineales y calibración por temperatura.",
    formula: "P(y=k | x) = exp(z_k / T) / Σ exp(z_j / T)",
    accent: "#2563eb",
    points: [18, 34, 62, 84, 71, 45, 29, 52],
    caption: "Serie: Entendiendo el mundo con Ciencia de Datos · Divulgación Visual"
  },
  ep2: {
    code: "EP. 02",
    title: "La paradoja de los empates en matrices de Poisson",
    hook: "Cómo un ajuste condicional en λ₁ y λ₂ corrige el sesgo en partidos cerrados del Mundial.",
    formula: "P(X=i, Y=j) = (e^-λ₁ λ₁ⁱ / i!) · (e^-λ₂ λ₂ʲ / j!)",
    accent: "#059669",
    points: [24, 58, 76, 66, 49, 38, 62, 79],
    caption: "Serie: Entendiendo el mundo con Ciencia de Datos · Modelado Estocástico"
  }
};

function DataScienceExplainerComposition({ episodeId }: { episodeId: EpisodeId }) {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ep = EPISODES[episodeId];

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 110 } });
  const titleY = interpolate(enter, [0, 1], [24, 0]);
  const titleOpacity = interpolate(enter, [0, 1], [0, 1]);
  const waveShift = frame * 0.08;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#09090b",
        color: "#f8fafc",
        fontFamily: "Inter, system-ui, sans-serif",
        padding: "46px 52px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        backgroundImage:
          "linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)",
        backgroundSize: "40px 40px"
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span
            style={{
              backgroundColor: ep.accent,
              color: "#ffffff",
              padding: "6px 14px",
              borderRadius: 999,
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: "0.08em"
            }}
          >
            {ep.code}
          </span>
          <span style={{ fontSize: 14, fontWeight: 700, color: "#94a3b8", letterSpacing: "0.06em" }}>
            ENTENDIENDO EL MUNDO CON CIENCIA DE DATOS
          </span>
        </div>
        <span style={{ fontSize: 13, fontFamily: "monospace", color: "#cbd5e1" }}>
          FRAME {String(frame).padStart(3, "0")} / 180
        </span>
      </div>

      <div style={{ transform: `translateY(${titleY}px)`, opacity: titleOpacity }}>
        <div style={{ fontSize: 42, fontWeight: 900, lineHeight: 1.08, maxWidth: 920 }}>{ep.title}</div>
        <div style={{ marginTop: 14, fontSize: 20, color: "#cbd5e1", maxWidth: 840 }}>{ep.hook}</div>

        <div
          style={{
            marginTop: 28,
            display: "flex",
            alignItems: "flex-end",
            gap: 14,
            height: 150,
            padding: "20px 24px",
            borderRadius: 20,
            backgroundColor: "rgba(255,255,255,0.04)",
            border: "1px solid rgba(255,255,255,0.1)"
          }}
        >
          {ep.points.map((baseH, idx) => {
            const barEnter = spring({
              frame: Math.max(0, frame - idx * 4),
              fps,
              config: { damping: 12, stiffness: 130 }
            });
            const pulse = Math.sin(waveShift + idx * 0.7) * 12;
            const heightPct = Math.max(16, Math.min(96, (baseH + pulse) * barEnter));
            return (
              <div
                key={idx}
                style={{
                  flex: 1,
                  height: `${heightPct}%`,
                  borderRadius: 10,
                  background:
                    idx % 2 === 0
                      ? ep.accent
                      : "linear-gradient(180deg, rgba(255,255,255,0.85), rgba(148,163,184,0.35))"
                }}
              />
            );
          })}
        </div>
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16 }}>
        <div
          style={{
            fontFamily: "monospace",
            fontSize: 15,
            color: "#e2e8f0",
            backgroundColor: "rgba(255,255,255,0.06)",
            padding: "10px 16px",
            borderRadius: 12,
            border: "1px solid rgba(255,255,255,0.1)"
          }}
        >
          {ep.formula}
        </div>
        <div style={{ fontSize: 13, fontWeight: 700, color: "#94a3b8" }}>{ep.caption}</div>
      </div>
    </AbsoluteFill>
  );
}

const BRAND_SWATCHES = [
  { name: "Obsidian Stage", hex: "#09090B", role: "Fondo escénico & contraste editorial", dark: true },
  { name: "Cobalt Signal", hex: "#2563EB", role: "Acento primario & telemetría", dark: true },
  { name: "Acoustic Mint", hex: "#10B981", role: "Pulsos de audio & estado en vivo", dark: true },
  { name: "Editorial Chalk", hex: "#F8FAFC", role: "Superficie tipográfica limpia", dark: false }
] as const;

export function CreativeShowcaseBento() {
  const { playClick, playTabSwitch, playPhaseShift, playTone } = useSfx();
  const playerRef = useRef<PlayerRef | null>(null);
  const [mounted, setMounted] = useState(false);
  const [episodeId, setEpisodeId] = useState<EpisodeId>("ep1");
  const [epPlaying, setEpPlaying] = useState(true);
  const [audioBedOn, setAudioBedOn] = useState(false);

  const [brandTab, setBrandTab] = useState<BrandTab>("poster");
  const [showPosterGrid, setShowPosterGrid] = useState(true);
  const [copiedHex, setCopiedHex] = useState<string | null>(null);
  const [activeBeam, setActiveBeam] = useState<number>(2);

  useEffect(() => {
    setMounted(true);
  }, []);

  // Optional ambient synth pulse when "Audio Activable" is enabled in the video card
  useEffect(() => {
    if (!audioBedOn || !epPlaying) return;
    const notes = episodeId === "ep1" ? [220, 277.18, 329.63, 440] : [196, 246.94, 293.66, 392];
    let step = 0;

    const AudioCtx =
      typeof window !== "undefined"
        ? window.AudioContext ||
          (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
        : undefined;
    if (!AudioCtx) return;

    const ctx = new AudioCtx();
    const timer = window.setInterval(() => {
      if (ctx.state === "suspended") {
        ctx.resume().catch(() => {});
      }
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = step % 2 === 0 ? "triangle" : "sine";
      osc.frequency.setValueAtTime(notes[step % notes.length], now);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(0.025, now + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.24);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.26);
      step += 1;
    }, 420);

    return () => {
      window.clearInterval(timer);
      ctx.close().catch(() => {});
    };
  }, [audioBedOn, epPlaying, episodeId]);

  function toggleEpisodePlay() {
    playClick();
    if (!playerRef.current) return;
    if (epPlaying) {
      playerRef.current.pause();
      setEpPlaying(false);
    } else {
      playerRef.current.play();
      setEpPlaying(true);
    }
  }

  function handleCopyHex(hex: string) {
    playTabSwitch();
    navigator.clipboard?.writeText(hex).catch(() => {});
    setCopiedHex(hex);
    window.setTimeout(() => setCopiedHex((prev) => (prev === hex ? null : prev)), 1400);
  }

  function triggerBeam(idx: number) {
    setActiveBeam(idx);
    const scale = [261.63, 329.63, 392.0, 493.88, 587.33];
    playTone(scale[idx % scale.length], 0.14, "triangle", 0.032);
  }

  function jumpToSection(selector: string, phaseIdx?: number) {
    if (typeof phaseIdx === "number") {
      playPhaseShift(phaseIdx);
    } else {
      playClick();
    }
    const target = document.querySelector(selector);
    target?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <section id="showcase-creativo" className="mx-auto max-w-7xl px-5 py-16">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-slate-900 px-3 py-1 text-xs font-bold uppercase tracking-wider text-white">
            <Palette className="h-3.5 w-3.5 text-sky-400" />
            Showcase de Motion, Diseño Gráfico & SFX
          </span>
          <h2 className="editorial-display mt-3 text-3xl font-black tracking-tight text-slate-900 md:text-5xl">
            Dirección creativa, sistemas visuales y narrativa en movimiento.
          </h2>
        </div>
        <p className="max-w-xl text-sm leading-7 text-slate-600">
          Composición tipográfica, diseño de identidad y piezas programáticas con audio diseñadas para transformar conceptos estadísticos y marcas en experiencias memorables.
        </p>
      </div>

      {/* Asymmetric Bento Grid */}
      <div className="mt-8 grid gap-5 lg:grid-cols-12">
        {/* Piece 1: Wide Card (7 cols) — Entendiendo el mundo con Ciencia de Datos (Motion + Audio) */}
        <article className="flex flex-col justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-[0_20px_50px_rgba(15,23,42,0.06)] sm:p-6 lg:col-span-7">
          <div>
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-blue-600">
                  Motion Design & Divulgación · Remotion + Audio
                </p>
                <h3 className="mt-1 text-xl font-black text-slate-900">
                  Serie: Entendiendo el mundo con Ciencia de Datos
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Tipografía cinética, físicas spring y cama sonora activable en tiempo real.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    playClick();
                    setAudioBedOn((prev) => !prev);
                  }}
                  aria-pressed={audioBedOn}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                    audioBedOn
                      ? "border-emerald-300 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:border-blue-300"
                  }`}
                >
                  {audioBedOn ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
                  {audioBedOn ? "Audio Synth: ON" : "Activar Audio"}
                </button>
                <button
                  type="button"
                  onClick={toggleEpisodePlay}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white transition hover:bg-blue-700"
                >
                  {epPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                  {epPlaying ? "Pausar" : "Reproducir"}
                </button>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              {(["ep1", "ep2"] as const).map((id) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => {
                    playTabSwitch();
                    setEpisodeId(id);
                    playerRef.current?.seekTo(0);
                    playerRef.current?.play();
                    setEpPlaying(true);
                  }}
                  className={`rounded-xl px-3 py-2 text-left text-xs font-bold transition ${
                    episodeId === id
                      ? "bg-blue-600 text-white shadow-sm"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:border-blue-300"
                  }`}
                >
                  {EPISODES[id].code} · {EPISODES[id].title}
                </button>
              ))}
            </div>

            <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200 bg-slate-950">
              {mounted ? (
                <Player
                  ref={playerRef}
                  component={DataScienceExplainerComposition}
                  inputProps={{ episodeId }}
                  durationInFrames={180}
                  compositionWidth={1280}
                  compositionHeight={720}
                  fps={30}
                  autoPlay
                  loop
                  controls
                  style={{ width: "100%", aspectRatio: "16 / 9" }}
                />
              ) : (
                <div className="grid aspect-video place-items-center text-xs font-semibold text-slate-400">
                  Cargando composición audiovisual Remotion...
                </div>
              )}
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold text-slate-500">
            <span>Spec: 1280×720 · 30 FPS · Spring Physics + Web Audio Pulse</span>
            <span className="data-mono text-blue-700">Remotion + GSAP + Web Audio API</span>
          </div>
        </article>

        {/* Piece 2: Graphic Design & Brand System (5 cols) — Audio Foreigner */}
        <article className="flex flex-col justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-[0_20px_50px_rgba(15,23,42,0.06)] sm:p-6 lg:col-span-5">
          <div>
            <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-4">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">
                  Graphic Design · Brand Identity & Flyers
                </p>
                <h3 className="mt-1 text-xl font-black text-slate-900">
                  Audio Foreigner — Identidad & Iluminación
                </h3>
              </div>
              <a
                href={AUDIO_FOREIGNER_URL}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
              >
                Sitio
                <ArrowUpRight className="h-3.5 w-3.5" />
              </a>
            </div>

            <div className="mt-4 flex flex-wrap gap-1.5">
              {(
                [
                  ["poster", "Cartel / Flyer"],
                  ["palette", "Color & Tipo"],
                  ["lighting", "Iluminación + SFX"]
                ] as const
              ).map(([tab, label]) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => {
                    playTabSwitch();
                    setBrandTab(tab);
                  }}
                  className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                    brandTab === tab
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-slate-50 text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {brandTab === "poster" ? (
              <div className="mt-4">
                <div className="mb-2 flex items-center justify-between text-[11px] font-bold text-slate-500">
                  <span>LAYOUT EDITORIAL SWISS-GRID (FLYER / CARTEL)</span>
                  <button
                    type="button"
                    onClick={() => {
                      playClick();
                      setShowPosterGrid((prev) => !prev);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-bold text-slate-700 hover:border-blue-300"
                  >
                    <Grid3X3 className="h-3 w-3" />
                    {showPosterGrid ? "Ocultar retícula" : "Ver retícula 12-Col"}
                  </button>
                </div>

                <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-zinc-950 p-5 text-white shadow-inner">
                  {showPosterGrid ? (
                    <div
                      aria-hidden="true"
                      className="pointer-events-none absolute inset-0 grid grid-cols-6 gap-2 px-5 opacity-20"
                    >
                      {Array.from({ length: 6 }).map((_, i) => (
                        <div key={i} className="border-x border-sky-400/50" />
                      ))}
                    </div>
                  ) : null}

                  <div className="relative z-10 flex items-center justify-between text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-400">
                    <span>AF // LIVE SESSION 04</span>
                    <span className="text-emerald-400">CDMX · 22:00 HRS</span>
                  </div>

                  <div className="relative z-10 my-6">
                    <p className="text-xs font-bold uppercase tracking-[0.25em] text-blue-400">
                      SONIDO · ESPACIO · LUZ
                    </p>
                    <h4 className="editorial-display mt-1 text-3xl font-black uppercase leading-[0.95] tracking-tight text-white sm:text-4xl">
                      AUDIO
                      <br />
                      <span className="text-blue-400">FOREIGNER</span>
                    </h4>
                  </div>

                  <div className="relative z-10 flex items-center justify-between border-t border-zinc-800 pt-3">
                    <div className="flex items-center gap-1.5">
                      <span className="h-2.5 w-2.5 rounded-full bg-blue-500" />
                      <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                      <span className="h-2.5 w-2.5 rounded-full bg-zinc-100" />
                      <span className="ml-1 data-mono text-[10px] text-zinc-400">HEX SYSTEM</span>
                    </div>
                    <span className="data-mono text-[10px] font-bold text-zinc-300">
                      AUDIOFOREIGNER.COM
                    </span>
                  </div>
                </div>
              </div>
            ) : null}

            {brandTab === "palette" ? (
              <div className="mt-4 space-y-2.5">
                {BRAND_SWATCHES.map((swatch) => (
                  <button
                    key={swatch.hex}
                    type="button"
                    onClick={() => handleCopyHex(swatch.hex)}
                    className="flex w-full items-center justify-between rounded-2xl border border-slate-200 bg-slate-50/70 p-3 text-left transition hover:border-blue-300"
                  >
                    <div className="flex items-center gap-3">
                      <span
                        className="h-9 w-9 rounded-xl border border-slate-300 shadow-sm"
                        style={{ backgroundColor: swatch.hex }}
                      />
                      <div>
                        <p className="text-xs font-black text-slate-900">{swatch.name}</p>
                        <p className="text-[11px] text-slate-500">{swatch.role}</p>
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1 data-mono text-xs font-bold text-slate-700">
                      {copiedHex === swatch.hex ? (
                        <>
                          <Check className="h-3.5 w-3.5 text-emerald-600" />
                          Copiado
                        </>
                      ) : (
                        swatch.hex
                      )}
                    </span>
                  </button>
                ))}
              </div>
            ) : null}

            {brandTab === "lighting" ? (
              <div className="mt-4 rounded-2xl border border-slate-800 bg-zinc-950 p-5 text-white">
                <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-zinc-400">
                  <span className="inline-flex items-center gap-1.5">
                    <AudioWaveform className="h-3.5 w-3.5 text-emerald-400" />
                    Consola DMX & Reactividad Sonora
                  </span>
                  <span className="data-mono text-blue-400">CANAL 0{activeBeam + 1}</span>
                </div>
                <p className="mt-1.5 text-xs text-zinc-400">
                  Haz clic en cada haz de iluminación para disparar escena cromática y respuesta tonal (activa SFX en el header).
                </p>

                <div className="mt-4 grid h-36 grid-cols-5 items-end gap-2.5">
                  {[
                    { label: "WASH", color: "#2563eb", h: "78%" },
                    { label: "SPOT", color: "#0ea5e9", h: "92%" },
                    { label: "STROBE", color: "#10b981", h: "68%" },
                    { label: "BEAM", color: "#f59e0b", h: "88%" },
                    { label: "HAZE", color: "#6366f1", h: "74%" }
                  ].map((beam, idx) => {
                    const selected = activeBeam === idx;
                    return (
                      <button
                        key={beam.label}
                        type="button"
                        onClick={() => triggerBeam(idx)}
                        className="group flex h-full flex-col items-center justify-end gap-2 rounded-xl border border-zinc-800 bg-zinc-900/80 p-2 transition hover:border-zinc-600"
                      >
                        <div
                          className="w-full rounded-lg transition-all duration-300"
                          style={{
                            height: selected ? "96%" : beam.h,
                            background: `linear-gradient(180deg, ${beam.color}, rgba(255,255,255,0.12))`,
                            boxShadow: selected ? `0 0 22px ${beam.color}99` : "none"
                          }}
                        />
                        <span className="data-mono text-[10px] font-bold text-zinc-300">{beam.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}
          </div>

          <div className="mt-4 border-t border-slate-100 pt-3 text-[11px] font-semibold text-slate-500">
            Entregables: Brand Book · Cartelería Digital · Escenografía Lumínica · GA4 + Clarity + BigQuery
          </div>
        </article>

        {/* Piece 3: Technical Remotion & GSAP Reel Card (5 cols) */}
        <article className="flex flex-col justify-between rounded-3xl border border-slate-200 bg-slate-50/75 p-6 shadow-sm lg:col-span-5">
          <div>
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-blue-700">
                <Film className="h-3.5 w-3.5" />
                Reel Técnico Programático
              </span>
              <span className="data-mono text-xs font-bold text-slate-500">GSAP + Remotion</span>
            </div>
            <h3 className="mt-3 text-xl font-black text-slate-900">
              Sistemas de Motion Basados en Código
            </h3>
            <p className="mt-1.5 text-xs leading-6 text-slate-600">
              Cada gráfica, transición y tarjeta de datos responde a curvas físicas calibradas (`spring(damping: 16, stiffness: 120)`) para comunicar arquitectura de datos sin fricción visual.
            </p>

            <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between text-[11px] font-bold text-slate-500">
                <span>CURVA DE RESPUESTA SPRING</span>
                <span className="data-mono text-blue-600">0.00s → 1.20s</span>
              </div>
              <svg viewBox="0 0 280 72" className="mt-2 h-16 w-full" aria-hidden="true">
                <line x1="0" y1="60" x2="280" y2="60" stroke="#e2e8f0" strokeWidth="1" />
                <path
                  d="M 8 60 C 46 60, 56 10, 96 14 C 122 16, 134 24, 170 22 C 210 20, 240 22, 272 22"
                  fill="none"
                  stroke="#2563eb"
                  strokeWidth="2.5"
                />
                <circle cx="96" cy="14" r="4" fill="#2563eb" />
                <circle cx="170" cy="22" r="4" fill="#10b981" />
              </svg>
              <div className="mt-2 grid grid-cols-2 gap-2">
                {[
                  ["01. Ingesta", 0],
                  ["02. Feature ML", 1],
                  ["03. Validación", 2],
                  ["04. Serving", 3]
                ].map(([label, idx]) => (
                  <button
                    key={label}
                    type="button"
                    onClick={() => jumpToSection("#reel-interactivo", Number(idx))}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-left text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:bg-blue-50"
                  >
                    {label} →
                  </button>
                ))}
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={() => jumpToSection("#reel-interactivo", 0)}
            className="mt-4 inline-flex items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-bold text-white transition hover:bg-blue-700"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Abrir Reel Técnico Completo
          </button>
        </article>

        {/* Piece 4: WC2026 Data Art & Three.js Manifold Card (7 cols) */}
        <article className="flex flex-col justify-between rounded-3xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-7">
          <div className="grid gap-6 md:grid-cols-[1.15fr_0.85fr] md:items-center">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-emerald-700">
                <Box className="h-3.5 w-3.5" />
                Data Art & WebGL 3D
              </span>
              <h3 className="mt-3 text-xl font-black text-slate-900">
                Visualización Generativa: Three.js Manifold & WC2026 Data Art
              </h3>
              <p className="mt-2 text-xs leading-6 text-slate-600">
                Unión directa entre inferencia estadística y estética interactiva: nubes de puntos en WebGL para K-Means, superficies probabilísticas Softmax y transiciones cromáticas dinámicas conectadas a FastAPI.
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => jumpToSection("#lab-modelos", 2)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white transition hover:bg-blue-700"
                >
                  Probar Simulador Data Art
                </button>
                <button
                  type="button"
                  onClick={() => jumpToSection("#hero-manifold", 1)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300"
                >
                  <Layers className="h-3.5 w-3.5 text-blue-600" />
                  Explorar Grafo 3D
                </button>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-950 p-4 text-white">
              <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-slate-400">
                <span>PALETA TELEMÉTRICA</span>
                <span className="data-mono text-sky-400">WebGL + Recharts</span>
              </div>
              <div className="mt-3 space-y-2.5">
                {[
                  { label: "K-Means Centroids", pct: "100M+ TPV", color: "#2563eb", w: "90%" },
                  { label: "Softmax v4.1 Surface", pct: "59.99% Acc", color: "#0ea5e9", w: "76%" },
                  { label: "Monte Carlo Paths", pct: "10k+ Runs", color: "#10b981", w: "84%" }
                ].map((row) => (
                  <div key={row.label}>
                    <div className="mb-1 flex justify-between text-[11px] font-bold">
                      <span className="text-slate-200">{row.label}</span>
                      <span className="data-mono text-slate-400">{row.pct}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-800">
                      <div className="h-full rounded-full" style={{ width: row.w, backgroundColor: row.color }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </article>
      </div>
    </section>
  );
}
