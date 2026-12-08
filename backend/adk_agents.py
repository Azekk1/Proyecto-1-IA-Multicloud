"""
Arquitectura Multi-Agente Jerárquica de 3 Niveles (10 Nodos — Plan C Multi-Cloud) — DermaGuard AI
=================================================================================================
- Nivel 1 (Orquestador Raíz):
  * Clinical_Orchestrator_Agent
- Nivel 2 (Coordinadores de Dominio):
  * Vision_Coordinator (Edge local paralelo Control 1 + Control 2)
  * Clinical_RAG_Coord (queries dinámicas sin contaminación semántica)
  * LLM_Inference_Coord (Plan C: Azure primario -> GCP Gemini failover -> Edge LM Studio -> Math + Doble Lectura)
  * Persistence_Coord (SQLite SHA-256 + Replicación Forense GCP Santiago + HL7 FHIR R4)
- Nivel 3 (Sub-Agentes Operativos y Tools):
  * Guidelines_KB_Agent (KB 1 Criterios Clínicos)
  * Triage_Protocol_Agent (KB 2 Protocolos + Motor determinista PROT-DERMA-2026-V2)
  * Prompt_Synthesis_Worker (Resiliencia 4 anillos + Chaos Mode)
  * Cross_Cloud_Clinical_Auditor (Plan C: Doble Lectura GCP Gemini SOLO en Nivel 1 Rojo)
  * Audit_Security_Worker (SQLite Pydantic SHA-256 integral + GCP Firestore/GCS WORM Santiago)
"""

import asyncio
import hashlib
import json
import logging
import os
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx
from pydantic import BaseModel, Field

try:
    import google.adk as _google_adk_pkg
    from google.adk.agents import BaseAgent as _ADKBaseAgent
    from google.adk.agents import ParallelAgent as _ADKParallelAgent
    from google.adk.agents import SequentialAgent as _ADKSequentialAgent
    from google.adk.events import Event as _ADKEvent
    from google.adk.events import EventActions as _ADKEventActions
    from google.adk.sessions import InMemorySessionService as _ADKInMemorySessionService
    from google.adk.tools import FunctionTool as _ADKFunctionTool

    GOOGLE_ADK_AVAILABLE = True
    GOOGLE_ADK_VERSION = str(getattr(_google_adk_pkg, "__version__", "unknown"))
except Exception:  # pragma: no cover
    GOOGLE_ADK_AVAILABLE = False
    GOOGLE_ADK_VERSION = "unavailable"
    _ADKBaseAgent = None
    _ADKParallelAgent = None
    _ADKSequentialAgent = None
    _ADKEvent = None
    _ADKEventActions = None
    _ADKInMemorySessionService = None
    _ADKFunctionTool = None

from clinical_nlp import AnamnesisAnalysis, analyze_chilean_anamnesis, detect_clinical_contradictions
from cloud_logging import CloudLoggingShipResult, ship_trace_batch_to_cloud_logging
from config import get_cloud_readiness, get_settings, resolve_azure_api_key
from fhir_exporter import build_hl7_fhir_diagnostic_report
from gcp_audit import (
    GCPAuditSyncResult,
    sync_record_to_gcp_santiago,
    verify_record_against_gcp_santiago,
)
from guardrails import GuardrailResult, inspect_and_sanitize_inputs
from llm_client import (
    CrossCloudAuditResult,
    LLMInferenceResult,
    audit_clinical_report_cross_cloud,
    build_clinical_prompt,
    build_deterministic_fallback,
    call_azure_openai,
    call_gcp_gemini,
    call_lm_studio,
)
from rag import query_kb1_criterios_clinicos, query_kb2_protocolos_triage
from triage import PROTOCOL_VERSION, TriageAssessment, evaluate_clinical_triage
from vision import (
    ImageQualityGuardrailError,
    calculate_differential_metrics,
    process_lesion_image,
    validate_image_pair_coherence,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "dermaguard_clinical.db")
LOG_PATH = os.path.join(BASE_DIR, "dermaguard_observability.log")

VALID_CHAOS_MODES = {"none", "azure", "azure_gcp", "all_cloud"}
VALID_ROUTING_MODES = {"plan_c", "finops_hybrid"}

# Mapa canónico de delegación jerárquica de 3 niveles (10 agentes diferenciados)
AGENT_PARENT_MAP: Dict[str, Optional[str]] = {
    "Clinical_Orchestrator_Agent": None,
    "Vision_Coordinator": "Clinical_Orchestrator_Agent",
    "Clinical_RAG_Coord": "Clinical_Orchestrator_Agent",
    "LLM_Inference_Coord": "Clinical_Orchestrator_Agent",
    "Persistence_Coord": "Clinical_Orchestrator_Agent",
    "Guidelines_KB_Agent": "Clinical_RAG_Coord",
    "Triage_Protocol_Agent": "Clinical_RAG_Coord",
    "Prompt_Synthesis_Worker": "LLM_Inference_Coord",
    "Cross_Cloud_Clinical_Auditor": "LLM_Inference_Coord",
    "Audit_Security_Worker": "Persistence_Coord",
}

# ---------------------------------------------------------------------------
# 1. SISTEMA DE LOGS Y OBSERVABILIDAD PERSISTENTE (SQLite + Archivo + Caché)
# ---------------------------------------------------------------------------
logger = logging.getLogger("DermaGuard.ADK")
logger.setLevel(logging.INFO)
if not logger.handlers:
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
    fh.setFormatter(formatter)
    sh = logging.StreamHandler()
    sh.setFormatter(formatter)
    logger.addHandler(fh)
    logger.addHandler(sh)

RECENT_TRACES: List[Dict[str, Any]] = []
_TAMPER_BACKUPS: Dict[int, str] = {}


def _get_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    return sqlite3.connect(db_path or DB_PATH)


def init_clinical_database(db_path: Optional[str] = None) -> None:
    """Inicializa y migra de forma segura las tablas de evaluaciones clínicas y trazas."""
    with _get_db_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS clinical_evaluations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trace_id TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                study_code TEXT NOT NULL DEFAULT 'NO-ESPECIFICADO',
                anatomical_site TEXT NOT NULL DEFAULT 'No especificada',
                control_interval TEXT NOT NULL DEFAULT '6 meses (Estándar)',
                control_1_area REAL NOT NULL,
                control_2_area REAL NOT NULL,
                delta_area_percent REAL NOT NULL,
                control_1_circularity REAL NOT NULL,
                control_2_circularity REAL NOT NULL,
                delta_circularity REAL NOT NULL,
                triage_level TEXT NOT NULL,
                glasgow_score INTEGER NOT NULL DEFAULT 0,
                patient_notes_sanitized TEXT NOT NULL DEFAULT '',
                protocol_version TEXT NOT NULL DEFAULT 'PROT-DERMA-2026-V2',
                llm_provider TEXT NOT NULL DEFAULT 'azure_gpt4o',
                fallback_triggered INTEGER NOT NULL DEFAULT 0,
                concordance_score INTEGER,
                audit_passed INTEGER,
                gcp_audit_status TEXT NOT NULL DEFAULT 'skipped_unconfigured',
                gcp_forensic_uri TEXT,
                kb1_sources_used TEXT NOT NULL,
                kb2_sources_used TEXT NOT NULL,
                clinical_report_excerpt TEXT NOT NULL,
                clinical_report_full TEXT NOT NULL DEFAULT '',
                integrity_sha256 TEXT NOT NULL
            )
            """
        )

        existing_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(clinical_evaluations)").fetchall()
        }
        migrations = [
            ("study_code", "TEXT NOT NULL DEFAULT 'NO-ESPECIFICADO'"),
            ("anatomical_site", "TEXT NOT NULL DEFAULT 'No especificada'"),
            ("control_interval", "TEXT NOT NULL DEFAULT '6 meses (Estándar)'"),
            ("glasgow_score", "INTEGER NOT NULL DEFAULT 0"),
            ("patient_notes_sanitized", "TEXT NOT NULL DEFAULT ''"),
            ("protocol_version", "TEXT NOT NULL DEFAULT 'PROT-DERMA-2026-V2'"),
            ("llm_provider", "TEXT NOT NULL DEFAULT 'azure_gpt4o'"),
            ("fallback_triggered", "INTEGER NOT NULL DEFAULT 0"),
            ("concordance_score", "INTEGER"),
            ("audit_passed", "INTEGER"),
            ("gcp_audit_status", "TEXT NOT NULL DEFAULT 'skipped_unconfigured'"),
            ("gcp_forensic_uri", "TEXT"),
            ("clinical_report_full", "TEXT NOT NULL DEFAULT ''"),
        ]
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE clinical_evaluations ADD COLUMN {col_name} {col_def}")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_traces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                trace_id TEXT NOT NULL,
                adk_level TEXT NOT NULL,
                parent_agent TEXT DEFAULT '',
                agent TEXT NOT NULL,
                action TEXT NOT NULL,
                latency_ms REAL NOT NULL,
                status TEXT NOT NULL,
                detail TEXT NOT NULL
            )
            """
        )
        trace_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(agent_traces)").fetchall()
        }
        if "parent_agent" not in trace_cols:
            conn.execute("ALTER TABLE agent_traces ADD COLUMN parent_agent TEXT DEFAULT ''")
        conn.commit()


init_clinical_database()


