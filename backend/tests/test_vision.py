import os

import cv2
import numpy as np
import pytest

from vision import (
    ImageQualityGuardrailError,
    calculate_differential_metrics,
    process_lesion_image,
    validate_image_pair_coherence,
)

SAMPLES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data_samples")
)


def _make_synthetic_lesion_jpeg(width=300, height=300, radius=40) -> bytes:
    # Fondo piel clara cálida en BGR + lesión oscura pigmentada en el centro
    img = np.full((height, width, 3), (175, 195, 225), dtype=np.uint8)
    cv2.circle(img, (width // 2, height // 2), radius, (35, 45, 75), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_process_synthetic_lesion_cie_lab():
    img_bytes = _make_synthetic_lesion_jpeg(300, 300, radius=40)
    roi = {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.6}
    metrics, b64_img = process_lesion_image(img_bytes, roi)

    assert metrics["area"] > 3500.0
    assert 0.70 <= metrics["circularity"] <= 1.0
    assert metrics["image_width"] == 300
    assert metrics["image_height"] == 300
    assert b64_img.startswith("data:image/jpeg;base64,")


def test_process_remission_zero_roi():
    img_bytes = _make_synthetic_lesion_jpeg()
    metrics, b64_img = process_lesion_image(img_bytes, {"x": 0, "y": 0, "w": 0, "h": 0})
    assert metrics["area"] == 0.0
    assert metrics["circularity"] == 0.0
    assert b64_img.startswith("data:image/jpeg;base64,")


def test_process_invalid_bytes_raises():
    with pytest.raises(ValueError):
        process_lesion_image(b"not-a-valid-image", {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.6})


def test_differential_metrics_detects_scale_warning():
    m1 = {"area": 1000.0, "circularity": 0.85, "image_width": 800, "image_height": 600}
    m2 = {"area": 1300.0, "circularity": 0.80, "image_width": 1600, "image_height": 1200}
    diff = calculate_differential_metrics(m1, m2)
    assert diff["delta_area_percent"] == 30.0
    assert diff["scale_warning"] is True
    assert diff["scale_note"] is not None


def test_real_data_samples_segment_cleanly():
    sample_1 = os.path.join(SAMPLES_DIR, "1derma.jpg")
    sample_2 = os.path.join(SAMPLES_DIR, "2derma.jpg")
    if not (os.path.exists(sample_1) and os.path.exists(sample_2)):
        pytest.skip("data_samples no disponibles")

    with open(sample_1, "rb") as f1, open(sample_2, "rb") as f2:
        m1, _ = process_lesion_image(f1.read(), {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.6})
        m2, _ = process_lesion_image(f2.read(), {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.6})

    assert m1["area"] > 0.0
    assert m2["area"] > 0.0
    assert 0.0 <= m1["circularity"] <= 1.0
    assert 0.0 <= m2["circularity"] <= 1.0


def test_smart_contour_prefers_compact_mole_over_eyebrow_stripe():
    # Simula Control 1 de la captura real: ceja oscura alargada tocando borde + lunar redondo compacto
    img = np.full((320, 420, 3), (170, 192, 224), dtype=np.uint8)
    # Ceja gruesa alargada pegada al borde izquierdo/inferior del ROI (área grande pero baja circularidad)
    cv2.line(img, (40, 175), (275, 255), (22, 28, 42), 18)
    # Lunar compacto bien delimitado dentro del ROI
    cv2.circle(img, (235, 130), 26, (30, 40, 68), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok

    roi = {"x": 0.12, "y": 0.15, "w": 0.72, "h": 0.72}
    metrics, _ = process_lesion_image(buf.tobytes(), roi, apply_dullrazor=True)
    # Debe elegir el lunar compacto (circularidad alta) y NO la ceja alargada
    assert metrics["circularity"] >= 0.65
    assert metrics["non_lesion_artifact"] is False


def test_image_guardrail_blocks_non_skin_and_mismatched_pair():
    roi = {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.6}
    # Foto fuera de dominio: pantalla azul / documento sin piel
    non_skin = np.full((300, 300, 3), (235, 160, 70), dtype=np.uint8)
    cv2.rectangle(non_skin, (90, 90), (210, 210), (30, 30, 30), -1)
    _, buf_non_skin = cv2.imencode(".jpg", non_skin)

    valid_lesion = _make_synthetic_lesion_jpeg(300, 300, radius=38)
    m_valid, _ = process_lesion_image(valid_lesion, roi)
    m_bad, _ = process_lesion_image(buf_non_skin.tobytes(), roi)
    diff_non_skin = calculate_differential_metrics(m_valid, m_bad)

    with pytest.raises(ImageQualityGuardrailError) as exc_info:
        validate_image_pair_coherence(m_valid, m_bad, diff_non_skin)
    assert any("fotografía cutánea" in r.lower() for r in exc_info.value.reasons)

    # Par con orientación incompatible (horizontal vs vertical) + salto > 400%
    wide_skin = _make_synthetic_lesion_jpeg(480, 220, radius=18)
    tall_skin = _make_synthetic_lesion_jpeg(220, 480, radius=50)
    m_w, _ = process_lesion_image(wide_skin, roi)
    m_t, _ = process_lesion_image(tall_skin, roi)
    diff_mismatch = calculate_differential_metrics(m_w, m_t)

    with pytest.raises(ImageQualityGuardrailError) as exc_mismatch:
        validate_image_pair_coherence(m_w, m_t, diff_mismatch)
    assert any("encuadre" in r.lower() or "implausible" in r.lower() for r in exc_mismatch.value.reasons)


def test_image_guardrail_allows_valid_dark_skin_and_complete_regression():
    roi = {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.6}
    # Piel oscura Fitzpatrick VI válida + expansión real (+45%)
    img1 = np.full((300, 300, 3), (58, 76, 106), dtype=np.uint8)
    cv2.circle(img1, (150, 150), 32, (14, 18, 28), -1)
    img2 = np.full((300, 300, 3), (58, 76, 106), dtype=np.uint8)
    cv2.circle(img2, (150, 150), 39, (14, 18, 28), -1)
    _, b1 = cv2.imencode(".jpg", img1)
    _, b2 = cv2.imencode(".jpg", img2)

    m1, _ = process_lesion_image(b1.tobytes(), roi)
    m2, _ = process_lesion_image(b2.tobytes(), roi)
    diff = calculate_differential_metrics(m1, m2)
    validate_image_pair_coherence(m1, m2, diff)  # No debe lanzar excepción

    # Regresión tumoral completa (-100% con Control 2 sin lesión)
    m2_zero, _ = process_lesion_image(b2.tobytes(), {"x": 0, "y": 0, "w": 0, "h": 0})
    diff_reg = calculate_differential_metrics(m1, m2_zero)
    validate_image_pair_coherence(m1, m2_zero, diff_reg)  # No debe lanzar excepción
