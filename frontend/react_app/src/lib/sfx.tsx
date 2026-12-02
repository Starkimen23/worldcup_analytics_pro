"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Volume2, VolumeX } from "lucide-react";

type SfxContextValue = {
  enabled: boolean;
  setEnabled: (next: boolean) => void;
  toggle: () => void;
  playClick: () => void;
  playTabSwitch: () => void;
  playPhaseShift: (index?: number) => void;
  playManifoldMode: (mode: string) => void;
  playManifoldDrag: () => void;
  playSimulatePulse: () => void;
  playSimulateResolve: (favorite: "teamA" | "draw" | "teamB") => void;
  playTone: (freq: number, duration?: number, type?: OscillatorType, gain?: number) => void;
};

const STORAGE_KEY = "harold_portfolio_sfx_enabled";

const SfxContext = createContext<SfxContextValue | null>(null);

export function SfxProvider({ children }: { children: React.ReactNode }) {
  const [enabled, setEnabledState] = useState<boolean>(true);
  const ctxRef = useRef<AudioContext | null>(null);
  const masterOutRef = useRef<AudioNode | null>(null);
  const lastDragAtRef = useRef<number>(0);

  useEffect(() => {
    try {
      const stored = window.localStorage.getItem(STORAGE_KEY);
      if (stored === "false") {
        setEnabledState(false);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const getAudioNodes = useCallback((): { ctx: AudioContext; out: AudioNode } | null => {
    if (typeof window === "undefined") return null;
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return null;

    if (!ctxRef.current) {
      const ctx = new AudioCtx();
      const compressor = ctx.createDynamicsCompressor();
      compressor.threshold.setValueAtTime(-14, ctx.currentTime);
      compressor.knee.setValueAtTime(18, ctx.currentTime);
      compressor.ratio.setValueAtTime(6, ctx.currentTime);
      compressor.attack.setValueAtTime(0.003, ctx.currentTime);
      compressor.release.setValueAtTime(0.15, ctx.currentTime);

      const master = ctx.createGain();
      master.gain.setValueAtTime(0.92, ctx.currentTime);

      compressor.connect(master);
      master.connect(ctx.destination);

      ctxRef.current = ctx;
      masterOutRef.current = compressor;
    }

    const ctx = ctxRef.current;
    if (ctx.state === "suspended") {
      ctx.resume().catch(() => {});
    }

    return { ctx, out: masterOutRef.current || ctx.destination };
  }, []);

  // Unlock Web Audio cleanly on first user interaction anywhere on the page
  useEffect(() => {
    const unlock = () => {
      if (enabled) {
        getAudioNodes();
      }
    };
    window.addEventListener("pointerdown", unlock, { passive: true, once: true });
    window.addEventListener("keydown", unlock, { passive: true, once: true });
    return () => {
      window.removeEventListener("pointerdown", unlock);
      window.removeEventListener("keydown", unlock);
    };
  }, [enabled, getAudioNodes]);

  const scheduleVoice = useCallback(
    (
      nodes: { ctx: AudioContext; out: AudioNode },
      freqStart: number,
      freqEnd: number,
      duration: number,
      type: OscillatorType,
      peakGain: number,
      delay = 0
    ) => {
      const { ctx, out } = nodes;
      const start = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const filter = ctx.createBiquadFilter();

      osc.type = type;
      osc.frequency.setValueAtTime(freqStart, start);
      if (freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(40, freqEnd), start + duration);
      }

      filter.type = "lowpass";
      filter.frequency.setValueAtTime(Math.min(7200, Math.max(freqStart, freqEnd) * 4.5), start);

      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(peakGain, start + 0.008);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(out);

      osc.start(start);
      osc.stop(start + duration + 0.025);
    },
    []
  );

  const playTone = useCallback(
    (freq: number, duration = 0.12, type: OscillatorType = "triangle", peakGain = 0.24, delay = 0) => {
      if (!enabled) return;
      const nodes = getAudioNodes();
      if (!nodes) return;
      scheduleVoice(nodes, freq, freq, duration, type, peakGain, delay);
    },
    [enabled, getAudioNodes, scheduleVoice]
  );

  const playImmediateFeedback = useCallback(
    (turningOn: boolean) => {
      const nodes = getAudioNodes();
      if (!nodes) return;
      const notes = turningOn ? [440, 659.25, 880] : [523.25, 349.23];
      notes.forEach((freq, idx) => {
        scheduleVoice(nodes, freq, freq, 0.13, "triangle", 0.24, idx * 0.055);
      });
    },
    [getAudioNodes, scheduleVoice]
  );

  const setEnabled = useCallback(
    (next: boolean) => {
      setEnabledState(next);
      try {
        window.localStorage.setItem(STORAGE_KEY, String(next));
      } catch {
        // Ignore storage errors
      }
      playImmediateFeedback(next);
    },
    [playImmediateFeedback]
  );

  const toggle = useCallback(() => {
    setEnabled(!enabled);
  }, [enabled, setEnabled]);

  const playClick = useCallback(() => {
    if (!enabled) return;
    const nodes = getAudioNodes();
    if (!nodes) return;
    scheduleVoice(nodes, 980, 480, 0.065, "triangle", 0.26, 0);
    scheduleVoice(nodes, 1480, 1120, 0.045, "sine", 0.14, 0);
  }, [enabled, getAudioNodes, scheduleVoice]);

  const playTabSwitch = useCallback(() => {
    if (!enabled) return;
    const nodes = getAudioNodes();
    if (!nodes) return;
    scheduleVoice(nodes, 523.25, 523.25, 0.08, "triangle", 0.24, 0);
    scheduleVoice(nodes, 783.99, 880, 0.11, "sine", 0.22, 0.038);
  }, [enabled, getAudioNodes, scheduleVoice]);

  const playPhaseShift = useCallback(
    (index = 0) => {
      if (!enabled) return;
      const nodes = getAudioNodes();
      if (!nodes) return;
      const scale = [392.0, 440.0, 523.25, 659.25];
      const base = scale[Math.abs(index) % scale.length];
      scheduleVoice(nodes, base, base, 0.12, "triangle", 0.25, 0);
      scheduleVoice(nodes, base * 1.5, base * 1.5, 0.16, "sine", 0.2, 0.048);
    },
    [enabled, getAudioNodes, scheduleVoice]
  );

  const playManifoldMode = useCallback(
    (mode: string) => {
      if (!enabled) return;
      const nodes = getAudioNodes();
      if (!nodes) return;
      const map: Record<string, [number, number]> = {
        kmeans: [329.63, 493.88],
        softmax: [392.0, 587.33],
        montecarlo: [440.0, 659.25]
      };
      const [a, b] = map[mode] || [392.0, 523.25];
      scheduleVoice(nodes, a, a * 1.02, 0.14, "triangle", 0.26, 0);
      scheduleVoice(nodes, b, b, 0.19, "sine", 0.22, 0.045);
    },
    [enabled, getAudioNodes, scheduleVoice]
  );

  const playManifoldDrag = useCallback(() => {
    if (!enabled) return;
    const now = performance.now();
    if (now - lastDragAtRef.current < 120) return;
    lastDragAtRef.current = now;
    const nodes = getAudioNodes();
    if (!nodes) return;
    const pitch = 360 + ((now * 0.45) % 340);
    scheduleVoice(nodes, pitch, pitch * 1.15, 0.055, "sine", 0.14, 0);
  }, [enabled, getAudioNodes, scheduleVoice]);

  const playSimulatePulse = useCallback(() => {
    if (!enabled) return;
    const nodes = getAudioNodes();
    if (!nodes) return;
    scheduleVoice(nodes, 349.23, 392.0, 0.09, "triangle", 0.24, 0);
    scheduleVoice(nodes, 440.0, 493.88, 0.09, "triangle", 0.24, 0.055);
    scheduleVoice(nodes, 587.33, 659.25, 0.12, "sine", 0.24, 0.11);
  }, [enabled, getAudioNodes, scheduleVoice]);

  const playSimulateResolve = useCallback(
    (favorite: "teamA" | "draw" | "teamB") => {
      if (!enabled) return;
      const nodes = getAudioNodes();
      if (!nodes) return;
      const chords: Record<"teamA" | "draw" | "teamB", number[]> = {
        teamA: [523.25, 659.25, 783.99],
        draw: [440.0, 554.37, 659.25],
        teamB: [493.88, 622.25, 739.99]
      };
      chords[favorite].forEach((freq, idx) => {
        scheduleVoice(nodes, freq, freq, 0.26, "triangle", 0.22, idx * 0.048);
      });
    },
    [enabled, getAudioNodes, scheduleVoice]
  );

  const value = useMemo<SfxContextValue>(
    () => ({
      enabled,
      setEnabled,
      toggle,
      playClick,
      playTabSwitch,
      playPhaseShift,
      playManifoldMode,
      playManifoldDrag,
      playSimulatePulse,
      playSimulateResolve,
      playTone
    }),
    [
      enabled,
      setEnabled,
      toggle,
      playClick,
      playTabSwitch,
      playPhaseShift,
      playManifoldMode,
      playManifoldDrag,
      playSimulatePulse,
      playSimulateResolve,
      playTone
    ]
  );

  return <SfxContext.Provider value={value}>{children}</SfxContext.Provider>;
}

export function useSfx(): SfxContextValue {
  const ctx = useContext(SfxContext);
  if (!ctx) {
    return {
      enabled: false,
      setEnabled: () => {},
      toggle: () => {},
      playClick: () => {},
      playTabSwitch: () => {},
      playPhaseShift: () => {},
      playManifoldMode: () => {},
      playManifoldDrag: () => {},
      playSimulatePulse: () => {},
      playSimulateResolve: () => {},
      playTone: () => {}
    };
  }
  return ctx;
}

export function SfxToggle() {
  const { enabled, toggle } = useSfx();

  return (
    <button
      type="button"
      onClick={toggle}
      aria-pressed={enabled}
      aria-label={enabled ? "Desactivar diseño sonoro (SFX)" : "Activar diseño sonoro (SFX)"}
      title={enabled ? "SFX activo: clic para silenciar" : "Activar micro-sonidos de interfaz (Web Audio SFX)"}
      className={`inline-flex min-h-9 items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-[11px] font-bold tracking-wide transition ${
        enabled
          ? "border-blue-400 bg-blue-600 text-white shadow-sm"
          : "border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 hover:text-slate-900"
      }`}
    >
      {enabled ? <Volume2 className="h-3.5 w-3.5 text-white" /> : <VolumeX className="h-3.5 w-3.5 text-slate-400" />}
      <span className="data-mono">SFX: {enabled ? "ON" : "OFF"}</span>
    </button>
  );
}
