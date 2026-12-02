"use client";

import { useEffect, useRef, useState } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Player, type PlayerRef } from "@remotion/player";
import {
  ArrowUpRight,
  AudioWaveform,
  Check,
  Film,
  Grid3X3,
  Palette,
  Pause,
  Play,
  Volume2,
  VolumeX
} from "lucide-react";
import { AUDIO_FOREIGNER_URL } from "@/lib/brand";
import { useSfx } from "@/lib/sfx";
import { CareerPipelineComposition, PIPELINE_CHAPTERS } from "@/components/portfolio/DataPipelineReel";

type StudioMode = "explainer" | "brand" | "pipeline";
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
  }
> = {
  ep1: {
    code: "EP. 01",
    title: "El mito de la regresión lineal",
    hook: "Por qué el mundo real exige modelos no lineales y calibración por temperatura.",
    formula: "P(y=k | x) = exp(z_k / T) / Σ exp(z_j / T)",
    accent: "#2563eb",
    points: [18, 34, 62, 84, 71, 45, 29, 52]
  },
  ep2: {
    code: "EP. 02",
    title: "La paradoja de Poisson en empates",
    hook: "Cómo ajustar λ₁ y λ₂ corrige el sesgo en partidos cerrados del Mundial.",
    formula: "P(X=i, Y=j) = (e^-λ₁ λ₁ⁱ / i!) · (e^-λ₂ λ₂ʲ / j!)",
    accent: "#059669",
    points: [24, 58, 76, 66, 49, 38, 62, 79]
  }
};

function DataScienceExplainerComposition({ episodeId }: { episodeId: EpisodeId }) {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ep = EPISODES[episodeId];

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 110 } });
  const titleY = interpolate(enter, [0, 1], [20, 0]);
  const titleOpacity = interpolate(enter, [0, 1], [0, 1]);
  const waveShift = frame * 0.085;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#09090b",
        color: "#f8fafc",
        fontFamily: "Inter, system-ui, sans-serif",
        padding: "40px 48px",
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
              padding: "5px 14px",
              borderRadius: 999,
              fontSize: 13,
              fontWeight: 800,
              letterSpacing: "0.08em"
            }}
          >
            {ep.code}
          </span>
          <span style={{ fontSize: 13, fontWeight: 700, color: "#94a3b8", letterSpacing: "0.06em" }}>
            ENTENDIENDO EL MUNDO CON CIENCIA DE DATOS
          </span>
        </div>
        <span style={{ fontSize: 13, fontFamily: "monospace", color: "#cbd5e1" }}>
          FRAME {String(frame).padStart(3, "0")} / 180
        </span>
      </div>

      <div style={{ transform: `translateY(${titleY}px)`, opacity: titleOpacity }}>
        <div style={{ fontSize: 44, fontWeight: 900, lineHeight: 1.08, maxWidth: 940 }}>{ep.title}</div>
        <div style={{ marginTop: 12, fontSize: 20, color: "#cbd5e1", maxWidth: 840 }}>{ep.hook}</div>

        <div
          style={{
            marginTop: 26,
            display: "flex",
            alignItems: "flex-end",
            gap: 14,
            height: 155,
            padding: "18px 22px",
            borderRadius: 18,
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
            padding: "9px 15px",
            borderRadius: 12,
            border: "1px solid rgba(255,255,255,0.1)"
          }}
        >
          {ep.formula}
        </div>
        <div style={{ fontSize: 13, fontWeight: 700, color: "#94a3b8" }}>Remotion · GSAP · Web Audio</div>
      </div>
    </AbsoluteFill>
  );
}

const BRAND_SWATCHES = [
  { name: "Obsidian Stage", hex: "#09090B", role: "Fondo escénico & contraste editorial" },
  { name: "Cobalt Signal", hex: "#2563EB", role: "Acento primario & telemetría" },
  { name: "Acoustic Mint", hex: "#10B981", role: "Pulsos de audio & estado en vivo" },
  { name: "Editorial Chalk", hex: "#F8FAFC", role: "Superficie tipográfica limpia" }
] as const;

