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
        "inline-flex items-center gap-1 rounded-xl border border-line bg-command-850/90 p-1 text-xs font-bold text-[rgb(var(--muted))] shadow-sm",
        compact ? "min-h-9" : "min-h-10"
      )}
      aria-label={t("language.label")}
    >
      <Languages className="ml-2 h-4 w-4 text-blue-700" />
      {options.map((option) => (
        <button
          key={option}
          type="button"
          onClick={() => setLanguage(option)}
          className={clsx(
            "rounded-lg px-2 py-1 transition",
            language === option ? "bg-blue-600 text-white" : "hover:bg-command-900 hover:text-[rgb(var(--ink))]"
          )}
        >
          {t(`language.${option}`)}
        </button>
      ))}
    </div>
  );
}
