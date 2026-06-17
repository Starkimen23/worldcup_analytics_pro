"use client";

import { useState } from "react";
import { Check, Clipboard, ExternalLink } from "lucide-react";
import { FeatureGate } from "@/components/auth/FeatureGate";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { API_BASE_URL } from "@/lib/constants";
import { useI18n } from "@/lib/i18n";

const endpoints = [
  { method: "GET", path: "/health", purposeEs: "Estado y versión del servicio", purposeEn: "Service status and version" },
  { method: "GET", path: "/rankings", purposeEs: "Rankings y señales disponibles", purposeEn: "Rankings and available signals" },
  { method: "GET", path: "/world-cup-2026/official-groups", purposeEs: "Grupos oficiales", purposeEn: "Official groups" },
  { method: "GET", path: "/world-cup-2026/results", purposeEs: "Calendario y resultados", purposeEn: "Fixtures and results" },
  { method: "POST", path: "/predict/match", purposeEs: "Predicción de un partido", purposeEn: "Single-match prediction" }
];

export default function DevelopersPage() {
  const { language } = useI18n();
  const [copied, setCopied] = useState(false);
  const isEnglish = language === "en";

  async function copyBaseUrl() {
    await navigator.clipboard.writeText(API_BASE_URL);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  }

  return (
    <FeatureGate feature="api_access">
      <div className="space-y-8">
        <PageHeader
          badge={isEnglish ? "Developers" : "Desarrolladores"}
          title={isEnglish ? "Draft Analytica API" : "API de Draft Analytica"}
          subtitle={isEnglish ? "Discover the existing FastAPI service, its live schema and the main WC2026 resources." : "Consulta el servicio FastAPI existente, su esquema vivo y los principales recursos de WC2026."}
        />

        <Alert title={isEnglish ? "Access and responsible use" : "Acceso y uso responsable"} kind="info">
          {isEnglish ? "API access follows the same account and plan permissions as the web application. Predictions are analytical estimates, not guaranteed outcomes." : "El acceso a la API respeta los mismos permisos de cuenta y plan que la aplicación web. Las predicciones son estimaciones analíticas, no resultados garantizados."}
        </Alert>

        <Card>
          <CardHeader title={isEnglish ? "Base URL" : "URL base"} subtitle={isEnglish ? "Use the environment-specific address shown below." : "Usa la dirección correspondiente al entorno mostrada abajo."} />
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <code className="min-w-0 flex-1 overflow-x-auto rounded-lg border border-line bg-command-950 p-3 text-sm text-cyan-100">{API_BASE_URL}</code>
            <button type="button" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-line px-4 text-sm font-bold text-slate-200 hover:text-white" onClick={copyBaseUrl}>
              {copied ? <Check className="h-4 w-4 text-pitch-500" /> : <Clipboard className="h-4 w-4" />}
              {copied ? (isEnglish ? "Copied" : "Copiada") : (isEnglish ? "Copy" : "Copiar")}
            </button>
          </div>
          <div className="mt-4 flex flex-wrap gap-3">
            <ApiLink href={`${API_BASE_URL}/docs`}>Swagger UI</ApiLink>
            <ApiLink href={`${API_BASE_URL}/openapi.json`}>OpenAPI JSON</ApiLink>
          </div>
        </Card>

        <Card>
          <CardHeader title={isEnglish ? "Main resources" : "Recursos principales"} subtitle={isEnglish ? "The live OpenAPI schema remains the source of truth." : "El esquema OpenAPI en vivo se mantiene como fuente de verdad."} />
          <div className="overflow-x-auto rounded-lg border border-line">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-command-900 text-xs uppercase tracking-[0.12em] text-slate-400">
                <tr><th className="px-4 py-3">HTTP</th><th className="px-4 py-3">Endpoint</th><th className="px-4 py-3">{isEnglish ? "Purpose" : "Uso"}</th></tr>
              </thead>
              <tbody>
                {endpoints.map((endpoint) => (
                  <tr key={`${endpoint.method}-${endpoint.path}`} className="border-t border-line text-slate-200">
                    <td className="px-4 py-3 font-black text-gold">{endpoint.method}</td>
                    <td className="px-4 py-3 font-mono text-cyan-100">{endpoint.path}</td>
                    <td className="px-4 py-3">{isEnglish ? endpoint.purposeEn : endpoint.purposeEs}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </FeatureGate>
  );
}

function ApiLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-cyan-300/35 bg-cyan-400/10 px-4 text-sm font-bold text-cyan-100 hover:border-cyan-300/70 hover:text-white" href={href} target="_blank" rel="noreferrer">
      {children}<ExternalLink className="h-4 w-4" />
    </a>
  );
}
