export type ExperienceCase = {
  id: string;
  company: string;
  role: string;
  period: string;
  modality: string;
  location: string;
  sector: string;
  impactHeadline: string;
  summary: string;
  stack: string[];
  deliverables: string[];
  pipelineSteps: { stage: string; tool: string; detail: string }[];
  metrics: { label: string; value: string; note: string }[];
};

export const HERO_METRICS = [
  {
    value: "3.5+",
    numericTarget: 3.5,
    suffix: "+",
    decimals: 1,
    label: "Años de experiencia",
    detail: "Ago 2022 – 2026 · Banca, salud, tecnología y sector público"
  },
  {
    value: "100M+",
    numericTarget: 100,
    suffix: "M+",
    decimals: 0,
    label: "Registros diarios",
    detail: "Transacciones TPV procesadas con PySpark y SQL"
  },
  {
    value: "49,339",
    numericTarget: 49339,
    suffix: "",
    decimals: 0,
    label: "Partidos evaluados",
    detail: "Backtesting leakage-free de Softmax v4.1"
  },
  {
    value: "59.99%",
    numericTarget: 59.99,
    suffix: "%",
    decimals: 2,
    label: "Test Accuracy v4",
    detail: "Log Loss 0.8747 · Brier 0.5146 · ECE 0.0243"
  }
] as const;

