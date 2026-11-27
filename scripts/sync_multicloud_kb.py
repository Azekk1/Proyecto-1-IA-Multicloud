"""
Sincronización e Indexación Multi-Cloud de Knowledge Bases (KB1 + KB2) — DermaGuard AI.
========================================================================================
Replica el corpus clínico oficial EXACTO (v2.0) en las 3 capas del Plan C:
  1. Edge Local (ChromaDB): espejo offline para postas rurales sin internet.
  2. Microsoft Azure (eastus2):
     - Azure Blob Storage (`clinical-knowledge-bases`): archivos fuente oficiales + manifiesto SHA-256.
     - Azure AI Search (Free Tier): 2 índices reales con búsqueda híbrida BM25 + Vector HNSW 1536-dim
       (`kb-criterios-clinicos` y `kb-protocolos-triage`) vectorizados con `text-embedding-3-small`.
  3. Google Cloud Platform (Santiago `southamerica-west1`):
     - Cloud Storage (`dermaguard-uai-2026-clinical-kb-mirror`): espejo documental + manifiesto SHA-256
       para auditoría, gobernanza y respaldo multi-cloud de las guías MINSAL / Consenso Melanoma.
"""

import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import quote

import httpx

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
DOCS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "docs"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from config import get_gcp_access_token, get_settings, resolve_azure_api_key  # noqa: E402
from rag import (  # noqa: E402
    KB_SCHEMA_VERSION,
    extract_all_kb_documents,
    populate_initial_guidelines,
    query_kb1_criterios_clinicos,
    query_kb2_protocolos_triage,
)

SOURCE_FILES = [
    ("consenso.pdf", "application/pdf"),
    ("guia.pdf", "application/pdf"),
    ("protocolo_triage_urgencia_dermatologia.md", "text/markdown; charset=utf-8"),
]


def _safe_search_key(raw_id: str) -> str:
    """Azure AI Search keys admiten [a-zA-Z0-9_-=]. Reemplaza puntos y caracteres especiales."""
    return re.sub(r"[^a-zA-Z0-9_\-=]", "_", raw_id)


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _build_index_schema(index_name: str) -> Dict[str, Any]:
    return {
        "name": index_name,
        "fields": [
            {"name": "id", "type": "Edm.String", "key": True, "searchable": False, "filterable": True},
            {"name": "content", "type": "Edm.String", "searchable": True, "analyzer": "es.lucene"},
            {"name": "source", "type": "Edm.String", "searchable": True, "filterable": True},
            {"name": "category", "type": "Edm.String", "searchable": False, "filterable": True},
            {"name": "risk_level", "type": "Edm.String", "searchable": False, "filterable": True},
            {"name": "schema_version", "type": "Edm.String", "searchable": False, "filterable": True},
            {
                "name": "content_vector",
                "type": "Collection(Edm.Single)",
                "searchable": True,
                "retrievable": False,
                "dimensions": 1536,
                "vectorSearchProfile": "dermaguard-hnsw-profile",
            },
        ],
        "vectorSearch": {
            "algorithms": [
                {
                    "name": "dermaguard-hnsw",
                    "kind": "hnsw",
                    "hnswParameters": {
                        "metric": "cosine",
                        "m": 4,
                        "efConstruction": 400,
                        "efSearch": 500,
                    },
                }
            ],
            "profiles": [
                {
                    "name": "dermaguard-hnsw-profile",
                    "algorithm": "dermaguard-hnsw",
                }
            ],
        },
    }


def _compute_azure_embeddings_batch(texts: List[str], batch_size: int = 32) -> List[List[float]]:
    settings = get_settings()
    api_key, _ = resolve_azure_api_key(settings)
    if not settings.azure_openai_endpoint or not api_key:
        raise RuntimeError("AZURE_OPENAI_ENDPOINT / AZURE_OPENAI_API_KEY no configurados.")

    url = (
        f"{settings.azure_openai_endpoint.rstrip('/')}/openai/deployments/"
        f"{settings.azure_openai_embedding_deployment}/embeddings"
        f"?api-version={settings.azure_openai_api_version}"
    )
    vectors: List[List[float]] = []
    with httpx.Client(timeout=45.0) as client:
        for i in range(0, len(texts), batch_size):
            batch = [t[:6000] for t in texts[i : i + batch_size]]
            for attempt in range(1, 7):
                res = client.post(
                    url,
                    headers={"api-key": api_key, "Content-Type": "application/json"},
                    json={"input": batch},
                )
                if res.status_code == 429:
                    wait_sec = int(res.headers.get("Retry-After", str(min(15 * attempt, 65))))
                    print(f"    [429 rate-limit lote {i // batch_size + 1}] esperando {wait_sec}s...")
                    time.sleep(wait_sec)
                    continue
                res.raise_for_status()
                data = res.json()["data"]
                data_sorted = sorted(data, key=lambda item: item["index"])
                vectors.extend([d["embedding"] for d in data_sorted])
                break
            else:
                raise RuntimeError(f"Agotados reintentos de embeddings Azure en lote {i // batch_size + 1}.")
            time.sleep(0.35)
    return vectors


