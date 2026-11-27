"""
API REST Segura — DermaGuard AI (FastAPI)
- Inicialización RAG y warm-up mediante lifespan (no bloquea imports).
- CORS restrictivo configurable por entorno.
- Autenticación opcional por header X-API-Key (cuando DERMAGUARD_API_KEY está configurada).
- Validación estricta de uploads (tamaño máximo, MIME y magic bytes) y ROI (Pydantic).
- Rate limiting por IP en endpoint de análisis clínico.
"""

import json
import time
import logging
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Optional, Dict, Deque

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Header, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ValidationError

from config import get_settings, resolve_azure_api_key
from rag import populate_initial_guidelines, warmup_rag_models
from adk_agents import (
    orchestrator_agent,
    list_clinical_records,
    list_observability_traces,
    verify_clinical_record_integrity,
)

logger = logging.getLogger("DermaGuard.API")

ALLOWED_IMAGE_MIMES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/tiff",
    "image/webp",
}

# Sliding window de rate limiting por IP (en memoria)
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


class ROIBoxInput(BaseModel):
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    w: float = Field(..., ge=0.0, le=1.0)
    h: float = Field(..., ge=0.0, le=1.0)


def _has_valid_image_magic(data: bytes) -> bool:
    """Verifica firma de cabecera (magic bytes) para JPEG, PNG, TIFF o WEBP."""
    if len(data) < 12:
        return False
    if data.startswith(b"\xff\xd8\xff"):  # JPEG
        return True
    if data.startswith(b"\x89PNG\r\n\x1a\n"):  # PNG
        return True
    if data.startswith((b"II*\x00", b"MM\x00*")):  # TIFF
        return True
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":  # WEBP
        return True
    return False


async def _read_and_validate_image(upload: UploadFile, label: str) -> bytes:
    settings = get_settings()
    if upload.content_type and upload.content_type.lower() not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=400,
            detail=f"Formato de archivo no admitido en {label} ({upload.content_type}). Use JPG, PNG, TIFF o WEBP.",
        )

    data = await upload.read(settings.max_upload_bytes + 1)
    if len(data) == 0:
        raise HTTPException(status_code=400, detail=f"El archivo de {label} está vacío.")
    if len(data) > settings.max_upload_bytes:
        max_mb = round(settings.max_upload_bytes / (1024 * 1024), 1)
        raise HTTPException(
            status_code=413,
            detail=f"El archivo de {label} excede el límite máximo permitido de {max_mb} MB.",
        )
    if not _has_valid_image_magic(data):
        raise HTTPException(
            status_code=400,
            detail=f"El contenido binario de {label} no corresponde a una imagen válida.",
        )
    return data


def _parse_roi_box(raw_roi: Optional[str], label: str) -> Optional[Dict[str, float]]:
    if not raw_roi:
        return None
    try:
        parsed = json.loads(raw_roi)
        validated = ROIBoxInput.model_validate(parsed)
        return validated.model_dump()
    except (json.JSONDecodeError, ValidationError):
        raise HTTPException(
            status_code=400,
            detail=f"Coordenadas ROI inválidas en {label}. Se esperan valores normalizados entre 0 y 1.",
        )


def verify_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> None:
    """
    Si DERMAGUARD_API_KEY está configurada en entorno, exige coincidencia exacta en X-API-Key.
    Si no está configurada (entorno de desarrollo local), permite el acceso.
    """
    expected_key = get_settings().dermaguard_api_key
    if expected_key and expected_key.strip():
        if not x_api_key or x_api_key.strip() != expected_key.strip():
            raise HTTPException(
                status_code=401,
                detail="Acceso no autorizado. Se requiere cabecera X-API-Key válida.",
            )


