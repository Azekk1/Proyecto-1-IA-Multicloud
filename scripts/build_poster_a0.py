"""
Generador de Póster Científico-Industrial A0 Vertical (841 × 1189 mm) — DermaGuard AI.
=======================================================================================
- Cumple 100% las bases de la Feria de Proyectos TICS867 (UAI):
  * Formato A0 Vertical exacto (841mm x 1189mm) a escala real 100% edge-to-edge (PDF vectorial).
  * Fondo claro / blanco editorial (prohibido fondo negro).
  * Logo oficial UAI + Facultad de Ingeniería y Ciencias (extraído a 8x DPI).
  * Nombres completos del equipo + Código QR real hacia GitHub.
  * Diagrama vectorial nativo Multi-Cloud + métricas reales de 100 casos.
- Produce:
  * docs/poster_a0_dermaguard.html (fuente editable autocontenida)
  * docs/poster_a0_dermaguard.pdf  (PDF A0 exacto para imprenta)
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
    if not os.path.exists(logo_path):
        logo_path = os.path.join(ASSETS_DIR, "uai_fic_official_logo.png")
    with open(logo_path, "rb") as f:
        return f"data:image/png;base64,{base64.b64encode(f.read()).decode('ascii')}"


def _read_svg_inline(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read().strip()
    if text.startswith("<?xml"):
        text = text.split("?>", 1)[1].strip()
    return text


def _build_poster_html() -> str:
    uai_logo_b64 = _ensure_highres_uai_logo()
    arch_svg = _read_svg_inline(os.path.join(DOCS_DIR, "arquitectura_multicloud_plan_c.svg"))
    arch_svg = arch_svg.replace('width="1400" height="820"', 'style="width:100%;height:auto;display:block;"')
    qr_svg = _read_svg_inline(os.path.join(ASSETS_DIR, "qr_github.svg"))
    qr_svg = qr_svg.replace(
        'width="296" height="296"',
        'viewBox="0 0 296 296" style="width:100%;height:100%;display:block;"',
    )

    return rf"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<title>DermaGuard AI — Póster A0 Vertical (TICS867 IA MultiCloud · UAI)</title>
<style>
  @page {{
    size: 841mm 1189mm;
    margin: 0;
  }}

  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}

  html, body {{
    width: 1682px;
    height: 2378px;
    background: #ffffff;
    color: #0f172a;
    font-family: "Segoe UI", "Inter", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
    overflow: hidden;
  }}

  /* Escala exacta a hoja ISO A0 (841mm x 1189mm @ 96dpi = 3178.58px x 4493.86px -> factor 1.8897638) */
  @media print {{
    html, body {{
      width: 841mm;
      height: 1189mm;
      overflow: hidden;
    }}
    .poster {{
      transform: scale(1.8897638);
      transform-origin: top left;
    }}
  }}

  .poster {{
    width: 1682px;
    height: 2378px;
    background: linear-gradient(180deg, #ffffff 0%, #f8fafc 50%, #ffffff 100%);
    display: flex;
    flex-direction: column;
    position: relative;
  }}

  .top-ribbon {{
    height: 14px;
    width: 100%;
    background: linear-gradient(90deg, #00a1be 0%, #0f766e 48%, #0284c7 76%, #15803d 100%);
    flex-shrink: 0;
  }}

  .poster-inner {{
    flex: 1;
    padding: 28px 46px 24px 46px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 18px;
  }}

  /* ===== BAND 1: EDITORIAL MASTHEAD ===== */
  .masthead {{
    display: grid;
    grid-template-columns: 1fr 525px;
    gap: 28px;
    align-items: center;
    padding-bottom: 16px;
    border-bottom: 2px solid #e2e8f0;
  }}

  .eyebrow {{
    display: inline-flex;
    align-items: center;
    gap: 9px;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #008ca8;
    margin-bottom: 6px;
  }}

  .eyebrow-dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #0f766e;
  }}

  .title-main {{
    font-size: 68px;
    font-weight: 900;
    letter-spacing: -0.035em;
    line-height: 0.98;
    color: #0f172a;
    margin-bottom: 9px;
  }}

  .title-main span {{
    color: #0f766e;
  }}

  .subtitle-main {{
    font-size: 19.5px;
    line-height: 1.35;
    color: #334155;
    font-weight: 500;
  }}

  .masthead-right {{
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 12px;
  }}

  .uai-logo-box {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 13px;
    padding: 11px 16px;
    box-shadow: 0 3px 12px rgba(15, 23, 42, 0.04);
  }}

  .uai-logo-box img {{
    height: 76px;
    width: auto;
    display: block;
  }}

  .authors-card {{
    width: 100%;
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-left: 5px solid #00a1be;
    border-radius: 11px;
    padding: 10px 16px;
  }}

  .authors-label {{
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #64748b;
    margin-bottom: 3px;
  }}

  .authors-names {{
    font-size: 16.5px;
    font-weight: 800;
    color: #0f172a;
    white-space: nowrap;
  }}

  .authors-meta {{
    font-size: 12.5px;
    color: #475569;
    margin-top: 2px;
  }}

  /* ===== BAND 2: HERO KPI STRIP ===== */
  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 18px;
  }}

  .kpi-hero {{
    background: #ffffff;
    border: 1.5px solid #e2e8f0;
    border-radius: 15px;
    padding: 16px 20px;
    position: relative;
    overflow: hidden;
    box-shadow: 0 3px 12px rgba(15, 23, 42, 0.04);
  }}

  .kpi-hero::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 5px;
  }}

  .kpi-hero.c-red::before {{ background: #dc2626; }}
  .kpi-hero.c-teal::before {{ background: #0f766e; }}
  .kpi-hero.c-blue::before {{ background: #0284c7; }}
  .kpi-hero.c-green::before {{ background: #15803d; }}

  .kpi-num {{
    font-size: 42px;
    font-weight: 900;
    letter-spacing: -0.03em;
    line-height: 1.04;
    font-variant-numeric: tabular-nums;
  }}

  .kpi-hero.c-red .kpi-num {{ color: #b91c1c; }}
  .kpi-hero.c-teal .kpi-num {{ color: #0f766e; }}
  .kpi-hero.c-blue .kpi-num {{ color: #0369a1; }}
  .kpi-hero.c-green .kpi-num {{ color: #15803d; }}

  .kpi-title {{
    font-size: 15px;
    font-weight: 800;
    color: #0f172a;
    margin-top: 4px;
  }}

  .kpi-desc {{
    font-size: 12.8px;
    color: #475569;
    margin-top: 2px;
    line-height: 1.32;
  }}

  /* ===== SHARED CARD & SECTION HEADER ===== */
  .card {{
    background: #ffffff;
    border: 1.5px solid #dbe4ee;
    border-radius: 16px;
    padding: 18px 22px;
    box-shadow: 0 3px 14px rgba(15, 23, 42, 0.04);
  }}

  .sec-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 12px;
    padding-bottom: 8px;
    border-bottom: 1.5px solid #f1f5f9;
  }}

  .sec-title-wrap {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}

  .sec-num {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 31px;
    height: 31px;
    border-radius: 9px;
    background: #0f172a;
    color: #ffffff;
    font-size: 13px;
    font-weight: 800;
    font-family: "Consolas", "Courier New", monospace;
    flex-shrink: 0;
  }}

  .sec-num.teal {{ background: #0f766e; }}
  .sec-num.blue {{ background: #0369a1; }}
  .sec-num.green {{ background: #15803d; }}

  .sec-title {{
    font-size: 18.5px;
    font-weight: 800;
    letter-spacing: -0.015em;
    color: #0f172a;
  }}

  .sec-pill {{
    font-size: 11.5px;
    font-weight: 700;
    padding: 4px 11px;
    border-radius: 999px;
    background: #f1f5f9;
    color: #334155;
    border: 1px solid #cbd5e1;
    white-space: nowrap;
  }}

  /* ===== BAND 3: PROBLEM + MULTICLOUD JUSTIFICATION ===== */
  .two-col-top {{
    display: grid;
    grid-template-columns: 0.90fr 1.10fr;
    gap: 18px;
  }}

  .problem-list {{
    display: flex;
    flex-direction: column;
    gap: 9px;
  }}

  .problem-item {{
    display: grid;
    grid-template-columns: 82px 1fr;
    gap: 12px;
    align-items: center;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 11px;
    padding: 9px 12px;
  }}

  .prob-badge {{
    text-align: center;
    font-size: 13px;
    font-weight: 900;
    padding: 7px 5px;
    border-radius: 8px;
    background: #ecfdf5;
    color: #0f766e;
    border: 1px solid #99f6e4;
    line-height: 1.15;
  }}

  .prob-badge.red {{
    background: #fef2f2;
    color: #b91c1c;
    border-color: #fecaca;
  }}

  .prob-badge.blue {{
    background: #eff6ff;
    color: #1d4ed8;
    border-color: #bfdbfe;
  }}

  .prob-text strong {{
    display: block;
    font-size: 14px;
    color: #0f172a;
    margin-bottom: 2px;
  }}

  .prob-text span {{
    font-size: 12.6px;
    color: #475569;
    line-height: 1.32;
  }}

  .pillar-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }}

  .pillar {{
    border-radius: 12px;
    padding: 12px 14px;
    border: 1.5px solid #e2e8f0;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  .pillar.p-edge {{ background: #f0fdfa; border-color: #99f6e4; }}
  .pillar.p-azure {{ background: #f0f9ff; border-color: #bae6fd; }}
  .pillar.p-gcp {{ background: #f0fdf4; border-color: #bbf7d0; }}

  .pillar-tag {{
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 4px;
  }}

  .pillar.p-edge .pillar-tag {{ color: #0f766e; }}
  .pillar.p-azure .pillar-tag {{ color: #0369a1; }}
  .pillar.p-gcp .pillar-tag {{ color: #15803d; }}

  .pillar h4 {{
    font-size: 15px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 6px;
    line-height: 1.18;
  }}

  .pillar ul {{
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 5px;
    font-size: 12.4px;
    color: #334155;
    line-height: 1.3;
  }}

  .pillar-foot {{
    margin-top: 9px;
    padding-top: 7px;
    border-top: 1px dashed rgba(15, 23, 42, 0.14);
    font-size: 12px;
    font-weight: 800;
    color: #0f172a;
  }}

  /* ===== BAND 4: ARCHITECTURE CENTERPIECE (2-COLUMN: SVG LEFT + 3 INFRA CARDS RIGHT) ===== */
  .arch-grid {{
    display: grid;
    grid-template-columns: 1.54fr 0.66fr;
    gap: 16px;
    align-items: stretch;
  }}

  .arch-svg-frame {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 13px;
    padding: 8px 10px;
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  .infra-col {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 12px;
  }}

  .infra-box {{
    flex: 1;
    background: #f8fafc;
    border: 1px solid #dbe4ee;
    border-left: 4px solid #0f172a;
    border-radius: 12px;
    padding: 13px 15px;
    display: flex;
    flex-direction: column;
    justify-content: center;
  }}

  .infra-box.b-blue {{ border-left-color: #0284c7; }}
  .infra-box.b-teal {{ border-left-color: #0f766e; }}
  .infra-box.b-green {{ border-left-color: #15803d; }}

  .infra-box-kicker {{
    font-size: 10.8px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #64748b;
    margin-bottom: 3px;
  }}

  .infra-box-title {{
    font-size: 14.5px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 6px;
  }}

  .infra-box-body {{
    font-size: 12.6px;
    color: #475569;
    line-height: 1.4;
  }}

  .infra-box-body code {{
    font-family: "Consolas", monospace;
    font-size: 11.5px;
    background: #e2e8f0;
    padding: 1px 4px;
    border-radius: 4px;
    color: #0f172a;
  }}

  /* ===== BAND 5: EDGE CASES + EVALUATION ===== */
  .two-col-bottom {{
    display: grid;
    grid-template-columns: 0.96fr 1.04fr;
    gap: 18px;
  }}

  .edge-grid {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
  }}

  .edge-box {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-top: 4px solid #0f766e;
    border-radius: 12px;
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  .edge-box.red {{ border-top-color: #dc2626; }}
  .edge-box.blue {{ border-top-color: #0284c7; }}
  .edge-box.amber {{ border-top-color: #d97706; }}

  .edge-box h4 {{
    font-size: 14.2px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 5px;
    line-height: 1.22;
  }}

  .edge-box p {{
    font-size: 12.4px;
    color: #475569;
    line-height: 1.36;
  }}

  .edge-metric {{
    margin-top: 8px;
    padding-top: 6px;
    border-top: 1px dashed #cbd5e1;
    font-size: 11.8px;
    font-weight: 800;
    color: #0f766e;
    font-family: "Consolas", monospace;
  }}

  .edge-box.red .edge-metric {{ color: #b91c1c; }}
  .edge-box.blue .edge-metric {{ color: #0369a1; }}
  .edge-box.amber .edge-metric {{ color: #b45309; }}

  /* Benchmark table */
  .bench-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 12.6px;
    margin-bottom: 12px;
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid #e2e8f0;
  }}

  .bench-table th {{
    background: #f1f5f9;
    color: #334155;
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 8px 9px;
    text-align: left;
    border-bottom: 1.5px solid #cbd5e1;
  }}

  .bench-table td {{
    padding: 9px 9px;
    border-bottom: 1px solid #e2e8f0;
    color: #0f172a;
    font-variant-numeric: tabular-nums;
  }}

  .score-pill {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-weight: 800;
    font-size: 12px;
    font-family: "Consolas", monospace;
  }}

  .score-pill.az {{ background: #dbeafe; color: #1e40af; }}
  .score-pill.gcp {{ background: #dcfce7; color: #166534; }}

  .eval-subgrid {{
    display: grid;
    grid-template-columns: 0.92fr 1.08fr;
    gap: 12px;
  }}

  .mini-panel {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 11px;
    padding: 11px 13px;
  }}

  .mini-title {{
    font-size: 11.8px;
    font-weight: 800;
    color: #0f172a;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 7px;
  }}

  .cm-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 11.8px;
    text-align: center;
    font-family: "Consolas", monospace;
  }}

  .cm-table th {{
    font-family: "Segoe UI", sans-serif;
    font-size: 10.8px;
    color: #64748b;
    padding: 3px 4px;
    border-bottom: 1px solid #cbd5e1;
  }}

  .cm-table td {{
    padding: 5px 4px;
    border-bottom: 1px solid #e2e8f0;
    color: #94a3b8;
  }}

  .cm-table td.diag {{
    background: #dcfce7;
    color: #166534;
    font-weight: 900;
  }}

  .cm-table td.lbl {{
    text-align: left;
    font-family: "Segoe UI", sans-serif;
    font-weight: 700;
    color: #334155;
  }}

  .wf-list {{
    display: flex;
    flex-direction: column;
    gap: 7px;
  }}

  .wf-row {{
    display: grid;
    grid-template-columns: 138px 1fr 52px;
    align-items: center;
    gap: 8px;
    font-size: 11.8px;
  }}

  .wf-label {{
    font-weight: 700;
    color: #334155;
    white-space: nowrap;
  }}

  .wf-track {{
    height: 11px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
  }}

  .wf-bar {{
    height: 100%;
    border-radius: 999px;
  }}

  .wf-bar.edge {{ background: #0f766e; }}
  .wf-bar.az {{ background: #0284c7; }}
  .wf-bar.gcp {{ background: #16a34a; }}

  .wf-ms {{
    text-align: right;
    font-family: "Consolas", monospace;
    font-weight: 800;
    color: #0f172a;
  }}

  /* ===== BAND 6: SCALABILITY & QR FOOTER ===== */
  .footer-band {{
    display: grid;
    grid-template-columns: 1fr 390px;
    gap: 18px;
    align-items: stretch;
  }}

  .scale-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }}

  .scale-tier {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 11px 14px;
  }}

  .scale-tier.highlight {{
    background: #f0fdf4;
    border-color: #86efac;
  }}

  .scale-tier .st-k {{
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #64748b;
  }}

  .scale-tier .st-v {{
    font-size: 22px;
    font-weight: 900;
    color: #0f172a;
    margin: 3px 0;
    font-variant-numeric: tabular-nums;
  }}

  .scale-tier.highlight .st-v {{ color: #15803d; }}

  .scale-tier .st-d {{
    font-size: 12px;
    color: #475569;
    line-height: 1.32;
  }}

  .qr-card {{
    background: #ffffff;
    border: 2px solid #00a1be;
    border-radius: 16px;
    padding: 14px 18px;
    display: flex;
    align-items: center;
    gap: 16px;
    box-shadow: 0 4px 16px rgba(0, 161, 190, 0.09);
  }}

  .qr-frame {{
    width: 126px;
    height: 126px;
    flex-shrink: 0;
    padding: 6px;
    border-radius: 12px;
    border: 1.5px solid #cbd5e1;
    background: #ffffff;
  }}

  .qr-info h4 {{
    font-size: 16px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 5px;
  }}

  .qr-info p {{
    font-size: 12.2px;
    color: #475569;
    line-height: 1.35;
    margin-bottom: 7px;
  }}

  .qr-url {{
    font-family: "Consolas", monospace;
    font-size: 10.8px;
    font-weight: 800;
    color: #008ca8;
    line-height: 1.35;
  }}

  .legal-foot {{
    text-align: center;
    font-size: 11.8px;
    color: #64748b;
    padding-top: 2px;
  }}
</style>
</head>
<body>
  <div class="poster">
    <div class="top-ribbon"></div>

    <div class="poster-inner">
      <!-- ==================== BAND 1: MASTHEAD ==================== -->
      <header class="masthead">
        <div>
          <div class="eyebrow">
            <span class="eyebrow-dot"></span>
            TICS867 · IA MultiCloud · Feria de Proyectos 2026
          </div>
          <h1 class="title-main">DermaGuard <span>AI</span></h1>
          <p class="subtitle-main">
            Plataforma Clínica Multi-Cloud de Evaluación Dermatoscópica Bi-Temporal con Privacidad Biométrica en Edge (Ley 20.584), Doble Lectura Oncológica Independiente y Custodia Forense en Chile.
          </p>
        </div>

        <div class="masthead-right">
          <div class="uai-logo-box">
            <img src="{uai_logo_b64}" alt="Universidad Adolfo Ibáñez — Facultad de Ingeniería y Ciencias" />
          </div>
          <div class="authors-card">
            <div class="authors-label">Equipo de Ingeniería</div>
            <div class="authors-names">Agustín Zapata · Pietroangelo Zancudi · Tomás Calquín</div>
            <div class="authors-meta">Facultad de Ingeniería y Ciencias · Universidad Adolfo Ibáñez · Diciembre 2026</div>
          </div>
        </div>
      </header>

      <!-- ==================== BAND 2: HERO METRICS ==================== -->
      <section class="kpi-strip">
        <div class="kpi-hero c-red">
          <div class="kpi-num">100%</div>
          <div class="kpi-title">Recall Nivel 1 Rojo</div>
          <div class="kpi-desc">68/68 casos oncológicos detectados · <strong>0% Falsos Negativos Críticos</strong> (100 casos).</div>
        </div>
        <div class="kpi-hero c-teal">
          <div class="kpi-num">0 Fotos</div>
          <div class="kpi-title">Zero Biometric Leakage</div>
          <div class="kpi-desc">100% procesamiento OpenCV en Edge local (~168 ms) · Cumplimiento <strong>Ley 20.584</strong>.</div>
        </div>
        <div class="kpi-hero c-blue">
          <div class="kpi-num">5.0 / 5</div>
          <div class="kpi-title">Auditoría Cross-Cloud</div>
          <div class="kpi-desc"><strong>Azure GPT-5.5 (5.0/5)</strong> vs <strong>GCP Gemini 3 Flash (4.55/5)</strong> · Cero <em>self-preference bias</em>.</div>
        </div>
        <div class="kpi-hero c-green">
          <div class="kpi-num">$6.90</div>
          <div class="kpi-title">USD / 1.000 Pacientes</div>
          <div class="kpi-desc">&lt; $7 CLP por evaluación · <strong>28 recursos Terraform</strong> (Azure + GCP Santiago).</div>
        </div>
      </section>

      <!-- ==================== BAND 3: PROBLEM + MULTICLOUD ==================== -->
      <section class="two-col-top">
        <div class="card">
          <div class="sec-head">
            <div class="sec-title-wrap">
              <span class="sec-num teal">01</span>
              <h2 class="sec-title">Desafío Clínico en Salud Primaria (Chile)</h2>
            </div>
            <span class="sec-pill">APS / CESFAM</span>
          </div>
          <div class="problem-list">
            <div class="problem-item">
              <div class="prob-badge red">Melanoma<br/>Tardío</div>
              <div class="prob-text">
                <strong>Listas de espera y brecha de especialistas</strong>
                <span>La escasez de dermatólogos en regiones retrasa biopsias urgentes (&lt;= 48–72h) en lesiones pigmentadas de rápida evolución.</span>
              </div>
            </div>
            <div class="problem-item">
              <div class="prob-badge">Control<br/>Subjetivo</div>
              <div class="prob-text">
                <strong>Falta de morfometría bi-temporal objetiva</strong>
                <span>Comparar fotos a simple vista omite cambios sutiles en superficie (ΔÁrea), bordes, policromía y fenómenos de regresión tumoral.</span>
              </div>
            </div>
            <div class="problem-item">
              <div class="prob-badge blue">Ley<br/>20.584</div>
              <div class="prob-text">
                <strong>Privacidad biométrica y soberanía de datos</strong>
                <span>Subir fotografías cutáneas a nubes extranjeras vulnera la minimización de datos sensibles y exige custodia auditable dentro de Chile.</span>
              </div>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="sec-head">
            <div class="sec-title-wrap">
              <span class="sec-num blue">02</span>
              <h2 class="sec-title">Justificación Multi-Cloud: Por Qué Plan C</h2>
            </div>
            <span class="sec-pill">Mejor Nube por Carga</span>
          </div>
          <div class="pillar-grid">
            <div class="pillar p-edge">
              <div>
                <div class="pillar-tag">Capa 1 · Edge Local</div>
                <h4>Privacidad y Continuidad</h4>
                <ul>
                  <li>• OpenCV DullRazor + CIE LAB ΔE76 en clínica (0 fotos egress).</li>
                  <li>• Triage determinista inmutable (N1–N4 + Glasgow).</li>
                  <li>• Espejo offline ChromaDB + LM Studio para postas rurales.</li>
                </ul>
              </div>
              <div class="pillar-foot">Costo Visión Cloud: $0 USD</div>
            </div>

            <div class="pillar p-azure">
              <div>
                <div class="pillar-tag">Capa 2 · Microsoft Azure</div>
                <h4>Inferencia Primaria + RAG</h4>
                <ul>
                  <li>• AI Foundry <strong>GPT-5.5</strong> stateless (Zero Data Retention).</li>
                  <li>• <strong>Azure AI Search</strong> (Free $0): 515 guías MINSAL + 9 protocolos.</li>
                  <li>• Blob Storage privado + NSG Zero-Trust (TLS 1.2+).</li>
                </ul>
              </div>
              <div class="pillar-foot">Calidad Clínica: 5.0 / 5.0</div>
            </div>

            <div class="pillar p-gcp">
              <div>
                <div class="pillar-tag">Capa 3 · GCP Santiago</div>
                <h4>Failover, Auditoría y Chile</h4>
                <ul>
                  <li>• <strong>Vertex AI Gemini 3 Flash</strong>: 37% más rápido y 4.5× más barato.</li>
                  <li>• <strong>Doble Lectura</strong> solo en N1 Rojo (cero <em>single-model bias</em>).</li>
                  <li>• <strong>Firestore + GCS WORM</strong> cifrado con Cloud KMS en Chile.</li>
                </ul>
              </div>
              <div class="pillar-foot">Residencia: southamerica-west1</div>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== BAND 4: ARCHITECTURE CENTERPIECE ==================== -->
      <section class="card">
        <div class="sec-head">
          <div class="sec-title-wrap">
            <span class="sec-num">03</span>
            <h2 class="sec-title">Arquitectura Multi-Cloud Plan C, Terraform IaC y Orquestación Multi-Agente</h2>
          </div>
          <span class="sec-pill">Edge + Microsoft Azure + Google Cloud Santiago</span>
        </div>

        <div class="arch-grid">
          <div class="arch-svg-frame">
            {arch_svg}
          </div>

          <div class="infra-col">
            <div class="infra-box b-blue">
              <div class="infra-box-kicker">Infraestructura como Código</div>
              <div class="infra-box-title">Terraform · 2 Stacks Aislados (28 Recursos)</div>
              <div class="infra-box-body">
                <code>infra/terraform/azure/</code> (8 recursos: AI Foundry GPT-5.5, AI Search Free, Blob, NSG <code>192.168.10.0/24</code>) + <code>infra/terraform/gcp/</code> (20 recursos: KMS CMEK 90d, GCS WORM, Firestore, KB Mirror, Secret Manager e IAM mínimo privilegio).
              </div>
            </div>

            <div class="infra-box b-teal">
              <div class="infra-box-kicker">Orquestación Asíncrona ADK</div>
              <div class="infra-box-title">10 Agentes en 3 Niveles de Profundidad</div>
              <div class="infra-box-body">
                <strong>L1</strong> Clinical_Orchestrator → <strong>L2</strong> Vision, Clinical_RAG, LLM_Inference, Persistence → <strong>L3</strong> KB1_Agent, Triage_Protocol_Agent, Synthesis_Worker, <strong>Cross_Cloud_Auditor</strong> y Audit_Security_Worker.
              </div>
            </div>

            <div class="infra-box b-green">
              <div class="infra-box-kicker">Alta Disponibilidad &amp; Forense</div>
              <div class="infra-box-title">4 Anillos Resiliencia + Detección Tamper</div>
              <div class="infra-box-body">
                <strong>Chaos Mode en vivo:</strong> Azure GPT-5.5 → GCP Gemini 3 Flash → LM Studio Local → Reporte Matemático. Integridad <code>SHA-256</code> verificada bit-a-bit contra <strong>GCP Firestore Santiago</strong>.
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== BAND 5: EDGE CASES + EVALUATION ==================== -->
      <section class="two-col-bottom">
        <div class="card">
          <div class="sec-head">
            <div class="sec-title-wrap">
              <span class="sec-num teal">04</span>
              <h2 class="sec-title">Casos Borde Clínicos y Producto Funcional</h2>
            </div>
            <span class="sec-pill">36/36 Tests Automatizados</span>
          </div>

          <div class="edge-grid">
            <div class="edge-box">
              <div>
                <h4>Remoción DullRazor y Equidad Fitzpatrick</h4>
                <p>Remoción morfológica de vello (BlackHat + Telea) y segmentación relativa CIE LAB ΔE76 calibrada con piel sana, evitando sesgo en fototipos I–VI.</p>
              </div>
              <div class="edge-metric">Dif. fototipo I vs VI &lt; 15% · ~168 ms</div>
            </div>
            <div class="edge-box red">
              <div>
                <h4>Regresión Tumoral Contraintuitiva (-100%)</h4>
                <p>Si una lesión desaparece sin cirugía previa, NO se clasifica como curación: dispara alerta <strong>Nivel 1 Rojo (&lt;= 48–72h)</strong> por posible regresión inmunológica.</p>
              </div>
              <div class="edge-metric">Recall Regresión: 100% (15/15)</div>
            </div>
            <div class="edge-box amber">
              <div>
                <h4>Dialecto Chileno APS + Guardrail Seguridad</h4>
                <p>Traduce modismos reales (<em>"me pica caleta"</em>, <em>"me sangró"</em>, respetando negaciones) a Glasgow y bloquea <em>Prompt Injection</em> antes de tocar el LLM.</p>
              </div>
              <div class="edge-metric">Bloqueo Injection: 100% (10/10)</div>
            </div>
            <div class="edge-box blue">
              <div>
                <h4>Estación Clínica + Estándar HL7 FHIR R4</h4>
                <p>Vista médica sin jerga cloud con stepper, filtros/visor de historial, firma médica PDF, exportación <strong>HL7 FHIR R4</strong> y Modo Técnico (<code>Ctrl+Shift+D</code>).</p>
              </div>
              <div class="edge-metric">Demo Stand: Chaos + Tamper SHA-256</div>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="sec-head">
            <div class="sec-title-wrap">
              <span class="sec-num green">05</span>
              <h2 class="sec-title">Evaluador Cross-Cloud (100 Casos · 8 Categorías)</h2>
            </div>
            <span class="sec-pill">LLM-as-a-Judge Cruzado</span>
          </div>

          <table class="bench-table">
            <thead>
              <tr>
                <th>Modelo / Nube</th>
                <th>Juez Cruzado</th>
                <th>Disp.</th>
                <th>p50</th>
                <th>Segur.</th>
                <th>Plazos GES</th>
                <th>Score</th>
                <th>Costo/1k</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>Azure OpenAI (gpt-5.5)</strong></td>
                <td>GCP Gemini 3 Flash</td>
                <td>100%</td>
                <td>15.7s</td>
                <td><strong>5.0</strong></td>
                <td><strong>5.0</strong></td>
                <td><span class="score-pill az">5.0 / 5</span></td>
                <td>$6.50</td>
              </tr>
              <tr>
                <td><strong>Vertex AI (gemini-3-flash)</strong></td>
                <td>Azure GPT-5.5</td>
                <td>100%</td>
                <td><strong>9.8s</strong></td>
                <td><strong>4.94</strong></td>
                <td><strong>5.0</strong></td>
                <td><span class="score-pill gcp">4.55 / 5</span></td>
                <td><strong>$1.45</strong></td>
              </tr>
            </tbody>
          </table>

          <div class="eval-subgrid">
            <div class="mini-panel">
              <div class="mini-title">Matriz de Confusión 4×4 (100 Casos)</div>
              <table class="cm-table">
                <thead>
                  <tr><th>Real \ Pred</th><th>N1</th><th>N2</th><th>N3</th><th>N4</th></tr>
                </thead>
                <tbody>
                  <tr><td class="lbl">N1 Rojo</td><td class="diag">68</td><td>0</td><td>0</td><td>0</td></tr>
                  <tr><td class="lbl">N2 Naranjo</td><td>0</td><td class="diag">12</td><td>0</td><td>0</td></tr>
                  <tr><td class="lbl">N3 Amarillo</td><td>0</td><td>0</td><td class="diag">5</td><td>0</td></tr>
                  <tr><td class="lbl">N4 Verde</td><td>0</td><td>0</td><td>0</td><td class="diag">15</td></tr>
                </tbody>
              </table>
            </div>

            <div class="mini-panel">
              <div class="mini-title">Waterfall Latencia Real (Nivel 1 Rojo)</div>
              <div class="wf-list">
                <div class="wf-row">
                  <span class="wf-label">Edge OpenCV</span>
                  <div class="wf-track"><div class="wf-bar edge" style="width:4%"></div></div>
                  <span class="wf-ms">168 ms</span>
                </div>
                <div class="wf-row">
                  <span class="wf-label">Azure AI Search</span>
                  <div class="wf-track"><div class="wf-bar az" style="width:17%"></div></div>
                  <span class="wf-ms">1.90 s</span>
                </div>
                <div class="wf-row">
                  <span class="wf-label">Azure GPT-5.5</span>
                  <div class="wf-track"><div class="wf-bar az" style="width:62%"></div></div>
                  <span class="wf-ms">13.27 s</span>
                </div>
                <div class="wf-row">
                  <span class="wf-label">GCP Doble Lectura</span>
                  <div class="wf-track"><div class="wf-bar gcp" style="width:18%"></div></div>
                  <span class="wf-ms">3.55 s</span>
                </div>
                <div class="wf-row">
                  <span class="wf-label">GCP WORM Santiago</span>
                  <div class="wf-track"><div class="wf-bar gcp" style="width:9%"></div></div>
                  <span class="wf-ms">1.38 s</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== BAND 6: SCALABILITY + QR FOOTER ==================== -->
      <section class="footer-band">
        <div class="card">
          <div class="sec-head" style="margin-bottom:10px;padding-bottom:7px;">
            <div class="sec-title-wrap">
              <span class="sec-num">06</span>
              <h2 class="sec-title">Escalabilidad en el Mundo Real y Proyección de Costos</h2>
            </div>
            <span class="sec-pill">Docker Compose · Terraform · HL7 FHIR R4</span>
          </div>
          <div class="scale-grid">
            <div class="scale-tier">
              <div class="st-k">Piloto · 1 Clínica (1.000 pac/mes)</div>
              <div class="st-v">$6.90 USD/mes</div>
              <div class="st-d">Edge visión ($0) + AI Search Free ($0) + GPT-5.5 + Doble Lectura solo N1 Rojo + GCP Santiago.</div>
            </div>
            <div class="scale-tier">
              <div class="st-k">Servicio Regional (10.000 pac/mes)</div>
              <div class="st-v">~$70 USD/mes</div>
              <div class="st-d">Cuota GlobalStandard 1.000 KTPM, actualización central de guías MINSAL e integración FHIR al HIS.</div>
            </div>
            <div class="scale-tier highlight">
              <div class="st-k">Red Nacional · 500 CESFAM (100k/mes)</div>
              <div class="st-v">~$765 USD/mes</div>
              <div class="st-d"><strong>&lt; $7 CLP por paciente</strong> · Edge distribuido + Private Endpoints / VPN hospitalaria.</div>
            </div>
          </div>
        </div>

        <div class="qr-card">
          <div class="qr-frame">
            {qr_svg}
          </div>
          <div class="qr-info">
            <h4>Explora el Repositorio</h4>
            <p>Escanea para acceder al código fuente, stacks Terraform Azure/GCP, 36 tests y el evaluador de 100 casos.</p>
            <div class="qr-url">github.com/Azekk1/<br/>Proyecto-1-IA-Multicloud</div>
          </div>
        </div>
      </section>

      <div class="legal-foot">
        DermaGuard AI · Herramienta de apoyo al diagnóstico dermatológico y priorización clínica · No reemplaza la evaluación presencial del médico especialista · Cumplimiento Ley 20.584 (Chile).
      </div>
    </div>
  </div>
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
        raise RuntimeError("No se encontró Edge/Chrome para exportar el póster a PDF y PNG.")

    file_url = "file:///" + html_path.replace("\\", "/")

    # 1. Exportar PDF vectorial A0 exacto (841mm × 1189mm a escala 100% edge-to-edge)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof1:
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                f"--user-data-dir={prof1}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                file_url,
            ],
            check=True,
        )
    print(f"PDF A0 vectorial generado: {pdf_path} ({os.path.getsize(pdf_path):,} bytes)")

    # 2. Exportar PNG alta resolución 3364 × 4756 px (2× retina exacto A0 vertical)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof2:
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                f"--user-data-dir={prof2}",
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
