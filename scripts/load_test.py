"""
Prueba de Carga y Concurrencia Real — DermaGuard AI.
Mide latencias p50/p95 y throughput del nodo Edge FastAPI bajo carga concurrente
(visión OpenCV DullRazor + RAG Dual + Triage + SQLite SHA-256).
"""

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
from typing import List

import cv2
import httpx
import numpy as np

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def _sample_jpg(radius: int) -> bytes:
    img = np.full((260, 260, 3), (178, 198, 226), dtype=np.uint8)
    cv2.circle(img, (130, 130), radius, (32, 42, 74), -1)
    _, buf = cv2.imencode(".jpg", img)
    return buf.tobytes()


async def run_load_test(total_requests: int, concurrency: int, target_url: str) -> None:
    c1 = _sample_jpg(36)
    c2 = _sample_jpg(44)
    roi = json.dumps({"x": 0.15, "y": 0.15, "w": 0.70, "h": 0.70})

    latencies: List[float] = []
    errors = 0
    sem = asyncio.Semaphore(concurrency)

    endpoint = "/api/dermatology-analyze" if target_url == "asgi" else f"{target_url.rstrip('/')}/api/dermatology-analyze"

    async def worker(idx: int, client: httpx.AsyncClient) -> None:
        nonlocal errors
        async with sem:
            t0 = time.perf_counter()
            try:
                r = await client.post(
                    endpoint,
                    files={
                        "file_control_1": (f"c1_{idx}.jpg", c1, "image/jpeg"),
                        "file_control_2": (f"c2_{idx}.jpg", c2, "image/jpeg"),
                    },
                    data={
                        "roi_1": roi,
                        "roi_2": roi,
                        "study_code": f"LOAD-{idx:03d}",
                        "anatomical_site": "Dorso superior / Escápula",
                        "control_interval": "6 meses (Estándar)",
                        "simulate_outage": "all_cloud",
                    },
                    timeout=30.0,
                )
                if r.status_code == 200:
                    latencies.append((time.perf_counter() - t0) * 1000)
                else:
                    errors += 1
            except Exception:
                errors += 1

    t_all = time.perf_counter()
    if target_url == "asgi":
        import tempfile

        import adk_agents
        import main as api_main

        api_main._RATE_BUCKETS.clear()
        orig_db = adk_agents.DB_PATH
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            adk_agents.DB_PATH = os.path.join(tmpdir, "load_test.db")
            adk_agents.init_clinical_database(adk_agents.DB_PATH)
            try:
                transport = httpx.ASGITransport(app=api_main.app)
                async with httpx.AsyncClient(transport=transport, base_url="http://edge-load") as client:
                    await asyncio.gather(*(worker(i, client) for i in range(total_requests)))
            finally:
                adk_agents.DB_PATH = orig_db
    else:
        async with httpx.AsyncClient() as client:
            await asyncio.gather(*(worker(i, client) for i in range(total_requests)))

    elapsed = time.perf_counter() - t_all
    latencies.sort()
    p50 = round(statistics.median(latencies), 2) if latencies else 0.0
    p95 = round(latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))], 2) if latencies else 0.0
    rps = round(len(latencies) / max(elapsed, 0.001), 2)

    print(
        f"\n=== RESULTADOS LOAD TEST ({total_requests} reqs, concurrencia={concurrency}) ===\n"
        f"Exitosas: {len(latencies)} | Errores: {errors} | Tiempo total: {elapsed:.2f}s\n"
        f"Throughput: {rps} evals/s | Latencia p50: {p50} ms | Latencia p95: {p95} ms"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=int, default=12)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--url", type=str, default="asgi", help="URL del backend o 'asgi' en memoria")
    args = parser.parse_args()
    asyncio.run(run_load_test(args.requests, args.concurrency, args.url))
