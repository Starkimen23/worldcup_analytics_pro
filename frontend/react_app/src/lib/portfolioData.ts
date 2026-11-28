export type ExperienceCase = {
  id: string;
  company: string;
  role: string;
  period: string;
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
    label: "Anos de experiencia",
    detail: "Banca, salud, tecnologia y sector publico"
  },
  {
    value: "100M+",
    numericTarget: 100,
    suffix: "M+",
    decimals: 0,
    label: "Registros diarios",
    detail: "Transacciones TPV procesadas con PySpark & SQL"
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
    detail: "Log Loss 0.8747 | Brier 0.5146 | ECE 0.0243"
  }
] as const;

export const EXPERIENCE_CASES: ExperienceCase[] = [
  {
    id: "clivi",
    company: "CLIVI",
    role: "Data Analyst / Responsable de Business Intelligence",
    period: "Junio 2025 - Febrero 2026",
    location: "Ciudad de Mexico",
    sector: "Healthtech / Operaciones & Finanzas",
    impactHeadline: "Gobernanza BI, BigQuery SQL, Looker y Due Diligence ante inversionistas",
    summary:
      "Liderazgo integral del area de Business Intelligence: gobernanza de datos, monitoreo diario de KPIs en Google BigQuery, dashboards ejecutivos en Looker, modelos de forecasting y automatizacion de auditorias mensuales con Python y SQL.",
    stack: ["Google BigQuery", "SQL", "Looker", "Python", "Forecasting", "Cohortes", "Churn"],
    deliverables: [
      "Consultas SQL en Google BigQuery para seguimiento diario de revenue, churn, retencion por cohortes y desempeno operativo.",
      "Dashboards ejecutivos en Looker y modelos de forecasting para metas estrategicas y proyecciones financieras.",
      "Automatizacion mensual de archivos para auditorias de medicamentos con Python y SQL, eliminando errores manuales con entrega puntual el dia 1 de cada mes.",
      "Consolidacion y validacion de informacion financiera, comercial y operativa para due diligence ante inversionistas internacionales."
    ],
    pipelineSteps: [
      { stage: "01. Ingesta & Limpieza", tool: "Python + BigQuery", detail: "Validacion diaria de tablas operativas, clinicas y de facturacion." },
      { stage: "02. Capa Analitica", tool: "SQL BigQuery", detail: "Tablas maestras de cohortes, churn, MRR/revenue y SLA operativo." },
      { stage: "03. Visualizacion & Forecast", tool: "Looker + Python", detail: "Tableros ejecutivos, proyecciones de ingresos y reportes de auditoria dia 1." }
    ],
    metrics: [
      { label: "Entrega auditoria", value: "Dia 1", note: "Cero errores manuales mensuales" },
      { label: "KPIs centrales", value: "5+", note: "Revenue, churn, cohortes, uso, ops" },
      { label: "Nivel de rigor", value: "Due Diligence", note: "Validado para inversionistas" }
    ]
  },
  {
    id: "bluetab",
    company: "BLUETAB SOLUTIONS (Cliente: BBVA)",
    role: "Consultor de Datos — Data Scientist & Data Engineer",
    period: "Enero 2024 - Marzo 2025",
    location: "Ciudad de Mexico",
    sector: "Banca & Pagos Digitales (TPV)",
    impactHeadline: "100M+ registros transaccionales diarios con PySpark, K-Means y XGBoost",
    summary:
      "Procesamiento masivo de transacciones de terminales punto de venta (TPV) e instituciones financieras bajo estandares bancarios estrictos, creando pipelines ETL/ELT, EDA, feature engineering y modelos de segmentacion y riesgo.",
    stack: ["PySpark", "Python", "SQL", "XGBoost", "K-Means", "Arboles de Decision", "ETL/ELT"],
    deliverables: [
      "Procesamiento diario de +100 millones de registros transaccionales de TPV e instituciones financieras con PySpark, Python y SQL.",
      "EDA, feature engineering y datasets estructurados para analizar comportamiento transaccional y riesgo en retail, e-commerce, departamentales y PyMEs.",
      "Modelos de segmentacion y prediccion basados en K-Means, arboles de decision y XGBoost junto a cientificos de datos y especialistas de riesgo.",
      "Reconocimiento por desempeno de excelencia y seleccion para evaluar tecnicamente a candidatos de nuevo ingreso."
    ],
    pipelineSteps: [
      { stage: "01. Big Data ETL/ELT", tool: "PySpark + SQL", detail: "Ingesta y calidad de +100M transacciones TPV diarias en entorno bancario." },
      { stage: "02. Feature Engineering", tool: "PySpark + Python", detail: "Variables de ticket, recurrencia, estacionalidad, giro y riesgo por comercio." },
      { stage: "03. Modelado ML", tool: "K-Means + XGBoost", detail: "Segmentacion de portafolios y scoring de riesgo con arboles de decision." }
    ],
    metrics: [
      { label: "Volumen diario", value: "100M+", note: "Registros TPV procesados" },
      { label: "Modelos", value: "K-Means / XGB", note: "Segmentacion y prediccion de riesgo" },
      { label: "Reconocimiento", value: "Tech Reviewer", note: "Evaluador tecnico de candidatos" }
    ]
  },
  {
    id: "wc2026",
    company: "DRAFT ANALYTICA — WC2026",
    role: "Creador y Desarrollador de Ciencia de Datos",
    period: "2026",
    location: "Producto en Produccion",
    sector: "Sports Analytics & ML Engineering",
    impactHeadline: "Sistema multicapa Softmax v4.1 + Poisson P3H + Monte Carlo en produccion",
    summary:
      "Arquitectura completa de Ciencia de Datos desplegada en produccion: ingesta automatizada en GitHub Actions, Elo dinamico as-of, modelos probabilisticos calibrados temporalmente, API en FastAPI con artefactos en Cloudflare R2 y frontend interactivo.",
    stack: ["Python", "FastAPI", "Next.js", "XGBoost", "Poisson", "Monte Carlo", "Cloudflare R2", "Supabase"],
    deliverables: [
      "Modelo principal 1X2 v4_1_weighted_softmax_elo_form entrenado temporalmente sin data leakage (59.99% test accuracy, 0.8747 log loss).",
      "Capa de goles y marcadores P3H + politicas condicionales de empate P2F + simulador rapido de 48 selecciones con matriz Poisson analitica.",
      "Pipeline diario en GitHub Actions que actualiza datasets, recalibra artefactos compactos (.json.gz) y los publica en Cloudflare R2 para Render."
    ],
    pipelineSteps: [
      { stage: "01. Feature Store As-Of", tool: "GitHub Actions + Python", detail: "Elo dinamico, forma reciente, fuerza de rival y descanso sin fuga temporal." },
      { stage: "02. Inferencia Multicapa", tool: "Softmax v4.1 + P3H", detail: "1X2 calibrado con temperatura + matriz de marcadores Poisson." },
      { stage: "03. Serving Cloud", tool: "FastAPI + R2 + Vercel", detail: "Artefactos ligeros en R2, API en Render y simulador interactivo en Next.js." }
    ],
    metrics: [
      { label: "Partidos evaluados", value: "49,339", note: "Validacion historica as-of" },
      { label: "Log Loss (Test)", value: "0.8747", note: "Vs 1.0374 en baseline v3.1" },
      { label: "Simulador", value: "10k+ corridas", note: "48 selecciones y bracket completo" }
    ]
  },
  {
    id: "audioforeigner",
    company: "AUDIO FOREIGNER (audioforeigner.com)",
    role: "Data Analyst / Growth Analytics & Web Developer",
    period: "2025 - Actualidad",
    location: "Produccion Web & Analytics",
    sector: "Digital Analytics & Growth",
    impactHeadline: "Arquitectura de eventos GA4 + Clarity hacia BigQuery y Looker Studio",
    summary:
      "Diseno e implementacion end-to-end de analitica digital y captura conductual lista para modelos de Machine Learning, conectando eventos web con BigQuery y tableros de conversion en Looker Studio.",
    stack: ["GA4", "Microsoft Clarity", "Google BigQuery", "Looker Studio", "Vercel", "Cloudflare"],
    deliverables: [
      "Integracion de eventos de Google Analytics 4 (GA4) y Microsoft Clarity con Google BigQuery y Looker Studio.",
      "Modelado de datos de sesiones, trafico y embudos de conversion en BigQuery listo para entrenar modelos de ML.",
      "Despliegue web en produccion con Vercel, Cloudflare, 21st.dev y Squarespace."
    ],
    pipelineSteps: [
      { stage: "01. Captura Web", tool: "GA4 + Clarity", detail: "Tracking granular de sesiones, scroll, clicks y conversion." },
      { stage: "02. Data Warehouse", tool: "Google BigQuery", detail: "Esquema normalizado de eventos listo para feature engineering." },
      { stage: "03. Growth BI", tool: "Looker Studio", detail: "Seguimiento ejecutivo de trafico, atribucion y conversion." }
    ],
    metrics: [
      { label: "Fuentes unificadas", value: "GA4 + Clarity", note: "Trafico y UX conductual" },
      { label: "Warehouse", value: "BigQuery", note: "Esquema listo para ML" },
      { label: "Despliegue", value: "Produccion", note: "audioforeigner.com" }
    ]
  }
];

