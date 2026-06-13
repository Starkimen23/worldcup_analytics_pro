"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Database,
  FileText,
  Network,
  Shield,
  Sparkles,
  Swords,
  Trophy,
  Users
} from "lucide-react";
import { Card } from "@/components/ui/Card";
import { COMPANY_NAME, MISSION_STATEMENT, PRODUCT_NAME, SUPPORT_EMAIL, SUPPORT_MAILTO, VISION_STATEMENT } from "@/lib/brand";
import { useI18n } from "@/lib/i18n";

const entryPlans = [
  {
    title: "Empieza gratis",
    label: "Free",
    description: "La version Free te permite explorar una muestra de Copa del Mundo 2026 antes de desbloquear el analisis completo.",
    href: "/rankings",
    cta: "Continuar con Free",
    items: [
      "Metodologia resumida",
      "Rankings limitados",
      "Muestra del simulador",
      "Vista sample del producto",
      "Grupos oficiales",
      "Fichas basicas de selecciones"
    ]
  },
  {
    title: "World Cup Pass",
    label: "$149 MXN pago unico",
    description: "Acceso completo al especial WC2026 hasta el 20 de julio de 2026.",
    href: "/pricing",
    cta: "Obtener acceso por $149 MXN",
    items: [
      "Simulador completo del Mundial",
      "Simulador de Partido completo",
      "Probabilidades v4, xG auxiliar y heatmap de marcadores",
      "Explorador de datos",
      "Jugadores y selecciones",
      "Escenarios y exportaciones ligeras"
    ]
  }
];

const coreModules: Array<{
  title: string;
  description: string;
  href: string;
  icon: LucideIcon;
}> = [
  {
    title: "Simulador del torneo",
    description: "Explora escenarios posibles del Mundial y caminos hacia las fases finales.",
    href: "/simulator",
    icon: Trophy
  },
  {
    title: "Simulador de Partido",
    description: "Analiza enfrentamientos con probabilidades Draft Analytica v4, marcadores probables, xG auxiliar y señales clave.",
    href: "/match-center",
    icon: Swords
  },
  {
    title: "Rankings y selecciones",
    description: "Consulta el panorama competitivo del torneo con ratings y contexto por seleccion.",
    href: "/rankings",
    icon: Shield
  },
  {
    title: "Grupos oficiales",
    description: "Sigue la estructura del Mundial 2026 y revisa como se acomodan los escenarios.",
    href: "/groups",
    icon: Network
  }
];

const valuePoints = [
  "Una vista mas serena para seguir favoritos, cruces y cambios de escenario.",
  "Lecturas pensadas para conversacion futbolera, analisis interno y seguimiento diario.",
  "Metodologia disponible sin prometer certezas ni vender resultados como garantizados."
];

const visionParagraphs = [
  "Draft Analytica nace de una obsesion: el futbol y los datos.",
  "No queremos construir solo una app para ver probabilidades del Mundial. Queremos construir una empresa de datos futbolisticos con vision global: modelos predictivos, scouting, APIs deportivas, visualizaciones, inteligencia de jugadores, analisis de selecciones y productos para medios, clubes, creadores y aficionados.",
  "Hoy empezamos con WC2026 porque el Mundial es el escenario perfecto para demostrarlo. Pero la meta es mucho mas grande: que desde Latinoamerica tambien se pueda construir tecnologia seria para entender el juego.",
  "El futbol no solo debe sentirse, tambien debe entenderse."
];

const heritageImages = [
  {
    src: "/images/world-cup-heritage-01.svg",
    label: "Apertura",
    title: "Grupos"
  },
  {
    src: "/images/world-cup-heritage-02.svg",
    label: "Eliminatoria",
    title: "Cruces"
  },
  {
    src: "/images/world-cup-heritage-03.svg",
    label: "Final",
    title: "Campeon"
  }
];

