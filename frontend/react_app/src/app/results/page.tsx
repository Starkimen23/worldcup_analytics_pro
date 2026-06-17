"use client";

import { useEffect, useMemo, useState } from "react";
import { CalendarCheck, Clock, MapPin, RotateCcw, Search } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { getWc2026Results, type Wc2026ResultMatch } from "@/lib/api";
import { safeValue } from "@/lib/formatters";
import { useI18n } from "@/lib/i18n";

const RESULTS_BATCH_SIZE = 24;

export default function ResultsPage() {
  const { t, language } = useI18n();
  const [matches, setMatches] = useState<Wc2026ResultMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [disclaimer, setDisclaimer] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [groupFilter, setGroupFilter] = useState("");
  const [teamFilter, setTeamFilter] = useState("");
  const [visibleCount, setVisibleCount] = useState(RESULTS_BATCH_SIZE);

  useEffect(() => {
    const requestedTeam = new URLSearchParams(window.location.search).get("team");
    if (requestedTeam) setTeamFilter(requestedTeam);
  }, []);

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

  const dedupedMatches = useMemo(() => deduplicateMatches(matches), [matches]);
  const groups = useMemo(() => uniqueValues(dedupedMatches.map((match) => match.group_name)), [dedupedMatches]);
  const teams = useMemo(() => uniqueValues(dedupedMatches.flatMap((match) => [match.home_team, match.away_team])), [dedupedMatches]);
  const filteredMatches = useMemo(() => {
    const normalizedSearch = normalize(search);
    return dedupedMatches.filter((match) => {
      const matchesSearch = !normalizedSearch || normalize(
        `${match.home_team} ${match.away_team} ${match.group_name || ""} ${match.venue || match.stadium || ""}`
      ).includes(normalizedSearch);
      return matchesSearch
        && (!statusFilter || normalizeStatus(match.status) === statusFilter)
        && (!groupFilter || match.group_name === groupFilter)
        && (!teamFilter || match.home_team === teamFilter || match.away_team === teamFilter);
    });
  }, [dedupedMatches, groupFilter, search, statusFilter, teamFilter]);
  const visibleMatches = useMemo(() => filteredMatches.slice(0, visibleCount), [filteredMatches, visibleCount]);
  const grouped = useMemo(() => groupMatches(visibleMatches, t), [t, visibleMatches]);

  useEffect(() => {
    setVisibleCount(RESULTS_BATCH_SIZE);
  }, [groupFilter, search, statusFilter, teamFilter]);

  return (
    <div className="space-y-8">
      <PageHeader badge={t("results.badge")} title={t("results.title")} subtitle={t("results.subtitle")} />

      {error ? <Alert title={t("results.error")} kind="error">{error}</Alert> : null}
      {disclaimer ? <Alert title={t("results.refreshTitle")} kind="info">{disclaimer}</Alert> : null}

      {!loading && dedupedMatches.length ? (
        <Card>
          <CardHeader
            title={language === "en" ? "Find a match" : "Encuentra un partido"}
            subtitle={`${filteredMatches.length} ${language === "en" ? "of" : "de"} ${dedupedMatches.length} ${t("results.uniqueMatches")}`}
          />
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1.4fr_1fr_1fr_1fr_auto]">
            <label className="relative">
              <span className="sr-only">{language === "en" ? "Search match" : "Buscar partido"}</span>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <Input value={search} onChange={(event) => setSearch(event.target.value)} className="pl-9" placeholder={language === "en" ? "Team, group or venue" : "Selección, grupo o sede"} />
            </label>
            <Select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label={language === "en" ? "Filter by status" : "Filtrar por estado"}>
              <option value="">{language === "en" ? "All statuses" : "Todos los estados"}</option>
              <option value="live">{t("common.live")}</option>
              <option value="final">{t("common.final")}</option>
              <option value="pending">{t("common.pending")}</option>
            </Select>
            <Select value={groupFilter} onChange={(event) => setGroupFilter(event.target.value)} aria-label={language === "en" ? "Filter by group" : "Filtrar por grupo"}>
              <option value="">{language === "en" ? "All groups" : "Todos los grupos"}</option>
              {groups.map((group) => <option key={group} value={group}>{group}</option>)}
            </Select>
            <Select value={teamFilter} onChange={(event) => setTeamFilter(event.target.value)} aria-label={language === "en" ? "Filter by team" : "Filtrar por selección"}>
              <option value="">{language === "en" ? "All teams" : "Todas las selecciones"}</option>
              {teams.map((team) => <option key={team} value={team}>{team}</option>)}
            </Select>
            <Button variant="secondary" onClick={() => { setSearch(""); setStatusFilter(""); setGroupFilter(""); setTeamFilter(""); }}>
              <RotateCcw className="h-4 w-4" />
              {t("common.reset")}
            </Button>
          </div>
        </Card>
      ) : null}

      {loading ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {Array.from({ length: 6 }).map((_, index) => <Skeleton key={index} className="h-36 rounded-lg" />)}
        </div>
      ) : null}

      {!loading && !dedupedMatches.length ? <Alert title={t("results.empty")}>{t("results.subtitle")}</Alert> : null}
      {!loading && dedupedMatches.length && !filteredMatches.length ? (
        <Alert title={language === "en" ? "No matching fixtures" : "No hay partidos con estos filtros"}>
          {language === "en" ? "Try clearing one or more filters." : "Prueba limpiando uno o más filtros."}
        </Alert>
      ) : null}

      {!loading && filteredMatches.length ? (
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
                  <ResultCard key={matchIdentity(match)} match={match} />
                ))}
              </div>
            </Card>
          ))}
          {visibleMatches.length < filteredMatches.length ? (
            <div className="flex flex-col items-center gap-3 rounded-lg border border-line bg-white/[0.025] p-4 text-center">
              <p className="text-sm text-slate-300" aria-live="polite">
                {t("results.showing")} {visibleMatches.length} {language === "en" ? "of" : "de"} {filteredMatches.length}
              </p>
              <Button variant="secondary" onClick={() => setVisibleCount((count) => count + RESULTS_BATCH_SIZE)}>
                {t("common.loadMore")}
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function ResultCard({ match }: { match: Wc2026ResultMatch }) {
  const { t, language } = useI18n();
  const status = normalizeStatus(match.status);
  const badgeVariant = status === "final" ? "green" : status === "live" ? "gold" : "slate";
  const score = match.score || (status === "pending" ? t("common.pending") : "-");
  const advancedRows = Object.entries(match.advanced_stats || {}).filter(([, value]) => value !== null && value !== undefined && value !== "");

  return (
    <article className="rounded-lg border border-line bg-white/[0.035] p-4">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">
            {safeValue(match.group_name || match.phase, language === "en" ? "Group pending" : "Grupo por confirmar")}
          </p>
          <p className="mt-1 text-sm text-slate-300">{formatMatchDate(match.date, language)} {match.time ? `· ${match.time}` : ""}</p>
        </div>
        <Badge variant={badgeVariant}>{t(`common.${status}`, status)}</Badge>
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-3">
        <p className="min-w-0 break-words text-right text-base font-black text-white">{match.home_team}</p>
        <div className="min-w-16 rounded-lg border border-cyan-300/20 bg-command-950 px-3 py-2 text-center text-lg font-black text-cyan-100">{score}</div>
        <p className="min-w-0 break-words text-base font-black text-white">{match.away_team}</p>
      </div>

      {match.home_scorers || match.away_scorers ? (
        <div className="mt-3 grid gap-3 rounded-lg border border-line bg-white/[0.025] p-3 text-xs text-slate-300 sm:grid-cols-2">
          <ScorersBlock team={match.home_team} scorers={match.home_scorers} align="right" />
          <ScorersBlock team={match.away_team} scorers={match.away_scorers} />
        </div>
      ) : null}

      <div className="mt-4 grid gap-2 text-xs text-slate-300 sm:grid-cols-2">
        <span className="inline-flex items-center gap-2"><CalendarCheck className="h-3.5 w-3.5 text-cyan-200" />{safeValue(match.phase, language === "en" ? "Stage pending" : "Fase por confirmar")}</span>
        <span className="inline-flex items-center gap-2"><MapPin className="h-3.5 w-3.5 text-cyan-200" />{safeValue(match.venue || match.stadium, language === "en" ? "Venue pending" : "Sede por confirmar")}</span>
        <span className="inline-flex items-center gap-2"><Clock className="h-3.5 w-3.5 text-cyan-200" />{safeValue(match.updated_at, language === "en" ? "No update timestamp" : "Sin fecha de actualización")}</span>
      </div>

      {advancedRows.length ? (
        <div className="mt-4 flex flex-wrap gap-2">
          {advancedRows.slice(0, 4).map(([key, value]) => (
            <span key={key} className="rounded-full border border-line bg-white/[0.04] px-3 py-1 text-xs text-slate-300">{humanizeKey(key)}: {String(value)}</span>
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
      <p className="break-words text-[11px] font-bold uppercase tracking-[0.14em] text-slate-500">{team}</p>
      <p className="mt-1 leading-5 text-slate-200">{scorers}</p>
    </div>
  );
}

function groupMatches(matches: Wc2026ResultMatch[], t: (key: string, fallback?: string) => string) {
  const buckets = [
    { kind: t("common.live"), title: t("results.liveSection", "En vivo"), ascending: false, matches: matches.filter((match) => normalizeStatus(match.status) === "live") },
    { kind: t("common.final"), title: t("results.finalSection", "Finalizados"), ascending: false, matches: matches.filter((match) => normalizeStatus(match.status) === "final") },
    { kind: t("common.pending"), title: t("results.pendingSection", "Pendientes"), ascending: true, matches: matches.filter((match) => normalizeStatus(match.status) === "pending") }
  ];
  return buckets
    .map((bucket) => ({ ...bucket, matches: [...bucket.matches].sort((a, b) => compareMatchDates(a, b, bucket.ascending)) }))
    .filter((bucket) => bucket.matches.length);
}

function deduplicateMatches(matches: Wc2026ResultMatch[]) {
  const unique = new Map<string, Wc2026ResultMatch>();
  matches.forEach((match) => {
    const key = matchIdentity(match);
    const existing = unique.get(key);
    if (!existing || matchQuality(match) > matchQuality(existing)) unique.set(key, match);
  });
  return Array.from(unique.values());
}

function matchIdentity(match: Wc2026ResultMatch) {
  const teams = [normalize(match.home_team), normalize(match.away_team)].sort();
  return [normalize(match.group_name || match.phase), ...teams].join("|");
}

function matchQuality(match: Wc2026ResultMatch) {
  const statusScore = normalizeStatus(match.status) === "final" ? 30 : normalizeStatus(match.status) === "live" ? 20 : 10;
  return statusScore
    + Number(match.home_score !== null && match.home_score !== undefined)
    + Number(Boolean(match.date || match.datetime))
    + Number(Boolean(match.venue || match.stadium))
    + Number(Boolean(match.home_scorers || match.away_scorers));
}

function normalizeStatus(status?: string | null) {
  const normalized = normalize(status);
  if (["final", "finished", "ft", "finalizado"].includes(normalized)) return "final";
  if (["live", "in progress", "en vivo"].includes(normalized)) return "live";
  return "pending";
}

function compareMatchDates(a: Wc2026ResultMatch, b: Wc2026ResultMatch, ascending: boolean) {
  const aTime = Date.parse(String(a.datetime || a.date || ""));
  const bTime = Date.parse(String(b.datetime || b.date || ""));
  const safeA = Number.isFinite(aTime) ? aTime : Number.MAX_SAFE_INTEGER;
  const safeB = Number.isFinite(bTime) ? bTime : Number.MAX_SAFE_INTEGER;
  return ascending ? safeA - safeB : safeB - safeA;
}

function formatMatchDate(value: string | null | undefined, language: "es" | "en") {
  if (!value) return language === "en" ? "No date available" : "No hay fecha disponible";
  const parsed = new Date(`${value}T12:00:00`);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString(language === "en" ? "en-US" : "es-MX", { day: "numeric", month: "short", year: "numeric" });
}

function uniqueValues(values: Array<string | null | undefined>) {
  return Array.from(new Set(values.filter((value): value is string => Boolean(value)))).sort((a, b) => a.localeCompare(b, "es", { sensitivity: "base" }));
}

function humanizeKey(value: string) {
  return value.replace(/_/g, " ").replace(/^./, (letter) => letter.toUpperCase());
}

function normalize(value?: unknown) {
  return String(value ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
}
