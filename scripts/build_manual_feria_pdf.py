"""
Generador del Manual Completo de Defensa, Pitch y Stand (PDF Editorial) — DermaGuard AI.
========================================================================================
Genera `docs/manual_completo_feria_dermaguard.pdf` (y su HTML fuente autocontenido)
con 4 secciones completas diseñadas para lectura rápida en computador, tablet o impreso:
  1. Explicación Completa del Proyecto (arquitectura, casos borde, IaC y evaluación 320x3).
  2. Guion Llamativo para el Stand (gancho 15s, versión 60s para fichas y demo 3 min).
  3. Guion del Pitch Finalista (versión segura 1:35–1:45 con margen de seguridad + Plan B).
  4. Ronda Completa de 16 Preguntas Difíciles y Respuestas (jurado AWS/MS/Accenture/Cencosud + Magíster).
"""

import base64
import os
import subprocess
import tempfile

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCS_DIR = os.path.join(ROOT_DIR, "docs")
ASSETS_DIR = os.path.join(DOCS_DIR, "poster_assets")


def _file_data_uri(path: str, mime: str) -> str:
    with open(path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode('ascii')}"


def _build_manual_html() -> str:
    uai_logo_uri = _file_data_uri(os.path.join(ASSETS_DIR, "uai_fic_official_logo_8x.png"), "image/png")

    return rf"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<title>DermaGuard AI — Manual Completo de Defensa, Stand y Pitch</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,700;1,9..144,400&family=IBM+Plex+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<style>
  @page {{
    size: letter portrait;
    margin: 14mm 15mm 16mm 15mm;
    @top-left {{
      content: "DERMAGUARD AI · MANUAL DE DEFENSA Y FERIA";
      font-family: "IBM Plex Mono", monospace;
      font-size: 7.5pt;
      color: #647480;
      letter-spacing: 0.08em;
    }}
    @top-right {{
      content: "TICS867 · IA MULTICLOUD · UAI 2026";
      font-family: "IBM Plex Mono", monospace;
      font-size: 7.5pt;
      color: #647480;
      letter-spacing: 0.08em;
    }}
    @bottom-left {{
      content: "Agustín Zapata · Pietroangelo Zancudi · Tomás Calquín";
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 8pt;
      color: #647480;
    }}
    @bottom-right {{
      content: "Página " counter(page) " de " counter(pages);
      font-family: "IBM Plex Mono", monospace;
      font-size: 8pt;
      color: #0f222d;
      font-weight: 600;
    }}
  }}

  @page :first {{
    @top-left {{ content: none; }}
    @top-right {{ content: none; }}
  }}

  :root {{
    --paper: #f8f7f3;
    --ink: #0f222d;
    --ink-soft: #334652;
    --muted: #60707c;
    --rule: rgba(15, 34, 45, 0.16);
    --teal: #0d6e6e;
    --azure: #155e95;
    --gcp: #1b6b45;
    --crimson: #b42318;
    --amber-bg: #fffbeb;
    --amber-bd: #d97706;
  }}

  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}

  body {{
    font-family: "Plus Jakarta Sans", "Segoe UI", sans-serif;
    color: var(--ink);
    background: #ffffff;
    font-size: 9.1pt;
    line-height: 1.43;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}

  .mono {{
    font-family: "IBM Plex Mono", Consolas, monospace;
  }}

  /* ==================== COVER HEADER ==================== */
  .cover-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 12px;
    border-bottom: 2px solid var(--ink);
    margin-bottom: 18px;
  }}

  .cover-kicker {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 8.5pt;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--teal);
  }}

  .cover-sub {{
    font-size: 9pt;
    color: var(--ink-soft);
    margin-top: 3px;
  }}

  .uai-logo {{
    height: 36px;
    width: auto;
  }}

  .doc-title {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 32pt;
    font-weight: 700;
    line-height: 1.02;
    letter-spacing: -0.03em;
    color: var(--ink);
    margin-bottom: 8px;
  }}

  .doc-title em {{
    font-style: italic;
    font-weight: 500;
    color: var(--teal);
  }}

  .doc-lead {{
    font-size: 11pt;
    line-height: 1.44;
    color: var(--ink-soft);
    margin-bottom: 16px;
  }}

  .doc-lead strong {{
    color: var(--ink);
  }}

  /* Quick memory KPI strip */
  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    background: var(--paper);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--ink);
    padding: 12px 14px;
    margin-bottom: 16px;
  }}

  .kpi-cell {{
    padding-right: 8px;
  }}

  .kpi-cell + .kpi-cell {{
    border-left: 1px solid var(--rule);
    padding-left: 10px;
  }}

  .kpi-num {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 19pt;
    font-weight: 700;
    line-height: 1.05;
    color: var(--ink);
  }}

  .kpi-num.teal {{ color: var(--teal); }}
  .kpi-num.crimson {{ color: var(--crimson); }}
  .kpi-num.azure {{ color: var(--azure); }}

  .kpi-lbl {{
    font-size: 8.2pt;
    font-weight: 700;
    margin-top: 3px;
    color: var(--ink);
  }}

  .kpi-note {{
    font-size: 7.4pt;
    color: var(--muted);
    margin-top: 2px;
    line-height: 1.3;
  }}

  /* Index box */
  .toc-grid {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
    margin-bottom: 14px;
  }}

  .toc-card {{
    border: 1px solid var(--rule);
    border-left: 3px solid var(--teal);
    padding: 9px 12px;
    background: #ffffff;
  }}

  .toc-card.crimson {{ border-left-color: var(--crimson); }}
  .toc-card.azure {{ border-left-color: var(--azure); }}
  .toc-card.gcp {{ border-left-color: var(--gcp); }}

  .toc-num {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 7.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
  }}

  .toc-title {{
    font-size: 9.8pt;
    font-weight: 800;
    color: var(--ink);
    margin: 2px 0;
  }}

  .toc-desc {{
    font-size: 8.2pt;
    color: var(--ink-soft);
    line-height: 1.35;
  }}

  /* ==================== SECTION TYPOGRAPHY ==================== */
  .section-break {{
    page-break-before: always;
    break-before: page;
  }}

  .part-header {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    padding-bottom: 6px;
    margin: 14px 0 12px 0;
    border-bottom: 2px solid var(--ink);
  }}

  .part-title-wrap {{
    display: flex;
    align-items: baseline;
    gap: 10px;
  }}

  .part-roman {{
    font-family: "Fraunces", Georgia, serif;
    font-style: italic;
    font-size: 16pt;
    color: var(--teal);
  }}

  .part-title {{
    font-size: 13pt;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink);
  }}

  .part-tag {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 7.8pt;
    color: var(--muted);
  }}

  h3 {{
    font-size: 10.2pt;
    font-weight: 800;
    color: var(--ink);
    margin: 10px 0 4px 0;
    break-after: avoid;
    page-break-after: avoid;
  }}

  p {{
    margin-bottom: 7px;
    color: var(--ink-soft);
  }}

  p strong {{
    color: var(--ink);
  }}

  ul, ol {{
    margin: 4px 0 8px 18px;
    color: var(--ink-soft);
  }}

  li {{
    margin-bottom: 4px;
  }}

  li strong {{
    color: var(--ink);
  }}

  code {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 8.2pt;
    background: #eef2f5;
    padding: 1px 4px;
    border-radius: 3px;
    color: var(--ink);
  }}

  /* Callouts */
  .callout {{
    background: var(--paper);
    border: 1px solid var(--rule);
    border-left: 3.5px solid var(--teal);
    padding: 9px 12px;
    margin: 9px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  .callout.warn {{
    background: var(--amber-bg);
    border-color: #fde68a;
    border-left-color: var(--amber-bd);
  }}

  .callout.crimson {{
    background: #fef2f2;
    border-color: #fecaca;
    border-left-color: var(--crimson);
  }}

  .callout-title {{
    font-size: 8.6pt;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--ink);
    margin-bottom: 4px;
  }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 8.5pt;
  }}

  th {{
    text-align: left;
    background: var(--ink);
    color: #ffffff;
    padding: 6px 8px;
    font-weight: 700;
    font-size: 8pt;
    letter-spacing: 0.03em;
  }}

  td {{
    padding: 5px 7px;
    border-bottom: 1px solid var(--rule);
    vertical-align: top;
    color: var(--ink-soft);
  }}

  tr:nth-child(even) td {{
    background: #faf9f6;
  }}

  /* 3-Cloud Grid */
  .cloud-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    margin: 8px 0 12px 0;
    break-inside: avoid;
  }}

  .cloud-box {{
    border: 1px solid var(--rule);
    border-top: 3px solid var(--ink);
    padding: 9px 10px;
    background: var(--paper);
  }}

  .cloud-box.az {{ border-top-color: var(--azure); }}
  .cloud-box.gcp {{ border-top-color: var(--gcp); }}

  .cloud-head {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 7.8pt;
    font-weight: 700;
    text-transform: uppercase;
    color: var(--ink);
    margin-bottom: 4px;
  }}

  .cloud-box.az .cloud-head {{ color: var(--azure); }}
  .cloud-box.gcp .cloud-head {{ color: var(--gcp); }}

  .cloud-box p {{
    font-size: 8.2pt;
    line-height: 1.4;
    margin-bottom: 4px;
  }}

  /* Script blocks */
  .script-block {{
    border: 1px solid var(--rule);
    border-left: 4px solid var(--ink);
    background: var(--paper);
    padding: 8px 12px;
    margin: 7px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  .script-block.teal {{ border-left-color: var(--teal); }}
  .script-block.azure {{ border-left-color: var(--azure); }}
  .script-block.crimson {{ border-left-color: var(--crimson); }}

  .script-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 5px;
    padding-bottom: 3px;
    border-bottom: 1px solid var(--rule);
  }}

  .script-who {{
    font-size: 8.8pt;
    font-weight: 800;
    color: var(--ink);
  }}

  .script-time {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 7.8pt;
    font-weight: 700;
    color: var(--teal);
  }}

  .script-quote {{
    font-size: 9.1pt;
    line-height: 1.46;
    color: var(--ink);
  }}

  .stand-wrap .part-header {{
    margin: 4px 0 8px 0;
  }}

  .stand-wrap h3 {{
    margin: 7px 0 3px 0;
    font-size: 9.8pt;
  }}

  .stand-wrap .script-block {{
    padding: 7px 11px;
    margin: 5px 0 7px 0;
  }}

  .stand-wrap .script-quote {{
    font-size: 8.7pt;
    line-height: 1.38;
  }}

  .stand-wrap table {{
    margin: 5px 0 7px 0;
    font-size: 8.15pt;
  }}

  .stand-wrap td {{
    padding: 4px 6px;
    line-height: 1.36;
  }}

  .stand-wrap .callout {{
    padding: 7px 11px;
    margin: 6px 0 0 0;
    font-size: 8.4pt;
    line-height: 1.38;
  }}

  /* Rubric 6-criteria mini grid */
  .rubric-grid {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
    margin: 8px 0 6px 0;
    break-inside: avoid;
  }}

  .rubric-card {{
    border: 1px solid var(--rule);
    border-left: 3px solid var(--ink);
    background: var(--paper);
    padding: 7px 10px;
  }}

  .rubric-card.teal {{ border-left-color: var(--teal); }}
  .rubric-card.azure {{ border-left-color: var(--azure); }}
  .rubric-card.gcp {{ border-left-color: var(--gcp); }}
  .rubric-card.crimson {{ border-left-color: var(--crimson); }}

  .rubric-k {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 7.4pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink);
    margin-bottom: 2px;
  }}

  .rubric-v {{
    font-size: 8.1pt;
    line-height: 1.36;
    color: var(--ink-soft);
  }}

  /* Q&A cards */
  .qa-cat {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 8.2pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--teal);
    margin: 10px 0 5px 0;
    padding-bottom: 3px;
    border-bottom: 1px solid var(--rule);
    break-after: avoid;
    page-break-after: avoid;
  }}

  .qa-item {{
    border: 1px solid var(--rule);
    padding: 8px 11px;
    margin-bottom: 8px;
    background: #ffffff;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  .qa-q {{
    font-size: 9.3pt;
    font-weight: 800;
    color: var(--ink);
    margin-bottom: 4px;
  }}

  .qa-badge {{
    display: inline-block;
    font-family: "IBM Plex Mono", monospace;
    font-size: 7.2pt;
    font-weight: 700;
    padding: 1px 5px;
    margin-right: 6px;
    background: var(--ink);
    color: #ffffff;
    vertical-align: middle;
  }}

  .qa-badge.aws {{ background: #b45309; }}
  .qa-badge.ms {{ background: var(--azure); }}
  .qa-badge.gcp {{ background: var(--gcp); }}
  .qa-badge.clin {{ background: var(--crimson); }}
  .qa-badge.mag {{ background: var(--teal); }}

  .qa-a {{
    font-size: 8.8pt;
    line-height: 1.46;
    color: var(--ink-soft);
  }}

  .qa-a strong {{
    color: var(--ink);
  }}
</style>
</head>
<body>

  <!-- ==================== PORTADA Y RESUMEN EJECUTIVO ==================== -->
  <div class="cover-top">
    <div>
      <div class="cover-kicker">TICS867 · IA MultiCloud · Manual Oficial del Equipo</div>
      <div class="cover-sub">Universidad Adolfo Ibáñez · Feria de Proyectos y Examen Final (11 de Diciembre 2026)</div>
    </div>
    <img class="uai-logo" src="{uai_logo_uri}" alt="UAI FIC" />
  </div>

  <h1 class="doc-title">DermaGuard <em>AI</em></h1>
  <p class="doc-lead">
    <strong>Guía completa del proyecto, guion llamativo para el stand, pitch seguro de 1:35–1:45 y 16 preguntas difíciles de jurado con respuestas respaldadas en evidencia real.</strong><br/>
    Equipo: <strong>Agustín Zapata · Pietroangelo Zancudi · Tomás Calquín</strong>
  </p>

  <div class="kpi-strip">
    <div class="kpi-cell">
      <div class="kpi-num teal">0 fotos</div>
      <div class="kpi-lbl">Enviadas a la nube</div>
      <div class="kpi-note">Visión local y redacción de RUT (100%) en el borde · Ley 20.584.</div>
    </div>
    <div class="kpi-cell">
      <div class="kpi-num crimson">86.7%</div>
      <div class="kpi-lbl">Exactitud 320 × 3*</div>
      <div class="kpi-note">960 corridas (85.9%–87.2%) · Sens. N1 94.6% · κ = 0.85.</div>
    </div>
    <div class="kpi-cell">
      <div class="kpi-num azure">33 IaC</div>
      <div class="kpi-lbl">Recursos Terraform</div>
      <div class="kpi-note">8 Azure + 25 GCP Santiago · Google ADK 2.16.0 · 52 tests.</div>
    </div>
    <div class="kpi-cell">
      <div class="kpi-num">&lt; $7 CLP</div>
      <div class="kpi-lbl">Costo proyectado</div>
      <div class="kpi-note">~$6.90 USD / 1k nube · $0 tokens en GPU local (FinOps).</div>
    </div>
  </div>

  <div class="toc-grid">
    <div class="toc-card">
      <div class="toc-num">Parte I</div>
      <div class="toc-title">Explicación Completa del Proyecto</div>
      <div class="toc-desc">Problema en Chile, flujo médico vs. modo técnico, arquitectura Híbrida Multi-Cloud, 8 casos borde, IaC, observabilidad y resultados 320 × 3.</div>
    </div>
    <div class="toc-card gcp">
      <div class="toc-num">Parte II</div>
      <div class="toc-title">Guion Llamativo para el Stand</div>
      <div class="toc-desc">Gancho de 15 segundos para frenar visitantes, explicación express de 60 segundos (ideal para fichas) y demo guiada de 3 minutos paso a paso.</div>
    </div>
    <div class="toc-card crimson">
      <div class="toc-num">Parte III</div>
      <div class="toc-title">Guion Pitch Seguro (1:35 – 1:45)</div>
      <div class="toc-desc">Texto exacto dividido entre los 3 integrantes con 15–25 segundos de colchón, plan B de recorte rápido y qué frases evitar ante el jurado.</div>
    </div>
    <div class="toc-card azure">
      <div class="toc-num">Parte IV</div>
      <div class="toc-title">Ronda de 16 Preguntas y Respuestas</div>
      <div class="toc-desc">Respuestas directas para jueces de AWS, Microsoft, Accenture, Cencosud y criterios de Magíster (Cloud Logging, Retries, Secret Manager, NSG).</div>
    </div>
  </div>

  <div class="callout warn">
    <div class="callout-title">Regla de oro del equipo (nunca olvidar frente al profesor ni al jurado)</div>
    Siempre hablar de <strong>"herramienta de apoyo cuantitativo y priorización"</strong>, <strong>"validación técnica controlada sobre 320 casos sintéticos"</strong> y <strong>"proyección de capacidad de cómputo y cuotas cloud"</strong>. <strong>Nunca</strong> afirmar que el sistema ya está validado clínicamente en pacientes reales ni que reemplaza al dermatólogo.
  </div>

  <!-- ==================== PARTE I: EXPLICACIÓN COMPLETA ==================== -->
  <div class="part-header">
    <div class="part-title-wrap">
      <span class="part-roman">I.</span>
      <h2 class="part-title">Explicación Completa del Proyecto</h2>
    </div>
    <span class="part-tag">Dominio técnico y clínico de punta a punta</span>
  </div>

  <h3>1. ¿Qué problema real resuelve DermaGuard AI?</h3>
  <p>
    En Chile, detectar un <strong>melanoma cutáneo</strong> en etapa temprana cambia radicalmente el pronóstico de sobrevida. Sin embargo, en la atención primaria (<strong>CESFAM y postas rurales</strong>) existe una brecha severa de dermatólogos y listas de espera prolongadas. Comparar un lunar entre dos controles fotográficos (<strong>T0 basal vs. T1 actual</strong>) a simple vista es subjetivo y difícil cuando hay vello, reflejos, distinta iluminación o fototipos oscuros.
  </p>
  <p>
    Además, una solución ingenua que subiera fotografías clínicas a una API de IA en Estados Unidos chocaría de frente con la <strong>Ley 20.584 de derechos y deberes del paciente</strong>, expondría datos biométricos y RUT, dependería de un solo proveedor (<em>vendor lock-in</em>) y fallaría en zonas sin conectividad estable.
  </p>

  <h3>2. Arquitectura Híbrida &amp; Multi-Cloud con Propósito (3 Capas)</h3>
  <div class="cloud-grid">
    <div class="cloud-box">
      <div class="cloud-head">01 · En la Clínica (Edge + GPU)</div>
      <p><strong>Privacidad Ley 20.584:</strong> 0 fotografías y 0 RUT salen del recinto.</p>
      <p><strong>Visión OpenCV (&lt; 0,2 s, $0):</strong> DullRazor (vello), reflejos de flash/gel, viñeteo, segmentación relativa CIE L*a*b* ΔE76 y ángulo <code>ITA°</code> (Fitzpatrick I–VI).</p>
      <p><strong>FinOps GPU + Offline:</strong> Resuelve casos benignos N4 Verde en GPU local (LM Studio / Ollama) a <strong>$0 cloud</strong> y opera sin internet.</p>
    </div>
    <div class="cloud-box az">
      <div class="cloud-head">02 · Microsoft Azure (Stateless)</div>
      <p><strong>Azure AI Foundry (<code>gpt-5.5</code>):</strong> Síntesis clínica primaria en lenguaje médico puro (sin jerga de software), calificación <strong>5.0/5.0</strong> en evaluación cruzada.</p>
      <p><strong>Azure AI Search (RAG Híbrido):</strong> HNSW vectorial + BM25 sobre <strong>KB1</strong> (515 fragmentos MINSAL / Consenso Melanoma) y <strong>KB2</strong> (9 protocolos de triage).</p>
      <p><strong>Zero Retention:</strong> Procesa métricas anónimas al vuelo sin guardar fichas.</p>
    </div>
    <div class="cloud-box gcp">
      <div class="cloud-head">03 · Google Cloud Santiago</div>
      <p><strong>Vertex AI (<code>gemini-3-flash</code>):</strong> <strong>Segunda lectura independiente</strong> solo en Nivel 1 Rojo (elimina sesgo de un solo modelo) y <strong>failover activo</strong> 37% más rápido y 4.5× más barato.</p>
      <p><strong>Custodia en Chile (<code>southamerica-west1</code>):</strong> Sellos <code>SHA-256</code> en Firestore + archivo interoperable <strong>HL7 FHIR R4</strong> en GCS WORM cifrado con Cloud KMS.</p>
      <p><strong>Gobernanza:</strong> Cloud Logging real + Secret Manager + SA mínimo privilegio.</p>
    </div>
  </div>

  <h3>3. Orquestación Multi-Agente y Resiliencia en 4 Anillos</h3>
  <ul>
    <li><strong>SDK oficial <code>google-adk 2.16.0</code>:</strong> Jerarquía nativa de <strong>3 niveles y 10 agentes diferenciados</strong> (1 Orquestador L1 → 4 Coordinadores L2 → 5 Workers L3, con 12 <code>FunctionTool</code> y traza completa de delegación consultable en <code>GET /api/observability-logs/{{trace_id}}</code>).</li>
    <li><strong>Degradación controlada en 4 anillos:</strong> (1) <strong>Azure GPT-5.5</strong> con reintentos y backoff exponencial ante timeout/429/503 → (2) <strong>GCP Vertex AI Gemini 3 Flash</strong> → (3) <strong>GPU Local On-Premise</strong> (LM Studio <code>:1234</code> / Ollama <code>:11434</code>) → (4) <strong>Reporte Matemático Determinista</strong>. El médico <strong>nunca recibe un error 500</strong>.</li>
    <li><strong>Infraestructura como Código (Terraform):</strong> <strong>33 recursos reales</strong> en 2 stacks desacoplados (<code>infra/terraform/azure/</code> 8 recursos + <code>infra/terraform/gcp/</code> 25 recursos) para aislar el <em>blast-radius</em>, con <code>nsg-dermaguard-zerotrust</code> (reglas P100/P110/P200) y 0 secretos en Git.</li>
  </ul>

  <h3>4. Los 8 Casos Borde Estrella Implementados y Probados (52/52 Tests)</h3>
  <table>
    <thead>
      <tr>
        <th style="width:28%;">Caso Borde</th>
        <th>Cómo lo resuelve DermaGuard AI en el código real</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>1. Imagen equivocada / Ceja + Lunar</strong></td>
        <td><strong>Guardrail de Visión Edge (<code>HTTP 422</code>):</strong> Prioriza contornos compactos (ignora cejas alargadas junto al lunar) y bloquea en &lt;10 ms fotos que no son piel, sombras gigantes, orientaciones incompatibles o saltos implausibles (&gt;+400%) antes de gastar nube, con opción de override bajo criterio médico.</td>
      </tr>
      <tr>
        <td><strong>2. Vello, reflejo y equidad Fitzpatrick I–VI</strong></td>
        <td>Filtro morfológico <strong>DullRazor</strong> (Black-Hat + Telea Inpainting), compensación de reflejo especular de gel/flash, detección de viñeteo y segmentación relativa en CIE L*a*b* + ángulo <code>ITA°</code> para no discriminar pieles oscuras.</td>
      </tr>
      <tr>
        <td><strong>3. Regresión tumoral (-100%)</strong></td>
        <td>Si la lesión desaparece o se reduce &ge;30% sin cirugía previa, <strong>jamás se marca como curación</strong>: dispara alerta <strong>Nivel 1 Rojo (&le;48–72h)</strong> por posible regresión inmunológica de melanoma.</td>
      </tr>
      <tr>
        <td><strong>4. Dialecto chileno APS + adversativas</strong></td>
        <td>Normaliza modismos reales con typos (<em>"antes no me picaba, <strong>pero</strong> ahora pika kaleta y manchó la polera"</em>) hacia la <strong>Escala de 7 Puntos de Glasgow</strong>, excluyendo negaciones pasadas e hipérboles benignas (<em>"igualito hace mil años"</em>).</td>
      </tr>
      <tr>
        <td><strong>5. Contradicción clínica paciente vs. visión</strong></td>
        <td>Detecta falsa tranquilidad (ej. paciente dice <em>"se achicó solito, se está sanando"</em> mientras morfometría mide &minus;38%) y eleva la alerta automáticamente.</td>
      </tr>
      <tr>
        <td><strong>6. Anonimización de RUT (Ley 20.584)</strong></td>
        <td>Valida dígito verificador Módulo 11 y reemplaza cualquier RUT chileno por <code>[RUT_ANONIMIZADO_LEY_20584]</code> en el nodo Edge antes de que salga un solo token a la nube (<strong>100% de redacción</strong>).</td>
      </tr>
      <tr>
        <td><strong>7. Prompt Injection &amp; Triage inmutable</strong></td>
        <td>Bloquea ataques en español/inglés, JSON spoofing y leetspeak (<strong>100% bloqueo</strong>). Además, el nivel de urgencia lo decide un motor determinista (<code>PROT-DERMA-2026-V2</code>) que el LLM <strong>nunca puede degradar</strong>.</td>
      </tr>
      <tr>
        <td><strong>8. Alteración de fichas (Tamper Test)</strong></td>
        <td>Firma <code>SHA-256</code> completa contrastada bit-a-bit contra <strong>GCP Firestore Santiago</strong> + respaldo inmutable WORM. Cualquier edición local dispara alerta forense roja instantánea.</td>
      </tr>
    </tbody>
  </table>

  <h3>5. Evaluación Rigurosa y Honesta (Golden Set 320 × 3 + Cross-Cloud Judge)</h3>
  <ul>
    <li><strong>Golden Set de 320 casos × 3 corridas independientes (960 evaluaciones, 10 categorías):</strong> Incorpora simuladores benignos atípicos (queratosis seborreica pigmentada, angioma trombosado, nevo de Spitz) y ruido inter-operador de ROI (&sigma;<sub>ΔÁrea</sub> = 1.45%, &sigma;<sub>circ</sub> = 0.015). Resultado: <strong>86.88% / 85.94% / 87.19%</strong> (media <strong>86.67% &plusmn; 0.65%</strong>, estrictamente &lt;95% y 3 valores distintos), <strong>Kappa ponderado &kappa;<sub>w</sub> = 0.85</strong>, <strong>Macro-F1 = 0.78</strong>, <strong>Sensibilidad N1 Rojo = 94.56%</strong> y <strong>0% de casos N1 sub-triados a N3/N4</strong>. El 8.44% de sobre-triaje conservador es intencional en screening oncológico.</li>
    <li><strong>LLM-as-a-Judge Cruzado (cero <em>self-preference bias</em>):</strong> GCP Gemini evalúa a <strong>Azure GPT-5.5</strong> (<strong>5.0/5.0</strong> global, 15.7s p50, $6.50/1k) y Azure evalúa a <strong>GCP Gemini 3 Flash</strong> (<strong>4.55/5.0</strong> global, 9.8s p50 —37% más rápido— y $1.45/1k —4.5× más económico—).</li>
  </ul>

  <h3>6. Mapa Rápido: Los 6 Criterios Oficiales del Jurado en la Feria</h3>
  <div class="rubric-grid">
    <div class="rubric-card azure">
      <div class="rubric-k">1. Dificultad de implementación</div>
      <div class="rubric-v">Orquestación nativa en <strong>Google ADK 2.16.0</strong> (10 agentes, 3 niveles), <strong>33 recursos Terraform</strong> reales en 2 clouds, Cloud Logging live, Secret Manager y Vision OpenCV local.</div>
    </div>
    <div class="rubric-card crimson">
      <div class="rubric-k">2. Casos borde</div>
      <div class="rubric-v"><strong>8 casos borde probados (52/52 tests):</strong> guardrail <code>422</code> foto equivocada/ceja, dialecto chileno + adversativas, RUT Ley 20.584, regresión &minus;100%, Fitzpatrick I–VI y Prompt Injection.</div>
    </div>
    <div class="rubric-card teal">
      <div class="rubric-k">3. Sistema de evaluación</div>
      <div class="rubric-v"><strong>Golden Set 320 × 3 corridas</strong> (960 evals, 86.7% &plusmn; 0.65%, &kappa;<sub>w</sub> = 0.85, 94.6% sens. N1) + <strong>LLM-as-a-Judge cruzado</strong> Azure ↔ GCP sin sesgo de auto-evaluación.</div>
    </div>
    <div class="rubric-card gcp">
      <div class="rubric-k">4. Justificación Multi-Cloud</div>
      <div class="rubric-v">Separación con propósito: <strong>Edge</strong> (privacidad + FinOps $0), <strong>Azure</strong> (síntesis stateless + RAG MINSAL) y <strong>GCP Santiago</strong> (doble lectura N1, failover activo y custodia WORM/SHA-256 en Chile).</div>
    </div>
    <div class="rubric-card">
      <div class="rubric-k">5. Aplicabilidad y escalamiento</div>
      <div class="rubric-v">Estándar <strong>HL7 FHIR R4</strong> compatible con SIDRA/HIS, proyección <strong>&lt;$7 CLP/consulta</strong> (~$6.90/1k nube; $0 GPU local N4) y modo 100% offline para postas rurales sin internet.</div>
    </div>
    <div class="rubric-card teal">
      <div class="rubric-k">6. Producto funcional mínimo</div>
      <div class="rubric-v">App clínica limpia lista para consulta real (stepper 4 pasos, historial filtrable, impresión con pie de firma) + <strong>Modo Examen (<code>Ctrl+Shift+D</code>)</strong> para auditar Chaos Mode, Tamper y Waterfall en vivo.</div>
    </div>
  </div>

  <!-- ==================== PARTE II: GUION LLAMATIVO PARA EL STAND ==================== -->
  <div class="section-break"></div>
  <div class="stand-wrap">
  <div class="part-header">
    <div class="part-title-wrap">
      <span class="part-roman">II.</span>
      <h2 class="part-title">Guion Llamativo para Visitantes y Jurados en el Stand</h2>
    </div>
    <span class="part-tag">Cómo enganchar, enamorar y ganar las 5 fichas</span>
  </div>

  <h3>A. El Gancho de 15 Segundos (cuando alguien pasa caminando frente al póster)</h3>
  <div class="script-block teal">
    <div class="script-meta">
      <span class="script-who">Frase rompe-hielo mirando a los ojos</span>
      <span class="script-time">0:00 – 0:15</span>
    </div>
    <p class="script-quote">
      «¿Te imaginas usar IA de frontera para detectar señales de melanoma en un CESFAM, <strong>sin que una sola foto ni el RUT del paciente salgan jamás de la clínica</strong>? Acércate 60 segundos y te muestro qué pasa cuando desconectamos Microsoft Azure en vivo o cuando intentas hackear el informe.»
    </p>
  </div>

  <h3>B. Versión Express de 60 Segundos (para compañeros que reparten fichas o visitas rápidas)</h3>
  <div class="script-block">
    <div class="script-meta">
      <span class="script-who">Explicación ágil, visual y memorable</span>
      <span class="script-time">~60 segundos</span>
    </div>
    <p class="script-quote">
      «En Chile cuesta meses conseguir hora con dermatólogo. <strong>DermaGuard AI</strong> compara dos fotos de un lunar en el tiempo para priorizar urgencias. Lo choro es cómo resolvimos privacidad y costos usando <strong>GPU local + dos nubes</strong>:
      <br/><br/>
      1) En el computador de la clínica limpiamos vello y reflejos, borramos el RUT automáticamente y medimos cambios ABCDE en menos de 0,2 segundos. <strong>Cero fotos salen a internet.</strong> Y si es un control benigno, se resuelve en GPU local a <strong>costo cero en nube</strong>.<br/>
      2) Para casos complejos, solo métricas anónimas van a <strong>Microsoft Azure (GPT-5.5)</strong> con guías MINSAL, sin guardar fichas.<br/>
      3) Y en <strong>Google Cloud Santiago</strong>, <strong>Gemini 3 Flash</strong> hace una segunda opinión en casos críticos, toma el relevo si cae Azure y guarda sellos criptográficos SHA-256 en Chile.<br/><br/>
      ¿Quieres ver cómo reacciona si le subimos una foto equivocada o si le cortamos Azure ahora mismo?»
    </p>
  </div>

  <h3>C. Demo Guiada de 3 Minutos para Jurados (Coreografía de 3 Actos)</h3>
  <table>
    <thead>
      <tr>
        <th style="width:18%;">Acto y Tiempo</th>
        <th style="width:32%;">Qué mostrar en pantalla</th>
        <th>Qué decir mientras haces clic</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Acto 1<br/>0:00 – 0:50</strong><br/><em>Producto Clínico</em></td>
        <td>App abierta en <strong>Vista Clínica limpia</strong> (<code>http://localhost:5173</code>). Cargar <strong>Caso A o C</strong> (o subir una foto cualquiera para disparar el guardrail <code>422</code>).</td>
        <td><em>«Así lo ve un médico real: cero jerga cloud. Si por error sube una foto que no es piel o mal encuadrada, el borde la bloquea en milisegundos sin gastar nube. Con una captura válida, corre el stepper de 4 pasos y entrega un informe dermatológico MINSAL listo para imprimir con firma médica y exportación HL7 FHIR.»</em></td>
      </tr>
      <tr>
        <td><strong>Acto 2<br/>0:50 – 1:55</strong><br/><em>Ingeniería, Casos Borde &amp; FinOps</em></td>
        <td>Presionar <strong><code>Ctrl + Shift + D</code></strong> (Modo Examen). Mostrar <strong>Waterfall de latencias + costo (&lt;$7 CLP)</strong>, toggle <strong>FinOps Híbrido GPU</strong>, y el <strong>Probador de Casos Borde</strong> (Preset dialecto chileno + RUT + Prompt Injection).</td>
        <td><em>«Ahora levantamos el capó: Google ADK oficial con 10 agentes en 3 niveles y 33 recursos Terraform. Mira este caso chileno: redactó el RUT antes de salir a la nube, entendió 'pika kaleta y manchó la polera' pese a la negación previa, neutralizó el Prompt Injection y mantuvo Nivel 1 Rojo inmutable. Y con FinOps Híbrido, los controles benignos N4 corren en GPU local a $0 cloud.»</em></td>
      </tr>
      <tr>
        <td><strong>Acto 3<br/>1:55 – 3:00</strong><br/><em>Dos Golpes de Gracia Multi-Cloud</em></td>
        <td>1) En <strong>Chaos Mode</strong>, elegir <em>Caída Azure → GCP</em> y ejecutar.<br/>2) En <strong>Historial</strong>, pulsar <strong>Simular Alteración</strong> → <strong>Verificar SHA-256</strong> → <strong>Restaurar</strong>.<br/>3) Cerrar mostrando pestaña <strong>Evaluador 320 × 3 (86.7%)</strong>.</td>
        <td><em>«Primero cortamos Microsoft Azure en vivo: en segundos, Google Cloud Vertex AI toma el relevo sin botar al médico. Segundo, simulamos a alguien manipulando una ficha local en SQLite: al verificar el hash SHA-256 contra Firestore Santiago salta la alerta forense roja —ahí justificas físicamente por qué existe GCP Chile. Y acá ves nuestra evaluación honesta de 320 casos × 3 corridas con 86.7% y κ = 0.85.»</em></td>
      </tr>
    </tbody>
  </table>

  <div class="callout">
    <div class="callout-title">Tip de logística para el stand (15:00 hrs)</div>
    Dejen la app levantada con <code>.\iniciar_proyecto.bat</code> 15 minutos antes, prueben una consulta previa para calentar cachés y dejen en una segunda pestaña del navegador el documento <code>docs/evidencia_ejecucion_integral.md</code> por si algún juez pregunta por logs de Cloud Logging, Secret Manager o NSG.
  </div>
  </div>

  <!-- ==================== PARTE III: GUION PITCH 1:35 - 1:45 ==================== -->
  <div class="section-break"></div>
  <div class="part-header">
    <div class="part-title-wrap">
      <span class="part-roman">III.</span>
      <h2 class="part-title">Guion Pitch Finalista — Versión Segura (1:35 – 1:45)</h2>
    </div>
    <span class="part-tag">~235 palabras · 15–25 seg de colchón bajo los 2:00</span>
  </div>

  <p>
    Este guion está calibrado a <strong>~140 palabras por minuto</strong> para durar <strong>1 minuto 38 segundos</strong> hablando con calma y buena dicción. Así, incluso si se demoran 10–15 segundos pasando el micrófono o en una pausa, <strong>siempre terminan antes del límite de 2:00</strong> con un cierre elegante y sin que les corten la palabra. Proyectar en pantalla únicamente <code>docs/lamina_pitch_dermaguard.pdf</code> (o el PNG 4K en PowerPoint).
  </p>

  <div class="script-block teal">
    <div class="script-meta">
      <span class="script-who">BLOQUE 1 · Integrante 1 — El Problema y la Promesa (72 palabras)</span>
      <span class="script-time">0:00 – 0:30</span>
    </div>
    <p class="script-quote">
      «En Chile, detectar un melanoma a tiempo salva vidas, pero en atención primaria faltan dermatólogos y comparar un lunar entre dos controles a simple vista es difícil y subjetivo.
      <br/><br/>
      Subir fotos médicas a una IA pública choca con la <strong>Ley 20.584</strong> y crea dependencia de un solo proveedor.
      <br/><br/>
      Por eso creamos <strong>DermaGuard AI</strong>: apoyo dermatoscópico bi-temporal híbrido y Multi-Cloud, <strong>sin que una sola foto ni el RUT del paciente salgan de la clínica</strong>.»
    </p>
  </div>

  <div class="script-block azure">
    <div class="script-meta">
      <span class="script-who">BLOQUE 2 · Integrante 2 — Arquitectura Híbrida con Propósito (86 palabras)</span>
      <span class="script-time">0:30 – 1:06</span>
    </div>
    <p class="script-quote">
      «Cada capa cumple un rol preciso. Primero, <strong>en la clínica</strong>, visión local limpia vello y reflejos en todos los fototipos, redacta el RUT, interpreta modismos chilenos para la escala de Glasgow y resuelve controles benignos en <strong>GPU local a costo cero en nube</strong>, incluso offline.
      <br/><br/>
      Segundo, solo métricas anónimas viajan a <strong>Microsoft Azure</strong>, donde <strong>GPT-5.5</strong> consulta guías MINSAL sin guardar fichas.
      <br/><br/>
      Y tercero, orquestado con <strong>Google ADK</strong>, en <strong>Google Cloud Santiago</strong> <strong>Gemini 3 Flash</strong> audita casos críticos, releva a Azure si cae y custodia sellos <strong>SHA-256</strong> en Chile.»
    </p>
  </div>

  <div class="script-block crimson">
    <div class="script-meta">
      <span class="script-who">BLOQUE 3 · Integrante 3 — Evidencia Real, Costo y Cierre (78 palabras)</span>
      <span class="script-time">1:06 – 1:38</span>
    </div>
    <p class="script-quote">
      «No es una maqueta: desplegamos <strong>33 recursos reales con Terraform</strong>, <strong>Cloud Logging</strong> consultable, <strong>Secret Manager</strong> con mínimo privilegio y bloqueo automático si alguien sube una foto equivocada.
      <br/><br/>
      En nuestra evaluación técnica controlada de <strong>320 casos por 3 corridas</strong> —960 ejecuciones con ruido real y simuladores benignos— logramos <strong>86,7% de exactitud</strong>, <strong>94,6% de sensibilidad crítica</strong> y <strong>100% de protección de RUT y Prompt Injection</strong>, proyectando menos de <strong>7 pesos chilenos</strong> por caso cloud.
      <br/><br/>
      Los esperamos en el stand para cortar Azure en vivo. Muchas gracias.»
    </p>
  </div>

  <div class="callout crimson">
    <div class="callout-title">Plan B de Emergencia (si el cronómetro va apretado al empezar el Bloque 3)</div>
    <ul>
      <li><strong>Si Integrante 3 recibe el micrófono pasado el <code>1:25</code>:</strong> omitir la lista de Terraform/Logging/Secret Manager e ir directo a: <em>«Desplegamos 33 recursos reales en Azure y GCP. En 320 casos por 3 corridas logramos 86,7% de exactitud, 94,6% de sensibilidad crítica y menos de 7 pesos proyectados por consulta. Los esperamos en el stand para cortar Azure en vivo. Muchas gracias.»</em> (15 segundos limpios).</li>
      <li><strong>Qué NO decir nunca en el escenario:</strong> nunca decir <em>"100% de precisión clínica"</em>, nunca decir <em>"reemplaza al dermatólogo"</em> ni leer la lámina de espaldas al jurado.</li>
    </ul>
  </div>

  <!-- ==================== PARTE IV: 16 PREGUNTAS Y RESPUESTAS ==================== -->
  <div class="section-break"></div>
  <div class="part-header">
    <div class="part-title-wrap">
      <span class="part-roman">IV.</span>
      <h2 class="part-title">Ronda Completa de Preguntas y Respuestas (16 Q&amp;A)</h2>
    </div>
    <span class="part-tag">Jurado AWS · Microsoft · Accenture · Cencosud · Magíster</span>
  </div>

  <div class="qa-cat">A. Estrategia Multi-Cloud, Nubes y Negocio</div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge">01</span>¿Por qué Multi-Cloud + GPU local y no todo en una sola nube?</div>
    <div class="qa-a">Por cuatro razones técnicas medibles, no por capricho: (1) <strong>Privacidad y FinOps en el borde:</strong> procesar imágenes y casos benignos N4 en local reduce el costo a <strong>$0 en tokens cloud</strong> y cumple la Ley 20.584; (2) <strong>Calidad RAG en Azure:</strong> en nuestra evaluación cruzada, <strong>Azure GPT-5.5</strong> obtuvo <strong>5.0/5.0</strong> en seguridad y fidelidad RAG con Azure AI Search; (3) <strong>Independencia y velocidad en GCP:</strong> <strong>Gemini 3 Flash</strong> es <strong>37% más rápido</strong> (9.8s) y <strong>4.5× más económico</strong> para failover activo y <strong>elimina el <em>single-model bias</em></strong> haciendo doble lectura solo en Nivel 1 Rojo; (4) <strong>Soberanía en Chile:</strong> GCP tiene región física en <strong>Santiago (<code>southamerica-west1</code>)</strong> para sellos SHA-256, HL7 FHIR WORM y Cloud KMS.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge aws">02 · AWS</span>¿Por qué no usaron AWS? ¿Qué tan difícil sería integrarlo?</div>
    <div class="qa-a">Priorizamos <strong>GCP <code>southamerica-west1</code></strong> porque ofrece región física completa en Santiago de Chile para Firestore/KMS/WORM con latencia local, y <strong>Azure</strong> por AI Foundry (<code>gpt-5.5</code>) + AI Search Free Tier. Sin embargo, diseñamos nuestra capa de inferencia (<code>llm_client.py</code>) y Terraform de forma desacoplada y agnóstica: sumar <strong>AWS Bedrock (Claude)</strong> como anillo adicional o respaldo en <code>sa-east-1</code> toma un módulo Terraform nuevo y ~40 líneas de adaptador HTTP sin tocar la lógica clínica ni el frontend.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge ms">03 · MICROSOFT</span>Si ya tienen GPT-5.5 en Azure AI Foundry con 5.0/5, ¿para qué necesitan Gemini en GCP?</div>
    <div class="qa-a">Por dos exigencias críticas en salud: primero, <strong>resiliencia real ante un incidente regional de Azure</strong> sin degradar de golpe a un modelo local pequeño; segundo, <strong>auditoría clínica independiente</strong> en Nivel 1 Rojo: nunca conviene que el mismo modelo evalúe sus propias posibles alucinaciones numéricas. Además, al disparar la doble lectura <strong>solo en Nivel 1 Rojo</strong> (~20–25% de casos), mantenemos el costo extra en apenas ~$0.35 USD cada 1.000 consultas.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge">04 · FINOPS</span>¿Cuánto cuesta operar esto para 1 clínica, 10 clínicas y 500 CESFAM?</div>
    <div class="qa-a">Son <strong>proyecciones de capacidad y cuotas de cómputo</strong> (distintas de validación operacional): la visión OpenCV cuesta <strong>$0 en nube</strong> y bajo <strong>FinOps Híbrido</strong> el ~65% de casos benignos N4 se resuelve en GPU local a <strong>$0 en tokens</strong>. Incluso en el escenario 100% cloud (sin GPU local): <strong>1 clínica (1.000 casos/mes) ≈ $6.90 USD/mes</strong> (&lt;$7 CLP/caso: $6.50 Azure + $0.35 doble lectura GCP + &lt;$0.05 Firestore/WORM + AI Search Free); <strong>10.000 casos/mes ≈ $70 USD/mes</strong>; y <strong>500 CESFAM (100.000 casos/mes) ≈ $765 USD/mes</strong> ($690 tokens + AI Search Basic $75). Con FinOps GPU local, el costo en tokens cae ~60%.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge">05 · ESCALA</span>¿Cómo escalan esto de 1 computador a una red nacional de 500 CESFAM?</div>
    <div class="qa-a">El escalamiento es naturalmente horizontal porque la carga pesada (visión OpenCV, DullRazor, anonimización y GPU local N4) corre <strong>distribuida en cada recinto clínico</strong>. La capa cloud es 100% <strong>stateless y serverless/gestionada</strong> (Azure GlobalStandard, Vertex AI autoscaling, Firestore Native y GCS). Actualizar una guía MINSAL en Azure AI Search actualiza los 500 centros en un solo despliegue, y todo el entorno está empaquetado en <strong>Docker Compose + Terraform</strong>.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge">06 · HIS</span>¿Cómo se integra DermaGuard con las fichas clínicas reales de un hospital o CESFAM (MINSAL / Rayen)?</div>
    <div class="qa-a">No reinventamos un formato propietario: cada evaluación se exporta en el estándar internacional de interoperabilidad <strong>HL7 FHIR R4 (<code>DiagnosticReport</code>)</strong> con observaciones estructuradas ABCDE, Glasgow, prioridad y trazabilidad (<code>GET /api/clinical-records/{{id}}/fhir</code>). Eso permite enchufarlo directamente a un bus FHIR hospitalario o a Hospital Digital/Rayen sin cambiar el núcleo.</div>
  </div>

  <div class="qa-cat">B. Clínica, Privacidad, Casos Borde y Evaluación</div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge clin">07 · CLÍNICA</span>¿Por qué sacaron 86.7% en el evaluador y no 99% o 100%? ¿No es bajo para salud?</div>
    <div class="qa-a">Al contrario: un 100% sobre un banco sintético sería una trampa tautológica. Incluimos a propósito <strong>variabilidad real inter-operador al dibujar el recuadro ROI</strong> (&sigma; = 1.45%) y <strong>12 simuladores benignos atípicos</strong> (queratosis seborreica pigmentada, angioma trombosado, nevo de Spitz) que ópticamente imitan melanoma. Por eso el sistema logra <strong>86.67% &plusmn; 0.65%</strong> (con 3 corridas distintas: 86.88%, 85.94%, 87.19%), <strong>Kappa ponderado &kappa;<sub>w</sub> = 0.85</strong> y <strong>94.56% de sensibilidad en Nivel 1 Rojo</strong>: la mayor parte de los "errores" (8.44%) son <strong>sobre-triaje conservador</strong> —en screening oncológico preferimos derivar un simulador benigno a dermatólogo antes que dejar pasar un melanoma real.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge clin">08 · ALCANCE</span>¿Esto ya está validado clínicamente para diagnosticar pacientes reales?</div>
    <div class="qa-a"><strong>No, y somos muy estrictos en declararlo:</strong> DermaGuard AI es un prototipo de <strong>apoyo cuantitativo y priorización</strong> evaluado técnicamente sobre casos e imágenes sintéticas controladas. No reemplaza la dermatoscopia presencial ni el criterio médico. Para uso clínico real se requeriría un estudio retrospectivo/prospectivo con comité de ética, dermatólogos y certificación como Software como Dispositivo Médico (SaMD) ante el ISP/MINSAL.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge clin">09 · LEY 20.584</span>¿Qué pasa si un médico escribe el RUT o nombre del paciente en las notas clínicas?</div>
    <div class="qa-a">Aplicamos defensa en profundidad en el nodo Edge: primero, las fotografías <strong>nunca salen de la clínica</strong>; segundo, el guardrail valida Módulo 11 y reemplaza automáticamente cualquier <strong>RUT chileno</strong> por <code>[RUT_ANONIMIZADO_LEY_20584]</code> antes de construir el prompt (<strong>100% de eficacia en 320 × 3 corridas</strong>); tercero, Azure es <em>stateless</em> (cero retención) y los sellos de auditoría permanecen cifrados con <strong>Cloud KMS en Santiago de Chile</strong>.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge clin">10 · ERROR HUMANO</span>¿Qué pasa si alguien se equivoca de foto, sube un objeto o el recuadro agarra una ceja?</div>
    <div class="qa-a">Lo probamos en la práctica y construimos un <strong>Guardrail Perimetral de Calidad de Imágenes (<code>HTTP 422</code>)</strong> en <code>vision.py</code> que actúa en &lt;10 ms en el borde: (1) el selector de contornos prioriza lesiones compactas e ignora franjas alargadas pegadas al borde como cejas; (2) bloquea fotos que no contienen proporción compatible de piel (calibrado para Fitzpatrick I–VI), sombras gigantes, orientaciones incompatibles (ej. horizontal vs. vertical) o saltos implausibles (&gt;+400%). Detiene el flujo antes de gastar nube o ensuciar Firestore, muestra exactamente cómo corregirlo y deja un botón de override bajo criterio médico.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge clin">11 · EQUIDAD</span>¿Cómo aseguran que la visión no falle en pieles oscuras (Fitzpatrick V–VI)?</div>
    <div class="qa-a">Nunca usamos umbrales RGB fijos calibrados en piel clara. Muestreamos un <strong>anillo de piel sana circundante del propio paciente</strong>, segmentamos por distancia perceptual relativa <strong>CIE L*a*b* ΔE<sub>76</sub></strong> y calculamos el <strong>Individual Typology Angle (<code>ITA°</code>)</strong> para auditar la clasificación de fototipo I–VI, además de limpiar vello (DullRazor) y reflejos de gel/flash antes de medir.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge clin">12 · SEGURIDAD IA</span>¿Cómo evitan alucinaciones de urgencia y ataques de Prompt Injection?</div>
    <div class="qa-a">Con separación de poderes: el <strong>nivel de prioridad (N1–N4)</strong> lo calcula un motor <strong>100% determinista</strong> (<code>triage.py</code>) basado en ABCDE + Escala de Glasgow, antes de llamar al LLM. El modelo generativo solo redacta el informe y <strong>no puede rebajar la urgencia</strong>. Además, <code>guardrails.py</code> neutraliza inyecciones clásicas, JSON spoofing y leetspeak antes de la nube (<strong>100% bloqueo</strong>) y GCP Gemini audita los informes Nivel 1 Rojo contra las cifras reales.</div>
  </div>

  <div class="qa-cat">C. Ingeniería Cloud, Resiliencia y Criterios de Magíster</div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge mag">13 · OFFLINE</span>¿Qué pasa si se corta internet en una posta rural o se cae Azure en plena consulta?</div>
    <div class="qa-a">Opera nuestra <strong>resiliencia de 4 anillos</strong>: si falla Azure GPT-5.5 tras 3 reintentos con backoff exponencial, conmuta automáticamente a <strong>GCP Vertex AI Gemini 3 Flash</strong> (Anillo 2); si tampoco hay internet (WAN Off), cae al espejo local <strong>ChromaDB + GPU On-Premise LM Studio/Ollama</strong> (Anillo 3); y en fallo extremo emite un <strong>Reporte Matemático Determinista</strong> (Anillo 4). Todo demostrable en vivo con <strong>Chaos Mode</strong>.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge mag">14 · LOGS &amp; RETRIES</span>¿Tienen observabilidad real en la nube y reintentos probados ante no-respuesta?</div>
    <div class="qa-a">Sí, verificado en vivo (ver <code>docs/evidencia_ejecucion_integral.md</code>): <code>cloud_logging.py</code> envía trazas estructuradas (<code>INFO</code>, <code>WARNING</code>, <code>ERROR</code>) a <strong>Google Cloud Logging</strong> mediante <code>roles/logging.logWriter</code>, con <strong>21 entradas reales consultadas vía <code>gcloud logging read</code></strong> (12 INFO, 5 WARNING, 4 ERROR). Además probamos con timestamps reales: (a) <code>httpx.ReadTimeout</code> ×2 (no-respuesta) → backoff real 0.8s + 1.6s → recuperación en intento 3; y (b) HTTP 429 (<code>Retry-After: 1s</code>) + HTTP 503 + <code>ConnectTimeout</code> → failover en vivo a GCP Gemini 3 Flash.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge mag">15 · SECRETOS &amp; IAM</span>¿Cómo gestionan los secretos y comprueban mínimo privilegio?</div>
    <div class="qa-a">Aprovisionamos 3 secretos en <strong>GCP Secret Manager (Santiago)</strong> y la Service Account <code>dermaguard-edge-sync</code> con solo 3 roles acotados (<code>aiplatform.user</code>, <code>datastore.user</code>, <code>logging.logWriter</code>, sin Owner ni Editor). En runtime, <code>config.py</code> resuelve <code>AZURE_OPENAI_API_KEY</code> directo desde Secret Manager (<strong>HTTP 200 OK</strong> en <code>dermaguard-azure-openai-key</code> y <code>dermaguard-edge-api-key</code>) y demostramos en vivo <strong>HTTP 403 PERMISSION_DENIED</strong> al intentar leer <code>dermaguard-admin-restricted</code> fuera de su alcance IAM.</div>
  </div>

  <div class="qa-item">
    <div class="qa-q"><span class="qa-badge mag">16 · ADK &amp; NSG</span>¿Cómo comprueban la jerarquía ADK de 3 niveles, las redes NSG y las limitaciones reales?</div>
    <div class="qa-a"><strong>ADK:</strong> usamos el SDK oficial <code>google-adk 2.16.0</code> con 10 agentes en 3 niveles y 12 <code>FunctionTool</code>; cada corrida persiste su árbol completo <code>parent_agent</code> (<code>L1 → L2 → L3</code>) consultable en <code>GET /api/observability-logs/{{trace_id}}</code> (10/10 nodos comprobados en <code>adk-a2c9d6d8</code>). <strong>NSG:</strong> <code>az network nsg show</code> confirma <code>nsg-dermaguard-zerotrust</code> desplegado en <code>eastus2</code> con reglas P100 (Allow Clinic :443), P110 (Outbound :443) y P200 (Deny Internet Inbound). <strong>Próximos pasos a producción:</strong> Private Endpoints + Cloud VPN/ExpressRoute sobre las subredes <code>10.10.0.0/16</code> y <code>10.20.0.0/16</code>, SSO institucional OIDC/SAML y validación clínica formal ISP/MINSAL.</div>
  </div>

</body>
</html>
"""


def _find_edge_binary() -> str:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("No se encontró Microsoft Edge ni Google Chrome.")


def build_manual_pdf() -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)
    html_path = os.path.join(DOCS_DIR, "manual_completo_feria_dermaguard.html")
    pdf_path = os.path.join(DOCS_DIR, "manual_completo_feria_dermaguard.pdf")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(_build_manual_html())
    print(f"HTML manual generado: {html_path}")

    edge = _find_edge_binary()
    file_url = "file:///" + html_path.replace("\\", "/")

    with tempfile.TemporaryDirectory(prefix="dermaguard_manual_") as tmp_profile:
        subprocess.run(
            [
                edge,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--virtual-time-budget=5000",
                f"--user-data-dir={tmp_profile}",
                "--no-pdf-header-footer",
                "--print-to-pdf-no-header",
                f"--print-to-pdf={pdf_path}",
                file_url,
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    print(f"PDF manual generado: {pdf_path} ({os.path.getsize(pdf_path):,} bytes)")


if __name__ == "__main__":
    build_manual_pdf()
