import { BookOpen, Database, Gauge, ShieldAlert } from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";

const terms = [
  {
    term: "xG",
    definition: "Goles esperados: estima la calidad de las ocasiones. No es un marcador prometido.",
    icon: Gauge
  },
  {
    term: "Elo",
    definition: "Rating dinámico que cambia según rival, resultado y contexto competitivo.",
    icon: BookOpen
  },
  {
    term: "Índice estimado",
    definition: "Señal comparativa de fuerza del modelo. Sirve para ordenar, no equivale a una probabilidad.",
    icon: Database
  },
  {
    term: "Incertidumbre",
    definition: "Partidos con probabilidades cercanas deben leerse como abiertos. Ninguna predicción garantiza el resultado.",
    icon: ShieldAlert
  }
];

export function ModelContextPanel({ compact = false }: { compact?: boolean }) {
  return (
    <Card>
      <CardHeader
        title="Cómo leer las métricas"
        subtitle="Glosario breve, fuentes y límites de Draft Analytica v4.1"
      />
      <div className={compact ? "grid gap-4 md:grid-cols-2" : "grid gap-5 md:grid-cols-2 xl:grid-cols-4"}>
        {terms.map(({ term, definition, icon: Icon }) => (
          <section key={term} className="border-l-2 border-cyan-400/45 pl-3">
            <div className="flex items-center gap-2">
              <Icon className="h-4 w-4 text-cyan-200" />
              <h4 className="text-sm font-bold text-white">{term}</h4>
            </div>
            <p className="mt-2 text-sm leading-6 text-slate-300">{definition}</p>
          </section>
        ))}
      </div>
      <details className="mt-5 border-t border-line pt-4 text-sm text-slate-300">
        <summary className="cursor-pointer font-semibold text-cyan-100">Fuentes y fiabilidad</summary>
        <p className="mt-3 leading-6">
          El modelo combina resultados internacionales, ranking FIFA, Elo dinámico, forma reciente, fuerza de rivales,
          descanso y resultados oficiales del Mundial 2026. La cobertura varía por selección; xG y valor de plantilla
          se muestran como contexto cuando existen. Las probabilidades son estimaciones prepartido y no ofrecen un
          margen de error fijo ni garantizan resultados.
        </p>
      </details>
    </Card>
  );
}
