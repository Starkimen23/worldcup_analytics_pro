"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { MetricCard } from "@/components/cards/MetricCard";
import { ModelContextPanel } from "@/components/cards/ModelContextPanel";
import { FavoriteTeamButton } from "@/components/teams/FavoriteTeamButton";
import { RatingRadarChart } from "@/components/charts/RatingRadarChart";
import { Card, CardHeader } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/tables/DataTable";
import {
  getOfficialGroups,
  getPlayerSummary,
  getRankings,
  type RankingRow,
  type SummaryTableResponse
} from "@/lib/api";
import { adaptOfficialGroups, adaptRankings, attachGroupsToRankings, type UiOfficialGroup } from "@/lib/adapters";
import { eurCompact, formatRank, num, safeValue } from "@/lib/formatters";
import { buildSingleRadar, coverageBadges, findRankingByTeam, profileFromRanking, profilesFromRankings } from "@/lib/teamSignals";
import { useFavoriteTeams } from "@/lib/favorites";

export default function TeamDetailPage({ params }: { params: { team: string } }) {
  const teamParam = decodeURIComponent(params.team);
  const [rows, setRows] = useState<RankingRow[]>([]);
  const [groups, setGroups] = useState<UiOfficialGroup[]>([]);
  const [players, setPlayers] = useState<SummaryTableResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { isFavorite, toggleFavorite } = useFavoriteTeams();

  useEffect(() => {
    setError(null);
    setPlayers(null);
    Promise.all([getRankings(500, false), getOfficialGroups()])
      .then(([rankingPayload, groupPayload]) => {
        setRows(rankingPayload.rankings || []);
        setGroups(adaptOfficialGroups(groupPayload));
      })
      .catch((err) => setError(err.message));
    getPlayerSummary({ team: teamParam, page: 1, page_size: 100, sort_by: "market_value_eur", sort_dir: "desc" })
      .then(setPlayers)
      .catch(() =>
        setPlayers({
          rows: [],
          columns: [],
          total_rows: 0,
          filtered_rows: 0,
          page: 1,
          page_size: 100,
          missing_fields_note: "No hay plantilla disponible con la cobertura actual."
        })
      );
  }, [teamParam]);

  const rankings = useMemo(() => attachGroupsToRankings(adaptRankings(rows), groups), [rows, groups]);
  const selected = useMemo(() => findRankingByTeam(rankings, teamParam), [rankings, teamParam]);
  const profile = useMemo(() => profileFromRanking(selected), [selected]);
  const population = useMemo(() => profilesFromRankings(rankings), [rankings]);
  const radar = useMemo(() => buildSingleRadar(profile, population), [population, profile]);
  const officialGroup = useMemo(
    () => groups.find((group) => group.teams.some((team) => team.teamName === selected?.teamName || team.canonicalTeamName === selected?.teamName)),
    [groups, selected?.teamName]
  );
  const playerRows = useMemo(() => players?.rows || [], [players?.rows]);
  const playerColumns = useMemo(() => buildPlayerColumns(playerRows), [playerRows]);
  const displayName = selected?.teamName || teamParam;
  const badges = coverageBadges(profile);

  return (
    <FeatureGate feature="teams_explorer">
      <div className="space-y-8">
        <Link href="/teams" className="inline-flex items-center gap-2 text-sm font-bold text-slate-300 transition hover:text-white">
          <ArrowLeft className="h-4 w-4" />
          Volver a selecciones
        </Link>

        <PageHeader
          badge="Detalle de seleccion"
          title={displayName}
          subtitle="Perfil de seleccion con grupo, ranking de referencia, indice, xG contextual, valor de plantilla, cobertura y jugadores disponibles."
        />
        <FavoriteTeamButton team={displayName} active={isFavorite(displayName)} onToggle={() => toggleFavorite(displayName)} />
        {error ? <Alert title="No se pudo cargar seleccion" kind="error">{error}</Alert> : null}

        <div className="flex flex-wrap gap-2">
          {badges.map((badge) => (
            <Badge key={badge} variant={badge === "fallback" ? "gold" : "blue"}>{badge}</Badge>
          ))}
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <MetricCard title="Ranking ref." value={formatRank(profile.fifaRank)} subtitle={`Puntos ${num(selected?.fifaPoints)}`} />
          <MetricCard title="Elo" value={num(profile.eloRating, 0)} subtitle={`Ranking ${formatRank(selected?.eloRank)}`} />
          <MetricCard title="Indice estimado" value={num(profile.modelScore)} subtitle={selected?.modelStatusLabel || "Cobertura no disponible"} />
          <MetricCard title="Valor de plantilla" value={eurCompact(profile.marketValue)} subtitle={`${num(profile.playersWithMarketValue, 0)} jugadores con valor`} />
          <MetricCard title="xG for" value={num(profile.xgFor)} subtitle="Cobertura historica disponible" />
          <MetricCard title="xG against" value={num(profile.xgAgainst)} subtitle="Menor es mejor defensivamente" />
          <MetricCard title="xG diff" value={num(profile.xgDiff)} subtitle="Diferencial en cobertura disponible" />
          <MetricCard
            title="Grupo 2026"
            value={selected?.groupName || "No disponible"}
            subtitle={officialGroup?.teams.filter((team) => team.teamName !== displayName).map((team) => team.teamName).join(" / ") || "Rivales no disponibles"}
          />
        </div>

        <ModelContextPanel compact />

        <div className="grid gap-6 xl:grid-cols-[0.85fr_1.15fr]">
          <RatingRadarChart title={`Radar ${displayName}`} data={radar} />
          <Card>
          <CardHeader title="Lectura rapida" subtitle="Señales principales de esta seleccion" />
            <div className="space-y-3 text-sm leading-6 text-slate-300">
              <p>
                {displayName} combina indice {num(profile.modelScore)}, ranking de referencia {formatRank(profile.fifaRank)}
                {profile.eloRating !== null ? ` y Elo ${num(profile.eloRating, 0)}` : ""}.
              </p>
              <p>
                Valor de plantilla: {eurCompact(profile.marketValue)}. Diferencial xG disponible: {num(profile.xgDiff)}.
              </p>
              <p>
          Cobertura: {badges.join(", ")}. Las señales avanzadas dependen de disponibilidad por seleccion.
              </p>
            </div>
          </Card>
        </div>

        <Card>
          <CardHeader title="Plantilla / jugadores" subtitle={`${players?.filtered_rows ?? 0} jugadores vinculados por la cobertura actual`} />
          <DataTable
            rows={playerRows}
            columns={playerColumns}
            empty="No hay plantilla disponible con la cobertura actual."
          />
        </Card>
      </div>
    </FeatureGate>
  );
}

function buildPlayerColumns(rows: Record<string, unknown>[]) {
  const has = (key: string) => rows.some((row) => row[key] !== null && row[key] !== undefined && row[key] !== "");
  return [
    {
      key: "display_name",
      label: "Jugador",
      render: (row: Record<string, unknown>) => (
        <Link href={`/players/${row.player_id}`} className="font-bold text-cyan-100 transition hover:text-white">
          {safeValue(row.display_name)}
        </Link>
      )
    },
    { key: "position", label: "Posicion" },
    ...(has("age") ? [{ key: "age", label: "Edad" }] : []),
    ...(has("market_value_eur")
      ? [
          {
            key: "market_value_eur",
            label: "Valor mercado",
            render: (row: Record<string, unknown>) => eurCompact(row.market_value_eur as number | string | null)
          }
        ]
      : []),
    { key: "matches_played", label: "Partidos" },
    { key: "goals", label: "Goles" },
    ...(has("yellow_cards") ? [{ key: "yellow_cards", label: "Amarillas" }] : []),
    ...(has("red_cards") ? [{ key: "red_cards", label: "Rojas" }] : []),
    { key: "data_coverage_status", label: "Cobertura" }
  ];
}