const evidenceItems: Array<{
  title: string;
  description: string;
  icon: LucideIcon;
  href: string;
}> = [
  {
    title: "Datos historicos",
    description: "Partidos, goles y rendimiento internacional como base de comparacion.",
    icon: FileText,
    href: "/matches"
  },
  {
    title: "Contexto de selecciones",
    description: "Ratings, jugadores y grupos para entender fuerza relativa antes de simular.",
    icon: Users,
    href: "/teams"
  },
  {
    title: "Escenarios de torneo",
    description: "Simulaciones para convertir preguntas del Mundial en recorridos explorables.",
    icon: Network,
    href: "/simulator"
  },
  {
    title: "Metodologia abierta",
    description: "Explicacion de alcance, limitaciones y uso responsable de la experiencia.",
    icon: BookOpen,
    href: "/methodology"
  }
];

export default function DashboardPage() {
  const { t } = useI18n();

  return (
    <div className="space-y-10">
      <section className="overflow-hidden rounded-2xl border border-cyan-300/20 bg-command-900 shadow-glass">
        <div className="grid gap-8 p-6 md:p-8 xl:grid-cols-[1.1fr_0.9fr] xl:items-center">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-gold/40 bg-gold/10 px-3 py-1 text-xs font-bold uppercase tracking-[0.18em] text-gold">
              <Sparkles className="h-3.5 w-3.5" />
              Especial Mundial 2026
            </div>
            <p className="mt-6 text-xs font-bold uppercase tracking-[0.24em] text-cyan-200">by {COMPANY_NAME}</p>
            <h1 className="mt-2 text-4xl font-black leading-tight text-white sm:text-5xl lg:text-6xl">{PRODUCT_NAME}</h1>
            <p className="mt-5 max-w-2xl text-base leading-7 text-slate-300 sm:text-lg">
              {t("dashboard.hero")}
            </p>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-400 sm:text-base">
              {t("dashboard.subtitle")}
            </p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <PrimaryLink href="/rankings">{t("dashboard.ctaExplore")}</PrimaryLink>
              <SecondaryLink href="/simulator">{t("dashboard.ctaSimulator")}</SecondaryLink>
              <SecondaryLink href="/pricing">{t("dashboard.ctaPass")}</SecondaryLink>
            </div>
            <div className="mt-7 grid gap-3 text-sm text-slate-300 sm:grid-cols-3">
              {["Grupos oficiales", "Rutas de torneo", "Analisis por partido"].map((item) => (
                <div key={item} className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-cyan-200" />
                  <span>{item}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="overflow-hidden rounded-2xl border border-line bg-white/[0.04] p-4">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-slate-500">Vista de torneo</p>
                <p className="mt-1 text-lg font-black text-white">De grupos a final</p>
              </div>
              <div className="rounded-full border border-cyan-300/30 bg-cyan-400/10 px-3 py-1 text-xs font-bold text-cyan-100">
                2026
              </div>
            </div>

            <div className="grid gap-3">
              <div className="relative min-h-[260px] overflow-hidden rounded-xl border border-cyan-300/20 bg-command-950">
                <div
                  role="img"
                  aria-label="Escena futbolera de torneo internacional"
                  className="absolute inset-0 bg-cover bg-center"
                  style={{ backgroundImage: `url(${heritageImages[0].src})` }}
                />
                <div className="absolute inset-0 bg-gradient-to-t from-command-950 via-command-950/20 to-transparent" />
                <div className="absolute bottom-4 left-4 right-4">
                  <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-100">Imagen generada</p>
                  <h2 className="mt-1 text-2xl font-black text-white">El torneo como mapa visual</h2>
                  <p className="mt-2 text-sm leading-6 text-slate-200">
                    Escenarios, partidos y rutas se separan de las probabilidades para que la lectura sea clara.
                  </p>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {heritageImages.slice(1).map((image) => (
                  <div key={image.src} className="relative min-h-32 overflow-hidden rounded-xl border border-white/10 bg-command-950">
                    <div
                      role="img"
                      aria-label={`${image.title} de torneo`}
                      className="absolute inset-0 bg-cover bg-center"
                      style={{ backgroundImage: `url(${image.src})` }}
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-command-950 via-command-950/35 to-transparent" />
                    <div className="absolute bottom-3 left-3 right-3">
                      <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-100">{image.label}</p>
                      <p className="mt-1 text-sm font-black text-white">{image.title}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <MiniStat icon={BarChart3} label="Rankings" value="Comparables" />
              <MiniStat icon={Database} label="Exportaciones" value="Ligeras" />
            </div>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-gold/30 bg-gold/10 p-6 md:p-8">
        <div className="grid gap-7 lg:grid-cols-[0.85fr_1.15fr]">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-gold">Vision Draft Analytica</p>
            <h2 className="mt-2 text-3xl font-black leading-tight text-white">Una empresa de datos futbolisticos con vision global.</h2>
          </div>
          <div className="space-y-4 text-sm leading-7 text-slate-300 sm:text-base">
            <div className="grid gap-3 md:grid-cols-2">
              <div className="rounded-2xl border border-gold/25 bg-command-950/45 p-4">
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-gold">Mision</p>
                <p className="mt-2 text-sm leading-6 text-slate-200">{MISSION_STATEMENT}</p>
              </div>
              <div className="rounded-2xl border border-cyan-300/25 bg-command-950/45 p-4">
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-cyan-200">Vision</p>
                <p className="mt-2 text-sm leading-6 text-slate-200">{VISION_STATEMENT}</p>
              </div>
            </div>
            {visionParagraphs.map((paragraph) => (
              <p key={paragraph} className={paragraph === visionParagraphs[3] ? "font-black text-white" : ""}>
                {paragraph}
              </p>
            ))}
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-line bg-white/[0.035] p-6 md:p-7">
        <div className="max-w-4xl">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">Que es Copa del Mundo 2026?</p>
          <h2 className="mt-2 text-2xl font-black text-white">Futbol sentido, futbol entendido.</h2>
          <p className="mt-4 text-base leading-7 text-slate-300">
            En Draft Analytica creemos que el futbol no solo debe sentirse, tambien debe entenderse. Creamos herramientas
            que combinan datos, visualizacion y analisis probabilistico para ayudar a interpretar mejor lo que pasa dentro
            y fuera de la cancha.
          </p>
        </div>
      </section>

      <section>
        <div className="mb-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">Que incluye Copa del Mundo 2026</p>
            <h2 className="mt-2 text-2xl font-black text-white">La experiencia completa del torneo en modulos claros.</h2>
          </div>
          <Link href="/simulator" className="inline-flex items-center gap-2 text-sm font-bold text-gold transition hover:text-white">
            Ver simulador
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {coreModules.map((module) => (
            <ModuleCard key={module.title} {...module} />
          ))}
        </div>
      </section>

      <section className="grid gap-5 lg:grid-cols-2">
        {entryPlans.map((plan) => (
          <Card key={plan.title} className={plan.title === "World Cup Pass" ? "border-gold/45 bg-gold/10" : ""}>
            <div className="flex h-full flex-col">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-[0.18em] text-slate-500">{plan.label}</p>
                  <h3 className="mt-2 text-2xl font-black text-white">{plan.title}</h3>
                </div>
                <Sparkles className={plan.title === "World Cup Pass" ? "h-5 w-5 text-gold" : "h-5 w-5 text-cyan-200"} />
              </div>
              <p className="mt-4 text-sm leading-6 text-slate-300">{plan.description}</p>
              <ul className="mt-5 grid gap-3">
                {plan.items.map((item) => (
                  <li key={item} className="flex items-center gap-2 text-sm text-slate-200">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-cyan-200" />
                    {item}
                  </li>
                ))}
              </ul>
              <Link
                href={plan.href}
                className="mt-6 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-line bg-white/[0.05] px-4 py-2 text-sm font-bold text-white transition hover:border-cyan-300/45 hover:bg-white/[0.1] lg:mt-auto"
              >
                {plan.cta}
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </Card>
        ))}
      </section>

      <section className="grid gap-5 xl:grid-cols-[0.85fr_1.15fr]">
        <div className="rounded-2xl border border-line bg-white/[0.035] p-5">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">Valor del producto</p>
          <h2 className="mt-2 text-2xl font-black text-white">Mas contexto, menos ruido.</h2>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            Copa del Mundo 2026 esta pensado como companero de torneo: entrar, revisar el estado del Mundial y decidir que escenario
            quieres explorar.
          </p>
        </div>
        <div className="grid gap-3 md:grid-cols-3">
          {valuePoints.map((point) => (
            <div key={point} className="rounded-2xl border border-line bg-command-900/70 p-4 text-sm leading-6 text-slate-200">
              {point}
            </div>
          ))}
        </div>
      </section>

      <section>
        <div className="mb-4">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">Que lo alimenta</p>
          <h2 className="mt-2 text-2xl font-black text-white">Datos, contexto y metodologia revisable</h2>
        </div>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {evidenceItems.map((item) => (
            <ModuleCard key={item.title} {...item} />
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-cyan-300/25 bg-cyan-400/10 p-5">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">Disclaimer metodologico</p>
        <p className="mt-2 text-sm leading-6 text-slate-300">
          Las probabilidades y simulaciones son estimaciones analiticas y no garantizan resultados. El objetivo de Copa del Mundo 2026
          es ofrecer una lectura mas informada del torneo.
        </p>
      </section>

      <section className="rounded-2xl border border-gold/35 bg-gold/10 p-6 md:p-7">
        <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-center">
          <div className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-gold">Listo para el torneo</p>
            <h2 className="mt-2 text-3xl font-black text-white">Explora hoy o desbloquea la experiencia completa.</h2>
            <p className="mt-3 text-sm leading-6 text-slate-300">
              El acceso gratuito sirve para conocer la experiencia; el World Cup Pass esta pensado para seguir el Mundial
              completo con simulaciones, comparativas y exportaciones ligeras.
            </p>
            <p className="mt-2 text-sm leading-6 text-slate-400">
              Soporte:{" "}
              <a className="font-bold text-cyan-100 hover:text-white" href={SUPPORT_MAILTO}>
                {SUPPORT_EMAIL}
              </a>
            </p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row">
            <SecondaryLink href="/methodology">Ver metodologia</SecondaryLink>
            <PrimaryLink href="/pricing">Obtener World Cup Pass</PrimaryLink>
          </div>
        </div>
      </section>
    </div>
  );
}

function PrimaryLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-500 px-5 py-2 text-sm font-bold text-white shadow-glow transition hover:from-blue-500 hover:to-cyan-400"
    >
      {children}
      <ArrowRight className="h-4 w-4" />
    </Link>
  );
}

function SecondaryLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-line bg-white/[0.05] px-5 py-2 text-sm font-bold text-slate-100 transition hover:border-cyan-300/45 hover:bg-white/[0.1]"
    >
      {children}
    </Link>
  );
}

function MiniStat({ icon: Icon, label, value }: { icon: LucideIcon; label: string; value: string }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-line bg-white/[0.04] p-3">
      <Icon className="h-4 w-4 shrink-0 text-cyan-200" />
      <div>
        <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-slate-500">{label}</p>
        <p className="text-sm font-bold text-white">{value}</p>
      </div>
    </div>
  );
}

function ModuleCard({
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
      className="group rounded-2xl border border-line bg-white/[0.035] p-5 transition hover:border-cyan-300/40 hover:bg-white/[0.07]"
    >
      <Icon className="h-5 w-5 text-cyan-200" />
      <h3 className="mt-4 text-base font-black text-white">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-slate-400">{description}</p>
      <span className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-gold transition group-hover:text-white">
        Abrir
        <ArrowRight className="h-4 w-4" />
      </span>
    </Link>
  );
}