def emit_agent_log(
    trace_id: str,
    level: str,
    agent_name: str,
    action: str,
    latency_ms: float,
    status: str = "OK",
    detail: str = "",
    parent_agent: Optional[str] = None,
) -> Dict[str, Any]:
    resolved_parent = parent_agent if parent_agent is not None else AGENT_PARENT_MAP.get(agent_name)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "trace_id": trace_id,
        "adk_level": level,
        "parent_agent": resolved_parent,
        "agent": agent_name,
        "action": action,
        "latency_ms": round(latency_ms, 2),
        "status": status,
        "detail": detail,
    }
    parent_tag = f" parent={resolved_parent}" if resolved_parent else ""
    msg = (
        f"[trace={trace_id}] [{level}] {agent_name}{parent_tag} -> {action} | "
        f"{entry['latency_ms']}ms | status={status} {detail}"
    )
    if status in ("ERROR", "TIMEOUT", "TAMPER_ALERT"):
        logger.error(msg)
    elif status in (
        "RETRY",
        "WARNING",
        "CHAOS_SIMULATED",
        "GUARDRAIL_BLOCKED",
        "FALLBACK",
        "FALLBACK_GCP",
        "FALLBACK_LOCAL",
        "FALLBACK_MATH",
        "DEGRADED_FALLBACK",
    ):
        logger.warning(msg)
    else:
        logger.info(msg)

    RECENT_TRACES.append(entry)
    if len(RECENT_TRACES) > 250:
        RECENT_TRACES.pop(0)

    try:
        with _get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO agent_traces (
                    timestamp, trace_id, adk_level, parent_agent, agent, action, latency_ms, status, detail
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["timestamp"],
                    entry["trace_id"],
                    entry["adk_level"],
                    resolved_parent or "",
                    entry["agent"],
                    entry["action"],
                    entry["latency_ms"],
                    entry["status"],
                    entry["detail"],
                ),
            )
            conn.commit()
    except Exception as db_exc:
        logger.warning("No se pudo persistir traza en SQLite: %s", db_exc)

    return entry


# ---------------------------------------------------------------------------
# 2. ESQUEMA DE VALIDACIÓN SEGURA E INTEGRIDAD CRIPTOGRÁFICA (SHA-256 COMPLETO)
# ---------------------------------------------------------------------------
class ClinicalEvaluationRecord(BaseModel):
    trace_id: str = Field(..., min_length=6)
    study_code: str = Field(default="NO-ESPECIFICADO", max_length=80)
    anatomical_site: str = Field(default="No especificada", max_length=120)
    control_interval: str = Field(default="6 meses (Estándar)", max_length=80)
    control_1_area: float = Field(..., ge=0.0)
    control_2_area: float = Field(..., ge=0.0)
    delta_area_percent: float
    control_1_circularity: float = Field(..., ge=0.0, le=1.5)
    control_2_circularity: float = Field(..., ge=0.0, le=1.5)
    delta_circularity: float
    triage_level: str
    glasgow_score: int = 0
    patient_notes_sanitized: str = ""
    protocol_version: str = Field(default=PROTOCOL_VERSION)
    llm_provider: str = Field(default="azure_gpt4o")
    fallback_triggered: bool = False
    concordance_score: Optional[int] = None
    audit_passed: Optional[bool] = None
    kb1_sources_used: str
    kb2_sources_used: str
    clinical_report_full: str


def compute_record_sha256(payload: Dict[str, Any]) -> str:
    """Calcula firma SHA-256 canónica sobre la totalidad de los campos clínicos del registro."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def database_write_tool(
    record: ClinicalEvaluationRecord,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Tool de escritura segura en base de datos propia invocada por Audit_Security_Worker (Nivel 3).
    Valida el esquema con Pydantic, genera firma SHA-256 integral e inserta parametrizadamente.
    """
    created_at = datetime.now(timezone.utc).isoformat()
    excerpt = record.clinical_report_full[:600]

    canonical_payload = {
        "trace_id": record.trace_id,
        "created_at": created_at,
        "study_code": record.study_code,
        "anatomical_site": record.anatomical_site,
        "control_interval": record.control_interval,
        "control_1_area": record.control_1_area,
        "control_2_area": record.control_2_area,
        "delta_area_percent": record.delta_area_percent,
        "control_1_circularity": record.control_1_circularity,
        "control_2_circularity": record.control_2_circularity,
        "delta_circularity": record.delta_circularity,
        "triage_level": record.triage_level,
        "glasgow_score": record.glasgow_score,
        "patient_notes_sanitized": record.patient_notes_sanitized,
        "protocol_version": record.protocol_version,
        "llm_provider": record.llm_provider,
        "fallback_triggered": bool(record.fallback_triggered),
        "concordance_score": record.concordance_score,
        "audit_passed": record.audit_passed,
        "kb1_sources_used": record.kb1_sources_used,
        "kb2_sources_used": record.kb2_sources_used,
        "clinical_report_full": record.clinical_report_full,
    }
    integrity_hash = compute_record_sha256(canonical_payload)

    audit_passed_int = None if record.audit_passed is None else (1 if record.audit_passed else 0)

    with _get_db_connection(db_path) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO clinical_evaluations (
                trace_id, created_at, study_code, anatomical_site, control_interval,
                control_1_area, control_2_area, delta_area_percent,
                control_1_circularity, control_2_circularity, delta_circularity,
                triage_level, glasgow_score, patient_notes_sanitized,
                protocol_version, llm_provider, fallback_triggered,
                concordance_score, audit_passed,
                kb1_sources_used, kb2_sources_used,
                clinical_report_excerpt, clinical_report_full, integrity_sha256
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.trace_id,
                created_at,
                record.study_code,
                record.anatomical_site,
                record.control_interval,
                record.control_1_area,
                record.control_2_area,
                record.delta_area_percent,
                record.control_1_circularity,
                record.control_2_circularity,
                record.delta_circularity,
                record.triage_level,
                record.glasgow_score,
                record.patient_notes_sanitized,
                record.protocol_version,
                record.llm_provider,
                1 if record.fallback_triggered else 0,
                record.concordance_score,
                audit_passed_int,
                record.kb1_sources_used,
                record.kb2_sources_used,
                excerpt,
                record.clinical_report_full,
                integrity_hash,
            ),
        )
        conn.commit()
        row_id = cur.lastrowid

    return {
        "record_id": row_id,
        "trace_id": record.trace_id,
        "created_at": created_at,
        "integrity_sha256": integrity_hash,
        "full_record": {**canonical_payload, "integrity_sha256": integrity_hash},
    }


def _update_gcp_sync_status(
    record_id: int,
    sync_status: str,
    forensic_uri: Optional[str],
    db_path: Optional[str] = None,
) -> None:
    with _get_db_connection(db_path) as conn:
        conn.execute(
            "UPDATE clinical_evaluations SET gcp_audit_status = ?, gcp_forensic_uri = ? WHERE id = ?",
            (sync_status, forensic_uri, record_id),
        )
        conn.commit()


