"use client";

import { useState } from "react";
import { Award, Briefcase, CheckCircle2, Clock, GraduationCap, Layers } from "lucide-react";
import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip } from "recharts";
import {
  COMPLEMENTARY_EXPERIENCE,
  EDUCATION_AND_CERTS,
  EXPERIENCE_CASES,
  SKILL_GROUPS,
  SKILL_RADAR_DATA,
  TIMELINE_CLARITY_SUMMARY
} from "@/lib/portfolioData";
import { useSfx } from "@/lib/sfx";

export function ExperienceTimeline() {
  const { playTabSwitch } = useSfx();
  const [selectedId, setSelectedId] = useState<string>(EXPERIENCE_CASES[0].id);
  const active = EXPERIENCE_CASES.find((item) => item.id === selectedId) || EXPERIENCE_CASES[0];

  return (
    <div className="space-y-16">
      <section id="experiencia" className="mx-auto max-w-7xl px-5 py-8">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-blue-700">
              <Briefcase className="h-3.5 w-3.5" />
              Trayectoria en Datos, BI, ML & Motion
            </span>
            <h2 className="editorial-display mt-3 text-3xl font-black tracking-tight text-slate-900 md:text-5xl">
              Experiencia con arquitectura e impacto medible.
            </h2>
          </div>
          <p className="max-w-xl text-sm leading-7 text-slate-600">
            Selecciona cada rol o producto para inspeccionar el flujo técnico completo, herramientas y entregables reales.
          </p>
        </div>

        {/* Crystal-clear timeline note for HR / Background Check transparency */}
        <div className="mt-6 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 sm:px-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-black uppercase tracking-wider text-slate-800">
              <Clock className="h-3.5 w-3.5 text-blue-600" />
              Línea de Tiempo Verificable · {TIMELINE_CLARITY_SUMMARY.span}
            </span>
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700">
              Modalidades explícitas (Tiempo Completo vs. Proyecto / Horas)
            </span>
          </div>
          <p className="mt-1.5 text-xs leading-5 text-slate-600">{TIMELINE_CLARITY_SUMMARY.explanation}</p>
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-[0.42fr_0.58fr]">
          <div className="space-y-3">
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
                  className={`w-full rounded-2xl border p-5 text-left transition ${
                    isSelected
                      ? "border-blue-500 bg-blue-50/70 shadow-[0_12px_30px_rgba(37,99,235,0.10)]"
                      : "border-slate-200 bg-white hover:border-blue-300 hover:bg-slate-50/60"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-black uppercase tracking-wider text-blue-600">{item.company}</span>
                    <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-bold text-slate-600">
                      {item.period}
                    </span>
                  </div>
                  <h3 className="mt-2 text-base font-black text-slate-900">{item.role}</h3>
                  <p className="mt-1 text-xs font-medium text-slate-500">
                    {item.modality} · {item.sector} · {item.location}
                  </p>
                </button>
              );
            })}
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-[0_20px_50px_rgba(15,23,42,0.06)] sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <p className="text-xs font-black uppercase tracking-wider text-blue-600">{active.company}</p>
                <h3 className="mt-1 text-2xl font-black text-slate-900">{active.role}</h3>
                <p className="mt-1 text-xs font-semibold text-slate-500">
                  {active.period} · {active.modality} · {active.location}
                </p>
              </div>
            </div>

            <p className="mt-4 text-base font-bold text-slate-900">{active.impactHeadline}</p>
            <p className="mt-2 text-sm leading-7 text-slate-600">{active.summary}</p>

            <div className="mt-6 grid gap-3 sm:grid-cols-3">
              {active.metrics.map((m) => (
                <div key={m.label} className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-bold uppercase text-slate-500">{m.label}</p>
                  <p className="mt-1 data-mono text-xl font-black text-blue-700">{m.value}</p>
                  <p className="mt-0.5 text-[11px] text-slate-600">{m.note}</p>
                </div>
              ))}
            </div>

            <div className="mt-6">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Cómo lo construí (Pipeline técnico)</p>
              <div className="mt-3 grid gap-3 md:grid-cols-3">
                {active.pipelineSteps.map((step) => (
                  <div key={step.stage} className="rounded-2xl border border-slate-200 bg-slate-50/60 p-3.5">
                    <p className="text-[11px] font-black uppercase text-blue-600">{step.stage}</p>
                    <p className="mt-1 text-xs font-bold text-slate-900">{step.tool}</p>
                    <p className="mt-1 text-xs leading-5 text-slate-600">{step.detail}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="mt-6">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Logros clave</p>
              <ul className="mt-3 space-y-2.5">
                {active.deliverables.map((d) => (
                  <li key={d} className="flex items-start gap-2.5 text-sm leading-6 text-slate-700">
                    <CheckCircle2 className="mt-1 h-4 w-4 shrink-0 text-emerald-600" />
                    <span>{d}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-6 flex flex-wrap gap-2">
              {active.stack.map((tech) => (
                <span
                  key={tech}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-bold text-slate-700"
                >
                  {tech}
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {COMPLEMENTARY_EXPERIENCE.map((item) => (
            <div key={item.org} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-300">
              <div className="flex flex-wrap items-center justify-between gap-1.5">
                <p className="text-[11px] font-bold uppercase text-blue-600">{item.period}</p>
                <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-bold text-slate-600">
                  {item.modality}
                </span>
              </div>
              <h4 className="mt-2 text-base font-black text-slate-900">{item.org}</h4>
              <p className="mt-0.5 text-xs font-bold text-slate-700">{item.role}</p>
              <p className="mt-2 text-xs leading-5 text-slate-600">{item.detail}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="stack-unam" className="border-y border-slate-200 bg-slate-50/70 py-16">
        <div className="mx-auto max-w-7xl px-5">
          <div className="grid gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
            <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-blue-700">
                <Layers className="h-3.5 w-3.5" />
                Perfil Cuantitativo & Creativo
              </span>
              <h3 className="mt-3 text-2xl font-black text-slate-900">Radar de Capacidades Técnicas</h3>
              <p className="mt-1 text-sm text-slate-600">
                Equilibrio entre analítica de negocio (BI/SQL), ingeniería de pipelines (PySpark/ETL), modelado ML y diseño en Motion/3D.
              </p>
              <div className="mt-4 h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <RadarChart data={[...SKILL_RADAR_DATA]} margin={{ top: 15, right: 24, bottom: 15, left: 24 }}>
                    <PolarGrid stroke="#cbd5e1" />
                    <PolarAngleAxis dataKey="axis" tick={{ fill: "#334155", fontSize: 11, fontWeight: 700 }} />
                    <PolarRadiusAxis domain={[0, 100]} tick={{ fill: "#64748b", fontSize: 10 }} />
                    <Radar name="Nivel técnico" dataKey="score" stroke="#2563eb" fill="#2563eb" fillOpacity={0.2} strokeWidth={2.5} />
                    <Tooltip contentStyle={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12 }} />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              {SKILL_GROUPS.map((group) => (
                <div key={group.category} className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h4 className="text-sm font-black uppercase tracking-wider text-blue-700">{group.category}</h4>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {group.items.map((skill) => (
                      <span
                        key={skill}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-10 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
              <div className="flex items-center gap-3">
                <div className="grid h-11 w-11 place-items-center rounded-2xl bg-blue-50 text-blue-700">
                  <GraduationCap className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-xl font-black text-slate-900">Educación, Certificaciones e Idiomas</h3>
                  <p className="text-xs text-slate-500">Español (Nativo) · Inglés (Comprensión escrita intermedia)</p>
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">
                <Award className="h-3.5 w-3.5" />
                UNAM + SAFe 6 + PySpark + AWS
              </span>
            </div>

            <div className="mt-5 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {EDUCATION_AND_CERTS.map((edu) => (
                <div key={edu.title} className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                  <p className="text-xs font-bold uppercase text-blue-600">{edu.status}</p>
                  <h4 className="mt-1.5 text-sm font-black text-slate-900">{edu.title}</h4>
                  <p className="mt-1 text-xs text-slate-600">{edu.institution}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
