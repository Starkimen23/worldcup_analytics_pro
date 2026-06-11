"use client";

import { clsx } from "clsx";
import { Languages } from "lucide-react";
import { useI18n, type Language } from "@/lib/i18n";

export function LanguageToggle({ compact = false }: { compact?: boolean }) {
  const { language, setLanguage, t } = useI18n();
  const options: Language[] = ["es", "en"];

  return (
    <div
      className={clsx(
        "inline-flex items-center gap-1 rounded-xl border border-line bg-white/[0.04] p-1 text-xs font-bold text-slate-300",
        compact ? "min-h-9" : "min-h-10"
      )}
      aria-label={t("language.label")}
    >
      <Languages className="ml-2 h-4 w-4 text-cyan-200" />
      {options.map((option) => (
        <button
          key={option}
          type="button"
          onClick={() => setLanguage(option)}
          className={clsx(
            "rounded-lg px-2 py-1 transition",
            language === option ? "bg-cyan-400/15 text-cyan-100" : "hover:bg-white/[0.08] hover:text-white"
          )}
        >
          {t(`language.${option}`)}
        </button>
      ))}
    </div>
  );
}
