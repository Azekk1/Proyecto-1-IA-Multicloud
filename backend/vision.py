"""
Motor de Visión Computacional Perimetral (Edge) — DermaGuard AI.
- Segmentación dermatológica local en espacio CIE LAB real (ΔE76 calibrado).
- Muestreo de piel sana periférica con margen externo seguro para evitar contaminación en ROIs ajustados.
- Detección de disparidad de resolución/escala entre Control 1 y Control 2.
"""

import cv2
import numpy as np
import base64
from typing import Tuple, Dict, Any, Optional


def _bgr_to_cie_lab(bgr_img: np.ndarray) -> np.ndarray:
    """
    Convierte una imagen BGR de OpenCV al espacio CIE L*a*b* estándar:
      - L* en [0, 100]  (OpenCV entrega [0, 255])
      - a* en [-128, 127] (OpenCV entrega [0, 255] con centro en 128)
      - b* en [-128, 127] (OpenCV entrega [0, 255] con centro en 128)
    Esto evita la sobreponderación de luminancia (~2.55x) al calcular distancia euclidiana ΔE76.
    """
    lab = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[:, :, 0] = lab[:, :, 0] * (100.0 / 255.0)
    lab[:, :, 1] = lab[:, :, 1] - 128.0
    lab[:, :, 2] = lab[:, :, 2] - 128.0
    return lab


def _sample_local_healthy_skin(
    img: np.ndarray,
    rx: int,
    ry: int,
    rw: int,
    rh: int,
    crop_lab: np.ndarray,
) -> np.ndarray:
    """
    Muestrea píxeles de piel sana circundante.
    Prioriza un anillo externo alrededor del ROI (cuando hay margen disponible en la imagen)
    para evitar que un recuadro ajustado contamine la referencia con píxeles de la lesión.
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

    # Fallback: marco perimetral interno del propio recorte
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
) -> Tuple[Dict[str, Any], str]:
    """
    Segmentación dermatológica local asistida por ROI:
    - Aísla la región recortada para evitar ruido externo.
    - Muestrea piel sana periférica en CIE L*a*b* estándar.
    - Extrae el contorno principal mediante desviación cromática ΔE76 + Otsu.
    """
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("No se pudo decodificar el archivo de imagen.")

    h, w, _ = img.shape
    annotated = img.copy()

    # 1. Caso: Remisión completa o usuario indicó ausencia de lesión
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

    # 3. Recorte aislado y conversión a CIE LAB estándar
    crop = img[ry:ry + rh, rx:rx + rw]
    crop_smooth = cv2.GaussianBlur(crop, (5, 5), 0)
    crop_lab = _bgr_to_cie_lab(crop_smooth)

    # 4. Referencia de piel sana local
    local_skin_median = _sample_local_healthy_skin(img, rx, ry, rw, rh, crop_lab)

    # 5. Distancia cromática CIE76 ΔE respecto a la piel circundante
    delta_e = np.linalg.norm(crop_lab - local_skin_median, axis=2)

    # Umbral perceptual CIE76 (en L* [0..100], ΔE >= 6.0 indica contraste pigmentario clínico claro)
    max_contrast = float(np.percentile(delta_e, 95))
    selected_area = 0.0
    circularity = 0.0

    if max_contrast >= 6.0:
        norm_dst = np.empty_like(delta_e, dtype=np.float32)
        norm_diff = cv2.normalize(delta_e, norm_dst, 0.0, 255.0, cv2.NORM_MINMAX).astype(np.uint8)
        _, thresh = cv2.threshold(norm_diff, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)

        # Suprimir 2px del borde del recorte para evitar contornos pegados al marco
        thresh[:2, :] = 0
        thresh[-2:, :] = 0
        thresh[:, :2] = 0
        thresh[:, -2:] = 0

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            main_cnt = max(contours, key=cv2.contourArea)
            area = float(cv2.contourArea(main_cnt))

            if area >= 30.0:
                selected_area = area
                perimeter = float(cv2.arcLength(main_cnt, True))
                raw_circ = (4.0 * np.pi * selected_area) / (perimeter ** 2) if perimeter > 0 else 0.0
                circularity = min(1.0, max(0.0, raw_circ))

                global_cnt = main_cnt.copy()
                global_cnt[:, :, 0] += rx
                global_cnt[:, :, 1] += ry

                cv2.drawContours(annotated, [global_cnt], -1, (0, 255, 0), 2)
                cv2.rectangle(annotated, (rx, ry), (rx + rw, ry + rh), (255, 120, 0), 2)
                cv2.putText(
                    annotated,
                    f"Area: {int(selected_area)} px | Circ: {round(circularity, 2)}",
                    (rx, max(25, ry - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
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

    return {
        "control_1_area": a1,
        "control_2_area": a2,
        "delta_area_percent": delta_area_percent,
        "control_1_circularity": c1,
        "control_2_circularity": c2,
        "delta_circularity": delta_circ,
        "scale_warning": scale_warning,
        "scale_note": scale_note,
    }
