"use client";

import { useEffect, useMemo, useState } from "react";
import { Download } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Alert";
import { DataTable } from "@/components/tables/DataTable";
import { getMatchHistory, type SummaryTableResponse } from "@/lib/api";
import { csvFromRows, downloadText, safeValue } from "@/lib/formatters";

export default function MatchesPage() {
  const [search, setSearch] = useState("");
  const [team, setTeam] = useState("");
  const [phase, setPhase] = useState("");
  const [result, setResult] = useState("");
  const [venue, setVenue] = useState("");
  const [year, setYear] = useState("");
  const [tournament, setTournament] = useState("");
  const [table, setTable] = useState<SummaryTableResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [sortBy, setSortBy] = useState("date");
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("asc");

  useEffect(() => {
    getMatchHistory({ page, page_size: pageSize, search, team, phase, result, venue, year, tournament, sort_by: sortBy, sort_dir: sortDirection })
      .then(setTable)
      .catch((err) => setError(err.message));
  }, [page, pageSize, phase, result, search, sortBy, sortDirection, team, tournament, venue, year]);

  const columns = useMemo(
    () => [
      { key: "tournament", label: "Torneo" },
      { key: "date", label: "Fecha" },
      { key: "phase", label: "Fase" },
      { key: "group", label: "Grupo" },
      {
        key: "match",
        label: "Partido y marcador",
        sortable: false,
        render: (row: Record<string, unknown>) => (
          <div>
            <p className="font-bold text-white">
              {safeValue(row.home_team)} vs {safeValue(row.away_team)}
            </p>
            <p className="data-mono mt-1 text-lg font-black text-cyan-100">{safeValue(row.scoreline)}</p>
          </div>
        )
      },
      { key: "result", label: "Resultado" },
      { key: "winner", label: "Ganador" },
      { key: "knockout_match", label: "Eliminacion directa" },
      { key: "stadium", label: "Estadio" },
      { key: "city", label: "Ciudad" }
    ],
    []
  );

  const teamSuggestions = useMemo(() => uniqueSuggestions(table?.rows || [], ["home_team", "away_team"]), [table?.rows]);
  const phaseSuggestions = useMemo(() => uniqueSuggestions(table?.rows || [], ["phase"]), [table?.rows]);
  const tournamentSuggestions = useMemo(() => uniqueSuggestions(table?.rows || [], ["tournament"]), [table?.rows]);

  return (
    <FeatureGate feature="data_explorer">
    <div className="space-y-8">
      <PageHeader
        badge="Historial"
        title="Historial de Partidos"
        subtitle="Partidos historicos con marcador visible, resultado, ganador, fase, sede y filtros pensados para usuarios de futbol."
      />
      {error ? <Alert title="No se pudo cargar el historial" kind="error">{error}</Alert> : null}
      <Card>
        <CardHeader title="Filtros" subtitle="Busca por seleccion, torneo, fase, anio o texto libre." />
        <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-[1fr_1fr_1fr_120px_auto]">
          <Input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Buscar texto" />
          <Input value={team} onChange={(event) => { setTeam(event.target.value); setPage(1); }} placeholder="Seleccion" list="match-team-suggestions" />
          <Input value={phase} onChange={(event) => { setPhase(event.target.value); setPage(1); }} placeholder="Fase" list="match-phase-suggestions" />
          <Input value={year} onChange={(event) => { setYear(event.target.value); setPage(1); }} placeholder="Anio" />
          <Button variant="secondary" disabled={!table?.rows?.length} onClick={() => table && downloadText("historial_partidos.csv", csvFromRows(table.rows), "text/csv")}>
            <Download className="h-4 w-4" />
            Descargar CSV
          </Button>
        </div>
        <div className="mt-3 grid gap-3 md:grid-cols-3">
          <Input value={tournament} onChange={(event) => { setTournament(event.target.value); setPage(1); }} placeholder="Torneo especifico, por ejemplo 2022 FIFA Men's World Cup" list="match-tournament-suggestions" />
          <Input value={result} onChange={(event) => { setResult(event.target.value); setPage(1); }} placeholder="Resultado: Gana local, Gana visitante, Empate" />
          <Input value={venue} onChange={(event) => { setVenue(event.target.value); setPage(1); }} placeholder="Local/visitante: home o away" />
        </div>
        <SuggestionList id="match-team-suggestions" values={teamSuggestions} />
        <SuggestionList id="match-phase-suggestions" values={phaseSuggestions} />
        <SuggestionList id="match-tournament-suggestions" values={tournamentSuggestions} />
      </Card>
      <Card>
        <CardHeader title="Partidos historicos" subtitle={`${table?.filtered_rows ?? 0} filas encontradas. Marcador calculado desde matches.score con fallback a goles local/visitante.`} />
        <DataTable
          rows={table?.rows || []}
          columns={columns}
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

function uniqueSuggestions(rows: Record<string, unknown>[], keys: string[]) {
  return Array.from(new Set(rows.flatMap((row) => keys.map((key) => String(row[key] ?? "").trim())).filter(Boolean))).sort((a, b) => a.localeCompare(b, "es", { sensitivity: "base" })).slice(0, 100);
}

function SuggestionList({ id, values }: { id: string; values: string[] }) {
  return <datalist id={id}>{values.map((value) => <option key={value} value={value} />)}</datalist>;
}
