"use client";

import { useEffect, useMemo, useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { DataTable } from "@/components/tables/DataTable";
import { getDataTable, getEnrichmentStatus, type DataTableResponse } from "@/lib/api";
import { csvFromRows, downloadText, formatFieldLabel, formatNumber, safeValue } from "@/lib/formatters";

const visibleColumns = [
  "team_name",
  "model_score_v3",
  "fifa_component",
  "supporting_data_component",
  "recent_xg_score",
  "market_value_score",
  "xg_for_per_match",
  "xg_against_per_match",
  "xg_diff_per_match",
  "squad_market_value_eur",
  "players_with_market_value",
  "enrichment_coverage_score",
  "elo_component",
  "historical_component",
  "data_quality_component",
  "model_score_v3_status"
];

export default function ModelFeaturesPage() {
  const [table, setTable] = useState<DataTableResponse | null>(null);
  const [status, setStatus] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getDataTable("team_model_ratings_v31", { page: 1, page_size: 200 })
      .then(setTable)
      .catch((err) => setError(err.message));
    getEnrichmentStatus()
      .then(setStatus)
      .catch(() => setStatus(null));
  }, []);

  const rows = useMemo(
    () =>
      (table?.rows || []).map((row) => {
        const record: Record<string, unknown> = {};
        visibleColumns.forEach((column) => {
          record[column] = row[column];
        });
        return record;
      }),
    [table]
  );
  const columns = visibleColumns.map((column) => ({ key: column, label: formatFieldLabel(column) }));
  const teamEnrichment = (status?.team_enrichment || {}) as Record<string, unknown>;
  const xgCoverage = Number(teamEnrichment.with_xg ?? rows.filter((row) => row.recent_xg_score !== null && row.recent_xg_score !== undefined && row.recent_xg_score !== "").length);
  const marketCoverage = Number(teamEnrichment.with_market_value ?? rows.filter((row) => row.market_value_score !== null && row.market_value_score !== undefined && row.market_value_score !== "").length);

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Señales"
        title="Señales y Contexto"
        subtitle="Visibilidad profesional de componentes de referencia, Elo historico y enriquecimientos opcionales. Draft Analytica v4 usa Elo dinamico, forma reciente, fuerza de rivales, descanso y tipo de partido para el 1X2."
      />
      {error ? <Alert title="No se pudieron cargar features" kind="error">{error}</Alert> : null}
      <div className="grid gap-4 md:grid-cols-4">
        <Info label="Selecciones" value={formatNumber(table?.total_rows ?? rows.length, 0)} />
        <Info label="Con xG reciente" value={formatNumber(xgCoverage, 0)} />
        <Info label="Con valor de plantilla" value={formatNumber(marketCoverage, 0)} />
        <Info label="Con contexto auxiliar" value={formatNumber(Number(teamEnrichment.v31_enriched ?? 0), 0)} />
      </div>
      <Alert title="Uso de señales" kind="info">
        xG y valor de plantilla son diagnosticos y enriquecimiento contextual cuando hay cobertura. Las probabilidades 1X2 publicas se atribuyen a Draft Analytica v4; marcadores, xG estimado y heatmap usan Poisson v3.1 auxiliar.
      </Alert>
      <Card>
        <CardHeader title="Cobertura de enriquecimiento" subtitle="Estado real de xG, valor de mercado y API-Football. No se muestran datos inventados." />
        <div className="grid gap-4 md:grid-cols-3">
          <StatusCard title="xG reciente" data={(status?.xg_recent || {}) as Record<string, unknown>} />
          <StatusCard title="Valor de mercado" data={(status?.market_value || {}) as Record<string, unknown>} />
          <StatusCard title="Cruzadas con modelo" data={teamEnrichment} />
        </div>
      </Card>
      <Card>
        <CardHeader
          title="Componentes por selección"
          subtitle="Tabla procesada desde team_model_ratings_v31.csv con señales de referencia y contexto cruzado."
          action={
            <Button variant="secondary" disabled={!rows.length} onClick={() => downloadText("features_modelo_v31.csv", csvFromRows(rows), "text/csv")}>
              <Download className="h-4 w-4" />
              Descargar CSV
            </Button>
          }
        />
        <DataTable rows={rows} columns={columns} />
      </Card>
    </div>
  );
}

function StatusCard({ title, data }: { title: string; data: Record<string, unknown> }) {
  return (
    <div className="rounded-2xl border border-line bg-white/[0.03] p-4">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{title}</p>
      <p className="mt-2 text-xl font-black text-white">{safeValue(data.label)}</p>
      <p className="mt-2 text-sm leading-6 text-slate-300">{safeValue(data.message)}</p>
      <div className="mt-3 grid gap-2 text-xs text-slate-400">
        <span>Filas: {safeValue(data.row_count)}</span>
        <span>Con dato: {safeValue(data.rows_with_data)}</span>
        {data.with_xg !== undefined ? <span>Con xG cruzado: {safeValue(data.with_xg)}</span> : null}
        {data.with_market_value !== undefined ? <span>Con valor cruzado: {safeValue(data.with_market_value)}</span> : null}
        {data.with_both !== undefined ? <span>Con ambas señales: {safeValue(data.with_both)}</span> : null}
        {data.fallback_v3 !== undefined ? <span>Fallback v3: {safeValue(data.fallback_v3)}</span> : null}
        {data.v31_enriched !== undefined ? <span>Con contexto auxiliar: {safeValue(data.v31_enriched)}</span> : null}
        <span>Ultima actualizacion: {safeValue(data.last_updated)}</span>
        <span>Fuente: {safeValue(data.source)}</span>
      </div>
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-line bg-white/[0.03] p-4">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{label}</p>
      <p className="mt-2 text-2xl font-black text-white">{value}</p>
    </div>
  );
}
