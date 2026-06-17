"use client";

import { useEffect, useState } from "react";
import { ALargeSmall, Contrast, Moon, Sun } from "lucide-react";
import { clsx } from "clsx";

type Theme = "dark" | "light";
type FontSize = "normal" | "large";

const THEME_KEY = "draft_analytica_theme";
const CONTRAST_KEY = "draft_analytica_high_contrast";
const FONT_SIZE_KEY = "draft_analytica_font_size";

export function AccessibilityControls({ compact = false }: { compact?: boolean }) {
  const [theme, setTheme] = useState<Theme>("dark");
  const [highContrast, setHighContrast] = useState(false);
  const [fontSize, setFontSize] = useState<FontSize>("normal");

  useEffect(() => {
    const storedTheme = window.localStorage.getItem(THEME_KEY) === "light" ? "light" : "dark";
    const storedContrast = window.localStorage.getItem(CONTRAST_KEY) === "true";
    const storedFontSize = window.localStorage.getItem(FONT_SIZE_KEY) === "large" ? "large" : "normal";
    setTheme(storedTheme);
    setHighContrast(storedContrast);
    setFontSize(storedFontSize);
    applyAccessibility(storedTheme, storedContrast, storedFontSize);
  }, []);

  function updateTheme(next: Theme) {
    setTheme(next);
    window.localStorage.setItem(THEME_KEY, next);
    applyAccessibility(next, highContrast, fontSize);
  }

  function updateContrast(next: boolean) {
    setHighContrast(next);
    window.localStorage.setItem(CONTRAST_KEY, String(next));
    applyAccessibility(theme, next, fontSize);
  }

  function updateFontSize(next: FontSize) {
    setFontSize(next);
    window.localStorage.setItem(FONT_SIZE_KEY, next);
    applyAccessibility(theme, highContrast, next);
  }

  const buttonClass = clsx(
    "inline-flex shrink-0 items-center justify-center border border-line bg-command-950/75 text-slate-200 transition hover:border-cyan-300/70 hover:text-white",
    compact ? "h-8 w-8 rounded-lg" : "h-9 w-9 rounded-xl"
  );

  return (
    <div className="inline-flex items-center gap-1 rounded-xl border border-line bg-command-900/80 p-1" role="group" aria-label="Opciones de accesibilidad">
      <button
        type="button"
        className={buttonClass}
        onClick={() => updateTheme(theme === "dark" ? "light" : "dark")}
        aria-label={theme === "dark" ? "Activar tema claro" : "Activar tema oscuro"}
        title={theme === "dark" ? "Tema claro" : "Tema oscuro"}
      >
        {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
      </button>
      <button
        type="button"
        className={clsx(buttonClass, highContrast && "border-cyan-300 bg-cyan-400/15 text-cyan-100")}
        onClick={() => updateContrast(!highContrast)}
        aria-pressed={highContrast}
        aria-label="Alternar alto contraste"
        title="Alto contraste"
      >
        <Contrast className="h-4 w-4" />
      </button>
      <button
        type="button"
        className={clsx(buttonClass, fontSize === "large" && "border-cyan-300 bg-cyan-400/15 text-cyan-100")}
        onClick={() => updateFontSize(fontSize === "large" ? "normal" : "large")}
        aria-pressed={fontSize === "large"}
        aria-label="Alternar tamaño de texto grande"
        title="Tamaño de texto"
      >
        <ALargeSmall className="h-4 w-4" />
      </button>
    </div>
  );
}

function applyAccessibility(theme: Theme, highContrast: boolean, fontSize: FontSize) {
  const root = document.documentElement;
  root.dataset.theme = theme;
  root.dataset.contrast = highContrast ? "high" : "normal";
  root.dataset.fontSize = fontSize;
}
