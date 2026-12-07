"""
Generador de Póster Editorial Suizo A0 Vertical (841 × 1189 mm) — DermaGuard AI.
=================================================================================
Versión de exhibición para Feria de Proyectos UAI: diseño limpio, general y de
alto impacto visual (papel algodón cálido #F6F5F0, tipografía serif Fraunces +
Plus Jakarta Sans + IBM Plex Mono, ilustración científica a medida fundida en el
papel, flujo Multi-Cloud de lectura rápida a 3 metros y llamados a la demo en vivo).

Produce:
  * docs/poster_a0_dermaguard.html (fuente editable autocontenida)
  * docs/poster_a0_dermaguard.pdf  (PDF vectorial A0 exacto 841 × 1189 mm)
  * docs/poster_a0_dermaguard.png  (PNG alta resolución 3364 × 4756 px)
"""

import base64
import os
import subprocess
import tempfile

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCS_DIR = os.path.join(ROOT_DIR, "docs")
ASSETS_DIR = os.path.join(DOCS_DIR, "poster_assets")
UAI_PDF_SRC = (
    r"C:\Users\Tomas\.gemini\antigravity\brain\aff08df5-b9f6-431a-a964-df87d33e47ed"
    r"\.user_uploaded\media_1794311587953_8c7f5f25.pdf"
)


def _file_data_uri(path: str, mime: str) -> str:
    with open(path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode('ascii')}"


def _ensure_highres_uai_logo() -> str:
    os.makedirs(ASSETS_DIR, exist_ok=True)
    logo_path = os.path.join(ASSETS_DIR, "uai_fic_official_logo_8x.png")
    if not os.path.exists(logo_path) and os.path.exists(UAI_PDF_SRC):
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(UAI_PDF_SRC)
        pil = doc[0].render(scale=8.0).to_pil()
        w, h = pil.size
        crop = pil.crop((int(w * 0.752), int(h * 0.042), int(w * 0.970), int(h * 0.145)))
        crop.save(logo_path)
    return _file_data_uri(logo_path, "image/png")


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


