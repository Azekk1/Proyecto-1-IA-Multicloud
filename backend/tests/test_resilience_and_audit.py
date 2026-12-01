import sqlite3

import pytest

import adk_agents
from llm_client import CrossCloudAuditResult, LLMInferenceResult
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
    assert [lg["status"] for lg in res["logs"]] == ["RETRY", "RETRY"]


@pytest.mark.asyncio
async def test_prompt_worker_failover_azure_to_gcp_gemini_via_chaos(isolated_db, monkeypatch):
    async def ok_gcp(payload, timeout_sec=None):
        return "Informe clínico generado vía Failover Activo en GCP Gemini 2.5 Flash."

    monkeypatch.setattr(adk_agents, "call_gcp_gemini", ok_gcp)

    worker = adk_agents.PromptSynthesisWorker()
    metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1350.0,
        "delta_area_percent": 35.0,
        "control_1_circularity": 0.82,
        "control_2_circularity": 0.75,
        "delta_circularity": -0.07,
    }
    res = await worker.run(
        "adk-chaos01",
        metrics,
        "KB ctx",
        triage=evaluate_clinical_triage(metrics),
        simulate_outage="azure",
    )

    assert res["result"].provider == "gcp_gemini"
    assert res["result"].fallback_triggered is True
    assert res["logs"][0]["status"] == "CHAOS_SIMULATED"
    assert res["logs"][-1]["status"] == "FALLBACK_GCP"


@pytest.mark.asyncio
async def test_prompt_worker_falls_back_to_lm_studio_when_clouds_fail(isolated_db, monkeypatch):
    azure_calls = {"n": 0}
    gcp_calls = {"n": 0}

    async def fail_azure(payload, timeout_sec=None):
        azure_calls["n"] += 1
        raise RuntimeError("Azure unreachable")

    async def fail_gcp(payload, timeout_sec=None):
        gcp_calls["n"] += 1
        raise RuntimeError("GCP unreachable")

    async def ok_lm_studio(payload, timeout_sec=None):
        return "Informe generado localmente en LM Studio."

    async def fake_sleep(_sec):
        return None

    monkeypatch.setattr(adk_agents, "call_azure_openai", fail_azure)
    monkeypatch.setattr(adk_agents, "call_gcp_gemini", fail_gcp)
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
    assert gcp_calls["n"] == 1
    assert res["result"].provider == "lm_studio_local"
    assert res["result"].fallback_triggered is True
    assert res["logs"][-1]["status"] == "FALLBACK_LOCAL"


@pytest.mark.asyncio
async def test_prompt_worker_falls_back_to_math_and_never_logs_ok(isolated_db, monkeypatch):
    async def fail_azure(payload, timeout_sec=None):
        raise RuntimeError("Azure down")

    async def fail_gcp(payload, timeout_sec=None):
        raise RuntimeError("GCP down")

    async def fail_lm(payload, timeout_sec=None):
        raise RuntimeError("LM Studio down")

    async def fake_sleep(_sec):
        return None

    monkeypatch.setattr(adk_agents, "call_azure_openai", fail_azure)
    monkeypatch.setattr(adk_agents, "call_gcp_gemini", fail_gcp)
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


