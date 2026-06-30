import Link from "next/link";
import { ArrowRight, CheckCircle2 } from "lucide-react";

const passFeatures = [
  "Probabilidades por partido",
  "Simulador completo del Mundial 2026",
  "Bracket de 16avos",
  "Rankings de selecciones",
  "Grupos oficiales y resultados",
  "Analisis de escenarios",
  "Visualizaciones interactivas",
  "Exportaciones ligeras"
];

const audiences = [
  "Aficionados que quieren entender mejor el Mundial",
  "Creadores de contenido deportivo",
  "Periodistas y analistas",
  "Personas que disfrutan los datos aplicados al futbol"
];

export default function WC2026PassPage() {
  return (
    <main className="min-h-screen bg-command-950 text-white">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-5 py-6">
        <Link href="/" className="group">
          <p className="text-xs font-black uppercase tracking-[0.28em] text-cyan-200">Draft Analytica</p>
          <p className="mt-1 text-xs text-slate-400">World Cup Intelligence</p>
        </Link>
        <nav className="flex items-center gap-3">
          <Link
            href="/"
            className="rounded-lg border border-white/10 px-4 py-2 text-sm font-bold text-slate-200 transition hover:border-cyan-200/40 hover:text-white"
          >
            Inicio
          </Link>
          <Link
            href="/login"
            className="rounded-lg bg-white px-4 py-2 text-sm font-black text-slate-950 transition hover:bg-cyan-100"
          >
            Ya tengo pase
          </Link>
        </nav>
      </header>

      <section className="mx-auto grid max-w-7xl gap-10 px-5 pb-16 pt-10 lg:grid-cols-[1fr_0.78fr] lg:items-center lg:pb-24 lg:pt-16">
        <div>
          <div className="inline-flex rounded-lg border border-gold/30 bg-gold/10 px-4 py-2 text-xs font-bold uppercase tracking-[0.2em] text-gold">
            Pase WC2026
          </div>
          <h1 className="mt-7 max-w-4xl text-5xl font-black leading-[0.98] tracking-tight text-white md:text-7xl">
            Sigue el Mundial 2026 con datos, bracket y simulacion.
          </h1>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-300">
            Accede al analisis completo con simuladores, rankings, resultados, bracket de 16avos y visualizaciones interactivas.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/pricing"
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-gold px-6 py-3 text-center text-sm font-black text-slate-950 shadow-lg shadow-gold/20 transition hover:scale-[1.01]"
            >
              Comprar pase WC2026
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/login"
              className="inline-flex min-h-11 items-center justify-center rounded-lg border border-white/15 px-6 py-3 text-center text-sm font-black text-white transition hover:border-cyan-200/50 hover:bg-white/5"
            >
              Iniciar sesion
            </Link>
          </div>
        </div>

        <aside className="rounded-lg border border-gold/30 bg-gold/10 p-6 shadow-2xl shadow-black/24">
          <p className="text-xs font-black uppercase tracking-[0.24em] text-gold">Pago unico</p>
          <h2 className="mt-3 text-4xl font-black text-white">$149 MXN</h2>
          <p className="mt-3 text-sm leading-6 text-slate-300">
            Acceso completo a las herramientas del Mundial 2026. Sin suscripcion mensual.
          </p>
          <div className="mt-6 grid gap-3">
            {passFeatures.slice(0, 5).map((feature) => (
              <div key={feature} className="flex items-center gap-2 text-sm font-bold text-slate-100">
                <CheckCircle2 className="h-4 w-4 text-cyan-200" />
                {feature}
              </div>
            ))}
          </div>
          <Link
            href="/pricing"
            className="mt-6 block rounded-lg bg-gold px-6 py-3 text-center text-sm font-black text-slate-950 transition hover:scale-[1.01]"
          >
            Comprar pase
          </Link>
        </aside>
      </section>

      <section className="border-y border-white/10 bg-white/[0.025]">
        <div className="mx-auto max-w-7xl px-5 py-14">
          <div className="max-w-3xl">
            <p className="text-xs font-black uppercase tracking-[0.24em] text-cyan-200">Que incluye</p>
            <h2 className="mt-3 text-3xl font-black text-white md:text-5xl">
              Una experiencia concentrada en el seguimiento real del torneo.
            </h2>
          </div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {passFeatures.map((feature) => (
              <div key={feature} className="rounded-lg border border-white/10 bg-white/[0.04] p-5">
                <div className="mb-4 h-1.5 w-10 rounded-full bg-gold" />
                <p className="text-sm font-bold leading-6 text-slate-100">{feature}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-8 px-5 py-16 lg:grid-cols-[0.8fr_1.2fr]">
        <div>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-gold">Para quien es</p>
          <h2 className="mt-3 text-3xl font-black text-white md:text-4xl">
            Un pase para quienes quieren seguir el Mundial con mas contexto.
          </h2>
        </div>
        <div className="grid gap-3">
          {audiences.map((audience) => (
            <div key={audience} className="rounded-lg border border-white/10 bg-white/[0.04] px-5 py-4 text-sm font-bold text-slate-200">
              {audience}
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 pb-20">
        <div className="rounded-lg border border-cyan-200/20 bg-cyan-200/10 p-6 md:p-10">
          <p className="text-xs font-black uppercase tracking-[0.24em] text-cyan-200">Uso responsable</p>
          <p className="mt-4 text-base leading-8 text-slate-300">
            Draft Analytica no garantiza resultados deportivos ni ofrece servicios de apuestas. Las probabilidades, simulaciones y visualizaciones se generan con modelos estadisticos para analisis y comprension del futbol.
          </p>
        </div>
      </section>
    </main>
  );
}