def _build_poster_html() -> str:
    uai_logo_uri = _ensure_highres_uai_logo()
    hero_art_uri = _file_data_uri(os.path.join(ASSETS_DIR, "editorial_hero.jpg"), "image/jpeg")
    qr_svg = _read_qr_svg()

    return rf"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<title>DermaGuard AI — Póster A0 Feria de Proyectos UAI</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,700;0,9..144,800;1,9..144,400;1,9..144,500&family=IBM+Plex+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<style>
  @page {{
    size: 841mm 1189mm;
    margin: 0;
  }}

  :root {{
    --paper: #f6f5f0;
    --paper-deep: #eceae1;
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
    width: 1682px;
    height: 2378px;
    background: var(--paper);
    color: var(--ink);
    font-family: "Plus Jakarta Sans", "Segoe UI", sans-serif;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
    overflow: hidden;
  }}

  /* Escala exacta edge-to-edge a hoja ISO A0 (841mm x 1189mm @ 96dpi) */
  @media print {{
    html, body {{
      width: 841mm;
      height: 1189mm;
      overflow: hidden;
    }}
    .sheet {{
      transform: scale(1.8897638);
      transform-origin: top left;
    }}
  }}

  .sheet {{
    width: 1682px;
    height: 2378px;
    background: var(--paper);
    padding: 56px 76px 48px 76px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    position: relative;
  }}

  .sheet::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 10px;
    background: var(--ink);
  }}

  /* ==================== 1. FOLIO BAR ==================== */
  .folio-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 22px;
    border-bottom: 2px solid var(--rule-strong);
  }}

  .folio-meta {{
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}

  .folio-kicker {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 14px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--teal);
  }}

  .folio-sub {{
    font-size: 15.5px;
    color: var(--ink-soft);
    font-weight: 500;
  }}

  .uai-crest {{
    height: 74px;
    width: auto;
    display: block;
    mix-blend-mode: multiply;
  }}

  /* ==================== 2. MONUMENTAL EDITORIAL HERO ==================== */
  .hero-spread {{
    display: grid;
    grid-template-columns: 1.04fr 0.96fr;
    gap: 54px;
    align-items: center;
    padding: 26px 0 28px 0;
    border-bottom: 1px solid var(--rule);
  }}

  .hero-left {{
    display: flex;
    flex-direction: column;
    gap: 28px;
  }}

  .hero-eyebrow {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 13.5px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--crimson);
  }}

  .hero-title {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 122px;
    font-weight: 700;
    line-height: 0.92;
    letter-spacing: -0.035em;
    color: var(--ink);
  }}

  .hero-title em {{
    font-style: italic;
    font-weight: 500;
    color: var(--teal);
  }}

  .hero-thesis {{
    font-size: 30px;
    line-height: 1.38;
    font-weight: 400;
    color: var(--ink-soft);
    max-width: 740px;
  }}

  .hero-thesis strong {{
    color: var(--ink);
    font-weight: 700;
  }}

  .hero-authors {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    padding-top: 22px;
    border-top: 1px solid var(--rule);
  }}

  .authors-names {{
    font-size: 18px;
    font-weight: 700;
    color: var(--ink);
    letter-spacing: -0.01em;
  }}

  .authors-loc {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 13px;
    color: var(--muted);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }}

  .hero-visual {{
    display: flex;
    flex-direction: column;
    align-items: center;
  }}

  .hero-art-wrap {{
    width: 100%;
  }}

  .hero-art-wrap img {{
    width: 100%;
    height: auto;
    display: block;
    filter: brightness(1.048) contrast(1.055);
    mix-blend-mode: multiply;
    -webkit-mask-image: radial-gradient(ellipse 96% 94% at 50% 50%, #000 76%, transparent 100%);
    mask-image: radial-gradient(ellipse 96% 94% at 50% 50%, #000 76%, transparent 100%);
  }}

  .art-caption {{
    width: 100%;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 16px;
    white-space: nowrap;
    padding-top: 12px;
    border-top: 1px solid var(--rule);
    font-size: 13px;
    color: var(--muted);
  }}

  .art-caption strong {{
    font-family: "IBM Plex Mono", monospace;
    color: var(--ink);
    font-weight: 600;
    font-size: 12.5px;
    letter-spacing: 0.06em;
  }}

  /* ==================== 3. THREE BIG IMPACT PILLARS ==================== */
  .pillars-band {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    padding: 26px 0;
    border-bottom: 1px solid var(--rule);
  }}

  .pillar {{
    padding-right: 36px;
  }}

  .pillar + .pillar {{
    padding-left: 38px;
    border-left: 1px solid var(--rule);
  }}

  .pillar-num {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 74px;
    font-weight: 700;
    line-height: 0.96;
    letter-spacing: -0.03em;
    color: var(--ink);
  }}

  .pillar-num.teal {{ color: var(--teal); }}
  .pillar-num.crimson {{ color: var(--crimson); }}

  .pillar-unit {{
    font-size: 46px;
    font-weight: 500;
    margin-left: 6px;
  }}

  .pillar-title {{
    font-size: 19px;
    font-weight: 800;
    color: var(--ink);
    margin-top: 12px;
  }}

  .pillar-desc {{
    font-size: 15.5px;
    line-height: 1.46;
    color: var(--ink-soft);
    margin-top: 6px;
  }}

  /* ==================== SECTION HEADERS ==================== */
  .chapter-head {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    padding-bottom: 12px;
    margin-bottom: 26px;
    border-bottom: 1.8px solid var(--rule-strong);
  }}

  .chapter-title {{
    display: flex;
    align-items: baseline;
    gap: 16px;
  }}

  .chapter-roman {{
    font-family: "Fraunces", Georgia, serif;
    font-style: italic;
    font-size: 28px;
    font-weight: 500;
    color: var(--teal);
  }}

  .chapter-name {{
    font-size: 20px;
    font-weight: 800;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--ink);
  }}

  .chapter-aside {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 13.5px;
    color: var(--muted);
  }}

  /* ==================== 4. CLEAN MULTI-CLOUD ARCHITECTURE ==================== */
  .arch-chapter {{
    padding: 24px 0 26px 0;
    border-bottom: 1px solid var(--rule);
  }}

  .arch-svg-wrap {{
    width: 100%;
  }}

  /* ==================== 5. LOWER TWO-COLUMN SPREAD ==================== */
  .lower-spread {{
    display: grid;
    grid-template-columns: 1.02fr 0.98fr;
    gap: 54px;
    padding: 26px 0 26px 0;
    border-bottom: 2px solid var(--rule-strong);
  }}

  .lower-right {{
    padding-left: 50px;
    border-left: 1px solid var(--rule);
  }}

  .chart-intro {{
    font-size: 15.5px;
    line-height: 1.45;
    color: var(--ink-soft);
    margin-bottom: 20px;
  }}

  .chart-intro strong {{
    color: var(--ink);
  }}

  .bench-summary {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
    padding-top: 20px;
    margin-top: 16px;
    border-top: 1px solid var(--rule);
  }}

  .bs-val {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 40px;
    font-weight: 700;
    line-height: 1;
    color: var(--ink);
  }}

  .bs-val.crimson {{ color: var(--crimson); }}
  .bs-val.teal {{ color: var(--teal); }}

  .bs-lbl {{
    font-size: 14px;
    font-weight: 700;
    color: var(--ink);
    margin-top: 6px;
  }}

  .bs-sub {{
    font-size: 13px;
    color: var(--muted);
    margin-top: 2px;
    line-height: 1.35;
  }}

  .scope-note {{
    margin-top: 16px;
    font-size: 12.8px;
    line-height: 1.44;
    color: var(--muted);
    font-style: italic;
  }}

  /* Right Column: Interactive Booth Demo Invitations */
  .demo-list {{
    display: flex;
    flex-direction: column;
  }}

  .demo-row {{
    display: grid;
    grid-template-columns: 54px 1fr;
    gap: 18px;
    align-items: baseline;
    padding: 20px 0;
    border-bottom: 1px solid var(--rule);
  }}

  .demo-row:first-child {{
    padding-top: 4px;
  }}

  .demo-row:last-child {{
    border-bottom: none;
    padding-bottom: 0;
  }}

  .demo-idx {{
    font-family: "Fraunces", Georgia, serif;
    font-style: italic;
    font-size: 32px;
    color: var(--teal);
  }}

  .demo-idx.crimson {{ color: var(--crimson); }}

  .demo-copy h4 {{
    font-size: 19px;
    font-weight: 800;
    color: var(--ink);
    margin-bottom: 6px;
  }}

  .demo-copy p {{
    font-size: 15.5px;
    line-height: 1.48;
    color: var(--ink-soft);
  }}

  /* ==================== 6. COLOPHON FOOTER ==================== */
  .colophon {{
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 44px;
    align-items: center;
    padding-top: 26px;
  }}

  .colophon-quote {{
    font-family: "Fraunces", Georgia, serif;
    font-style: italic;
    font-size: 25px;
    line-height: 1.38;
    color: var(--ink);
    max-width: 980px;
    margin-bottom: 12px;
  }}

  .colophon-legal {{
    font-size: 13.5px;
    color: var(--muted);
    line-height: 1.45;
  }}

  .qr-colophon {{
    display: flex;
    align-items: center;
    gap: 20px;
    padding-left: 34px;
    border-left: 1px solid var(--rule);
  }}

  .qr-box {{
    width: 126px;
    height: 126px;
    padding: 6px;
    border: 1.2px solid var(--ink);
    background: #ffffff;
    mix-blend-mode: multiply;
    flex-shrink: 0;
  }}

  .qr-copy {{
    display: flex;
    flex-direction: column;
    gap: 5px;
  }}

  .qr-title {{
    font-size: 15px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink);
  }}

  .qr-desc {{
    font-size: 13.5px;
    color: var(--ink-soft);
    max-width: 245px;
    line-height: 1.4;
  }}

  .qr-link {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 12.5px;
    font-weight: 600;
    color: var(--teal);
    margin-top: 2px;
  }}
