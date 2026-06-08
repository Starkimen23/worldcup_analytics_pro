"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { DataTable } from "@/components/tables/DataTable";
import { getPlayerDetail, type PlayerDetailResponse } from "@/lib/api";
import { eurCompact, formatFieldLabel, safeValue } from "@/lib/formatters";

export default function PlayerDetailPage({ params }: { params: { player_id: string } }) {
  const [payload, setPayload] = useState<PlayerDetailResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getPlayerDetail(params.player_id)
      .then(setPayload)
      .catch((err) => setError(err.message));
  }, [params.player_id]);

  const player = (payload?.player || {}) as Record<string, unknown>;
  const goals = (payload?.goals || []) as Record<string, unknown>[];
  const matches = (payload?.matches || []) as Record<string, unknown>[];

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Detalle de jugador"
        title={safeValue(player.display_name, "Jugador")}
        subtitle="Perfil individual construido desde jugadores, apariciones, goles, tarjetas y valor de mercado cuando existen en la cobertura actual."
      />
      {error ? <Alert title="No se pudo cargar jugador" kind="error">{error}</Alert> : null}
      <Link href="/players">
        <Button variant="ghost">Volver a jugadores</Button>
      </Link>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Info label="Seleccion" value={safeValue(player.teams)} />
        <Info label="Posicion" value={safeValue(player.position)} />
        <Info label="Edad" value={safeValue(player.age)} />
        <Info label="Valor mercado" value={eurCompact(player.market_value_eur as number | string | null)} />
        <Info label="Partidos" value={safeValue(player.matches_played)} />
        <Info label="Titularidades" value={safeValue(player.starts)} />
        <Info label="Goles" value={safeValue(player.goals)} />
        <Info label="Tarjetas" value={`${safeValue(player.yellow_cards, "0")} amarillas / ${safeValue(player.red_cards, "0")} rojas`} />
      </div>
      {payload?.coverage_note ? <Alert title="Cobertura de datos" kind="info">{String(payload.coverage_note)}</Alert> : null}
      <Card>
        <CardHeader title="Cobertura y fuente" subtitle="Campos disponibles para este jugador" />
        <div className="grid gap-3 md:grid-cols-3">
          <Info label="Cobertura" value={safeValue(player.data_coverage_status)} />
          <Info label="Fuente valor" value={safeValue(player.market_value_source)} />
          <Info label="Fecha valor" value={safeValue(player.market_value_as_of_date)} />
        </div>
      </Card>
      <Card>
        <CardHeader title="Goles registrados" subtitle="Eventos de gol disponibles en el dataset historico." />
        <DataTable
          rows={goals}
          columns={["tournament_name", "match_name", "team_name", "minute_label", "penalty", "own_goal"].map((key) => ({ key, label: formatFieldLabel(key) }))}
          empty="No hay goles registrados para este jugador."
        />
      </Card>
      <Card>
        <CardHeader title="Apariciones registradas" subtitle="Partidos en los que aparece el jugador dentro del dataset." />
        <DataTable
          rows={matches}
          columns={["tournament_name", "match_name", "team_name", "position_name", "starter", "substitute"].map((key) => ({ key, label: formatFieldLabel(key) }))}
          empty="No hay apariciones registradas para este jugador."
        />
      </Card>
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-line bg-white/[0.03] p-4">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{label}</p>
      <p className="mt-2 text-lg font-black text-white">{value}</p>
    </div>
  );
}
