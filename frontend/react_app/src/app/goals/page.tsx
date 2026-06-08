"use client";

import { useEffect, useMemo, useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Alert";
import { DataTable } from "@/components/tables/DataTable";
import { getGoalSummary, type SummaryTableResponse } from "@/lib/api";
import { csvFromRows, downloadText, formatFieldLabel } from "@/lib/formatters";

export default function GoalsPage() {
  const [search, setSearch] = useState("");
  const [team, setTeam] = useState("");
  const [tournament, setTournament] = useState("");
  const [table, setTable] = useState<SummaryTableResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getGoalSummary({ page: 1, page_size: 100, search, team, tournament })
      .then(setTable)
      .catch((err) => setError(err.message));
  }, [search, team, tournament]);

  const columns = useMemo(
    () => ["tournament", "match_date", "phase", "group_name", "match", "team", "scorer", "minute", "penalty", "own_goal", "score_impact"].map((key) => ({ key, label: formatFieldLabel(key) })),
    []
  );

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Goles"
        title="Explorador de Goles"
        subtitle="Goles historicos del Mundial con goleador, seleccion, minuto, partido y contexto competitivo disponible."
      />
      {error ? <Alert title="No se pudieron cargar goles" kind="error">{error}</Alert> : null}
      <Card>
        <CardHeader title="Filtros" subtitle="Busca por goleador, seleccion, partido o torneo." />
        <div className="grid gap-3 md:grid-cols-[1fr_1fr_1fr_auto]">
          <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Buscar goleador o partido" />
          <Input value={team} onChange={(event) => setTeam(event.target.value)} placeholder="Seleccion" />
          <Input value={tournament} onChange={(event) => setTournament(event.target.value)} placeholder="Torneo" />
          <Button variant="secondary" disabled={!table?.rows?.length} onClick={() => table && downloadText("goles_mundial.csv", csvFromRows(table.rows), "text/csv")}>
            <Download className="h-4 w-4" />
            Descargar CSV
          </Button>
        </div>
      </Card>
      <Card>
        <CardHeader title="Goles historicos" subtitle={`${table?.filtered_rows ?? 0} goles encontrados. Impacto en marcador queda pendiente si no existe fuente directa de secuencia de score.`} />
        <DataTable rows={table?.rows || []} columns={columns} />
      </Card>
    </div>
  );
}

