"use client";

import { BookOpen, Database, Gauge, ShieldAlert } from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { useI18n } from "@/lib/i18n";

const terms = [
  {
    term: "xG",
    definitionKey: "model.xg",
    icon: Gauge
  },
  {
    term: "Elo",
    definitionKey: "model.elo",
    icon: BookOpen
  },
  {
    term: "Índice estimado",
    definitionKey: "model.index",
    icon: Database
  },
  {
    term: "Incertidumbre",
    definitionKey: "model.uncertainty",
    icon: ShieldAlert
  }
];

export function ModelContextPanel({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <Card>
      <CardHeader
        title={t("model.title")}
        subtitle={t("model.subtitle")}
      />
      <div className={compact ? "grid gap-4 md:grid-cols-2" : "grid gap-5 md:grid-cols-2 xl:grid-cols-4"}>
        {terms.map(({ term, definitionKey, icon: Icon }) => (
          <section key={term} className="border-l-2 border-cyan-400/45 pl-3">
            <div className="flex items-center gap-2">
              <Icon className="h-4 w-4 text-cyan-200" />
              <h4 className="text-sm font-bold text-white">{term}</h4>
            </div>
            <p className="mt-2 text-sm leading-6 text-slate-300">{t(definitionKey)}</p>
          </section>
        ))}
      </div>
      <details className="mt-5 border-t border-line pt-4 text-sm text-slate-300">
        <summary className="cursor-pointer font-semibold text-cyan-100">{t("model.sourcesTitle")}</summary>
        <p className="mt-3 leading-6">
          {t("model.sourcesBody")}
        </p>
      </details>
    </Card>
  );
}
