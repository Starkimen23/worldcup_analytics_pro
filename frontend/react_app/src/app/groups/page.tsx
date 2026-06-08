"use client";

import { useEffect, useMemo, useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Input";
import { GroupTable } from "@/components/tables/GroupTable";
import { DataTable } from "@/components/tables/DataTable";
import { Alert } from "@/components/ui/Alert";
import { getOfficialGroups, groupPdfReportUrl } from "@/lib/api";
import { adaptOfficialGroups, type UiOfficialGroup } from "@/lib/adapters";
import { formatRank, num } from "@/lib/formatters";

export default function GroupsPage() {
  const [groups, setGroups] = useState<UiOfficialGroup[]>([]);
  const [selectedGroup, setSelectedGroup] = useState("Group A");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getOfficialGroups()
      .then((payload) => {
        const adapted = adaptOfficialGroups(payload);
        setGroups(adapted);
        if (adapted[0]) setSelectedGroup(adapted[0].groupName);
      })
      .catch((err) => setError(err.message));
  }, []);

  const group = useMemo(
    () => groups.find((item) => item.groupName === selectedGroup) || groups[0],
    [groups, selectedGroup]
  );
  const rows = (group?.teams || []).map((team) => ({
    seleccion: team.teamName,
    anfitrion: team.isHost ? "Anfitrion" : "",
    confederacion: team.confederation || "No disponible",
    fifa: formatRank(team.fifaRank),
    puntosFifa: num(team.fifaPoints),
    elo: num(team.eloRating, 0),
    fortaleza: num(team.modelScore),
    cobertura: team.modelStatusLabel
  }));

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Grupos oficiales"
        title="Grupos Oficiales Mundial 2026"
        subtitle="Grupos A-L conectados al backend, enriquecidos con ranking de referencia, Elo e indice estimado."
      />
      {error ? (
        <Alert title="No se pudieron cargar los grupos oficiales" kind="error">
          Endpoint esperado: /world-cup-2026/official-groups. {error}
        </Alert>
      ) : null}
      {!groups.length && !error ? <Alert title="Cargando grupos oficiales">Consultando datos reales desde FastAPI.</Alert> : null}

      <div className="grid gap-6 xl:grid-cols-3">
        {groups.map((item) => (
          <Card key={item.groupName} className="cursor-pointer" onClick={() => setSelectedGroup(item.groupName)}>
            <GroupTable groupName={item.groupName} groupLabel={item.groupLabel} teams={item.teams} />
          </Card>
        ))}
      </div>

      {group ? (
        <Card>
          <CardHeader title="Detalle de grupo" subtitle="Comparativa de las cuatro selecciones" />
          <Select value={selectedGroup} onChange={(event) => setSelectedGroup(event.target.value)} className="mb-5 max-w-xs">
            {groups.map((item) => (
              <option key={item.groupName} value={item.groupName}>
                {item.groupLabel}
              </option>
            ))}
          </Select>
          <DataTable
            rows={rows}
            columns={[
              { key: "seleccion", label: "Seleccion" },
              { key: "anfitrion", label: "Rol" },
              { key: "confederacion", label: "Confederacion" },
              { key: "fifa", label: "Ranking ref." },
              { key: "puntosFifa", label: "Puntos ref." },
              { key: "elo", label: "Rating Elo" },
              { key: "fortaleza", label: "Indice estimado" },
              { key: "cobertura", label: "Cobertura" }
            ]}
          />
          <div className="mt-5">
            <Button variant="secondary" onClick={() => window.open(groupPdfReportUrl(selectedGroup), "_blank")}>
              <Download className="h-4 w-4" />
              Descargar reporte PDF del grupo
            </Button>
          </div>
        </Card>
      ) : null}
    </div>
  );
}
