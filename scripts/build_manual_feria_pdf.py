"""
Generador del Manual Completo de Defensa, Pitch y Stand (PDF) — DermaGuard AI.
==============================================================================
Genera `docs/manual_completo_feria_dermaguard.pdf` (y su HTML fuente) con un
formato limpio, normal y cómodo de leer (estilo documento técnico / Word
profesional), con las 4 secciones solicitadas:
  1. Explicación Completa del Proyecto (arquitectura, casos borde, IaC y evaluación 320x3).
  2. Guion Llamativo para el Stand (gancho 15s, versión 60s y demo guiada de 3 min).
  3. Guion del Pitch Finalista (versión segura de 1:35–1:45 + Plan B de recorte).
  4. Ronda Completa de 16 Preguntas y Respuestas (jurado + Magíster).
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
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
<style>
  @page {{
    size: letter portrait;
    margin: 17mm 19mm 18mm 19mm;
    @top-left {{
      content: "DermaGuard AI — Manual de Defensa, Stand y Pitch";
      font-family: "Inter", "Segoe UI", Calibri, sans-serif;
      font-size: 8pt;
      color: #6b7280;
    }}
    @top-right {{
      content: "TICS867 · IA MultiCloud · UAI";
      font-family: "Inter", "Segoe UI", Calibri, sans-serif;
      font-size: 8pt;
      color: #6b7280;
    }}
    @bottom-left {{
      content: "Agustín Zapata · Pietroangelo Zancudi · Tomás Calquín";
      font-family: "Inter", "Segoe UI", Calibri, sans-serif;
      font-size: 8pt;
      color: #6b7280;
    }}
    @bottom-right {{
      content: "Página " counter(page) " de " counter(pages);
      font-family: "Inter", "Segoe UI", Calibri, sans-serif;
      font-size: 8pt;
      color: #374151;
    }}
  }}

  @page :first {{
    @top-left {{ content: none; }}
    @top-right {{ content: none; }}
  }}

  * {{
    box-sizing: border-box;
  }}

  body {{
    font-family: "Inter", "Segoe UI", Calibri, Arial, sans-serif;
    font-size: 9.4pt;
    line-height: 1.46;
    color: #1f2937;
    background: #ffffff;
    margin: 0;
    padding: 0;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}

  /* Encabezado simple y natural de primera página */
  .doc-header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    padding-bottom: 14px;
    border-bottom: 2px solid #1b4965;
    margin-bottom: 18px;
  }}

  .doc-header h1 {{
    font-size: 20pt;
    font-weight: 700;
    color: #111827;
    margin: 0 0 4px 0;
    line-height: 1.2;
  }}

  .doc-subtitle {{
    font-size: 10.5pt;
    color: #1b4965;
    font-weight: 600;
    margin: 0 0 6px 0;
  }}

  .doc-meta {{
    font-size: 8.8pt;
    color: #4b5563;
    margin: 0;
    line-height: 1.45;
  }}

  .uai-logo {{
    height: 36px;
    width: auto;
    margin-left: 16px;
    margin-top: 2px;
  }}

  /* Títulos normales de documento */
  h2 {{
    font-size: 13.5pt;
    font-weight: 700;
    color: #1b4965;
    border-bottom: 1px solid #d1d5db;
    padding-bottom: 4px;
    margin: 20px 0 10px 0;
    break-after: avoid;
    page-break-after: avoid;
  }}

  h3 {{
    font-size: 10.8pt;
    font-weight: 700;
    color: #111827;
    margin: 14px 0 5px 0;
    break-after: avoid;
    page-break-after: avoid;
  }}

  h4 {{
    font-size: 9.8pt;
    font-weight: 700;
    color: #1b4965;
    margin: 11px 0 4px 0;
    break-after: avoid;
    page-break-after: avoid;
  }}

  p {{
    margin: 0 0 8px 0;
    text-align: left;
  }}

  ul, ol {{
    margin: 4px 0 10px 0;
    padding-left: 20px;
  }}

  li {{
    margin-bottom: 4.5px;
  }}

  strong {{
    color: #111827;
  }}

  code {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 8.8pt;
    background: #f3f4f6;
    padding: 1px 4px;
    border-radius: 3px;
    color: #1f2937;
  }}

  /* Saltos de página limpios entre las 4 grandes partes */
  .page-break {{
    page-break-before: always;
    break-before: page;
  }}

  /* Notas simples estilo Word/Docs */
  .note {{
    background: #f4f7fa;
    border-left: 3.5px solid #1b4965;
    padding: 9px 13px;
    margin: 10px 0 12px 0;
    font-size: 9.3pt;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  .note.warn {{
    background: #fdf8ee;
    border-left-color: #b45309;
  }}

  /* Citas de guion hablado (limpias, sin parecer tarjetas) */
  .speech {{
    margin: 6px 0 12px 0;
    padding: 8px 14px;
    border-left: 3px solid #2b6cb0;
    background: #f9fbfd;
    color: #111827;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  .speech p {{
    margin: 0 0 6px 0;
  }}

  .speech p:last-child {{
    margin-bottom: 0;
  }}

  .time-tag {{
    font-weight: 600;
    color: #1b4965;
    font-size: 9.2pt;
  }}

  /* Tablas normales y limpias */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px 0;
    font-size: 9pt;
  }}

  th {{
    text-align: left;
    background: #edf2f7;
    color: #1b4965;
    font-weight: 700;
    padding: 7px 9px;
    border-top: 1.5px solid #1b4965;
    border-bottom: 1.5px solid #cbd5e1;
  }}

  td {{
    padding: 6.5px 9px;
    border-bottom: 1px solid #e5e7eb;
    vertical-align: top;
  }}

  tr {{
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  /* Bloque de pregunta/respuesta natural */
  .qa {{
    margin: 0 0 8.5px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  .qa-q {{
    font-weight: 700;
    color: #111827;
    margin: 0 0 3px 0;
  }}

  .qa-q span {{
    color: #1b4965;
  }}

  .qa-a {{
    margin: 0;
    color: #374151;
  }}

  /* Índice sencillo */
  .toc {{
    background: #f9fafb;
    border: 1px solid #e5e7eb;
    padding: 10px 14px;
    margin: 12px 0 14px 0;
  }}

  .toc-title {{
    font-weight: 700;
    color: #1b4965;
    margin: 0 0 6px 0;
    font-size: 9.8pt;
  }}

  .toc ol {{
    margin: 0;
    padding-left: 18px;
  }}

  .toc li {{
    margin-bottom: 3px;
  }}

  /* Ajuste suave solo para que el guion de Pitch quede cómodo en 1 sola hoja */
  .pitch-page p {{
    margin-bottom: 6px;
    font-size: 9.4pt;
    line-height: 1.44;
  }}

  .pitch-page h3 {{
    margin: 10px 0 4px 0;
    font-size: 10pt;
  }}

  .pitch-page .speech {{
    margin: 4px 0 9px 0;
    padding: 7px 12px;
  }}

  .pitch-page .note {{
    margin: 8px 0 0 0;
    padding: 8px 12px;
    font-size: 9pt;
  }}
</style>
</head>
<body>

  <!-- ==================== PORTADA Y CONTEXTO ==================== -->
  <div class="doc-header">
    <div>
      <h1>DermaGuard AI</h1>
      <p class="doc-subtitle">Manual Completo de Defensa, Stand y Pitch</p>
      <p class="doc-meta">
        <strong>Curso:</strong> TICS867 — Inteligencia Artificial MultiCloud (Universidad Adolfo Ibáñez)<br/>
        <strong>Equipo:</strong> Agustín Zapata · Pietroangelo Zancudi · Tomás Calquín<br/>
        <strong>Instancia:</strong> Feria de Proyectos y Examen Final — 11 de diciembre de 2026
      </p>
    </div>
    <img class="uai-logo" src="{uai_logo_uri}" alt="Universidad Adolfo Ibáñez — FIC" />
  </div>

  <p>
    Este documento reúne todo lo necesario para presentar y defender <strong>DermaGuard AI</strong> en la feria y en el pitch finalista: una explicación completa del proyecto de punta a punta, un guion atractivo para conversar con visitantes y jurados en el stand, el guion cronometrado del pitch (calibrado a <strong>1:35–1:45</strong> para dejar margen seguro bajo el límite de 2 minutos) y una ronda de <strong>16 preguntas difíciles con respuestas respaldadas</strong> en evidencia real.
  </p>

  <div class="toc">
    <p class="toc-title">Contenido del documento</p>
    <ol>
      <li><strong>Explicación completa del proyecto:</strong> problema clínico, arquitectura híbrida Multi-Cloud, orquestación con Google ADK, los 8 casos borde, evaluación 320 × 3 y mapa frente a los 6 criterios del jurado.</li>
      <li><strong>Guion llamativo para el stand:</strong> gancho de 15 segundos, explicación express de 60 segundos (ideal para visitas rápidas y fichas) y coreografía de demo en vivo de 3 minutos.</li>
      <li><strong>Guion del pitch finalista (1:35 – 1:45):</strong> texto exacto dividido en 3 bloques (uno por integrante) más un Plan B de emergencia si el tiempo se acorta.</li>
      <li><strong>Ronda de 16 preguntas y respuestas:</strong> respuestas concretas para jurados de AWS, Microsoft, Accenture, Cencosud y criterios de Magíster.</li>
    </ol>
  </div>

  <div class="note warn">
    <strong>Regla importante de alcance y honestidad:</strong> Frente al profesor y al jurado siempre describir DermaGuard AI como una <em>herramienta de apoyo cuantitativo y priorización</em>, evaluada mediante <em>validación técnica controlada sobre 320 casos sintéticos</em>, con <em>proyecciones de capacidad de cómputo y cuotas cloud</em>. Nunca afirmar que está validado clínicamente en pacientes reales ni que reemplaza al dermatólogo.
  </div>

  <!-- ==================== SECCIÓN 1 ==================== -->
  <h2>1. Explicación Completa del Proyecto</h2>

  <h3>1.1 ¿Qué problema real resuelve DermaGuard AI?</h3>
  <p>
    En Chile, detectar un <strong>melanoma cutáneo</strong> en etapa temprana cambia drásticamente el pronóstico de sobrevida. Sin embargo, en la atención primaria (<strong>CESFAM y postas rurales</strong>) existe una brecha importante de dermatólogos y listas de espera prolongadas. Comparar la evolución de un lunar entre dos controles fotográficos (<strong>T0 basal vs. T1 actual</strong>) a simple vista es subjetivo y difícil cuando hay vello, reflejos de flash o gel, distinta iluminación o fototipos cutáneos oscuros.
  </p>
  <p>
    Al mismo tiempo, una solución simple que enviara fotografías médicas a una API de IA en Estados Unidos chocaría con la <strong>Ley 20.584 de derechos y deberes del paciente</strong>, expondría datos biométricos y RUT, generaría dependencia total de un solo proveedor (<em>vendor lock-in</em>) y dejaría de funcionar en postas con internet inestable.
  </p>

  <h3>1.2 Cifras clave verificadas</h3>
  <table>
    <thead>
      <tr>
        <th style="width: 30%;">Indicador</th>
        <th>Resultado real y alcance</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Privacidad en el borde</strong></td>
        <td><strong>0 fotografías</strong> y <strong>0 RUT</strong> salen de la clínica (visión local en &lt; 0,2 s y redacción automática de RUT Módulo 11 al 100%, Ley 20.584).</td>
      </tr>
      <tr>
        <td><strong>Evaluación técnica (320 × 3)</strong></td>
        <td><strong>86,67% ± 0,65%</strong> de exactitud en 960 corridas sintéticas controladas (86,88% / 85,94% / 87,19%), <strong>κ<sub>w</sub> = 0,85</strong>, Macro-F1 = 0,78 y <strong>94,56%</strong> de sensibilidad en Nivel 1 Rojo.</td>
      </tr>
      <tr>
        <td><strong>Ingeniería e Infraestructura</strong></td>
        <td><strong>33 recursos reales en Terraform</strong> (8 Azure + 25 GCP Santiago), <strong>Google ADK 2.16.0</strong> (10 agentes en 3 niveles), Cloud Logging vivo, Secret Manager y <strong>52/52 tests</strong> en verde.</td>
      </tr>
      <tr>
        <td><strong>Costo proyectado (FinOps)</strong></td>
        <td><strong>&lt; $7 CLP por consulta cloud</strong> (~$6,90 USD por 1.000 casos en escenario 100% nube) y <strong>$0 en tokens cloud</strong> para controles benignos N4 resueltos en GPU local.</td>
      </tr>
    </tbody>
  </table>

  <h3>1.3 Arquitectura Híbrida y Multi-Cloud con Propósito</h3>
  <p>
    En lugar de usar varias nubes por moda, cada capa de DermaGuard AI cumple un rol específico que otra capa no puede cubrir igual de bien:
  </p>
  <ul>
    <li><strong>Capa 1 — En la Clínica (Edge + GPU Local):</strong> Ejecuta visión computacional con OpenCV en menos de 0,2 segundos a costo cero (filtro de vello DullRazor, compensación de reflejos y viñeteo, segmentación relativa CIE L*a*b* ΔE76 y ángulo <code>ITA°</code> para equidad en fototipos I–VI). Además redacta RUT chilenos, bloquea fotos equivocadas, resuelve casos benignos N4 Verde en GPU local (LM Studio / Ollama) a $0 cloud y permite operar 100% sin internet.</li>
    <li><strong>Capa 2 — Microsoft Azure (Stateless):</strong> Recibe exclusivamente métricas anónimas (nunca imágenes ni RUT). Ejecuta <strong>Azure AI Foundry (<code>gpt-5.5</code>)</strong> —calificado <strong>5.0/5.0</strong> en evaluación cruzada— junto a <strong>Azure AI Search (RAG híbrido HNSW + BM25)</strong> sobre 515 fragmentos de guías MINSAL / Consenso Melanoma (KB1) y 9 protocolos de triage (KB2). Opera con cero retención de fichas.</li>
    <li><strong>Capa 3 — Google Cloud Santiago (<code>southamerica-west1</code>):</strong> Ejecuta <strong>Vertex AI (<code>gemini-3-flash</code>)</strong> para dos funciones críticas: <strong>segunda lectura independiente</strong> solo en casos Nivel 1 Rojo (evita el sesgo de un solo modelo) y <strong>failover activo</strong> si cae Azure (37% más rápido y 4,5× más barato). Además resguarda en Chile los sellos criptográficos <code>SHA-256</code> en Firestore, los reportes interoperables <strong>HL7 FHIR R4</strong> en Cloud Storage WORM cifrado con Cloud KMS, Cloud Logging real y Secret Manager.</li>
  </ul>

  <h3>1.4 Orquestación Multi-Agente y Resiliencia en 4 Anillos</h3>
  <ul>
    <li><strong>Google ADK oficial (<code>google-adk 2.16.0</code>):</strong> Jerarquía de <strong>3 niveles y 10 agentes diferenciados</strong> (1 Orquestador L1 → 4 Coordinadores L2 → 5 Workers L3, con 12 <code>FunctionTool</code>). Cada corrida persiste su árbol completo de delegación consultable vía <code>GET /api/observability-logs/{{trace_id}}</code>.</li>
    <li><strong>Resiliencia en 4 anillos (el médico nunca ve un error 500):</strong> (1) Azure GPT-5.5 con reintentos y backoff exponencial ante timeout/429/503 → (2) GCP Vertex AI Gemini 3 Flash → (3) GPU local On-Premise (LM Studio <code>:1234</code> / Ollama <code>:11434</code>) + ChromaDB local → (4) Reporte Matemático Determinista.</li>
    <li><strong>Terraform en 2 stacks desacoplados:</strong> <code>infra/terraform/azure/</code> (8 recursos, incluyendo <code>nsg-dermaguard-zerotrust</code> con reglas P100/P110/P200) e <code>infra/terraform/gcp/</code> (25 recursos), aislando el radio de impacto y manteniendo 0 secretos en Git.</li>
  </ul>

  <h3>1.5 Los 8 casos borde implementados y probados</h3>
  <table>
    <thead>
      <tr>
        <th style="width: 28%;">Caso borde</th>
        <th>Solución implementada en el código real</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>1. Imagen equivocada / Ceja junto al lunar</strong></td>
        <td><strong>Guardrail de Visión Edge (<code>HTTP 422</code>):</strong> Prioriza contornos compactos (ignora cejas alargadas junto a la lesión) y bloquea en &lt;10 ms imágenes que no son piel, sombras gigantes, orientaciones incompatibles o saltos implausibles (&gt;+400%) antes de gastar nube, con opción de override bajo criterio médico.</td>
      </tr>
      <tr>
        <td><strong>2. Vello, reflejo y equidad Fitzpatrick I–VI</strong></td>
        <td>Filtro morfológico <strong>DullRazor</strong> (Black-Hat + Telea Inpainting), compensación de reflejo especular de gel/flash, detección de viñeteo y segmentación relativa CIE L*a*b* + ángulo <code>ITA°</code> para no discriminar pieles oscuras.</td>
      </tr>
      <tr>
        <td><strong>3. Regresión tumoral (&minus;100%)</strong></td>
        <td>Si una lesión desaparece o se reduce &ge;30% sin cirugía previa, nunca se marca como curada: dispara <strong>Nivel 1 Rojo (&le;48–72 h)</strong> por sospecha de regresión inmunológica de melanoma.</td>
      </tr>
      <tr>
        <td><strong>4. Dialecto chileno APS y adversativas</strong></td>
        <td>Interpreta expresiones reales con errores de tipeo (<em>"antes no me picaba, pero ahora pika kaleta y manchó la polera"</em>) hacia la <strong>Escala de 7 Puntos de Glasgow</strong>, excluyendo negaciones pasadas e hipérboles benignas (<em>"igualito hace mil años"</em>).</td>
      </tr>
      <tr>
        <td><strong>5. Contradicción paciente vs. visión</strong></td>
        <td>Detecta falsa tranquilidad (ej. paciente dice <em>"se achicó solito, se está sanando"</em> mientras la morfometría mide &minus;38%) y eleva la prioridad automáticamente.</td>
      </tr>
      <tr>
        <td><strong>6. Anonimización de RUT (Ley 20.584)</strong></td>
        <td>Valida dígito verificador Módulo 11 y reemplaza cualquier RUT chileno por <code>[RUT_ANONIMIZADO_LEY_20584]</code> en el borde antes de llamar a la nube (<strong>100% de redacción</strong>).</td>
      </tr>
      <tr>
        <td><strong>7. Prompt Injection y triage inmutable</strong></td>
        <td>Bloquea ataques en español/inglés, JSON spoofing y leetspeak (<strong>100% bloqueo</strong>). El nivel de urgencia lo decide el motor determinista <code>PROT-DERMA-2026-V2</code>, que el LLM jamás puede degradar.</td>
      </tr>
      <tr>
        <td><strong>8. Alteración de fichas (Tamper Test)</strong></td>
        <td>Firma <code>SHA-256</code> contrastada bit-a-bit contra <strong>GCP Firestore Santiago</strong> + respaldo inmutable WORM. Cualquier modificación local levanta alerta forense roja instantánea.</td>
      </tr>
    </tbody>
  </table>

  <h3>1.6 Evaluación rigurosa (Golden Set 320 × 3 + Cross-Cloud Judge)</h3>
  <ul>
    <li><strong>Golden Set de 320 casos × 3 corridas independientes (960 evaluaciones en 10 categorías):</strong> Incluye 12 simuladores benignos atípicos (queratosis seborreica pigmentada, angioma trombosado, nevo de Spitz) y ruido real de recuadro ROI (&sigma;<sub>ΔÁrea</sub> = 1,45%, &sigma;<sub>circ</sub> = 0,015). Resultado: <strong>86,88% / 85,94% / 87,19%</strong> (media <strong>86,67% ± 0,65%</strong>, tres corridas distintas y &lt;95%), <strong>Kappa ponderado κ<sub>w</sub> = 0,85</strong>, <strong>Macro-F1 = 0,78</strong>, <strong>Sensibilidad N1 = 94,56%</strong> y <strong>0% de casos críticos degradados a N3/N4</strong>. El 8,44% de sobre-triaje conservador es deliberado en screening oncológico.</li>
    <li><strong>LLM-as-a-Judge cruzado (sin sesgo de auto-evaluación):</strong> GCP Gemini evalúa a <strong>Azure GPT-5.5</strong> (<strong>5.0/5.0</strong> global, 15,7 s p50, $6,50/1k) y Azure evalúa a <strong>GCP Gemini 3 Flash</strong> (<strong>4.55/5.0</strong> global, 9,8 s p50 —37% más rápido— y $1,45/1k —4,5× más barato—).</li>
  </ul>

  <h3>1.7 Cómo responde DermaGuard AI a los 6 criterios oficiales del jurado</h3>
  <table>
    <thead>
      <tr>
        <th style="width: 28%;">Criterio del jurado</th>
        <th>Evidencia concreta que mostramos en el stand</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>1. Dificultad técnica</strong></td>
        <td>Google ADK 2.16.0 (10 agentes en 3 niveles), 33 recursos Terraform reales en 2 clouds, Cloud Logging consultable, Secret Manager y visión OpenCV local.</td>
      </tr>
      <tr>
        <td><strong>2. Casos borde</strong></td>
        <td>8 casos borde probados (52/52 tests): guardrail <code>422</code> de foto equivocada/ceja, dialecto chileno + adversativas, RUT Ley 20.584, regresión &minus;100%, Fitzpatrick I–VI y Prompt Injection.</td>
      </tr>
      <tr>
        <td><strong>3. Sistema de evaluación</strong></td>
        <td>Golden Set 320 × 3 corridas (86,7% ± 0,65%, κ<sub>w</sub> = 0,85, 94,6% sensibilidad N1) + evaluación cruzada Azure ↔ GCP.</td>
      </tr>
      <tr>
        <td><strong>4. Justificación Multi-Cloud</strong></td>
        <td>Edge (privacidad y FinOps $0), Azure (síntesis clínica stateless + RAG MINSAL) y GCP Santiago (doble lectura N1, failover vivo y custodia SHA-256/WORM en Chile).</td>
      </tr>
      <tr>
        <td><strong>5. Aplicabilidad y escala</strong></td>
        <td>Exportación estándar <strong>HL7 FHIR R4</strong> compatible con SIDRA/HIS, proyección &lt;$7 CLP/consulta ($0 en GPU local N4) y operación 100% offline en postas rurales.</td>
      </tr>
      <tr>
        <td><strong>6. Producto funcional</strong></td>
        <td>App clínica limpia lista para consulta (stepper de 4 pasos, historial filtrable, impresión con pie de firma) + Modo Examen (<code>Ctrl+Shift+D</code>) para pruebas técnicas en vivo.</td>
      </tr>
    </tbody>
  </table>

  <!-- ==================== SECCIÓN 2: STAND ==================== -->
  <div class="page-break"></div>
  <h2>2. Guion Llamativo para Visitantes y Jurados en el Stand</h2>

  <h3>2.1 Gancho de 15 segundos (cuando alguien pasa mirando el póster)</h3>
  <p class="time-tag">Duración aproximada: 10–15 segundos · Hablar mirando a los ojos y señalando la pantalla</p>
  <div class="speech">
    <p>
      «¿Te imaginas usar IA de frontera para detectar señales de melanoma en un CESFAM, <strong>sin que una sola foto ni el RUT del paciente salgan jamás de la clínica</strong>? Acércate un minuto y te muestro qué pasa cuando desconectamos Microsoft Azure en vivo o cuando intentas hackear el informe.»
    </p>
  </div>

  <h3>2.2 Explicación express de 60 segundos (ideal para visitas rápidas y las 5 fichas)</h3>
  <p class="time-tag">Duración aproximada: 55–60 segundos · Tono cercano, claro y directo</p>
  <div class="speech">
    <p>
      «En Chile cuesta meses conseguir hora con dermatólogo. <strong>DermaGuard AI</strong> compara dos fotos de un lunar en el tiempo para priorizar urgencias. Lo más interesante es cómo resolvimos privacidad y costos combinando <strong>GPU local + dos nubes</strong>:
    </p>
    <p>
      <strong>1) En el computador de la clínica</strong> limpiamos vello y reflejos, borramos el RUT automáticamente y medimos cambios ABCDE en menos de 0,2 segundos. <strong>Cero fotos salen a internet.</strong> Y si es un control benigno, se resuelve en GPU local a <strong>costo cero en nube</strong>.
    </p>
    <p>
      <strong>2) En Microsoft Azure</strong>, solo métricas anónimas pasan por <strong>GPT-5.5</strong> con guías MINSAL, sin guardar fichas.
    </p>
    <p>
      <strong>3) En Google Cloud Santiago</strong>, <strong>Gemini 3 Flash</strong> hace una segunda opinión en casos críticos, toma el relevo si cae Azure y guarda sellos criptográficos SHA-256 en Chile.
    </p>
    <p>
      ¿Quieres ver cómo reacciona si le subimos una foto equivocada o si le cortamos Azure ahora mismo?»
    </p>
  </div>

  <h3>2.3 Demo guiada de 3 minutos para jurados (coreografía en 3 actos)</h3>
  <table>
    <thead>
      <tr>
        <th style="width: 19%;">Acto y tiempo</th>
        <th style="width: 31%;">Qué mostrar en pantalla</th>
        <th>Qué explicar mientras haces clic</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Acto 1</strong><br/>0:00 – 0:50<br/><em>Producto Clínico</em></td>
        <td>App abierta en <strong>Vista Clínica limpia</strong> (<code>http://localhost:5173</code>). Probar primero una foto equivocada (dispara guardrail <code>422</code>) o cargar <strong>Caso A / C</strong>.</td>
        <td>«Así lo ve un médico real: cero jerga técnica. Si por error sube una foto que no es piel o mal encuadrada, el borde la detiene en milisegundos sin gastar nube. Con una captura válida corre el stepper de 4 pasos y emite un informe dermatológico MINSAL listo para imprimir con firma médica y exportación HL7 FHIR.»</td>
      </tr>
      <tr>
        <td><strong>Acto 2</strong><br/>0:50 – 1:55<br/><em>Ingeniería, Casos Borde y FinOps</em></td>
        <td>Presionar <strong><code>Ctrl + Shift + D</code></strong> (Modo Examen). Mostrar <strong>Waterfall de latencias + costo (&lt;$7 CLP)</strong>, toggle <strong>FinOps Híbrido GPU</strong> y el <strong>Probador de Casos Borde</strong> (preset dialecto chileno + RUT + Prompt Injection).</td>
        <td>«Ahora levantamos el capó: Google ADK oficial con 10 agentes en 3 niveles y 33 recursos Terraform. Mira este caso chileno: redactó el RUT antes de salir a la nube, entendió "pika kaleta y manchó la polera" pese a la negación previa, neutralizó el Prompt Injection y mantuvo Nivel 1 Rojo inmutable. Y con FinOps Híbrido, los casos benignos N4 corren en GPU local a $0 cloud.»</td>
      </tr>
      <tr>
        <td><strong>Acto 3</strong><br/>1:55 – 3:00<br/><em>Dos golpes de gracia Multi-Cloud</em></td>
        <td>1) En <strong>Chaos Mode</strong>, elegir <em>Caída Azure → GCP</em> y ejecutar.<br/>2) En <strong>Historial</strong>, pulsar <strong>Simular Alteración</strong> → <strong>Verificar SHA-256</strong> → <strong>Restaurar</strong>.<br/>3) Cerrar mostrando la pestaña <strong>Evaluador 320 × 3 (86,7%)</strong>.</td>
        <td>«Primero cortamos Microsoft Azure en vivo: en segundos, Google Cloud Vertex AI toma el relevo sin botar al médico. Segundo, simulamos a alguien alterando una ficha local en SQLite: al verificar el hash SHA-256 contra Firestore Santiago salta la alerta forense roja —ahí justificas físicamente por qué existe GCP Chile. Y acá ves nuestra evaluación honesta de 320 casos × 3 corridas con 86,7% y κ = 0,85.»</td>
      </tr>
    </tbody>
  </table>

  <div class="note">
    <strong>Checklist logístico antes de las 15:00 hrs:</strong> Levantar la aplicación con <code>.\iniciar_proyecto.bat</code> 15 minutos antes, correr una consulta de prueba para calentar cachés y dejar abierta en una segunda pestaña el archivo <code>docs/evidencia_ejecucion_integral.md</code> por si algún juez pide ver los registros reales de Cloud Logging, Secret Manager o NSG.
  </div>

  <!-- ==================== SECCIÓN 3: PITCH 1:35 - 1:45 ==================== -->
  <div class="page-break"></div>
  <div class="pitch-page">
    <h2>3. Guion del Pitch Finalista — Versión Segura (1:35 – 1:45)</h2>
    <p>
      Este guion suma <strong>236 palabras</strong>, calibradas a ~140 palabras por minuto para durar <strong>1 minuto 38 segundos</strong> hablando con calma y buena dicción. Así, incluso si pierden 10–15 segundos pasando el micrófono o en una pausa, <strong>siempre terminan antes del límite de 2:00</strong> sin que les corten la palabra. Proyectar en pantalla únicamente <code>docs/lamina_pitch_dermaguard.pdf</code> (o el PNG 4K en PowerPoint).
    </p>

    <h3>Bloque 1 · Integrante 1 — El problema y la promesa <span class="time-tag">(0:00 – 0:30 · 72 palabras)</span></h3>
    <div class="speech">
      <p>«En Chile, detectar un melanoma a tiempo salva vidas, pero en atención primaria faltan dermatólogos y comparar un lunar entre dos controles a simple vista es difícil y subjetivo.</p>
      <p>Subir fotos médicas a una IA pública choca con la <strong>Ley 20.584</strong> y crea dependencia de un solo proveedor.</p>
      <p>Por eso creamos <strong>DermaGuard AI</strong>: apoyo dermatoscópico bi-temporal híbrido y Multi-Cloud, <strong>sin que una sola foto ni el RUT del paciente salgan de la clínica</strong>.»</p>
    </div>

    <h3>Bloque 2 · Integrante 2 — Arquitectura híbrida con propósito <span class="time-tag">(0:30 – 1:06 · 86 palabras)</span></h3>
    <div class="speech">
      <p>«Cada capa cumple un rol preciso. Primero, <strong>en la clínica</strong>, visión local limpia vello y reflejos en todos los fototipos, redacta el RUT, interpreta modismos chilenos para la escala de Glasgow y resuelve controles benignos en <strong>GPU local a costo cero en nube</strong>, incluso offline.</p>
      <p>Segundo, solo métricas anónimas viajan a <strong>Microsoft Azure</strong>, donde <strong>GPT-5.5</strong> consulta guías MINSAL sin guardar fichas.</p>
      <p>Y tercero, orquestado con <strong>Google ADK</strong>, en <strong>Google Cloud Santiago</strong> <strong>Gemini 3 Flash</strong> audita casos críticos, releva a Azure si cae y custodia sellos <strong>SHA-256</strong> en Chile.»</p>
    </div>

    <h3>Bloque 3 · Integrante 3 — Evidencia real, costo y cierre <span class="time-tag">(1:06 – 1:38 · 78 palabras)</span></h3>
    <div class="speech">
      <p>«No es una maqueta: desplegamos <strong>33 recursos reales con Terraform</strong>, <strong>Cloud Logging</strong> consultable, <strong>Secret Manager</strong> con mínimo privilegio y bloqueo automático si alguien sube una foto equivocada.</p>
      <p>En nuestra evaluación técnica controlada de <strong>320 casos por 3 corridas</strong> —960 ejecuciones con ruido real y simuladores benignos— logramos <strong>86,7% de exactitud</strong>, <strong>94,6% de sensibilidad crítica</strong> y <strong>100% de protección de RUT y Prompt Injection</strong>, proyectando menos de <strong>7 pesos chilenos</strong> por caso cloud.</p>
      <p>Los esperamos en el stand para cortar Azure en vivo. Muchas gracias.»</p>
    </div>

    <div class="note warn">
      <strong>Plan B de emergencia (si el cronómetro llega apretado al Bloque 3):</strong>
      <ul>
        <li><strong>Si Integrante 3 toma el micrófono pasado el <code>1:25</code>:</strong> omitir la lista de Terraform/Logging/Secret Manager y decir directo (15 segundos limpios): <em>«Desplegamos 33 recursos reales en Azure y GCP. En 320 casos por 3 corridas logramos 86,7% de exactitud, 94,6% de sensibilidad crítica y menos de 7 pesos proyectados por consulta. Los esperamos en el stand para cortar Azure en vivo. Muchas gracias.»</em></li>
        <li><strong>Qué evitar siempre en el escenario:</strong> nunca decir <em>"100% de precisión clínica"</em>, nunca decir <em>"reemplaza al dermatólogo"</em> ni leer la lámina dándole la espalda al jurado.</li>
      </ul>
    </div>
  </div>

  <!-- ==================== SECCIÓN 4: 16 PREGUNTAS Y RESPUESTAS ==================== -->
  <div class="page-break"></div>
  <h2>4. Ronda Completa de Preguntas y Respuestas (16 Q&amp;A)</h2>

  <h3>4.1 Estrategia Multi-Cloud, Nubes y Negocio</h3>

  <div class="qa">
    <p class="qa-q"><span>1. Multi-Cloud —</span> ¿Por qué Multi-Cloud + GPU local y no todo en una sola nube?</p>
    <p class="qa-a">Por cuatro razones técnicas medibles, no por capricho: (1) <strong>Privacidad y FinOps en el borde:</strong> procesar imágenes y casos benignos N4 en local reduce el costo a <strong>$0 en tokens cloud</strong> y cumple la Ley 20.584; (2) <strong>Calidad RAG en Azure:</strong> en nuestra evaluación cruzada, Azure GPT-5.5 obtuvo <strong>5.0/5.0</strong> en seguridad y fidelidad RAG con Azure AI Search; (3) <strong>Independencia y velocidad en GCP:</strong> Gemini 3 Flash es <strong>37% más rápido</strong> (9,8 s) y <strong>4,5× más barato</strong> para failover activo y elimina el <em>single-model bias</em> haciendo doble lectura solo en Nivel 1 Rojo; (4) <strong>Soberanía en Chile:</strong> GCP tiene región física en <strong>Santiago (<code>southamerica-west1</code>)</strong> para sellos SHA-256, HL7 FHIR WORM y Cloud KMS.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>2. Jurado AWS —</span> ¿Por qué no usaron AWS? ¿Qué tan difícil sería integrarlo?</p>
    <p class="qa-a">Priorizamos <strong>GCP <code>southamerica-west1</code></strong> porque ofrece región física completa en Santiago de Chile para Firestore/KMS/WORM con latencia local, y <strong>Azure</strong> por AI Foundry (<code>gpt-5.5</code>) + AI Search Free Tier. Sin embargo, diseñamos nuestra capa de inferencia (<code>llm_client.py</code>) y Terraform de forma desacoplada: sumar <strong>AWS Bedrock (Claude)</strong> como anillo adicional o respaldo en <code>sa-east-1</code> toma un módulo Terraform nuevo y ~40 líneas de adaptador HTTP sin tocar la lógica clínica ni el frontend.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>3. Jurado Microsoft —</span> Si ya tienen GPT-5.5 en Azure AI Foundry con 5.0/5, ¿para qué necesitan Gemini en GCP?</p>
    <p class="qa-a">Por dos exigencias críticas en salud: primero, <strong>resiliencia real ante un incidente regional de Azure</strong> sin caer de golpe a un modelo local pequeño; segundo, <strong>auditoría clínica independiente</strong> en Nivel 1 Rojo: nunca conviene que el mismo modelo evalúe sus propias posibles alucinaciones numéricas. Además, al disparar la doble lectura solo en Nivel 1 Rojo (~20–25% de casos), el costo adicional es de apenas ~$0,35 USD cada 1.000 consultas.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>4. FinOps y costos —</span> ¿Cuánto cuesta operar esto para 1 clínica, 10 clínicas y 500 CESFAM?</p>
    <p class="qa-a">Son <strong>proyecciones de capacidad y cuotas de cómputo</strong> (distintas de validación operacional): la visión OpenCV cuesta <strong>$0 en nube</strong> y bajo <strong>FinOps Híbrido</strong> el ~65% de los controles benignos N4 se resuelve en GPU local a <strong>$0 en tokens</strong>. Incluso en el escenario 100% cloud (sin GPU local): <strong>1 clínica (1.000 casos/mes) ≈ $6,90 USD/mes</strong> (&lt;$7 CLP/caso: $6,50 Azure + $0,35 doble lectura GCP + &lt;$0,05 Firestore/WORM + AI Search Free); <strong>10.000 casos/mes ≈ $70 USD/mes</strong>; y <strong>500 CESFAM (100.000 casos/mes) ≈ $765 USD/mes</strong> ($690 tokens + AI Search Basic $75). Con FinOps GPU local, el gasto en tokens cae ~60%.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>5. Escalamiento —</span> ¿Cómo escalan esto de 1 computador a una red nacional de 500 CESFAM?</p>
    <p class="qa-a">El escalamiento es naturalmente horizontal porque la carga pesada (visión OpenCV, DullRazor, anonimización y GPU local N4) corre <strong>distribuida en cada recinto clínico</strong>. La capa cloud es 100% stateless y gestionada/serverless (Azure GlobalStandard, Vertex AI autoscaling, Firestore Native y GCS). Actualizar una guía MINSAL en Azure AI Search actualiza los 500 centros en un solo despliegue, y todo el entorno está empaquetado en <strong>Docker Compose + Terraform</strong>.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>6. Interoperabilidad HIS —</span> ¿Cómo se integra con las fichas clínicas reales de un hospital o CESFAM (MINSAL / Rayen)?</p>
    <p class="qa-a">No reinventamos un formato propietario: cada evaluación se exporta en el estándar internacional de interoperabilidad <strong>HL7 FHIR R4 (<code>DiagnosticReport</code>)</strong> con observaciones estructuradas ABCDE, Glasgow, prioridad y trazabilidad (<code>GET /api/clinical-records/{{id}}/fhir</code>). Eso permite enchufarlo directamente a un bus FHIR hospitalario o a Hospital Digital / Rayen sin alterar el núcleo.</p>
  </div>

  <h3>4.2 Clínica, Privacidad, Casos Borde y Evaluación</h3>

  <div class="qa">
    <p class="qa-q"><span>7. Evaluación 86,7% —</span> ¿Por qué sacaron 86,7% en el evaluador y no 99% o 100%? ¿No es bajo para salud?</p>
    <p class="qa-a">Al contrario: un 100% en un banco sintético sería una trampa tautológica. Incorporamos deliberadamente <strong>variabilidad real inter-operador</strong> al dibujar el recuadro ROI (&sigma; = 1,45%) y <strong>12 simuladores benignos atípicos</strong> (queratosis seborreica pigmentada, angioma trombosado, nevo de Spitz) que ópticamente imitan melanoma. Por eso logramos <strong>86,67% ± 0,65%</strong> (tres corridas distintas: 86,88%, 85,94%, 87,19%), <strong>Kappa ponderado κ<sub>w</sub> = 0,85</strong> y <strong>94,56% de sensibilidad en Nivel 1 Rojo</strong>: la mayoría de los "errores" (8,44%) son <strong>sobre-triaje conservador</strong> —en screening oncológico preferimos derivar un simulador benigno antes que dejar pasar un melanoma real.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>8. Honestidad de alcance —</span> ¿Esto ya está validado clínicamente para diagnosticar pacientes reales?</p>
    <p class="qa-a"><strong>No, y somos muy estrictos en declararlo:</strong> DermaGuard AI es un prototipo de apoyo cuantitativo y priorización evaluado técnicamente sobre casos e imágenes sintéticas controladas. No reemplaza la dermatoscopia presencial ni el criterio médico. Para uso clínico real se requeriría un estudio retrospectivo/prospectivo con comité de ética, dermatólogos y certificación como Software como Dispositivo Médico (SaMD) ante el ISP/MINSAL.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>9. Ley 20.584 y RUT —</span> ¿Qué pasa si un médico escribe el RUT o datos identificables en las notas clínicas?</p>
    <p class="qa-a">Aplicamos defensa en profundidad en el nodo Edge: primero, las fotografías <strong>nunca salen de la clínica</strong>; segundo, el guardrail valida Módulo 11 y reemplaza automáticamente cualquier RUT chileno por <code>[RUT_ANONIMIZADO_LEY_20584]</code> antes de construir el prompt (<strong>100% de eficacia en 320 × 3 corridas</strong>); tercero, Azure es stateless (cero retención) y los sellos de auditoría quedan cifrados con Cloud KMS en Santiago de Chile.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>10. Error humano en captura —</span> ¿Qué pasa si alguien se equivoca de foto, sube un objeto o el recuadro agarra una ceja?</p>
    <p class="qa-a">Lo probamos en la práctica y construimos un <strong>Guardrail Perimetral de Calidad de Imágenes (<code>HTTP 422</code>)</strong> en <code>vision.py</code> que actúa en &lt;10 ms en el borde: (1) el selector de contornos prioriza lesiones compactas e ignora franjas alargadas pegadas al borde como cejas; (2) bloquea fotos sin proporción compatible de piel (calibrado para Fitzpatrick I–VI), sombras gigantes, orientaciones incompatibles (horizontal vs. vertical) o saltos implausibles (&gt;+400%). Detiene el flujo antes de gastar nube o ensuciar Firestore, explica cómo corregirlo y deja un botón de override bajo criterio médico.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>11. Equidad dermatológica —</span> ¿Cómo aseguran que la visión no falle en pieles oscuras (Fitzpatrick V–VI)?</p>
    <p class="qa-a">Nunca usamos umbrales RGB fijos calibrados en piel clara. Muestreamos un <strong>anillo de piel sana circundante del propio paciente</strong>, segmentamos por distancia perceptual relativa <strong>CIE L*a*b* ΔE76</strong> y calculamos el <strong>Individual Typology Angle (<code>ITA°</code>)</strong> para auditar la clasificación de fototipo I–VI, además de limpiar vello (DullRazor) y reflejos de gel/flash antes de medir.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>12. Alucinaciones y Prompt Injection —</span> ¿Cómo evitan que el modelo invente una prioridad o caiga en inyecciones?</p>
    <p class="qa-a">Con separación de poderes: el nivel de prioridad (N1–N4) lo calcula un motor <strong>100% determinista (<code>triage.py</code>)</strong> basado en ABCDE + Escala de Glasgow antes de llamar al LLM. El modelo generativo solo redacta el informe y <strong>no puede rebajar la urgencia</strong>. Además, <code>guardrails.py</code> neutraliza inyecciones clásicas, JSON spoofing y leetspeak antes de la nube (<strong>100% bloqueo</strong>) y GCP Gemini audita los informes Nivel 1 Rojo contra las cifras reales.</p>
  </div>

  <h3>4.3 Ingeniería Cloud, Resiliencia y Criterios de Magíster</h3>

  <div class="qa">
    <p class="qa-q"><span>13. Offline y caída cloud —</span> ¿Qué pasa si se corta internet en una posta rural o se cae Azure en plena consulta?</p>
    <p class="qa-a">Opera nuestra resiliencia de 4 anillos: si falla Azure GPT-5.5 tras 3 reintentos con backoff exponencial, conmuta automáticamente a <strong>GCP Vertex AI Gemini 3 Flash</strong> (Anillo 2); si tampoco hay internet (WAN Off), cae al espejo local <strong>ChromaDB + GPU On-Premise LM Studio/Ollama</strong> (Anillo 3); y en fallo extremo emite un <strong>Reporte Matemático Determinista</strong> (Anillo 4). Todo demostrable en vivo con Chaos Mode.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>14. Logs reales y retries —</span> ¿Tienen observabilidad real en la nube y reintentos probados ante no-respuesta?</p>
    <p class="qa-a">Sí, verificado en vivo (ver <code>docs/evidencia_ejecucion_integral.md</code>): <code>cloud_logging.py</code> envía trazas estructuradas (<code>INFO</code>, <code>WARNING</code>, <code>ERROR</code>) a <strong>Google Cloud Logging</strong> mediante <code>roles/logging.logWriter</code>, con <strong>21 entradas reales consultadas vía <code>gcloud logging read</code></strong> (12 INFO, 5 WARNING, 4 ERROR). Además probamos con timestamps reales: (a) <code>httpx.ReadTimeout</code> ×2 (no-respuesta) → backoff real 0,8 s + 1,6 s → recuperación en intento 3; y (b) HTTP 429 (<code>Retry-After: 1s</code>) + HTTP 503 + <code>ConnectTimeout</code> → failover en vivo a GCP Gemini 3 Flash.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>15. Secretos y mínimo privilegio —</span> ¿Cómo gestionan los secretos y comprueban acceso restringido?</p>
    <p class="qa-a">Aprovisionamos 3 secretos en <strong>GCP Secret Manager (Santiago)</strong> y la Service Account <code>dermaguard-edge-sync</code> con solo 3 roles acotados (<code>aiplatform.user</code>, <code>datastore.user</code>, <code>logging.logWriter</code>, sin Owner ni Editor). En runtime, <code>config.py</code> resuelve <code>AZURE_OPENAI_API_KEY</code> directo desde Secret Manager (<strong>HTTP 200 OK</strong> en <code>dermaguard-azure-openai-key</code> y <code>dermaguard-edge-api-key</code>) y demostramos en vivo <strong>HTTP 403 PERMISSION_DENIED</strong> al intentar leer <code>dermaguard-admin-restricted</code> fuera de su alcance IAM.</p>
  </div>

  <div class="qa">
    <p class="qa-q"><span>16. ADK, NSG y próximos pasos —</span> ¿Cómo comprueban la jerarquía ADK de 3 niveles, las redes NSG y las limitaciones reales?</p>
    <p class="qa-a"><strong>ADK:</strong> usamos el SDK oficial <code>google-adk 2.16.0</code> con 10 agentes en 3 niveles y 12 <code>FunctionTool</code>; cada corrida persiste su árbol completo <code>parent_agent</code> (L1 → L2 → L3) consultable en <code>GET /api/observability-logs/{{trace_id}}</code> (10/10 nodos comprobados en <code>adk-a2c9d6d8</code>). <strong>NSG:</strong> <code>az network nsg show</code> confirma <code>nsg-dermaguard-zerotrust</code> desplegado en <code>eastus2</code> con reglas P100 (Allow Clinic :443), P110 (Outbound :443) y P200 (Deny InternetInbound). <strong>Próximos pasos a producción:</strong> Private Endpoints + Cloud VPN/ExpressRoute sobre las subredes <code>10.10.0.0/16</code> y <code>10.20.0.0/16</code>, SSO institucional OIDC/SAML y validación clínica formal ISP/MINSAL.</p>
  </div>

</body>
</html>
"""


def _render_pdf(html_path: str, pdf_path: str) -> None:
    edge_candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    browser = next((p for p in edge_candidates if os.path.exists(p)), None)
    if not browser:
        raise RuntimeError("No se encontró Edge/Chrome para renderizar el PDF.")

    file_url = "file:///" + os.path.abspath(html_path).replace("\\", "/")
    with tempfile.TemporaryDirectory() as user_data_dir:
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--allow-file-access-from-files",
            f"--user-data-dir={user_data_dir}",
            "--virtual-time-budget=5000",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            file_url,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode != 0 or not os.path.exists(pdf_path):
            raise RuntimeError(f"Error al generar PDF: {res.stderr or res.stdout}")


def main() -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)
    html_path = os.path.join(DOCS_DIR, "manual_completo_feria_dermaguard.html")
    pdf_path = os.path.join(DOCS_DIR, "manual_completo_feria_dermaguard.pdf")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(_build_manual_html())

    _render_pdf(html_path, pdf_path)
    size = os.path.getsize(pdf_path)
    print(f"HTML manual generado: {html_path}")
    print(f"PDF manual generado: {pdf_path} ({size:,} bytes)")


if __name__ == "__main__":
    main()
