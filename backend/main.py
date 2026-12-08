"""
API REST Segura Multi-Cloud (Plan C) — DermaGuard AI (FastAPI)
- Edge Local: visión OpenCV CIE LAB ΔE76 (Zero Biometric Leakage) + SQLite + LM Studio.
- Microsoft Azure: inferencia clínica primaria stateless (gpt-4o) + Key Vault.
- Google Cloud (southamerica-west1, Santiago): Firestore + GCS WORM (KMS) + Vertex AI Gemini.
"""

import json
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Deque, Dict, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from adk_agents import (
    VALID_CHAOS_MODES,
    VALID_ROUTING_MODES,
    get_clinical_record_by_id,
    get_trace_by_id,
    list_clinical_records,
    list_observability_traces,
    orchestrator_agent,
    restore_local_record_tamper,
    simulate_local_record_tamper,
    verify_clinical_record_cross_cloud,
)
from clinical_nlp import analyze_chilean_anamnesis, detect_clinical_contradictions
from config import get_cloud_readiness, get_settings, resolve_azure_api_key
from demo_cases import get_demo_cases
from fhir_exporter import build_hl7_fhir_diagnostic_report
from guardrails import inspect_and_sanitize_inputs
from rag import populate_initial_guidelines, warmup_rag_models
from triage import evaluate_clinical_triage
from vision import ImageQualityGuardrailError

logger = logging.getLogger("DermaGuard.API")

ALLOWED_IMAGE_MIMES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/tiff",
    "image/webp",
}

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
    if data.startswith(b"\xff\xd8\xff"):
        return True
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if data.startswith((b"II*\x00", b"MM\x00*")):
        return True
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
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
    title="DermaGuard AI - Multi-Cloud Clinical API (Plan C)",
    version="3.0.0",
    description=(
        "API Clínica Multi-Cloud (Edge + Microsoft Azure + Google Cloud Santiago southamerica-west1), "
        "Triage PROT-DERMA-2026-V2, Doble Lectura Oncológica, HL7 FHIR R4 e Integridad SHA-256."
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


@app.get("/api/cloud-status", dependencies=[Depends(verify_api_key)])
async def cloud_status():
    """Expone el estado en vivo de todas las capas Multi-Cloud (Edge, Azure, GCP Santiago)."""
    return get_cloud_readiness()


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
    patient_notes: str = Form(""),
    apply_dullrazor: bool = Form(True),
    simulate_outage: str = Form("none"),
    routing_mode: str = Form("plan_c"),
    force_image_validation_override: bool = Form(False),
):
    bytes_1 = await _read_and_validate_image(file_control_1, "Control 1")
    bytes_2 = await _read_and_validate_image(file_control_2, "Control 2")
    box_1 = _parse_roi_box(roi_1, "roi_1")
    box_2 = _parse_roi_box(roi_2, "roi_2")

    chaos_mode = simulate_outage.strip().lower()
    if chaos_mode not in VALID_CHAOS_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"Modo simulate_outage inválido ({simulate_outage}). Valores: {sorted(VALID_CHAOS_MODES)}.",
        )

    eff_routing = routing_mode.strip().lower()
    if eff_routing not in VALID_ROUTING_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"Modo routing_mode inválido ({routing_mode}). Valores: {sorted(VALID_ROUTING_MODES)}.",
        )

    clinical_context = {
        "study_code": study_code.strip()[:80] or "NO-ESPECIFICADO",
        "anatomical_site": anatomical_site.strip()[:120] or "No especificada",
        "control_interval": control_interval.strip()[:80] or "6 meses (Estándar)",
        "patient_notes": patient_notes,
    }

    try:
        return await orchestrator_agent.execute_pipeline(
            bytes_1=bytes_1,
            bytes_2=bytes_2,
            box_1=box_1,
            box_2=box_2,
            clinical_context=clinical_context,
            apply_dullrazor=apply_dullrazor,
            simulate_outage=chaos_mode,
            routing_mode=eff_routing,
            bypass_image_validation=force_image_validation_override,
        )
    except ImageQualityGuardrailError as img_err:
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": "INVALID_OR_MISMATCHED_IMAGES",
                "title": "Captura no válida para comparación clínica",
                "message": img_err.message,
                "reasons": img_err.reasons,
                "recommendations": img_err.recommendations,
                "diagnostics": img_err.diagnostics,
            },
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
    """Devuelve los registros clínicos persistidos con su hash SHA-256 y estado de replicación GCP."""
    records = list_clinical_records(limit)
    return {
        "count": len(records),
        "records": records,
    }