@pytest.mark.asyncio
async def test_plan_c_double_read_runs_only_on_level1_red(isolated_db, monkeypatch):
    auditor_calls = {"n": 0}

    async def fake_cross_audit(primary_report, metrics, triage, guidelines_context=""):
        auditor_calls["n"] += 1
        return CrossCloudAuditResult(
            performed=True,
            auditor_provider="gcp_gemini",
            concordance_score=96,
            audit_passed=True,
            discrepancies=[],
            summary="Concordancia alta Azure GPT-5.5 <-> GCP Gemini en Nivel 1 Rojo.",
        )

    monkeypatch.setattr(adk_agents, "audit_clinical_report_cross_cloud", fake_cross_audit)

    auditor = adk_agents.CrossCloudClinicalAuditor()
    azure_res = LLMInferenceResult(
        report="Informe Azure GPT-4o",
        provider="azure_gpt4o",
        fallback_triggered=False,
        attempts=1,
    )

    # Caso Nivel 4 Verde -> NO debe invocar GCP Gemini (ahorro Plan C)
    green_metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1010.0,
        "delta_area_percent": 1.0,
        "control_1_circularity": 0.84,
        "control_2_circularity": 0.83,
        "delta_circularity": -0.01,
    }
    res_green = await auditor.run(
        "adk-green1", azure_res, green_metrics, evaluate_clinical_triage(green_metrics)
    )
    assert res_green["audit"].performed is False
    assert auditor_calls["n"] == 0

    # Caso Nivel 1 Rojo -> SÍ debe invocar Doble Lectura Independiente en GCP Gemini
    red_metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1350.0,
        "delta_area_percent": 35.0,
        "control_1_circularity": 0.80,
        "control_2_circularity": 0.72,
        "delta_circularity": -0.08,
    }
    res_red = await auditor.run(
        "adk-red001", azure_res, red_metrics, evaluate_clinical_triage(red_metrics)
    )
    assert res_red["audit"].performed is True
    assert res_red["audit"].concordance_score == 96
    assert res_red["audit"].audit_passed is True
    assert auditor_calls["n"] == 1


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
        concordance_score=95,
        audit_passed=True,
        kb1_sources_used="[KB1: Protocolo ABCDE]",
        kb2_sources_used="[KB2: PROT-DERMA-2026-V2]",
        clinical_report_full="Reporte completo íntegro con recomendación de biopsia escisional.",
    )
    saved = adk_agents.database_write_tool(record, db_path=isolated_db)
    check_ok = adk_agents.verify_clinical_record_integrity(saved["record_id"], db_path=isolated_db)
    assert check_ok is not None
    assert check_ok["valid"] is True

    with sqlite3.connect(isolated_db) as conn:
        conn.execute(
            "UPDATE clinical_evaluations SET clinical_report_full = 'Lesión benigna sin riesgo' WHERE id = ?",
            (saved["record_id"],),
        )
        conn.commit()

    check_tampered = adk_agents.verify_clinical_record_integrity(saved["record_id"], db_path=isolated_db)
    assert check_tampered is not None
    assert check_tampered["valid"] is False


@pytest.mark.asyncio
async def test_prompt_worker_retries_timeout_no_response_with_exponential_backoff(isolated_db, monkeypatch):
    import httpx

    sleep_calls = []
    attempt_num = {"n": 0}

    async def flaky_timeout(payload, timeout_sec=None):
        attempt_num["n"] += 1
        if attempt_num["n"] <= 2:
            raise httpx.ReadTimeout(f"Simulated no-response timeout #{attempt_num['n']}")
        return "Informe recuperado en intento 3 tras backoff exponencial."

    async def record_sleep(sec):
        sleep_calls.append(sec)

    monkeypatch.setattr(adk_agents, "call_azure_openai", flaky_timeout)
    monkeypatch.setattr(adk_agents.asyncio, "sleep", record_sleep)

    worker = adk_agents.PromptSynthesisWorker()
    metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1350.0,
        "delta_area_percent": 35.0,
        "control_1_circularity": 0.80,
        "control_2_circularity": 0.72,
        "delta_circularity": -0.08,
    }
    res = await worker.run("adk-tout01", metrics, "KB ctx", triage=evaluate_clinical_triage(metrics))

    assert attempt_num["n"] == 3
    assert res["result"].provider == "azure_gpt4o"
    assert res["result"].fallback_triggered is False
    assert [lg["status"] for lg in res["logs"]] == ["TIMEOUT", "TIMEOUT", "RETRY"]
    assert len(sleep_calls) == 2
    assert sleep_calls[1] == pytest.approx(sleep_calls[0] * 2.0)


@pytest.mark.asyncio
async def test_prompt_worker_retries_429_retry_after_and_503_then_failover_gcp(isolated_db, monkeypatch):
    import httpx

    sleep_calls = []
    attempt_num = {"n": 0}

    async def failing_429_503(payload, timeout_sec=None):
        attempt_num["n"] += 1
        req = httpx.Request("POST", "https://example.openai.azure.com/chat")
        if attempt_num["n"] == 1:
            raise httpx.HTTPStatusError("429", request=req, response=httpx.Response(429, headers={"Retry-After": "1.5"}, request=req))
        if attempt_num["n"] == 2:
            raise httpx.HTTPStatusError("503", request=req, response=httpx.Response(503, request=req))
        raise httpx.ConnectTimeout("No response on attempt 3")

    async def ok_gcp(payload, timeout_sec=None):
        return "Informe generado en failover GCP Gemini."

    async def record_sleep(sec):
        sleep_calls.append(sec)

    monkeypatch.setattr(adk_agents, "call_azure_openai", failing_429_503)
    monkeypatch.setattr(adk_agents, "call_gcp_gemini", ok_gcp)
    monkeypatch.setattr(adk_agents.asyncio, "sleep", record_sleep)

    worker = adk_agents.PromptSynthesisWorker()
    metrics = {
        "control_1_area": 1000.0,
        "control_2_area": 1300.0,
        "delta_area_percent": 30.0,
        "control_1_circularity": 0.80,
        "control_2_circularity": 0.78,
        "delta_circularity": -0.02,
    }
    res = await worker.run("adk-42901", metrics, "KB ctx", triage=evaluate_clinical_triage(metrics))

    assert attempt_num["n"] == 3
    assert sleep_calls[0] == pytest.approx(1.5)
    assert res["result"].provider == "gcp_gemini"
    assert res["result"].fallback_triggered is True
    assert [lg["status"] for lg in res["logs"]] == ["RETRY", "RETRY", "TIMEOUT", "FALLBACK_GCP"]


