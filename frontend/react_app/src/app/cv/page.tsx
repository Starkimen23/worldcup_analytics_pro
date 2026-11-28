"use client";

import Link from "next/link";
import { ArrowLeft, ArrowUpRight, Printer } from "lucide-react";
import { AUTHOR_NAME, AUTHOR_ROLE, AUTHOR_STACK_LINE, GITHUB_URL, LINKEDIN_URL, PORTFOLIO_URL } from "@/lib/brand";
import { COMPLEMENTARY_EXPERIENCE, EDUCATION_AND_CERTS, EXPERIENCE_CASES, SKILL_GROUPS } from "@/lib/portfolioData";

export default function CurriculumPage() {
  return (
    <main className="min-h-screen bg-slate-50/70 px-4 py-8 text-slate-900 sm:px-8">
      <div className="no-print mx-auto mb-6 flex max-w-4xl flex-wrap items-center justify-between gap-3">
        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-bold text-slate-800 shadow-sm transition hover:border-blue-300 hover:text-blue-700"
        >
          <ArrowLeft className="h-4 w-4" />
          Volver al portafolio
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={LINKEDIN_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-bold text-slate-800 shadow-sm hover:border-blue-300"
          >
            LinkedIn
            <ArrowUpRight className="h-4 w-4" />
          </a>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-bold text-slate-800 shadow-sm hover:border-blue-300"
          >
            GitHub
            <ArrowUpRight className="h-4 w-4" />
          </a>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-bold text-white shadow-sm transition hover:bg-blue-700"
          >
            <Printer className="h-4 w-4" />
            Imprimir / Guardar PDF
          </button>
        </div>
      </div>

      <article className="mx-auto max-w-4xl rounded-3xl border border-slate-200 bg-white p-8 shadow-sm sm:p-12">
        <header className="border-b border-slate-200 pb-6 text-center">
          <h1 className="text-3xl font-black uppercase tracking-tight text-slate-900">{AUTHOR_NAME}</h1>
          <p className="mt-1.5 text-base font-bold text-blue-700">
            {AUTHOR_ROLE} | {AUTHOR_STACK_LINE}
          </p>
          <p className="mt-2 text-xs font-medium text-slate-600">
            Ciudad de Mexico, Mexico · Portafolio: {PORTFOLIO_URL.replace("https://", "")} · LinkedIn: linkedin.com/in/haroldcc · GitHub: github.com/Starkimen23
          </p>
        </header>

        <section className="mt-6">
          <h2 className="border-b border-slate-200 pb-1.5 text-xs font-black uppercase tracking-wider text-slate-900">
            Perfil Profesional
          </h2>
          <p className="mt-3 text-sm leading-6 text-slate-700">
            Data Analyst y Associate Data Scientist con mas de 3.5 anos de experiencia en analitica de datos, Business Intelligence, inteligencia artificial y desarrollo tecnologico en los sectores financiero (banca), salud, tecnologia y sector publico. Experiencia comprobada en limpieza, validacion y modelado de datos procesando mas de 100 millones de registros diarios con Python, SQL, BigQuery y PySpark, automatizacion de pipelines ETL/ELT, visualizacion de KPIs en Looker y Power BI, y desarrollo de modelos de Machine Learning (XGBoost, arboles de decision, K-Means, clasificacion de texto) y forecasting orientados a revenue, churn, cohortes y eficiencia operativa.
          </p>
        </section>

        <section className="mt-7">
          <h2 className="border-b border-slate-200 pb-1.5 text-xs font-black uppercase tracking-wider text-slate-900">
            Experiencia Profesional en Datos, BI e IA
          </h2>
          <div className="mt-4 space-y-5">
            {EXPERIENCE_CASES.filter((c) => c.id === "clivi" || c.id === "bluetab").map((exp) => (
              <div key={exp.id}>
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-sm font-black text-slate-900">{exp.company}</h3>
                  <span className="text-xs font-semibold text-slate-600">{exp.period}</span>
                </div>
                <div className="flex flex-wrap items-baseline justify-between gap-2 text-xs italic text-slate-700">
                  <span>{exp.role}</span>
                  <span>{exp.location}</span>
                </div>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-5 text-slate-700">
                  {exp.deliverables.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>

        <section className="mt-7">
          <h2 className="border-b border-slate-200 pb-1.5 text-xs font-black uppercase tracking-wider text-slate-900">
            Proyectos de Analitica y Ciencia de Datos en Produccion
          </h2>
          <div className="mt-4 space-y-4">
            {EXPERIENCE_CASES.filter((c) => c.id === "wc2026" || c.id === "audioforeigner").map((proj) => (
              <div key={proj.id}>
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-sm font-black text-slate-900">{proj.company}</h3>
                  <span className="text-xs font-semibold text-slate-600">{proj.period}</span>
                </div>
                <p className="text-xs italic text-slate-700">{proj.role}</p>
                <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs leading-5 text-slate-700">
                  {proj.deliverables.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>

        <section className="mt-7">
          <h2 className="border-b border-slate-200 pb-1.5 text-xs font-black uppercase tracking-wider text-slate-900">
            Experiencia Complementaria y Automatizacion
          </h2>
          <div className="mt-3 space-y-3">
            {COMPLEMENTARY_EXPERIENCE.map((item) => (
              <div key={item.org} className="text-xs leading-5 text-slate-700">
                <div className="flex flex-wrap justify-between font-bold text-slate-900">
                  <span>{item.org} — {item.role}</span>
                  <span className="font-semibold text-slate-600">{item.period}</span>
                </div>
                <p className="mt-0.5">{item.detail}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mt-7">
          <h2 className="border-b border-slate-200 pb-1.5 text-xs font-black uppercase tracking-wider text-slate-900">
            Habilidades Tecnicas
          </h2>
          <div className="mt-3 space-y-2 text-xs leading-5 text-slate-700">
            {SKILL_GROUPS.map((g) => (
              <p key={g.category}>
                <strong className="text-slate-900">{g.category}: </strong>
                {g.items.join(", ")}.
              </p>
            ))}
          </div>
        </section>

        <section className="mt-7">
          <h2 className="border-b border-slate-200 pb-1.5 text-xs font-black uppercase tracking-wider text-slate-900">
            Educacion, Certificaciones e Idiomas
          </h2>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-xs leading-5 text-slate-700">
            {EDUCATION_AND_CERTS.map((edu) => (
              <li key={edu.title}>
                <strong className="text-slate-900">{edu.title}</strong> — {edu.institution} ({edu.status}).
              </li>
            ))}
            <li>
              <strong className="text-slate-900">Idiomas:</strong> Espanol (Nativo) | Ingles (Comprension escrita intermedia).
            </li>
          </ul>
        </section>
      </article>
    </main>
  );
}
