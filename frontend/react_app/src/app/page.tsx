"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  BookOpen,
  FileText,
  Film,
  ListOrdered,
  Play,
  Sparkles,
  Swords,
  Trophy
} from "lucide-react";
import { AccessibilityControls } from "@/components/layout/AccessibilityControls";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { ThreeDataManifold } from "@/components/portfolio/ThreeDataManifold";
import { DataPipelineReel } from "@/components/portfolio/DataPipelineReel";
import { CreativeShowcaseBento } from "@/components/portfolio/CreativeShowcaseBento";
import { InteractiveWorkLab } from "@/components/portfolio/InteractiveWorkLab";
import { ExperienceTimeline } from "@/components/portfolio/ExperienceTimeline";
import { ArchitecturalGridField } from "@/components/portfolio/ArchitecturalGridField";
import {
  AUTHOR_NAME,
  AUTHOR_ROLE,
  AUTHOR_STACK_LINE,
  AUTHOR_TECH_STACK,
  GITHUB_URL,
  LINKEDIN_URL,
  MISSION_STATEMENT,
  PORTFOLIO_URL
} from "@/lib/brand";
import { HERO_METRICS } from "@/lib/portfolioData";
import { SfxToggle, useSfx } from "@/lib/sfx";

gsap.registerPlugin(ScrollTrigger);

const LIVE_LAB_CARDS = [
  {
    title: "Dashboard Ejecutivo WC2026",
    description: "Vista de producto conectada a FastAPI con top rankings v3.1, estado de partidos y cruces de 16avos.",
    href: "/dashboard",
    icon: BarChart3,
    tags: ["FastAPI", "Recharts", "Live API"]
  },
  {
    title: "Match Intelligence Center",
    description: "Predicción 1X2 con v4_1_weighted_softmax_elo_form, goles esperados P3H, radar comparativo y heatmap.",
    href: "/match-center",
    icon: Swords,
    tags: ["Softmax v4.1", "Poisson P3H", "Radar"]
  },
  {
    title: "Simulador Mundial 48 Equipos",
    description: "Motor rápido analítico + Monte Carlo sobre grupos oficiales A-L, mejores terceros y bracket completo.",
    href: "/simulator",
    icon: Trophy,
    tags: ["Monte Carlo", "10k+ corridas", "Bracket"]
  },
  {
    title: "Metodología & Model Card",
    description: "Documentación técnica end-to-end de features as-of, validación temporal leakage-free y calibración.",
    href: "/methodology",
    icon: BookOpen,
    tags: ["Whitepaper", "Leakage-free", "MLOps"]
  }
];

