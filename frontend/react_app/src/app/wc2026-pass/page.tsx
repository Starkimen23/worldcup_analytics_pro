import Link from "next/link";

const passFeatures = [
  "Probabilidades por partido",
  "Simulador completo del Mundial 2026",
  "Rankings de selecciones",
  "Comparador de equipos",
  "Radares comparativos",
  "Explorador de datos históricos",
  "Explorador de jugadores",
  "Análisis de escenarios",
  "Visualizaciones interactivas"
];

const audiences = [
  "Aficionados que quieren entender mejor el Mundial",
  "Creadores de contenido deportivo",
  "Periodistas y analistas",
  "Scouts y perfiles técnicos",
  "Personas que disfrutan los datos aplicados al fútbol"
];

export default function WC2026PassPage() {
  return (
    <main className="min-h-screen overflow-hidden bg-[radial-gradient(circle_at_top,rgba(37,99,235,0.24),transparent_34%),radial-gradient(circle_at_bottom_right,rgba(196,168,75,0.16),transparent_32%),#020617] text-white">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-5 py-6">
        <Link href="/" className="group">
          <p className="text-xs font-black uppercase tracking-[0.28em] text-cyan-200">
            Draft Analytica
          </p>
          <p className="mt-1 text-xs text-slate-400">World Cup Intelligence</p>
        </Link>

        <nav className="hidden items-center gap-3 md:flex">
          <Link
            href="/"
            className="rounded-full border border-white/10 px-4 py-2 text-sm font-bold text-slate-200 transition hover:border-cyan-200/40 hover:text-white"
          >
            Inicio
          </Link>
          <Link
            href="/login"
            className="rounded-full bg-white px-4 py-2 text-sm font-black text-slate-950 transition hover:bg-cyan-100"
          >
            Ya tengo pase
          </Link>
        </nav>
      </header>

      <section className="mx-auto grid max-w-7xl gap-10 px-5 pb-16 pt-10 lg:grid-cols-[1fr_0.85fr] lg:items-center lg:pb-24 lg:pt-16">
        <div>
          <div className="inline-flex rounded-full border border-gold/30 bg-gold/10 px-4 py-2 text-xs font-bold uppercase tracking-[0.2em] text-gold">
            Pase WC2026
          </div>

          <h1 className="mt-7 max-w-4xl text-5xl font-black leading-[0.98] tracking-tight text-white md:text-7xl">
            Analiza el Mundial 2026 con una mirada más profunda.
          </h1>

          <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-300">
            Accede al análisis completo del Mundial 2026 con simuladores, rankings,
            escenarios, exploradores y visualizaciones interactivas.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/pricing"
              className="rounded-full bg-gold px-6 py-3 text-center text-sm font-black text-slate-950 shadow-lg shadow-gold/20 transition hover:scale-[1.01]"
            >
              Comprar pase WC2026
            </Link>
            <Link
              href="/login"
              className="rounded-full border border-white/15 px-6 py-3 text-center text-sm font-black text-white transition hover:border-cyan-200/50 hover:bg-white/5"
            >
              Iniciar sesión
            </Link>
          </div>
        </div>

        <aside className="rounded-[2rem] border border-gold/30 bg-gold/10 p-6 shadow-2xl shadow-black/30">
          <p className="text-xs font-black uppercase tracking-[0.24em] text-gold">
            Pago único
          </p>
          <h2 className="mt-3 text-4xl font-black text-white">$149 MXN</h2>
          <p className="mt-3 text-sm leading-6 text-slate-300">
            Acceso completo a las herramientas de análisis del Mundial 2026.
            Sin suscripción mensual.
          </p>

          <div className="mt-6 rounded-2xl border border-white/10 bg-slate-950/40 p-4">
            <p className="text-sm font-black text-white">Incluye acceso a:</p>
            <p className="mt-2 text-sm leading-6 text-slate-400">
              Simuladores, rankings, comparadores, exploradores de datos y visualizaciones
              interactivas del torneo.
            </p>
          </div>

          <Link
            href="/pricing"
            className="mt-6 block rounded-full bg-gold px-6 py-3 text-center text-sm font-black text-slate-950 transition hover:scale-[1.01]"
          >
            Comprar pase
          </Link>

          <p className="mt-4 text-xs leading-6 text-slate-500">
            Si ya tienes cuenta o pase, inicia sesión para entrar a la plataforma.
          </p>
        </aside>
      </section>

      <section className="border-y border-white/10 bg-white/[0.025]">
        <div className="mx-auto max-w-7xl px-5 py-14">
          <div className="max-w-3xl">
            <p className="text-xs font-black uppercase tracking-[0.24em] text-cyan-200">
              Qué incluye
            </p>
            <h2 className="mt-3 text-3xl font-black text-white md:text-5xl">
              Herramientas para analizar partidos, equipos, escenarios y jugadores.
            </h2>
          </div>

          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {passFeatures.map((feature) => (
              <div key={feature} className="rounded-2xl border border-white/10 bg-white/[0.04] p-5">
                <div className="mb-4 h-1.5 w-10 rounded-full bg-gold" />
                <p className="text-sm font-bold leading-6 text-slate-100">{feature}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-8 px-5 py-16 lg:grid-cols-[0.8fr_1.2fr]">
        <div>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-gold">
            Para quién es
          </p>
          <h2 className="mt-3 text-3xl font-black text-white md:text-4xl">
            Un pase para quienes quieren seguir el Mundial con más contexto.
          </h2>
        </div>

        <div className="grid gap-3">
          {audiences.map((audience) => (
            <div key={audience} className="rounded-2xl border border-white/10 bg-white/[0.04] px-5 py-4 text-sm font-bold text-slate-200">
              {audience}
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 pb-20">
        <div className="rounded-[2rem] border border-cyan-200/20 bg-cyan-200/10 p-6 md:p-10">
          <p className="text-xs font-black uppercase tracking-[0.24em] text-cyan-200">
            Mensaje de confianza
          </p>
          <p className="mt-4 text-base leading-8 text-slate-300">
            Draft Analytica no garantiza resultados deportivos ni ofrece servicios de apuestas.
            Las probabilidades, simulaciones y visualizaciones se generan con modelos estadísticos
            para fines de análisis, educación y comprensión del fútbol.
          </p>
        </div>
      </section>

      <footer className="border-t border-white/10 px-5 py-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 text-sm text-slate-400 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="font-black text-white">Draft Analytica</p>
            <p>El fútbol no solo debe sentirse, también debe entenderse.</p>
          </div>
          <div className="flex gap-4">
            <Link href="/" className="hover:text-white">
              Inicio
            </Link>
            <Link href="/login" className="hover:text-white">
              Login
            </Link>
          </div>
        </div>
      </footer>
    </main>
  );
}