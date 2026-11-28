"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import {
  ArrowRight,
  BarChart3,
  CalendarCheck,
  Gauge,
  Network,
  Shield,
  Swords,
  Trophy
} from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Card, CardHeader } from "@/components/ui/Card";
import { MetricCard } from "@/components/cards/MetricCard";
import { BarChartCard } from "@/components/charts/BarChartCard";
import { DonutChartCard } from "@/components/charts/DonutChartCard";
import { DataTable } from "@/components/tables/DataTable";
import { BrandWatermark } from "@/components/brand/BrandWatermark";
import {
  getHealth,
  getRankings,
  getRoundOf32Bracket,
  getWc2026Results,
  type ApiHealth,
  type RankingRow,
  type RoundOf32Response,
  type Wc2026ResultsResponse
} from "@/lib/api";
import { adaptBracketRound, adaptRankings } from "@/lib/adapters";
import { AUTHOR_NAME, GITHUB_URL, LINKEDIN_URL } from "@/lib/brand";
import { num, safeValue } from "@/lib/formatters";

const quickActions: Array<{
  title: string;
  description: string;
  href: string;
  icon: LucideIcon;
}> = [
  {
    title: "Bracket de 16avos",
    description: "Revisa los cruces actuales y lanza escenarios desde eliminatorias.",
    href: "/simulator",
    icon: Trophy
  },
  {
    title: "Simulador de partido",
    description: "Compara dos selecciones con 1X2, xG, scorelines y drivers.",
    href: "/match-center",
    icon: Swords
  },
  {
    title: "Rankings",
    description: "Ordena el mapa competitivo por rating v3.1 y contexto FIFA.",
    href: "/rankings",
    icon: Shield
  },
  {
    title: "Resultados",
    description: "Consulta marcadores cargados y estado de fixtures del Mundial.",
    href: "/results",
    icon: CalendarCheck
  }
];