</style>
</head>
<body>
  <main class="sheet">
    <!-- ==================== 1. FOLIO BAR ==================== -->
    <header class="folio-bar">
      <div class="folio-meta">
        <span class="folio-kicker">TICS867 · IA MultiCloud · Feria de Proyectos 2026</span>
        <span class="folio-sub">Salud Digital · Privacidad Biométrica Ley 20.584 · Arquitectura Híbrida &amp; Multi-Cloud</span>
      </div>
      <img class="uai-crest" src="{uai_logo_uri}" alt="Universidad Adolfo Ibáñez — Facultad de Ingeniería y Ciencias" />
    </header>

    <!-- ==================== 2. HERO SPREAD ==================== -->
    <section class="hero-spread">
      <div class="hero-left">
        <span class="hero-eyebrow">Detección temprana · Melanoma cutáneo en Chile</span>
        <h1 class="hero-title">DermaGuard <em>AI</em></h1>
        <p class="hero-thesis">
          Apoyo inteligente para detectar cambios sospechosos en lesiones cutáneas a tiempo — <strong>sin que una sola fotografía del paciente salga de la clínica.</strong>
        </p>

        <div class="hero-authors">
          <span class="authors-names">Agustín Zapata &nbsp;·&nbsp; Pietroangelo Zancudi &nbsp;·&nbsp; Tomás Calquín</span>
          <span class="authors-loc">Santiago · Dic 2026</span>
        </div>
      </div>

      <figure class="hero-visual">
        <div class="hero-art-wrap">
          <img src="{hero_art_uri}" alt="Ilustración científica de comparación dermatoscópica bi-temporal" />
        </div>
        <figcaption class="art-caption">
          <strong>FIG. 01 · SEGUIMIENTO BI-TEMPORAL T0 → T1</strong>
          <span>Análisis morfológico ABCDE en el borde</span>
        </figcaption>
      </figure>
    </section>

    <!-- ==================== 3. THREE BIG PILLARS ==================== -->
    <section class="pillars-band">
      <div class="pillar">
        <div class="pillar-num teal">0<span class="pillar-unit">fotos</span></div>
        <div class="pillar-title">Privacidad desde el diseño</div>
        <p class="pillar-desc">Ni fotografías ni RUT salen de la clínica; la visión local y la anonimización ocurren en el borde (Ley 20.584).</p>
      </div>
      <div class="pillar">
        <div class="pillar-num">2<span class="pillar-unit">nubes</span></div>
        <div class="pillar-title">Multi-Cloud + GPU local</div>
        <p class="pillar-desc">Combina GPU on-premise (FinOps), Microsoft Azure y Google Cloud Santiago, con respaldo offline para postas rurales.</p>
      </div>
      <div class="pillar">
        <div class="pillar-num crimson">&lt; $7<span class="pillar-unit">CLP</span></div>
        <div class="pillar-title">Costo proyectado por caso</div>
        <p class="pillar-desc">Proyección de cómputo de ~$6.90 USD / 1.000 casos en nube y $0 en tokens cloud para controles benignos en GPU local.</p>
      </div>
    </section>

    <!-- ==================== 4. CLEAN 3-CLOUD FLOW ==================== -->
    <section class="arch-chapter">
      <div class="chapter-head">
        <div class="chapter-title">
          <span class="chapter-roman">I.</span>
          <h2 class="chapter-name">Cómo funciona la arquitectura Híbrida Multi-Cloud</h2>
        </div>
        <span class="chapter-aside">Clínica + GPU Local &nbsp;→&nbsp; Microsoft Azure &nbsp;→&nbsp; Google Cloud Chile</span>
      </div>

      <div class="arch-svg-wrap">
        <svg viewBox="0 0 1530 404" width="1530" height="404" style="display:block;width:100%;height:auto;" xmlns="http://www.w3.org/2000/svg" font-family="'Plus Jakarta Sans', 'Segoe UI', sans-serif">
          <defs>
            <marker id="m-ink" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0f222d"/>
            </marker>
            <marker id="m-crimson" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#b42318"/>
            </marker>
            <marker id="m-teal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0d6e6e"/>
            </marker>
          </defs>

          <!-- ===== 01: EN LA CLÍNICA ===== -->
          <rect x="0" y="0" width="440" height="338" fill="#fbfaf7" stroke="#0f222d" stroke-width="1.8"/>
          <rect x="0" y="0" width="440" height="54" fill="#0f222d"/>
          <text x="26" y="34" font-size="16" font-weight="800" letter-spacing="1.2" fill="#f6f5f0">01 · EN LA CLÍNICA</text>
          <text x="414" y="34" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="12.5" fill="#99f6e4">EDGE + GPU LOCAL</text>

          <text x="26" y="92" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#b42318">LEY 20.584 · 0 FOTOS NI RUT SALEN</text>
          <line x1="26" y1="106" x2="414" y2="106" stroke="rgba(15,34,45,0.16)" stroke-width="1"/>

          <text x="26" y="140" font-size="17.5" font-weight="800" fill="#0d6e6e">Visión local + NLP chileno APS</text>
          <text x="26" y="166" font-size="14.2" fill="#364954">Filtra vello/brillo (Fitzpatrick I–VI), redacta</text>
          <text x="26" y="187" font-size="14.2" fill="#364954">RUT, entiende modismos y detecta contradicciones.</text>

          <line x1="26" y1="212" x2="414" y2="212" stroke="rgba(15,34,45,0.12)" stroke-width="1"/>

          <text x="26" y="245" font-size="17.5" font-weight="800" fill="#b42318">Triage determinista + FinOps GPU</text>
          <text x="26" y="271" font-size="14.2" fill="#364954">Resuelve casos benignos en GPU local ($0 cloud)</text>
          <text x="26" y="292" font-size="14.2" fill="#364954">y mantiene continuidad offline en postas rurales.</text>

          <!-- ===== PRIVACY WALL ===== -->
          <line x1="492" y1="0" x2="492" y2="394" stroke="#0d6e6e" stroke-width="1.8" stroke-dasharray="7 6"/>
          <line x1="440" y1="158" x2="536" y2="158" stroke="#0f222d" stroke-width="2.4" marker-end="url(#m-ink)"/>
          <rect x="450" y="72" width="84" height="62" fill="#f6f5f0"/>
          <text x="492" y="96" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#0d6e6e">SOLO</text>
          <text x="492" y="114" text-anchor="middle" font-size="12.5" font-weight="700" fill="#0f222d">Métricas</text>
          <text x="492" y="130" text-anchor="middle" font-size="12.5" font-weight="700" fill="#0f222d">anónimas</text>

          <!-- ===== 02: MICROSOFT AZURE ===== -->
          <rect x="545" y="0" width="440" height="338" fill="#fbfaf7" stroke="#155e95" stroke-width="1.8"/>
          <rect x="545" y="0" width="440" height="54" fill="#155e95"/>
          <text x="571" y="34" font-size="16" font-weight="800" letter-spacing="1.2" fill="#ffffff">02 · MICROSOFT AZURE</text>
          <text x="959" y="34" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#dbeafe">STATELESS</text>

          <text x="571" y="92" font-family="'IBM Plex Mono', monospace" font-size="12.5" font-weight="700" fill="#155e95">ANÁLISIS CLÍNICO PRIMARIO · GPT-5.5</text>
          <line x1="571" y1="106" x2="959" y2="106" stroke="rgba(15,34,45,0.16)" stroke-width="1"/>

          <text x="571" y="140" font-size="18" font-weight="800" fill="#0f222d">Síntesis alineada a guías MINSAL</text>
          <text x="571" y="166" font-size="14.5" fill="#364954">Consulta protocolos oficiales en Azure AI</text>
          <text x="571" y="187" font-size="14.5" fill="#364954">Search y redacta apoyo médico claro.</text>

          <line x1="571" y1="212" x2="959" y2="212" stroke="rgba(15,34,45,0.12)" stroke-width="1"/>

          <text x="571" y="245" font-size="18" font-weight="800" fill="#0f222d">Cero retención de fichas</text>
          <text x="571" y="271" font-size="14.5" fill="#364954">Procesa el caso al vuelo sin almacenar</text>
          <text x="571" y="292" font-size="14.5" fill="#364954">datos clínicos ni identidades fuera de Chile.</text>

          <!-- ===== DOUBLE READ BRIDGE ===== -->
          <line x1="985" y1="158" x2="1081" y2="158" stroke="#b42318" stroke-width="2.6" marker-end="url(#m-crimson)"/>
          <rect x="990" y="88" width="94" height="54" fill="#fdf2f2" stroke="#b42318" stroke-width="1.3"/>
          <text x="1037" y="110" text-anchor="middle" font-size="12" font-weight="800" fill="#b42318">2ª Opinión</text>
          <text x="1037" y="129" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="700" fill="#b42318">Nivel 1 Rojo</text>

          <!-- ===== 03: GOOGLE CLOUD CHILE ===== -->
          <rect x="1090" y="0" width="440" height="338" fill="#fbfaf7" stroke="#1b6b45" stroke-width="1.8"/>
          <rect x="1090" y="0" width="440" height="54" fill="#1b6b45"/>
          <text x="1116" y="34" font-size="16" font-weight="800" letter-spacing="1.2" fill="#ffffff">03 · GOOGLE CLOUD</text>
          <text x="1504" y="34" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#dcfce7">SANTIAGO, CL</text>

          <text x="1116" y="92" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#1b6b45">GOOGLE ADK · GEMINI 3 · OBSERVABILIDAD</text>
          <line x1="1116" y1="106" x2="1504" y2="106" stroke="rgba(15,34,45,0.16)" stroke-width="1"/>

          <text x="1116" y="140" font-size="18" font-weight="800" fill="#0f222d">Segunda lectura y failover activo</text>
          <text x="1116" y="166" font-size="14.5" fill="#364954">Audita casos urgentes para evitar sesgo de</text>
          <text x="1116" y="187" font-size="14.5" fill="#364954">un solo modelo y toma el relevo si Azure cae.</text>

          <line x1="1116" y1="212" x2="1504" y2="212" stroke="rgba(15,34,45,0.12)" stroke-width="1"/>

          <text x="1116" y="245" font-size="18" font-weight="800" fill="#0f222d">Custodia forense en Chile</text>
          <text x="1116" y="271" font-size="14.5" fill="#364954">Sellos SHA-256, HL7 FHIR cifrados, Cloud</text>
          <text x="1116" y="292" font-size="14.5" fill="#364954">Logging y Secret Manager en Santiago.</text>

          <!-- ===== LOWER FAILOVER + AUDIT PATH ===== -->
          <path d="M 220 338 L 220 382 L 1310 382 L 1310 347" fill="none" stroke="#0d6e6e" stroke-width="2" stroke-dasharray="6 4" marker-end="url(#m-teal)"/>
          <rect x="550" y="368" width="430" height="28" fill="#f6f5f0"/>
          <text x="765" y="387" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="13" font-weight="700" fill="#0d6e6e">Auditoría SHA-256 en Santiago · Failover Automático</text>
        </svg>
      </div>
    </section>

    <!-- ==================== 5. BENCHMARK & INTERACTIVE DEMO ==================== -->
    <section class="lower-spread">
      <!-- LEFT: SIMPLE VISUAL COMPARISON -->
      <div>
        <div class="chapter-head">
          <div class="chapter-title">
            <span class="chapter-roman">II.</span>
            <h2 class="chapter-name">Comparación Multi-Cloud</h2>
          </div>
          <span class="chapter-aside">Evaluación cruzada</span>
        </div>

        <p class="chart-intro">
          Evaluamos ambos modelos en forma cruzada (<strong>Azure audita a GCP y GCP audita a Azure</strong>) para elegir la mejor nube en cada escenario.
        </p>

        <svg viewBox="0 0 720 220" width="720" height="220" style="display:block;width:100%;height:220px;" xmlns="http://www.w3.org/2000/svg" font-family="'Plus Jakarta Sans', sans-serif">
          <!-- Legend -->
          <rect x="0" y="4" width="16" height="12" fill="#155e95"/>
          <text x="24" y="15" font-size="14" font-weight="700" fill="#0f222d">Microsoft Azure · GPT-5.5</text>
          <rect x="278" y="4" width="16" height="12" fill="#1b6b45"/>
          <text x="302" y="15" font-size="14" font-weight="700" fill="#0f222d">Google Cloud · Gemini 3 Flash</text>

          <!-- Axis -->
          <line x1="176" y1="36" x2="176" y2="216" stroke="rgba(15,34,45,0.3)" stroke-width="1.2"/>
          <line x1="590" y1="36" x2="590" y2="216" stroke="rgba(15,34,45,0.12)" stroke-dasharray="3 3"/>

          <!-- Metric 1: Score Clínico Técnico -->
          <text x="0" y="64" font-size="15" font-weight="700" fill="#0f222d">Calidad Técnica</text>
          <rect x="176" y="44" width="414" height="15" fill="#155e95"/>
          <text x="602" y="56" font-family="'IBM Plex Mono', monospace" font-size="14" font-weight="700" fill="#155e95">5.0 / 5</text>
          <rect x="176" y="63" width="377" height="15" fill="#1b6b45"/>
          <text x="602" y="75" font-family="'IBM Plex Mono', monospace" font-size="14" font-weight="700" fill="#1b6b45">4.55 / 5</text>

          <!-- Metric 2: Velocidad (Latencia p50) -->
          <text x="0" y="128" font-size="15" font-weight="700" fill="#0f222d">Latencia Mediana</text>
          <rect x="176" y="108" width="340" height="15" fill="#155e95" opacity="0.72"/>
          <text x="528" y="120" font-family="'IBM Plex Mono', monospace" font-size="14" font-weight="700" fill="#155e95">15.7 s</text>
          <rect x="176" y="127" width="212" height="15" fill="#1b6b45"/>
          <text x="400" y="139" font-family="'IBM Plex Mono', monospace" font-size="14" font-weight="700" fill="#1b6b45">9.8 s (-37%)</text>

          <!-- Metric 3: Costo / 1k casos -->
          <text x="0" y="192" font-size="15" font-weight="700" fill="#0f222d">Costo / 1.000</text>
          <rect x="176" y="172" width="350" height="15" fill="#155e95" opacity="0.72"/>
          <text x="538" y="184" font-family="'IBM Plex Mono', monospace" font-size="14" font-weight="700" fill="#155e95">$6.50 USD</text>
          <rect x="176" y="191" width="78" height="15" fill="#1b6b45"/>
          <text x="266" y="203" font-family="'IBM Plex Mono', monospace" font-size="14" font-weight="700" fill="#1b6b45">$1.45 USD (4.5× menor)</text>
        </svg>

        <div class="bench-summary">
          <div>
            <div class="bs-val crimson">86.7%</div>
            <div class="bs-lbl">Exactitud en 320 × 3 corridas*</div>
            <div class="bs-sub">Sensibilidad crítica 94.6% · κ = 0.85 · 3 corridas reales (85.9%–87.2%) con ruido ROI.</div>
          </div>
          <div>
            <div class="bs-val teal">100%</div>
            <div class="bs-lbl">Anonimización RUT y guardrail</div>
            <div class="bs-sub">Redacción de RUT (Ley 20.584) y bloqueo de Prompt Injection antes de la nube.</div>
          </div>
        </div>

        <p class="scope-note">
          * Evaluación técnica sobre 320 casos sintéticos × 3 corridas (incluye simuladores benignos y variabilidad ROI inter-operador); no constituye validación de eficacia clínica en pacientes reales.
        </p>
      </div>

      <!-- RIGHT: INVITATION TO INTERACT AT THE BOOTH -->
      <div class="lower-right">
        <div class="chapter-head">
          <div class="chapter-title">
            <span class="chapter-roman">III.</span>
            <h2 class="chapter-name">Pruébalo en vivo en el stand</h2>
          </div>
          <span class="chapter-aside">Demo real</span>
        </div>

        <div class="demo-list">
          <div class="demo-row">
            <span class="demo-idx">01</span>
            <div class="demo-copy">
              <h4>Evaluación dermatoscópica + FinOps GPU</h4>
              <p>Sube dos controles (T0 → T1), mira la medición local ABCDE, alterna el enrutamiento híbrido (GPU local vs. nube) y revisa el informe listo para imprimir.</p>
            </div>
          </div>

          <div class="demo-row">
            <span class="demo-idx crimson">02</span>
            <div class="demo-copy">
              <h4>Chaos Mode y casos borde chilenos</h4>
              <p>Desconectamos Microsoft Azure frente a ti (failover automático a GCP) y probamos en vivo modismos APS, anonimización de RUT e intentos de Prompt Injection.</p>
            </div>
          </div>

          <div class="demo-row">
            <span class="demo-idx">03</span>
            <div class="demo-copy">
              <h4>Prueba anti-manipulación contra Santiago</h4>
              <p>Alteramos un registro clínico local en 1 clic para ver cómo salta la alerta forense al contrastar su huella criptográfica SHA-256 con Google Cloud Chile.</p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ==================== 6. COLOPHON FOOTER ==================== -->
    <footer class="colophon">
      <div>
        <p class="colophon-quote">
          “La nube correcta para cada tarea: privacidad biométrica en la clínica, máxima precisión en Azure, respaldo y soberanía en Google Cloud Santiago.”
        </p>
        <p class="colophon-legal">
          DermaGuard AI es un prototipo de apoyo cuantitativo y priorización dermatoscópica. No reemplaza la evaluación presencial ni el criterio diagnóstico del médico especialista · Diseño alineado a la Ley 20.584 (Chile).
        </p>
      </div>

      <div class="qr-colophon">
        <div class="qr-box">{qr_svg}</div>
        <div class="qr-copy">
          <span class="qr-title">Explora el proyecto</span>
          <span class="qr-desc">Código abierto, infraestructura Terraform en dos nubes y suite de pruebas técnicas.</span>
          <span class="qr-link">github.com/Azekk1/<br/>Proyecto-1-IA-Multicloud</span>
        </div>
      </div>
    </footer>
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


