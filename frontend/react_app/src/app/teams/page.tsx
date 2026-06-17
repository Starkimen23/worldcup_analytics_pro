"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ArrowRight, Search } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { MetricCard } from "@/components/cards/MetricCard";
import { Card, CardHeader } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { FavoriteTeamButton } from "@/components/teams/FavoriteTeamButton";
import { getOfficialGroups, getRankings, type RankingRow } from "@/lib/api";
import { adaptOfficialGroups, adaptRankings, attachGroupsToRankings, type UiOfficialGroup, type UiRankingRow } from "@/lib/adapters";
import { eurCompact, formatRank, num } from "@/lib/formatters";
import { coverageBadges, coverageFilterValue, profileFromRanking } from "@/lib/teamSignals";
import { useFavoriteTeams } from "@/lib/favorites";

type SortBy = "modelScore" | "marketValue" | "fifaRank" | "groupName";

export default function TeamsPage() {
  const [rows, setRows] = useState<RankingRow[]>([]);
  const [groups, setGroups] = useState<UiOfficialGroup[]>([]);
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState("Todos");
  const [confederation, setConfederation] = useState("Todas");
  const [coverage, setCoverage] = useState("Todas");
  const [sortBy, setSortBy] = useState<SortBy>("modelScore");
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { favorites, isFavorite, toggleFavorite } = useFavoriteTeams();

  useEffect(() => {
    Promise.all([getRankings(500, false), getOfficialGroups()])
      .then(([rankingPayload, groupPayload]) => {
        setRows(rankingPayload.rankings || []);
        setGroups(adaptOfficialGroups(groupPayload));
      })
      .catch((err) => setError(err.message));
  }, []);

  const rankings = useMemo(() => attachGroupsToRankings(adaptRankings(rows), groups), [rows, groups]);
  const groupOptions = useMemo(
    () => ["Todos", ...Array.from(new Set(rankings.map((row) => row.groupName).filter((value): value is string => Boolean(value))))],
    [rankings]
  );
  const confederationOptions = useMemo(
    () => ["Todas", ...Array.from(new Set(rankings.map((row) => row.confederation).filter((value): value is string => Boolean(value))))],
    [rankings]
  );
  const filtered = useMemo(() => {
    return rankings
      .filter((row) => row.teamName.toLowerCase().includes(query.toLowerCase()))
      .filter((row) => (group === "Todos" ? true : row.groupName === group))
      .filter((row) => (confederation === "Todas" ? true : row.confederation === confederation))
      .filter((row) => (coverage === "Todas" ? true : coverageFilterValue(profileFromRanking(row)) === coverage))
      .filter((row) => (!favoriteOnly ? true : isFavorite(row.teamName)))
      .sort((a, b) => compareTeams(a, b, sortBy));
  }, [confederation, coverage, favoriteOnly, group, isFavorite, query, rankings, sortBy]);

  const withMarket = rankings.filter((row) => profileFromRanking(row).hasMarketValue).length;
  const withXg = rankings.filter((row) => profileFromRanking(row).hasXg).length;

  return (
    <FeatureGate feature="teams_explorer">
      <div className="space-y-8">
        <PageHeader
          badge="Selecciones"
          title="Hub de Selecciones"
        subtitle="Explora selecciones por grupo, confederacion, cobertura, ranking de referencia, valor de plantilla y señales disponibles."
        />
        {error ? <Alert title="API no disponible" kind="error">{error}</Alert> : null}

        <div className="grid gap-4 md:grid-cols-3">
          <MetricCard title="Selecciones" value={rankings.length || "No disponible"} subtitle="Perfiles cargados" />
          <MetricCard title="Con xG" value={withXg || "No disponible"} subtitle="Cobertura StatsBomb disponible" />
          <MetricCard title="Con valor" value={withMarket || "No disponible"} subtitle="Plantilla con mercado disponible" />
        </div>

        <Card>
          <CardHeader title="Filtros" subtitle="Busca, filtra y ordena antes de abrir el detalle de una seleccion" />
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1.2fr_150px_170px_180px_180px_auto]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <Input className="pl-9" placeholder="Buscar seleccion..." value={query} onChange={(event) => setQuery(event.target.value)} />
            </div>
            <Select value={group} onChange={(event) => setGroup(event.target.value)}>
              {groupOptions.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </Select>
            <Select value={confederation} onChange={(event) => setConfederation(event.target.value)}>
              {confederationOptions.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </Select>
            <Select value={coverage} onChange={(event) => setCoverage(event.target.value)}>
              <option value="Todas">Toda cobertura</option>
              <option value="xg_market">Con xG y mercado</option>
              <option value="xg">Con xG</option>
              <option value="market">Con market value</option>
              <option value="fallback">Fallback</option>
            </Select>
            <Select value={sortBy} onChange={(event) => setSortBy(event.target.value as SortBy)}>
              <option value="modelScore">Ordenar por indice</option>
              <option value="marketValue">Ordenar por valor</option>
              <option value="fifaRank">Ordenar por ranking ref.</option>
              <option value="groupName">Ordenar por grupo</option>
            </Select>
            <button
              type="button"
              className={favoriteOnly ? "rounded-xl border border-gold/60 bg-gold/15 px-3 py-2 text-sm font-bold text-gold" : "rounded-xl border border-line bg-command-950/70 px-3 py-2 text-sm font-bold text-slate-300 hover:text-white"}
              onClick={() => setFavoriteOnly((value) => !value)}
              aria-pressed={favoriteOnly}
            >
              Favoritas ({favorites.length})
            </button>
          </div>
        </Card>

        <Card>
          <CardHeader title="Tus selecciones favoritas" subtitle="Guarda selecciones en este dispositivo y abre rápidamente su perfil, resultados, jugadores o probabilidades." />
          {favorites.length ? (
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {favorites.map((team) => (
                <article key={team} className="rounded-lg border border-line bg-white/[0.03] p-4">
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="font-black text-white">{team}</h3>
                    <FavoriteTeamButton team={team} active onToggle={() => toggleFavorite(team)} compact />
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2 text-xs font-semibold">
                    <QuickLink href={`/teams/${encodeURIComponent(team)}`}>Perfil</QuickLink>
                    <QuickLink href={`/results?team=${encodeURIComponent(team)}`}>Resultados</QuickLink>
                    <QuickLink href={`/players?team=${encodeURIComponent(team)}`}>Jugadores</QuickLink>
                    <QuickLink href={`/match-center?team=${encodeURIComponent(team)}`}>Probabilidades</QuickLink>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <p className="text-sm leading-6 text-slate-300">Marca la estrella de una selección para crear tu lista personal.</p>
          )}
        </Card>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((row) => (
            <TeamHubCard key={row.teamName} row={row} favorite={isFavorite(row.teamName)} onToggleFavorite={() => toggleFavorite(row.teamName)} />
          ))}
        </div>

        {!filtered.length ? <Alert title="Sin resultados" kind="warning">No hay selecciones para los filtros seleccionados.</Alert> : null}
      </div>
    </FeatureGate>
  );
}

function TeamHubCard({ row, favorite, onToggleFavorite }: { row: UiRankingRow; favorite: boolean; onToggleFavorite: () => void }) {
  const profile = profileFromRanking(row);
  const badges = coverageBadges(profile);
  return (
    <article className="group relative rounded-2xl border border-line bg-white/[0.035] p-5 transition hover:border-cyan-300/40 hover:bg-white/[0.07]">
      <div className="flex items-start justify-between gap-3">
        <div>
          <Link href={`/teams/${encodeURIComponent(row.apiTeamName || row.teamName)}`} className="text-xl font-black text-white hover:text-cyan-100">{row.teamName}</Link>
          <p className="mt-1 text-sm text-slate-400">{row.groupName || "Grupo no disponible"}</p>
        </div>
        <FavoriteTeamButton team={row.teamName} active={favorite} onToggle={onToggleFavorite} compact />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {badges.map((badge) => (
          <Badge key={badge} variant={badge === "fallback" ? "gold" : "blue"}>{badge}</Badge>
        ))}
      </div>
      <div className="mt-5 grid grid-cols-2 gap-3">
        <MiniMetric label="Indice" value={num(row.modelScore)} />
        <MiniMetric label="Ranking ref." value={formatRank(row.fifaRank)} />
        <MiniMetric label="Valor plantilla" value={eurCompact(profile.marketValue)} />
        <MiniMetric label="xG diff" value={num(profile.xgDiff)} />
      </div>
      <Link href={`/teams/${encodeURIComponent(row.apiTeamName || row.teamName)}`} className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-cyan-100 hover:text-white">
        Abrir perfil <ArrowRight className="h-4 w-4" />
      </Link>
    </article>
  );
}

function QuickLink({ href, children }: { href: string; children: React.ReactNode }) {
  return <Link href={href} className="rounded-full border border-line bg-command-950/60 px-3 py-1.5 text-slate-200 hover:border-cyan-300/50 hover:text-white">{children}</Link>;
}

function MiniMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-command-950/50 p-3">
      <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-500">{label}</p>
      <p className="mt-1 data-mono text-sm font-bold text-white">{value}</p>
    </div>
  );
}

function compareTeams(a: UiRankingRow, b: UiRankingRow, sortBy: SortBy) {
  const profileA = profileFromRanking(a);
  const profileB = profileFromRanking(b);
  if (sortBy === "marketValue") return (profileB.marketValue ?? -1) - (profileA.marketValue ?? -1);
  if (sortBy === "fifaRank") return (a.fifaRank ?? 9999) - (b.fifaRank ?? 9999);
  if (sortBy === "groupName") return (a.groupName || "ZZZ").localeCompare(b.groupName || "ZZZ", "es");
  return (b.modelScore ?? -1) - (a.modelScore ?? -1);
}
