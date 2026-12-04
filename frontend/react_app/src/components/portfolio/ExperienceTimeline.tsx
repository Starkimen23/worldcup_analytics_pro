"use client";

import { useState } from "react";
import { ArrowRight, ArrowUpRight, Briefcase, FileText, GraduationCap, Mail } from "lucide-react";
import { GITHUB_URL, LINKEDIN_URL } from "@/lib/brand";
import {
  COMPLEMENTARY_EXPERIENCE,
  EXPERIENCE_CASES,
  SKILL_GROUPS
} from "@/lib/portfolioData";
import { useSfx } from "@/lib/sfx";

export function ExperienceTimeline() {
  const { playTabSwitch, playClick } = useSfx();
  const [selectedId, setSelectedId] = useState<string>(EXPERIENCE_CASES[0].id);
  const active = EXPERIENCE_CASES.find((item) => item.id === selectedId) || EXPERIENCE_CASES[0];

  return (
    <section id="experiencia" className="border-t border-slate-200 bg-slate-50/75 py-8 backdrop-blur-[2px]">
      <div className="mx-auto max-w-7xl px-5">
        <div className="grid gap-5 lg:grid-cols-[1.22fr_0.78fr] lg:items-stretch">
          {/* Left: Concise Verified Trajectory */}
          <div className="flex flex-col justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-700">
                    <Briefcase className="h-3.5 w-3.5" />
                    Trayectoria Verificable · Ago 2022 – 2026
                  </span>
                  <h2 className="editorial-display mt-0.5 text-xl font-black text-slate-900">
                    Impacto Comprobado (Detalle completo en CV)
                  </h2>
                </div>
                <a
                  href="/Harold_Castro_Chavez_CV.pdf"
                  target="_blank"
                  rel="noreferrer"
                  onClick={playClick}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white transition hover:bg-blue-700"
                >
                  <FileText className="h-3.5 w-3.5" />
                  Abrir CV / PDF
                  <ArrowRight className="h-3 w-3" />
                </a>
              </div>

              {/* 4 Core Cases as Compact Interactive Pills */}
              <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {EXPERIENCE_CASES.map((item) => {
                  const isSelected = item.id === active.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        playTabSwitch();
                        setSelectedId(item.id);
                      }}
                      className={`rounded-2xl border p-3 text-left transition ${
                        isSelected
                          ? "border-blue-500 bg-blue-50/80 shadow-sm"
                          : "border-slate-200 bg-slate-50/60 hover:border-blue-300"
                      }`}
                    >
                      <p className="truncate text-[10px] font-black uppercase tracking-wider text-blue-700">
                        {item.company.split(" (")[0]}
                      </p>
                      <p className="mt-0.5 truncate text-xs font-bold text-slate-900">{item.period}</p>
                      <p className="mt-0.5 truncate text-[10px] font-medium text-slate-500">{item.modality}</p>
                    </button>
                  );
                })}
              </div>

              {/* Selected Role Executive Summary */}
              <div className="mt-3 rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-sm font-black text-slate-900">{active.role}</h3>
                  <span className="data-mono text-[11px] font-bold text-blue-700">
                    {active.period} · {active.modality}
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-5 text-slate-700">{active.summary}</p>

                <div className="mt-3 grid grid-cols-3 gap-2">
                  {active.metrics.map((m) => (
                    <div key={m.label} className="rounded-xl border border-slate-200 bg-white px-2.5 py-2">
                      <p className="truncate text-[10px] font-bold uppercase text-slate-500">{m.label}</p>
                      <p className="data-mono text-sm font-black text-blue-700">{m.value}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Compact 2022-2023 & Education One-Line Clarifications */}
            <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="font-bold text-slate-700">2022–2023 &amp; Continuo:</span>
                {COMPLEMENTARY_EXPERIENCE.map((c) => (
                  <span
                    key={c.org}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-semibold text-slate-700"
                    title={`${c.role} (${c.period})`}
                  >
                    {c.org.split(" —")[0]} · {c.modality.split(" ·")[0]}
                  </span>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-600">
                <GraduationCap className="h-3.5 w-3.5 shrink-0 text-blue-600" />
                <span>
                  <strong className="text-slate-800">UNAM:</strong> Diplomado Ciencia de Datos (concluido) · MAC 4.º sem. (2020–2022 · transición a industria) · SAFe 6 · PySpark · AWS.
                </span>
              </div>
            </div>
          </div>

          {/* Right: Dual Stack + Direct Interview CTA */}
          <div className="flex flex-col justify-between gap-4">
            <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-[11px] font-bold uppercase tracking-wider text-blue-700">
                Stack Híbrido: Datos + Creatividad
              </p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <p className="text-xs font-black text-slate-900">Data, BI &amp; ML</p>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {[
                      "Python",
                      "SQL / BigQuery",
                      "PySpark",
                      "Looker",
                      "XGBoost",
                      "K-Means",
                      "Softmax / Poisson",
                      "FastAPI"
                    ].map((s) => (
                      <span
                        key={s}
                        className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-bold text-slate-700"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
                <div>
                  <p className="text-xs font-black text-slate-900">Motion, 3D &amp; Brand</p>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {SKILL_GROUPS[3].items.slice(0, 6).map((s) => (
                      <span
                        key={s}
                        className="rounded-md border border-blue-100 bg-blue-50/70 px-2 py-0.5 text-[10px] font-bold text-blue-800"
                      >
                        {s.split(" (")[0]}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            <div className="flex flex-1 flex-col justify-between rounded-3xl border border-slate-900 bg-slate-950 p-5 text-white shadow-sm">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-sky-400">
                  Disponible para Entrevista
                </p>
                <h3 className="editorial-display mt-1 text-lg font-black text-white">
                  ¿Revisamos tu reto de Datos, BI o Motion 3D?
                </h3>
                <p className="mt-1 text-xs leading-5 text-slate-300">
                  Para el desglose completo de proyectos, métricas y certificaciones consulta el CV en PDF o escríbeme directo.
                </p>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                <a
                  href="mailto:haroldcastro2301@hotmail.com"
                  onClick={playClick}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-bold text-white transition hover:bg-blue-500"
                >
                  <Mail className="h-3.5 w-3.5" />
                  Contactar ahora
                </a>
                <a
                  href="/Harold_Castro_Chavez_CV.pdf"
                  target="_blank"
                  rel="noreferrer"
                  onClick={playClick}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-bold text-white transition hover:border-sky-400"
                >
                  <FileText className="h-3.5 w-3.5 text-sky-400" />
                  CV / PDF
                </a>
                <a
                  href={LINKEDIN_URL}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-bold text-slate-200 transition hover:border-sky-400"
                >
                  LinkedIn
                  <ArrowUpRight className="h-3 w-3" />
                </a>
                <a
                  href={GITHUB_URL}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-bold text-slate-200 transition hover:border-sky-400"
                >
                  GitHub
                  <ArrowUpRight className="h-3 w-3" />
                </a>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
