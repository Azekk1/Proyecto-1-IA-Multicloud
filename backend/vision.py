"""
Motor de Visión Computacional Perimetral Avanzado (Edge) — DermaGuard AI.
- Algoritmo DullRazor (Black-Hat morfológico + Inpainting Telea) para remoción de vello dermatoscópico.
- Control de calidad fotográfica (detección de desenfoque y sobre/subexposición).
- Segmentación en espacio CIE L*a*b* estándar (ΔE76 calibrado) adaptativa a fototipos Fitzpatrick I–VI.
- Extracción ABCDE completa: Asimetría axial, Bordes/Circularidad, Policromía CIE LAB y Evolución bi-temporal.
"""

import base64
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np


class ImageQualityGuardrailError(ValueError):
    """Error estructurado del guardrail de visión Edge ante imágenes inválidas o incompatibles."""

    def __init__(
        self,
        message: str,
        reasons: List[str],
        recommendations: List[str],
        diagnostics: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.reasons = reasons
        self.recommendations = recommendations
        self.diagnostics = diagnostics or {}


def _estimate_skin_pixel_ratio(bgr_img: np.ndarray) -> float:
    """
    Estima la fracción de píxeles compatibles con tejido cutáneo humano en todos los
    fototipos Fitzpatrick I–VI (espacio YCrCb + calidez R >= B), excluyendo fondos
    no dermatológicos (documentos blancos, capturas de pantalla, paisajes o barras negras).
    """
    if bgr_img.size == 0:
        return 0.0
    ycrcb = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2YCrCb)
    y = ycrcb[:, :, 0]
    cr = ycrcb[:, :, 1]
    cb = ycrcb[:, :, 2]
    b = bgr_img[:, :, 0].astype(np.int16)
    r = bgr_img[:, :, 2].astype(np.int16)
    skin_mask = (
        (y >= 20)
        & (cr >= 130)
        & (cr <= 185)
        & (cb >= 72)
        & (cb <= 136)
        & (r >= b - 5)
        & ((r - b) >= 4)
    )
    return round(float(np.mean(skin_mask)), 3)


def _select_best_lesion_contour(
    contours: Any,
    crop_h: int,
    crop_w: int,
) -> Tuple[Optional[np.ndarray], bool, float, int]:
    """
    Selecciona el contorno más compatible con una lesión cutánea dentro del ROI.
    Prioriza contornos compactos (circularidad >= 0.25) y contenidos (cobertura <= 72%
    del ROI y <= 2 bordes tocados) para evitar que una ceja o sombra perimetral desplace
    al lunar real dentro del recuadro.

    Retorna: (contorno_elegido, non_lesion_artifact, roi_coverage_ratio, edges_touched).
    """
    roi_area = max(float(crop_h * crop_w), 1.0)
    plausible: List[Tuple[float, np.ndarray, float, int]] = []
    fallback: List[Tuple[float, np.ndarray, float, int]] = []

    for cnt in contours:
        area = float(cv2.contourArea(cnt))
        if area < 30.0:
            continue
        perimeter = float(cv2.arcLength(cnt, True))
        raw_circ = (4.0 * np.pi * area) / (perimeter ** 2) if perimeter > 0 else 0.0
        circ = min(1.0, max(0.0, raw_circ))
        cov = area / roi_area
        bx, by, bw, bh = cv2.boundingRect(cnt)
        edges_touched = sum([
            bx <= 3,
            by <= 3,
            (bx + bw) >= (crop_w - 3),
            (by + bh) >= (crop_h - 3),
        ])
        item = (area, cnt, cov, edges_touched)
        fallback.append(item)
        if circ >= 0.25 and cov <= 0.72 and edges_touched <= 2:
            plausible.append(item)

    if plausible:
        _, best_cnt, cov, edges = max(plausible, key=lambda x: x[0])
        return best_cnt, False, round(cov, 3), edges

    if fallback:
        _, best_cnt, cov, edges = max(fallback, key=lambda x: x[0])
        perimeter = float(cv2.arcLength(best_cnt, True))
        area = float(cv2.contourArea(best_cnt))
        circ = min(1.0, max(0.0, (4.0 * np.pi * area) / (perimeter ** 2))) if perimeter > 0 else 0.0
        is_artifact = circ < 0.24 or cov > 0.72 or edges >= 3
        return best_cnt, is_artifact, round(cov, 3), edges

    return None, False, 0.0, 0


