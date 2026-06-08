import Link from "next/link";

const analysisItems = [
  "Probabilidades por partido",
  "Rendimiento de selecciones",
  "Comparativos entre equipos",
  "Rankings y métricas",
  "Escenarios de torneo",
  "Datos históricos",
  "Jugadores y perfiles relevantes",
  "Visualizaciones interactivas"
];

const audiences = [
  "Aficionados que quieren entender mejor el Mundial",
  "Creadores de contenido que buscan argumentos con datos",
  "Periodistas y analistas que necesitan contexto antes de opinar",
  "Scouts y perfiles técnicos que comparan equipos y jugadores",
  "Personas que quieren discutir fútbol moderno con más evidencia"
];

export default function HomePage() {
  return (
    <main className="min-h-screen overflow-hidden bg-[radial-gradient(circle_at_top_left,rgba(37,99,235,0.26),transparent_34%),radial-gradient(circle_at_bottom_right,rgba(196,168,75,0.14),transparent_32%),#020617] text-white">
      <header className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-6">
        <Link href="/" className="group min-w-0">
          <p className="text-xs font-black uppercase tracking-[0.28em] text-cyan-200">
            Draft Analytica
          </p>
          <p className="mt-1 hidden text-xs text-slate-400 sm:block">
            Inteligencia futbolística
          </p>
        </Link>

        <nav className="flex shrink-0 items-center gap-2">
          <Link
            href="/register?next=/pricing"
            className="rounded-full border border-cyan-200/30 px-3 py-2 text-xs font-black text-cyan-100 transition hover:border-cyan-200/60 hover:bg-cyan-200/10 sm:px-4 sm:text-sm"
          >
            Registrarse
          </Link>

          <Link
            href="/login"
            className="rounded-full bg-white px-3 py-2 text-xs font-black text-slate-950 transition hover:bg-cyan-100 sm:px-4 sm:text-sm"
          >
            Iniciar sesión
          </Link>
        </nav>
      </header>

      <section className="mx-auto grid max-w-7xl gap-10 px-5 pb-16 pt-10 lg:grid-cols-[1.1fr_0.9fr] lg:items-center lg:pb-24 lg:pt-16">
        <div>
          <div className="inline-flex rounded-full border border-cyan-200/20 bg-cyan-200/10 px-4 py-2 text-xs font-bold uppercase tracking-[0.2em] text-cyan-100">
            Inteligencia futbolística para WC2026
          </div>

          <h1 className="mt-7 max-w-4xl text-5xl font-black leading-[0.98] tracking-tight text-white md:text-7xl">
            El fútbol no solo debe sentirse, también debe entenderse.
          </h1>

          <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-300">
            Draft Analytica transforma datos, modelos estadísticos y visualizaciones
            interactivas en una forma más clara, profunda y profesional de leer el
            Mundial 2026.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/register?next=/pricing"
              className="rounded-full bg-gold px-6 py-3 text-center text-sm font-black text-slate-950 shadow-lg shadow-gold/20 transition hover:scale-[1.01]"
            >
              Comprar pase WC2026
            </Link>

            <Link
              href="/wc2026-pass"
              className="rounded-full border border-white/15 px-6 py-3 text-center text-sm font-black text-white transition hover:border-cyan-200/50 hover:bg-white/5"
            >
              Ver qué incluye
            </Link>

            <Link
              href="/login"
              className="rounded-full border border-white/15 px-6 py-3 text-center text-sm font-black text-white transition hover:border-cyan-200/50 hover:bg-white/5"
            >
              Ya tengo pase
            </Link>
          </div>

          <p className="mt-4 max-w-2xl text-xs leading-6 text-slate-500">
            Draft Analytica no garantiza resultados deportivos ni ofrece servicios de
            apuestas. Las probabilidades y simulaciones se generan con modelos
            estadísticos para análisis, educación y comprensión del fútbol.
          </p>
        </div>

        <div className="rounded-[2rem] border border-white/10 bg-white/[0.04] p-5 shadow-2xl shadow-black/30 backdrop-blur">
          <div className="rounded-[1.5rem] border border-cyan-200/10 bg-slate-950/70 p-5">
            <p className="text-xs font-bold uppercase tracking-[0.24em] text-gold">
              WC2026 Intelligence Board
            </p>

            <div className="mt-5 grid gap-3">
              {[
                ["Modelo predictivo", "Probabilidades por partido y escenarios"],
                ["Simulador de torneo", "Rutas posibles hasta la final"],
                ["Rankings", "Selecciones ordenadas por señales de rendimiento"],
                ["Exploradores", "Datos históricos, jugadores y comparativos"]
              ].map(([title, description]) => (
                <div
                  key={title}
                  className="rounded-2xl border border-white/10 bg-white/[0.03] p-4"
                >
                  <p className="font-black text-white">{title}</p>
                  <p className="mt-1 text-sm leading-6 text-slate-400">
                    {description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="border-y border-white/10 bg-white/[0.025]">
        <div className="mx-auto grid max-w-7xl gap-8 px-5 py-14 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <p className="text-xs font-black uppercase tracking-[0.24em] text-cyan-200">
              El problema
            </p>
            <h2 className="mt-3 text-3xl font-black text-white md:text-4xl">
              Menos narrativa vacía. Más contexto, datos y fútbol real.
            </h2>
          </div>

          <p className="text-base leading-8 text-slate-300">
            Durante años, muchos aficionados han esperado análisis y han recibido
            narrativas repetidas: frases hechas, juicios sin contexto, opiniones
            lanzadas sin revisar el partido completo y debates donde se habla más para
            defender una postura que para explicar lo que realmente ocurrió en la
            cancha.
            <br />
            <br />
            Draft Analytica nace para ir más allá de la opinión disfrazada de análisis.
            La plataforma busca darle al aficionado, al creador de contenido, al
            periodista y al analista una base más sólida para entender el fútbol
            moderno: datos, modelos, comparativos, rankings, escenarios y
            visualizaciones que ayuden a discutir el juego con más claridad, evidencia
            y contexto.
          </p>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 py-16">
        <div className="max-w-3xl">
          <p className="text-xs font-black uppercase tracking-[0.24em] text-gold">
            Qué es Draft Analytica
          </p>

          <h2 className="mt-3 text-3xl font-black text-white md:text-5xl">
            Una plataforma para leer el fútbol con datos.
          </h2>

          <p className="mt-4 text-base leading-8 text-slate-300">
            Draft Analytica combina datos históricos, modelos predictivos, rankings,
            visualizaciones y simuladores para convertir el fútbol en una experiencia
            más clara, estratégica y profesional.
          </p>
        </div>

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {analysisItems.map((item) => (
            <div
              key={item}
              className="rounded-2xl border border-white/10 bg-white/[0.04] p-5"
            >
              <div className="mb-4 h-1.5 w-10 rounded-full bg-cyan-200" />
              <p className="text-sm font-bold leading-6 text-slate-100">{item}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 pb-16">
        <div className="rounded-[2rem] border border-white/10 bg-white/[0.04] p-6 md:p-10">
          <div className="grid gap-8 lg:grid-cols-2 lg:items-center">
            <div>
              <p className="text-xs font-black uppercase tracking-[0.24em] text-cyan-200">
                Para quién es
              </p>

              <h2 className="mt-3 text-3xl font-black text-white md:text-4xl">
                Diseñado para quienes quieren entender mejor el juego.
              </h2>
            </div>

            <div className="grid gap-3">
              {audiences.map((item) => (
                <div
                  key={item}
                  className="rounded-2xl border border-white/10 bg-slate-950/40 px-4 py-3 text-sm font-bold text-slate-200"
                >
                  {item}
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 pb-20">
        <div className="rounded-[2rem] border border-gold/30 bg-gold/10 p-8 text-center md:p-12">
          <p className="text-xs font-black uppercase tracking-[0.24em] text-gold">
            Empieza con el pase WC2026
          </p>

          <h2 className="mx-auto mt-3 max-w-3xl text-3xl font-black text-white md:text-5xl">
            Accede a herramientas interactivas para analizar el Mundial 2026.
          </h2>

          <p className="mx-auto mt-4 max-w-2xl text-base leading-8 text-slate-300">
            Una perspectiva más profunda, visual y basada en datos para seguir
            selecciones, partidos, escenarios y jugadores.
          </p>

          <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
            <Link
              href="/wc2026-pass"
              className="rounded-full border border-white/15 px-6 py-3 text-center text-sm font-black text-white transition hover:border-white/40"
            >
              Ver qué incluye
            </Link>

            <Link
              href="/register?next=/pricing"
              className="rounded-full bg-gold px-6 py-3 text-center text-sm font-black text-slate-950 transition hover:scale-[1.01]"
            >
              Registrarse
            </Link>

            <Link
              href="/login"
              className="rounded-full border border-white/15 px-6 py-3 text-center text-sm font-black text-white transition hover:border-white/40"
            >
              Iniciar sesión
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-white/10 px-5 py-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 text-sm text-slate-400 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="font-black text-white">Draft Analytica</p>
            <p>El fútbol no solo debe sentirse, también debe entenderse.</p>
          </div>

          <div className="flex flex-wrap gap-4">
            <Link href="/wc2026-pass" className="hover:text-white">
              Pase WC2026
            </Link>
            <Link href="/register?next=/pricing" className="hover:text-white">
              Registrarse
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