"use client";

import { useEffect, useMemo, useState } from "react";
import { Download, FileJson, Lock, Table2 } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Alert } from "@/components/ui/Alert";
import { downloadAuthenticatedFile, getDataCatalog, getOfficialGroups, getRankings, type RankingRow } from "@/lib/api";
import { adaptOfficialGroups, adaptRankings, type UiOfficialGroup } from "@/lib/adapters";
import { csvFromRows, downloadText } from "@/lib/formatters";
import { DraftAnalyticaWatermark } from "@/components/brand/DraftAnalyticaWatermark";

export default function ReportsPage() {
  const [rankings, setRankings] = useState<RankingRow[]>([]);
  const [groups, setGroups] = useState<UiOfficialGroup[]>([]);
  const [catalog, setCatalog] = useState<Record<string, unknown>[]>([]);

  useEffect(() => {
    getRankings(500, false).then((payload) => setRankings(payload.rankings || [])).catch(() => setRankings([]));
    getOfficialGroups().then((payload) => setGroups(adaptOfficialGroups(payload))).catch(() => setGroups([]));
    getDataCatalog().then((payload) => setCatalog(payload.datasets || [])).catch(() => setCatalog([]));
  }, []);

  const rankingRows = useMemo(() => adaptRankings(rankings), [rankings]);
  const rankingExportRows = rankingRows.map((row) => ({
    posicion: row.position,
    seleccion: row.teamName,
    scoreModelo: row.modelScore,
    rankingFifa: row.fifaRank,
    puntosFifa: row.fifaPoints,
    ratingElo: row.eloRating,
    scoreHistorico: row.historicalScore,
    cobertura: row.modelStatusLabel
  }));
  const groupRows = groups.flatMap((group) =>
    group.teams.map((team) => ({
      grupo: group.groupLabel,
      seleccion: team.teamName,
      confederacion: team.confederation || "No disponible",
      anfitrion: team.isHost ? "Si" : "No",
      rankingFifa: team.fifaRank,
      puntosFifa: team.fifaPoints,
      ratingElo: team.eloRating,
      scoreModelo: team.modelScore
    }))
  );

  const reportCards = [
    { title: "Rankings actuales", format: "CSV", available: rankingRows.length > 0, download: () => downloadText("wc2026_rankings_react.csv", csvFromRows(rankingExportRows), "text/csv") },
    { title: "Grupos oficiales", format: "CSV", available: groupRows.length > 0, download: () => downloadText("wc2026_groups_react.csv", csvFromRows(groupRows), "text/csv") },
    { title: "Grupos oficiales JSON", format: "JSON", available: groups.length > 0, download: () => downloadText("wc2026_groups_react.json", JSON.stringify(groups, null, 2), "application/json") },
    { title: "Catálogo de datasets", format: "CSV", available: catalog.length > 0, download: () => downloadText("catalogo_datasets.csv", csvFromRows(catalog), "text/csv") },
    { title: "Resumen Mundial 2026", format: "PDF", available: true, download: () => downloadAuthenticatedFile("/reports/tournament-summary/pdf", "wc2026_tournament_summary.pdf") },
    { title: "Ultima simulacion mundial", format: "JSON", available: false },
    { title: "Ultima prediccion de partido", format: "JSON", available: false },
    { title: "PDF editorial avanzado", format: "PDF", available: false }
  ];

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Centro de Reportes"
        title="Centro de Reportes"
        subtitle="Descargas reales cuando la data ya fue cargada desde FastAPI. Los reportes de sesion se habilitan despues de ejecutar analisis."
      />
      <DraftAnalyticaWatermark variant="badge" />
      <Alert title="PDF beta disponible" kind="info">
        Ya existen reportes PDF compactos desde FastAPI. El PDF editorial avanzado queda para una fase posterior.
      </Alert>
      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
        {reportCards.map((report) => (
          <Card key={report.title} className="transition hover:-translate-y-1">
            <CardHeader
              title={report.title}
              subtitle={report.available ? "Disponible con datos reales cargados" : "Pendiente: ejecuta una simulacion o habilita el endpoint correspondiente"}
              action={<Badge variant={report.available ? "green" : "slate"}>{report.format}</Badge>}
            />
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm text-slate-400">
                {report.format === "JSON" ? <FileJson className="h-4 w-4" /> : <Table2 className="h-4 w-4" />}
                {report.available ? "Listo para descargar" : "No disponible todavia"}
              </div>
              <Button variant={report.available ? "secondary" : "ghost"} disabled={!report.available} onClick={report.download}>
                {report.available ? <Download className="h-4 w-4" /> : <Lock className="h-4 w-4" />}
                Descargar
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
