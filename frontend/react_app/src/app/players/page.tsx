"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Download } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Alert";
import { DataTable } from "@/components/tables/DataTable";
import { getPlayerSummary, type SummaryTableResponse } from "@/lib/api";
import { csvFromRows, downloadText, eurCompact, safeValue } from "@/lib/formatters";

const positions = ["", "Portero", "Defensa", "Mediocampista", "Delantero", "Sin posicion"];

export default function PlayersPage() {
  const [search, setSearch] = useState("");
  const [team, setTeam] = useState("");
  const [position, setPosition] = useState("");
  const [tournament, setTournament] = useState("");
  const [table, setTable] = useState<SummaryTableResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [sortBy, setSortBy] = useState("goals");
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("desc");

  useEffect(() => {
    const requestedTeam = new URLSearchParams(window.location.search).get("team");
    if (requestedTeam) setTeam(requestedTeam);
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getPlayerSummary({ page, page_size: pageSize, search, team, position, tournament, sort_by: sortBy, sort_dir: sortDirection })
      .then(setTable)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [page, pageSize, position, search, sortBy, sortDirection, team, tournament]);

  const rows = useMemo(() => table?.rows || [], [table?.rows]);
  const playerSuggestions = useMemo(() => suggestions(rows, "display_name"), [rows]);
  const teamSuggestions = useMemo(() => suggestions(rows, "teams"), [rows]);
  const hasMarketValue = rows.some((row) => row.market_value_eur !== null && row.market_value_eur !== undefined && row.market_value_eur !== "");
  const hasAge = rows.some((row) => row.age !== null && row.age !== undefined && row.age !== "");
  const columns = useMemo(() => {
    const base = [
      {
        key: "display_name",
        label: "Jugador",
        render: (row: Record<string, unknown>) => (
          <Link href={`/players/${row.player_id}`} className="font-bold text-cyan-100 hover:text-white">
            {safeValue(row.display_name)}
          </Link>
        )
      },
      { key: "teams", label: "Seleccion" },
      { key: "position", label: "Posicion" },
      ...(hasAge ? [{ key: "age", label: "Edad" }] : []),
      { key: "tournaments_played", label: "Torneos" },
      { key: "matches_played", label: "Partidos" },
      { key: "goals", label: "Goles" },
      { key: "yellow_cards", label: "Tarjetas amarillas" },
      { key: "red_cards", label: "Tarjetas rojas" },
      ...(hasMarketValue
        ? [
            {
              key: "market_value_eur",
              label: "Valor mercado",
              render: (row: Record<string, unknown>) => eurCompact(row.market_value_eur as number | string | null)
            },
            { key: "market_value_source", label: "Fuente valor" }
          ]
        : []),
      { key: "data_coverage_status", label: "Cobertura de datos" }
    ];
    return base;
  }, [hasAge, hasMarketValue]);

  return (
    <FeatureGate feature="players_explorer">
    <div className="space-y-8">
      <PageHeader
        badge="Jugadores"
        title="Explorador de Jugadores"
        subtitle="Resumen analitico de jugadores masculinos del Mundial: seleccion, posicion, apariciones, goles y tarjetas reales cuando estan disponibles."
      />
      {error ? <Alert title="No se pudo cargar jugadores" kind="error">{error}</Alert> : null}
      {loading ? <Alert title="Cargando jugadores">Agregando apariciones, goles, tarjetas y enriquecimientos disponibles.</Alert> : null}
      <Card>
        <CardHeader title="Filtros" subtitle="La posicion se consolida en un solo campo; se ocultan columnas vacias o de bajo valor para el usuario final." />
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1fr_1fr_220px_1fr_auto]">
          <Input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Buscar jugador o seleccion" list="player-name-suggestions" />
          <Input value={team} onChange={(event) => { setTeam(event.target.value); setPage(1); }} placeholder="Seleccion" list="player-team-suggestions" />
          <Select value={position} onChange={(event) => { setPosition(event.target.value); setPage(1); }}>
            {positions.map((item) => (
              <option key={item || "all"} value={item}>
                {item || "Todas las posiciones"}
              </option>
            ))}
          </Select>
          <Input value={tournament} onChange={(event) => { setTournament(event.target.value); setPage(1); }} placeholder="Torneo o anio" />
          <Button variant="secondary" disabled={!rows.length} onClick={() => downloadText("jugadores_resumen.csv", csvFromRows(rows), "text/csv")}>
            <Download className="h-4 w-4" />
            Descargar CSV
          </Button>
        </div>
        <datalist id="player-name-suggestions">{playerSuggestions.map((value) => <option key={value} value={value} />)}</datalist>
        <datalist id="player-team-suggestions">{teamSuggestions.map((value) => <option key={value} value={value} />)}</datalist>
      </Card>
      {table?.missing_fields_note ? <Alert title="Campos no disponibles" kind="info">{table.missing_fields_note}</Alert> : null}
      {!hasMarketValue ? (
        <Alert title="Valor de mercado no disponible" kind="warning">
          El dataset normalizado player_market_value no tiene valores reales cargados todavia. La tabla no muestra columnas vacias.
        </Alert>
      ) : null}
      <Card>
        <CardHeader title="Resumen de jugadores" subtitle={`${table?.filtered_rows ?? 0} jugadores encontrados. Goles y tarjetas se agregan desde CSVs historicos reales.`} />
        <DataTable
          rows={rows}
          columns={columns}
          empty="No hay jugadores para los filtros seleccionados."
          searchable={false}
          serverPagination={{
            page: table?.page || page,
            pageSize: table?.page_size || pageSize,
            totalRows: table?.filtered_rows || 0,
            onPageChange: setPage,
            onPageSizeChange: (value) => { setPageSize(value); setPage(1); }
          }}
          sort={{
            key: sortBy,
            direction: sortDirection,
            onChange: (key, direction) => { setSortBy(key); setSortDirection(direction); setPage(1); }
          }}
        />
      </Card>
    </div>
    </FeatureGate>
  );
}

function suggestions(rows: Record<string, unknown>[], key: string) {
  return Array.from(new Set(rows.map((row) => String(row[key] ?? "").trim()).filter(Boolean))).sort((a, b) => a.localeCompare(b, "es", { sensitivity: "base" })).slice(0, 100);
}