export const EXPERIENCE_CASES: ExperienceCase[] = [
  {
    id: "clivi",
    company: "CLIVI",
    role: "Responsable de Business Intelligence & Data Storytelling",
    period: "Junio 2025 – Febrero 2026",
    modality: "Tiempo Completo",
    location: "Ciudad de México",
    sector: "Healthtech · Operaciones & Finanzas",
    impactHeadline: "Gobernanza BI en BigQuery & Looker, Auditorías Día 1 y Due Diligence Internacional",
    summary:
      "Arquitecté la gobernanza de datos en BigQuery y Looker para métricas críticas (MRR, Churn, Cohortes), respaldando rondas de Due Diligence ante inversionistas internacionales. Automaticé auditorías mensuales con Python/SQL reduciendo el error operativo a 0% y asegurando entregas el Día 1 de cada mes.",
    stack: ["Google BigQuery", "SQL", "Looker", "Python", "Forecasting", "Cohortes", "Churn"],
    deliverables: [
      "Arquitecté la gobernanza, limpieza y validación diaria en Google BigQuery para métricas críticas: MRR, revenue, churn, retención por cohortes y desempeño operativo.",
      "Construí dashboards ejecutivos en Looker y modelos de forecasting para seguimiento de metas estratégicas y proyecciones financieras.",
      "Automaticé auditorías mensuales de medicamentos con Python y SQL, reduciendo el error operativo a 0% y garantizando entregas puntuales el Día 1 de cada mes.",
      "Consolidé y validé información financiera, comercial y operativa clave utilizada en procesos de Due Diligence ante inversionistas internacionales."
    ],
    pipelineSteps: [
      { stage: "01. Ingesta & Gobernanza", tool: "Python + BigQuery", detail: "Validación diaria auditable de tablas operativas, clínicas y de facturación." },
      { stage: "02. Capa Analítica", tool: "SQL BigQuery", detail: "Modelos maestros de MRR, cohortes, churn y SLA operativo." },
      { stage: "03. Storytelling & Forecast", tool: "Looker + Python", detail: "Tableros ejecutivos, proyecciones de ingresos y reportes de auditoría Día 1." }
    ],
    metrics: [
      { label: "Entrega auditoría", value: "Día 1", note: "0% error operativo mensual" },
      { label: "KPIs centrales", value: "5+", note: "MRR, Churn, Cohortes, Uso, Ops" },
      { label: "Nivel de rigor", value: "Due Diligence", note: "Validado ante inversionistas" }
    ]
  },
  {
    id: "bluetab",
    company: "BLUETAB SOLUTIONS, AN IBM COMPANY (Cliente: BBVA)",
    role: "Consultor de Datos — Data Scientist & Data Engineer",
    period: "Enero 2024 – Marzo 2025",
    modality: "Tiempo Completo",
    location: "Ciudad de México",
    sector: "Banca & Pagos Digitales (TPV)",
    impactHeadline: "100M+ registros transaccionales diarios con PySpark, K-Means y XGBoost",
    summary:
      "Procesamiento masivo de más de 100 millones de registros transaccionales diarios de terminales punto de venta (TPV) e instituciones financieras bajo estándares bancarios estrictos, creando pipelines ETL/ELT, EDA, feature engineering y modelos de segmentación y riesgo.",
    stack: ["PySpark", "Python", "SQL", "XGBoost", "K-Means", "Árboles de Decisión", "ETL/ELT"],
    deliverables: [
      "Analicé y procesé diariamente más de 100 millones de registros transaccionales de TPV e instituciones financieras con PySpark, Python y SQL.",
      "Realicé análisis exploratorio de datos (EDA), feature engineering y datasets estructurados para evaluar comportamiento transaccional y riesgo en retail, comercio electrónico, departamentales y PyMEs.",
      "Desarrollé modelos de segmentación y predicción basados en K-Means, árboles de decisión y XGBoost en colaboración con científicos de datos y especialistas de riesgos.",
      "Reconocido por desempeño de excelencia y seleccionado para evaluar técnicamente a candidatos en entrevistas de nuevo ingreso."
    ],
    pipelineSteps: [
      { stage: "01. Big Data ETL/ELT", tool: "PySpark + SQL", detail: "Ingesta y calidad de +100M transacciones TPV diarias en entorno bancario." },
      { stage: "02. Feature Engineering", tool: "PySpark + Python", detail: "Variables de ticket, recurrencia, estacionalidad, giro y riesgo por comercio." },
      { stage: "03. Modelado ML", tool: "K-Means + XGBoost", detail: "Segmentación de portafolios y scoring de riesgo con árboles de decisión." }
    ],
    metrics: [
      { label: "Volumen diario", value: "100M+", note: "Registros TPV procesados" },
      { label: "Modelos", value: "K-Means / XGB", note: "Segmentación y predicción de riesgo" },
      { label: "Reconocimiento", value: "Tech Reviewer", note: "Evaluador técnico de candidatos" }
    ]
  },
  {
    id: "wc2026",
    company: "DRAFT ANALYTICA — WC2026 & DIVULGACIÓN",
    role: "Creador de Producto & Data Motion Designer",
    period: "2026",
    modality: "Producto en Producción",
    location: "wc2026.draftanalytica.com",
    sector: "Sports Analytics · ML Engineering · Motion & 3D",
    impactHeadline: "Softmax v4.1 + FastAPI + Next.js + Three.js & Remotion con diseño sonoro",
    summary:
      "Desarrollo end-to-end de modelos predictivos (Softmax v4.1, 59.99% acc en 49k+ partidos) desplegados en FastAPI + Next.js, acompañados de visualizaciones 3D en Three.js y piezas audiovisuales programáticas en Remotion/GSAP con diseño sonoro para democratizar la ciencia de datos.",
    stack: ["Python", "FastAPI", "Next.js", "Three.js", "Remotion", "GSAP", "Poisson", "Cloudflare R2"],
    deliverables: [
      "Modelo principal 1X2 v4_1_weighted_softmax_elo_form entrenado temporalmente sin data leakage (59.99% test accuracy, 0.8747 log loss en 49,339 partidos).",
      "Capa de goles P3H + simulador rápido de 48 selecciones con matriz Poisson analítica y visualizaciones 3D en Three.js + piezas audiovisuales en Remotion/GSAP con diseño sonoro.",
      "Pipeline diario en GitHub Actions que recalibra artefactos compactos (.json.gz) en Cloudflare R2 para servir inferencia en Render y Next.js con usuarios activos y ventas."
    ],
    pipelineSteps: [
      { stage: "01. Feature Store As-Of", tool: "GitHub Actions + Python", detail: "Elo dinámico, forma reciente, fuerza de rival y descanso sin fuga temporal." },
      { stage: "02. Inferencia Multicapa", tool: "Softmax v4.1 + P3H", detail: "1X2 calibrado con temperatura + matriz de marcadores Poisson." },
      { stage: "03. Data Art & Serving", tool: "FastAPI + Three.js + Remotion", detail: "Artefactos en R2, simulador Data Art en Next.js y narrativa audiovisual programática." }
    ],
    metrics: [
      { label: "Partidos evaluados", value: "49,339", note: "Validación histórica as-of" },
      { label: "Log Loss (Test)", value: "0.8747", note: "Vs 1.0374 en baseline v3.1" },
      { label: "Simulador & Visual", value: "10k+ corridas", note: "Three.js + Remotion + SFX" }
    ]
  },
  {
    id: "audioforeigner",
    company: "AUDIO FOREIGNER (audioforeigner.com)",
    role: "Brand Identity, Motion Graphics & Growth Analytics",
    period: "2025 – Actualidad",
    modality: "Dirección Creativa & Web",
    location: "Producción Web, Marca & Analytics",
    sector: "Creative Direction · Motion & SFX · Growth Analytics",
    impactHeadline: "Ecosistema visual, Motion + SFX y pipeline GA4 + Clarity hacia BigQuery",
    summary:
      "Diseño del ecosistema visual, identidad de marca y piezas en movimiento (Motion + SFX) para eventos y campañas digitales, integrando pipelines de analítica web (GA4 + Microsoft Clarity + BigQuery) para optimizar conversión y alcance.",
    stack: ["Brand Identity", "Motion + SFX", "GA4", "Microsoft Clarity", "Google BigQuery", "Looker Studio", "Vercel"],
    deliverables: [
      "Dirección de identidad visual, sistemas tipográficos, carteles/flyers, iluminación escénica y piezas audiovisuales con diseño sonoro (Motion + SFX) para eventos y campañas.",
      "Arquitectura end-to-end de analítica digital integrando Google Analytics 4 (GA4) y Microsoft Clarity con Google BigQuery y Looker Studio para medir tráfico, sesiones y conversión.",
      "Modelado de datos conductuales en BigQuery listo para Machine Learning y despliegue web en producción con 21st.dev, Vercel, Cloudflare y Squarespace."
    ],
    pipelineSteps: [
      { stage: "01. Identidad & Motion", tool: "Diseño Gráfico + SFX", detail: "Sistema de marca, carteles tipográficos, iluminación visual y piezas en movimiento." },
      { stage: "02. Captura & Warehouse", tool: "GA4 + Clarity + BigQuery", detail: "Tracking granular normalizado en BigQuery listo para feature engineering." },
      { stage: "03. Growth & Conversión", tool: "Looker Studio + Vercel", detail: "Seguimiento ejecutivo de tráfico, atribución y optimización de alcance." }
    ],
    metrics: [
      { label: "Sistema Creativo", value: "Brand + SFX", note: "Identidad, carteles y motion" },
      { label: "Fuentes unificadas", value: "GA4 + Clarity", note: "BigQuery listo para ML" },
      { label: "Despliegue", value: "Producción", note: "audioforeigner.com" }
    ]
  }
];

