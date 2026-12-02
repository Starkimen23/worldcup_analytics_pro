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
  const [enabled, setEnabledState] = useState<boolean>(false);
  const ctxRef = useRef<AudioContext | null>(null);
  const lastDragAtRef = useRef<number>(0);

  useEffect(() => {
    try {
      const stored = window.localStorage.getItem(STORAGE_KEY);
      if (stored === "true") {
        setEnabledState(true);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const ensureAudioContext = useCallback((): AudioContext | null => {
    if (typeof window === "undefined") return null;
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return null;

    if (!ctxRef.current) {
      ctxRef.current = new AudioCtx();
    }
    if (ctxRef.current.state === "suspended") {
      ctxRef.current.resume().catch(() => {});
    }
    return ctxRef.current;
  }, []);

  const playTone = useCallback(
    (freq: number, duration = 0.08, type: OscillatorType = "sine", peakGain = 0.04, delay = 0) => {
      if (!enabled) return;
      const ctx = ensureAudioContext();
      if (!ctx) return;

      const start = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const filter = ctx.createBiquadFilter();

      osc.type = type;
      osc.frequency.setValueAtTime(freq, start);

      filter.type = "lowpass";
      filter.frequency.setValueAtTime(Math.min(4800, freq * 3.5), start);

      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(peakGain, start + 0.012);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(ctx.destination);

      osc.start(start);
      osc.stop(start + duration + 0.02);
    },
    [enabled, ensureAudioContext]
  );

  const playImmediateFeedback = useCallback(
    (turningOn: boolean) => {
      const ctx = ensureAudioContext();
      if (!ctx) return;
      const now = ctx.currentTime;
      const notes = turningOn ? [440, 659.25] : [523.25, 349.23];
      notes.forEach((freq, idx) => {
        const start = now + idx * 0.055;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(freq, start);
        gain.gain.setValueAtTime(0.0001, start);
        gain.gain.exponentialRampToValueAtTime(0.038, start + 0.01);
        gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.11);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(start);
        osc.stop(start + 0.12);
      });
    },
    [ensureAudioContext]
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
    playTone(720, 0.045, "triangle", 0.028);
  }, [playTone]);

  const playTabSwitch = useCallback(() => {
    playTone(523.25, 0.055, "sine", 0.026, 0);
    playTone(783.99, 0.075, "triangle", 0.022, 0.032);
  }, [playTone]);

  const playPhaseShift = useCallback(
    (index = 0) => {
      const scale = [392.0, 440.0, 523.25, 659.25];
      const base = scale[Math.abs(index) % scale.length];
      playTone(base, 0.09, "sine", 0.032, 0);
      playTone(base * 1.5, 0.12, "triangle", 0.02, 0.045);
    },
    [playTone]
  );

  const playManifoldMode = useCallback(
    (mode: string) => {
      const map: Record<string, [number, number]> = {
        kmeans: [329.63, 493.88],
        softmax: [392.0, 587.33],
        montecarlo: [440.0, 659.25]
      };
      const [a, b] = map[mode] || [392.0, 523.25];
      playTone(a, 0.11, "sine", 0.03, 0);
      playTone(b, 0.14, "triangle", 0.024, 0.04);
    },
    [playTone]
  );

  const playManifoldDrag = useCallback(() => {
    if (!enabled) return;
    const now = performance.now();
    if (now - lastDragAtRef.current < 190) return;
    lastDragAtRef.current = now;
    const pitch = 300 + ((now * 0.37) % 240);
    playTone(pitch, 0.038, "sine", 0.014);
  }, [enabled, playTone]);

  const playSimulatePulse = useCallback(() => {
    playTone(349.23, 0.07, "sine", 0.03, 0);
    playTone(440.0, 0.07, "sine", 0.028, 0.055);
    playTone(587.33, 0.09, "triangle", 0.026, 0.11);
  }, [playTone]);

  const playSimulateResolve = useCallback(
    (favorite: "teamA" | "draw" | "teamB") => {
      const chords: Record<"teamA" | "draw" | "teamB", number[]> = {
        teamA: [523.25, 659.25, 783.99],
        draw: [440.0, 554.37, 659.25],
        teamB: [493.88, 622.25, 739.99]
      };
      chords[favorite].forEach((freq, idx) => {
        playTone(freq, 0.18, "triangle", 0.026, idx * 0.045);
      });
    },
    [playTone]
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
          ? "border-blue-300 bg-blue-50 text-blue-700 shadow-sm"
          : "border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 hover:text-slate-900"
      }`}
    >
      {enabled ? <Volume2 className="h-3.5 w-3.5 text-blue-600" /> : <VolumeX className="h-3.5 w-3.5 text-slate-400" />}
      <span className="data-mono">SFX: {enabled ? "ON" : "OFF"}</span>
    </button>
  );
}
