"use client";

import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Card, CardHeader } from "@/components/ui/Card";
import { DataTable } from "@/components/tables/DataTable";
import { getFeedback } from "@/lib/api";
import { getStoredUser } from "@/lib/auth";

const typeLabels: Record<string, string> = {
  bug: "Error",
  suggestion: "Sugerencia",
  model_feedback: "Feedback del modelo",
  design_feedback: "Feedback de diseno",
  visual_error: "Error visual",
  strange_model_result: "Resultado extrano del modelo",
  mobile_issue: "Problema en celular",
  hard_to_read_chart: "Grafica dificil de leer",
  content_suggestion: "Sugerencia de contenido",
  other: "Otro"
};

export default function AdminFeedbackPage() {
  const user = getStoredUser();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user?.role !== "admin") return;
    getFeedback(200)
      .then((payload) => setRows(payload.feedback || []))
      .catch((err) => setError(err instanceof Error ? err.message : "No se pudo cargar feedback."));
  }, [user?.role]);

  if (user?.role !== "admin") {
    return <Alert title="Acceso restringido" kind="warning">Solo usuarios admin pueden ver comentarios de beta.</Alert>;
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader title="Feedback de usuarios beta" subtitle="Comentarios guardados en JSONL local del backend." />
        {error ? <Alert title="Error" kind="error">{error}</Alert> : null}
        <DataTable
          rows={rows}
          columns={[
            { key: "timestamp", label: "Fecha" },
            { key: "username", label: "Usuario" },
            { key: "page", label: "Pagina" },
            { key: "type", label: "Tipo", render: (row) => typeLabels[String(row.type)] || "Otro" },
            { key: "device", label: "Dispositivo" },
            { key: "severity", label: "Severidad" },
            { key: "rating", label: "Rating" },
            { key: "message", label: "Mensaje" }
          ]}
          empty="Todavia no hay comentarios registrados."
        />
      </Card>
    </div>
  );
}