export default function DashboardPage() {
  const [health, setHealth] = useState<ApiHealth | null>(null);
  const [rankings, setRankings] = useState<RankingRow[]>([]);
  const [roundOf32, setRoundOf32] = useState<RoundOf32Response | null>(null);
  const [results, setResults] = useState<Wc2026ResultsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.allSettled([
      getHealth(),
      getRankings(80, true),
      getRoundOf32Bracket(),
      getWc2026Results()
    ]).then(([healthResult, rankingsResult, roundResult, resultsResult]) => {
      if (!active) return;
      if (healthResult.status === "fulfilled") setHealth(healthResult.value);
      if (rankingsResult.status === "fulfilled") setRankings(rankingsResult.value.rankings || []);
      if (roundResult.status === "fulfilled") setRoundOf32(roundResult.value);
      if (resultsResult.status === "fulfilled") setResults(resultsResult.value);
      if ([healthResult, rankingsResult, roundResult, resultsResult].some((result) => result.status === "rejected")) {
        setError("Algunas fuentes no respondieron. Mostramos lo disponible.");
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const adaptedRankings = useMemo(() => adaptRankings(rankings), [rankings]);
  const topRankingChart = adaptedRankings.slice(0, 10).map((row) => ({
    team: row.teamName,
    score: Number(row.modelScore || 0)
  }));
  const matches = results?.matches || [];
  const finalMatches = matches.filter((match) => match.status === "final").length;
  const liveMatches = matches.filter((match) => match.status === "live").length;
  const pendingMatches = matches.filter((match) => match.status === "pending").length;
  const roundMatches = useMemo(() => adaptBracketRound(roundOf32?.round_of_32 || []), [roundOf32]);
  const featuredRoundMatches = roundMatches.slice(0, 6).map((match) => ({
    partido: match.matchId,
    cruce: `${match.teamA} vs ${match.teamB}`,
    slotA: match.slotALabel || "",
    slotB: match.slotBLabel || ""
  }));
  const recentMatches = matches.slice(0, 8).map((match) => ({
    estado: statusLabel(match.status),
    partido: `${safeValue(match.home_team)} vs ${safeValue(match.away_team)}`,
    marcador: match.score || "Pendiente",
    grupo: match.group_name || match.phase || "",
    fecha: match.date || match.datetime || ""
  }));

  return (
    <div className="space-y-7">
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
        className="overflow-hidden rounded-lg border border-line bg-command-850 p-6 shadow-glass md:p-7"
      >
        <div className="grid gap-6 xl:grid-cols-[1fr_0.9fr] xl:items-end">
          <div>
            <p className="text-xs font-bold uppercase text-blue-600">{AUTHOR_NAME} — Caso de Estudio</p>
            <h1 className="mt-2 text-3xl font-black leading-tight text-slate-900 sm:text-5xl">WC2026 Analytics Lab</h1>
            <p className="mt-4 max-w-3xl text-sm leading-7 text-[rgb(var(--muted))] sm:text-base">
              Centro de inteligencia del Mundial 2026: cruces de 16avos, estado de partidos, ranking de fuerzas y accesos rapidos para simular escenarios.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <PulseStat label="API" value={health?.status === "ok" ? "Online" : "Revisando"} />
            <PulseStat label="16avos" value={`${roundOf32?.count || 0}/32`} />
            <PulseStat label="Partidos FT" value={String(finalMatches)} />
          </div>
        </div>
      </motion.section>

      <BrandWatermark variant="badge" />

      {error ? <Alert title="Datos parciales" kind="warning">{error}</Alert> : null}

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <MetricCard title="Clasificados a 16avos" value={roundOf32?.count || "Cargando"} subtitle="desde tabla live" />
        <MetricCard title="Cruces activos" value={roundMatches.length || "Cargando"} subtitle="plantilla de bracket local" />
        <MetricCard title="Marcadores finales" value={finalMatches || "0"} subtitle={`${liveMatches} en vivo / ${pendingMatches} pendientes`} />
        <MetricCard title="Top ranking" value={adaptedRankings[0]?.teamName || "Cargando"} subtitle={adaptedRankings[0]?.modelScore ? `score ${num(adaptedRankings[0].modelScore, 2)}` : "modelo v3.1"} />
      </section>

      <section className="grid gap-4 lg:grid-cols-4">
        {quickActions.map((action, index) => (
          <motion.div
            key={action.href}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.04 * index, duration: 0.25 }}
          >
            <QuickAction {...action} />
          </motion.div>
        ))}
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <BarChartCard
          title="Top 10 del modelo"
          subtitle="Rating v3.1 en selecciones elegibles."
          data={topRankingChart}
          xKey="score"
          yKey="team"
          layout="vertical"
          color="#22D3EE"
        />
        <DonutChartCard
          title="Estado de partidos"
          subtitle="Distribucion actual del feed WC2026."
          data={[
            { name: "Finales", value: finalMatches },
            { name: "En vivo", value: liveMatches },
            { name: "Pendientes", value: pendingMatches }
          ]}
        />
      </section>

      <section className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
        <Card>
          <CardHeader title="16avos en pantalla" subtitle="Primeros cruces cargados desde el bracket actual." />
          <DataTable
            rows={featuredRoundMatches}
            columns={[
              { key: "partido", label: "ID" },
              { key: "cruce", label: "Cruce" },
              { key: "slotA", label: "Slot A" },
              { key: "slotB", label: "Slot B" }
            ]}
            empty="No hay cruces cargados todavia."
          />
          <Link href="/simulator" className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-cyan-400 transition hover:text-cyan-200">
            Abrir bracket completo
            <ArrowRight className="h-4 w-4" />
          </Link>
        </Card>
        <Card>
          <CardHeader title="Partidos recientes" subtitle="Resultados y pendientes desde el feed actual." />
          <DataTable
            rows={recentMatches}
            columns={[
              { key: "estado", label: "Estado" },
              { key: "partido", label: "Partido" },
              { key: "marcador", label: "Marcador" },
              { key: "grupo", label: "Grupo" }
            ]}
            empty="No hay partidos cargados."
          />
        </Card>
      </section>

      <section className="grid gap-5 lg:grid-cols-[0.8fr_1.2fr]">
        <Card>
          <CardHeader title="Lectura rapida" subtitle="Que revisar al entrar." />
          <div className="space-y-3 text-sm leading-6 text-[rgb(var(--muted))]">
            <DashboardNote icon={Network} text="Empieza por 16avos para ver el mapa del torneo." />
            <DashboardNote icon={Gauge} text="Usa rankings para detectar favoritos y focos de sorpresa." />
            <DashboardNote icon={BarChart3} text="Simula partido si quieres explicar un cruce puntual." />
          </div>
        </Card>
        <div className="rounded-lg border border-cyan-400/20 bg-command-850/85 p-5 shadow-sm">
          <p className="text-xs font-bold uppercase text-cyan-400">Soporte y metodologia</p>
          <h2 className="mt-2 text-2xl font-black text-[rgb(var(--ink))]">Probabilidad, no promesa.</h2>
          <p className="mt-3 text-sm leading-6 text-[rgb(var(--muted))]">
            Las probabilidades y simulaciones se generan con modelos v4.1 (Softmax Elo/Forma) y P3H (scorelines Poisson). Explora la metodologia o revisa el repositorio en{" "}
            <a className="font-bold text-blue-700 hover:text-blue-900" href={GITHUB_URL} target="_blank" rel="noreferrer">GitHub</a>{" "}y{" "}
            <a className="font-bold text-blue-700 hover:text-blue-900" href={LINKEDIN_URL} target="_blank" rel="noreferrer">LinkedIn</a>.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <LinkButton href="/methodology">Ver metodologia</LinkButton>
            <LinkButton href="/groups">Grupos oficiales</LinkButton>
          </div>
        </div>
      </section>
    </div>
  );
}

function QuickAction({
  title,
  description,
  href,
  icon: Icon
}: {
  title: string;
  description: string;
  href: string;
  icon: LucideIcon;
}) {
  return (
    <Link
      href={href}
      className="group block h-full rounded-lg border border-line bg-command-850/80 p-5 shadow-sm transition hover:-translate-y-1 hover:border-blue-500/30 hover:shadow-glass"
    >
      <Icon className="h-5 w-5 text-cyan-400" />
      <h2 className="mt-4 text-base font-black text-[rgb(var(--ink))]">{title}</h2>
      <p className="mt-2 min-h-12 text-sm leading-6 text-[rgb(var(--muted))]">{description}</p>
      <span className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-cyan-400 transition group-hover:translate-x-1">
        Abrir
        <ArrowRight className="h-4 w-4" />
      </span>
    </Link>
  );
}

function PulseStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-command-900 p-3">
      <div className="flex items-center gap-2">
        <span className="h-2 w-2 rounded-full bg-pitch-500 shadow-[0_0_12px_rgba(45,212,111,0.45)]" />
        <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{label}</p>
      </div>
      <p className="mt-2 text-lg font-black text-[rgb(var(--ink))]">{value}</p>
    </div>
  );
}

function DashboardNote({ icon: Icon, text }: { icon: LucideIcon; text: string }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-line bg-command-900 p-3">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
      <span>{text}</span>
    </div>
  );
}

function LinkButton({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex min-h-10 items-center justify-center rounded-lg border border-line bg-command-850 px-4 py-2 text-sm font-bold text-[rgb(var(--ink))] transition hover:border-blue-500/30"
    >
      {children}
    </Link>
  );
}

function statusLabel(status?: string) {
  if (status === "final") return "Final";
  if (status === "live") return "En vivo";
  return "Pendiente";
}