@app.get("/api/clinical-records/{record_id}/verify", dependencies=[Depends(verify_api_key)])
async def verify_record(record_id: int):
    """Valida firma SHA-256 local y la cruza contra el registro forense en GCP Firestore Santiago."""
    verification = await verify_clinical_record_cross_cloud(record_id)
    if verification is None:
        raise HTTPException(status_code=404, detail=f"Registro clínico ID={record_id} no encontrado.")
    return verification


@app.post("/api/clinical-records/{record_id}/simulate-tamper", dependencies=[Depends(verify_api_key)])
async def simulate_record_tamper(record_id: int):
    """Demo Chaos/Forense: altera temporalmente el informe en SQLite para probar detección SHA-256 contra GCP."""
    if not get_settings().enable_chaos_mode:
        raise HTTPException(status_code=403, detail="Chaos/Tamper demo deshabilitado en producción.")
    res = simulate_local_record_tamper(record_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Registro clínico ID={record_id} no encontrado.")
    return res


@app.post("/api/clinical-records/{record_id}/restore-tamper", dependencies=[Depends(verify_api_key)])
async def restore_record_tamper(record_id: int):
    """Restaura el informe original en SQLite tras la demostración de tamper detection."""
    if not get_settings().enable_chaos_mode:
        raise HTTPException(status_code=403, detail="Chaos/Tamper demo deshabilitado en producción.")
    res = restore_local_record_tamper(record_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Registro clínico ID={record_id} no encontrado.")
    return res


@app.get("/api/clinical-records/{record_id}/fhir", dependencies=[Depends(verify_api_key)])
async def export_record_fhir(record_id: int):
    """Exporta la evaluación en formato estándar interoperable HL7 FHIR R4 (DiagnosticReport)."""
    record = get_clinical_record_by_id(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Registro clínico ID={record_id} no encontrado.")
    fhir_doc = build_hl7_fhir_diagnostic_report(record)
    return JSONResponse(
        content=fhir_doc,
        media_type="application/fhir+json",
        headers={
            "Content-Disposition": f'attachment; filename="fhir-{record["trace_id"]}.json"'
        },
    )


@app.get("/api/observability-logs", dependencies=[Depends(verify_api_key)])
async def get_observability_logs(limit: int = Query(default=50, ge=1, le=250)):
    """Devuelve trazas persistentes de observabilidad, latencias por agente y eventos Multi-Cloud."""
    traces = list_observability_traces(limit)
    return {
        "total_events": len(traces),
        "traces": traces,
    }


@app.get("/api/observability-logs/{trace_id}", dependencies=[Depends(verify_api_key)])
async def get_trace_delegation(trace_id: str):
    """Devuelve la traza completa de delegación en 3 niveles (L1 -> L2 -> L3) para un trace_id."""
    result = get_trace_by_id(trace_id)
    if not result["spans"]:
        raise HTTPException(status_code=404, detail=f"Traza {trace_id} no encontrada.")
    return result


@app.get("/api/adk-topology", dependencies=[Depends(verify_api_key)])
async def get_adk_topology():
    """Expone la jerarquía activa de 3 niveles de profundidad (10 nodos — Plan C Multi-Cloud)."""
    return orchestrator_agent.get_topology()


@app.get("/api/demo-cases", dependencies=[Depends(verify_api_key)])
async def list_demo_cases():
    """Entrega los 4 casos clínicos curados de 1 clic para demostración en vivo."""
    return {"cases": get_demo_cases()}


@app.get("/api/evaluation-summary", dependencies=[Depends(verify_api_key)])
async def get_evaluation_summary():
    """Retorna los resultados reales del evaluador Multi-Cloud (100 casos + LLM-as-a-Judge cruzado)."""
    import os

    summary_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval_summary.json")
    if not os.path.exists(summary_path):
        raise HTTPException(
            status_code=404,
            detail="Aún no se ha ejecutado scripts/evaluar_multicloud.py (eval_summary.json no encontrado).",
        )
    with open(summary_path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/evaluation-golden-300", dependencies=[Depends(verify_api_key)])
async def get_evaluation_golden_300():
    """Retorna el reporte de las 3 corridas independientes sobre el Golden Set de 320 casos."""
    import os

    golden_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval_golden_300_summary.json")
    if not os.path.exists(golden_path):
        raise HTTPException(
            status_code=404,
            detail="Aún no se ha ejecutado scripts/evaluar_golden_set_300.py (eval_golden_300_summary.json no encontrado).",
        )
    with open(golden_path, "r", encoding="utf-8") as f:
        return json.load(f)


class EdgeCasePlaygroundInput(BaseModel):
    study_code: str = Field(default="DEMO-EDGE-CL-01", max_length=120)
    anatomical_site: str = Field(default="Dorso superior / Escápula", max_length=120)
    patient_notes: str = Field(default="", max_length=1200)
    delta_area_percent: float = Field(default=12.0, ge=-100.0, le=500.0)
    control_2_circularity: float = Field(default=0.76, ge=0.0, le=1.0)
    control_2_asymmetry: float = Field(default=0.18, ge=0.0, le=1.0)
    polychromy_warning: bool = False
    routing_mode: str = Field(default="finops_hybrid")


@app.post("/api/edge-case-playground", dependencies=[Depends(verify_api_key)])
async def run_edge_case_playground(body: EdgeCasePlaygroundInput):
    """
    Laboratorio interactivo en vivo (<50 ms) para demostrar en examen:
      1) Guardrail Anti-Injection + Anonimización de RUT chileno (Ley 20.584).
      2) Parser NLP de dialecto chileno APS por cláusulas adversativas + Contradicciones.
      3) Triage Determinista PROT-DERMA-2026-V2 + Decisión de Enrutamiento Híbrido FinOps.
    """
    guardrail = inspect_and_sanitize_inputs(body.study_code, body.patient_notes)
    a1 = 1000.0
    a2 = round(max(0.0, a1 * (1.0 + body.delta_area_percent / 100.0)), 2)
    metrics = {
        "control_1_area": a1,
        "control_2_area": a2,
        "delta_area_percent": body.delta_area_percent,
        "control_1_circularity": 0.80,
        "control_2_circularity": body.control_2_circularity,
        "delta_circularity": round(body.control_2_circularity - 0.80, 3),
        "control_2_asymmetry": body.control_2_asymmetry,
        "polychromy_warning": body.polychromy_warning,
    }
    anamnesis = analyze_chilean_anamnesis(guardrail.sanitized_patient_notes, body.anatomical_site)
    detect_clinical_contradictions(metrics, guardrail.sanitized_patient_notes, anamnesis=anamnesis)
    triage = evaluate_clinical_triage(metrics, anamnesis=anamnesis)

    mode = body.routing_mode if body.routing_mode in VALID_ROUTING_MODES else "finops_hybrid"
    if mode == "finops_hybrid" and triage.level_number == 4:
        route = {
            "mode": mode,
            "primary_target": "Edge On-Premise GPU (LM Studio / Ollama — RX 9070 XT)",
            "secondary_audit": "Omitida (Nivel 4 benigno — ahorro FinOps)",
            "forensic_target": "GCP Santiago (Firestore SHA-256)",
            "estimated_cost_usd": 0.00005,
            "rationale": "65% del volumen APS es benigno: se resuelve localmente a $0 en tokens cloud con Zero Data Egress.",
        }
    elif triage.level_number == 1:
        route = {
            "mode": mode,
            "primary_target": "Microsoft Azure AI Foundry (GPT-5.5) + Azure AI Search (KB1+KB2)",
            "secondary_audit": "Google Cloud Vertex AI (Gemini 3 Flash — Doble Lectura Obligatoria N1 Rojo)",
            "forensic_target": "GCP Santiago southamerica-west1 (Firestore SHA-256 + GCS WORM KMS)",
            "estimated_cost_usd": 0.0080,
            "rationale": "Sospecha oncológica crítica: activa consenso independiente Cross-Cloud (elimina single-model bias).",
        }
    else:
        route = {
            "mode": mode,
            "primary_target": "Microsoft Azure AI Foundry (GPT-5.5) + Azure AI Search (KB1+KB2)",
            "secondary_audit": "Failover Activo listo en GCP Vertex AI Gemini 3 Flash",
            "forensic_target": "GCP Santiago southamerica-west1 (Firestore SHA-256 + GCS WORM KMS)",
            "estimated_cost_usd": 0.00655,
            "rationale": "Atipia moderada/límite: síntesis clínica primaria con guías MINSAL en la nube.",
        }

    return {
        "guardrail": guardrail.model_dump(),
        "anamnesis": anamnesis.model_dump(),
        "triage": triage.model_dump(),
        "routing_decision": route,
    }
