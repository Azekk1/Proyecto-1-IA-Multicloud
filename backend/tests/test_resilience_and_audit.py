import sqlite3

import pytest

import adk_agents
from triage import evaluate_clinical_triage


@pytest.mark.asyncio
async def test_prompt_worker_retries_azure_then_succeeds(isolated_db, monkeypatch):
    call_count = {"n": 0}

    async def fake_azure(payload, timeout_sec=None):
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise RuntimeError("Transient Azure 503")
        return "Informe clínico generado tras reintento exitoso."

    async def fake_sleep(_sec):
        return None

    monkeypatch.setattr(adk_agents, "call_azure_openai", fake_azure)
    monkeypatch.setattr(adk_agents.asyncio, "sleep", fake_sleep)

    worker = adk_agents.PromptSynthesisWorker()
    metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1300.0,
        "delta_area_percent": 30.0,
        "control_1_circularity": 0.80,
        "control_2_circularity": 0.78,
        "delta_circularity": -0.02,
    }
    res = await worker.run("adk-retry01", metrics, "KB ctx", triage=evaluate_clinical_triage(metrics))

    assert call_count["n"] == 2
    assert res["result"].provider == "azure_gpt4o"
    assert res["result"].fallback_triggered is False
    assert res["result"].attempts == 2
    statuses = [lg["status"] for lg in res["logs"]]
    assert statuses == ["RETRY", "RETRY"]


@pytest.mark.asyncio
async def test_prompt_worker_falls_back_to_lm_studio(isolated_db, monkeypatch):
    azure_calls = {"n": 0}

    async def fail_azure(payload, timeout_sec=None):
        azure_calls["n"] += 1
        raise RuntimeError("Azure unreachable")

    async def ok_lm_studio(payload, timeout_sec=None):
        return "Informe generado localmente en LM Studio."

    async def fake_sleep(_sec):
        return None

    monkeypatch.setattr(adk_agents, "call_azure_openai", fail_azure)
    monkeypatch.setattr(adk_agents, "call_lm_studio", ok_lm_studio)
    monkeypatch.setattr(adk_agents.asyncio, "sleep", fake_sleep)

    worker = adk_agents.PromptSynthesisWorker()
    metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1010.0,
        "delta_area_percent": 1.0,
        "control_1_circularity": 0.85,
        "control_2_circularity": 0.84,
        "delta_circularity": -0.01,
    }
    res = await worker.run("adk-lmfall1", metrics, "KB ctx", triage=evaluate_clinical_triage(metrics))

    assert azure_calls["n"] == 3
    assert res["result"].provider == "lm_studio_local"
    assert res["result"].fallback_triggered is True
    assert res["logs"][-1]["status"] == "FALLBACK_LOCAL"


@pytest.mark.asyncio
async def test_prompt_worker_falls_back_to_math_and_never_logs_ok(isolated_db, monkeypatch):
    async def fail_azure(payload, timeout_sec=None):
        raise RuntimeError("Azure down")

    async def fail_lm(payload, timeout_sec=None):
        raise RuntimeError("LM Studio down")

    async def fake_sleep(_sec):
        return None

    monkeypatch.setattr(adk_agents, "call_azure_openai", fail_azure)
    monkeypatch.setattr(adk_agents, "call_lm_studio", fail_lm)
    monkeypatch.setattr(adk_agents.asyncio, "sleep", fake_sleep)

    worker = adk_agents.PromptSynthesisWorker()
    metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1400.0,
        "delta_area_percent": 40.0,
        "control_1_circularity": 0.82,
        "control_2_circularity": 0.79,
        "delta_circularity": -0.03,
    }
    res = await worker.run("adk-math01", metrics, "KB ctx", triage=evaluate_clinical_triage(metrics))

    assert res["result"].provider == "math_fallback"
    assert res["result"].fallback_triggered is True
    assert all(lg["status"] != "OK" for lg in res["logs"])
    assert res["logs"][-1]["status"] == "FALLBACK_MATH"
    assert "Respaldo Matemático" in res["result"].report


def test_dynamic_rag_queries_avoid_regression_contamination():
    expansion_metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1450.0,
        "delta_area_percent": 45.0,
        "control_1_circularity": 0.84,
        "control_2_circularity": 0.82,
        "delta_circularity": -0.02,
    }
    q_exp = adk_agents.build_dynamic_rag_queries(
        expansion_metrics,
        {"anatomical_site": "Dorso", "control_interval": "6 meses"},
    )
    assert "regresión" not in q_exp["kb1_query"].lower()
    assert "regresión" not in q_exp["kb2_query"].lower()
    assert "expansión" in q_exp["kb1_query"].lower()

    regression_metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 400.0,
        "delta_area_percent": -60.0,
        "control_1_circularity": 0.80,
        "control_2_circularity": 0.78,
        "delta_circularity": -0.02,
    }
    q_reg = adk_agents.build_dynamic_rag_queries(regression_metrics)
    assert "regresión tumoral" in q_reg["kb1_query"].lower()
    assert "regresión tumoral" in q_reg["kb2_query"].lower()


def test_sqlite_sha256_integrity_and_tamper_detection(isolated_db):
    record = adk_agents.ClinicalEvaluationRecord(
        trace_id="adk-hash01",
        study_code="FICHA-TEST-01",
        anatomical_site="Región acral (palmar/plantar)",
        control_interval="3 meses (Corto plazo)",
        control_1_area=1200.0,
        control_2_area=1560.0,
        delta_area_percent=30.0,
        control_1_circularity=0.81,
        control_2_circularity=0.77,
        delta_circularity=-0.04,
        triage_level="Nivel 1 (Rojo) — Prioridad Alta / Urgencia (<= 48–72 h)",
        llm_provider="azure_gpt4o",
        fallback_triggered=False,
        kb1_sources_used="[KB1: Protocolo ABCDE]",
        kb2_sources_used="[KB2: PROT-DERMA-2026-V2]",
        clinical_report_full="Reporte completo íntegro con recomendación de biopsia escisional.",
    )
    saved = adk_agents.database_write_tool(record, db_path=isolated_db)
    check_ok = adk_agents.verify_clinical_record_integrity(saved["record_id"], db_path=isolated_db)
    assert check_ok is not None
    assert check_ok["valid"] is True

    # Simular alteración maliciosa del texto del informe clínico en SQLite
    with sqlite3.connect(isolated_db) as conn:
        conn.execute(
            "UPDATE clinical_evaluations SET clinical_report_full = 'Lesión benigna sin riesgo' WHERE id = ?",
            (saved["record_id"],),
        )
        conn.commit()

    check_tampered = adk_agents.verify_clinical_record_integrity(saved["record_id"], db_path=isolated_db)
    assert check_tampered is not None
    assert check_tampered["valid"] is False
