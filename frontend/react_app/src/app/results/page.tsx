"use client";

import { useEffect, useMemo, useState } from "react";
import { CalendarCheck, Clock, MapPin } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Skeleton } from "@/components/ui/Skeleton";
import { getWc2026Results, type Wc2026ResultMatch } from "@/lib/api";
import { safeValue } from "@/lib/formatters";
import { useI18n } from "@/lib/i18n";

export default function ResultsPage() {
  const { t, language } = useI18n();
  const [matches, setMatches] = useState<Wc2026ResultMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [disclaimer, setDisclaimer] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    getWc2026Results()
      .then((payload) => {
        setMatches(payload.matches || []);
        setDisclaimer(payload.disclaimer || null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : t("results.error")))
      .finally(() => setLoading(false));
  }, [t]);

  const grouped = useMemo(() => groupMatches(matches), [matches]);

  return (
    <div className="space-y-8">
      <PageHeader badge={t("results.badge")} title={t("results.title")} subtitle={t("results.subtitle")} />

      {error ? <Alert title={t("results.error")} kind="error">{error}</Alert> : null}
      {disclaimer ? <Alert title={t("results.refreshTitle")} kind="info">{disclaimer}</Alert> : null}

      {loading ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {Array.from({ length: 6 }).map((_, index) => (
            <Skeleton key={index} className="h-36 rounded-2xl" />
          ))}
        </div>
      ) : null}

      {!loading && !matches.length ? <Alert title={t("results.empty")}>{t("results.subtitle")}</Alert> : null}

      {!loading && matches.length ? (
        <div className="space-y-6">
          {grouped.map((group) => (
            <Card key={group.title}>
              <CardHeader
                title={group.title}
                subtitle={`${group.matches.length} ${language === "en" ? "matches" : "partidos"}`}
                action={<Badge variant="blue">{group.kind}</Badge>}
              />
              <div className="grid gap-3 lg:grid-cols-2">
                {group.matches.map((match) => (
                  <ResultCard key={`${match.match_id}-${match.home_team}-${match.away_team}`} match={match} />
                ))}
              </div>
            </Card>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function ResultCard({ match }: { match: Wc2026ResultMatch }) {
  const { t } = useI18n();
  const status = String(match.status || "pending");
  const badgeVariant = status === "final" ? "green" : status === "live" ? "gold" : "slate";
  const score = match.score || (status === "pending" ? t("common.pending") : "-");
  const advanced = match.advanced_stats || {};
  const advancedRows = Object.entries(advanced).filter(([, value]) => value !== null && value !== undefined && value !== "");

  return (
    <article className="rounded-2xl border border-line bg-white/[0.035] p-4">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">
            {safeValue(match.group_name || match.phase)}
          </p>
          <p className="mt-1 text-sm text-slate-400">{safeValue(match.date)} {match.time ? `· ${match.time}` : ""}</p>
        </div>
        <Badge variant={badgeVariant}>{match.status_label || t(`common.${status}`, status)}</Badge>
      </div>

      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3">
        <p className="min-w-0 truncate text-right text-base font-black text-white">{match.home_team}</p>
        <div className="rounded-xl border border-cyan-300/20 bg-command-950 px-3 py-2 text-center text-lg font-black text-cyan-100">
          {score}
        </div>
        <p className="min-w-0 truncate text-base font-black text-white">{match.away_team}</p>
      </div>

      {match.home_scorers || match.away_scorers ? (
        <div className="mt-3 grid gap-3 rounded-xl border border-line bg-white/[0.025] p-3 text-xs text-slate-300 sm:grid-cols-2">
          <ScorersBlock team={match.home_team} scorers={match.home_scorers} align="right" />
          <ScorersBlock team={match.away_team} scorers={match.away_scorers} />
        </div>
      ) : null}

      <div className="mt-4 grid gap-2 text-xs text-slate-400 sm:grid-cols-2">
        <span className="inline-flex items-center gap-2">
          <CalendarCheck className="h-3.5 w-3.5 text-cyan-200" />
          {safeValue(match.phase)}
        </span>
        <span className="inline-flex items-center gap-2">
          <MapPin className="h-3.5 w-3.5 text-cyan-200" />
          {safeValue(match.venue || match.stadium)}
        </span>
        <span className="inline-flex items-center gap-2">
          <Clock className="h-3.5 w-3.5 text-cyan-200" />
          {safeValue(match.updated_at, "Sin actualización")}
        </span>
      </div>

      {advancedRows.length ? (
        <div className="mt-4 flex flex-wrap gap-2">
          {advancedRows.slice(0, 4).map(([key, value]) => (
            <span key={key} className="rounded-full border border-line bg-white/[0.04] px-3 py-1 text-xs text-slate-300">
              {key}: {String(value)}
            </span>
          ))}
        </div>
      ) : null}
    </article>
  );
}

function ScorersBlock({ team, scorers, align = "left" }: { team: string; scorers?: string | null; align?: "left" | "right" }) {
  if (!scorers) return <div className="hidden sm:block" />;
  return (
    <div className={align === "right" ? "text-right" : "text-left"}>
      <p className="truncate text-[11px] font-bold uppercase tracking-[0.14em] text-slate-500">{team}</p>
      <p className="mt-1 leading-5 text-slate-200">{scorers}</p>
    </div>
  );
}

function groupMatches(matches: Wc2026ResultMatch[]) {
  const buckets = [
    { kind: "Live", title: "En vivo / Live", matches: matches.filter((match) => match.status === "live") },
    { kind: "Final", title: "Finalizados / Final", matches: matches.filter((match) => match.status === "final") },
    { kind: "Pending", title: "Pendientes / Pending", matches: matches.filter((match) => match.status !== "live" && match.status !== "final") }
  ];
  return buckets.filter((bucket) => bucket.matches.length);
}
