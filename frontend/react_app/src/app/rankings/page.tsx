"use client";

import { useEffect, useMemo, useState } from "react";
import { PageHeader } from "@/components/layout/PageHeader";
import { MetricCard } from "@/components/cards/MetricCard";
import { RankingsTable } from "@/components/tables/RankingsTable";
import { BarChartCard } from "@/components/charts/BarChartCard";
import { Card, CardHeader } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { getOfficialGroups, getRankings, type RankingRow } from "@/lib/api";
import { adaptOfficialGroups, adaptRankings, attachGroupsToRankings, type UiOfficialGroup } from "@/lib/adapters";
import { csvFromRows, downloadText, eurCompact, formatRank, num } from "@/lib/formatters";

export default function RankingsPage() {
  const [rows, setRows] = useState<RankingRow[]>([]);
  const [groups, setGroups] = useState<UiOfficialGroup[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("Todos");

  useEffect(() => {
    getRankings(500, false)
      .then((payload) => setRows(payload.rankings || []))
      .catch((err) => setError(err.message));
    getOfficialGroups()
      .then((payload) => setGroups(adaptOfficialGroups(payload)))
      .catch(() => setGroups([]));
  }, []);

  const adaptedRows = useMemo(() => attachGroupsToRankings(adaptRankings(rows), groups), [rows, groups]);
  const statuses = useMemo(
    () => ["Todos", ...Array.from(new Set(adaptedRows.map((row) => row.modelStatusLabel).filter(Boolean)))],
    [adaptedRows]
  );
  const filtered = useMemo(() => {
    return adaptedRows
      .filter((row) => (status === "Todos" ? true : row.modelStatusLabel === status))
      .filter((row) => row.teamName.toLowerCase().includes(query.toLowerCase()));
  }, [adaptedRows, query, status]);
  const exportRows = filtered.map((row) => ({
    posicion: row.position,
    seleccion: row.teamName,
    scoreModelo: row.modelScore,
    rankingFifa: row.fifaRank,
    puntosFifa: row.fifaPoints,
    ratingElo: row.eloRating,
    valorPlantilla: row.raw.squad_market_value_eur ?? row.raw.top26_market_value_eur,
    scoreHistorico: row.historicalScore,
    grupo2026: row.groupName,
    cobertura: row.modelStatusLabel
  }));

  const top3 = filtered.slice(0, 3);

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Rankings"
        title="Rankings de Selecciones"
        subtitle="Panorama competitivo con indice de referencia, Elo, valor de plantilla, grupo y cobertura disponible."
      />
      {error ? <Alert title="API no disponible" kind="error">{error}</Alert> : null}
      <div className="grid gap-4 md:grid-cols-3">
        {top3.map((row) => (
          <MetricCard
            key={row.teamName}
            title={row.teamName}
            value={num(row.modelScore)}
            subtitle={`Ref. ${formatRank(row.fifaRank)} / ${eurCompact(row.raw.squad_market_value_eur ?? row.raw.top26_market_value_eur)}`}
          />
        ))}
      </div>

      <Card>
        <CardHeader title="Filtros" subtitle="Busqueda, cobertura contextual y descarga CSV con los datos cargados" />
        <div className="grid gap-3 md:grid-cols-[1fr_260px_auto]">
          <Input placeholder="Buscar seleccion..." value={query} onChange={(event) => setQuery(event.target.value)} />
          <Select value={status} onChange={(event) => setStatus(event.target.value)}>
            {statuses.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </Select>
          <Button variant="secondary" onClick={() => downloadText("wc2026_rankings.csv", csvFromRows(exportRows), "text/csv")}>
            Descargar CSV
          </Button>
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <Card>
          <CardHeader title="Tabla profesional" subtitle={`${filtered.length} selecciones visibles`} />
          <RankingsTable rows={filtered} />
        </Card>
        <div className="space-y-6">
          <BarChartCard
            title="Top 20 por indice de referencia"
            data={filtered.slice(0, 20).map((row) => ({
              team: row.teamName,
              score: row.modelScore || 0
            }))}
            xKey="score"
            yKey="team"
            layout="vertical"
          />
          <BarChartCard
            title="Distribucion de indices"
            data={filtered.slice(0, 25).map((row) => ({
              team: row.teamName,
              score: row.modelScore || 0
            }))}
            xKey="team"
            yKey="score"
            color="#C4A84B"
          />
        </div>
      </div>
    </div>
  );
}
