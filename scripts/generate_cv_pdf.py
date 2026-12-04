"""Generate a clean 3-page ATS-friendly PDF CV for frontend/react_app/public/Harold_Castro_Chavez_CV.pdf."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_PDF = PROJECT_ROOT / "frontend" / "react_app" / "public" / "Harold_Castro_Chavez_CV.pdf"
TEMP_HTML = PROJECT_ROOT / "tmp" / "cv_3pages.html"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]

HTML_CONTENT = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<title>Harold Castro Chávez — CV</title>
<style>
  @page {
    size: letter;
    margin: 11mm 13mm;
  }
  * {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }
  body {
    font-family: "Segoe UI", Inter, Arial, sans-serif;
    color: #0f172a;
    font-size: 9pt;
    line-height: 1.38;
    background: #ffffff;
  }
  .page {
    page-break-after: always;
    break-after: page;
  }
  .page:last-child {
    page-break-after: auto;
    break-after: auto;
  }
  header {
    border-bottom: 2px solid #2563eb;
    padding-bottom: 8px;
    margin-bottom: 10px;
  }
  h1 {
    font-size: 19pt;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #0f172a;
  }
  .role {
    margin-top: 2px;
    font-size: 10pt;
    font-weight: 700;
    color: #1d4ed8;
  }
  .stack-line {
    margin-top: 2px;
    font-family: Consolas, monospace;
    font-size: 8pt;
    color: #475569;
  }
  .contact {
    margin-top: 4px;
    font-size: 8.3pt;
    color: #334155;
  }
  .kpi-strip {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 7px;
    margin-bottom: 10px;
  }
  .kpi {
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 6px 8px;
    background: #f8fafc;
  }
  .kpi-val {
    font-size: 12pt;
    font-weight: 800;
    color: #1d4ed8;
  }
  .kpi-lbl {
    font-size: 7.2pt;
    font-weight: 700;
    text-transform: uppercase;
    color: #475569;
  }
  .kpi-sub {
    font-size: 7pt;
    color: #64748b;
  }
  h2 {
    font-size: 9.5pt;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #0f172a;
    border-bottom: 1.5px solid #cbd5e1;
    padding-bottom: 2px;
    margin-top: 9px;
    margin-bottom: 6px;
  }
  p.summary {
    color: #334155;
    margin-bottom: 5px;
  }
  .job {
    margin-bottom: 8px;
  }
  .job-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
  }
  .company {
    font-size: 9.7pt;
    font-weight: 800;
    color: #0f172a;
  }
  .period {
    font-size: 8.2pt;
    font-weight: 700;
    color: #1d4ed8;
    white-space: nowrap;
  }
  .job-sub {
    display: flex;
    justify-content: space-between;
    font-size: 8.6pt;
    font-style: italic;
    color: #475569;
    margin-bottom: 3px;
  }
  ul {
    padding-left: 15px;
  }
  li {
    margin-bottom: 2.5px;
    color: #1e293b;
  }
  .tag-row {
    margin-top: 3px;
    font-size: 7.7pt;
    color: #475569;
    font-family: Consolas, monospace;
  }
  .box {
    border: 1px solid #e2e8f0;
    border-radius: 7px;
    padding: 7px 10px;
    background: #f8fafc;
    margin-bottom: 7px;
  }
  .skill-block {
    margin-bottom: 5px;
  }
  .skill-title {
    font-weight: 800;
    color: #0f172a;
  }
  .edu-item {
    margin-bottom: 4px;
  }
  .page-foot {
    margin-top: 8px;
    border-top: 1px solid #e2e8f0;
    padding-top: 4px;
    display: flex;
    justify-content: space-between;
    font-size: 7.5pt;
    color: #64748b;
  }
</style>
</head>
<body>

  <!-- PAGE 1: Perfil, KPIs & Experiencia Corporativa (Clivi + Bluetab/BBVA) -->
  <section class="page">
    <header>
      <h1>HAROLD CASTRO CHÁVEZ</h1>
      <div class="role">Data Analyst · Associate Data Scientist · BI &amp; Data Storytelling</div>
      <div class="stack-line">SQL · Python · Google BigQuery · PySpark · Looker · XGBoost · K-Means · Softmax/Poisson · Three.js &amp; Remotion</div>
      <div class="contact">
        Ciudad de México, México · +52 56 1004 6428 · haroldcastro2301@hotmail.com ·
        harold.draftanalytica.com · linkedin.com/in/haroldcc · github.com/Starkimen23
      </div>
    </header>

    <div class="kpi-strip">
      <div class="kpi">
        <div class="kpi-val">3.5+ años</div>
        <div class="kpi-lbl">Experiencia Continua</div>
        <div class="kpi-sub">Ago 2022 – 2026</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">100M+</div>
        <div class="kpi-lbl">Registros Diarios</div>
        <div class="kpi-sub">TPV PySpark &amp; SQL (BBVA)</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">49,339</div>
        <div class="kpi-lbl">Partidos Evaluados</div>
        <div class="kpi-sub">Backtesting leakage-free</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">59.99%</div>
        <div class="kpi-lbl">Test Accuracy v4</div>
        <div class="kpi-sub">LogLoss 0.8747 · ECE 0.0243</div>
      </div>
    </div>

    <h2>Perfil Profesional</h2>
    <p class="summary">
      Data Analyst, Associate Data Scientist y Especialista en Business Intelligence &amp; Data Storytelling con más de 3.5 años de experiencia continua (Agosto 2022 – 2026) en los sectores financiero (banca), healthtech, tecnología y sector público. Experiencia comprobada diseñando pipelines ETL/ELT de gran escala (100M+ registros diarios en PySpark y SQL), gobernanza financiera y operativa en Google BigQuery y Looker para procesos de Due Diligence internacional, y modelos predictivos calibrados en producción (XGBoost, K-Means, Softmax, Poisson) acompañados de narrativas visuales y productos interactivos end-to-end.
    </p>

    <h2>Experiencia Profesional en Datos, BI e IA (Tiempo Completo)</h2>

    <div class="job">
      <div class="job-head">
        <span class="company">CLIVI</span>
        <span class="period">Junio 2025 – Febrero 2026 · Tiempo Completo</span>
      </div>
      <div class="job-sub">
        <span>Responsable de Business Intelligence &amp; Data Storytelling</span>
        <span>Ciudad de México · Healthtech</span>
      </div>
      <ul>
        <li>Arquitecté la gobernanza, limpieza y validación diaria en <strong>Google BigQuery</strong> para métricas críticas de negocio: <strong>MRR, revenue, churn, retención por cohortes</strong> y desempeño operativo clínico.</li>
        <li>Construí dashboards ejecutivos en <strong>Looker</strong> y modelos de <strong>forecasting</strong> en Python para seguimiento de metas estratégicas y proyecciones financieras.</li>
        <li>Automaticé auditorías mensuales de medicamentos con <strong>Python y SQL</strong>, reduciendo el error operativo a <strong>0%</strong> y garantizando entregas puntuales el <strong>Día 1</strong> de cada mes.</li>
        <li>Consolidé y validé información financiera, comercial y operativa clave utilizada directamente en rondas de <strong>Due Diligence ante inversionistas internacionales</strong>.</li>
      </ul>
      <div class="tag-row">Stack: Google BigQuery · SQL · Looker · Python · Cohortes · Churn · Forecasting</div>
    </div>

    <div class="job">
      <div class="job-head">
        <span class="company">BLUETAB SOLUTIONS, AN IBM COMPANY (Cliente: BBVA)</span>
        <span class="period">Enero 2024 – Marzo 2025 · Tiempo Completo</span>
      </div>
      <div class="job-sub">
        <span>Consultor de Datos — Data Scientist &amp; Data Engineer</span>
        <span>Ciudad de México · Banca &amp; Pagos Digitales (TPV)</span>
      </div>
      <ul>
        <li>Analicé y procesé diariamente más de <strong>100 millones de registros transaccionales</strong> de terminales punto de venta (TPV) e instituciones financieras bajo estándares bancarios estrictos con <strong>PySpark, Python y SQL</strong>.</li>
        <li>Ejecuté análisis exploratorio de datos (EDA), feature engineering y datasets estructurados para evaluar comportamiento transaccional y riesgo en retail, comercio electrónico, tiendas departamentales y PyMEs.</li>
        <li>Desarrollé modelos de segmentación y predicción basados en <strong>K-Means, árboles de decisión y XGBoost</strong> en colaboración directa con científicos de datos y especialistas de riesgos.</li>
        <li>Reconocido por desempeño de excelencia y seleccionado como <strong>Tech Reviewer</strong> para evaluar técnicamente a candidatos de nuevo ingreso en Ciencia e Ingeniería de Datos.</li>
      </ul>
      <div class="tag-row">Stack: PySpark · Python · SQL · XGBoost · K-Means · Árboles de Decisión · ETL/ELT</div>
    </div>

    <div class="page-foot">
      <span>Harold Castro Chávez — Currículum Vitae</span>
      <span>Página 1 de 3</span>
    </div>
  </section>

  <!-- PAGE 2: Productos en Producción (WC2026 & Audio Foreigner) + Experiencia Complementaria -->
  <section class="page">
    <h2>Productos de Datos, ML Engineering &amp; Data Storytelling en Producción</h2>

    <div class="job">
      <div class="job-head">
        <span class="company">DRAFT ANALYTICA — WC2026 ANALYTICS PRO</span>
        <span class="period">2026 · Producto en Producción</span>
      </div>
      <div class="job-sub">
        <span>Creador de Producto, ML Engineer &amp; Data Motion Designer</span>
        <span>wc2026.draftanalytica.com · harold.draftanalytica.com</span>
      </div>
      <ul>
        <li>Diseñé y entrené el modelo principal 1X2 <code>v4_1_weighted_softmax_elo_form</code> con validación temporal estricta sin fuga de datos (<em>leakage-free</em>): <strong>59.99% Test Accuracy</strong>, <strong>0.8747 Log Loss</strong>, <strong>0.5146 Brier</strong> y <strong>0.0243 ECE</strong> evaluados sobre <strong>49,339 partidos</strong> (vs. 1.0374 Log Loss en baseline).</li>
        <li>Implementé capa de goles P3H + simulador Monte Carlo de 48 selecciones (10,000+ corridas vectorizadas) con matriz Poisson analítica y un snapshot ultra-compacto (<code>wc2026_lite_model.json</code>, 82 KB) para inferencia en &lt;1 ms.</li>
        <li>Orquesté pipeline diario en <strong>GitHub Actions</strong> que recalibra artefactos compactos (<code>.json.gz</code>) en <strong>Cloudflare R2</strong> para servir inferencia en <strong>FastAPI</strong> (Render) y <strong>Next.js</strong> (Vercel) con usuarios activos y pagos integrados.</li>
        <li>Construí visualizaciones interactivas 3D en <strong>Three.js</strong> y cápsulas explicativas programáticas en <strong>Remotion + GSAP + Web Audio SFX</strong> para comunicar estadística compleja a audiencias técnicas y ejecutivas.</li>
      </ul>
      <div class="tag-row">Stack: Python · FastAPI · Next.js · TypeScript · Three.js · Remotion · GSAP · Cloudflare R2 · Supabase</div>
    </div>

    <div class="job">
      <div class="job-head">
        <span class="company">AUDIO FOREIGNER (audioforeigner.com)</span>
        <span class="period">2025 – Actualidad · Dirección Creativa &amp; Growth Analytics</span>
      </div>
      <div class="job-sub">
        <span>Brand Identity, Motion Graphics &amp; Growth Analytics</span>
        <span>Producción Web, Marca &amp; Analítica Digital</span>
      </div>
      <ul>
        <li>Arquitecté el pipeline end-to-end de analítica digital integrando <strong>Google Analytics 4 (GA4)</strong> y <strong>Microsoft Clarity</strong> con <strong>Google BigQuery</strong> y <strong>Looker Studio</strong> para medir tráfico, retención, sesiones y conversión.</li>
        <li>Modelado de datos conductuales en BigQuery preparado para feature engineering y Machine Learning, desplegando ecosistemas web en producción sobre <strong>Vercel</strong> y <strong>Cloudflare</strong>.</li>
        <li>Dirección de identidad visual, sistemas tipográficos, cartelería y piezas audiovisuales con diseño sonoro (Motion + SFX) para campañas y eventos.</li>
      </ul>
      <div class="tag-row">Stack: GA4 · Microsoft Clarity · Google BigQuery · Looker Studio · Vercel · Brand Systems · Motion + SFX</div>
    </div>

    <h2>Experiencia Complementaria y Asignaciones 2022–2023 (Cronología Verificable)</h2>
    <div class="box">
      <p style="font-size: 8.6pt; color: #334155;">
        <strong>Continuidad laboral verificable (Agosto 2022 – 2026, 3.5+ años continuos):</strong> Durante 2023 se combinaron asignaciones remotas por proyecto (Itcomplements), docencia presencial por horas (ADIP — Gobierno CDMX) y un contrato temporal back-end (Minsait), antes de transicionar a dedicación exclusiva de tiempo completo en Bluetab/BBVA (2024–2025) y Clivi (2025–2026).
      </p>
    </div>

    <div class="job">
      <div class="job-head">
        <span class="company">Fierro Comercial El Pirul</span>
        <span class="period">Gestión continua – Actualidad · Fines de semana / Automatizado</span>
      </div>
      <div class="job-sub"><span>Responsable de Operaciones Financieras, Reporteo y Automatización</span><span>CDMX</span></div>
      <p style="color:#334155;">Automatización con agentes de cierres periódicos, seguimiento operativo y facturación en Aspel, reduciendo la intervención presencial únicamente a ejecución de pagos en fines de semana sin interferir con jornadas de tiempo completo.</p>
    </div>

    <div class="job">
      <div class="job-head">
        <span class="company">Minsait (Indra)</span>
        <span class="period">Julio 2023 – Octubre 2023 · Contrato Temporal · Remoto</span>
      </div>
      <div class="job-sub"><span>Desarrollador de Back-end y Bases de Datos</span><span>Remoto</span></div>
      <p style="color:#334155;">Desarrollo de servicios back-end con Java Spring Boot y administración y optimización de consultas en Oracle SQL Developer.</p>
    </div>

    <div class="job">
      <div class="job-head">
        <span class="company">ADIP — Gobierno de la CDMX (Escuela de Código)</span>
        <span class="period">Febrero 2023 – Agosto 2023 · Docencia por Horas · Presencial</span>
      </div>
      <div class="job-sub"><span>Profesor de Programación de Software</span><span>Ciudad de México</span></div>
      <p style="color:#334155;">Impartición presencial del programa de certificación de Meta para el aprendizaje de programación en Python, Java y bases de datos relacionales en MySQL.</p>
    </div>

    <div class="job">
      <div class="job-head">
        <span class="company">Itcomplements</span>
        <span class="period">Agosto 2022 – Diciembre 2023 · Freelance por Proyecto · Remoto</span>
      </div>
      <div class="job-sub"><span>Analista y Desarrollador de Automatización e IA Jr.</span><span>Remoto · AWS</span></div>
      <p style="color:#334155;">Ensamble secuencial en C y XML para automatizar procesos de gobierno y retail directamente sobre infraestructura cloud de AWS.</p>
    </div>

    <div class="page-foot">
      <span>Harold Castro Chávez — Currículum Vitae</span>
      <span>Página 2 de 3</span>
    </div>
  </section>

  <!-- PAGE 3: Habilidades Técnicas, Educación (UNAM 4.º sem. 2020-2022), Certificaciones e Idiomas -->
  <section class="page">
    <h2>Habilidades Técnicas, Ciencia de Datos &amp; Narrativa Visual</h2>

    <div class="box">
      <div class="skill-block">
        <span class="skill-title">Lenguajes, Ingeniería de Datos &amp; Cloud:</span>
        Python (pandas, NumPy, scikit-learn, SciPy), SQL avanzado, PySpark, Apache Spark, Google BigQuery, MySQL, Oracle SQL Developer, PostgreSQL / Supabase, Java (Spring Boot), AWS, Cloudflare R2, GitHub Actions, Docker.
      </div>
      <div class="skill-block">
        <span class="skill-title">Business Intelligence, Visualización &amp; Analítica Digital:</span>
        Looker, Looker Studio, Power BI, Google Analytics 4 (GA4), Microsoft Clarity, Matplotlib, Excel avanzado, Google Sheets, diseño de KPIs ejecutivos (MRR, Churn, Retención por Cohortes, LTV, Due Diligence).
      </div>
      <div class="skill-block">
        <span class="skill-title">Ciencia de Datos, Machine Learning &amp; Estadística:</span>
        EDA &amp; Feature Engineering temporal (leakage-free), XGBoost, Árboles de Decisión, K-Means Clustering, Regresión Logística Multinomial (Softmax) con Temperature Scaling, Modelos Poisson / Dixon-Coles, Simulación Monte Carlo, Calibración probabilística (Log Loss, Brier Score, ECE), Forecasting, Clasificación de Texto (NLP/IA), Pipelines ETL/ELT.
      </div>
      <div class="skill-block" style="margin-bottom:0;">
        <span class="skill-title">Data Storytelling, Motion Design, 3D Web &amp; Desarrollo Productivo:</span>
        Three.js / WebGL, Remotion (Video Programático), GSAP, Web Audio API / Diseño Sonoro (SFX), Identidad Visual &amp; Sistemas Tipográficos, FastAPI, Next.js / React / TypeScript, Tailwind CSS, Vercel, Render.
      </div>
    </div>

    <h2>Educación y Certificaciones</h2>

    <div class="box">
      <div class="edu-item">
        <strong>Diplomado en Ciencia de Datos</strong> — Universidad Nacional Autónoma de México (UNAM) · <em>Programa concluido</em>.
      </div>
      <div class="edu-item">
        <strong>Licenciatura en Matemáticas Aplicadas y Computación</strong> — UNAM, FES Acatlán · <em>Estudios cursados hasta 4.º semestre (2020–2022 · Transición a industria tiempo completo)</em>.
      </div>
      <div class="edu-item">
        <strong>Big Data y Spark: Ingeniería de Datos con Python y PySpark</strong> — Certificación especializada · <em>Completada</em>.
      </div>
      <div class="edu-item">
        <strong>Certified SAFe® 6 Scrum Master</strong> — Scaled Agile · <em>Certificación vigente</em>.
      </div>
      <div class="edu-item" style="margin-bottom:0;">
        <strong>IA Generativa en AWS</strong> — Amazon Web Services · <em>Certificación completada</em>.
      </div>
    </div>

    <h2>Idiomas y Disponibilidad</h2>
    <div class="box">
      <div class="edu-item"><strong>Español:</strong> Nativo</div>
      <div class="edu-item"><strong>Inglés:</strong> Comprensión escrita y lectura técnica intermedia-avanzada (documentación técnica, código, artículos científicos y comunicación escrita).</div>
      <div class="edu-item" style="margin-bottom:0;"><strong>Modalidad y Ubicación:</strong> Ciudad de México (CDMX) · Disponible para roles presenciales, híbridos o remotos en Ciencia de Datos, BI Analytics, ML Engineering y Data Storytelling.</div>
    </div>

    <h2>Portafolio Interactivo y Demostraciones Verificables en Vivo</h2>
    <div class="box">
      <div class="edu-item"><strong>Portafolio Principal:</strong> https://harold.draftanalytica.com — Manifold 3D K-Means (100M+ TPV/día), Trayectoria Verificable, Data Science Lab en Vivo (Softmax v4.1 Lite &lt;1 ms) y Showreel programático.</div>
      <div class="edu-item"><strong>Plataforma Analítica WC2026:</strong> https://wc2026.draftanalytica.com — Simulador Monte Carlo de 48 selecciones, Match Center, Rankings Elo y Whitepaper técnico.</div>
      <div class="edu-item" style="margin-bottom:0;"><strong>Código Fuente &amp; Perfil Profesional:</strong> https://github.com/Starkimen23 · https://www.linkedin.com/in/haroldcc/</div>
    </div>

    <div class="page-foot">
      <span>Harold Castro Chávez — Currículum Vitae</span>
      <span>Página 3 de 3</span>
    </div>
  </section>

</body>
</html>
"""


def find_browser() -> Path:
    for path in EDGE_CANDIDATES:
        if path.exists():
            return path
    raise FileNotFoundError("Could not find Edge or Chrome executable for headless PDF generation.")


def count_pdf_pages(pdf_path: Path) -> int:
    data = pdf_path.read_bytes()
    # Count /Type /Page objects (excluding /Pages)
    matches = re.findall(rb"/Type\s*/Page(?!s)\b", data)
    return len(matches)


def main() -> int:
    TEMP_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    TEMP_HTML.write_text(HTML_CONTENT, encoding="utf-8")

    browser = find_browser()
    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={OUT_PDF}",
        TEMP_HTML.as_uri(),
    ]
    subprocess.run(cmd, check=True)
    pages = count_pdf_pages(OUT_PDF)
    print(f"Generated {OUT_PDF} ({OUT_PDF.stat().st_size} bytes, {pages} pages)")
    if pages != 3:
        raise RuntimeError(f"Expected 3 pages in CV PDF, got {pages}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