def _bgr_to_cie_lab(bgr_img: np.ndarray) -> np.ndarray:
    """
    Convierte BGR de OpenCV al espacio CIE L*a*b* estándar:
      - L* en [0, 100]
      - a*, b* en [-128, 127]
    """
    lab = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[:, :, 0] = lab[:, :, 0] * (100.0 / 255.0)
    lab[:, :, 1] = lab[:, :, 1] - 128.0
    lab[:, :, 2] = lab[:, :, 2] - 128.0
    return lab


def _detect_and_inpaint_glare(crop_bgr: np.ndarray) -> Tuple[np.ndarray, float, bool]:
    """
    Detecta reflejos especulares de flash o burbujas de gel de inmersión dermatoscópica
    (alta luminancia V >= 242 y baja saturación S <= 38) y aplica inpainting si es localizado
    (0.5% < área <= 18%) para evitar fragmentación artificial del contorno lesional.
    """
    h, w, _ = crop_bgr.shape
    if h < 16 or w < 16:
        return crop_bgr, 0.0, False

    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    glare_mask = ((hsv[:, :, 2] >= 242) & (hsv[:, :, 1] <= 38)).astype(np.uint8) * 255
    glare_px = int(np.count_nonzero(glare_mask))
    glare_pct = round((glare_px / max(float(h * w), 1.0)) * 100.0, 2)
    glare_warning = glare_pct >= 0.8

    if 0.5 < glare_pct <= 18.0:
        dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        glare_mask = cv2.dilate(glare_mask, dil, iterations=1)
        cleaned = cv2.inpaint(crop_bgr, glare_mask, 3, cv2.INPAINT_TELEA)
        return cleaned, glare_pct, glare_warning

    return crop_bgr, glare_pct, glare_warning


def _detect_vignetting(img: np.ndarray) -> bool:
    """
    Detecta viñeteo circular / sombra de tubo dermatoscópico cuando la luminancia de las
    4 esquinas extremas cae por debajo del 35% de la luminancia central.
    """
    h, w, _ = img.shape
    if h < 40 or w < 40:
        return False
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    ch, cw = max(6, int(h * 0.08)), max(6, int(w * 0.08))
    corners = np.concatenate([
        gray[:ch, :cw].ravel(),
        gray[:ch, -cw:].ravel(),
        gray[-ch:, :cw].ravel(),
        gray[-ch:, -cw:].ravel(),
    ])
    center = gray[int(h * 0.25):int(h * 0.75), int(w * 0.25):int(w * 0.75)]
    center_med = float(np.median(center))
    if center_med < 25.0:
        return False
    return float(np.median(corners)) < (center_med * 0.35)


def _compute_skin_ita_fitzpatrick(skin_lab_median: np.ndarray) -> Tuple[float, str]:
    """
    Calcula el Individual Typology Angle (ITA° = arctan((L* - 50) / b*) * 180 / pi) sobre la piel
    sana perilesional (estándar Chardon et al.) para auditar equidad en fototipos Fitzpatrick I–VI.
    """
    l_val = float(skin_lab_median[0])
    b_val = float(skin_lab_median[2])
    denom = b_val if abs(b_val) >= 0.5 else (0.5 if b_val >= 0 else -0.5)
    ita = float(np.degrees(np.arctan((l_val - 50.0) / denom)))
    if ita > 41.0:
        group = "I-II (Clara)"
    elif ita >= 10.0:
        group = "III-IV (Intermedia)"
    else:
        group = "V-VI (Oscura)"
    return round(ita, 1), group


