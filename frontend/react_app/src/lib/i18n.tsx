"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";

export type Language = "es" | "en";

type I18nContextValue = {
  language: Language;
  setLanguage: (language: Language) => void;
  t: (key: string, fallback?: string) => string;
};

const STORAGE_KEY = "draft_analytica_language";

const translations: Record<Language, Record<string, string>> = {
  es: {
    "nav.sections.platform": "Experiencia",
    "nav.sections.tournament": "Mundial 2026",
    "nav.sections.data": "Archivo y datos",
    "nav.sections.product": "Acceso",
    "nav.home": "Inicio",
    "nav.rankings": "Rankings",
    "nav.teams": "Selecciones",
    "nav.matchCenter": "Simulador de Partido",
    "nav.simulator": "Simulador Mundial 2026",
    "nav.results": "Resultados",
    "nav.groups": "Grupos Oficiales",
    "nav.dataExplorer": "Explorador de Datos",
    "nav.players": "Jugadores",
    "nav.matches": "Historial de Partidos",
    "nav.goals": "Goles",
    "nav.signals": "Señales y Contexto",
    "nav.methodology": "Metodología",
    "nav.developers": "API para desarrolladores",
    "nav.pricing": "World Cup Pass",
    "nav.account": "Cuenta",
    "nav.feedback": "Sugerencias",
    "common.loading": "Cargando...",
    "common.error": "Error",
    "common.pending": "Pendiente",
    "common.final": "Final",
    "common.live": "En vivo",
    "common.noData": "No disponible",
    "common.activeAccess": "Acceso activo",
    "common.worldCupPass": "World Cup Pass",
    "common.fullAccessActive": "Acceso completo activo",
    "common.signOut": "Cerrar sesión",
    "common.reset": "Limpiar",
    "common.loadMore": "Mostrar más",
    "accessibility.group": "Opciones de accesibilidad",
    "accessibility.light": "Activar tema claro",
    "accessibility.dark": "Activar tema oscuro",
    "accessibility.contrast": "Alternar alto contraste",
    "accessibility.fontSize": "Alternar tamaño de texto grande",
    "language.label": "Idioma",
    "language.es": "ES",
    "language.en": "EN",
    "home.brandSubline": "Inteligencia futbolística",
    "home.register": "Registrarse",
    "home.signIn": "Iniciar sesión",
    "home.kicker": "Inteligencia futbolística para WC2026",
    "home.title": "El fútbol no solo debe sentirse, también debe entenderse.",
    "home.subtitle": "Draft Analytica transforma datos, modelos estadísticos y visualizaciones interactivas en una forma más clara, profunda y profesional de leer el Mundial 2026.",
    "home.buy": "Comprar pase WC2026",
    "home.includes": "Ver qué incluye",
    "home.login": "Ya tengo pase",
    "home.disclaimer": "Draft Analytica no garantiza resultados deportivos ni ofrece servicios de apuestas. Las probabilidades y simulaciones se generan con modelos estadísticos para análisis, educación y comprensión del fútbol.",
    "home.problemKicker": "El problema",
    "home.problemTitle": "Menos narrativa vacía. Más contexto, datos y fútbol real.",
    "home.productKicker": "Qué es Copa del Mundo 2026",
    "home.productTitle": "Una plataforma para leer el fútbol con datos.",
    "home.audienceKicker": "Para quién es",
    "home.audienceTitle": "Diseñado para quienes quieren entender mejor el juego.",
    "home.startKicker": "Empieza con el pase WC2026",
    "home.startTitle": "Accede a herramientas interactivas para analizar el Mundial 2026.",
    "pricing.title": "Copa del Mundo 2026 World Cup Pass",
    "pricing.subtitle": "Pago único para desbloquear la experiencia completa del Mundial 2026 hasta el 20 de julio de 2026.",
    "pricing.free": "Continuar gratis",
    "pricing.buy": "Comprar World Cup Pass",
    "pricing.signInToBuy": "Iniciar sesión para comprar",
    "pricing.preparing": "Preparando acceso...",
    "pricing.hasAccess": "Ya tienes acceso completo",
    "auth.loginKicker": "Portal oficial",
    "auth.loginHelp": "Acceso para usuarios registrados.",
    "auth.user": "Usuario",
    "auth.password": "Contraseña",
    "auth.loginButton": "Entrar",
    "auth.loggingIn": "Entrando...",
    "auth.clearSession": "Limpiar sesión guardada",
    "auth.continueDashboard": "Continuar al dashboard",
    "auth.sessionCleared": "Sesión local limpiada. Intenta entrar de nuevo.",
    "auth.registerTitle": "Crear cuenta",
    "auth.registerHelp": "Crea tu cuenta para comprar el pase WC2026 y acceder a la plataforma.",
    "auth.name": "Nombre",
    "auth.email": "Correo",
    "auth.createAccount": "Crear cuenta",
    "auth.creatingAccount": "Creando cuenta...",
    "auth.hasAccount": "¿Ya tienes cuenta?",
    "auth.signIn": "Inicia sesión",
    "dashboard.hero": "El Mundial 2026 explicado con datos, simulación y análisis.",
    "dashboard.subtitle": "Copa del Mundo 2026 by Draft Analytica es la experiencia especial para seguir el Mundial 2026 con una mirada más inteligente: probabilidades, simulaciones, contexto por selección y análisis para entender mejor el torneo.",
    "dashboard.ctaExplore": "Explorar gratis",
    "dashboard.ctaSimulator": "Ver simulador",
    "dashboard.ctaPass": "Conocer el World Cup Pass",
    "simulator.badge": "Simulador Mundial 2026",
    "simulator.title": "Simulador oficial grupo por grupo",
    "simulator.subtitle": "Grupos oficiales, 72 partidos de fase de grupos, mejores terceros, bracket y simulación rápida hasta la final.",
    "simulator.fastOnly": "La simulación pública está optimizada en modo rápido para proteger el rendimiento del servidor.",
    "simulator.ctaCustom": "¿Necesitas una simulación profesional de más de 100,000 corridas? Escríbenos y te entregamos un análisis personalizado.",
    "simulator.run": "Simular Mundial",
    "simulator.running": "Simulando...",
    "simulator.path": "Ver camino más probable",
    "results.badge": "Resultados",
    "results.title": "Resultados del Mundial 2026",
    "results.refreshTitle": "Actualizacion de data",
    "results.subtitle": "Partidos jugados, en vivo y pendientes con marcador solo cuando existe dato real.",
    "results.empty": "Todavía no hay resultados cargados.",
    "results.error": "No se pudieron cargar resultados.",
    "results.liveSection": "En vivo",
    "results.finalSection": "Finalizados",
    "results.pendingSection": "Pendientes",
    "results.showing": "Mostrando",
    "results.uniqueMatches": "partidos únicos",
    "model.title": "Cómo leer las métricas",
    "model.subtitle": "Glosario breve, fuentes y límites de Draft Analytica v4.1",
    "model.xg": "Goles esperados: estima la calidad de las ocasiones. No es un marcador prometido.",
    "model.elo": "Rating dinámico que cambia según rival, resultado y contexto competitivo.",
    "model.index": "Señal comparativa de fuerza del modelo. Sirve para ordenar, no equivale a una probabilidad.",
    "model.uncertainty": "Partidos con probabilidades cercanas deben leerse como abiertos. Ninguna predicción garantiza el resultado.",
    "model.sourcesTitle": "Fuentes y fiabilidad",
    "model.sourcesBody": "v4.1 estima el 1X2 con resultados internacionales, Elo dinámico, forma reciente, fuerza de rivales y descanso. Poisson v3.1 aporta lambdas y marcadores auxiliares; FIFA interviene en esa capa del torneo. xG, mercado y jugadores tienen cobertura parcial y no son señales centrales del softmax v4.1. Las estimaciones no ofrecen un margen de error fijo ni garantizan resultados.",
    "signals.badge": "Señales",
    "signals.title": "Señales y Contexto"
  },
  en: {
    "nav.sections.platform": "Experience",
    "nav.sections.tournament": "World Cup 2026",
    "nav.sections.data": "Archive & Data",
    "nav.sections.product": "Access",
    "nav.home": "Home",
    "nav.rankings": "Rankings",
    "nav.teams": "Teams",
    "nav.matchCenter": "Match Simulator",
    "nav.simulator": "World Cup Simulator",
    "nav.results": "Results",
    "nav.groups": "Official Groups",
    "nav.dataExplorer": "Data Explorer",
    "nav.players": "Players",
    "nav.matches": "Match History",
    "nav.goals": "Goals",
    "nav.signals": "Signals & Context",
    "nav.methodology": "Methodology",
    "nav.developers": "Developer API",
    "nav.pricing": "World Cup Pass",
    "nav.account": "Account",
    "nav.feedback": "Suggestions",
    "common.loading": "Loading...",
    "common.error": "Error",
    "common.pending": "Pending",
    "common.final": "Final",
    "common.live": "Live",
    "common.noData": "Not available",
    "common.activeAccess": "Active access",
    "common.worldCupPass": "World Cup Pass",
    "common.fullAccessActive": "Full access active",
    "common.signOut": "Sign out",
    "common.reset": "Reset",
    "common.loadMore": "Show more",
    "accessibility.group": "Accessibility options",
    "accessibility.light": "Switch to light theme",
    "accessibility.dark": "Switch to dark theme",
    "accessibility.contrast": "Toggle high contrast",
    "accessibility.fontSize": "Toggle large text",
    "language.label": "Language",
    "language.es": "ES",
    "language.en": "EN",
    "home.brandSubline": "Football intelligence",
    "home.register": "Register",
    "home.signIn": "Sign in",
    "home.kicker": "Football intelligence for WC2026",
    "home.title": "Football should not only be felt. It should also be understood.",
    "home.subtitle": "Draft Analytica turns data, statistical models and interactive visualizations into a clearer, deeper and more serious way to read the 2026 World Cup.",
    "home.buy": "Buy WC2026 Pass",
    "home.includes": "See what's included",
    "home.login": "I already have access",
    "home.disclaimer": "Draft Analytica does not guarantee sports results or provide betting services. Probabilities and simulations are generated with statistical models for analysis, education and football understanding.",
    "home.problemKicker": "The problem",
    "home.problemTitle": "Less empty narrative. More context, data and real football.",
    "home.productKicker": "What World Cup 2026 is",
    "home.productTitle": "A platform for reading football through data.",
    "home.audienceKicker": "Who it is for",
    "home.audienceTitle": "Designed for people who want to understand the game better.",
    "home.startKicker": "Start with the WC2026 Pass",
    "home.startTitle": "Access interactive tools to analyze the 2026 World Cup.",
    "pricing.title": "World Cup 2026 Pass",
    "pricing.subtitle": "One-time payment to unlock the complete 2026 World Cup experience through July 20, 2026.",
    "pricing.free": "Continue free",
    "pricing.buy": "Buy World Cup Pass",
    "pricing.signInToBuy": "Sign in to buy",
    "pricing.preparing": "Preparing access...",
    "pricing.hasAccess": "You already have full access",
    "auth.loginKicker": "Official portal",
    "auth.loginHelp": "Access for registered users.",
    "auth.user": "Username",
    "auth.password": "Password",
    "auth.loginButton": "Enter",
    "auth.loggingIn": "Signing in...",
    "auth.clearSession": "Clear saved session",
    "auth.continueDashboard": "Continue to dashboard",
    "auth.sessionCleared": "Local session cleared. Try signing in again.",
    "auth.registerTitle": "Create account",
    "auth.registerHelp": "Create your account to buy the WC2026 Pass and access the platform.",
    "auth.name": "Name",
    "auth.email": "Email",
    "auth.createAccount": "Create account",
    "auth.creatingAccount": "Creating account...",
    "auth.hasAccount": "Already have an account?",
    "auth.signIn": "Sign in",
    "dashboard.hero": "The 2026 World Cup explained with data, simulation and analysis.",
    "dashboard.subtitle": "World Cup 2026 by Draft Analytica is the special experience for following the tournament with a smarter lens: probabilities, simulations, team context and analysis to understand it better.",
    "dashboard.ctaExplore": "Explore free",
    "dashboard.ctaSimulator": "Open simulator",
    "dashboard.ctaPass": "View World Cup Pass",
    "simulator.badge": "World Cup Simulator",
    "simulator.title": "Official group-by-group simulator",
    "simulator.subtitle": "Official groups, 72 group-stage matches, best third-place teams, bracket and fast simulation through the final.",
    "simulator.fastOnly": "The public simulation is optimized in fast mode to protect server performance.",
    "simulator.ctaCustom": "Need a custom simulation with more than 100,000 runs? Contact us and we will deliver a tailored analysis.",
    "simulator.run": "Simulate World Cup",
    "simulator.running": "Simulating...",
    "simulator.path": "Show most likely path",
    "results.badge": "Results",
    "results.title": "World Cup 2026 Results",
    "results.refreshTitle": "Data refresh",
    "results.subtitle": "Played, live and pending matches. Scores appear only when real data exists.",
    "results.empty": "No results have been loaded yet.",
    "results.error": "Results could not be loaded.",
    "results.liveSection": "Live",
    "results.finalSection": "Completed",
    "results.pendingSection": "Upcoming",
    "results.showing": "Showing",
    "results.uniqueMatches": "unique matches",
    "model.title": "How to read the metrics",
    "model.subtitle": "A short glossary, data sources and limits for Draft Analytica v4.1",
    "model.xg": "Expected goals estimate chance quality. They are not a promised scoreline.",
    "model.elo": "A dynamic rating that changes with the opponent, result and competitive context.",
    "model.index": "A comparative model-strength signal used for ranking. It is not a probability.",
    "model.uncertainty": "Matches with close probabilities should be read as open. No prediction guarantees an outcome.",
    "model.sourcesTitle": "Sources and reliability",
    "model.sourcesBody": "v4.1 estimates 1X2 from international results, dynamic Elo, recent form, opponent strength and rest. Poisson v3.1 supplies auxiliary lambdas and scorelines; FIFA is used in that tournament layer. xG, market and player data have partial coverage and are not core softmax v4.1 signals. Estimates have no fixed margin of error and do not guarantee results.",
    "signals.badge": "Signals",
    "signals.title": "Signals & Context"
  }
};

const I18nContext = createContext<I18nContextValue | null>(null);

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguageState] = useState<Language>("es");

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "es" || stored === "en") setLanguageState(stored);
  }, []);

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const value = useMemo<I18nContextValue>(
    () => ({
      language,
      setLanguage(next) {
        setLanguageState(next);
        window.localStorage.setItem(STORAGE_KEY, next);
        document.documentElement.lang = next;
      },
      t(key, fallback) {
        return translations[language][key] || translations.es[key] || fallback || key;
      }
    }),
    [language]
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const context = useContext(I18nContext);
  if (!context) {
    throw new Error("useI18n must be used inside LanguageProvider");
  }
  return context;
}