export function CreativeShowcaseBento() {
  const { playClick, playTabSwitch, playPhaseShift, playTone } = useSfx();
  const explainerRef = useRef<PlayerRef | null>(null);
  const pipelineRef = useRef<PlayerRef | null>(null);

  const [mounted, setMounted] = useState(false);
  const [studioMode, setStudioMode] = useState<StudioMode>("explainer");
  const [episodeId, setEpisodeId] = useState<EpisodeId>("ep1");
  const [epPlaying, setEpPlaying] = useState(true);
  const [pipePlaying, setPipePlaying] = useState(true);
  const [audioBedOn, setAudioBedOn] = useState(false);

  const [brandTab, setBrandTab] = useState<BrandTab>("poster");
  const [showPosterGrid, setShowPosterGrid] = useState(true);
  const [copiedHex, setCopiedHex] = useState<string | null>(null);
  const [activeBeam, setActiveBeam] = useState<number>(2);

  useEffect(() => {
    setMounted(true);
  }, []);

  // Audible procedural synth bed when user toggles "Audio Synth: ON"
  useEffect(() => {
    if (!audioBedOn || !epPlaying || studioMode !== "explainer") return;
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
      gain.gain.exponentialRampToValueAtTime(0.22, now + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.28);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.3);
      step += 1;
    }, 420);

    return () => {
      window.clearInterval(timer);
      ctx.close().catch(() => {});
    };
  }, [audioBedOn, epPlaying, episodeId, studioMode]);

  function handleCopyHex(hex: string) {
    playTabSwitch();
    navigator.clipboard?.writeText(hex).catch(() => {});
    setCopiedHex(hex);
    window.setTimeout(() => setCopiedHex((prev) => (prev === hex ? null : prev)), 1300);
  }

  function triggerBeam(idx: number) {
    setActiveBeam(idx);
    const scale = [261.63, 329.63, 392.0, 493.88, 587.33];
    playTone(scale[idx % scale.length], 0.18, "triangle", 0.28);
  }

  return (
    <section
      id="showcase-creativo"
      className="flex h-full flex-col justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-[0_20px_50px_rgba(15,23,42,0.06)]"
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3.5">
          <div>
            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-700">
              <Palette className="h-3.5 w-3.5" />
              Motion, 3D &amp; Graphic Design Studio
            </span>
            <h2 className="editorial-display mt-0.5 text-xl font-black text-slate-900">
              Showreel Programático, Marca &amp; SFX
            </h2>
          </div>

          <a
            href={AUDIO_FOREIGNER_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[11px] font-bold text-slate-700 transition hover:border-blue-300 hover:text-blue-700"
          >
            audioforeigner.com
            <ArrowUpRight className="h-3 w-3" />
          </a>
        </div>

        {/* Studio Switcher Pills */}
        <div className="mt-3.5 grid grid-cols-3 gap-1.5 rounded-2xl border border-slate-200 bg-slate-100/80 p-1">
          {(
            [
              ["explainer", "Ciencia de Datos (Video)"],
              ["brand", "Audio Foreigner (Marca)"],
              ["pipeline", "Pipeline Reel (4 Fases)"]
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                playTabSwitch();
                setStudioMode(id);
              }}
              className={`rounded-xl px-2.5 py-2 text-[11px] font-bold transition ${
                studioMode === id
                  ? "bg-slate-900 text-white shadow-sm"
                  : "text-slate-600 hover:bg-white/80 hover:text-slate-900"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* MODE 1: Motion + Audio Explainer */}
        {studioMode === "explainer" ? (
          <div className="mt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1.5">
                {(["ep1", "ep2"] as const).map((id) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => {
                      playTabSwitch();
                      setEpisodeId(id);
                      explainerRef.current?.seekTo(0);
                      explainerRef.current?.play();
                      setEpPlaying(true);
                    }}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                      episodeId === id
                        ? "bg-blue-600 text-white"
                        : "border border-slate-200 bg-slate-50 text-slate-700 hover:border-blue-300"
                    }`}
                  >
                    {EPISODES[id].code}: {EPISODES[id].title}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    playClick();
                    setAudioBedOn((prev) => !prev);
                  }}
                  aria-pressed={audioBedOn}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-bold transition ${
                    audioBedOn
                      ? "border-emerald-300 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:border-blue-300"
                  }`}
                >
                  {audioBedOn ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
                  {audioBedOn ? "Audio: ON" : "Audio"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    playClick();
                    if (!explainerRef.current) return;
                    if (epPlaying) {
                      explainerRef.current.pause();
                      setEpPlaying(false);
                    } else {
                      explainerRef.current.play();
                      setEpPlaying(true);
                    }
                  }}
                  className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-slate-900 text-white hover:bg-blue-700"
                  aria-label={epPlaying ? "Pausar video" : "Reproducir video"}
                >
                  {epPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                </button>
              </div>
            </div>

            <div className="mt-3 overflow-hidden rounded-2xl border border-slate-200 bg-slate-950">
              {mounted ? (
                <Player
                  ref={explainerRef}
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
                  Cargando Remotion Player...
                </div>
              )}
            </div>
          </div>
        ) : null}

        {/* MODE 2: Audio Foreigner Brand, Posters & Lighting */}
        {studioMode === "brand" ? (
          <div className="mt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex gap-1.5">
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
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                      brandTab === tab
                        ? "bg-blue-600 text-white"
                        : "border border-slate-200 bg-slate-50 text-slate-700"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {brandTab === "poster" ? (
                <button
                  type="button"
                  onClick={() => {
                    playClick();
                    setShowPosterGrid((prev) => !prev);
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-bold text-slate-700 hover:border-blue-300"
                >
                  <Grid3X3 className="h-3 w-3" />
                  {showPosterGrid ? "Ocultar retícula" : "Retícula 12-Col"}
                </button>
              ) : null}
            </div>

            {brandTab === "poster" ? (
              <div className="relative mt-3 flex aspect-video flex-col justify-between overflow-hidden rounded-2xl border border-slate-800 bg-zinc-950 p-5 text-white">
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

                <div className="relative z-10">
                  <p className="text-[11px] font-bold uppercase tracking-[0.25em] text-blue-400">SONIDO · ESPACIO · LUZ</p>
                  <h3 className="editorial-display mt-1 text-3xl font-black uppercase leading-[0.94] text-white sm:text-4xl">
                    AUDIO <span className="text-blue-400">FOREIGNER</span>
                  </h3>
                  <p className="mt-2 max-w-md text-xs text-zinc-400">
                    Sistema visual editorial, cartelería digital e integración de analítica web (GA4 + Clarity + BigQuery).
                  </p>
                </div>

                <div className="relative z-10 flex items-center justify-between border-t border-zinc-800 pt-2.5 text-[10px] font-bold text-zinc-400">
                  <span className="data-mono">SWISS GRID · MOTION + SFX</span>
                  <span className="data-mono text-zinc-300">AUDIOFOREIGNER.COM</span>
                </div>
              </div>
            ) : null}

            {brandTab === "palette" ? (
              <div className="mt-3 grid aspect-video content-center gap-2 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                {BRAND_SWATCHES.map((swatch) => (
                  <button
                    key={swatch.hex}
                    type="button"
                    onClick={() => handleCopyHex(swatch.hex)}
                    className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-left transition hover:border-blue-300"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="h-7 w-7 rounded-lg border border-slate-300" style={{ backgroundColor: swatch.hex }} />
                      <div>
                        <p className="text-xs font-black text-slate-900">{swatch.name}</p>
                        <p className="text-[10px] text-slate-500">{swatch.role}</p>
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1 data-mono text-xs font-bold text-slate-700">
                      {copiedHex === swatch.hex ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : null}
                      {copiedHex === swatch.hex ? "Copiado" : swatch.hex}
                    </span>
                  </button>
                ))}
              </div>
            ) : null}

            {brandTab === "lighting" ? (
              <div className="mt-3 flex aspect-video flex-col justify-between rounded-2xl border border-slate-800 bg-zinc-950 p-4 text-white">
                <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-zinc-400">
                  <span className="inline-flex items-center gap-1.5">
                    <AudioWaveform className="h-3.5 w-3.5 text-emerald-400" />
                    Consola DMX &amp; Reactividad Sonora
                  </span>
                  <span className="data-mono text-blue-400">CANAL 0{activeBeam + 1}</span>
                </div>

                <div className="grid h-36 grid-cols-5 items-end gap-2">
                  {[
                    { label: "WASH", color: "#2563eb", h: "72%" },
                    { label: "SPOT", color: "#0ea5e9", h: "88%" },
                    { label: "STROBE", color: "#10b981", h: "64%" },
                    { label: "BEAM", color: "#f59e0b", h: "84%" },
                    { label: "HAZE", color: "#6366f1", h: "70%" }
                  ].map((beam, idx) => {
                    const selected = activeBeam === idx;
                    return (
                      <button
                        key={beam.label}
                        type="button"
                        onClick={() => triggerBeam(idx)}
                        className="flex h-full flex-col items-center justify-end gap-1.5 rounded-xl border border-zinc-800 bg-zinc-900/80 p-2 transition hover:border-zinc-600"
                      >
                        <div
                          className="w-full rounded-lg transition-all duration-300"
                          style={{
                            height: selected ? "96%" : beam.h,
                            background: `linear-gradient(180deg, ${beam.color}, rgba(255,255,255,0.12))`,
                            boxShadow: selected ? `0 0 20px ${beam.color}99` : "none"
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
        ) : null}

        {/* MODE 3: Remotion 4-Stage Pipeline Reel */}
        {studioMode === "pipeline" ? (
          <div id="reel-interactivo" className="mt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1">
                {PIPELINE_CHAPTERS.map((ch, idx) => (
                  <button
                    key={ch.label}
                    type="button"
                    onClick={() => {
                      playPhaseShift(idx);
                      pipelineRef.current?.seekTo(ch.frame);
                      pipelineRef.current?.play();
                      setPipePlaying(true);
                    }}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[10px] font-bold text-slate-800 transition hover:border-blue-300 hover:bg-blue-50"
                  >
                    {ch.label}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => {
                  playClick();
                  if (!pipelineRef.current) return;
                  if (pipePlaying) {
                    pipelineRef.current.pause();
                    setPipePlaying(false);
                  } else {
                    pipelineRef.current.play();
                    setPipePlaying(true);
                  }
                }}
                className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-slate-900 text-white hover:bg-blue-700"
                aria-label={pipePlaying ? "Pausar reel" : "Reproducir reel"}
              >
                {pipePlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              </button>
            </div>

            <div className="mt-3 overflow-hidden rounded-2xl border border-slate-200 bg-slate-50">
              {mounted ? (
                <Player
                  ref={pipelineRef}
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
                <div className="grid aspect-video place-items-center text-xs font-semibold text-slate-500">
                  Cargando Pipeline Reel...
                </div>
              )}
            </div>
          </div>
        ) : null}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px] font-semibold text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <Film className="h-3.5 w-3.5 text-blue-600" />
          30 FPS · Spring Physics · Web Audio Synth
        </span>
        <span className="data-mono text-slate-700">Remotion + GSAP + Brand Systems</span>
      </div>
    </section>
  );
}
