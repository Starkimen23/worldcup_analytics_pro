"use client";

import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Database,
  Gauge,
  LineChart,
  Network,
  Play,
  ShieldCheck,
  Sparkles,
  Target,
  Trophy,
  Users,
  Zap,
  type LucideIcon
} from "lucide-react";
import { AccessibilityControls } from "@/components/layout/AccessibilityControls";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { Badge } from "@/components/ui/Badge";
import { useI18n } from "@/lib/i18n";

const portfolioMetrics = [
  { label: "Dashboards", value: "7", detail: "Producto, torneo y modelo" },
  { label: "Modelo", value: "v3.1", detail: "Elo, FIFA, xG y senales" },
  { label: "Escenarios", value: "10k+", detail: "Simulaciones por corrida" },
  { label: "Narrativa", value: "Data story", detail: "Insight listo para entrevistas" }
];

const heroKpis = [
  { label: "Win probability", value: "49%", change: "+6.4 vs baseline" },
  { label: "Upset risk", value: "27%", change: "volatile bracket" },
  { label: "Model confidence", value: "82", change: "stable signal" }
];

const probabilityRows = [
  { label: "Francia", value: 49, tone: "cyan" },
  { label: "Empate", value: 27, tone: "gold" },
  { label: "Mexico", value: 24, tone: "green" }
] as const;

const evidenceProjects = [
  {
    title: "Match Intelligence Center",
    description: "Lectura 1X2, xG, scorelines, drivers de ventaja y riesgos explicables para comparar selecciones.",
    href: "/match-center",
    icon: Play,
    tags: ["Probabilidad", "xG", "Explicabilidad"]
  },
  {
    title: "Tournament Scenario Lab",
    description: "Simulacion del Mundial 2026 con bracket, rutas a la final y sensibilidad por cruces.",
    href: "/simulator",
    icon: Trophy,
    tags: ["Monte Carlo", "Bracket", "Forecasting"]
  },
  {
    title: "Ranking & Team Signals",
    description: "Tabla analitica de selecciones con rating del modelo, contexto FIFA, favoritos y senales por pais.",
    href: "/rankings",
    icon: Users,
    tags: ["Data table", "Scouting", "Signals"]
  },
  {
    title: "Model Methodology Notebook",
    description: "Documentacion de fuentes, limites, supuestos y capas productivas para defender decisiones tecnicas.",
    href: "/methodology",
    icon: BookOpen,
    tags: ["Docs", "ML pipeline", "Governance"]
  }
];

const analyticPillars = [
  {
    title: "Producto de datos",
    text: "La interfaz se presenta como un sistema real: estado de API, feeds, rankings, simulaciones y lectura accionable.",
    icon: Database
  },
  {
    title: "Historia profesional",
    text: "Cada modulo funciona como evidencia de portafolio para entrevistas de data analytics, BI o data science.",
    icon: BarChart3
  },
  {
    title: "Criterio deportivo",
    text: "El lenguaje visual mantiene energia de futbol sin caer en exceso de contraste ni estetica generica.",
    icon: Target
  }
];

const workflow = [
  ["01", "Ingesta y contexto", "Resultados, rankings, ratings, calendario, grupos y senales de equipo."],
  ["02", "Modelo probabilistico", "Capas Elo/FIFA/xG, ajuste por forma, mercado y fuerza relativa."],
  ["03", "Simulacion", "Partidos, bracket, escenarios de torneo y distribucion de resultados."],
  ["04", "Dashboard narrativo", "Visualizaciones, insight ejecutivo y explicacion lista para portafolio."]
];

const snapshotRows = [
  ["Top model team", "Francia", "89.4"],
  ["Most volatile group", "Grupo D", "31%"],
  ["Best underdog story", "Marruecos", "18%"],
  ["Final path pressure", "Alta", "0.72"]
];

