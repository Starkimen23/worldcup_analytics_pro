"use client";

import { useEffect, useState } from "react";
import { ALargeSmall, Contrast } from "lucide-react";
import { clsx } from "clsx";
import { useI18n } from "@/lib/i18n";

type FontSize = "normal" | "large";

const CONTRAST_KEY = "draft_analytica_high_contrast";
const FONT_SIZE_KEY = "draft_analytica_font_size";

export function AccessibilityControls({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  const [highContrast, setHighContrast] = useState(false);
  const [fontSize, setFontSize] = useState<FontSize>("normal");

  useEffect(() => {
    const storedContrast = window.localStorage.getItem(CONTRAST_KEY) === "true";
    const storedFontSize = window.localStorage.getItem(FONT_SIZE_KEY) === "large" ? "large" : "normal";
    setHighContrast(storedContrast);
    setFontSize(storedFontSize);
    applyAccessibility(storedContrast, storedFontSize);
  }, []);

  function updateContrast(next: boolean) {
    setHighContrast(next);
    window.localStorage.setItem(CONTRAST_KEY, String(next));
    applyAccessibility(next, fontSize);
  }

  function updateFontSize(next: FontSize) {
    setFontSize(next);
    window.localStorage.setItem(FONT_SIZE_KEY, next);
    applyAccessibility(highContrast, next);
  }

  const buttonClass = clsx(
    "inline-flex shrink-0 items-center justify-center border border-slate-200 bg-white text-slate-600 shadow-sm transition hover:border-blue-300 hover:text-slate-900",
    compact ? "h-8 w-8 rounded-lg" : "h-9 w-9 rounded-xl"
  );

  return (
    <div
      className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 p-1 shadow-sm"
      role="group"
      aria-label={t("accessibility.group")}
    >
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

function applyAccessibility(highContrast: boolean, fontSize: FontSize) {
  const root = document.documentElement;
  root.dataset.theme = "light";
  root.dataset.contrast = highContrast ? "high" : "normal";
  root.dataset.fontSize = fontSize;
}