def sync_azure_ai_search(kb1_docs: List[Dict[str, Any]], kb2_docs: List[Dict[str, Any]]) -> None:
    settings = get_settings()
    if not settings.azure_search_endpoint or not settings.azure_search_api_key:
        print("[SKIP] AZURE_SEARCH_ENDPOINT / AZURE_SEARCH_API_KEY no configurados.")
        return

    base_url = settings.azure_search_endpoint.rstrip("/")
    api_ver = settings.azure_search_api_version
    headers = {
        "api-key": settings.azure_search_api_key.strip(),
        "Content-Type": "application/json",
    }

    for index_name, docs in [
        (settings.azure_search_kb1_index, kb1_docs),
        (settings.azure_search_kb2_index, kb2_docs),
    ]:
        print(f"\n[Azure AI Search] Creando/actualizando índice '{index_name}' ({len(docs)} documentos)...")
        schema = _build_index_schema(index_name)
        with httpx.Client(timeout=30.0) as client:
            r_idx = client.put(
                f"{base_url}/indexes/{index_name}?api-version={api_ver}",
                headers=headers,
                json=schema,
            )
            r_idx.raise_for_status()
            print(f"  -> Índice '{index_name}' listo (HTTP {r_idx.status_code}).")

        print(f"  -> Calculando embeddings 1536-dim con {settings.azure_openai_embedding_deployment}...")
        vectors = _compute_azure_embeddings_batch([d["content"] for d in docs])

        actions = []
        for doc, vec in zip(docs, vectors):
            actions.append(
                {
                    "@search.action": "mergeOrUpload",
                    "id": _safe_search_key(doc["id"]),
                    "content": doc["content"],
                    "source": doc["source"],
                    "category": doc["category"],
                    "risk_level": doc["risk_level"],
                    "schema_version": doc["schema_version"],
                    "content_vector": vec,
                }
            )

        with httpx.Client(timeout=60.0) as client:
            for i in range(0, len(actions), 50):
                batch = actions[i : i + 50]
                r_up = client.post(
                    f"{base_url}/indexes/{index_name}/docs/index?api-version={api_ver}",
                    headers=headers,
                    json={"value": batch},
                )
                r_up.raise_for_status()
        print(f"  -> {len(actions)} documentos vectorizados e indexados en '{index_name}'.")