def build_poster() -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)
    html_path = os.path.join(DOCS_DIR, "poster_a0_dermaguard.html")
    pdf_path = os.path.join(DOCS_DIR, "poster_a0_dermaguard.pdf")
    png_path = os.path.join(DOCS_DIR, "poster_a0_dermaguard.png")

    html = _build_poster_html()
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"HTML generado: {html_path}")

    edge = _find_edge_binary()
    file_url = "file:///" + html_path.replace("\\", "/")

    with tempfile.TemporaryDirectory(prefix="dermaguard_poster_") as tmp_profile:
        pdf_cmd = [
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
        ]
        subprocess.run(pdf_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        print(f"PDF A0 vectorial generado: {pdf_path} ({os.path.getsize(pdf_path):,} bytes)")

    with tempfile.TemporaryDirectory(prefix="dermaguard_poster_png_") as tmp_profile_png:
        png_cmd = [
            edge,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--virtual-time-budget=5000",
            f"--user-data-dir={tmp_profile_png}",
            "--window-size=1682,2378",
            "--force-device-scale-factor=2",
            "--hide-scrollbars",
            f"--screenshot={png_path}",
            file_url,
        ]
        subprocess.run(png_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        print(f"PNG alta resolucion generado: {png_path} ({os.path.getsize(png_path):,} bytes)")


if __name__ == "__main__":
    build_poster()