export default function HomePage() {
  const { playClick } = useSfx();
  const rootRef = useRef<HTMLDivElement | null>(null);
  const progressRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.from(".gsap-hero", {
        y: 24,
        opacity: 0,
        duration: 0.72,
        stagger: 0.08,
        ease: "power3.out"
      });

      if (progressRef.current) {
        gsap.to(progressRef.current, {
          scaleX: 1,
          ease: "none",
          scrollTrigger: {
            trigger: rootRef.current,
            start: "top top",
            end: "bottom bottom",
            scrub: 0.25
          }
        });
      }

      gsap.utils.toArray<HTMLElement>(".gsap-reveal").forEach((el) => {
        gsap.from(el, {
          y: 24,
          opacity: 0,
          duration: 0.68,
          ease: "power2.out",
          scrollTrigger: {
            trigger: el,
            start: "top 86%",
            once: true
          }
        });
      });
    }, rootRef);

    return () => ctx.revert();
  }, []);

  return (
    <div ref={rootRef} className="relative min-h-screen bg-white text-slate-900">
      <ArchitecturalGridField />
      <div
        ref={progressRef}
        className="fixed inset-x-0 top-0 z-[60] h-1 origin-left scale-x-0 bg-gradient-to-r from-blue-600 via-sky-500 to-emerald-500"
      />

      <header className="sticky top-0 z-50 border-b border-slate-200/80 bg-white/85 px-5 py-3.5 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-slate-900 text-xs font-black text-white shadow-sm">
              HC
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-black text-slate-900">{AUTHOR_NAME}</p>
              <p className="truncate text-[11px] font-semibold text-slate-500">{PORTFOLIO_URL.replace("https://", "")}</p>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 lg:flex" aria-label="Navegación del portafolio">
            <a href="#showcase-creativo" className="rounded-xl px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
              Showcase Creativo
            </a>
            <a href="#reel-interactivo" className="rounded-xl px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
              Pipeline Video
            </a>
            <a href="#lab-modelos" className="rounded-xl px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
              Modelos & BI
            </a>
            <a href="#experiencia" className="rounded-xl px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
              Experiencia
            </a>
            <Link href="/dashboard" className="rounded-xl px-3 py-2 text-sm font-semibold text-blue-700 transition hover:bg-blue-50">
              WC2026 Live Lab
            </Link>
          </nav>

          <div className="flex items-center gap-2">
            <SfxToggle />
            <div className="hidden sm:block">
              <AccessibilityControls compact />
            </div>
            <LanguageToggle compact />
            <Link
              href="/cv"
              className="inline-flex min-h-9 items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
            >
              <FileText className="h-3.5 w-3.5" />
              CV
            </Link>
            <a
              href={LINKEDIN_URL}
              target="_blank"
              rel="noreferrer"
              className="hidden min-h-9 items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700 sm:inline-flex"
            >
              LinkedIn
              <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-9 items-center gap-1 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-blue-700"
            >
              GitHub
              <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>
      </header>

      <section className="relative z-10 overflow-hidden border-b border-slate-200/80">
        <div className="mx-auto grid max-w-7xl gap-10 px-5 py-14 lg:grid-cols-[0.98fr_1.02fr] lg:items-center lg:py-20">
          <div>
            <div className="gsap-hero flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold text-blue-700">
                <Sparkles className="h-3.5 w-3.5" />
                {AUTHOR_ROLE}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">
                Ciudad de México · Disponible
              </span>
            </div>

            <h1 className="editorial-display gsap-hero mt-5 text-4xl font-black tracking-tight text-slate-900 sm:text-6xl">
              {AUTHOR_NAME}
            </h1>
            <p className="gsap-hero mt-3 text-lg font-extrabold tracking-tight text-blue-700 sm:text-2xl">
              {AUTHOR_STACK_LINE}
            </p>
            <p className="gsap-hero mt-3 max-w-2xl text-base leading-7 text-slate-600">
              {MISSION_STATEMENT}
            </p>
            <p className="gsap-hero mt-2.5 data-mono text-xs font-semibold text-slate-500">
              {AUTHOR_TECH_STACK}
            </p>

            <div className="gsap-hero mt-7 flex flex-wrap gap-2.5">
              <a
                href="#lab-modelos"
                onClick={playClick}
                className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-bold text-white shadow-[0_14px_30px_rgba(37,99,235,0.22)] transition hover:-translate-y-0.5 hover:bg-blue-700"
              >
                <Play className="h-4 w-4" />
                Explorar Modelos & Gráficos
              </a>
              <a
                href="#showcase-creativo"
                onClick={playClick}
                className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-slate-900 bg-slate-900 px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:-translate-y-0.5 hover:bg-slate-800"
              >
                <Film className="h-4 w-4 text-sky-400" />
                Portafolio Creativo / Showreel
              </a>
              <Link
                href="/cv"
                className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-bold text-slate-800 transition hover:border-blue-300"
              >
                <FileText className="h-4 w-4 text-blue-600" />
                Currículum / PDF
              </Link>
              <Link
                href="/dashboard"
                className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-bold text-slate-900 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-300 hover:text-blue-700"
              >
                App WC2026 en Vivo
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="gsap-hero mt-8 grid gap-3 sm:grid-cols-2">
              {HERO_METRICS.map((metric) => (
                <div
                  key={metric.label}
                  className="rounded-2xl border border-slate-200 bg-white/95 p-4 shadow-sm transition hover:border-blue-200"
                >
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{metric.label}</p>
                  <p className="mt-1 data-mono tabular-nums text-2xl font-black text-slate-900">{metric.value}</p>
                  <p className="mt-0.5 text-xs text-slate-600">{metric.detail}</p>
                </div>
              ))}
            </div>
          </div>

          <div id="hero-manifold" className="gsap-hero">
            <ThreeDataManifold />
          </div>
        </div>
      </section>

      <div className="gsap-reveal relative z-10">
        <CreativeShowcaseBento />
      </div>

      <section id="reel-interactivo" className="gsap-reveal relative z-10 mx-auto max-w-7xl px-5 pt-4">
        <DataPipelineReel />
      </section>

      <div className="gsap-reveal relative z-10">
        <InteractiveWorkLab />
      </div>

      <section className="gsap-reveal relative z-10 border-y border-slate-200 bg-slate-50/75 py-16 backdrop-blur-[2px]">
        <div className="mx-auto max-w-7xl px-5">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-emerald-700">
                Producto Completo Abierto al Público
              </span>
              <h2 className="editorial-display mt-3 text-3xl font-black tracking-tight text-slate-900 md:text-5xl">
                Caso insignia en vivo: WC2026 Analytics Lab.
              </h2>
            </div>
            <p className="max-w-xl text-sm leading-7 text-slate-600">
              Todos los módulos interactivos de mi plataforma predictiva ahora están abiertos sin registro ni paywall para que evalúes el código y los modelos en acción.
            </p>
          </div>

          <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {LIVE_LAB_CARDS.map((card) => {
              const Icon = card.icon;
              return (
                <Link
                  key={card.href}
                  href={card.href}
                  className="group flex flex-col rounded-3xl border border-slate-200 bg-white p-6 shadow-sm transition duration-300 hover:-translate-y-1 hover:border-blue-300 hover:shadow-[0_18px_40px_rgba(37,99,235,0.08)]"
                >
                  <div className="flex items-center justify-between">
                    <div className="grid h-11 w-11 place-items-center rounded-2xl bg-blue-50 text-blue-600">
                      <Icon className="h-5 w-5" />
                    </div>
                    <ArrowRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-1 group-hover:text-blue-600" />
                  </div>
                  <h3 className="mt-5 text-lg font-black text-slate-900">{card.title}</h3>
                  <p className="mt-2 flex-1 text-sm leading-6 text-slate-600">{card.description}</p>
                  <div className="mt-4 flex flex-wrap gap-1.5">
                    {card.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-bold text-slate-600"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      <div className="gsap-reveal relative z-10">
        <ExperienceTimeline />
      </div>

      <footer className="relative z-10 border-t border-slate-200 bg-white/90 px-5 py-10 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-col gap-6 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-base font-black text-slate-900">{AUTHOR_NAME}</p>
            <p className="mt-1 text-sm text-slate-600">
              {AUTHOR_ROLE} · {PORTFOLIO_URL.replace("https://", "")}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-sm font-bold">
            <a
              href={LINKEDIN_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3.5 py-2 text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
            >
              LinkedIn
              <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3.5 py-2 text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
            >
              GitHub
              <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
            <Link href="/cv" className="rounded-xl border border-slate-200 px-3.5 py-2 text-slate-800 transition hover:border-blue-300 hover:text-blue-700">
              CV
            </Link>
            <Link href="/rankings" className="inline-flex items-center gap-1 rounded-xl bg-slate-100 px-3.5 py-2 text-slate-800 transition hover:bg-blue-50 hover:text-blue-700">
              <ListOrdered className="h-3.5 w-3.5" />
              Rankings
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
