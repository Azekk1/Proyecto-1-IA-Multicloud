import os

import cv2
import numpy as np
import pytest

from vision import calculate_differential_metrics, process_lesion_image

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