def sync_azure_blob_storage(manifest_bytes: bytes) -> None:
    settings = get_settings()
    account = settings.azure_kb_storage_account
    if not account:
        print("[SKIP] AZURE_KB_STORAGE_ACCOUNT no configurado.")
        return

    print(f"\n[Azure Blob Storage] Subiendo corpus oficial a '{account}/clinical-knowledge-bases'...")
    key_proc = subprocess.run(
        [
            "az",
            "storage",
            "account",
            "keys",
            "list",
            "--account-name",
            account,
            "--query",
            "[0].value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
        shell=(os.name == "nt"),
    )
    if key_proc.returncode != 0 or not key_proc.stdout.strip():
        print(f"  [WARN] No se pudo obtener clave de Storage Account '{account}': {key_proc.stderr.strip()}")
        return
    storage_key = key_proc.stdout.strip()

    for filename, _mime in SOURCE_FILES:
        fpath = os.path.join(DOCS_DIR, filename)
        if not os.path.exists(fpath):
            continue
        up = subprocess.run(
            [
                "az",
                "storage",
                "blob",
                "upload",
                "--account-name",
                account,
                "--account-key",
                storage_key,
                "--container-name",
                "clinical-knowledge-bases",
                "--name",
                f"v{KB_SCHEMA_VERSION}/{filename}",
                "--file",
                fpath,
                "--overwrite",
                "true",
                "-o",
                "none",
            ],
            capture_output=True,
            text=True,
            shell=(os.name == "nt"),
        )
        if up.returncode == 0:
            print(f"  -> Subido: https://{account}.blob.core.windows.net/clinical-knowledge-bases/v{KB_SCHEMA_VERSION}/{filename}")
        else:
            print(f"  [WARN] Error subiendo {filename} a Azure Blob: {up.stderr.strip()}")

    manifest_tmp = os.path.join(DOCS_DIR, ".kb_manifest_tmp.json")
    try:
        with open(manifest_tmp, "wb") as f:
            f.write(manifest_bytes)
        subprocess.run(
            [
                "az",
                "storage",
                "blob",
                "upload",
                "--account-name",
                account,
                "--account-key",
                storage_key,
                "--container-name",
                "clinical-knowledge-bases",
                "--name",
                f"v{KB_SCHEMA_VERSION}/kb_manifest.json",
                "--file",
                manifest_tmp,
                "--overwrite",
                "true",
                "-o",
                "none",
            ],
            capture_output=True,
            text=True,
            shell=(os.name == "nt"),
        )
        print(f"  -> Subido manifiesto v{KB_SCHEMA_VERSION}/kb_manifest.json")
    finally:
        if os.path.exists(manifest_tmp):
            os.remove(manifest_tmp)


async def sync_gcp_kb_mirror(manifest_bytes: bytes) -> None:
    settings = get_settings()
    bucket = settings.gcp_clinical_kb_bucket
    if not bucket:
        print("[SKIP] GCP_CLINICAL_KB_BUCKET no configurado.")
        return

    token = await get_gcp_access_token()
    if not token:
        print("[WARN] No se pudo obtener token GCP para sincronizar KB Mirror.")
        return

    print(f"\n[GCP Santiago KB Mirror] Subiendo corpus oficial a gs://{bucket}/v{KB_SCHEMA_VERSION}/...")
    headers_base = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=45.0) as client:
        for filename, mime in SOURCE_FILES:
            fpath = os.path.join(DOCS_DIR, filename)
            if not os.path.exists(fpath):
                continue
            with open(fpath, "rb") as f:
                raw = f.read()
            obj_name = f"v{KB_SCHEMA_VERSION}/{filename}"
            url = (
                f"https://storage.googleapis.com/upload/storage/v1/b/"
                f"{quote(bucket)}/o?uploadType=media&name={quote(obj_name)}"
            )
            r = await client.post(url, headers={**headers_base, "Content-Type": mime}, content=raw)
            r.raise_for_status()
            print(f"  -> Subido: gs://{bucket}/{obj_name} ({len(raw)} bytes)")

        man_name = f"v{KB_SCHEMA_VERSION}/kb_manifest.json"
        r_m = await client.post(
            f"https://storage.googleapis.com/upload/storage/v1/b/{quote(bucket)}/o?uploadType=media&name={quote(man_name)}",
            headers={**headers_base, "Content-Type": "application/json"},
            content=manifest_bytes,
        )
        r_m.raise_for_status()
        print(f"  -> Subido: gs://{bucket}/{man_name}")


async def main() -> None:
    print("=== Sincronización Multi-Cloud de Knowledge Bases (KB1 + KB2) — DermaGuard AI ===")
    populate_initial_guidelines(force_reindex=False)
    kb1_docs, kb2_docs = extract_all_kb_documents()
    print(f"Corpus canónico v{KB_SCHEMA_VERSION}: KB1={len(kb1_docs)} docs | KB2={len(kb2_docs)} docs")

    manifest = {
        "schema_version": KB_SCHEMA_VERSION,
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "kb1_count": len(kb1_docs),
        "kb2_count": len(kb2_docs),
        "source_files": {
            fname: _sha256_file(os.path.join(DOCS_DIR, fname))
            for fname, _ in SOURCE_FILES
            if os.path.exists(os.path.join(DOCS_DIR, fname))
        },
    }
    manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")

    # 1. Google Cloud Santiago KB Mirror
    await sync_gcp_kb_mirror(manifest_bytes)

    # 2. Microsoft Azure Blob Storage (archivos fuente oficiales)
    sync_azure_blob_storage(manifest_bytes)

    # 3. Microsoft Azure AI Search (KB1 + KB2 HNSW Vector + BM25)
    sync_azure_ai_search(kb1_docs, kb2_docs)

    # 4. Prueba viva de recuperación híbrida KB1 + KB2
    print("\n=== Verificación Viva de Recuperación Híbrida (KB1 + KB2) ===")
    await asyncio.sleep(2.0)  # Pequeña espera para commit del índice en Azure AI Search
    hit_kb1 = query_kb1_criterios_clinicos("expansión rápida superior al 20% sospecha melanoma biopsia", n_results=2)
    hit_kb2 = query_kb2_protocolos_triage("Triage Nivel 1 Rojo regresión tumoral plazo 48 a 72 horas", n_results=2)
    print(f"\n[KB1 Top Hit]:\n{hit_kb1[:420]}...")
    print(f"\n[KB2 Top Hit]:\n{hit_kb2[:420]}...")


if __name__ == "__main__":
    asyncio.run(main())