def _apply_dullrazor(crop_bgr: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    Implementación clínica de DullRazor para eliminar vello oscuro sobre lesiones cutáneas:
      1. Filtro morfológico Black-Hat sobre luminancia para detectar estructuras lineales finas oscuras.
      2. Filtrado de contornos por elongación/grosor (preserva la masa pigmentada de la lesión).
      3. Reconstrucción de piel/lesión mediante inpainting (algoritmo Telea).
    Retorna: (imagen_limpia, porcentaje_area_vello_removido).
    """
    h, w, _ = crop_bgr.shape
    if h < 16 or w < 16:
        return crop_bgr, 0.0

    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    k_size = max(5, min(11, int(min(h, w) * 0.06) | 1))
    kernel = cv2.getStructuringElement(cv2.MORPH_CROSS, (k_size, k_size))
    blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)

    _, raw_mask = cv2.threshold(blackhat, 22, 255, cv2.THRESH_BINARY)

    # Filtrar solo filamentos finos y alargados (evita borrar lesiones pequeñas redondas)
    hair_mask = np.zeros_like(raw_mask)
    contours, _ = cv2.findContours(raw_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    roi_area = float(h * w)

    for cnt in contours:
        area = float(cv2.contourArea(cnt))
        if area < 6.0 or area > roi_area * 0.08:
            continue
        perimeter = float(cv2.arcLength(cnt, True))
        if perimeter <= 0:
            continue
        compactness = (4.0 * np.pi * area) / (perimeter ** 2)
        # Los cabellos son estructuras muy delgadas (baja compacidad < 0.28)
        if compactness < 0.28:
            cv2.drawContours(hair_mask, [cnt], -1, (255,), -1)

    hair_pixels = int(np.count_nonzero(hair_mask))
    hair_pct = round((hair_pixels / max(roi_area, 1.0)) * 100.0, 2)

    if hair_pixels == 0:
        return crop_bgr, 0.0

    dil_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    hair_mask = cv2.dilate(hair_mask, dil_kernel, iterations=1)
    inpainted = cv2.inpaint(crop_bgr, hair_mask, 3, cv2.INPAINT_TELEA)
    return inpainted, hair_pct


def _assess_image_quality(crop_bgr: np.ndarray, crop_lab: np.ndarray) -> Dict[str, Any]:
    """
    Evalúa nitidez (desenfoque por gradiente Laplaciano) e iluminación (luminancia media CIE L*).
    """
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    # Evaluar nitidez en la cola superior de bordes para no penalizar fondos lisos o sintéticos
    edge_strength = float(np.percentile(np.abs(lap), 98))
    blur_warning = edge_strength < 12.0

    mean_l = float(np.mean(crop_lab[:, :, 0]))
    exposure_warning = mean_l < 15.0 or mean_l > 93.0
    exposure_note = None
    if mean_l < 15.0:
        exposure_note = "Imagen muy subexpuesta (oscura); verificar iluminación."
    elif mean_l > 93.0:
        exposure_note = "Imagen sobreexpuesta (reflejo de flash); riesgo de perder pigmentación sutil."

    return {
        "sharpness_score": round(edge_strength, 2),
        "blur_warning": blur_warning,
        "exposure_warning": exposure_warning,
        "exposure_note": exposure_note,
    }


def _compute_asymmetry_index(contour: np.ndarray, shape_hw: Tuple[int, int]) -> float:
    """
    Criterio A (ABCDE): Calcula el índice de asimetría axial por reflexión (0.0 = simétrico, 1.0 = asimétrico).
    Alinea la máscara binaria al centroide y eje principal del contorno antes de reflejar en X e Y.
    """
    h, w = shape_hw
    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.drawContours(mask, [contour], -1, (255,), -1)

    m = cv2.moments(mask)
    if m["m00"] <= 0:
        return 0.0

    cx = m["m10"] / m["m00"]
    cy = m["m01"] / m["m00"]

    angle = 0.0
    if len(contour) >= 5:
        try:
            (_, _), (_, _), angle = cv2.fitEllipse(contour)
        except cv2.error:
            angle = 0.0

    # Centrar y rotar al eje principal en un lienzo cuadrado
    side = max(h, w)
    rot = cv2.getRotationMatrix2D((cx, cy), angle, 1.0)
    rot[0, 2] += (side / 2.0) - cx
    rot[1, 2] += (side / 2.0) - cy

    aligned = cv2.warpAffine(mask, rot, (side, side), flags=cv2.INTER_NEAREST)
    binary = (aligned > 127).astype(np.uint8)
    total_px = float(np.sum(binary))
    if total_px <= 0:
        return 0.0

    flip_h = np.fliplr(binary)
    flip_v = np.flipud(binary)
    asym_h = float(np.sum(np.bitwise_xor(binary, flip_h))) / (2.0 * total_px)
    asym_v = float(np.sum(np.bitwise_xor(binary, flip_v))) / (2.0 * total_px)
    return round(min(1.0, max(0.0, 0.5 * (asym_h + asym_v))), 3)


def _compute_color_polychromy(crop_lab: np.ndarray, contour: np.ndarray) -> Tuple[float, bool]:
    """
    Criterio C (ABCDE): Calcula dispersión cromática CIE LAB dentro de la lesión.
    Lesiones con múltiples tonalidades (negro, café, azul-gris, rojo) presentan varianza alta.
    """
    h, w = crop_lab.shape[:2]
    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.drawContours(mask, [contour], -1, (255,), -1)
    lesion_pixels = crop_lab[mask > 0]
    if lesion_pixels.shape[0] < 20:
        return 0.0, False

    std_lab = np.std(lesion_pixels, axis=0)
    color_dispersion = float(np.linalg.norm(std_lab))
    polychromy_warning = color_dispersion >= 14.5
    return round(color_dispersion, 2), polychromy_warning


def _sample_local_healthy_skin(
    img: np.ndarray,
    rx: int,
    ry: int,
    rw: int,
    rh: int,
    crop_lab: np.ndarray,
) -> np.ndarray:
    """
    Muestrea piel sana circundante de forma adaptativa a fototipos Fitzpatrick I–VI.
    Prioriza anillo externo al ROI para evitar contaminación si el recuadro es ajustado.
    """
    h, w, _ = img.shape
    pad = max(4, int(min(rw, rh) * 0.12))

    ex1 = max(0, rx - pad)
    ey1 = max(0, ry - pad)
    ex2 = min(w, rx + rw + pad)
    ey2 = min(h, ry + rh + pad)

    outer_strips = []
    if ey1 < ry:
        outer_strips.append(img[ey1:ry, ex1:ex2])
    if (ry + rh) < ey2:
        outer_strips.append(img[ry + rh:ey2, ex1:ex2])
    if ex1 < rx:
        outer_strips.append(img[ry:ry + rh, ex1:rx])
    if (rx + rw) < ex2:
        outer_strips.append(img[ry:ry + rh, rx + rw:ex2])

    lab_pixels = []
    for strip in outer_strips:
        if strip.size > 0:
            smooth = cv2.GaussianBlur(strip, (3, 3), 0)
            lab_pixels.append(_bgr_to_cie_lab(smooth).reshape(-1, 3))

    if lab_pixels:
        all_outer = np.concatenate(lab_pixels, axis=0)
        if all_outer.shape[0] >= 50:
            return np.median(all_outer, axis=0)

    crop_h, crop_w, _ = crop_lab.shape
    b_thickness = max(2, int(min(crop_h, crop_w) * 0.10))
    border_pixels = np.concatenate([
        crop_lab[:b_thickness, :, :].reshape(-1, 3),
        crop_lab[-b_thickness:, :, :].reshape(-1, 3),
        crop_lab[:, :b_thickness, :].reshape(-1, 3),
        crop_lab[:, -b_thickness:, :].reshape(-1, 3),
    ], axis=0)
    return np.median(border_pixels, axis=0)


def process_lesion_image(
    image_bytes: bytes,
    roi_box: Optional[Dict[str, float]] = None,
    apply_dullrazor: bool = True,
) -> Tuple[Dict[str, Any], str]:
    """
    Segmentación dermatológica local asistida por ROI con DullRazor, control de calidad
    y métricas ABCDE completas (Asimetría, Bordes/Circularidad, Color/Policromía, Área).
    """
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("No se pudo decodificar el archivo de imagen.")

    h, w, _ = img.shape
    annotated = img.copy()

    # 1. Caso: Remisión completa o ausencia de lesión visible
    if not roi_box or roi_box.get("w", 0) <= 0.01 or roi_box.get("h", 0) <= 0.01:
        cv2.putText(
            annotated,
            "Sin lesion registrada (0 px)",
            (30, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 180, 0),
            2,
            cv2.LINE_AA,
        )
        _, buffer = cv2.imencode(".jpg", annotated)
        b64_img = f"data:image/jpeg;base64,{base64.b64encode(buffer.tobytes()).decode('utf-8')}"
        return {
            "area": 0.0,
            "circularity": 0.0,
            "asymmetry": 0.0,
            "color_dispersion": 0.0,
            "polychromy_warning": False,
            "hair_artifact_percent": 0.0,
            "glare_artifact_percent": 0.0,
            "glare_warning": False,
            "vignetting_warning": False,
            "border_clipped_warning": False,
            "non_lesion_artifact": False,
            "roi_coverage_ratio": 0.0,
            "skin_pixel_ratio": _estimate_skin_pixel_ratio(img),
            "roi_active": False,
            "skin_ita_degrees": None,
            "fitzpatrick_group": "No evaluable (sin lesión)",
            "sharpness_score": 0.0,
            "blur_warning": False,
            "exposure_warning": False,
            "exposure_note": None,
            "image_width": int(w),
            "image_height": int(h),
        }, b64_img

    # 2. Conversión de coordenadas relativas a píxeles absolutos
    rx = int(roi_box["x"] * w)
    ry = int(roi_box["y"] * h)
    rw = int(roi_box["w"] * w)
    rh = int(roi_box["h"] * h)

    rx = max(0, min(rx, w - 5))
    ry = max(0, min(ry, h - 5))
    rw = max(5, min(rw, w - rx))
    rh = max(5, min(rh, h - ry))

    # 3. Recorte aislado + DullRazor (vello) + Glare/Burbujas de gel + Calidad + Dominio Piel
    raw_crop = img[ry:ry + rh, rx:rx + rw]
    vignetting_warning = _detect_vignetting(img)
    skin_ratio_roi = _estimate_skin_pixel_ratio(raw_crop)
    skin_ratio_full = _estimate_skin_pixel_ratio(img)
    skin_pixel_ratio = max(skin_ratio_roi, skin_ratio_full)
    hair_pct = 0.0
    crop_clean = raw_crop
    if apply_dullrazor:
        crop_clean, hair_pct = _apply_dullrazor(raw_crop)
    crop_clean, glare_pct, glare_warning = _detect_and_inpaint_glare(crop_clean)

    crop_smooth = cv2.GaussianBlur(crop_clean, (5, 5), 0)
    crop_lab = _bgr_to_cie_lab(crop_smooth)
    quality = _assess_image_quality(raw_crop, crop_lab)

    # 4. Referencia de piel sana adaptativa (Fitzpatrick I–VI + ángulo ITA°)
    local_skin_median = _sample_local_healthy_skin(img, rx, ry, rw, rh, crop_lab)
    skin_ita_deg, fitzpatrick_group = _compute_skin_ita_fitzpatrick(local_skin_median)

    # 5. Distancia cromática CIE76 ΔE respecto a la piel circundante
    delta_e = np.linalg.norm(crop_lab - local_skin_median, axis=2)

    max_contrast = float(np.percentile(delta_e, 95))
    selected_area = 0.0
    circularity = 0.0
    asymmetry = 0.0
    color_dispersion = 0.0
    polychromy_warning = False
    border_clipped_warning = False
    non_lesion_artifact = False
    roi_coverage_ratio = 0.0

    if max_contrast >= 6.0:
        norm_dst = np.empty_like(delta_e, dtype=np.float32)
        norm_diff = cv2.normalize(delta_e, norm_dst, 0.0, 255.0, cv2.NORM_MINMAX).astype(np.uint8)
        _, thresh = cv2.threshold(norm_diff, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)

        thresh[:2, :] = 0
        thresh[-2:, :] = 0
        thresh[:, :2] = 0
        thresh[:, -2:] = 0

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            main_cnt, non_lesion_artifact, roi_coverage_ratio, edges_touched = _select_best_lesion_contour(
                contours, crop_clean.shape[0], crop_clean.shape[1]
            )
            area = float(cv2.contourArea(main_cnt)) if main_cnt is not None else 0.0

            if main_cnt is not None and area >= 30.0:
                selected_area = area
                perimeter = float(cv2.arcLength(main_cnt, True))
                raw_circ = (4.0 * np.pi * selected_area) / (perimeter ** 2) if perimeter > 0 else 0.0
                circularity = min(1.0, max(0.0, raw_circ))
                asymmetry = _compute_asymmetry_index(main_cnt, (crop_clean.shape[0], crop_clean.shape[1]))
                color_dispersion, polychromy_warning = _compute_color_polychromy(crop_lab, main_cnt)
                border_clipped_warning = edges_touched >= 2

                global_cnt = main_cnt.copy()
                global_cnt[:, :, 0] += rx
                global_cnt[:, :, 1] += ry

                cv2.drawContours(annotated, [global_cnt], -1, (0, 255, 0), 2)
                cv2.rectangle(annotated, (rx, ry), (rx + rw, ry + rh), (255, 120, 0), 2)
                cv2.putText(
                    annotated,
                    f"Area: {int(selected_area)} px | Circ: {round(circularity, 2)} | Asym: {round(asymmetry, 2)}",
                    (rx, max(25, ry - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.52,
                    (255, 120, 0),
                    2,
                    cv2.LINE_AA,
                )

    if selected_area == 0.0:
        cv2.rectangle(annotated, (rx, ry), (rx + rw, ry + rh), (0, 180, 0), 1)
        cv2.putText(
            annotated,
            "Sin lesion detectada en ROI (0 px)",
            (rx, max(25, ry - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 180, 0),
            2,
            cv2.LINE_AA,
        )

    _, buffer = cv2.imencode(".jpg", annotated)
    b64_img = f"data:image/jpeg;base64,{base64.b64encode(buffer.tobytes()).decode('utf-8')}"

    return {
        "area": round(selected_area, 2),
        "circularity": round(circularity, 3),
        "asymmetry": round(asymmetry, 3),
        "color_dispersion": color_dispersion,
        "polychromy_warning": polychromy_warning,
        "hair_artifact_percent": hair_pct,
        "glare_artifact_percent": glare_pct,
        "glare_warning": glare_warning,
        "vignetting_warning": vignetting_warning,
        "border_clipped_warning": border_clipped_warning,
        "non_lesion_artifact": non_lesion_artifact,
        "roi_coverage_ratio": roi_coverage_ratio,
        "skin_pixel_ratio": skin_pixel_ratio,
        "roi_active": True,
        "skin_ita_degrees": skin_ita_deg,
        "fitzpatrick_group": fitzpatrick_group,
        "sharpness_score": quality["sharpness_score"],
        "blur_warning": quality["blur_warning"],
        "exposure_warning": quality["exposure_warning"],
        "exposure_note": quality["exposure_note"],
        "image_width": int(w),
        "image_height": int(h),
    }, b64_img


def calculate_differential_metrics(
    metrics_1: Dict[str, Any],
    metrics_2: Dict[str, Any],
) -> Dict[str, Any]:
    a1 = float(metrics_1["area"])
    a2 = float(metrics_2["area"])
    c1 = float(metrics_1["circularity"])
    c2 = float(metrics_2["circularity"])
    asym1 = float(metrics_1.get("asymmetry", 0.0))
    asym2 = float(metrics_2.get("asymmetry", 0.0))
    col1 = float(metrics_1.get("color_dispersion", 0.0))
    col2 = float(metrics_2.get("color_dispersion", 0.0))

    w1 = int(metrics_1.get("image_width", 0))
    h1 = int(metrics_1.get("image_height", 0))
    w2 = int(metrics_2.get("image_width", 0))
    h2 = int(metrics_2.get("image_height", 0))

    scale_warning = False
    scale_note: Optional[str] = None
    if w1 > 0 and h1 > 0 and w2 > 0 and h2 > 0:
        px_total_1 = w1 * h1
        px_total_2 = w2 * h2
        ratio_diff = abs(px_total_2 - px_total_1) / max(px_total_1, 1)
        if ratio_diff > 0.05:
            scale_warning = True
            scale_note = (
                f"Las resoluciones difieren significativamente (Control 1: {w1}x{h1} vs "
                f"Control 2: {w2}x{h2}). Verificar calibración de distancia/escala en consulta."
            )

    if a1 > 0:
        delta_area_percent = round(((a2 - a1) / a1) * 100.0, 2)
    else:
        delta_area_percent = 0.0 if a2 == 0 else 100.0

    delta_circ = round(c2 - c1, 3)
    delta_asym = round(asym2 - asym1, 3)

    quality_warnings = []
    if metrics_1.get("blur_warning"):
        quality_warnings.append("Control 1 presenta baja nitidez (desenfoque detectado).")
    if metrics_2.get("blur_warning"):
        quality_warnings.append("Control 2 presenta baja nitidez (desenfoque detectado).")
    if metrics_1.get("exposure_note"):
        quality_warnings.append(f"Control 1: {metrics_1['exposure_note']}")
    if metrics_2.get("exposure_note"):
        quality_warnings.append(f"Control 2: {metrics_2['exposure_note']}")
    if metrics_1.get("glare_warning") or metrics_2.get("glare_warning"):
        quality_warnings.append("Reflejo especular / burbujas de gel detectadas y compensadas en preprocesamiento.")
    if metrics_1.get("vignetting_warning") or metrics_2.get("vignetting_warning"):
        quality_warnings.append("Viñeteo perimetral de lente dermatoscópica detectado (esquinas oscuras excluidas).")
    if metrics_1.get("border_clipped_warning") or metrics_2.get("border_clipped_warning"):
        quality_warnings.append("Lesión toca bordes del ROI; verificar encuadre completo en consulta presencial.")

    return {
        "control_1_area": a1,
        "control_2_area": a2,
        "delta_area_percent": delta_area_percent,
        "control_1_circularity": c1,
        "control_2_circularity": c2,
        "delta_circularity": delta_circ,
        "control_1_asymmetry": asym1,
        "control_2_asymmetry": asym2,
        "delta_asymmetry": delta_asym,
        "control_1_color_dispersion": col1,
        "control_2_color_dispersion": col2,
        "polychromy_warning": bool(metrics_2.get("polychromy_warning", False)),
        "hair_removed_c1_percent": float(metrics_1.get("hair_artifact_percent", 0.0)),
        "hair_removed_c2_percent": float(metrics_2.get("hair_artifact_percent", 0.0)),
        "glare_c1_percent": float(metrics_1.get("glare_artifact_percent", 0.0)),
        "glare_c2_percent": float(metrics_2.get("glare_artifact_percent", 0.0)),
        "glare_warning": bool(metrics_1.get("glare_warning") or metrics_2.get("glare_warning")),
        "vignetting_warning": bool(metrics_1.get("vignetting_warning") or metrics_2.get("vignetting_warning")),
        "border_clipped_warning": bool(metrics_1.get("border_clipped_warning") or metrics_2.get("border_clipped_warning")),
        "skin_ita_degrees": metrics_2.get("skin_ita_degrees") if metrics_2.get("skin_ita_degrees") is not None else metrics_1.get("skin_ita_degrees"),
        "fitzpatrick_group": metrics_2.get("fitzpatrick_group") or metrics_1.get("fitzpatrick_group"),
        "quality_warnings": quality_warnings,
        "scale_warning": scale_warning,
        "scale_note": scale_note,
    }


def validate_image_pair_coherence(
    metrics_1: Dict[str, Any],
    metrics_2: Dict[str, Any],
    diff: Dict[str, Any],
) -> None:
    """
    Guardrail perimetral de calidad y coherencia de imágenes (Edge Local, < 5 ms, $0 cloud).
    Detiene el análisis antes de invocar Azure/GCP o escribir registros forenses si detecta:
      1) Imagen fuera de dominio dermatológico (sin proporción compatible de piel Fitzpatrick I–VI).
      2) Artefacto no lesional dentro del ROI (ceja, sombra amplia o contorno pegado a bordes).
      3) Encuadres u orientaciones incompatibles entre Control 1 y Control 2 (posible foto equivocada).
      4) Salto de superficie físicamente implausible (ΔÁrea > +400%, p. ej. distinta escala/archivo).

    Respeta el caso de regresión tumoral completa (-100% cuando Control 2 se marca sin lesión).
    """
    reasons: List[str] = []
    recommendations: List[str] = []

    for label, m in (("Control 1 (Basal)", metrics_1), ("Control 2 (Actual)", metrics_2)):
        if not m.get("roi_active", True):
            continue
        skin_ratio = float(m.get("skin_pixel_ratio", 1.0))
        if skin_ratio < 0.25:
            reasons.append(
                f"{label} no parece corresponder a una fotografía cutánea dermatológica "
                f"(tejido cutáneo detectado: {round(skin_ratio * 100, 1)}%)."
            )
            recommendations.append(
                f"Verifique que en {label} haya cargado una foto real de piel y no un documento, pantalla u objeto."
            )
        if float(m.get("area", 0.0)) > 0.0 and bool(m.get("non_lesion_artifact", False)):
            reasons.append(
                f"{label} segmentó un artefacto o sombra amplia en lugar de un lunar delimitado "
                f"(circularidad {m.get('circularity')}, cobertura ROI {round(float(m.get('roi_coverage_ratio', 0.0)) * 100, 1)}%)."
            )
            recommendations.append(
                f"Dibuje el recuadro azul en {label} ajustado directamente sobre el lunar, excluyendo cejas, vello denso o bordes oscuros."
            )

    a1 = float(diff.get("control_1_area", 0.0))
    a2 = float(diff.get("control_2_area", 0.0))
    both_rois_active = bool(metrics_1.get("roi_active", True) and metrics_2.get("roi_active", True))
    if both_rois_active:
        w1, h1 = int(metrics_1.get("image_width", 0)), int(metrics_1.get("image_height", 0))
        w2, h2 = int(metrics_2.get("image_width", 0)), int(metrics_2.get("image_height", 0))
        if w1 > 0 and h1 > 0 and w2 > 0 and h2 > 0:
            asp1 = w1 / float(h1)
            asp2 = w2 / float(h2)
            aspect_ratio_jump = max(asp1 / asp2, asp2 / asp1)
            if aspect_ratio_jump > 1.65:
                reasons.append(
                    f"Encuadre u orientación incompatible entre controles "
                    f"(Control 1: {w1}×{h1} vs. Control 2: {w2}×{h2}; posible imagen equivocada)."
                )
                recommendations.append(
                    "Cargue dos fotografías correspondientes a la misma lesión con orientación y distancia equivalentes."
                )

    if a1 > 0.0 and a2 > 0.0:
        delta_area = float(diff.get("delta_area_percent", 0.0))
        if delta_area > 400.0:
            reasons.append(
                f"Variación de superficie físicamente implausible (+{delta_area}%), "
                "compatible con error de archivo, distinta distancia focal o encuadre incorrecto."
            )
            recommendations.append(
                "Confirme que ambas imágenes sean del mismo lunar tomadas a distancia/zoom comparable."
            )

    if reasons:
        # Eliminar recomendaciones duplicadas preservando orden
        unique_recs = list(dict.fromkeys(recommendations))
        raise ImageQualityGuardrailError(
            message=(
                "Captura bloqueada por el control de calidad local (posible imagen equivocada "
                "o recuadro fuera del lunar). No se enviaron datos a la nube ni se guardó el registro."
            ),
            reasons=reasons,
            recommendations=unique_recs,
            diagnostics={
                "control_1_area": a1,
                "control_2_area": a2,
                "delta_area_percent": diff.get("delta_area_percent"),
                "control_1_skin_ratio": metrics_1.get("skin_pixel_ratio"),
                "control_2_skin_ratio": metrics_2.get("skin_pixel_ratio"),
                "control_1_non_lesion_artifact": metrics_1.get("non_lesion_artifact"),
                "control_2_non_lesion_artifact": metrics_2.get("non_lesion_artifact"),
            },
        )
