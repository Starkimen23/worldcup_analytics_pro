"use client";

import { useEffect, useState } from "react";
import { ALargeSmall, Contrast, Moon, Sun } from "lucide-react";
import { clsx } from "clsx";
import { useI18n } from "@/lib/i18n";

type Theme = "dark" | "light";
type FontSize = "normal" | "large";

const THEME_KEY = "draft_analytica_theme";
const CONTRAST_KEY = "draft_analytica_high_contrast";
const FONT_SIZE_KEY = "draft_analytica_font_size";

export function AccessibilityControls({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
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
    "inline-flex shrink-0 items-center justify-center border border-line bg-command-850/90 text-[rgb(var(--muted))] shadow-sm transition hover:border-blue-500/30 hover:text-[rgb(var(--ink))]",
    compact ? "h-8 w-8 rounded-lg" : "h-9 w-9 rounded-xl"
  );

  return (
    <div className="inline-flex items-center gap-1 rounded-xl border border-line bg-command-850/90 p-1 shadow-sm backdrop-blur-xl" role="group" aria-label={t("accessibility.group")}>
      <button
        type="button"
        className={buttonClass}
        onClick={() => updateTheme(theme === "dark" ? "light" : "dark")}
        aria-label={theme === "dark" ? t("accessibility.light") : t("accessibility.dark")}
        title={theme === "dark" ? t("accessibility.light") : t("accessibility.dark")}
      >
        {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
      </button>
      <button
        type="button"
        className={clsx(buttonClass, highContrast && "border-blue-500 bg-blue-50 text-blue-700")}
        onClick={() => updateContrast(!highContrast)}
        aria-pressed={highContrast}
        aria-label={t("accessibility.contrast")}
        title={t("accessibility.contrast")}
      >
        <Contrast className="h-4 w-4" />
      </button>
      <button
        type="button"
        className={clsx(buttonClass, fontSize === "large" && "border-blue-500 bg-blue-50 text-blue-700")}
        onClick={() => updateFontSize(fontSize === "large" ? "normal" : "large")}
        aria-pressed={fontSize === "large"}
        aria-label={t("accessibility.fontSize")}
        title={t("accessibility.fontSize")}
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
