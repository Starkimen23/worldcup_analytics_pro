"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ArrowRight, ArrowUpRight, FileText, Film, Play, Sparkles } from "lucide-react";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { ThreeDataManifold } from "@/components/portfolio/ThreeDataManifold";
import { CreativeShowcaseBento } from "@/components/portfolio/CreativeShowcaseBento";
import { InteractiveWorkLab } from "@/components/portfolio/InteractiveWorkLab";
import { ExperienceTimeline } from "@/components/portfolio/ExperienceTimeline";
import { ArchitecturalGridField } from "@/components/portfolio/ArchitecturalGridField";
import {
  AUTHOR_NAME,
  AUTHOR_ROLE,
  AUTHOR_STACK_LINE,
  GITHUB_URL,
  LINKEDIN_URL,
  MISSION_STATEMENT,
  PORTFOLIO_URL
} from "@/lib/brand";
import { HERO_METRICS } from "@/lib/portfolioData";
import { SfxToggle, useSfx } from "@/lib/sfx";

gsap.registerPlugin(ScrollTrigger);

export default function HomePage() {
  const { playClick } = useSfx();
  const rootRef = useRef<HTMLDivElement | null>(null);
  const progressRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.from(".gsap-hero", {
        y: 18,
        opacity: 0,
        duration: 0.62,
        stagger: 0.06,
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
            scrub: 0.2
          }
        });
      }

      gsap.utils.toArray<HTMLElement>(".gsap-reveal").forEach((el) => {
        gsap.from(el, {
          y: 20,
          opacity: 0,
          duration: 0.55,
          ease: "power2.out",
          scrollTrigger: {
            trigger: el,
            start: "top 90%",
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

      {/* Compact Sticky Header */}
      <header className="sticky top-0 z-50 border-b border-slate-200/80 bg-white/88 px-5 py-2.5 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-slate-900 text-xs font-black text-white shadow-sm">
              HC
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-black text-slate-900">{AUTHOR_NAME}</p>
              <p className="truncate text-[10px] font-semibold text-slate-500">{PORTFOLIO_URL.replace("https://", "")}</p>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 lg:flex" aria-label="Navegación del portafolio">
            <a href="#experiencia" className="rounded-xl px-3 py-1.5 text-xs font-bold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
              Trayectoria
            </a>
            <a href="#lab-modelos" className="rounded-xl px-3 py-1.5 text-xs font-bold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
              Data &amp; ML Lab
            </a>
            <a href="#showcase-creativo" className="rounded-xl px-3 py-1.5 text-xs font-bold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
              Showreel &amp; 3D
            </a>
            <Link href="/dashboard" className="rounded-xl px-3 py-1.5 text-xs font-bold text-blue-700 transition hover:bg-blue-50">
              WC2026 App
            </Link>
          </nav>

          <div className="flex items-center gap-2">
            <SfxToggle />
            <div className="hidden sm:block">
              <LanguageToggle compact />
            </div>
            <a
              href="/Harold_Castro_Chavez_CV.pdf"
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-9 items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
            >
              <FileText className="h-3.5 w-3.5" />
              CV / PDF
            </a>
            <a
              href={LINKEDIN_URL}
              target="_blank"
              rel="noreferrer"
              className="hidden min-h-9 items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700 sm:inline-flex"
            >
              LinkedIn
              <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-9 items-center gap-1 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-bold text-white shadow-sm transition hover:bg-blue-700"
            >
              GitHub
              <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>
      </header>

      {/* Band 0: Above-the-Fold Hero + 3D Manifold */}
      <section className="relative z-10 border-b border-slate-200/80">
        <div className="mx-auto max-w-7xl px-5 py-7 lg:py-10">
          <div className="grid gap-7 lg:grid-cols-[1.04fr_0.96fr] lg:items-center">
            <div>
              <div className="gsap-hero flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-[11px] font-bold text-blue-700">
                  <Sparkles className="h-3 w-3" />
                  {AUTHOR_ROLE}
                </span>
                <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-bold text-emerald-700">
                  CDMX · Disponible
                </span>
              </div>

              <h1 className="editorial-display gsap-hero mt-3.5 text-3xl font-black tracking-tight text-slate-900 sm:text-5xl">
                {AUTHOR_NAME}
              </h1>
              <p className="gsap-hero mt-2 text-base font-extrabold tracking-tight text-blue-700 sm:text-xl">
                {AUTHOR_STACK_LINE}
              </p>
              <p className="gsap-hero mt-2.5 max-w-xl text-sm leading-6 text-slate-600">
                {MISSION_STATEMENT}
              </p>

              <div className="gsap-hero mt-5 flex flex-wrap gap-2">
                <a
                  href="#experiencia"
                  onClick={playClick}
                  className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white shadow-[0_10px_24px_rgba(37,99,235,0.2)] transition hover:-translate-y-0.5 hover:bg-blue-700 sm:text-sm"
                >
                  <Play className="h-3.5 w-3.5" />
                  Trayectoria &amp; Data Lab
                </a>
                <a
                  href="/Harold_Castro_Chavez_CV.pdf"
                  target="_blank"
                  rel="noreferrer"
                  onClick={playClick}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700 sm:text-sm"
                >
                  <FileText className="h-3.5 w-3.5 text-blue-600" />
                  Currículum / PDF
                </a>
                <Link
                  href="/dashboard"
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-900 transition hover:border-blue-300 hover:text-blue-700 sm:text-sm"
                >
                  WC2026 en Vivo
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                <a
                  href="#showcase-creativo"
                  onClick={playClick}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white transition hover:-translate-y-0.5 hover:bg-slate-800 sm:text-sm"
                >
                  <Film className="h-3.5 w-3.5 text-sky-400" />
                  Showreel 3D
                </a>
              </div>
            </div>

            <div id="hero-manifold" className="gsap-hero">
              <ThreeDataManifold />
            </div>
          </div>

          {/* Single-Row 4-KPI Strip */}
          <div className="gsap-hero mt-6 grid grid-cols-2 gap-2.5 lg:grid-cols-4">
            {HERO_METRICS.map((metric) => (
              <div
                key={metric.label}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white/95 px-4 py-3 shadow-sm transition hover:border-blue-200"
              >
                <div className="flex items-baseline justify-between gap-2">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{metric.label}</p>
                  <p className="data-mono tabular-nums text-lg font-black text-blue-700 sm:text-xl">{metric.value}</p>
                </div>
                <p className="mt-1 truncate text-[11px] text-slate-600">{metric.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Scroll 1: Verifiable Corporate Trajectory (Clivi, Bluetab/BBVA) + Hybrid Stack */}
      <div className="gsap-reveal relative z-10">
        <ExperienceTimeline />
      </div>

      {/* Scroll 2: Live Data Science, BI & ML Lab ABOVE Programmatic Showreel */}
      <section id="work-lab" className="gsap-reveal relative z-10 mx-auto max-w-7xl space-y-6 px-5 py-8">
        <InteractiveWorkLab />
        <CreativeShowcaseBento />
      </section>

      {/* Minimal 1-line Footer */}
      <footer className="relative z-10 border-t border-slate-200 bg-white/90 px-5 py-5 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 text-xs">
          <p className="font-bold text-slate-700">
            {AUTHOR_NAME} · <span className="font-normal text-slate-500">{AUTHOR_ROLE}</span>
          </p>
          <div className="flex items-center gap-3 font-bold">
            <a href="/Harold_Castro_Chavez_CV.pdf" target="_blank" rel="noreferrer" className="text-slate-700 hover:text-blue-700">
              CV PDF (3 págs.)
            </a>
            <Link href="/cv" className="text-slate-700 hover:text-blue-700">
              CV Web
            </Link>
            <Link href="/dashboard" className="text-slate-700 hover:text-blue-700">
              WC2026 Lab
            </Link>
            <a href={LINKEDIN_URL} target="_blank" rel="noreferrer" className="text-slate-700 hover:text-blue-700">
              LinkedIn
            </a>
            <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
              GitHub
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