def enforce_rate_limit(request: Request) -> None:
    settings = get_settings()
    limit = settings.rate_limit_per_minute
    if limit <= 0:
        return
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _RATE_BUCKETS[client_ip]
    while bucket and (now - bucket[0]) > 60.0:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(
            status_code=429,
            detail="Límite de solicitudes por minuto excedido. Intente nuevamente en unos segundos.",
        )
    bucket.append(now)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    populate_initial_guidelines()
    warmup_rag_models()
    yield


settings = get_settings()

app = FastAPI(
    title="DermaGuard AI - Multi-Agent Clinical API",
    version="2.1.0",
    description=(
        "API de Orquestación Multi-Agente (3 Niveles), 2 Knowledge Bases RAG, "
        "Triage PROT-DERMA-2026-V2 y Persistencia Clínica con Integridad SHA-256."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_allowed_origins_list(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)


@app.get("/health")
async def health_check():
    """Endpoint público de salud sin exposición de datos clínicos."""
    _, secret_source = resolve_azure_api_key()
    return {
        "status": "ok",
        "service": "dermaguard-ai",
        "version": app.version,
        "secret_source": secret_source,
    }


@app.post(
    "/api/dermatology-analyze",
    dependencies=[Depends(verify_api_key), Depends(enforce_rate_limit)],
)
async def analyze_dermatology(
    file_control_1: UploadFile = File(...),
    file_control_2: UploadFile = File(...),
    roi_1: Optional[str] = Form(None),
    roi_2: Optional[str] = Form(None),
    study_code: str = Form("NO-ESPECIFICADO"),
    anatomical_site: str = Form("No especificada"),
    control_interval: str = Form("6 meses (Estándar)"),
):
    bytes_1 = await _read_and_validate_image(file_control_1, "Control 1")
    bytes_2 = await _read_and_validate_image(file_control_2, "Control 2")
    box_1 = _parse_roi_box(roi_1, "roi_1")
    box_2 = _parse_roi_box(roi_2, "roi_2")

    clinical_context = {
        "study_code": study_code.strip()[:80] or "NO-ESPECIFICADO",
        "anatomical_site": anatomical_site.strip()[:120] or "No especificada",
        "control_interval": control_interval.strip()[:80] or "6 meses (Estándar)",
    }

    try:
        return await orchestrator_agent.execute_pipeline(
            bytes_1=bytes_1,
            bytes_2=bytes_2,
            box_1=box_1,
            box_2=box_2,
            clinical_context=clinical_context,
        )
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception:
        logger.exception("Error interno no controlado en /api/dermatology-analyze")
        raise HTTPException(
            status_code=500,
            detail="Error interno al procesar la evaluación clínica. Revise los registros de observabilidad.",
        )


@app.get("/api/clinical-records", dependencies=[Depends(verify_api_key)])
async def get_clinical_records(limit: int = Query(default=25, ge=1, le=100)):
    """Devuelve los registros clínicos persistidos en la base de datos propia con su hash SHA-256."""
    records = list_clinical_records(limit)
    return {
        "count": len(records),
        "records": records,
    }


@app.get("/api/clinical-records/{record_id}/verify", dependencies=[Depends(verify_api_key)])
async def verify_record(record_id: int):
    """Recalcula y valida la firma SHA-256 integral de un registro clínico almacenado."""
    verification = verify_clinical_record_integrity(record_id)
    if verification is None:
        raise HTTPException(status_code=404, detail=f"Registro clínico ID={record_id} no encontrado.")
    return verification


@app.get("/api/observability-logs", dependencies=[Depends(verify_api_key)])
async def get_observability_logs(limit: int = Query(default=50, ge=1, le=250)):
    """Devuelve trazas persistentes de observabilidad, latencias por agente y eventos de resiliencia."""
    traces = list_observability_traces(limit)
    return {
        "total_events": len(traces),
        "traces": traces,
    }


@app.get("/api/adk-topology", dependencies=[Depends(verify_api_key)])
async def get_adk_topology():
    """Expone la jerarquía activa de 3 niveles de profundidad (9 nodos) del orquestador."""
    return orchestrator_agent.get_topology()