export const TIMELINE_CLARITY_SUMMARY = {
  span: "Agosto 2022 – 2026 (3.5+ años continuos)",
  explanation:
    "Cronología verificable sin vacíos ni ambigüedades: durante 2023 se combinaron asignaciones por proyecto (freelance remoto en Itcomplements), docencia presencial por horas (ADIP) y un contrato temporal back-end (Minsait), antes de pasar a dedicación exclusiva de tiempo completo en Bluetab/BBVA (2024–2025) y Clivi (2025–2026)."
};

export const COMPLEMENTARY_EXPERIENCE = [
  {
    org: "Fierro Comercial El Pirul",
    role: "Responsable de Operaciones Financieras, Reporteo y Automatización",
    period: "Gestión continua – Actualidad",
    modality: "Fines de semana · Automatizado",
    detail:
      "Automatización con agentes de cierres periódicos, seguimiento operativo y facturación en Aspel, reduciendo la intervención presencial únicamente a ejecución de pagos en fines de semana sin interferir con jornadas de tiempo completo."
  },
  {
    org: "Minsait",
    role: "Desarrollador de Back-end y Bases de Datos",
    period: "Julio 2023 – Octubre 2023",
    modality: "Contrato Temporal · Remoto",
    detail:
      "Desarrollo de servicios back-end con Java Spring Boot y administración de consultas y bases de datos en Oracle SQL Developer."
  },
  {
    org: "ADIP — Gobierno de la CDMX (Escuela de Código)",
    role: "Profesor de Programación de Software",
    period: "Febrero 2023 – Agosto 2023",
    modality: "Docencia por Horas · Presencial",
    detail:
      "Impartición presencial del programa de certificación de Meta para el aprendizaje de programación en Python, Java y bases de datos en MySQL."
  },
  {
    org: "Itcomplements",
    role: "Analista y Desarrollador de Automatización e IA Jr.",
    period: "Agosto 2022 – Diciembre 2023",
    modality: "Freelance por Proyecto · Remoto",
    detail:
      "Ensamble secuencial en C y XML para automatizar procesos de gobierno y retail directamente sobre infraestructura cloud de AWS."
  }
] as const;