def test_delegation_tree_contains_all_10_agents_and_parents():
    sample_logs = [
        {"trace_id": "adk-tree1", "adk_level": "ADK-L1", "agent": "Clinical_Orchestrator_Agent", "action": "start", "latency_ms": 1.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L2", "agent": "Vision_Coordinator", "action": "vision", "latency_ms": 150.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L2", "agent": "Clinical_RAG_Coord", "action": "rag", "latency_ms": 200.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L3", "agent": "Guidelines_KB_Agent", "action": "kb1", "latency_ms": 100.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L3", "agent": "Triage_Protocol_Agent", "action": "kb2", "latency_ms": 95.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L2", "agent": "LLM_Inference_Coord", "action": "llm", "latency_ms": 1200.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L3", "agent": "Prompt_Synthesis_Worker", "action": "synth", "latency_ms": 900.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L3", "agent": "Cross_Cloud_Clinical_Auditor", "action": "audit", "latency_ms": 290.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L2", "agent": "Persistence_Coord", "action": "persist", "latency_ms": 120.0, "status": "OK", "detail": ""},
        {"trace_id": "adk-tree1", "adk_level": "ADK-L3", "agent": "Audit_Security_Worker", "action": "write", "latency_ms": 115.0, "status": "OK", "detail": ""},
    ]
    tree = adk_agents.build_delegation_tree(sample_logs)
    assert tree["hierarchy_depth"] == 3
    assert tree["declared_agents"] == 10
    assert tree["unique_agents_executed"] == 10
    assert tree["root"]["agent"] == "Clinical_Orchestrator_Agent"
    assert len(tree["root"]["delegated_children"]) == 4


def test_cloud_logging_severity_mapping():
    from cloud_logging import map_status_to_cloud_severity

    assert map_status_to_cloud_severity("OK") == "INFO"
    assert map_status_to_cloud_severity("RETRY") == "WARNING"
    assert map_status_to_cloud_severity("FALLBACK_GCP") == "WARNING"
    assert map_status_to_cloud_severity("TIMEOUT") == "ERROR"
    assert map_status_to_cloud_severity("ERROR") == "ERROR"
    assert map_status_to_cloud_severity("TAMPER_ALERT") == "ERROR"


def test_secret_manager_handles_200_and_403_without_leaking(monkeypatch):
    import base64

    import config

    class _FakeResp:
        def __init__(self, code, payload=None, text=""):
            self.status_code = code
            self._payload = payload or {}
            self.text = text

        def json(self):
            return self._payload

    def fake_get(url, headers=None, timeout=8.0):
        if "dermaguard-admin-restricted" in url:
            return _FakeResp(403, text="PERMISSION_DENIED")
        enc = base64.b64encode(b"super-secret-value-never-logged").decode("ascii")
        return _FakeResp(200, {"name": "projects/p/secrets/s/versions/1", "payload": {"data": enc}})

    monkeypatch.setattr(config, "_get_gcp_access_token_sync", lambda: "fake-token")
    monkeypatch.setattr(config.httpx, "get", fake_get)
    cfg = config.Settings(gcp_project_id="dermaguard-uai-2026", enable_gcp_secret_manager=True)

    val_ok, meta_ok = config.access_gcp_secret_sync("dermaguard-edge-api-key", cfg)
    assert val_ok == "super-secret-value-never-logged"
    assert meta_ok["authorized"] is True
    assert meta_ok["http_status"] == 200
    assert "super-secret-value-never-logged" not in str(meta_ok)

    val_deny, meta_deny = config.access_gcp_secret_sync("dermaguard-admin-restricted", cfg)
    assert val_deny is None
    assert meta_deny["authorized"] is False
    assert meta_deny["http_status"] == 403
