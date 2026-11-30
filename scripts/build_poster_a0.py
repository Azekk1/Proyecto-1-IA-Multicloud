"""
Generador de Póster Editorial Suizo A0 Vertical (841 × 1189 mm) — DermaGuard AI.
=================================================================================
Diseño editorial de imprenta (papel algodón cálido #F5F5F0, tipografía serif +
grotesca suiza, grilla abierta con filetes finos sin tarjetas SaaS, ilustración
científica a medida, esquema arquitectónico vectorial nativo y visualización de
datos tipo publicación científica).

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
<title>DermaGuard AI — Póster Editorial A0 (UAI · IA MultiCloud)</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,700;0,9..144,800;1,9..144,400&family=IBM+Plex+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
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
    --rule: rgba(15, 34, 45, 0.18);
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
    padding: 54px 68px 46px 68px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    position: relative;
  }}

  /* Subtle top edge hairline (editorial restraint) */
  .sheet::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 8px;
    background: var(--ink);
  }}

  .mono {{
    font-family: "IBM Plex Mono", Consolas, monospace;
  }}

  .serif {{
    font-family: "Fraunces", Georgia, serif;
  }}

  /* ==================== 1. FOLIO TOP BAR ==================== */
  .folio-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 18px;
    border-bottom: 2px solid var(--rule-strong);
  }}

  .folio-meta {{
    display: flex;
    flex-direction: column;
    gap: 5px;
  }}

  .folio-kicker {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--teal);
  }}

  .folio-sub {{
    font-size: 14px;
    color: var(--ink-soft);
    font-weight: 500;
  }}

  .uai-crest {{
    height: 68px;
    width: auto;
    display: block;
    mix-blend-mode: multiply;
  }}

  /* ==================== 2. EDITORIAL HERO SPREAD ==================== */
  .hero-spread {{
    display: grid;
    grid-template-columns: 1.08fr 0.92fr;
    gap: 44px;
    align-items: center;
    padding: 26px 0 28px 0;
    border-bottom: 1px solid var(--rule);
  }}

  .hero-left {{
    display: flex;
    flex-direction: column;
    gap: 20px;
  }}

  .hero-title {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 106px;
    font-weight: 700;
    line-height: 0.92;
    letter-spacing: -0.035em;
    color: var(--ink);
  }}

  .hero-title em {{
    font-style: italic;
    font-weight: 500;
    color: var(--teal);
    margin-left: 10px;
  }}

  .hero-thesis {{
    font-size: 25px;
    line-height: 1.36;
    font-weight: 400;
    color: var(--ink-soft);
    max-width: 780px;
  }}

  .hero-thesis strong {{
    color: var(--ink);
    font-weight: 700;
  }}

  /* 3 Monumental Editorial Numbers (zero boxes!) */
  .hero-figures {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    padding-top: 20px;
    margin-top: 4px;
    border-top: 1px solid var(--rule);
  }}

  .fig-item {{
    padding-right: 22px;
  }}

  .fig-item + .fig-item {{
    padding-left: 24px;
    border-left: 1px solid var(--rule);
  }}

  .fig-num {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 54px;
    font-weight: 700;
    line-height: 1;
    letter-spacing: -0.03em;
    color: var(--ink);
  }}

  .fig-num.crimson {{ color: var(--crimson); }}
  .fig-num.teal {{ color: var(--teal); }}

  .fig-unit {{
    font-size: 38px;
    font-weight: 500;
    margin-left: 4px;
  }}

  .fig-label {{
    font-size: 14px;
    font-weight: 700;
    color: var(--ink);
    margin-top: 8px;
  }}

  .fig-note {{
    font-size: 12.8px;
    color: var(--muted);
    margin-top: 3px;
    line-height: 1.35;
  }}

  .authors-strip {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    padding-top: 14px;
    border-top: 1px solid var(--rule);
    font-size: 14.5px;
  }}

  .authors-names {{
    font-weight: 700;
    color: var(--ink);
    letter-spacing: -0.01em;
  }}

  .authors-tag {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 12px;
    color: var(--muted);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }}

  /* Hero artwork seamlessly melted into paper */
  .hero-visual {{
    display: flex;
    flex-direction: column;
    align-items: center;
    position: relative;
  }}

  .hero-art-wrap {{
    width: 100%;
    position: relative;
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
    gap: 14px;
    white-space: nowrap;
    padding-top: 10px;
    border-top: 1px solid var(--rule);
    font-size: 12px;
    color: var(--muted);
  }}

  .art-caption strong {{
    font-family: "IBM Plex Mono", monospace;
    color: var(--ink);
    font-weight: 600;
    font-size: 11.5px;
    letter-spacing: 0.06em;
  }}

  /* ==================== SECTION HEADERS (SWISS EDITORIAL) ==================== */
  .chapter-head {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    padding-bottom: 10px;
    margin-bottom: 18px;
    border-bottom: 1.5px solid var(--rule-strong);
  }}

  .chapter-title {{
    display: flex;
    align-items: baseline;
    gap: 14px;
  }}

  .chapter-roman {{
    font-family: "Fraunces", Georgia, serif;
    font-style: italic;
    font-size: 24px;
    font-weight: 500;
    color: var(--teal);
  }}

  .chapter-name {{
    font-size: 17px;
    font-weight: 800;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--ink);
  }}

  .chapter-aside {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 12.5px;
    color: var(--muted);
  }}

  /* ==================== 3. BESPOKE ARCHITECTURE SCHEMATIC ==================== */
  .arch-chapter {{
    padding: 20px 0 22px 0;
    border-bottom: 1px solid var(--rule);
  }}

  .arch-svg-wrap {{
    width: 100%;
    margin-bottom: 18px;
  }}

  .arch-ledger {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    padding-top: 16px;
    border-top: 1px solid var(--rule);
  }}

  .ledger-col {{
    padding-right: 26px;
  }}

  .ledger-col + .ledger-col {{
    padding-left: 26px;
    border-left: 1px solid var(--rule);
  }}

  .ledger-kicker {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 11.5px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: var(--teal);
    margin-bottom: 5px;
  }}

  .ledger-title {{
    font-size: 15.5px;
    font-weight: 800;
    color: var(--ink);
    margin-bottom: 5px;
  }}

  .ledger-text {{
    font-size: 13.4px;
    line-height: 1.44;
    color: var(--ink-soft);
  }}

  .ledger-text code {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 12.2px;
    font-weight: 600;
    color: var(--ink);
  }}

  /* ==================== 4. DATA & CLINICAL VALIDATION SPREAD ==================== */
  .lower-spread {{
    display: grid;
    grid-template-columns: 1.04fr 0.96fr;
    gap: 48px;
    padding: 22px 0 22px 0;
    border-bottom: 2px solid var(--rule-strong);
  }}

  .lower-right {{
    padding-left: 44px;
    border-left: 1px solid var(--rule);
  }}

  /* Editorial SVG Chart container */
  .chart-block {{
    margin-bottom: 20px;
  }}

  .sub-kicker {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 11.5px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: var(--muted);
    margin-bottom: 10px;
  }}

  .eval-bottom-pair {{
    display: grid;
    grid-template-columns: 0.94fr 1.06fr;
    gap: 28px;
    padding-top: 16px;
    border-top: 1px solid var(--rule);
  }}

  /* Minimalist editorial confusion matrix */
  .cm-editorial {{
    width: 100%;
    border-collapse: collapse;
    font-family: "IBM Plex Mono", monospace;
    font-size: 12.5px;
  }}

  .cm-editorial th {{
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
    text-align: center;
    padding: 4px 6px 8px 6px;
    border-bottom: 1.5px solid var(--ink);
  }}

  .cm-editorial th:first-child {{
    text-align: left;
  }}

  .cm-editorial td {{
    padding: 6px 6px;
    text-align: center;
    color: #9ba8b0;
    border-bottom: 1px solid var(--rule);
  }}

  .cm-editorial td.row-lbl {{
    text-align: left;
    font-family: "Plus Jakarta Sans", sans-serif;
    font-size: 12.5px;
    font-weight: 700;
    color: var(--ink);
  }}

  .cm-editorial td.hit {{
    color: var(--ink);
    font-weight: 700;
    background: var(--paper-deep);
  }}

  .cm-editorial td.hit-red {{
    color: var(--crimson);
    font-weight: 700;
    background: rgba(180, 35, 24, 0.09);
  }}

  /* Minimal latency bars */
  .wf-editorial {{
    display: flex;
    flex-direction: column;
    gap: 9px;
  }}

  .wf-item {{
    display: grid;
    grid-template-columns: 142px 1fr 56px;
    align-items: center;
    gap: 10px;
    font-size: 12.4px;
  }}

  .wf-name {{
    color: var(--ink);
    font-weight: 600;
    white-space: nowrap;
  }}

  .wf-rail {{
    height: 7px;
    background: var(--paper-deep);
    position: relative;
  }}

  .wf-fill {{
    height: 100%;
  }}

  .wf-fill.edge {{ background: var(--teal); }}
  .wf-fill.az {{ background: var(--azure); }}
  .wf-fill.gcp {{ background: var(--gcp); }}

  .wf-val {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    color: var(--ink);
    text-align: right;
  }}

  /* Clinical Edge Cases Editorial List (hairlines, ZERO boxes) */
  .edge-list {{
    display: flex;
    flex-direction: column;
  }}

  .edge-row {{
    display: grid;
    grid-template-columns: 44px 1fr auto;
    gap: 14px;
    align-items: baseline;
    padding: 14px 0;
    border-bottom: 1px solid var(--rule);
  }}

  .edge-row:first-child {{
    padding-top: 2px;
  }}

  .edge-row:last-child {{
    border-bottom: none;
    padding-bottom: 0;
  }}

  .edge-idx {{
    font-family: "Fraunces", Georgia, serif;
    font-style: italic;
    font-size: 22px;
    color: var(--teal);
  }}

  .edge-idx.crimson {{ color: var(--crimson); }}

  .edge-copy h4 {{
    font-size: 15.5px;
    font-weight: 800;
    color: var(--ink);
    margin-bottom: 4px;
  }}

  .edge-copy p {{
    font-size: 13.4px;
    line-height: 1.42;
    color: var(--ink-soft);
  }}

  .edge-stat {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 12.5px;
    font-weight: 700;
    color: var(--ink);
    text-align: right;
    white-space: nowrap;
  }}

  .edge-stat.crimson {{ color: var(--crimson); }}
  .edge-stat.teal {{ color: var(--teal); }}

  /* Scale bar inside right column */
  .scale-ledger {{
    margin-top: 18px;
    padding-top: 16px;
    border-top: 1.5px solid var(--ink);
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
  }}

  .scale-step .sk {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
  }}

  .scale-step .sv {{
    font-family: "Fraunces", Georgia, serif;
    font-size: 28px;
    font-weight: 700;
    color: var(--ink);
    margin: 3px 0 2px 0;
  }}

  .scale-step.accent .sv {{
    color: var(--teal);
  }}

  .scale-step .sd {{
    font-size: 12px;
    color: var(--ink-soft);
    line-height: 1.34;
  }}

  /* ==================== 5. EDITORIAL COLOPHON FOOTER ==================== */
  .colophon {{
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 40px;
    align-items: center;
    padding-top: 20px;
  }}

  .colophon-quote {{
    font-family: "Fraunces", Georgia, serif;
    font-style: italic;
    font-size: 22px;
    line-height: 1.38;
    color: var(--ink);
    max-width: 1020px;
    margin-bottom: 10px;
  }}

  .colophon-legal {{
    font-size: 12.5px;
    color: var(--muted);
    line-height: 1.45;
  }}

  .qr-colophon {{
    display: flex;
    align-items: center;
    gap: 18px;
    padding-left: 30px;
    border-left: 1px solid var(--rule);
  }}

  .qr-box {{
    width: 114px;
    height: 114px;
    padding: 5px;
    border: 1px solid var(--ink);
    background: #ffffff;
    mix-blend-mode: multiply;
    flex-shrink: 0;
  }}

  .qr-copy {{
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}

  .qr-title {{
    font-size: 14px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink);
  }}

  .qr-desc {{
    font-size: 12.5px;
    color: var(--ink-soft);
    max-width: 240px;
    line-height: 1.36;
  }}

  .qr-link {{
    font-family: "IBM Plex Mono", monospace;
    font-size: 11.5px;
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
        <span class="folio-sub">Arquitectura Clínica Híbrida · Privacidad Biométrica Ley 20.584 · Terraform IaC</span>
      </div>
      <img class="uai-crest" src="{uai_logo_uri}" alt="Universidad Adolfo Ibáñez — Facultad de Ingeniería y Ciencias" />
    </header>

    <!-- ==================== 2. HERO SPREAD ==================== -->
    <section class="hero-spread">
      <div class="hero-left">
        <h1 class="hero-title">DermaGuard <em>AI</em></h1>
        <p class="hero-thesis">
          Seguimiento dermatoscópico bi-temporal para la detección temprana de melanoma en Chile — <strong>sin que una sola fotografía biométrica salga de la clínica.</strong>
        </p>

        <div class="hero-figures">
          <div class="fig-item">
            <div class="fig-num crimson">100%</div>
            <div class="fig-label">Sensibilidad Nivel 1 Rojo</div>
            <div class="fig-note">68/68 casos oncológicos · 0 falsos negativos críticos.</div>
          </div>
          <div class="fig-item">
            <div class="fig-num teal">0<span class="fig-unit">fotos</span></div>
            <div class="fig-label">Enviadas a la nube</div>
            <div class="fig-note">Morfometría OpenCV local en ~168 ms · Ley 20.584.</div>
          </div>
          <div class="fig-item">
            <div class="fig-num">$6.90</div>
            <div class="fig-label">USD / 1.000 pacientes</div>
            <div class="fig-note">&lt; $7 CLP por evaluación · Escala a 500 CESFAM.</div>
          </div>
        </div>

        <div class="authors-strip">
          <span class="authors-names">Agustín Zapata &nbsp;·&nbsp; Pietroangelo Zancudi &nbsp;·&nbsp; Tomás Calquín</span>
          <span class="authors-tag">Santiago, Chile · Dic 2026</span>
        </div>
      </div>

      <figure class="hero-visual">
        <div class="hero-art-wrap">
          <img src="{hero_art_uri}" alt="Ilustración científica de morfometría dermatoscópica bi-temporal" />
        </div>
        <figcaption class="art-caption">
          <strong>FIG. 01 · MORFOMETRÍA T0 → T1</strong>
          <span>DullRazor · CIE L*a*b* ΔE76 · ABCDE</span>
        </figcaption>
      </figure>
    </section>

    <!-- ==================== 3. BESPOKE SWISS ARCHITECTURE SCHEMATIC ==================== -->
    <section class="arch-chapter">
      <div class="chapter-head">
        <div class="chapter-title">
          <span class="chapter-roman">I.</span>
          <h2 class="chapter-name">Arquitectura Multi-Cloud &amp; Soberanía de Datos</h2>
        </div>
        <span class="chapter-aside">Plan C: Edge Local + Microsoft Azure + Google Cloud Santiago (southamerica-west1)</span>
      </div>

      <div class="arch-svg-wrap">
        <svg viewBox="0 0 1546 470" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" font-family="'Plus Jakarta Sans', 'Segoe UI', sans-serif">
          <defs>
            <marker id="m-ink" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0f222d"/>
            </marker>
            <marker id="m-crimson" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#b42318"/>
            </marker>
            <marker id="m-teal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0d6e6e"/>
            </marker>
          </defs>

          <!-- ===== COLUMN 1: EDGE LOCAL (CLINICA) ===== -->
          <rect x="0" y="0" width="444" height="458" fill="#fbfaf7" stroke="#0f222d" stroke-width="1.6"/>
          <rect x="0" y="0" width="444" height="44" fill="#0f222d"/>
          <text x="20" y="27" font-size="13" font-weight="700" letter-spacing="1.4" fill="#f6f5f0">01 · CLÍNICA / CESFAM (EDGE LOCAL)</text>
          <text x="424" y="27" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="11.5" fill="#99f6e4">192.168.10.0/24</text>

          <!-- Edge internal flow -->
          <line x1="22" y1="68" x2="422" y2="68" stroke="#0d6e6e" stroke-width="2"/>
          <text x="22" y="88" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="700" fill="#b42318">BARRERA LEY 20.584 · 0 FOTOGRAFÍAS SALEN DE LA CLÍNICA</text>

          <!-- Step 1 -->
          <rect x="22" y="106" width="400" height="58" fill="#f6f5f0" stroke="rgba(15,34,45,0.22)" stroke-width="1"/>
          <text x="36" y="129" font-size="14" font-weight="800" fill="#0f222d">Estación Clínica React</text>
          <text x="408" y="129" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="10.8" fill="#647480">Vista Médica + Técnico</text>
          <text x="36" y="150" font-size="11.8" fill="#364954">Carga T0/T1, ROI, anamnesis APS, firma PDF y FHIR R4</text>

          <!-- Step 2 -->
          <line x1="222" y1="164" x2="222" y2="184" stroke="#0f222d" stroke-width="1.5" marker-end="url(#m-ink)"/>
          <rect x="22" y="188" width="400" height="72" fill="#f6f5f0" stroke="#0d6e6e" stroke-width="1.4"/>
          <text x="36" y="211" font-size="13.6" font-weight="800" fill="#0d6e6e">Visión OpenCV + Guardrail + NLP</text>
          <text x="408" y="211" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="10.8" font-weight="700" fill="#0d6e6e">168 ms · $0</text>
          <text x="36" y="232" font-size="11.7" fill="#364954">DullRazor · CIE L*a*b* ΔE76 (Fitzpatrick I–VI) · ABCDE</text>
          <text x="36" y="249" font-size="11.4" fill="#647480">Anti-Prompt Injection (100%) · Modismos APS → Glasgow</text>

          <!-- Step 3 -->
          <line x1="222" y1="260" x2="222" y2="280" stroke="#0f222d" stroke-width="1.5" marker-end="url(#m-ink)"/>
          <rect x="22" y="284" width="400" height="62" fill="#fdf2f2" stroke="#b42318" stroke-width="1.4"/>
          <text x="36" y="308" font-size="13.5" font-weight="800" fill="#b42318">Motor de Triage Determinista (PROT-DERMA)</text>
          <text x="36" y="330" font-size="11.7" fill="#364954">N1 Rojo (&lt;=48–72h) · N2 (&lt;=15d) · N3 (&lt;=30d) · N4 Anual</text>

          <!-- Step 4 Offline -->
          <rect x="22" y="366" width="400" height="72" fill="#eceae1" stroke="rgba(15,34,45,0.22)" stroke-width="1"/>
          <text x="36" y="390" font-size="13.5" font-weight="800" fill="#0f222d">Continuidad Offline (Posta Rural / Sin WAN)</text>
          <text x="36" y="411" font-size="11.8" fill="#364954">Espejo ChromaDB (KB1+KB2) · SQLite SHA-256</text>
          <text x="36" y="428" font-size="11.4" fill="#647480">Anillo 3: LM Studio Local (:1234) · Anillo 4: Determinista</text>

          <!-- ===== PRIVACY GATE VERTICAL LINE ===== -->
          <line x1="496" y1="6" x2="496" y2="454" stroke="#0d6e6e" stroke-width="1.5" stroke-dasharray="6 5"/>
          <rect x="462" y="182" width="68" height="100" fill="#f6f5f0"/>
          <text x="496" y="205" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="10.5" font-weight="700" fill="#0d6e6e">HTTPS</text>
          <text x="496" y="221" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="10.5" font-weight="700" fill="#0d6e6e">:443</text>
          <text x="496" y="241" text-anchor="middle" font-size="10" font-weight="700" fill="#364954">Solo JSON</text>
          <text x="496" y="255" text-anchor="middle" font-size="10" font-weight="700" fill="#364954">anonim.</text>
          <text x="496" y="269" text-anchor="middle" font-size="10" font-weight="700" fill="#364954">+ FHIR</text>

          <!-- Arrow Edge -> Azure -->
          <line x1="444" y1="150" x2="544" y2="150" stroke="#0f222d" stroke-width="2" marker-end="url(#m-ink)"/>
          <!-- Arrow Edge -> GCP (lower bypass) -->
          <path d="M 444 398 L 496 398 L 496 426 L 1066 426 L 1066 398" fill="none" stroke="#0d6e6e" stroke-width="1.8" stroke-dasharray="5 3" marker-end="url(#m-teal)"/>
          <rect x="692" y="413" width="234" height="22" fill="#f6f5f0"/>
          <text x="809" y="428" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="700" fill="#0d6e6e">SHA-256 + FHIR + Failover Activo</text>

          <!-- ===== COLUMN 2: MICROSOFT AZURE ===== -->
          <rect x="550" y="0" width="444" height="392" fill="#fbfaf7" stroke="#155e95" stroke-width="1.6"/>
          <rect x="550" y="0" width="444" height="44" fill="#155e95"/>
          <text x="570" y="27" font-size="13" font-weight="700" letter-spacing="1.4" fill="#ffffff">02 · MICROSOFT AZURE</text>
          <text x="974" y="27" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="10.8" fill="#dbeafe">eastus2 · southcentralus</text>

          <rect x="572" y="64" width="400" height="106" fill="#f6f5f0" stroke="#155e95" stroke-width="1.4"/>
          <text x="588" y="88" font-size="14.5" font-weight="800" fill="#155e95">Azure AI Foundry · GPT-5.5</text>
          <text x="956" y="88" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="700" fill="#155e95">Anillo 1 · 5.0/5</text>
          <text x="588" y="111" font-size="11.8" fill="#364954">Síntesis clínica primaria en lenguaje dermatológico MINSAL</text>
          <text x="588" y="131" font-size="11.3" fill="#647480">Embeddings text-embedding-3-small (1536d) · GlobalStd</text>
          <text x="588" y="153" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="600" fill="#0f222d">Zero Data Retention · Stateless (sin fichas)</text>

          <rect x="572" y="186" width="400" height="94" fill="#f6f5f0" stroke="rgba(15,34,45,0.22)" stroke-width="1"/>
          <text x="588" y="210" font-size="14.5" font-weight="800" fill="#0f222d">Azure AI Search (RAG Híbrido)</text>
          <text x="956" y="210" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="700" fill="#0d6e6e">Free · $0/mes</text>
          <text x="588" y="233" font-size="11.8" fill="#364954">HNSW Vector + BM25 · KB1 (515 guías) + KB2 (9 protoc.)</text>
          <text x="588" y="255" font-size="11.5" fill="#647480">Actualización centralizada para toda la red de clínicas</text>

          <rect x="572" y="296" width="400" height="76" fill="#eceae1" stroke="rgba(15,34,45,0.22)" stroke-width="1"/>
          <text x="588" y="320" font-size="13.8" font-weight="800" fill="#0f222d">Azure Blob Storage + NSG Zero-Trust</text>
          <text x="588" y="341" font-size="11.6" fill="#364954">Corpus oficial PDFs/MD (TLS 1.2+) · NSG P100/P110/P200</text>
          <text x="588" y="359" font-family="'IBM Plex Mono', monospace" font-size="10.4" fill="#647480">VNet: 10.10.0.0/16 (snet-inference + snet-rag)</text>

          <!-- ===== CROSS-CLOUD DOUBLE READ BRIDGE ===== -->
          <line x1="994" y1="120" x2="1094" y2="120" stroke="#b42318" stroke-width="2.4" marker-end="url(#m-crimson)"/>
          <rect x="998" y="64" width="96" height="46" fill="#fdf2f2" stroke="#b42318" stroke-width="1.2"/>
          <text x="1046" y="83" text-anchor="middle" font-size="10.5" font-weight="800" fill="#b42318">Doble Lectura</text>
          <text x="1046" y="99" text-anchor="middle" font-family="'IBM Plex Mono', monospace" font-size="9.5" font-weight="700" fill="#b42318">SOLO N1 Rojo</text>

          <!-- ===== COLUMN 3: GOOGLE CLOUD SANTIAGO ===== -->
          <rect x="1102" y="0" width="444" height="392" fill="#fbfaf7" stroke="#1b6b45" stroke-width="1.6"/>
          <rect x="1102" y="0" width="444" height="44" fill="#1b6b45"/>
          <text x="1122" y="27" font-size="13" font-weight="700" letter-spacing="1.4" fill="#ffffff">03 · GOOGLE CLOUD (CHILE)</text>
          <text x="1526" y="27" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="10.8" fill="#dcfce7">southamerica-west1</text>

          <rect x="1124" y="64" width="400" height="106" fill="#f6f5f0" stroke="#1b6b45" stroke-width="1.4"/>
          <text x="1140" y="88" font-size="14.5" font-weight="800" fill="#1b6b45">Vertex AI · Gemini 3 Flash</text>
          <text x="1508" y="88" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="700" fill="#1b6b45">Anillo 2 · 4.55/5</text>
          <text x="1140" y="111" font-size="11.8" fill="#364954">Auditor clínico independiente (100% concordancia N1 Rojo)</text>
          <text x="1140" y="131" font-size="11.4" fill="#647480">Failover activo 37% más rápido (9.8s) y 4.5× más barato</text>
          <text x="1140" y="153" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="600" fill="#0f222d">Elimina single-model bias y vendor lock-in</text>

          <rect x="1124" y="186" width="400" height="94" fill="#f6f5f0" stroke="rgba(15,34,45,0.22)" stroke-width="1"/>
          <text x="1140" y="210" font-size="14.5" font-weight="800" fill="#0f222d">Custodia Forense en Santiago</text>
          <text x="1508" y="210" text-anchor="end" font-family="'IBM Plex Mono', monospace" font-size="11" font-weight="700" fill="#1b6b45">CMEK 90d</text>
          <text x="1140" y="233" font-size="11.8" fill="#364954">Cloud Firestore (SHA-256) + GCS WORM (HL7 FHIR R4)</text>
          <text x="1140" y="255" font-size="11.5" fill="#647480">Cifrado Cloud KMS en territorio chileno · Anti-alteración</text>

          <rect x="1124" y="296" width="400" height="76" fill="#eceae1" stroke="rgba(15,34,45,0.22)" stroke-width="1"/>
          <text x="1140" y="320" font-size="13.8" font-weight="800" fill="#0f222d">GCS KB Mirror + Secret Manager + IAM</text>
          <text x="1140" y="341" font-size="11.6" fill="#364954">Espejo guías MINSAL en Chile · SA mínimo privilegio</text>
          <text x="1140" y="359" font-family="'IBM Plex Mono', monospace" font-size="10.4" fill="#647480">VPC: 10.20.0.0/16 (snet-vertex + snet-forensic-cl)</text>
        </svg>
      </div>

      <div class="arch-ledger">
        <div class="ledger-col">
          <div class="ledger-kicker">Infraestructura como Código</div>
          <div class="ledger-title">Terraform · 28 Recursos en 2 Stacks</div>
          <p class="ledger-text">Estados independientes (<code>azure/</code> 8 recursos + <code>gcp/</code> 20 recursos) para aislamiento de <em>blast-radius</em>, reproducibilidad total y cero secretos en Git.</p>
        </div>
        <div class="ledger-col">
          <div class="ledger-kicker">Orquestación Multi-Agente</div>
          <div class="ledger-title">Jerarquía ADK · 3 Niveles / 10 Nodos</div>
          <p class="ledger-text"><strong>L1</strong> Clinical_Orchestrator → <strong>L2</strong> Visión, RAG, Inferencia, Persistencia → <strong>L3</strong> 5 workers especializados incluyendo <em>Cross_Cloud_Auditor</em> con trazas en SQLite.</p>
        </div>
        <div class="ledger-col">
          <div class="ledger-kicker">Alta Disponibilidad &amp; Integridad</div>
          <div class="ledger-title">4 Anillos Chaos Mode + Tamper Test</div>
          <p class="ledger-text">Failover en vivo: Azure → GCP → LM Studio → Determinista. Cualquier alteración local en SQLite dispara alerta forense al contrastar <code>SHA-256</code> contra GCP Santiago.</p>
        </div>
      </div>
    </section>

    <!-- ==================== 4. VALIDATION & CLINICAL EDGE SPREAD ==================== -->
    <section class="lower-spread">
      <!-- LEFT: CROSS-CLOUD EVALUATION VISUALIZATION -->
      <div>
        <div class="chapter-head">
          <div class="chapter-title">
            <span class="chapter-roman">II.</span>
            <h2 class="chapter-name">Evaluación Cross-Cloud (100 Casos)</h2>
          </div>
          <span class="chapter-aside">LLM-as-a-Judge Cruzado · Cero sesgo</span>
        </div>

        <!-- Custom Publication-Style Paired Bar Chart -->
        <div class="chart-block">
          <div class="sub-kicker">Azure GPT-5.5 (auditado por GCP) &nbsp;vs.&nbsp; GCP Gemini 3 Flash (auditado por Azure)</div>
          <svg viewBox="0 0 740 242" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" font-family="'Plus Jakarta Sans', sans-serif">
            <!-- Legend -->
            <rect x="0" y="4" width="14" height="10" fill="#155e95"/>
            <text x="20" y="13" font-size="12" font-weight="700" fill="#0f222d">Azure OpenAI gpt-5.5 (100% disp. · $6.50 / 1k pac.)</text>
            <rect x="372" y="4" width="14" height="10" fill="#1b6b45"/>
            <text x="392" y="13" font-size="12" font-weight="700" fill="#0f222d">GCP Vertex gemini-3-flash (100% disp. · $1.45 / 1k)</text>

            <!-- Grid lines -->
            <line x1="175" y1="32" x2="175" y2="226" stroke="rgba(15,34,45,0.28)" stroke-width="1"/>
            <line x1="365" y1="32" x2="365" y2="226" stroke="rgba(15,34,45,0.10)" stroke-dasharray="3 3"/>
            <line x1="555" y1="32" x2="555" y2="226" stroke="rgba(15,34,45,0.10)" stroke-dasharray="3 3"/>
            <line x1="650" y1="32" x2="650" y2="226" stroke="rgba(15,34,45,0.16)"/>

            <!-- Metric 1: Seguridad Clínica (out of 5.0 -> 475px max) -->
            <text x="0" y="54" font-size="12.5" font-weight="700" fill="#0f222d">Seguridad Clínica</text>
            <rect x="175" y="38" width="475" height="12" fill="#155e95"/>
            <text x="660" y="48" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#155e95">5.00 / 5</text>
            <rect x="175" y="53" width="469" height="12" fill="#1b6b45"/>
            <text x="660" y="63" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#1b6b45">4.94 / 5</text>

            <!-- Metric 2: Plazos GES -->
            <text x="0" y="102" font-size="12.5" font-weight="700" fill="#0f222d">Exactitud Plazos GES</text>
            <rect x="175" y="86" width="475" height="12" fill="#155e95"/>
            <text x="660" y="96" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#155e95">5.00 / 5</text>
            <rect x="175" y="101" width="475" height="12" fill="#1b6b45"/>
            <text x="660" y="111" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#1b6b45">5.00 / 5</text>

            <!-- Metric 3: Score Global -->
            <text x="0" y="150" font-size="12.5" font-weight="700" fill="#0f222d">Score Clínico Global</text>
            <rect x="175" y="134" width="475" height="12" fill="#155e95"/>
            <text x="660" y="144" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#155e95">5.00 / 5</text>
            <rect x="175" y="149" width="432" height="12" fill="#1b6b45"/>
            <text x="660" y="159" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#1b6b45">4.55 / 5</text>

            <!-- Metric 4: Latencia p50 (lower is better; scale 20s = 475px) -->
            <text x="0" y="198" font-size="12.5" font-weight="700" fill="#0f222d">Latencia Mediana p50</text>
            <rect x="175" y="182" width="373" height="12" fill="#155e95" opacity="0.65"/>
            <text x="558" y="192" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="600" fill="#364954">15.7 s</text>
            <rect x="175" y="197" width="233" height="12" fill="#1b6b45"/>
            <text x="418" y="207" font-family="'IBM Plex Mono', monospace" font-size="12" font-weight="700" fill="#1b6b45">9.8 s (-37%)</text>
          </svg>
        </div>

        <div class="eval-bottom-pair">
          <div>
            <div class="sub-kicker">Matriz de Confusión 4×4 (100/100)</div>
            <table class="cm-editorial">
              <thead>
                <tr><th>Real \ Pred</th><th>N1</th><th>N2</th><th>N3</th><th>N4</th></tr>
              </thead>
              <tbody>
                <tr><td class="row-lbl">N1 Rojo</td><td class="hit-red">68</td><td>0</td><td>0</td><td>0</td></tr>
                <tr><td class="row-lbl">N2 Naranjo</td><td>0</td><td class="hit">12</td><td>0</td><td>0</td></tr>
                <tr><td class="row-lbl">N3 Amarillo</td><td>0</td><td>0</td><td class="hit">5</td><td>0</td></tr>
                <tr><td class="row-lbl">N4 Verde</td><td>0</td><td>0</td><td>0</td><td class="hit">15</td></tr>
              </tbody>
            </table>
          </div>

          <div>
            <div class="sub-kicker">Telemetría Real por Etapa (Nivel 1 Rojo)</div>
            <div class="wf-editorial">
              <div class="wf-item">
                <span class="wf-name">Edge OpenCV</span>
                <div class="wf-rail"><div class="wf-fill edge" style="width:4%"></div></div>
                <span class="wf-val">168 ms</span>
              </div>
              <div class="wf-item">
                <span class="wf-name">Azure AI Search</span>
                <div class="wf-rail"><div class="wf-fill az" style="width:16%"></div></div>
                <span class="wf-val">1.90 s</span>
              </div>
              <div class="wf-item">
                <span class="wf-name">Azure GPT-5.5</span>
                <div class="wf-rail"><div class="wf-fill az" style="width:66%"></div></div>
                <span class="wf-val">13.27 s</span>
              </div>
              <div class="wf-item">
                <span class="wf-name">GCP Doble Lectura</span>
                <div class="wf-rail"><div class="wf-fill gcp" style="width:19%"></div></div>
                <span class="wf-val">3.55 s</span>
              </div>
              <div class="wf-item">
                <span class="wf-name">GCP WORM Santiago</span>
                <div class="wf-rail"><div class="wf-fill gcp" style="width:8%"></div></div>
                <span class="wf-val">1.38 s</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- RIGHT: CLINICAL EDGE CASES & REAL-WORLD SCALABILITY -->
      <div class="lower-right">
        <div class="chapter-head">
          <div class="chapter-title">
            <span class="chapter-roman">III.</span>
            <h2 class="chapter-name">Casos Borde &amp; Escalabilidad</h2>
          </div>
          <span class="chapter-aside">36/36 Tests · HL7 FHIR R4</span>
        </div>

        <div class="edge-list">
          <div class="edge-row">
            <span class="edge-idx">01</span>
            <div class="edge-copy">
              <h4>Vello (DullRazor) y Equidad Fitzpatrick I–VI</h4>
              <p>Eliminación morfológica de vello y segmentación cromática relativa a la piel sana del paciente, evitando sesgo en fototipos oscuros.</p>
            </div>
            <span class="edge-stat teal">Dif. &lt; 15%</span>
          </div>

          <div class="edge-row">
            <span class="edge-idx crimson">02</span>
            <div class="edge-copy">
              <h4>Regresión Tumoral Contraintuitiva (-100%)</h4>
              <p>Si la lesión desaparece sin cirugía previa, nunca se marca como curación: eleva alerta inmediata <strong>Nivel 1 Rojo (&lt;= 48–72h)</strong>.</p>
            </div>
            <span class="edge-stat crimson">15 / 15</span>
          </div>

          <div class="edge-row">
            <span class="edge-idx">03</span>
            <div class="edge-copy">
              <h4>Dialecto Chileno APS + Guardrail Adversarial</h4>
              <p>Normaliza expresiones reales (<em>"me pica caleta"</em>, <em>"me sangró"</em>, respetando negaciones) a Glasgow y bloquea <em>Prompt Injection</em> previo al LLM.</p>
            </div>
            <span class="edge-stat teal">100% blq.</span>
          </div>

          <div class="edge-row">
            <span class="edge-idx">04</span>
            <div class="edge-copy">
              <h4>Producto Clínico Real (Estación Médica)</h4>
              <p>Vista clínica limpia sin jerga cloud, stepper de 4 pasos, buscador/visor de historial, firma médica para PDF, exportación <strong>HL7 FHIR R4</strong> y Modo Técnico (<code>Ctrl+Shift+D</code>).</p>
            </div>
            <span class="edge-stat">Docker + IaC</span>
          </div>
        </div>

        <div class="scale-ledger">
          <div class="scale-step">
            <div class="sk">1 Clínica · 1k/mes</div>
            <div class="sv">$6.90</div>
            <div class="sd">USD/mes · Edge $0 + AI Search Free</div>
          </div>
          <div class="scale-step">
            <div class="sk">Red Regional · 10k</div>
            <div class="sv">~$70</div>
            <div class="sd">USD/mes · Guías MINSAL centralizadas</div>
          </div>
          <div class="scale-step accent">
            <div class="sk">500 CESFAM · 100k</div>
            <div class="sv">~$765</div>
            <div class="sd">USD/mes · &lt; $7 CLP / paciente</div>
          </div>
        </div>
      </div>
    </section>

    <!-- ==================== 5. COLOPHON FOOTER ==================== -->
    <footer class="colophon">
      <div>
        <p class="colophon-quote">
          “La nube correcta para cada carga clínica: privacidad biométrica en el borde, máxima precisión en Azure, soberanía y segunda lectura independiente en Google Cloud Santiago.”
        </p>
        <p class="colophon-legal">
          DermaGuard AI es una herramienta de apoyo cuantitativo y priorización dermatoscópica. No reemplaza la evaluación presencial ni la indicación terapéutica del médico especialista · Cumplimiento Ley 20.584 (Chile).
        </p>
      </div>

      <div class="qr-colophon">
        <div class="qr-box">
          {qr_svg}
        </div>
        <div class="qr-copy">
          <span class="qr-title">Código &amp; Terraform</span>
          <span class="qr-desc">Escanea para explorar los stacks IaC, 36 pruebas automatizadas y el evaluador de 100 casos.</span>
          <span class="qr-link">github.com/Azekk1/<br/>Proyecto-1-IA-Multicloud</span>
        </div>
      </div>
    </footer>
  </main>
</body>
</html>
"""