export const CLIVI_COHORT_DATA = [
  { mes: "M0", cohorteQ3: 100, cohorteQ4: 100, cohorteQ1: 100 },
  { mes: "M1", cohorteQ3: 84, cohorteQ4: 87, cohorteQ1: 91 },
  { mes: "M2", cohorteQ3: 75, cohorteQ4: 79, cohorteQ1: 84 },
  { mes: "M3", cohorteQ3: 68, cohorteQ4: 73, cohorteQ1: 79 },
  { mes: "M4", cohorteQ3: 63, cohorteQ4: 69, cohorteQ1: 75 },
  { mes: "M5", cohorteQ3: 59, cohorteQ4: 66, cohorteQ1: 72 }
];

export const CLIVI_REVENUE_FORECAST = [
  { periodo: "Sep", real: 100, forecast: 98 },
  { periodo: "Oct", real: 112, forecast: 110 },
  { periodo: "Nov", real: 124, forecast: 121 },
  { periodo: "Dic", real: 131, forecast: 133 },
  { periodo: "Ene", real: 145, forecast: 142 },
  { periodo: "Feb", real: 158, forecast: 156 },
  { periodo: "Mar (Est)", real: null, forecast: 171 },
  { periodo: "Abr (Est)", real: null, forecast: 184 }
];

export const BBVA_CLUSTER_SEGMENTS = [
  { segment: "Retail Masivo", volumenM: 42, riesgo: 14, ticketIdx: 38, cluster: "C1 - Alta Frecuencia" },
  { segment: "Comercio Electrónico", volumenM: 28, riesgo: 26, ticketIdx: 64, cluster: "C2 - Digital Growth" },
  { segment: "Departamentales", volumenM: 18, riesgo: 11, ticketIdx: 82, cluster: "C3 - Ticket Alto" },
  { segment: "PyMEs TPV", volumenM: 14, riesgo: 31, ticketIdx: 29, cluster: "C4 - Sensibilidad Riesgo" }
];

export const BBVA_FEATURE_IMPORTANCE = [
  { feature: "Velocidad TPV 7d / 30d", importance: 94 },
  { feature: "Ratio de contracargos", importance: 86 },
  { feature: "Ticket promedio z-score", importance: 78 },
  { feature: "Estacionalidad por giro", importance: 71 },
  { feature: "Concentración horaria", importance: 62 },
  { feature: "Antigüedad terminal", importance: 54 }
];

