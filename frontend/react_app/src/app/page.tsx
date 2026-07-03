"use client";

import Image from "next/image";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Gauge,
  LineChart,
  Play,
  ShieldCheck,
  Sparkles,
  Trophy,
  Users,
  type LucideIcon
} from "lucide-react";
import { AccessibilityControls } from "@/components/layout/AccessibilityControls";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { Badge } from "@/components/ui/Badge";
import { useI18n } from "@/lib/i18n";

const productPillars = [
  {
    title: "Simula partidos",
    description: "Compara selecciones con lectura 1X2, goles esperados, marcadores probables e incertidumbre.",
    href: "/match-center",
    icon: Play
  },
  {
    title: "Explora selecciones",
    description: "Ordena favoritos, contexto FIFA, Elo, fuerza del modelo y senales disponibles por pais.",
    href: "/rankings",
    icon: Users
  },
  {
    title: "Lee el torneo",
    description: "Abre escenarios de Mundial, rutas a la final y probabilidad de levantar el titulo.",
    href: "/simulator",
    icon: Trophy
  }
];

const trustSignals = [
  "Probabilidades explicadas en lenguaje humano",
  "Simulaciones separadas de apuestas y promesas",
  "Visualizaciones pensadas para lectura rapida",
  "Contexto de modelo, fuentes y limites visible"
];

const workflow = [
  ["1", "Elige selecciones", "Selecciona equipos, bracket o ranking sin configurar parametros tecnicos."],
  ["2", "Simula escenario", "El modelo estima probabilidades, marcadores y ventajas con una capa visual clara."],
  ["3", "Convierte datos en lectura", "Obtienes una narrativa accionable para explicar el partido o el torneo."]
];