def main() -> None:
    html_content = _build_poster_html()
    html_path = os.path.join(DOCS_DIR, "poster_a0_dermaguard.html")
    pdf_path = os.path.join(DOCS_DIR, "poster_a0_dermaguard.pdf")
    png_path = os.path.join(DOCS_DIR, "poster_a0_dermaguard.png")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"HTML generado: {html_path}")

    edge_candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    browser = next((p for p in edge_candidates if os.path.exists(p)), None)
    if not browser:
        raise RuntimeError("No se encontró Edge/Chrome para exportar el póster.")

    file_url = "file:///" + html_path.replace("\\", "/")

    # 1. PDF vectorial A0 exacto (841mm × 1189mm), esperando Google Fonts
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof1:
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                f"--user-data-dir={prof1}",
                "--virtual-time-budget=5000",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                file_url,
            ],
            check=True,
        )
    print(f"PDF A0 vectorial generado: {pdf_path} ({os.path.getsize(pdf_path):,} bytes)")

    # 2. PNG 2x retina exacto (3364 × 4756 px)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof2:
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                f"--user-data-dir={prof2}",
                "--virtual-time-budget=5000",
                "--force-device-scale-factor=2",
                "--window-size=1682,2378",
                "--hide-scrollbars",
                f"--screenshot={png_path}",
                file_url,
            ],
            check=True,
        )
    print(f"PNG alta resolucion generado: {png_path} ({os.path.getsize(png_path):,} bytes)")


if __name__ == "__main__":
    main()