export const COMPLEMENTARY_EXPERIENCE = [
  {
    org: "Fierro Comercial El Pirul",
    role: "Responsable de Operaciones Financieras, Reporteo y Automatizacion",
    period: "Gestion continua - Actualidad",
    detail: "Automatizacion con agentes de cierres periodicos, seguimiento operativo y facturacion en Aspel, reduciendo intervencion presencial solo a pagos de fin de semana."
  },
  {
    org: "Itcomplements",
    role: "Analista y Desarrollador de Automatizacion e IA Jr. (Freelance)",
    period: "Ago 2022 - Dic 2023",
    detail: "Ensamble secuencial en C y XML para automatizar procesos de gobierno y retail directamente sobre infraestructura cloud de AWS."
  },
  {
    org: "Minsait",
    role: "Desarrollador Back-end y Bases de Datos",
    period: "Jul 2023 - Oct 2023",
    detail: "Desarrollo de servicios back-end en Java Spring Boot y administracion de consultas en Oracle SQL Developer."
  },
  {
    org: "ADIP — Gobierno de la CDMX (Escuela de Codigo)",
    role: "Profesor de Programacion de Software",
    period: "Feb 2023 - Ago 2023",
    detail: "Imparticion presencial del programa de certificacion de Meta en Python, Java y bases de datos MySQL."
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
  { segment: "Comercio Electronico", volumenM: 28, riesgo: 26, ticketIdx: 64, cluster: "C2 - Digital Growth" },
  { segment: "Departamentales", volumenM: 18, riesgo: 11, ticketIdx: 82, cluster: "C3 - Ticket Alto" },
  { segment: "PyMEs TPV", volumenM: 14, riesgo: 31, ticketIdx: 29, cluster: "C4 - Sensibilidad Riesgo" }
];

export const BBVA_FEATURE_IMPORTANCE = [
  { feature: "Velocidad TPV 7d / 30d", importance: 94 },
  { feature: "Ratio de contracargos", importance: 86 },
  { feature: "Ticket promedio z-score", importance: 78 },
  { feature: "Estacionalidad por giro", importance: 71 },
  { feature: "Concentracion horaria", importance: 62 },
  { feature: "Antiguedad terminal", importance: 54 }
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
    accuracy: 56.70,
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
    brier: 0.5580,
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
  { axis: "Estadistica & Forecast", score: 91 },
  { axis: "FastAPI / Next.js / Cloud", score: 88 }
];

export const SKILL_GROUPS = [
  {
    category: "Lenguajes, Datos & Cloud",
    items: ["Python (pandas, NumPy, scikit-learn)", "SQL", "PySpark", "Spark", "Google BigQuery", "MySQL", "Oracle SQL Developer", "Supabase", "Java"]
  },
  {
    category: "BI, Visualizacion & Analitica Web",
    items: ["Looker", "Looker Studio", "Power BI", "Google Analytics 4 (GA4)", "Microsoft Clarity", "Matplotlib", "Excel", "Google Sheets"]
  },
  {
    category: "Ciencia de Datos, ML & Negocio",
    items: ["EDA & Feature Engineering", "XGBoost", "Arboles de Decision", "K-Means", "Clasificacion de Texto (IA)", "Forecasting", "Cohortes & Churn", "Pipelines ETL/ELT"]
  },
  {
    category: "Desarrollo, Despliegue & Metodologias",
    items: ["FastAPI", "Spring Boot", "Next.js / TypeScript", "Git & GitHub", "Vercel", "Cloudflare / R2", "Render", "Certified SAFe 6 Scrum Master"]
  }
] as const;

export const EDUCATION_AND_CERTS = [
  {
    title: "Diplomado en Ciencia de Datos",
    institution: "Universidad Nacional Autonoma de Mexico (UNAM)",
    status: "Programa concluido"
  },
  {
    title: "Licenciatura en Matematicas Aplicadas y Computacion",
    institution: "UNAM — FES Acatlan",
    status: "Estudios cursados hasta 5.o semestre (Generacion 2021)"
  },
  {
    title: "Big Data y Spark: Ingenieria de Datos con Python y PySpark",
    institution: "Certificacion especializada",
    status: "Completada"
  },
  {
    title: "Certified SAFe 6 Scrum Master",
    institution: "Scaled Agile",
    status: "Certificacion vigente"
  },
  {
    title: "IA Generativa en AWS",
    institution: "Amazon Web Services",
    status: "Certificacion completada"
  }
] as const;
