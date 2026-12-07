"""
Generador de Lámina Única Horizontal 16:9 para Pitch de 2 Minutos — DermaGuard AI.
=================================================================================
Mantiene identidad visual exacta del póster editorial suizo A0 (papel algodón
#F6F5F0, Fraunces serif + Plus Jakarta Sans + IBM Plex Mono, ilustración
dermatoscópica a medida fundida sin bordes, escudo UAI + FIC oficial y QR).

Produce:
  * docs/lamina_pitch_dermaguard.html (fuente editable 1920 × 1080)
  * docs/lamina_pitch_dermaguard.pdf  (PDF vectorial 16:9 exacto 338.67 × 190.5 mm)
  * docs/lamina_pitch_dermaguard.png  (PNG 4K 3840 × 2160 listo para PPTX / Slides)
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


def _read_qr_svg() -> str:
    path = os.path.join(ASSETS_DIR, "qr_github.svg")
    with open(path, "r", encoding="utf-8") as f:
        text = f.read().strip()
    if text.startswith("<?xml"):
        text = text.split("?>", 1)[1].strip()
    return text.replace(
        'width="296" height="296"',
        'viewBox="0 0 296 296" style="width:100%;height:100%;display:block;"',
    )


def _build_slide_html() -> str:
    uai_logo_uri = _file_data_uri(os.path.join(ASSETS_DIR, "uai_fic_official_logo_8x.png"), "image/png")
    hero_art_uri = _file_data_uri(os.path.join(ASSETS_DIR, "editorial_hero.jpg"), "image/jpeg")
    qr_svg = _read_qr_svg()

    return rf"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<title>DermaGuard AI — Lámina Pitch 2 Minutos (Feria UAI)</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,700;0,9..144,800;1,9..144,400;1,9..144,500&family=IBM+Plex+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<style>
  /* 16:9 Widescreen PowerPoint/Auditorium exacto: 338.67mm x 190.5mm (13.333in x 7.5in) */
  @page {{
    size: 338.67mm 190.5mm;
    margin: 0;
  }}

  :root {{
    --paper: #f6f5f0;
    --paper-light: #fbfaf7;
    --ink: #0f222d;
    --ink-soft: #364954;
    --muted: #647480;
    --rule: rgba(15, 34, 45, 0.16);
    --rule-strong: #0f222d;
    --teal: #0d6e6e;
    --azure: #155e95;
    --gcp: #1b6b45;
    --crimson: #b42318;
  }}

  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}

  html, body {{
    width: 1920px;
    height: 1080px;
    background: var(--paper);
    color: var(--ink);
    font-family: "Plus Jakarta Sans", "Segoe UI", sans-serif;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
    overflow: hidden;
  }}

  /* 338.67mm @ 96dpi = 1280px -> scale(0.6666667) ajusta 1920x1080 exacto a 1 hoja 16:9 */
  @media print {{
    html, body {{
      width: 338.67mm;
      height: 190.5mm;
      overflow: hidden;
    }}
    .slide {{
      transform: scale(0.6666667);
      transform-origin: top left;
    }}
  }}

  .slide {{
    width: 1920px;
    height: 1080px;
    background: var(--paper);
    padding: 46px 72px 38px 72px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    position: relative;
  }}

  .slide::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 9px;
    background: var(--ink);
  }}

  /* ==================== 1. TOP FOLIO ==================== */
  .top-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 16px;
    border-bottom: 2px solid var(--rule-strong);
  }}

  .top-left {{
    display: flex;
    align-items: baseline;
    gap: 24px;
  }}

  .kicker {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--teal);
  }}

  .team {{
    font-size: 16px;
    font-weight: 600;
    color: var(--ink-soft);
  }}

  .uai-crest {{
    height: 54px;
    width: auto;
    display: block;
    mix-blend-mode: multiply;
  }}

  /* ==================== 2. HERO ROW ==================== */
  .hero-row {{
    display: grid;
    grid-template-columns: 1.32fr 0.68fr;
    gap: 44px;
    align-items: center;
    padding: 18px 0 18px 0;
  }}

  .hero-copy {{
    display: flex;
    flex-direction: column;
    gap: 16px;
  }}

  .eyebrow {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--crimson);
  }}

  .title {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 108px;
    font-weight: 700;
    line-height: 0.92;
    letter-spacing: -0.035em;
    color: var(--ink);
  }}

  .title em {{
    font-style: italic;
    font-weight: 500;
    color: var(--teal);
  }}

  .subtitle {{
    font-size: 30px;
    line-height: 1.32;
    color: var(--ink-soft);
    max-width: 1060px;
  }}

  .subtitle strong {{
    color: var(--ink);
    font-weight: 700;
  }}

  .hero-art {{
    display: flex;
    justify-content: flex-end;
    align-items: center;
  }}

  .hero-art img {{
    width: 470px;
    height: auto;
    display: block;
    filter: brightness(1.048) contrast(1.055);
    mix-blend-mode: multiply;
    -webkit-mask-image: radial-gradient(ellipse 96% 94% at 50% 50%, #000 76%, transparent 100%);
    mask-image: radial-gradient(ellipse 96% 94% at 50% 50%, #000 76%, transparent 100%);
  }}

  /* ==================== 3. CLEAN 3-CLOUD FLOW ==================== */
  .flow-band {{
    padding: 16px 0;
    border-top: 1px solid var(--rule);
    border-bottom: 1px solid var(--rule);
  }}

  /* ==================== 4. BOTTOM KPI STRIP + QR ==================== */
  .bottom-row {{
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 44px;
    align-items: center;
    padding-top: 14px;
  }}

  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
  }}

  .kpi {{
    padding-right: 26px;
  }}

  .kpi + .kpi {{
    padding-left: 26px;
    border-left: 1px solid var(--rule);
  }}

  .kpi-val {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 56px;
    font-weight: 700;
    line-height: 0.96;
    letter-spacing: -0.03em;
    color: var(--ink);
  }}

  .kpi-val.teal {{ color: var(--teal); }}
  .kpi-val.crimson {{ color: var(--crimson); }}
  .kpi-val.azure {{ color: var(--azure); }}

  .kpi-unit {{
    font-size: 32px;
    font-weight: 500;
    margin-left: 4px;
  }}

  .kpi-lbl {{
    font-size: 16px;
    font-weight: 800;
    color: var(--ink);
    margin-top: 8px;
  }}

  .kpi-sub {{
    font-size: 13.5px;
    color: var(--muted);
    margin-top: 3px;
    line-height: 1.35;
  }}

  .qr-side {{
    display: flex;
    align-items: center;
    gap: 18px;
    padding-left: 30px;
    border-left: 1.5px solid var(--rule-strong);
  }}

  .qr-box {{
    width: 112px;
    height: 112px;
    padding: 5px;
    border: 1.2px solid var(--ink);
    background: #ffffff;
    mix-blend-mode: multiply;
    flex-shrink: 0;
  }}

  .qr-meta {{
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}

  .qr-title {{
    font-size: 14.5px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink);
  }}

  .qr-desc {{
    font-size: 13px;
    color: var(--ink-soft);
    max-width: 210px;
    line-height: 1.36;
  }}

  .qr-url {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    color: var(--teal);
  }}

  .footnote {{
    margin-top: 10px;
    font-size: 12.5px;
    color: var(--muted);
    font-style: italic;
  }}
</style>
</head>
<body>
  <main class="slide">
    <!-- 1. TOP FOLIO -->
    <header class="top-bar">
      <div class="top-left">
        <span class="kicker">TICS867 · IA MultiCloud · Feria de Proyectos 2026</span>
        <span class="team">Agustín Zapata &nbsp;·&nbsp; Pietroangelo Zancudi &nbsp;·&nbsp; Tomás Calquín</span>
      </div>
      <img class="uai-crest" src="{uai_logo_uri}" alt="Universidad Adolfo Ibáñez — Facultad de Ingeniería y Ciencias" />
    </header>

    <!-- 2. HERO ROW -->
    <section class="hero-row">
      <div class="hero-copy">
        <span class="eyebrow">Detección temprana de melanoma · Privacidad Biométrica Ley 20.584</span>
        <h1 class="title">DermaGuard <em>AI</em></h1>
        <p class="subtitle">
          Apoyo dermatoscópico bi-temporal (T0 → T1) híbrido y Multi-Cloud — <strong>sin que fotos ni RUT del paciente salgan de la clínica.</strong>
        </p>
      </div>
      <div class="hero-art">
        <img src="{hero_art_uri}" alt="Ilustración dermatoscópica bi-temporal DermaGuard AI" />
      </div>
    </section>

    <!-- 3. THREE-CLOUD HORIZONTAL FLOW -->
    <section class="flow-band">
      <svg viewBox="0 0 1776 238" width="1776" height="238" style="display:block;width:100%;height:238px;" xmlns="http://www.w3.org/2000/svg" font-family="'Plus Jakarta Sans', 'Segoe UI', sans-serif">
        <defs>
          <marker id="a-ink" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
            <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0f222d"/>
          </marker>
          <marker id="a-crimson" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
            <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#b42318"/>
          </marker>
          <marker id="a-teal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
            <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0d6e6e"/>
          </marker>
        </defs>

        <!-- 01 EDGE -->
        <rect x="0" y="0" width="510" height="192" fill="#fbfaf7" stroke="#0f222d" stroke-width="1.8"/>
        <rect x="0" y="0" width="510" height="48" fill="#0f222d"/>
        <text x="24" y="30" font-size="16" font-weight="800" letter-spacing="1.2" fill="#f6f5f0">01 · EN LA CLÍNICA</text>
        <text x="486" y="30" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="12.5" fill="#99f6e4">EDGE + GPU LOCAL</text>
        <text x="24" y="84" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#b42318">0 FOTOS NI RUT SALEN · FINOPS GPU + OFFLINE</text>
        <text x="24" y="116" font-size="18" font-weight="800" fill="#0f222d">Visión ABCDE + NLP chileno + Guardrails</text>
        <text x="24" y="145" font-size="14.5" fill="#364954">Filtra vello/brillo (Fitzpatrick I–VI), redacta RUT,</text>
        <text x="24" y="168" font-size="14.5" fill="#364954">entiende modismos APS y resuelve N4 en GPU local.</text>

        <!-- GATE 1 -->
        <line x1="566" y1="0" x2="566" y2="230" stroke="#0d6e6e" stroke-width="1.8" stroke-dasharray="6 5"/>
        <line x1="510" y1="106" x2="620" y2="106" stroke="#0f222d" stroke-width="2.6" marker-end="url(#a-ink)"/>
        <rect x="520" y="36" width="92" height="52" fill="#f6f5f0"/>
        <text x="566" y="57" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#0d6e6e">SOLO JSON</text>
        <text x="566" y="76" text-anchor="middle" font-size="13" font-weight="700" fill="#0f222d">Anónimo</text>

        <!-- 02 AZURE -->
        <rect x="633" y="0" width="510" height="192" fill="#fbfaf7" stroke="#155e95" stroke-width="1.8"/>
        <rect x="633" y="0" width="510" height="48" fill="#155e95"/>
        <text x="657" y="30" font-size="16" font-weight="800" letter-spacing="1.2" fill="#ffffff">02 · MICROSOFT AZURE</text>
        <text x="1119" y="30" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#dbeafe">STATELESS</text>
        <text x="657" y="84" font-family="'IBM Plex Mono', monospace" font-size="12.5" font-weight="700" fill="#155e95">GPT-5.5 + AZURE AI SEARCH (GUÍAS MINSAL)</text>
        <text x="657" y="116" font-size="18.5" font-weight="800" fill="#0f222d">Síntesis clínica sin retención de fichas</text>
        <text x="657" y="145" font-size="15" fill="#364954">Consulta protocolos oficiales con RAG híbrido</text>
        <text x="657" y="168" font-size="15" fill="#364954">y redacta informe médico listo para interconsulta.</text>

        <!-- GATE 2 -->
        <line x1="1143" y1="106" x2="1253" y2="106" stroke="#b42318" stroke-width="2.6" marker-end="url(#a-crimson)"/>
        <rect x="1150" y="42" width="98" height="50" fill="#fdf2f2" stroke="#b42318" stroke-width="1.3"/>
        <text x="1199" y="63" text-anchor="middle" font-size="12.5" font-weight="800" fill="#b42318">2ª Opinión</text>
        <text x="1199" y="81" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="11.5" font-weight="700" fill="#b42318">Nivel 1 Rojo</text>

        <!-- 03 GCP CHILE -->
        <rect x="1266" y="0" width="510" height="192" fill="#fbfaf7" stroke="#1b6b45" stroke-width="1.8"/>
        <rect x="1266" y="0" width="510" height="48" fill="#1b6b45"/>
        <text x="1290" y="30" font-size="16" font-weight="800" letter-spacing="1.2" fill="#ffffff">03 · GOOGLE CLOUD</text>
        <text x="1752" y="30" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#dcfce7">SANTIAGO, CL</text>
        <text x="1290" y="84" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#1b6b45">GOOGLE ADK · GEMINI 3 · KMS WORM · LOGGING</text>
        <text x="1290" y="116" font-size="18.5" font-weight="800" fill="#0f222d">Respaldo activo y custodia en Chile</text>
        <text x="1290" y="145" font-size="15" fill="#364954">Audita casos críticos, releva a Azure si cae y guarda</text>
        <text x="1290" y="168" font-size="15" fill="#364954">sellos SHA-256 + HL7 FHIR cifrados en Santiago.</text>

        <!-- LOWER FAILOVER LINE -->
        <path d="M 255 192 L 255 224 L 1521 224 L 1521 200" fill="none" stroke="#0d6e6e" stroke-width="2" stroke-dasharray="6 4" marker-end="url(#a-teal)"/>
        <rect x="630" y="210" width="516" height="24" fill="#f6f5f0"/>
        <text x="888" y="227" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="13" font-weight="700" fill="#0d6e6e">Failover Automático (4 Anillos) · Auditoría SHA-256 en Santiago</text>
      </svg>
    </section>

    <!-- 4. BOTTOM METRICS + QR -->
    <section>
      <div class="bottom-row">
        <div class="kpi-grid">
          <div class="kpi">
            <div class="kpi-val teal">0<span class="kpi-unit">fotos</span></div>
            <div class="kpi-lbl">Privacidad en el borde</div>
            <div class="kpi-sub">0 fotos y 100% redacción de RUT (Ley 20.584).</div>
          </div>
          <div class="kpi">
            <div class="kpi-val crimson">86.7<span class="kpi-unit">%</span></div>
            <div class="kpi-lbl">Exactitud en 320 × 3*</div>
            <div class="kpi-sub">Sens. crítica 94.6% · κ = 0.85 · 3 corridas (85.9%–87.2%).</div>
          </div>
          <div class="kpi">
            <div class="kpi-val azure">33</div>
            <div class="kpi-lbl">Recursos Terraform reales</div>
            <div class="kpi-sub">Azure + GCP Santiago · Google ADK, Logging y Secretos.</div>
          </div>
          <div class="kpi">
            <div class="kpi-val">&lt; $7<span class="kpi-unit">CLP</span></div>
            <div class="kpi-lbl">Costo proyectado / caso</div>
            <div class="kpi-sub">~$6.90 USD / 1.000 nube · $0 tokens en GPU local (FinOps).</div>
          </div>
        </div>

        <div class="qr-side">
          <div class="qr-box">{qr_svg}</div>
          <div class="qr-meta">
            <span class="qr-title">Demo &amp; Terraform</span>
            <span class="qr-desc">En el stand: FinOps GPU, Chaos Mode y Tamper Test.</span>
            <span class="qr-url">github.com/Azekk1/<br/>Proyecto-1-IA-Multicloud</span>
          </div>
        </div>
      </div>

      <p class="footnote">
        * Validación técnica sobre 320 casos sintéticos × 3 corridas (960 evaluaciones con simuladores benignos y ruido ROI inter-operador; 100% bloqueo Prompt Injection y anonimización RUT) y proyección de cómputo; no constituye validación de eficacia clínica real.
      </p>
    </section>
  </main>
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


def build_pitch_slide() -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)
    html_path = os.path.join(DOCS_DIR, "lamina_pitch_dermaguard.html")
    pdf_path = os.path.join(DOCS_DIR, "lamina_pitch_dermaguard.pdf")
    png_path = os.path.join(DOCS_DIR, "lamina_pitch_dermaguard.png")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(_build_slide_html())
    print(f"HTML slide generado: {html_path}")

    edge = _find_edge_binary()
    file_url = "file:///" + html_path.replace("\\", "/")

    with tempfile.TemporaryDirectory(prefix="dermaguard_slide_pdf_") as tmp_pdf:
        subprocess.run(
            [
                edge,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--virtual-time-budget=5000",
                f"--user-data-dir={tmp_pdf}",
                "--no-pdf-header-footer",
                "--print-to-pdf-no-header",
                f"--print-to-pdf={pdf_path}",
                file_url,
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        print(f"PDF 16:9 generado: {pdf_path} ({os.path.getsize(pdf_path):,} bytes)")

    with tempfile.TemporaryDirectory(prefix="dermaguard_slide_png_") as tmp_png:
        subprocess.run(
            [
                edge,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--virtual-time-budget=5000",
                f"--user-data-dir={tmp_png}",
                "--window-size=1920,1080",
                "--force-device-scale-factor=2",
                "--hide-scrollbars",
                f"--screenshot={png_path}",
                file_url,
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        print(f"PNG 4K 16:9 generado: {png_path} ({os.path.getsize(png_path):,} bytes)")


if __name__ == "__main__":
    build_pitch_slide()
