"use client";

import { useEffect, useMemo, useState } from "react";
import { Download } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";
import { DataTable } from "@/components/tables/DataTable";
import { getDataCatalog, getDataTable, getMatchHistory, type DataTableResponse, type SummaryTableResponse } from "@/lib/api";
import { csvFromRows, downloadText, formatFieldLabel, formatNumber, safeValue } from "@/lib/formatters";

const DATASET_VISIBLE_COLUMNS: Record<string, string[]> = {
  matches: ["tournament", "year", "date", "phase", "group", "home_team", "away_team", "scoreline", "home_goals", "away_goals", "result", "winner"],
  players: ["player_id", "given_name", "family_name", "birth_date", "count_tournaments", "list_tournaments"],
  goals: ["tournament_name", "match_date", "stage_name", "team_name", "given_name", "family_name", "minute_label", "own_goal", "penalty"],
  bookings: ["tournament_name", "match_date", "stage_name", "team_name", "given_name", "family_name", "minute_label", "yellow_card", "red_card"],
  team_model_ratings_v31: ["team_name", "model_score_v31", "model_score_v31_rank", "model_score_v31_status", "model_score_v3", "recent_xg_score", "market_value_score"],
  team_model_ratings_v3: ["team_name", "model_score_v3", "model_score_v3_rank", "model_score_v3_status", "fifa_rank", "fifa_points", "elo_rating"],
  player_market_value: ["player_name", "team", "national_team", "market_value_eur", "source", "as_of_date"]
};

export default function DataExplorerPage() {
  const [datasets, setDatasets] = useState<Record<string, unknown>[]>([]);
  const [selected, setSelected] = useState("matches");
  const [search, setSearch] = useState("");
  const [team, setTeam] = useState("");
  const [tournament, setTournament] = useState("");
  const [year, setYear] = useState("");
  const [phase, setPhase] = useState("");
  const [result, setResult] = useState("");
  const [venue, setVenue] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [sortBy, setSortBy] = useState("date");
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("asc");
  const [table, setTable] = useState<DataTableResponse | SummaryTableResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    getDataCatalog()
      .then((payload) => {
        const available = (payload.datasets || []).filter((row) => row.available !== false);
        setDatasets(available);
        if (available.some((row) => row.dataset === "matches")) setSelected("matches");
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    const request =
      selected === "matches"
        ? getMatchHistory({ page, page_size: pageSize, search, team, tournament, year, phase, result, venue, sort_by: sortBy || "date", sort_dir: sortDirection })
        : getDataTable(selected, { page, page_size: pageSize, search, sort_by: sortBy || undefined, sort_dir: sortDirection });
    request
      .then(setTable)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [selected, page, pageSize, search, team, tournament, year, phase, result, venue, sortBy, sortDirection]);

  const dataset = datasets.find((row) => row.dataset === selected);
  const columns = useMemo(
    () =>
      visibleColumns(selected, table?.columns || []).map((column) => ({
        key: column,
        label: column === "scoreline" ? "Marcador" : formatFieldLabel(column)
      })),
    [selected, table]
  );

  return (
    <FeatureGate feature="data_explorer">
      <div className="space-y-8">
        <PageHeader
          badge="Datos reales"
          title="Explorador de Datos Historicos"
          subtitle="Consulta segura con vistas de producto para partidos y tablas procesadas. No expone rutas del sistema ni archivos fuera de la lista blanca."
        />
        {error ? <Alert title="No se pudieron cargar datos" kind="error">{error}</Alert> : null}
        <Card>
          <CardHeader title="Dataset" subtitle="Partidos usa vista curada con marcador, resultado y filtros dedicados; otros datasets mantienen columnas priorizadas." />
          <div className="grid gap-3 lg:grid-cols-[1fr_1fr_auto]">
            <Select value={selected} onChange={(event) => { const value = event.target.value; setSelected(value); setPage(1); setSearch(""); setSortBy(value === "matches" ? "date" : ""); setSortDirection("asc"); }}>
              {datasets.map((row) => (
                <option key={String(row.dataset)} value={String(row.dataset)}>
                  {safeValue(row.description)} ({safeValue(row.dataset)})
                </option>
              ))}
            </Select>
            <Input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Buscar texto relevante" />
            <Button
              variant="secondary"
              disabled={!table?.rows?.length}
              onClick={() => table && downloadText(`${selected}_pagina_${page}.csv`, csvFromRows(table.rows), "text/csv")}
            >
              <Download className="h-4 w-4" />
              Descargar pagina
            </Button>
          </div>
          {selected === "matches" ? (
            <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-6">
              <Input value={tournament} onChange={(event) => { setTournament(event.target.value); setPage(1); }} placeholder="Torneo" />
              <Input value={year} onChange={(event) => { setYear(event.target.value); setPage(1); }} placeholder="Anio" />
              <Input value={team} onChange={(event) => { setTeam(event.target.value); setPage(1); }} placeholder="Seleccion" />
              <Input value={phase} onChange={(event) => { setPhase(event.target.value); setPage(1); }} placeholder="Fase" />
              <Select value={result} onChange={(event) => { setResult(event.target.value); setPage(1); }}>
                <option value="">Todos los resultados</option>
                <option value="Gana local">Gana local</option>
                <option value="Gana visitante">Gana visitante</option>
                <option value="Empate">Empate</option>
              </Select>
              <Select value={venue} onChange={(event) => { setVenue(event.target.value); setPage(1); }}>
                <option value="">Local/visitante</option>
                <option value="home">Solo local</option>
                <option value="away">Solo visitante</option>
              </Select>
            </div>
          ) : null}
          <div className="mt-4 grid gap-3 md:grid-cols-4">
            <Info label="Filas totales" value={formatNumber(table?.total_rows, 0)} />
            <Info label="Filas filtradas" value={formatNumber(table?.filtered_rows, 0)} />
            <Info label="Columnas" value={formatNumber(table?.columns?.length, 0)} />
            <Info label="Capa" value={safeValue(dataset?.source_layer)} />
          </div>
        </Card>
        {loading ? <Alert title="Cargando tabla">Consultando FastAPI y preparando la vista.</Alert> : null}
        <Card>
          <CardHeader
            title={safeValue(dataset?.description, "Tabla seleccionada")}
            subtitle={`Pagina ${page} de datos reales. Columnas priorizadas para lectura de usuario final.`}
          />
          <DataTable
            rows={table?.rows || []}
            columns={columns}
            empty="No hay filas para esta busqueda."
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

function visibleColumns(dataset: string, columns: string[]) {
  const preferred = DATASET_VISIBLE_COLUMNS[dataset];
  if (!preferred) return columns.filter((column) => !lowValueColumn(column)).slice(0, 12);
  const selected = preferred.filter((column) => columns.includes(column));
  return selected.length ? selected : columns.filter((column) => !lowValueColumn(column)).slice(0, 12);
}

function lowValueColumn(column: string) {
  const lower = column.toLowerCase();
  return lower === "key_id" || lower === "female" || lower.endsWith("_wikipedia_link");
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-line bg-white/[0.03] p-3">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{label}</p>
      <p className="mt-1 text-sm font-semibold text-white">{value}</p>
    </div>
  );
}
