import pytest

from triage import PROTOCOL_VERSION, evaluate_clinical_triage


def test_triage_nivel1_rojo_expansion_gt_20():
    res = evaluate_clinical_triage({
        "control_1_area": 1000.0,
        "control_2_area": 1250.0,
        "delta_area_percent": 25.0,
        "control_1_circularity": 0.85,
        "control_2_circularity": 0.82,
        "delta_circularity": -0.03,
    })
    assert res.level_number == 1
    assert res.color == "red"
    assert "48" in res.max_response_time
    assert res.protocol_version == PROTOCOL_VERSION
    assert any("Expansión" in r for r in res.triggered_rules)


def test_triage_nivel1_rojo_regresion_le_minus_30():
    res = evaluate_clinical_triage({
        "control_1_area": 2000.0,
        "control_2_area": 0.0,
        "delta_area_percent": -100.0,
        "control_1_circularity": 0.80,
        "control_2_circularity": 0.0,
        "delta_circularity": -0.80,
    })
    assert res.level_number == 1
    assert res.color == "red"
    assert any("Regresión" in r for r in res.triggered_rules)
    # Con lesión ausente en control 2 no debe disparar falsamente circularidad < 0.60
    assert not any("Circularidad actual" in r for r in res.triggered_rules)


def test_triage_nivel1_rojo_circularidad_absoluta_lt_060():
    res = evaluate_clinical_triage({
        "control_1_area": 1000.0,
        "control_2_area": 1020.0,
        "delta_area_percent": 2.0,
        "control_1_circularity": 0.62,
        "control_2_circularity": 0.58,
        "delta_circularity": -0.04,
    })
    assert res.level_number == 1
    assert res.color == "red"
    assert any("Circularidad actual" in r for r in res.triggered_rules)


def test_triage_nivel1_rojo_delta_circularidad_lt_minus_008():
    res = evaluate_clinical_triage({
        "control_1_area": 1000.0,
        "control_2_area": 1010.0,
        "delta_area_percent": 1.0,
        "control_1_circularity": 0.88,
        "control_2_circularity": 0.78,
        "delta_circularity": -0.10,
    })
    assert res.level_number == 1
    assert res.color == "red"
    assert any("Caída severa" in r for r in res.triggered_rules)


@pytest.mark.parametrize("delta_area", [5.1, 12.5, 19.9, 20.0, -10.0, -29.9])
def test_triage_nivel2_naranjo_variacion_moderada(delta_area):
    res = evaluate_clinical_triage({
        "control_1_area": 1000.0,
        "control_2_area": 1000.0 * (1 + delta_area / 100.0),
        "delta_area_percent": delta_area,
        "control_1_circularity": 0.80,
        "control_2_circularity": 0.78,
        "delta_circularity": -0.02,
    })
    assert res.level_number == 2
    assert res.color == "orange"
    assert "15" in res.max_response_time


def test_triage_nivel2_naranjo_circularidad_intermedia():
    res = evaluate_clinical_triage({
        "control_1_area": 1000.0,
        "control_2_area": 1010.0,
        "delta_area_percent": 1.0,
        "control_1_circularity": 0.70,
        "control_2_circularity": 0.68,
        "delta_circularity": -0.02,
    })
    assert res.level_number == 2
    assert res.color == "orange"


def test_triage_nivel3_amarillo_limite():
    res = evaluate_clinical_triage({
        "control_1_area": 1000.0,
        "control_2_area": 1040.0,
        "delta_area_percent": 4.0,
        "control_1_circularity": 0.82,
        "control_2_circularity": 0.80,
        "delta_circularity": -0.02,
    })
    assert res.level_number == 3
    assert res.color == "yellow"
    assert "30" in res.max_response_time


def test_triage_nivel4_verde_estabilidad_benigna():
    res = evaluate_clinical_triage({
        "control_1_area": 1000.0,
        "control_2_area": 1015.0,
        "delta_area_percent": 1.5,
        "control_1_circularity": 0.84,
        "control_2_circularity": 0.83,
        "delta_circularity": -0.01,
    })
    assert res.level_number == 4
    assert res.color == "green"
    assert "Anual" in res.max_response_time
