import { ArrowRight, BrainCircuit, Database, LineChart, Shuffle, Trophy } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Alert } from "@/components/ui/Alert";

const pipeline = [
  { title: "Datos", icon: Database, text: "Historial internacional, grupos oficiales 2026, aliases controlados y señales contextuales con cobertura verificable." },
  { title: "Draft Analytica v4.1", icon: BrainCircuit, text: "Probabilidades 1X2 con Elo dinamico, forma reciente, sede neutral, pesos de clase y calibracion por temperatura." },
  { title: "Poisson v3.1", icon: LineChart, text: "Motor auxiliar para marcadores probables, goles esperados y heatmap de scorelines." },
  { title: "Simulacion", icon: Shuffle, text: "Monte Carlo de 48 selecciones: v4.1 aporta 1X2 y Poisson v3.1 aporta marcadores auxiliares." },
  { title: "Exportaciones", icon: Trophy, text: "Lecturas por partido, fase, campeon, grupos y outputs descargables ligeros." }
];

export default function MethodologyPage() {
  return (
    <div className="space-y-8">
      <PageHeader
        badge="Metodologia"
        title="Como funciona Copa del Mundo 2026"
        subtitle="Explicacion profesional del pipeline: probabilidades 1X2 con v4.1, scorelines con Poisson v3.1 auxiliar y limitaciones del producto."
      />

      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-5">
        {pipeline.map((step, index) => {
          const Icon = step.icon;
          return (
            <Card key={step.title}>
              <div className="mb-4 flex items-center justify-between">
                <div className="rounded-xl bg-cyan-400/10 p-2 text-cyan-200">
                  <Icon className="h-5 w-5" />
                </div>
                {index < pipeline.length - 1 ? <ArrowRight className="h-4 w-4 text-slate-600" /> : <Badge variant="gold">Final</Badge>}
              </div>
              <h3 className="font-black text-white">{step.title}</h3>
              <p className="mt-2 text-sm leading-6 text-slate-400">{step.text}</p>
            </Card>
          );
        })}
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader title="Modelo principal 1X2" subtitle="Draft Analytica v4.1 / v4_1_weighted_softmax_elo_form" />
          <div className="space-y-4 text-sm leading-7 text-slate-300">
            <p>
              <strong className="text-white">Draft Analytica v4.1:</strong> modelo entrenado con partidos internacionales historicos,
              Elo dinamico prepartido, forma reciente, fuerza de rivales, sede neutral, descanso y tipo de partido.
            </p>
            <p>
              V4.1 incorpora pesos de clase para reducir el sesgo home/draw y recalibracion por temperatura en validation.
              En partidos neutrales aplica simetrizacion para evitar sesgo por orden.
            </p>
            <p>
              xG y valor de plantilla se muestran como contexto/enriquecimiento cuando hay cobertura; no se presentan como señales
              centrales de Draft Analytica v4.
            </p>
          </div>
        </Card>
        <Card>
          <CardHeader title="Motor auxiliar y torneo" subtitle="Poisson v3.1 para scorelines y simulacion" />
          <ul className="space-y-3 text-sm text-slate-300">
            <li>Marcadores probables, goles esperados y heatmap se calculan con motor Poisson auxiliar v3.1.</li>
            <li>El simulador combina 1X2 v4.1 con matrices de marcador Poisson v3.1 y reporta ambas versiones.</li>
            <li>12 grupos de 4 selecciones.</li>
            <li>Clasifican top 2 de cada grupo.</li>
            <li>Clasifican los 8 mejores terceros.</li>
            <li>Ronda de 32 hasta final.</li>
            <li>Si no hay llave oficial completa, se usa una aproximacion documentada.</li>
          </ul>
        </Card>
      </div>

      <Alert title="Disclaimer responsable" kind="warning">
        Las probabilidades son estimaciones analiticas, no certezas. No garantizan resultados deportivos y no constituyen asesoria
        financiera ni recomendacion de apuestas.
      </Alert>
    </div>
  );
}