export const WC2026_BENCHMARK_MODELS = [
  {
    model: "v4_trained_softmax (Test)",
    matches: "8,042",
    accuracy: 59.99,
    logLoss: 0.8747,
    brier: 0.5146,
    ece: 0.0243,
    leakageFree: true
  },
  {
    model: "v4_poisson_dynamic_lambdas",
    matches: "49,339",
    accuracy: 56.7,
    logLoss: 0.9464,
    brier: 0.5596,
    ece: 0.0598,
    leakageFree: true
  },
  {
    model: "v4_ensemble_research",
    matches: "49,339",
    accuracy: 56.06,
    logLoss: 0.9428,
    brier: 0.558,
    ece: 0.0245,
    leakageFree: true
  },
  {
    model: "v3_1_static_baseline",
    matches: "44,605",
    accuracy: 50.61,
    logLoss: 1.0374,
    brier: 0.6182,
    ece: 0.0282,
    leakageFree: false
  }
] as const;

export const SKILL_RADAR_DATA = [
  { axis: "SQL & BigQuery", score: 96 },
  { axis: "Python & ML", score: 94 },
  { axis: "PySpark / ETL", score: 90 },
  { axis: "BI (Looker / Power BI)", score: 95 },
  { axis: "Estadística & Forecast", score: 91 },
  { axis: "Motion / 3D / Next.js", score: 89 }
];

export const SKILL_GROUPS = [
  {
    category: "Lenguajes, Datos & Cloud",
    items: [
      "Python (pandas, NumPy, scikit-learn)",
      "SQL",
      "PySpark",
      "Spark",
      "Google BigQuery",
      "MySQL",
      "Oracle SQL Developer",
      "Supabase",
      "Java"
    ]
  },
  {
    category: "BI, Visualización & Analítica Web",
    items: [
      "Looker",
      "Looker Studio",
      "Power BI",
      "Google Analytics 4 (GA4)",
      "Microsoft Clarity",
      "Matplotlib",
      "Excel",
      "Google Sheets"
    ]
  },
  {
    category: "Ciencia de Datos, ML & Negocio",
    items: [
      "EDA & Feature Engineering",
      "XGBoost",
      "Árboles de Decisión",
      "K-Means",
      "Clasificación de Texto (IA)",
      "Forecasting",
      "Cohortes & Churn",
      "Pipelines ETL/ELT"
    ]
  },
  {
    category: "Motion Design, 3D Web, SFX & Despliegue",
    items: [
      "Three.js / WebGL",
      "Remotion (Video Programático)",
      "GSAP & Micro-interacciones",
      "Web Audio API / Diseño Sonoro (SFX)",
      "Identidad Visual & Sistemas Tipográficos",
      "FastAPI & Next.js / TypeScript",
      "Vercel · Cloudflare R2 · Render",
      "Certified SAFe 6 Scrum Master"
    ]
  }
] as const;

export const EDUCATION_AND_CERTS = [
  {
    title: "Diplomado en Ciencia de Datos",
    institution: "Universidad Nacional Autónoma de México (UNAM)",
    status: "Programa concluido"
  },
  {
    title: "Licenciatura en Matemáticas Aplicadas y Computación",
    institution: "UNAM — FES Acatlán",
    status: "Estudios cursados hasta 5.º semestre (Gen. 2021 · Transición a industria tiempo completo)"
  },
  {
    title: "Big Data y Spark: Ingeniería de Datos con Python y PySpark",
    institution: "Certificación especializada",
    status: "Completada"
  },
  {
    title: "Certified SAFe® 6 Scrum Master",
    institution: "Scaled Agile",
    status: "Certificación vigente"
  },
  {
    title: "IA Generativa en AWS",
    institution: "Amazon Web Services",
    status: "Certificación completada"
  }
] as const;