export default function HomePage() {
  const { t } = useI18n();

  return (
    <main className="min-h-screen overflow-hidden bg-command-950 text-[rgb(var(--ink))]">
      <header className="fixed inset-x-0 top-0 z-50 border-b border-line bg-command-950/85 px-5 py-4 backdrop-blur-2xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
          <Link href="/" className="min-w-0">
            <p className="text-sm font-black uppercase text-[rgb(var(--ink))]">Draft Analytica</p>
            <p className="text-xs font-semibold text-[rgb(var(--muted))]">{t("home.brandSubline")}</p>
          </Link>

          <nav className="hidden items-center gap-2 lg:flex" aria-label="Portfolio sections">
            <NavLink href="/dashboard">Dashboard</NavLink>
            <NavLink href="/match-center">Match Center</NavLink>
            <NavLink href="/methodology">Metodologia</NavLink>
          </nav>

          <nav className="flex items-center justify-end gap-2" aria-label="Home actions">
            <div className="hidden sm:block">
              <AccessibilityControls compact />
            </div>
            <LanguageToggle compact />
            <Link
              href="/login"
              className="hidden min-h-9 items-center rounded-lg px-3 py-2 text-sm font-bold text-[rgb(var(--muted))] transition hover:bg-command-850 hover:text-[rgb(var(--ink))] sm:inline-flex"
            >
              {t("home.signIn")}
            </Link>
            <Link
              href="/register?next=/pricing"
              className="inline-flex min-h-9 items-center rounded-lg bg-cyan-500 px-4 py-2 text-sm font-black text-command-950 shadow-glow transition hover:-translate-y-0.5 hover:bg-cyan-400"
            >
              {t("home.register")}
            </Link>
          </nav>
        </div>
      </header>

      <section className="relative border-b border-line">
        <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(34,211,238,0.08),transparent_34%,rgba(226,184,71,0.08)),linear-gradient(180deg,rgba(6,10,15,0.10),rgba(6,10,15,0.94))]" />
        <div className="relative z-10 mx-auto grid min-h-[88svh] max-w-7xl gap-10 px-5 pb-16 pt-28 lg:grid-cols-[0.88fr_1.12fr] lg:items-center">
          <div>
            <div className="flex flex-wrap gap-2">
              <Badge variant="blue">Sports analytics portfolio</Badge>
              <Badge variant="gold">World Cup 2026</Badge>
            </div>
            <h1 className="mt-6 max-w-3xl text-5xl font-black leading-none text-[rgb(var(--ink))] sm:text-6xl lg:text-7xl">
              Draft Analytica
            </h1>
            <p className="mt-5 max-w-2xl text-lg leading-8 text-[rgb(var(--muted))]">
              Una vitrina premium de dashboards deportivos, simulacion probabilistica y storytelling analitico para demostrar criterio de producto, BI y data science.
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link
                href="/dashboard"
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-cyan-500 px-6 py-3 text-sm font-black text-command-950 shadow-glow transition hover:-translate-y-0.5 hover:bg-cyan-400"
              >
                <BarChart3 className="h-4 w-4" />
                Ver dashboard
              </Link>
              <Link
                href="/wc2026-pass"
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg border border-line bg-command-850/80 px-6 py-3 text-sm font-black text-[rgb(var(--ink))] backdrop-blur transition hover:-translate-y-0.5 hover:border-gold/40"
              >
                {t("home.includes")}
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="mt-8 grid gap-3 sm:grid-cols-2">
              {portfolioMetrics.map((metric) => (
                <div key={metric.label} className="rounded-lg border border-line bg-command-900/70 p-4 premium-ring">
                  <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{metric.label}</p>
                  <p className="mt-2 data-mono text-2xl font-black text-[rgb(var(--ink))]">{metric.value}</p>
                  <p className="mt-1 text-xs leading-5 text-[rgb(var(--muted))]">{metric.detail}</p>
                </div>
              ))}
            </div>

            <p className="mt-5 max-w-2xl text-xs leading-6 text-[rgb(var(--muted))]">
              {t("home.disclaimer")}
            </p>
          </div>

          <AnalystDashboardPreview />
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 py-16">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div>
            <Badge variant="green">Portfolio de evidencias</Badge>
            <h2 className="mt-4 max-w-3xl text-3xl font-black leading-tight text-[rgb(var(--ink))] md:text-5xl">
              Dashboards que cuentan una historia de datos completa.
            </h2>
          </div>
          <p className="max-w-xl text-sm leading-7 text-[rgb(var(--muted))]">
            La pagina ahora abre como portafolio: primero muestra capacidad visual y analitica, despues conecta a modulos reales del producto.
          </p>
        </div>

        <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {evidenceProjects.map((project) => (
            <EvidenceCard key={project.title} {...project} />
          ))}
        </div>
      </section>

      <section className="border-y border-line bg-command-900/70">
        <div className="mx-auto grid max-w-7xl gap-8 px-5 py-16 lg:grid-cols-[0.9fr_1.1fr] lg:items-start">
          <div>
            <Badge variant="gold">Analitica deportiva</Badge>
            <h2 className="mt-4 text-3xl font-black leading-tight text-[rgb(var(--ink))] md:text-5xl">
              Del dato crudo a una decision visual defendible.
            </h2>
            <p className="mt-5 text-base leading-8 text-[rgb(var(--muted))]">
              La experiencia mezcla producto, modelado y comunicacion ejecutiva: tres senales fuertes para reclutadores que buscan evidencia practica, no solo capturas aisladas.
            </p>

            <div className="mt-8 grid gap-3">
              {analyticPillars.map(({ title, text, icon: Icon }) => (
                <div key={title} className="flex items-start gap-3 rounded-lg border border-line bg-command-850/75 p-4">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-cyan-500/10 text-cyan-400">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="font-black text-[rgb(var(--ink))]">{title}</h3>
                    <p className="mt-1 text-sm leading-6 text-[rgb(var(--muted))]">{text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="grid gap-4">
            {workflow.map(([step, title, description]) => (
              <div key={step} className="grid grid-cols-[3.25rem_1fr] gap-4 rounded-lg border border-line bg-command-850/85 p-4 premium-ring">
                <div className="grid h-12 w-12 place-items-center rounded-lg border border-cyan-400/25 bg-command-900 data-mono text-sm font-black text-cyan-400">
                  {step}
                </div>
                <div>
                  <h3 className="font-black text-[rgb(var(--ink))]">{title}</h3>
                  <p className="mt-1 text-sm leading-6 text-[rgb(var(--muted))]">{description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-5 px-5 py-16 lg:grid-cols-[1.05fr_0.95fr]">
        <SnapshotPanel />
        <div className="grid gap-4 sm:grid-cols-2">
          <FeatureBand icon={LineChart} title="Forecasting" text="Probabilidades, sensibilidad y distribuciones faciles de explicar." href="/simulator" />
          <FeatureBand icon={ShieldCheck} title="Metodologia" text="Supuestos, limites y contexto visibles para defender el modelo." href="/methodology" />
          <FeatureBand icon={Gauge} title="Product thinking" text="Estados, flujos y lectura rapida para un usuario de negocio." href="/dashboard" />
          <FeatureBand icon={Network} title="Data storytelling" text="Un hilo narrativo que conecta analisis deportivo con empleabilidad." href="/reports" />
        </div>
      </section>

      <section className="px-5 pb-20">
        <div className="mx-auto max-w-7xl overflow-hidden rounded-lg border border-line bg-command-850/90 p-8 shadow-glass md:p-12">
          <div className="grid gap-8 lg:grid-cols-[1fr_auto] lg:items-center">
            <div>
              <Badge variant="blue">Listo para entrevistas</Badge>
              <h2 className="mt-4 max-w-3xl text-3xl font-black leading-tight text-[rgb(var(--ink))] md:text-5xl">
                Una pagina que se puede ensenar como producto, dashboard y caso de data science.
              </h2>
              <p className="mt-4 max-w-2xl text-sm leading-7 text-[rgb(var(--muted))]">
                Simula partidos, explora selecciones, entiende el bracket y muestra evidencia concreta de analisis aplicado al futbol internacional.
              </p>
            </div>
            <Link
              href="/register?next=/pricing"
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-gold px-6 py-3 text-sm font-black text-command-950 transition hover:-translate-y-0.5 hover:bg-yellow-300"
            >
              Crear cuenta
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-line px-5 py-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 text-sm text-[rgb(var(--muted))] md:flex-row md:items-center md:justify-between">
          <div>
            <p className="font-black text-[rgb(var(--ink))]">Draft Analytica</p>
            <p>El futbol no solo debe sentirse, tambien debe entenderse.</p>
          </div>

          <div className="flex flex-wrap gap-4">
            <Link href="/dashboard" className="hover:text-cyan-400">
              Dashboard
            </Link>
            <Link href="/pricing" className="hover:text-cyan-400">
              Planes
            </Link>
            <Link href="/login" className="hover:text-cyan-400">
              Login
            </Link>
          </div>
        </div>
      </footer>
    </main>
  );
}

function NavLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="rounded-lg px-3 py-2 text-sm font-bold text-[rgb(var(--muted))] transition hover:bg-command-850 hover:text-[rgb(var(--ink))]"
    >
      {children}
    </Link>
  );
}

function AnalystDashboardPreview() {
  return (
    <div className="relative overflow-hidden rounded-lg border border-line bg-command-850/90 p-4 shadow-glass premium-ring">
      <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-cyan-400/70 to-transparent" />
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-4">
        <div>
          <p className="text-xs font-bold uppercase text-cyan-400">Portfolio command center</p>
          <h2 className="mt-1 text-xl font-black text-[rgb(var(--ink))]">WC2026 Analytics Ops</h2>
        </div>
        <Badge variant="green">
          <Zap className="h-3 w-3" />
          Live evidence
        </Badge>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        {heroKpis.map((kpi) => (
          <div key={kpi.label} className="rounded-lg border border-line bg-command-900/80 p-3">
            <p className="text-[11px] font-bold uppercase text-[rgb(var(--muted))]">{kpi.label}</p>
            <p className="mt-2 data-mono text-2xl font-black text-[rgb(var(--ink))]">{kpi.value}</p>
            <p className="mt-1 text-xs text-cyan-400">{kpi.change}</p>
          </div>
        ))}
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_0.86fr]">
        <div className="rounded-lg border border-line bg-command-900/75 p-4">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Match forecast</p>
              <h3 className="mt-1 font-black text-[rgb(var(--ink))]">Mexico vs Francia</h3>
            </div>
            <Badge variant="slate">Demo</Badge>
          </div>

          <div className="mt-5 space-y-4">
            {probabilityRows.map((row) => (
              <ProbabilityRow key={row.label} {...row} />
            ))}
          </div>

          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            <MiniStat icon={Gauge} label="xG" value="1.18 / 1.74" />
            <MiniStat icon={ShieldCheck} label="Risk" value="Open" />
            <MiniStat icon={Target} label="Edge" value="+0.31" />
          </div>
        </div>

        <div className="grid gap-4">
          <div className="relative min-h-[210px] overflow-hidden rounded-lg border border-line bg-command-900/75 p-4">
            <div className="absolute inset-0 bg-[linear-gradient(rgba(34,211,238,0.08)_1px,transparent_1px),linear-gradient(90deg,rgba(34,211,238,0.08)_1px,transparent_1px)] bg-[length:34px_34px]" />
            <div className="relative">
              <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Tactical signal map</p>
              <div className="mt-4 grid grid-cols-5 gap-2">
                {Array.from({ length: 25 }).map((_, index) => {
                  const active = [2, 6, 7, 12, 13, 17, 21].includes(index);
                  const pressure = [8, 14, 18].includes(index);
                  return (
                    <span
                      key={index}
                      className={[
                        "h-8 rounded-md border",
                        active ? "border-cyan-400/45 bg-cyan-500/20" : pressure ? "border-gold/45 bg-gold/20" : "border-line bg-command-850/50"
                      ].join(" ")}
                    />
                  );
                })}
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-line bg-command-900/75 p-4">
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[rgb(var(--muted))]">
              <LineChart className="h-4 w-4 text-gold" />
              Scenario curve
            </div>
            <div className="mt-4 flex h-24 items-end gap-2">
              {[34, 48, 42, 61, 74, 68, 82, 76, 88, 71, 64, 78].map((height, index) => (
                <span
                  key={`${height}-${index}`}
                  className="flex-1 rounded-t-md bg-gradient-to-t from-cyan-500/40 to-gold/80"
                  style={{ height: `${height}%` }}
                />
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function ProbabilityRow({
  label,
  value,
  tone
}: {
  label: string;
  value: number;
  tone: "cyan" | "gold" | "green";
}) {
  const color = tone === "cyan" ? "bg-cyan-500" : tone === "green" ? "bg-pitch-500" : "bg-gold";
  return (
    <div>
      <div className="mb-2 flex items-center justify-between gap-3 text-sm">
        <span className="font-bold text-[rgb(var(--ink))]">{label}</span>
        <span className="data-mono font-black text-[rgb(var(--ink))]">{value}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-command-850">
        <div className={`${color} h-full rounded-full`} style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

function MiniStat({ icon: Icon, label, value }: { icon: LucideIcon; label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-command-850/70 p-3">
      <div className="flex items-center gap-2 text-[11px] font-bold uppercase text-[rgb(var(--muted))]">
        <Icon className="h-4 w-4 text-cyan-400" />
        {label}
      </div>
      <p className="mt-2 data-mono text-sm font-black text-[rgb(var(--ink))]">{value}</p>
    </div>
  );
}

function EvidenceCard({
  title,
  description,
  href,
  icon: Icon,
  tags
}: {
  title: string;
  description: string;
  href: string;
  icon: LucideIcon;
  tags: string[];
}) {
  return (
    <Link
      href={href}
      className="group flex h-full flex-col rounded-lg border border-line bg-command-850/80 p-5 shadow-sm transition duration-300 hover:-translate-y-1 hover:border-cyan-400/30 hover:shadow-glass"
    >
      <div className="flex items-center justify-between gap-4">
        <div className="grid h-11 w-11 place-items-center rounded-lg border border-cyan-400/20 bg-cyan-500/10 text-cyan-400">
          <Icon className="h-5 w-5" />
        </div>
        <ArrowRight className="h-4 w-4 text-[rgb(var(--muted))] transition group-hover:translate-x-1 group-hover:text-cyan-400" />
      </div>
      <h3 className="mt-5 text-lg font-black leading-tight text-[rgb(var(--ink))]">{title}</h3>
      <p className="mt-3 flex-1 text-sm leading-6 text-[rgb(var(--muted))]">{description}</p>
      <div className="mt-5 flex flex-wrap gap-2">
        {tags.map((tag) => (
          <span key={tag} className="rounded-md border border-line bg-command-900 px-2 py-1 text-[11px] font-bold uppercase text-[rgb(var(--muted))]">
            {tag}
          </span>
        ))}
      </div>
    </Link>
  );
}

function SnapshotPanel() {
  return (
    <div className="rounded-lg border border-line bg-command-850/90 p-5 shadow-glass premium-ring">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase text-cyan-400">Executive snapshot</p>
          <h2 className="mt-2 text-2xl font-black text-[rgb(var(--ink))]">Dashboard evidence board</h2>
        </div>
        <Badge variant="gold">
          <Sparkles className="h-3 w-3" />
          Premium
        </Badge>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-[0.9fr_1.1fr]">
        <div className="rounded-lg border border-line bg-command-900/80 p-4">
          <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Portfolio score</p>
          <div className="mt-5 grid place-items-center">
            <div className="grid h-44 w-44 place-items-center rounded-full border border-cyan-400/30 bg-[conic-gradient(from_140deg,#22d3ee_0_68%,rgba(226,184,71,0.85)_68%_84%,rgba(96,112,132,0.28)_84%_100%)] p-3">
              <div className="grid h-full w-full place-items-center rounded-full bg-command-900 text-center">
                <div>
                  <p className="data-mono text-4xl font-black text-[rgb(var(--ink))]">84</p>
                  <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">ready</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="overflow-hidden rounded-lg border border-line bg-command-900/80">
          <div className="grid grid-cols-[1fr_auto_auto] gap-3 border-b border-line px-4 py-3 text-xs font-bold uppercase text-[rgb(var(--muted))]">
            <span>Signal</span>
            <span>Value</span>
            <span>Score</span>
          </div>
          {snapshotRows.map(([signal, value, score]) => (
            <div key={signal} className="grid grid-cols-[1fr_auto_auto] gap-3 border-b border-line/60 px-4 py-3 text-sm last:border-b-0">
              <span className="font-semibold text-[rgb(var(--ink))]">{signal}</span>
              <span className="text-[rgb(var(--muted))]">{value}</span>
              <span className="data-mono font-black text-cyan-400">{score}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function FeatureBand({ icon: Icon, title, text, href }: { icon: LucideIcon; title: string; text: string; href: string }) {
  return (
    <Link
      href={href}
      className="group rounded-lg border border-line bg-command-850/80 p-5 transition hover:-translate-y-1 hover:border-cyan-400/30 hover:shadow-glass"
    >
      <Icon className="h-5 w-5 text-cyan-400" />
      <h3 className="mt-4 text-lg font-black text-[rgb(var(--ink))]">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-[rgb(var(--muted))]">{text}</p>
    </Link>
  );
}
