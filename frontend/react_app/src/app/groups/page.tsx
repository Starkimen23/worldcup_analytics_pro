"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ListFilter, X } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { GroupTable } from "@/components/tables/GroupTable";
import { DataTable } from "@/components/tables/DataTable";
import { Alert } from "@/components/ui/Alert";
import { ModelContextPanel } from "@/components/cards/ModelContextPanel";
import { getOfficialGroups } from "@/lib/api";
import { adaptOfficialGroups, type UiOfficialGroup } from "@/lib/adapters";
import { formatRank, num } from "@/lib/formatters";

export default function GroupsPage() {
  const [groups, setGroups] = useState<UiOfficialGroup[]>([]);
  const [selectedGroup, setSelectedGroup] = useState("Group A");
  const [detailOpen, setDetailOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const detailPanelRef = useRef<HTMLElement | null>(null);
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    getOfficialGroups()
      .then((payload) => {
        const adapted = adaptOfficialGroups(payload);
        setGroups(adapted);
        if (adapted[0]) setSelectedGroup(adapted[0].groupName);
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!detailOpen) return;
    const previousActive = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.requestAnimationFrame(() => closeButtonRef.current?.focus());
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setDetailOpen(false);
      if (event.key === "Tab" && detailPanelRef.current) {
        const focusable = Array.from(detailPanelRef.current.querySelectorAll<HTMLElement>('button, a[href], select, input, [tabindex]:not([tabindex="-1"])'));
        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    }
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("keydown", closeOnEscape);
      document.body.style.overflow = previousOverflow;
      previousActive?.focus();
    };
  }, [detailOpen]);

  const group = useMemo(
    () => groups.find((item) => item.groupName === selectedGroup) || groups[0],
    [groups, selectedGroup]
  );
  const rows = useMemo(() => (group?.teams || []).map((team) => ({
    seleccion: team.teamName,
    anfitrion: team.isHost ? "Anfitrión" : "-",
    confederacion: team.confederation || "Sin dato",
    fifa: formatRank(team.fifaRank),
    puntosFifa: num(team.fifaPoints),
    elo: num(team.eloRating, 0),
    fortaleza: num(team.modelScore),
    cobertura: team.modelStatusLabel
  })), [group]);

  function openGroup(groupName: string) {
    setSelectedGroup(groupName);
    setDetailOpen(true);
  }

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Grupos oficiales"
        title="Grupos Oficiales Mundial 2026"
        subtitle="Vista global de los grupos A-L con acceso inmediato al detalle, ranking de referencia, Elo e índice estimado."
      />
      {error ? (
        <Alert title="No se pudieron cargar los grupos oficiales" kind="error">
          No fue posible consultar los grupos. {error}
        </Alert>
      ) : null}
      {!groups.length && !error ? <Alert title="Cargando grupos oficiales">Consultando las selecciones clasificadas.</Alert> : null}

      {groups.length ? (
        <Card>
          <CardHeader title="Ir a un grupo" subtitle="Selecciona un grupo para abrir su comparativa sin desplazarte al final de la página." />
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <Select value={selectedGroup} onChange={(event) => openGroup(event.target.value)} className="max-w-sm" aria-label="Seleccionar grupo">
              {groups.map((item) => <option key={item.groupName} value={item.groupName}>{item.groupLabel}</option>)}
            </Select>
            <button type="button" className="inline-flex items-center justify-center gap-2 rounded-xl border border-line px-4 py-2 text-sm font-semibold text-slate-200 hover:border-cyan-300/60 hover:text-white" onClick={() => setDetailOpen(true)} aria-haspopup="dialog" aria-expanded={detailOpen}>
              <ListFilter className="h-4 w-4" />
              Abrir detalle
            </button>
          </div>
        </Card>
      ) : null}

      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
        {groups.map((item) => (
          <button key={item.groupName} type="button" className="text-left" onClick={() => openGroup(item.groupName)} aria-label={`Abrir detalle de ${item.groupLabel}`}>
            <Card className={item.groupName === selectedGroup ? "h-full border-cyan-300/60" : "h-full transition hover:border-cyan-300/45"}>
              <GroupTable groupName={item.groupName} groupLabel={item.groupLabel} teams={item.teams} />
            </Card>
          </button>
        ))}
      </div>

      <ModelContextPanel compact />

      {detailOpen && group ? (
        <>
          <button type="button" className="fixed inset-0 z-40 bg-black/65" onClick={() => setDetailOpen(false)} aria-label="Cerrar detalle de grupo" />
          <aside ref={detailPanelRef} className="fixed inset-y-0 right-0 z-50 w-full max-w-3xl overflow-y-auto border-l border-line bg-command-950 p-4 shadow-2xl sm:p-6" role="dialog" aria-modal="true" aria-labelledby="group-detail-title">
            <div className="mb-5 flex items-start justify-between gap-4 border-b border-line pb-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-200">{group.groupLabel}</p>
                <h2 id="group-detail-title" className="mt-1 text-xl font-black text-white">Detalle y comparativa</h2>
                <p className="mt-1 text-sm text-slate-300">Las cuatro selecciones del grupo y sus señales disponibles.</p>
              </div>
              <button ref={closeButtonRef} type="button" className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-line text-slate-200 hover:text-white" onClick={() => setDetailOpen(false)} aria-label="Cerrar panel" title="Cerrar">
                <X className="h-5 w-5" />
              </button>
            </div>
            <DataTable
              rows={rows}
              columns={[
                { key: "seleccion", label: "Selección" },
                { key: "anfitrion", label: "Rol" },
                { key: "confederacion", label: "Confederación" },
                { key: "fifa", label: "Ranking ref." },
                { key: "puntosFifa", label: "Puntos ref." },
                { key: "elo", label: "Rating Elo" },
                { key: "fortaleza", label: "Índice estimado" },
                { key: "cobertura", label: "Cobertura" }
              ]}
              searchable={false}
              pagination={false}
              stickyFirstColumn
              exportFileName={`${group.groupName.replace(/\s+/g, "-").toLowerCase()}-comparativa.csv`}
            />
          </aside>
        </>
      ) : null}
    </div>
  );
}
