import json

import cv2
import httpx
import numpy as np
import pytest

import adk_agents
import config as cfg_module
import main as api_main


def _synthetic_jpeg_bytes(radius: int) -> bytes:
    img = np.full((240, 240, 3), (180, 200, 228), dtype=np.uint8)
    cv2.circle(img, (120, 120), radius, (30, 40, 70), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


@pytest.mark.asyncio
async def test_health_and_topology():
    transport = httpx.ASGITransport(app=api_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r_health = await client.get("/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        r_top = await client.get("/api/adk-topology")
        assert r_top.status_code == 200
        body = r_top.json()
        assert body["depth_levels"] == 3
        assert body["total_agents"] == 9
        assert "asyncio" in body["framework"].lower()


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
async def test_rejects_non_image_upload_and_bad_roi(isolated_db):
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


@pytest.mark.asyncio
async def test_end_to_end_analyze_propagates_context_and_verifies_sha256(isolated_db, monkeypatch):
    async def fake_azure(payload, timeout_sec=None):
        user_prompt = payload["messages"][1]["content"]
        assert "FICHA-E2E-99" in user_prompt
        assert "Región acral" in user_prompt
        assert "3 meses" in user_prompt
        return "### Informe E2E\n- Evolución compatible con expansión > 20%."

    monkeypatch.setattr(adk_agents, "call_azure_openai", fake_azure)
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
        assert data["clinical_context"]["study_code"] == "FICHA-E2E-99"
        assert data["adk_metadata"]["llm_provider"] == "azure_gpt4o"
        assert data["adk_metadata"]["fallback_triggered"] is False

        record_id = data["adk_metadata"]["database_record"]["record_id"]
        r_verify = await client.get(f"/api/clinical-records/{record_id}/verify")
        assert r_verify.status_code == 200
        assert r_verify.json()["valid"] is True

        r_logs = await client.get("/api/observability-logs?limit=15")
        assert r_logs.status_code == 200
        assert r_logs.json()["total_events"] >= 5
