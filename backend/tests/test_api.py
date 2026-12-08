import json

import cv2
import httpx
import numpy as np
import pytest

import adk_agents
import config as cfg_module
import main as api_main
from gcp_audit import GCPAuditSyncResult
from llm_client import CrossCloudAuditResult


def _synthetic_jpeg_bytes(radius: int) -> bytes:
    img = np.full((240, 240, 3), (180, 200, 228), dtype=np.uint8)
    cv2.circle(img, (120, 120), radius, (30, 40, 70), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


@pytest.mark.asyncio
async def test_health_topology_and_cloud_status():
    transport = httpx.ASGITransport(app=api_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r_health = await client.get("/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        r_top = await client.get("/api/adk-topology")
        assert r_top.status_code == 200
        body = r_top.json()
        assert body["depth_levels"] == 3
        assert body["total_agents"] == 10
        assert "plan c" in body["framework"].lower()

        r_cloud = await client.get("/api/cloud-status")
        assert r_cloud.status_code == 200
        layers = r_cloud.json()["layers"]
        assert set(layers.keys()) == {
            "edge_local",
            "azure_foundry",
            "gcp_vertex_gemini",
            "gcp_forensic_santiago",
        }


@pytest.mark.asyncio
async def test_api_key_auth_enforced_when_configured(monkeypatch):
    settings = cfg_module.get_settings()
    monkeypatch.setattr(settings, "dermaguard_api_key", "super-secret-test-key")

    transport = httpx.ASGITransport(app=api_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r_no_key = await client.get("/api/clinical-records")
        assert r_no_key.status_code == 401

        r_bad_key = await client.get("/api/clinical-records", headers={"X-API-Key": "wrong"})
        assert r_bad_key.status_code == 401

        r_ok = await client.get("/api/clinical-records", headers={"X-API-Key": "super-secret-test-key"})
        assert r_ok.status_code == 200


@pytest.mark.asyncio
async def test_rejects_non_image_upload_bad_roi_and_bad_chaos(isolated_db):
    transport = httpx.ASGITransport(app=api_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r_bad_mime = await client.post(
            "/api/dermatology-analyze",
            files={
                "file_control_1": ("evil.txt", b"hello world text", "text/plain"),
                "file_control_2": ("c2.jpg", _synthetic_jpeg_bytes(30), "image/jpeg"),
            },
        )
        assert r_bad_mime.status_code == 400

        r_fake_jpg = await client.post(
            "/api/dermatology-analyze",
            files={
                "file_control_1": ("fake.jpg", b"NOT_A_JPEG_HEADER_DATA", "image/jpeg"),
                "file_control_2": ("c2.jpg", _synthetic_jpeg_bytes(30), "image/jpeg"),
            },
        )
        assert r_fake_jpg.status_code == 400

        r_bad_roi = await client.post(
            "/api/dermatology-analyze",
            files={
                "file_control_1": ("c1.jpg", _synthetic_jpeg_bytes(30), "image/jpeg"),
                "file_control_2": ("c2.jpg", _synthetic_jpeg_bytes(40), "image/jpeg"),
            },
            data={"roi_1": json.dumps({"x": -0.5, "y": 0.2, "w": 0.5, "h": 0.5})},
        )
        assert r_bad_roi.status_code == 400

        r_bad_chaos = await client.post(
            "/api/dermatology-analyze",
            files={
                "file_control_1": ("c1.jpg", _synthetic_jpeg_bytes(30), "image/jpeg"),
                "file_control_2": ("c2.jpg", _synthetic_jpeg_bytes(40), "image/jpeg"),
            },
            data={"simulate_outage": "invalid_mode"},
        )
        assert r_bad_chaos.status_code == 400


@pytest.mark.asyncio
async def test_end_to_end_plan_c_double_read_gcp_sync_verify_and_fhir(isolated_db, monkeypatch):
    async def fake_azure(payload, timeout_sec=None):
        user_prompt = payload["messages"][1]["content"]
        assert "FICHA-E2E-99" in user_prompt
        assert "Región acral" in user_prompt
        assert "3 meses" in user_prompt
        return "### Informe E2E\n- Evolución compatible con expansión > 20% (Nivel 1 Rojo <= 48-72h)."

    async def fake_double_read(primary_report, metrics, triage, guidelines_context=""):
        assert "KB1" in guidelines_context or "KB2" in guidelines_context
        return CrossCloudAuditResult(
            performed=True,
            auditor_provider="gcp_gemini",
            concordance_score=98,
            audit_passed=True,
            discrepancies=[],
            summary="Doble lectura GCP Santiago aprobada (98% concordancia).",
        )

    async def fake_gcp_sync(record_dict, fhir_report):
        assert fhir_report["resourceType"] == "DiagnosticReport"
        return GCPAuditSyncResult(
            status="synced",
            gcp_region="southamerica-west1",
            firestore_synced=True,
            gcs_worm_synced=True,
            firestore_doc_path=f"projects/demo/databases/(default)/documents/clinical_evaluations/{record_dict['trace_id']}",
            gcs_object_uri=f"gs://demo-dermaguard-forensic-worm/fhir/{record_dict['trace_id']}.json",
            latency_ms=42.5,
            detail="Sincronizado en GCP southamerica-west1",
        )

    async def fake_gcp_verify(trace_id, local_sha256):
        return {
            "configured": True,
            "reachable": True,
            "gcp_region": "southamerica-west1",
            "gcp_sha256": local_sha256,
            "cross_cloud_match": True,
            "detail": "Coincidencia criptográfica verificada entre SQLite Edge y GCP Santiago.",
        }

    monkeypatch.setattr(adk_agents, "call_azure_openai", fake_azure)
    monkeypatch.setattr(adk_agents, "audit_clinical_report_cross_cloud", fake_double_read)
    monkeypatch.setattr(adk_agents, "sync_record_to_gcp_santiago", fake_gcp_sync)
    monkeypatch.setattr(adk_agents, "verify_record_against_gcp_santiago", fake_gcp_verify)
    api_main._RATE_BUCKETS.clear()

    transport = httpx.ASGITransport(app=api_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post(
            "/api/dermatology-analyze",
            files={
                "file_control_1": ("c1.jpg", _synthetic_jpeg_bytes(30), "image/jpeg"),
                "file_control_2": ("c2.jpg", _synthetic_jpeg_bytes(42), "image/jpeg"),
            },
            data={
                "roi_1": json.dumps({"x": 0.15, "y": 0.15, "w": 0.7, "h": 0.7}),
                "roi_2": json.dumps({"x": 0.15, "y": 0.15, "w": 0.7, "h": 0.7}),
                "study_code": "FICHA-E2E-99",
                "anatomical_site": "Región acral (palmar/plantar)",
                "control_interval": "3 meses (Corto plazo)",
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["triage"]["level_number"] == 1
        assert data["triage"]["color"] == "red"
        assert data["cross_cloud_audit"]["performed"] is True
        assert data["cross_cloud_audit"]["concordance_score"] == 98
        assert data["gcp_audit"]["status"] == "synced"
        assert data["gcp_audit"]["gcp_region"] == "southamerica-west1"
        assert len(data["adk_metadata"]["agent_timeline"]) >= 4
        assert data["adk_metadata"]["estimated_query_cost_usd"] > 0

        record_id = data["adk_metadata"]["database_record"]["record_id"]

        # Verificar integridad cross-cloud (SQLite Edge vs GCP Santiago)
        r_verify = await client.get(f"/api/clinical-records/{record_id}/verify")
        assert r_verify.status_code == 200
        v_body = r_verify.json()
        assert v_body["valid"] is True
        assert v_body["gcp_cross_cloud"]["cross_cloud_match"] is True

        # Simular manipulación local -> debe fallar verificación SHA-256; luego restaurar -> vuelve a pasar
        r_tamper = await client.post(f"/api/clinical-records/{record_id}/simulate-tamper")
        assert r_tamper.status_code == 200
        assert r_tamper.json()["tampered"] is True

        r_verify_bad = await client.get(f"/api/clinical-records/{record_id}/verify")
        assert r_verify_bad.status_code == 200
        assert r_verify_bad.json()["valid"] is False

        r_restore = await client.post(f"/api/clinical-records/{record_id}/restore-tamper")
        assert r_restore.status_code == 200
        assert r_restore.json()["restored"] is True

        r_verify_restored = await client.get(f"/api/clinical-records/{record_id}/verify")
        assert r_verify_restored.status_code == 200
        assert r_verify_restored.json()["valid"] is True

        # Exportar HL7 FHIR R4 DiagnosticReport
        r_fhir = await client.get(f"/api/clinical-records/{record_id}/fhir")
        assert r_fhir.status_code == 200
        assert "application/fhir+json" in r_fhir.headers["content-type"]
        fhir_json = r_fhir.json()
        assert fhir_json["resourceType"] == "DiagnosticReport"
        assert fhir_json["subject"]["identifier"]["value"] == "FICHA-E2E-99"
        assert len(fhir_json["contained"]) == 3


@pytest.mark.asyncio
async def test_api_blocks_wrong_non_skin_image_with_422_and_zero_cloud_calls(isolated_db, monkeypatch):
    cloud_called = {"n": 0}

    async def fail_if_called(*args, **kwargs):
        cloud_called["n"] += 1
        return "SHOULD NOT RUN"

    monkeypatch.setattr(adk_agents, "call_azure_openai", fail_if_called)
    monkeypatch.setattr(adk_agents, "call_gcp_gemini", fail_if_called)
    api_main._RATE_BUCKETS.clear()

    # Imagen Control 2 equivocada (documento blanco con rectángulo negro, sin piel)
    doc_img = np.full((260, 260, 3), (250, 250, 250), dtype=np.uint8)
    cv2.rectangle(doc_img, (80, 80), (180, 180), (20, 20, 20), -1)
    _, doc_buf = cv2.imencode(".jpg", doc_img)

    transport = httpx.ASGITransport(app=api_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post(
            "/api/dermatology-analyze",
            files={
                "file_control_1": ("c1.jpg", _synthetic_jpeg_bytes(32), "image/jpeg"),
                "file_control_2": ("documento_equivocado.jpg", doc_buf.tobytes(), "image/jpeg"),
            },
            data={
                "roi_1": json.dumps({"x": 0.15, "y": 0.15, "w": 0.7, "h": 0.7}),
                "roi_2": json.dumps({"x": 0.15, "y": 0.15, "w": 0.7, "h": 0.7}),
            },
        )
        assert r.status_code == 422
        body = r.json()["detail"]
        assert body["error_code"] == "INVALID_OR_MISMATCHED_IMAGES"
        assert len(body["reasons"]) >= 1
        assert len(body["recommendations"]) >= 1
        assert cloud_called["n"] == 0