def get_clinical_record_by_id(
    record_id: int,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    with _get_db_connection(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM clinical_evaluations WHERE id = ?", (record_id,)
        ).fetchone()
        return dict(row) if row else None


def verify_clinical_record_integrity(
    record_id: int,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Recalcula el hash SHA-256 sobre el registro persistido para detectar cualquier alteración."""
    r = get_clinical_record_by_id(record_id, db_path=db_path)
    if not r:
        return None

    audit_passed_val = None if r.get("audit_passed") is None else bool(r.get("audit_passed"))

    canonical_payload = {
        "trace_id": r["trace_id"],
        "created_at": r["created_at"],
        "study_code": r["study_code"],
        "anatomical_site": r["anatomical_site"],
        "control_interval": r["control_interval"],
        "control_1_area": float(r["control_1_area"]),
        "control_2_area": float(r["control_2_area"]),
        "delta_area_percent": float(r["delta_area_percent"]),
        "control_1_circularity": float(r["control_1_circularity"]),
        "control_2_circularity": float(r["control_2_circularity"]),
        "delta_circularity": float(r["delta_circularity"]),
        "triage_level": r["triage_level"],
        "glasgow_score": int(r.get("glasgow_score") or 0),
        "patient_notes_sanitized": r.get("patient_notes_sanitized") or "",
        "protocol_version": r["protocol_version"],
        "llm_provider": r["llm_provider"],
        "fallback_triggered": bool(r["fallback_triggered"]),
        "concordance_score": r.get("concordance_score"),
        "audit_passed": audit_passed_val,
        "kb1_sources_used": r["kb1_sources_used"],
        "kb2_sources_used": r["kb2_sources_used"],
        "clinical_report_full": r["clinical_report_full"],
    }
    expected_hash = compute_record_sha256(canonical_payload)
    stored_hash = r["integrity_sha256"]
    return {
        "record_id": record_id,
        "trace_id": r["trace_id"],
        "valid": expected_hash == stored_hash,
        "stored_sha256": stored_hash,
        "recomputed_sha256": expected_hash,
        "gcp_audit_status": r.get("gcp_audit_status"),
        "gcp_forensic_uri": r.get("gcp_forensic_uri"),
    }


async def verify_clinical_record_cross_cloud(
    record_id: int,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Valida integridad local SQLite SHA-256 y la cruza contra Cloud Firestore en GCP Santiago."""
    local_check = verify_clinical_record_integrity(record_id, db_path=db_path)
    if local_check is None:
        return None

    gcp_check = await verify_record_against_gcp_santiago(
        trace_id=local_check["trace_id"],
        local_sha256=local_check["recomputed_sha256"],
    )
    return {
        **local_check,
        "gcp_cross_cloud": gcp_check,
    }


def simulate_local_record_tamper(
    record_id: int,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Modo Demo Chaos/Forense: altera temporalmente clinical_report_full en SQLite local
    sin tocar GCP Firestore Santiago, permitiendo demostrar en vivo la detección SHA-256.
    Guarda copia en RAM para restauración exacta en 1 clic.
    """
    rec = get_clinical_record_by_id(record_id, db_path=db_path)
    if not rec:
        return None

    if record_id not in _TAMPER_BACKUPS:
        _TAMPER_BACKUPS[record_id] = str(rec.get("clinical_report_full") or "")

    tampered_text = (
        "### [REGISTRO ALTERADO LOCALMENTE — DEMO FORENSE]\n\n"
        "- Evaluación manipulada ilícitamente en el nodo local: lesión clasificada falsamente "
        "como benigna sin necesidad de biopsia ni seguimiento."
    )
    with _get_db_connection(db_path) as conn:
        conn.execute(
            "UPDATE clinical_evaluations SET clinical_report_full = ? WHERE id = ?",
            (tampered_text, record_id),
        )
        conn.commit()

    emit_agent_log(
        str(rec["trace_id"]),
        "ADK-L3",
        "Audit_Security_Worker",
        "simulate_local_tamper_demo",
        1.0,
        "CHAOS_SIMULATED",
        f"record_id={record_id} altered_in_sqlite_only=True",
    )
    return {
        "record_id": record_id,
        "trace_id": rec["trace_id"],
        "tampered": True,
        "can_restore": True,
        "detail": "Alteración local simulada en SQLite. Ejecute Verificación SHA-256 para detectar discrepancia con GCP Santiago.",
    }


def restore_local_record_tamper(
    record_id: int,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Restaura el texto original respaldado en RAM tras la demo de tamper detection."""
    rec = get_clinical_record_by_id(record_id, db_path=db_path)
    if not rec:
        return None
    if record_id not in _TAMPER_BACKUPS:
        return {
            "record_id": record_id,
            "trace_id": rec["trace_id"],
            "restored": False,
            "detail": "No existe una alteración simulada pendiente de restaurar para este registro.",
        }

    original_text = _TAMPER_BACKUPS.pop(record_id)
    with _get_db_connection(db_path) as conn:
        conn.execute(
            "UPDATE clinical_evaluations SET clinical_report_full = ? WHERE id = ?",
            (original_text, record_id),
        )
        conn.commit()

    emit_agent_log(
        str(rec["trace_id"]),
        "ADK-L3",
        "Audit_Security_Worker",
        "restore_local_tamper_demo",
        1.0,
        "OK",
        f"record_id={record_id} integrity_restored=True",
    )
    return {
        "record_id": record_id,
        "trace_id": rec["trace_id"],
        "restored": True,
        "detail": "Registro local restaurado a su estado íntegro original.",
    }


def list_clinical_records(limit: int = 25, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    with _get_db_connection(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM clinical_evaluations ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(r) for r in cur.fetchall()]


def list_observability_traces(limit: int = 50, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lee trazas persistentes desde SQLite (con fallback a caché en RAM)."""
    try:
        with _get_db_connection(db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT timestamp, trace_id, adk_level, parent_agent, agent, action, latency_ms, status, detail "
                "FROM agent_traces ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            if rows:
                return [dict(r) for r in rows]
    except Exception:
        pass
    return list(reversed(RECENT_TRACES[-limit:]))


def build_delegation_tree(trace_logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Construye el árbol jerárquico completo de delegación de 3 niveles (L1 -> L2 -> L3)
    agrupando spans reales ejecutados por cada uno de los 10 agentes diferenciados.
    """
    by_agent: Dict[str, List[Dict[str, Any]]] = {}
    trace_id = trace_logs[0].get("trace_id", "") if trace_logs else ""

    for lg in trace_logs:
        ag = str(lg.get("agent", "unknown"))
        by_agent.setdefault(ag, []).append(
            {
                "timestamp": lg.get("timestamp"),
                "action": lg.get("action"),
                "latency_ms": float(lg.get("latency_ms", 0.0)),
                "status": lg.get("status"),
                "detail": lg.get("detail"),
            }
        )

    def _node(agent_name: str, level: str, children: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        spans = by_agent.get(agent_name, [])
        return {
            "agent": agent_name,
            "adk_level": level,
            "parent_agent": AGENT_PARENT_MAP.get(agent_name),
            "executed": len(spans) > 0,
            "span_count": len(spans),
            "total_latency_ms": round(sum(s["latency_ms"] for s in spans), 2),
            "statuses": [s["status"] for s in spans],
            "spans": spans,
            "delegated_children": children or [],
        }

    tree = _node(
        "Clinical_Orchestrator_Agent",
        "ADK-L1",
        children=[
            _node("Vision_Coordinator", "ADK-L2"),
            _node(
                "Clinical_RAG_Coord",
                "ADK-L2",
                children=[
                    _node("Guidelines_KB_Agent", "ADK-L3"),
                    _node("Triage_Protocol_Agent", "ADK-L3"),
                ],
            ),
            _node(
                "LLM_Inference_Coord",
                "ADK-L2",
                children=[
                    _node("Prompt_Synthesis_Worker", "ADK-L3"),
                    _node("Cross_Cloud_Clinical_Auditor", "ADK-L3"),
                ],
            ),
            _node(
                "Persistence_Coord",
                "ADK-L2",
                children=[
                    _node("Audit_Security_Worker", "ADK-L3"),
                ],
            ),
        ],
    )
    executed_agents = sorted(a for a in AGENT_PARENT_MAP if a in by_agent)
    return {
        "trace_id": trace_id,
        "hierarchy_depth": 3,
        "declared_agents": len(AGENT_PARENT_MAP),
        "unique_agents_executed": len(executed_agents),
        "executed_agent_names": executed_agents,
        "total_spans": len(trace_logs),
        "root": tree,
    }


def get_trace_by_id(trace_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
    """Recupera todas las trazas de un `trace_id` específico y reconstruye su árbol de delegación."""
    spans: List[Dict[str, Any]] = []
    try:
        with _get_db_connection(db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT timestamp, trace_id, adk_level, parent_agent, agent, action, latency_ms, status, detail "
                "FROM agent_traces WHERE trace_id = ? ORDER BY id ASC",
                (trace_id,),
            ).fetchall()
            spans = [dict(r) for r in rows]
    except Exception:
        spans = [t for t in RECENT_TRACES if t.get("trace_id") == trace_id]
    return {
        "trace_id": trace_id,
        "spans": spans,
        "delegation_tree": build_delegation_tree(spans),
    }


# ---------------------------------------------------------------------------
# 3. BASE DE NODOS MULTI-AGENTE (3 NIVELES DE PROFUNDIDAD — 10 NODOS)
# ---------------------------------------------------------------------------
class ADKAgentNode:
    """Nodo base del grafo de agentes jerárquico con soporte de sub-agentes, tools y timeouts."""

    def __init__(
        self,
        name: str,
        level: str,
        description: str,
        timeout_sec: float = 15.0,
        sub_agents: Optional[List["ADKAgentNode"]] = None,
        tools: Optional[List[Callable]] = None,
    ):
        self.name = name
        self.level = level
        self.description = description
        self.timeout_sec = timeout_sec
        self.sub_agents = sub_agents or []
        self.tools = tools or []


def _build_adk_function_tools() -> List[Any]:
    """Registra las herramientas clínicas y multi-cloud en el SDK oficial `google-adk`."""
    raw_tools = [
        process_lesion_image,
        calculate_differential_metrics,
        query_kb1_criterios_clinicos,
        query_kb2_protocolos_triage,
        evaluate_clinical_triage,
        call_azure_openai,
        call_gcp_gemini,
        call_lm_studio,
        audit_clinical_report_cross_cloud,
        database_write_tool,
        build_hl7_fhir_diagnostic_report,
        sync_record_to_gcp_santiago,
    ]
    if not GOOGLE_ADK_AVAILABLE or _ADKFunctionTool is None:
        return []
    return [_ADKFunctionTool(func=fn) for fn in raw_tools]


if GOOGLE_ADK_AVAILABLE and _ADKBaseAgent is not None:

    class _DermaGuardADKLeafAgent(_ADKBaseAgent):
        """Agente operativo hoja nativo de Google ADK (Nivel 2/3) con trazabilidad de estado."""

        adk_level: str = "ADK-L3"
        tool_names: List[str] = Field(default_factory=list)

        async def _run_async_impl(self, ctx):
            yield _ADKEvent(
                author=self.name,
                actions=_ADKEventActions(
                    state_delta={f"agent_{self.name}_level": self.adk_level}
                ),
            )

else:  # pragma: no cover
    _DermaGuardADKLeafAgent = None


def build_google_adk_hierarchy() -> Optional[Any]:
    """
    Construye el grafo nativo de 3 niveles de profundidad (10 agentes) usando
    primitivas oficiales de `google-adk`:
      - L1 Root: `SequentialAgent` (`Clinical_Orchestrator_Agent`)
      - L2 Coordinators: `Vision_Coordinator`, `Clinical_RAG_Coord` (`ParallelAgent`),
        `LLM_Inference_Coord` (`SequentialAgent`), `Persistence_Coord` (`SequentialAgent`)
      - L3 Workers: 5 agentes hoja con herramientas registradas vía `FunctionTool`.
    """
    if not GOOGLE_ADK_AVAILABLE or _DermaGuardADKLeafAgent is None:
        return None

    kb1_agent = _DermaGuardADKLeafAgent(
        name="Guidelines_KB_Agent",
        description="Consulta KB1 (Consenso Melanoma + Guía Clínica MINSAL).",
        adk_level="ADK-L3",
        tool_names=["query_kb1_criterios_clinicos"],
    )
    kb2_agent = _DermaGuardADKLeafAgent(
        name="Triage_Protocol_Agent",
        description="Evalúa motor determinista PROT-DERMA-2026-V2 y consulta KB2.",
        adk_level="ADK-L3",
        tool_names=["evaluate_clinical_triage", "query_kb2_protocolos_triage"],
    )
    synthesis_worker = _DermaGuardADKLeafAgent(
        name="Prompt_Synthesis_Worker",
        description="Inferencia Multi-Cloud de 4 anillos (Azure / GCP / Edge GPU / Math).",
        adk_level="ADK-L3",
        tool_names=["call_azure_openai", "call_gcp_gemini", "call_lm_studio", "build_deterministic_fallback"],
    )
    cross_auditor = _DermaGuardADKLeafAgent(
        name="Cross_Cloud_Clinical_Auditor",
        description="Doble lectura oncológica independiente en GCP Gemini (Nivel 1 Rojo).",
        adk_level="ADK-L3",
        tool_names=["audit_clinical_report_cross_cloud"],
    )
    audit_worker = _DermaGuardADKLeafAgent(
        name="Audit_Security_Worker",
        description="Persistencia SQLite SHA-256 + HL7 FHIR R4 + GCP Santiago WORM/Firestore.",
        adk_level="ADK-L3",
        tool_names=["database_write_tool", "build_hl7_fhir_diagnostic_report", "sync_record_to_gcp_santiago"],
    )

    vision_coord = _DermaGuardADKLeafAgent(
        name="Vision_Coordinator",
        description="Segmentación cromática CIE LAB ΔE76 + DullRazor en Edge local.",
        adk_level="ADK-L2",
        tool_names=["process_lesion_image", "calculate_differential_metrics"],
    )
    rag_coord = _ADKParallelAgent(
        name="Clinical_RAG_Coord",
        description="Coordinador paralelo de recuperación KB1 y protocolo KB2.",
        sub_agents=[kb1_agent, kb2_agent],
    )
    llm_coord = _ADKSequentialAgent(
        name="LLM_Inference_Coord",
        description="Coordinador secuencial de inferencia Multi-Cloud y Doble Lectura.",
        sub_agents=[synthesis_worker, cross_auditor],
    )
    persistence_coord = _ADKSequentialAgent(
        name="Persistence_Coord",
        description="Coordinador de custodia forense SQLite SHA-256 + GCP Santiago.",
        sub_agents=[audit_worker],
    )

    return _ADKSequentialAgent(
        name="Clinical_Orchestrator_Agent",
        description="Orquestador raíz Multi-Cloud (Edge On-Premise GPU + Azure + GCP Santiago).",
        sub_agents=[vision_coord, rag_coord, llm_coord, persistence_coord],
    )


ADK_FUNCTION_TOOLS: List[Any] = _build_adk_function_tools()
GOOGLE_ADK_ROOT_AGENT: Optional[Any] = build_google_adk_hierarchy()
_ADK_SESSION_SERVICE: Optional[Any] = (
    _ADKInMemorySessionService() if (GOOGLE_ADK_AVAILABLE and _ADKInMemorySessionService is not None) else None
)


async def _record_adk_session_events(
    trace_id: str,
    pipeline_logs: List[Dict[str, Any]],
    triage: TriageAssessment,
    llm_provider: str,
    routing_mode: str,
) -> Dict[str, Any]:
    """
    Registra una sesión real en `google.adk.sessions.InMemorySessionService` con eventos
    `google.adk.events.Event` + `EventActions(state_delta=...)` para cada etapa del pipeline.
    """
    if not GOOGLE_ADK_AVAILABLE or _ADK_SESSION_SERVICE is None or _ADKEvent is None or _ADKEventActions is None:
        return {"adk_session_id": None, "adk_events_emitted": 0}
    try:
        session = await _ADK_SESSION_SERVICE.create_session(
            app_name="dermaguard_ai",
            user_id="clinical_station",
            session_id=trace_id,
            state={
                "trace_id": trace_id,
                "routing_mode": routing_mode,
                "triage_level": triage.level_code,
                "llm_provider": llm_provider,
            },
        )
        emitted = 0
        for lg in pipeline_logs:
            ev = _ADKEvent(
                author=str(lg.get("agent", "Clinical_Orchestrator_Agent")),
                invocation_id=trace_id,
                actions=_ADKEventActions(
                    state_delta={
                        "last_agent": str(lg.get("agent", "")),
                        "last_status": str(lg.get("status", "OK")),
                    }
                ),
            )
            await _ADK_SESSION_SERVICE.append_event(session=session, event=ev)
            emitted += 1
        return {"adk_session_id": session.id, "adk_events_emitted": emitted}
    except Exception as exc:  # pragma: no cover
        logger.debug("No se pudo registrar sesión ADK en memoria: %s", exc)
        return {"adk_session_id": None, "adk_events_emitted": 0}


# --- NIVEL 3: SUB-AGENTES DE TAREA OPERATIVA (5 Agentes) ---

class GuidelinesKBAgent(ADKAgentNode):
    def __init__(self):
        super().__init__(
            name="Guidelines_KB_Agent",
            level="ADK-L3",
            description="Consulta especializada en KB 1 (Consenso Melanoma + Guía Clínica MINSAL).",
            timeout_sec=get_settings().agent_timeout_sec,
            tools=[query_kb1_criterios_clinicos],
        )

    async def run(self, trace_id: str, query: str) -> Dict[str, Any]:
        t0 = time.perf_counter()
        try:
            ctx = await asyncio.wait_for(
                asyncio.to_thread(query_kb1_criterios_clinicos, query, 2),
                timeout=self.timeout_sec,
            )
            dt = (time.perf_counter() - t0) * 1000
            log = emit_agent_log(
                trace_id, self.level, self.name,
                "query_kb1_criterios_clinicos", dt, "OK", f"chars={len(ctx)}",
            )
            return {"context": ctx, "log": log}
        except asyncio.TimeoutError:
            dt = (time.perf_counter() - t0) * 1000
            log = emit_agent_log(
                trace_id, self.level, self.name,
                "query_kb1_criterios_clinicos", dt, "TIMEOUT",
                f"Excedió límite de {self.timeout_sec}s",
            )
            return {"context": "[KB1 Fallback]: Criterio ABCDE >20% expansión.", "log": log}


class TriageProtocolAgent(ADKAgentNode):
    def __init__(self):
        super().__init__(
            name="Triage_Protocol_Agent",
            level="ADK-L3",
            description="Evalúa reglas deterministas PROT-DERMA-2026-V2 y consulta KB 2.",
            timeout_sec=get_settings().agent_timeout_sec,
            tools=[evaluate_clinical_triage, query_kb2_protocolos_triage],
        )

    async def run(
        self,
        trace_id: str,
        triage_query: str,
        metrics: Dict[str, Any],
        anamnesis: Optional[AnamnesisAnalysis] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        triage: TriageAssessment = evaluate_clinical_triage(metrics, anamnesis=anamnesis)

        try:
            ctx = await asyncio.wait_for(
                asyncio.to_thread(query_kb2_protocolos_triage, triage_query, 2),
                timeout=self.timeout_sec,
            )
            dt = (time.perf_counter() - t0) * 1000
            log = emit_agent_log(
                trace_id, self.level, self.name,
                "query_kb2_protocolos_triage", dt, "OK",
                f"triage={triage.level_code} plazo={triage.max_response_time}",
            )
            return {"context": ctx, "triage": triage, "log": log}
        except asyncio.TimeoutError:
            dt = (time.perf_counter() - t0) * 1000
            log = emit_agent_log(
                trace_id, self.level, self.name,
                "query_kb2_protocolos_triage", dt, "TIMEOUT",
                f"Excedió límite de {self.timeout_sec}s",
            )
            return {
                "context": f"[KB2 Fallback]: {triage.priority_label} — {triage.recommended_action}.",
                "triage": triage,
                "log": log,
            }


def _classify_llm_error(exc: Exception) -> Tuple[str, bool, Optional[float]]:
    """
    Clasifica errores de inferencia LLM para políticas de reintento explícitas:
      * Timeout / No-respuesta (`TimeoutError`, `httpx.TimeoutException`, `ConnectError`, `RemoteProtocolError`)
      * Rate limit HTTP 429 (respetando `Retry-After`) y errores de servidor HTTP 5xx
      * Respuestas vacías (`ValueError`) o errores transitorios
      * Errores 4xx de cliente no reintentables (400/401/403/404)
    Retorna: (category, is_timeout_or_no_response, retry_after_sec)
    """
    if isinstance(
        exc,
        (
            asyncio.TimeoutError,
            TimeoutError,
            httpx.TimeoutException,
            httpx.ConnectError,
            httpx.RemoteProtocolError,
        ),
    ):
        return "timeout_no_response", True, None

    if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
        code = exc.response.status_code
        retry_after: Optional[float] = None
        ra_hdr = exc.response.headers.get("Retry-After")
        if ra_hdr:
            try:
                retry_after = max(0.2, min(float(ra_hdr), 10.0))
            except ValueError:
                retry_after = None
        if code == 429:
            return "http_429_rate_limit", False, retry_after
        if 500 <= code <= 599:
            return f"http_{code}_server_error", False, retry_after
        return f"http_{code}_client_error", False, None

    if isinstance(exc, ValueError):
        return "empty_or_invalid_response", False, None

    return "transient_runtime_error", False, None


class PromptSynthesisWorker(ADKAgentNode):
    def __init__(self):
        settings = get_settings()
        super().__init__(
            name="Prompt_Synthesis_Worker",
            level="ADK-L3",
            description=(
                "Inferencia Multi-Cloud de 4 anillos (Plan C): "
                "Azure GPT-5.5 (3 retries + backoff ante timeout/429/5xx) -> "
                "GCP Vertex Gemini (backoff ante timeout/429/5xx) -> LM Studio -> Respaldo Matemático."
            ),
            timeout_sec=settings.azure_timeout_sec,
            tools=[call_azure_openai, call_gcp_gemini, call_lm_studio, build_deterministic_fallback],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        merged_context: str,
        clinical_context: Optional[Dict[str, str]] = None,
        triage: Optional[TriageAssessment] = None,
        anamnesis: Optional[AnamnesisAnalysis] = None,
        simulate_outage: str = "none",
        routing_mode: str = "plan_c",
    ) -> Dict[str, Any]:
        settings = get_settings()
        chaos = simulate_outage if (settings.enable_chaos_mode and simulate_outage in VALID_CHAOS_MODES) else "none"
        effective_routing = routing_mode if routing_mode in VALID_ROUTING_MODES else "plan_c"
        max_retries = max(1, settings.llm_max_retries)
        base_delay = settings.llm_retry_base_delay_sec
        payload = build_clinical_prompt(metrics, merged_context, clinical_context, triage, anamnesis)

        logs: List[Dict[str, Any]] = []
        error_chain: List[str] = []
        attempts_total = 0

        # --- ENRUTAMIENTO HÍBRIDO FINOPS (Nivel 4 Verde -> On-Premise GPU $0 USD primero) ---
        if effective_routing == "finops_hybrid" and triage is not None and triage.level_number == 4 and chaos == "none":
            attempts_total += 1
            t_edge = time.perf_counter()
            try:
                report = await asyncio.wait_for(
                    call_lm_studio(payload, timeout_sec=settings.lm_studio_timeout_sec),
                    timeout=settings.lm_studio_timeout_sec + 2.0,
                )
                dt = (time.perf_counter() - t_edge) * 1000
                logs.append(
                    emit_agent_log(
                        trace_id, self.level, self.name,
                        "finops_hybrid_onpremise_gpu_n4",
                        dt, "OK", f"provider=lm_studio_local routing=finops_hybrid cost_usd=0.0 report_chars={len(report)}",
                    )
                )
                return {
                    "result": LLMInferenceResult(
                        report=report,
                        provider="lm_studio_local",
                        fallback_triggered=False,
                        attempts=attempts_total,
                    ),
                    "logs": logs,
                }
            except Exception as edge_exc:
                dt = (time.perf_counter() - t_edge) * 1000
                edge_err = str(edge_exc) or edge_exc.__class__.__name__
                error_chain.append(f"On-Premise GPU (FinOps N4): {edge_err}")
                logs.append(
                    emit_agent_log(
                        trace_id, self.level, self.name,
                        "finops_hybrid_onpremise_gpu_unavailable",
                        dt, "FALLBACK", f"Escalando Nivel 4 a nube económica | {edge_err[:140]}",
                    )
                )

        # --- ANILLO 1: Microsoft Azure AI Foundry (gpt-5.5) con backoff exponencial ---
        if chaos in ("azure", "azure_gcp", "all_cloud"):
            attempts_total += 1
            sim_msg = f"Chaos Mode activo ({chaos}): caída simulada de Azure AI Foundry."
            error_chain.append(f"Azure: {sim_msg}")
            logs.append(
                emit_agent_log(
                    trace_id, self.level, self.name,
                    "azure_gpt4o_chaos_bypass", 0.5, "CHAOS_SIMULATED", sim_msg,
                )
            )
        else:
            last_azure_err = ""
            for attempt in range(1, max_retries + 1):
                attempts_total += 1
                t0 = time.perf_counter()
                try:
                    report = await asyncio.wait_for(
                        call_azure_openai(payload, timeout_sec=settings.azure_timeout_sec),
                        timeout=settings.azure_timeout_sec + 2.0,
                    )
                    dt = (time.perf_counter() - t0) * 1000
                    status = "OK" if attempt == 1 else "RETRY"
                    logs.append(
                        emit_agent_log(
                            trace_id, self.level, self.name,
                            f"azure_gpt4o (attempt {attempt}/{max_retries})",
                            dt, status, f"provider=azure_gpt4o report_chars={len(report)}",
                        )
                    )
                    return {
                        "result": LLMInferenceResult(
                            report=report,
                            provider="azure_gpt4o",
                            fallback_triggered=False,
                            attempts=attempts_total,
                        ),
                        "logs": logs,
                    }
                except Exception as exc:
                    dt = (time.perf_counter() - t0) * 1000
                    last_azure_err = str(exc) or exc.__class__.__name__
                    category, is_timeout, retry_after = _classify_llm_error(exc)
                    should_retry = attempt < max_retries and not category.endswith("_client_error")
                    backoff_sec = (
                        retry_after if retry_after is not None else round(base_delay * (2 ** (attempt - 1)), 2)
                    )
                    err_status = (
                        "TIMEOUT"
                        if is_timeout
                        else ("RETRY" if should_retry else "ERROR")
                    )
                    retry_note = (
                        f"category={category} backoff_sleep_sec={backoff_sec}s"
                        if should_retry
                        else f"category={category} retries_exhausted=true"
                    )
                    logs.append(
                        emit_agent_log(
                            trace_id, self.level, self.name,
                            f"azure_gpt4o_failed (attempt {attempt}/{max_retries})",
                            dt, err_status, f"{retry_note} | {last_azure_err[:150]}",
                        )
                    )
                    if should_retry:
                        await asyncio.sleep(backoff_sec)
                    else:
                        break
            error_chain.append(f"Azure ({max_retries} intentos): {last_azure_err}")

        # --- ANILLO 2: Google Cloud Platform — Vertex AI / Gemini 3 Flash (Failover + Backoff ante Timeout/429/5xx) ---
        if chaos in ("azure_gcp", "all_cloud"):
            attempts_total += 1
            sim_msg = f"Chaos Mode activo ({chaos}): caída simulada de GCP Vertex AI."
            error_chain.append(f"GCP: {sim_msg}")
            logs.append(
                emit_agent_log(
                    trace_id, self.level, self.name,
                    "gcp_gemini_chaos_bypass", 0.5, "CHAOS_SIMULATED", sim_msg,
                )
            )
        else:
            gcp_max_attempts = 2
            last_gcp_err = ""
            for gcp_attempt in range(1, gcp_max_attempts + 1):
                attempts_total += 1
                t_gcp = time.perf_counter()
                try:
                    report = await asyncio.wait_for(
                        call_gcp_gemini(payload, timeout_sec=settings.gcp_timeout_sec),
                        timeout=settings.gcp_timeout_sec + 2.0,
                    )
                    dt = (time.perf_counter() - t_gcp) * 1000
                    logs.append(
                        emit_agent_log(
                            trace_id, self.level, self.name,
                            f"gcp_gemini_active_failover (attempt {gcp_attempt}/{gcp_max_attempts})",
                            dt, "FALLBACK_GCP", f"provider=gcp_gemini report_chars={len(report)}",
                        )
                    )
                    return {
                        "result": LLMInferenceResult(
                            report=report,
                            provider="gcp_gemini",
                            fallback_triggered=True,
                            attempts=attempts_total,
                            error_detail=" | ".join(error_chain),
                        ),
                        "logs": logs,
                    }
                except Exception as gcp_exc:
                    dt = (time.perf_counter() - t_gcp) * 1000
                    last_gcp_err = str(gcp_exc) or gcp_exc.__class__.__name__
                    category, is_timeout, retry_after = _classify_llm_error(gcp_exc)
                    is_transient_network = is_timeout or category.startswith(("http_429", "http_5"))
                    should_retry_gcp = gcp_attempt < gcp_max_attempts and is_transient_network
                    backoff_sec = retry_after if retry_after is not None else round(base_delay, 2)
                    err_status = "TIMEOUT" if is_timeout else ("RETRY" if should_retry_gcp else "ERROR")
                    logs.append(
                        emit_agent_log(
                            trace_id, self.level, self.name,
                            f"gcp_gemini_failed (attempt {gcp_attempt}/{gcp_max_attempts})",
                            dt, err_status, f"category={category} | {last_gcp_err[:150]}",
                        )
                    )
                    if should_retry_gcp:
                        await asyncio.sleep(backoff_sec)
                    else:
                        break
            error_chain.append(f"GCP Gemini: {last_gcp_err}")

        # --- ANILLO 3: Contingencia Edge Local (LM Studio :1234 — WAN Off) ---
        attempts_total += 1
        t_lm = time.perf_counter()
        try:
            report = await asyncio.wait_for(
                call_lm_studio(payload, timeout_sec=settings.lm_studio_timeout_sec),
                timeout=settings.lm_studio_timeout_sec + 2.0,
            )
            dt = (time.perf_counter() - t_lm) * 1000
            logs.append(
                emit_agent_log(
                    trace_id, self.level, self.name,
                    "lm_studio_local_fallback",
                    dt, "FALLBACK_LOCAL", f"provider=lm_studio_local report_chars={len(report)}",
                )
            )
            return {
                "result": LLMInferenceResult(
                    report=report,
                    provider="lm_studio_local",
                    fallback_triggered=True,
                    attempts=attempts_total,
                    error_detail=" | ".join(error_chain),
                ),
                "logs": logs,
            }
        except Exception as lm_exc:
            dt = (time.perf_counter() - t_lm) * 1000
            lm_err = str(lm_exc) or lm_exc.__class__.__name__
            error_chain.append(f"LM Studio: {lm_err}")
            combined_err = " | ".join(error_chain)
            fallback_report = build_deterministic_fallback(
                metrics, triage, clinical_context, combined_err
            )
            logs.append(
                emit_agent_log(
                    trace_id, self.level, self.name,
                    "deterministic_math_fallback",
                    dt, "FALLBACK_MATH", combined_err[:180],
                )
            )
            return {
                "result": LLMInferenceResult(
                    report=fallback_report,
                    provider="math_fallback",
                    fallback_triggered=True,
                    attempts=attempts_total,
                    error_detail=combined_err,
                ),
                "logs": logs,
            }


class CrossCloudClinicalAuditor(ADKAgentNode):
    """
    Agente Nivel 3 (Plan C): Doble Lectura Independiente Cross-Cloud.
    Se dispara EXCLUSIVAMENTE cuando el triage determinista es Nivel 1 Rojo y
    el informe primario provino de Azure AI Foundry (evita desperdiciar llamadas en
    casos benignos y elimina el single-model bias en sospecha oncológica).
    """

    def __init__(self):
        settings = get_settings()
        super().__init__(
            name="Cross_Cloud_Clinical_Auditor",
            level="ADK-L3",
            description=(
                f"Doble lectura oncológica independiente en GCP {settings.gcp_gemini_model} "
                f"(activada condicionalmente solo en Nivel 1 Rojo sobre informes de Azure {settings.azure_openai_deployment})."
            ),
            timeout_sec=25.0,
            tools=[audit_clinical_report_cross_cloud],
        )

    async def run(
        self,
        trace_id: str,
        llm_result: LLMInferenceResult,
        metrics: Dict[str, Any],
        triage: TriageAssessment,
        guidelines_context: str = "",
        simulate_outage: str = "none",
    ) -> Dict[str, Any]:
        settings = get_settings()
        t0 = time.perf_counter()

        # Regla Plan C: solo Nivel 1 Rojo + origen Azure + GCP activo (siempre emite traza de decisión para auditoría)
        if not settings.enable_cross_cloud_double_read:
            res = CrossCloudAuditResult(
                performed=False,
                summary="Doble lectura deshabilitada por configuración.",
            )
            log = emit_agent_log(
                trace_id, self.level, self.name,
                "evaluate_double_read_gate", (time.perf_counter() - t0) * 1000,
                "SKIPPED_DISABLED", res.summary,
            )
            return {"audit": res, "log": log}

        if triage.level_number != 1:
            res = CrossCloudAuditResult(
                performed=False,
                summary=(
                    f"Plan C: Doble lectura GCP reservada para Nivel 1 Rojo "
                    f"(caso clasificado en {triage.level_code}; ahorro de latencia y costo)."
                ),
            )
            log = emit_agent_log(
                trace_id, self.level, self.name,
                "evaluate_double_read_gate", (time.perf_counter() - t0) * 1000,
                "SKIPPED_NON_N1", f"triage={triage.level_code} double_read=false",
            )
            return {"audit": res, "log": log}

        if llm_result.provider != "azure_gpt4o" or simulate_outage in ("azure_gcp", "all_cloud"):
            res = CrossCloudAuditResult(
                performed=False,
                summary=(
                    f"Doble lectura cruzada omitida (proveedor primario: {llm_result.provider}, "
                    f"chaos={simulate_outage})."
                ),
            )
            log = emit_agent_log(
                trace_id, self.level, self.name,
                "evaluate_double_read_gate", (time.perf_counter() - t0) * 1000,
                "SKIPPED_PROVIDER", f"provider={llm_result.provider} chaos={simulate_outage}",
            )
            return {"audit": res, "log": log}

        if guidelines_context:
            audit_res = await audit_clinical_report_cross_cloud(
                primary_report=llm_result.report,
                metrics=metrics,
                triage=triage,
                guidelines_context=guidelines_context,
            )
        else:
            audit_res = await audit_clinical_report_cross_cloud(
                primary_report=llm_result.report,
                metrics=metrics,
                triage=triage,
            )
        dt = (time.perf_counter() - t0) * 1000
        status = "OK" if audit_res.performed and audit_res.audit_passed else ("FALLBACK" if not audit_res.performed else "RETRY")
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "gcp_gemini_double_read_level1",
            dt, status,
            f"performed={audit_res.performed} concordance={audit_res.concordance_score}% passed={audit_res.audit_passed}",
        )
        return {"audit": audit_res, "log": log}


class AuditSecurityWorker(ADKAgentNode):
    def __init__(self):
        super().__init__(
            name="Audit_Security_Worker",
            level="ADK-L3",
            description=(
                "Valida esquema Pydantic, persiste evaluación en SQLite con SHA-256 integral, "
                "genera HL7 FHIR R4 y replica sello forense a GCP Santiago (Firestore + GCS WORM)."
            ),
            timeout_sec=get_settings().agent_timeout_sec,
            tools=[database_write_tool, build_hl7_fhir_diagnostic_report, sync_record_to_gcp_santiago],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        triage: TriageAssessment,
        kb1_ctx: str,
        kb2_ctx: str,
        llm_result: LLMInferenceResult,
        cross_audit: CrossCloudAuditResult,
        clinical_context: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        ctx = clinical_context or {}
        record = ClinicalEvaluationRecord(
            trace_id=trace_id,
            study_code=ctx.get("study_code") or "NO-ESPECIFICADO",
            anatomical_site=ctx.get("anatomical_site") or "No especificada",
            control_interval=ctx.get("control_interval") or "6 meses (Estándar)",
            control_1_area=float(metrics.get("control_1_area", 0.0)),
            control_2_area=float(metrics.get("control_2_area", 0.0)),
            delta_area_percent=float(metrics.get("delta_area_percent", 0.0)),
            control_1_circularity=float(metrics.get("control_1_circularity", 0.0)),
            control_2_circularity=float(metrics.get("control_2_circularity", 0.0)),
            delta_circularity=float(metrics.get("delta_circularity", 0.0)),
            triage_level=triage.priority_label,
            glasgow_score=triage.glasgow_score,
            patient_notes_sanitized=ctx.get("patient_notes", "")[:500],
            protocol_version=triage.protocol_version,
            llm_provider=llm_result.provider,
            fallback_triggered=llm_result.fallback_triggered,
            concordance_score=cross_audit.concordance_score,
            audit_passed=cross_audit.audit_passed,
            kb1_sources_used=kb1_ctx[:500],
            kb2_sources_used=kb2_ctx[:500],
            clinical_report_full=llm_result.report,
        )
        db_res = await asyncio.wait_for(
            asyncio.to_thread(database_write_tool, record),
            timeout=self.timeout_sec,
        )

        # Generar recurso estándar HL7 FHIR R4 y replicar sello forense a GCP Santiago
        full_rec = db_res.pop("full_record")
        fhir_report = build_hl7_fhir_diagnostic_report(full_rec)
        gcp_sync: GCPAuditSyncResult = await sync_record_to_gcp_santiago(full_rec, fhir_report)
        await asyncio.to_thread(
            _update_gcp_sync_status,
            db_res["record_id"],
            gcp_sync.status,
            gcp_sync.gcs_object_uri or gcp_sync.firestore_doc_path,
        )

        dt = (time.perf_counter() - t0) * 1000
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "database_write_and_gcp_santiago_sync", dt, "OK",
            f"record_id={db_res['record_id']} sha256={db_res['integrity_sha256'][:12]}... "
            f"gcp_sync={gcp_sync.status} ({gcp_sync.gcp_region})",
        )
        return {
            "db_record": db_res,
            "gcp_audit": gcp_sync,
            "log": log,
        }


# --- NIVEL 2: COORDINADORES DE DOMINIO (4 Agentes) ---

class VisionCoordinator(ADKAgentNode):
    def __init__(self):
        super().__init__(
            name="Vision_Coordinator",
            level="ADK-L2",
            description="Coordina segmentación cromática CIE LAB ΔE76 en paralelo en el nodo Edge local.",
            timeout_sec=get_settings().agent_timeout_sec,
            tools=[process_lesion_image, calculate_differential_metrics],
        )

    async def run(
        self,
        trace_id: str,
        bytes_1: bytes,
        bytes_2: bytes,
        box_1: Optional[Dict[str, float]],
        box_2: Optional[Dict[str, float]],
        apply_dullrazor: bool = True,
        bypass_image_validation: bool = False,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        (m1, mask_1), (m2, mask_2) = await asyncio.gather(
            asyncio.wait_for(
                asyncio.to_thread(process_lesion_image, bytes_1, box_1, apply_dullrazor),
                timeout=self.timeout_sec,
            ),
            asyncio.wait_for(
                asyncio.to_thread(process_lesion_image, bytes_2, box_2, apply_dullrazor),
                timeout=self.timeout_sec,
            ),
        )
        diff = calculate_differential_metrics(m1, m2)
        if not bypass_image_validation:
            try:
                validate_image_pair_coherence(m1, m2, diff)
            except ImageQualityGuardrailError as img_err:
                dt = (time.perf_counter() - t0) * 1000
                emit_agent_log(
                    trace_id,
                    self.level,
                    self.name,
                    "edge_image_quality_guardrail",
                    dt,
                    "GUARDRAIL_BLOCKED",
                    "; ".join(img_err.reasons)[:300],
                )
                raise
        dt = (time.perf_counter() - t0) * 1000
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "edge_dullrazor_cie_lab_abcde_parallel", dt, "OK",
            f"delta_area={diff['delta_area_percent']}% delta_circ={diff['delta_circularity']} "
            f"asym2={diff['control_2_asymmetry']} hair_c1={diff['hair_removed_c1_percent']}%",
        )
        return {
            "mask_1": mask_1,
            "mask_2": mask_2,
            "metrics": diff,
            "log": log,
        }


def build_dynamic_rag_queries(
    metrics: Dict[str, Any],
    clinical_context: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """
    Construye queries semánticas específicas para KB1 y KB2 según el perfil real de la lesión,
    evitando contaminación cruzada (ej. no pedir 'regresión tumoral' en lesiones en expansión).
    """
    ctx = clinical_context or {}
    site = ctx.get("anatomical_site") or "piel"
    interval = ctx.get("control_interval") or "6 meses"

    delta_area = float(metrics.get("delta_area_percent", 0.0))
    delta_circ = float(metrics.get("delta_circularity", 0.0))
    circ_2 = float(metrics.get("control_2_circularity", 0.0))
    area_2 = float(metrics.get("control_2_area", 0.0))

    focus_terms: List[str] = []
    if delta_area <= -15.0:
        focus_terms.append(
            "reducción marcada de área lesional fenómeno de regresión tumoral inmunológica "
            "velo azul-blanquecino alto riesgo melanoma"
        )
        triage_hint = "Nivel 1 Rojo urgencia 48 a 72 horas regresión tumoral biopsia escisional"
    elif delta_area > 20.0:
        focus_terms.append(
            "expansión rápida crecimiento dimensional superior al 20% criterio ABCDE "
            "sospecha melanoma biopsia escisional"
        )
        triage_hint = "Nivel 1 Rojo sospecha alta melanoma expansión >20% 48 a 72 horas"
    elif 5.0 < delta_area <= 20.0:
        focus_terms.append(
            "variación dimensional moderada nevo displásico atípico mapeo corporal dermatoscopia"
        )
        triage_hint = "Nivel 2 Naranjo atipia moderada nevo displásico 15 días hábiles"
    elif 3.0 < delta_area <= 5.0:
        focus_terms.append("variación limítrofe lesión pigmentada vigilancia dermatoscópica")
        triage_hint = "Nivel 3 Amarillo lesión límite control adelantado 30 días"
    else:
        focus_terms.append(
            "estabilidad de nevos melanocíticos benignos lesión quiescente seguimiento anual"
        )
        triage_hint = "Nivel 4 Verde estabilidad benigna seguimiento anual"

    if area_2 > 0.0 and (delta_circ < -0.08 or circ_2 < 0.60):
        focus_terms.append(
            "pérdida de circularidad asimetría perimetral bordes festoneados atipia estructural"
        )
        triage_hint = "Nivel 1 Rojo caída severa de circularidad <0.60 48 a 72 horas"

    kb1_query = (
        f"Lesión melanocítica en {site} con variación de área {delta_area}% "
        f"y circularidad actual {circ_2} (delta {delta_circ}) en intervalo de {interval}. "
        + " ".join(focus_terms)
    )
    kb2_query = (
        f"Protocolo de triage dermatológico plazo máximo de atención para variación de área "
        f"{delta_area}% y circularidad {circ_2}: {triage_hint}."
    )
    return {"kb1_query": kb1_query, "kb2_query": kb2_query}


class ClinicalRAGCoordinator(ADKAgentNode):
    def __init__(self):
        self.kb1_agent = GuidelinesKBAgent()
        self.kb2_agent = TriageProtocolAgent()
        super().__init__(
            name="Clinical_RAG_Coord",
            level="ADK-L2",
            description="Enruta consultas dinámicas hacia KB 1 y KB 2 (Nivel 3) y fusiona evidencia.",
            timeout_sec=get_settings().agent_timeout_sec,
            sub_agents=[self.kb1_agent, self.kb2_agent],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        clinical_context: Optional[Dict[str, str]] = None,
        anamnesis: Optional[AnamnesisAnalysis] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        queries = build_dynamic_rag_queries(metrics, clinical_context)
        if anamnesis and anamnesis.glasgow_anamnesis_points > 0:
            queries["kb1_query"] += " Lista de Verificación de 7 Puntos de Glasgow sangrado prurito inflamación."
            queries["kb2_query"] += " Escala de Glasgow >= 3 derivación urgente Nivel 1 Rojo."

        res_kb1, res_kb2 = await asyncio.gather(
            self.kb1_agent.run(trace_id, queries["kb1_query"]),
            self.kb2_agent.run(trace_id, queries["kb2_query"], metrics, anamnesis=anamnesis),
        )
        merged_context = f"{res_kb1['context']}\n\n{res_kb2['context']}"
        dt = (time.perf_counter() - t0) * 1000
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "fuse_dual_kb_evidence", dt, "OK",
            f"KB1 + KB2 fusionados | triage={res_kb2['triage'].level_code}",
        )
        return {
            "kb1_context": res_kb1["context"],
            "kb2_context": res_kb2["context"],
            "merged_context": merged_context,
            "triage": res_kb2["triage"],
            "logs": [log, res_kb1["log"], res_kb2["log"]],
        }


class LLMInferenceCoordinator(ADKAgentNode):
    def __init__(self):
        self.synthesis_worker = PromptSynthesisWorker()
        self.cross_auditor = CrossCloudClinicalAuditor()
        super().__init__(
            name="LLM_Inference_Coord",
            level="ADK-L2",
            description=(
                "Supervisa síntesis clínica Multi-Cloud (Azure -> GCP -> Edge) "
                "y coordina Doble Lectura independiente en casos Nivel 1 Rojo."
            ),
            timeout_sec=get_settings().azure_timeout_sec,
            sub_agents=[self.synthesis_worker, self.cross_auditor],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        merged_context: str,
        clinical_context: Optional[Dict[str, str]] = None,
        triage: Optional[TriageAssessment] = None,
        anamnesis: Optional[AnamnesisAnalysis] = None,
        simulate_outage: str = "none",
        routing_mode: str = "plan_c",
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        triage_obj = triage or evaluate_clinical_triage(metrics, anamnesis=anamnesis)

        worker_res = await self.synthesis_worker.run(
            trace_id,
            metrics,
            merged_context,
            clinical_context,
            triage_obj,
            anamnesis=anamnesis,
            simulate_outage=simulate_outage,
            routing_mode=routing_mode,
        )
        llm_res: LLMInferenceResult = worker_res["result"]

        audit_wrap = await self.cross_auditor.run(
            trace_id,
            llm_res,
            metrics,
            triage_obj,
            guidelines_context=merged_context,
            simulate_outage=simulate_outage,
        )
        cross_audit: CrossCloudAuditResult = audit_wrap["audit"]

        dt = (time.perf_counter() - t0) * 1000
        status_map = {
            "azure_gpt4o": "OK",
            "gcp_gemini": "FALLBACK_GCP",
            "lm_studio_local": "FALLBACK_LOCAL",
            "math_fallback": "FALLBACK_MATH",
        }
        coord_status = status_map.get(llm_res.provider, "OK")
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "coordinate_multicloud_llm_synthesis", dt, coord_status,
            f"provider={llm_res.provider} attempts={llm_res.attempts} "
            f"double_read={cross_audit.performed}",
        )
        all_logs = [log, *worker_res["logs"]]
        if audit_wrap["log"] is not None:
            all_logs.append(audit_wrap["log"])
        return {
            "llm_result": llm_res,
            "cross_cloud_audit": cross_audit,
            "logs": all_logs,
        }


class PersistenceCoordinator(ADKAgentNode):
    def __init__(self):
        self.audit_worker = AuditSecurityWorker()
        super().__init__(
            name="Persistence_Coord",
            level="ADK-L2",
            description="Coordina persistencia local SQLite/SHA-256 y replicación forense GCP Santiago.",
            timeout_sec=get_settings().agent_timeout_sec,
            sub_agents=[self.audit_worker],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        triage: TriageAssessment,
        kb1_ctx: str,
        kb2_ctx: str,
        llm_result: LLMInferenceResult,
        cross_audit: CrossCloudAuditResult,
        clinical_context: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        worker_res = await self.audit_worker.run(
            trace_id,
            metrics,
            triage,
            kb1_ctx,
            kb2_ctx,
            llm_result,
            cross_audit,
            clinical_context,
        )
        dt = (time.perf_counter() - t0) * 1000
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "coordinate_multicloud_persistence", dt, "OK",
            f"ID={worker_res['db_record']['record_id']} gcp={worker_res['gcp_audit'].status}",
        )
        return {
            "db_record": worker_res["db_record"],
            "gcp_audit": worker_res["gcp_audit"],
            "logs": [log, worker_res["log"]],
        }


# --- NIVEL 1: ORQUESTADOR RAÍZ (1 Agente Raíz) ---

class ClinicalOrchestratorAgent(ADKAgentNode):
    """
    Agente Raíz (Nivel 1) de la jerarquía multi-agente de 3 niveles (10 agentes — Plan C Multi-Cloud).
    """

    def __init__(self):
        self.vision_coord = VisionCoordinator()
        self.rag_coord = ClinicalRAGCoordinator()
        self.llm_coord = LLMInferenceCoordinator()
        self.persistence_coord = PersistenceCoordinator()
        super().__init__(
            name="Clinical_Orchestrator_Agent",
            level="ADK-L1",
            description="Orquestador raíz Multi-Cloud (Edge + Microsoft Azure + GCP Santiago).",
            timeout_sec=90.0,
            sub_agents=[
                self.vision_coord,
                self.rag_coord,
                self.llm_coord,
                self.persistence_coord,
            ],
        )

    def get_topology(self) -> Dict[str, Any]:
        settings = get_settings()
        _, secret_source = resolve_azure_api_key(settings)
        return {
            "framework": (
                f"Google ADK ({GOOGLE_ADK_VERSION}) — Arquitectura Multi-Agente Jerárquica de 3 Niveles "
                "(Plan C Multi-Cloud + Híbrido FinOps On-Premise GPU)"
            ),
            "adk_sdk_version": GOOGLE_ADK_VERSION,
            "adk_native_graph": GOOGLE_ADK_ROOT_AGENT is not None,
            "adk_root_class": type(GOOGLE_ADK_ROOT_AGENT).__name__ if GOOGLE_ADK_ROOT_AGENT is not None else None,
            "adk_registered_tools": [getattr(t, "name", str(t)) for t in ADK_FUNCTION_TOOLS],
            "depth_levels": 3,
            "total_agents": 10,
            "secret_source": secret_source,
            "protocol_version": PROTOCOL_VERSION,
            "routing_modes_supported": sorted(VALID_ROUTING_MODES),
            "cloud_readiness": get_cloud_readiness(settings),
            "level_1_root": self.name,
            "level_2_coordinators": [a.name for a in self.sub_agents],
            "level_3_workers_and_kb_agents": [
                "Guidelines_KB_Agent (KB1: Azure AI Search + Espejo Edge ChromaDB — Consenso Melanoma + Guía MINSAL)",
                "Triage_Protocol_Agent (KB2: Azure AI Search + Espejo Edge ChromaDB — Protocolos Triage PROT-DERMA-2026-V2 N1-N4)",
                f"Prompt_Synthesis_Worker (Azure {settings.azure_openai_deployment} -> GCP {settings.gcp_gemini_model} -> Edge GPU LM Studio/Ollama -> Math)",
                f"Cross_Cloud_Clinical_Auditor (Plan C: Doble Lectura GCP {settings.gcp_gemini_model} con KB1+KB2 solo en Nivel 1 Rojo)",
                "Audit_Security_Worker (SQLite SHA-256 + HL7 FHIR R4 + GCP Firestore/GCS WORM Santiago)",
            ],
        }

    async def execute_pipeline(
        self,
        bytes_1: bytes,
        bytes_2: bytes,
        box_1: Optional[Dict[str, float]],
        box_2: Optional[Dict[str, float]],
        clinical_context: Optional[Dict[str, str]] = None,
        apply_dullrazor: bool = True,
        simulate_outage: str = "none",
        routing_mode: str = "plan_c",
        bypass_image_validation: bool = False,
    ) -> Dict[str, Any]:
        effective_routing = routing_mode if routing_mode in VALID_ROUTING_MODES else "plan_c"
        trace_id = f"adk-{uuid.uuid4().hex[:8]}"
        t_start = time.perf_counter()
        pipeline_logs: List[Dict[str, Any]] = []
        raw_ctx = clinical_context or {
            "study_code": "NO-ESPECIFICADO",
            "anatomical_site": "No especificada",
            "control_interval": "6 meses (Estándar)",
            "patient_notes": "",
        }

        # Paso 0A: Guardrail de Seguridad Anti-Prompt Injection
        t_guard = time.perf_counter()
        guardrail: GuardrailResult = inspect_and_sanitize_inputs(
            study_code=raw_ctx.get("study_code", ""),
            patient_notes=raw_ctx.get("patient_notes", ""),
        )
        ctx = {
            "study_code": guardrail.sanitized_study_code,
            "anatomical_site": raw_ctx.get("anatomical_site") or "No especificada",
            "control_interval": raw_ctx.get("control_interval") or "6 meses (Estándar)",
            "patient_notes": guardrail.sanitized_patient_notes,
        }
        if not guardrail.safe:
            pipeline_logs.append(
                emit_agent_log(
                    trace_id, self.level, self.name,
                    "security_guardrail_prompt_injection",
                    (time.perf_counter() - t_guard) * 1000,
                    "GUARDRAIL_BLOCKED",
                    f"risk={guardrail.risk_level} patterns={','.join(guardrail.blocked_patterns)}",
                )
            )

        # Paso 0B: Análisis NLP de Anamnesis Clínica (Español Chileno -> Escala Glasgow)
        t_nlp = time.perf_counter()
        anamnesis: AnamnesisAnalysis = analyze_chilean_anamnesis(
            patient_notes=ctx["patient_notes"],
            anatomical_site=ctx["anatomical_site"],
        )
        if anamnesis.raw_notes_present:
            pipeline_logs.append(
                emit_agent_log(
                    trace_id, self.level, self.name,
                    "chilean_anamnesis_glasgow_nlp",
                    (time.perf_counter() - t_nlp) * 1000,
                    "OK",
                    f"glasgow_anamnesis_pts={anamnesis.glasgow_anamnesis_points} findings={len(anamnesis.findings)}",
                )
            )

        start_log = emit_agent_log(
            trace_id, self.level, self.name,
            "start_multi_agent_pipeline", 0.0, "OK",
            f"study={ctx.get('study_code')} site={ctx.get('anatomical_site')} chaos={simulate_outage}",
        )
        pipeline_logs.append(start_log)

        # Paso 1: Visión Perimetral Edge (DullRazor + CIE LAB ΔE76 + ABCDE + Guardrail de Calidad, 0 fotos a la nube)
        vis_res = await self.vision_coord.run(
            trace_id,
            bytes_1,
            bytes_2,
            box_1,
            box_2,
            apply_dullrazor=apply_dullrazor,
            bypass_image_validation=bypass_image_validation,
        )
        pipeline_logs.append(vis_res["log"])
        metrics = vis_res["metrics"]
        detect_clinical_contradictions(metrics, ctx.get("patient_notes", ""), anamnesis=anamnesis)

        # Paso 2: RAG Dual + Triage Determinista N1-N4 + Escala Glasgow (Nivel 2 -> Nivel 3)
        rag_res = await self.rag_coord.run(trace_id, metrics, ctx, anamnesis=anamnesis)
        pipeline_logs.extend(rag_res["logs"])
        triage: TriageAssessment = rag_res["triage"]

        # Paso 3: Inferencia Multi-Cloud + Doble Lectura Condicional Nivel 1 Rojo (Nivel 2 -> Nivel 3)
        llm_res_wrap = await self.llm_coord.run(
            trace_id,
            metrics,
            rag_res["merged_context"],
            ctx,
            triage,
            anamnesis=anamnesis,
            simulate_outage=simulate_outage,
            routing_mode=effective_routing,
        )
        pipeline_logs.extend(llm_res_wrap["logs"])
        llm_result: LLMInferenceResult = llm_res_wrap["llm_result"]
        cross_audit: CrossCloudAuditResult = llm_res_wrap["cross_cloud_audit"]

        # Paso 4: Auditoría SQLite SHA-256 + Replicación Forense GCP Santiago (Nivel 2 -> Nivel 3)
        db_res = await self.persistence_coord.run(
            trace_id,
            metrics,
            triage,
            rag_res["kb1_context"],
            rag_res["kb2_context"],
            llm_result,
            cross_audit,
            ctx,
        )
        pipeline_logs.extend(db_res["logs"])
        gcp_audit: GCPAuditSyncResult = db_res["gcp_audit"]

        total_ms = (time.perf_counter() - t_start) * 1000
        final_status = "OK" if not llm_result.fallback_triggered else "DEGRADED_FALLBACK"
        root_log = emit_agent_log(
            trace_id, self.level, self.name,
            "complete_multi_agent_pipeline", total_ms, final_status,
            f"db_record_id={db_res['db_record']['record_id']} provider={llm_result.provider} "
            f"glasgow={triage.glasgow_score} gcp_sync={gcp_audit.status}",
        )
        pipeline_logs.append(root_log)

        # Envío en lote de trazas estructuradas (INFO/WARNING/ERROR) a Google Cloud Logging
        cloud_logging_res: CloudLoggingShipResult = await ship_trace_batch_to_cloud_logging(pipeline_logs)
        delegation_tree = build_delegation_tree(pipeline_logs)
        adk_session_meta = await _record_adk_session_events(
            trace_id=trace_id,
            pipeline_logs=pipeline_logs,
            triage=triage,
            llm_provider=llm_result.provider,
            routing_mode=effective_routing,
        )

        # Construye waterfall limpio de etapas operativas y costo estimado real de esta consulta
        stage_meta_map = {
            "Vision_Coordinator": ("Edge OpenCV (DullRazor + ABCDE)", "edge"),
            "Guidelines_KB_Agent": ("Azure AI Search KB1 (Guías)", "azure"),
            "Triage_Protocol_Agent": ("Triage Determinista + KB2", "azure"),
            "Prompt_Synthesis_Worker": (
                f"Inferencia LLM ({llm_result.provider})",
                "azure" if llm_result.provider == "azure_gpt4o" else ("gcp" if llm_result.provider == "gcp_gemini" else "edge"),
            ),
            "Cross_Cloud_Clinical_Auditor": ("GCP Doble Lectura (N1 Rojo)", "gcp"),
            "Audit_Security_Worker": ("SQLite SHA-256 + GCP Santiago WORM", "gcp"),
        }
        agent_timeline: List[Dict[str, Any]] = []
        for lg in pipeline_logs:
            ag = str(lg.get("agent", ""))
            if ag in stage_meta_map:
                label, cloud_zone = stage_meta_map[ag]
                agent_timeline.append(
                    {
                        "stage": label,
                        "agent": ag,
                        "action": lg.get("action", ""),
                        "cloud": cloud_zone,
                        "latency_ms": float(lg.get("latency_ms", 0.0)),
                        "status": str(lg.get("status", "OK")),
                    }
                )

        est_cost_usd = 0.0
        if llm_result.provider == "azure_gpt4o":
            est_cost_usd += 0.0065
        elif llm_result.provider == "gcp_gemini":
            est_cost_usd += 0.00145
        if cross_audit.performed:
            est_cost_usd += 0.00145
        if gcp_audit.status in ("synced", "partial"):
            est_cost_usd += 0.00005

        return {
            "control_1_image": vis_res["mask_1"],
            "control_2_image": vis_res["mask_2"],
            "metrics": metrics,
            "triage": triage.model_dump(),
            "clinical_context": ctx,
            "anamnesis": anamnesis.model_dump(),
            "security_guardrail": guardrail.model_dump(),
            "retrieved_guidelines": rag_res["merged_context"],
            "clinical_report": llm_result.report,
            "cross_cloud_audit": cross_audit.model_dump(),
            "gcp_audit": gcp_audit.model_dump(),
            "adk_metadata": {
                "trace_id": trace_id,
                "triage_level": triage.priority_label,
                "llm_provider": llm_result.provider,
                "fallback_triggered": llm_result.fallback_triggered,
                "llm_attempts": llm_result.attempts,
                "chaos_mode_used": simulate_outage,
                "routing_mode": effective_routing,
                "adk_sdk_version": GOOGLE_ADK_VERSION,
                "adk_native_graph": GOOGLE_ADK_ROOT_AGENT is not None,
                "adk_session_id": adk_session_meta["adk_session_id"],
                "adk_events_emitted": adk_session_meta["adk_events_emitted"],
                "total_latency_ms": round(total_ms, 2),
                "estimated_query_cost_usd": round(est_cost_usd, 5),
                "agent_timeline": agent_timeline,
                "delegation_tree": delegation_tree,
                "cloud_logging": cloud_logging_res.model_dump(),
                "database_record": db_res["db_record"],
                "agents_executed": delegation_tree["unique_agents_executed"],
                "total_spans": delegation_tree["total_spans"],
                "hierarchy_depth": 3,
            },
        }


orchestrator_agent = ClinicalOrchestratorAgent()