export default function HomePage() {
  const { t } = useI18n();

  return (
    <main className="min-h-screen overflow-hidden bg-command-950 text-[rgb(var(--ink))]">
      <header className="fixed inset-x-0 top-0 z-50 border-b border-white/20 bg-white/75 px-5 py-4 backdrop-blur-2xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
          <Link href="/" className="min-w-0">
            <p className="text-sm font-black uppercase text-slate-950">Draft Analytica</p>
            <p className="text-xs font-semibold text-slate-600">{t("home.brandSubline")}</p>
          </Link>

          <nav className="flex items-center justify-end gap-2" aria-label="Home actions">
            <div className="hidden sm:block">
              <AccessibilityControls compact />
            </div>
            <LanguageToggle compact />
            <Link
              href="/login"
              className="hidden min-h-9 items-center rounded-lg px-3 py-2 text-sm font-bold text-slate-700 transition hover:bg-white/80 hover:text-slate-950 sm:inline-flex"
            >
              {t("home.signIn")}
            </Link>
            <Link
              href="/register?next=/pricing"
              className="inline-flex min-h-9 items-center rounded-lg bg-slate-950 px-4 py-2 text-sm font-bold text-white shadow-lg shadow-slate-950/20 transition hover:-translate-y-0.5 hover:bg-blue-700"
            >
              {t("home.register")}
            </Link>
          </nav>
        </div>
      </header>

      <section className="relative min-h-[88svh] overflow-hidden">
        <Image
          src="/images/world-cup-heritage-02.svg"
          alt="Escena futbolistica de torneo internacional"
          fill
          priority
          className="object-cover"
        />
        <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(245,245,247,0.96)_0%,rgba(245,245,247,0.78)_46%,rgba(245,245,247,0.30)_100%)]" />
        <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-command-950 to-transparent" />

        <div className="relative z-10 mx-auto flex min-h-[88svh] max-w-7xl flex-col justify-center px-5 pb-20 pt-28">
          <Badge variant="blue" className="w-fit">World Cup 2026 Analytics</Badge>
          <h1 className="mt-6 max-w-4xl text-5xl font-black leading-none text-slate-950 sm:text-6xl lg:text-7xl">
            Draft Analytica
          </h1>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-700 sm:text-xl">
            Probabilidades, simulaciones y lectura estadistica del futbol internacional en una experiencia clara, elegante y accionable.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/register?next=/pricing"
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-blue-600 px-6 py-3 text-sm font-black text-white shadow-glow transition hover:-translate-y-0.5 hover:bg-blue-700"
            >
              <Sparkles className="h-4 w-4" />
              {t("home.buy")}
            </Link>
            <Link
              href="/wc2026-pass"
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white/75 px-6 py-3 text-sm font-black text-slate-950 backdrop-blur transition hover:-translate-y-0.5 hover:border-blue-500/40"
            >
              {t("home.includes")}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <p className="mt-5 max-w-2xl text-xs leading-6 text-slate-600">
            {t("home.disclaimer")}
          </p>
        </div>
      </section>

      <section className="mx-auto -mt-10 grid max-w-7xl gap-4 px-5 pb-16 md:grid-cols-3">
        {productPillars.map(({ title, description, href, icon: Icon }) => (
          <Link
            key={title}
            href={href}
            className="group rounded-lg border border-line bg-command-850/90 p-5 shadow-glass backdrop-blur transition duration-300 hover:-translate-y-1 hover:border-blue-500/25"
          >
            <div className="flex items-center justify-between gap-4">
              <div className="grid h-11 w-11 place-items-center rounded-lg bg-blue-50 text-blue-700">
                <Icon className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-1 group-hover:text-blue-700" />
            </div>
            <h2 className="mt-5 text-xl font-black text-[rgb(var(--ink))]">{title}</h2>
            <p className="mt-2 text-sm leading-6 text-[rgb(var(--muted))]">{description}</p>
          </Link>
        ))}
      </section>

      <section className="border-y border-line bg-command-850">
        <div className="mx-auto grid max-w-7xl gap-10 px-5 py-16 lg:grid-cols-[0.85fr_1.15fr] lg:items-center">
          <div>
            <Badge variant="gold">Inteligencia futbolistica</Badge>
            <h2 className="mt-5 text-3xl font-black leading-tight text-[rgb(var(--ink))] md:text-5xl">
              Una plataforma para leer ventaja, riesgo e incertidumbre sin ruido tecnico.
            </h2>
            <p className="mt-5 text-base leading-8 text-[rgb(var(--muted))]">
              Draft Analytica convierte modelos, rankings y simulaciones en una interfaz pensada para aficionados exigentes, creadores, periodistas, scouts y analistas.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {trustSignals.map((item) => (
              <div key={item} className="flex items-start gap-3 rounded-lg border border-line bg-command-950/60 p-4">
                <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-pitch-600" />
                <p className="text-sm font-semibold leading-6 text-[rgb(var(--ink))]">{item}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 py-16">
        <div className="grid gap-6 lg:grid-cols-[1.05fr_0.95fr] lg:items-start">
          <div className="rounded-lg border border-line bg-command-850 p-6 shadow-glass">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xs font-bold uppercase text-blue-700">Lectura probabilistica</p>
                <h2 className="mt-2 text-2xl font-black text-[rgb(var(--ink))]">Mexico vs Francia</h2>
              </div>
              <Badge variant="slate">Demo visual</Badge>
            </div>

            <div className="mt-6 space-y-4">
              <ProbabilityPreview label="Mexico" value={0.24} tone="blue" />
              <ProbabilityPreview label="Empate" value={0.27} tone="gold" />
              <ProbabilityPreview label="Francia" value={0.49} tone="green" />
            </div>

            <div className="mt-6 grid gap-3 sm:grid-cols-3">
              <MiniStat icon={Gauge} label="Ventaja" value="Moderada" />
              <MiniStat icon={LineChart} label="Marcador" value="1-2" />
              <MiniStat icon={ShieldCheck} label="Riesgo" value="Abierto" />
            </div>
          </div>

          <div>
            <Badge variant="blue">Como se usa</Badge>
            <div className="mt-5 space-y-4">
              {workflow.map(([step, title, description]) => (
                <div key={step} className="grid grid-cols-[44px_1fr] gap-4 rounded-lg border border-line bg-command-850/80 p-4">
                  <div className="grid h-11 w-11 place-items-center rounded-lg bg-slate-950 text-sm font-black text-white">{step}</div>
                  <div>
                    <h3 className="font-black text-[rgb(var(--ink))]">{title}</h3>
                    <p className="mt-1 text-sm leading-6 text-[rgb(var(--muted))]">{description}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-4 px-5 pb-16 md:grid-cols-3">
        <FeatureBand icon={BarChart3} title="Modelo y metodologia" text="Glosario, fuentes y limites visibles para leer probabilidades con confianza." href="/methodology" />
        <FeatureBand icon={Trophy} title="Planes claros" text="Explora gratis o desbloquea el World Cup Pass con acceso completo al producto." href="/pricing" />
        <FeatureBand icon={ShieldCheck} title="Sin lenguaje de apuestas" text="El producto esta orientado a analisis, educacion y comprension del juego." href="/wc2026-pass" />
      </section>

      <section className="px-5 pb-20">
        <div className="mx-auto max-w-7xl rounded-lg bg-slate-950 p-8 text-white shadow-2xl shadow-slate-950/20 md:p-12">
          <div className="grid gap-8 lg:grid-cols-[1fr_auto] lg:items-center">
            <div>
              <p className="text-xs font-bold uppercase text-cyan-200">Empieza con WC2026</p>
              <h2 className="mt-3 max-w-3xl text-3xl font-black leading-tight md:text-5xl">
                Sigue el Mundial con una capa de inteligencia visual y probabilistica.
              </h2>
              <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-300">
                Simula partidos, explora selecciones, entiende el bracket y convierte datos en historias futboleras con base estadistica.
              </p>
            </div>
            <Link
              href="/register?next=/pricing"
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-white px-6 py-3 text-sm font-black text-slate-950 transition hover:-translate-y-0.5 hover:bg-cyan-100"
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
            <Link href="/wc2026-pass" className="hover:text-blue-700">
              Pase WC2026
            </Link>
            <Link href="/pricing" className="hover:text-blue-700">
              Planes
            </Link>
            <Link href="/login" className="hover:text-blue-700">
              Login
            </Link>
          </div>
        </div>
      </footer>
    </main>
  );
}

function ProbabilityPreview({ label, value, tone }: { label: string; value: number; tone: "blue" | "gold" | "green" }) {
  const color = tone === "blue" ? "bg-blue-600" : tone === "green" ? "bg-pitch-500" : "bg-gold";
  const pctValue = Math.round(value * 100);
  return (
    <div>
      <div className="mb-2 flex items-center justify-between gap-3 text-sm">
        <span className="font-bold text-[rgb(var(--ink))]">{label}</span>
        <span className="font-black text-[rgb(var(--ink))]">{pctValue}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-command-900">
        <div className={`${color} h-full rounded-full transition-[width] duration-700`} style={{ width: `${pctValue}%` }} />
      </div>
    </div>
  );
}

function MiniStat({ icon: Icon, label, value }: { icon: LucideIcon; label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-command-900 p-3">
      <div className="flex items-center gap-2 text-xs font-bold uppercase text-[rgb(var(--muted))]">
        <Icon className="h-4 w-4 text-blue-700" />
        {label}
      </div>
      <p className="mt-2 font-black text-[rgb(var(--ink))]">{value}</p>
    </div>
  );
}

function FeatureBand({ icon: Icon, title, text, href }: { icon: LucideIcon; title: string; text: string; href: string }) {
  return (
    <Link href={href} className="group rounded-lg border border-line bg-command-850 p-5 transition hover:-translate-y-1 hover:border-blue-500/30 hover:shadow-glass">
      <Icon className="h-5 w-5 text-blue-700" />
      <h3 className="mt-4 text-lg font-black text-[rgb(var(--ink))]">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-[rgb(var(--muted))]">{text}</p>
    </Link>
  );
}
