"""
Arquitectura Multi-Agente Jerárquica de 3 Niveles (Patrón ADK en Python asyncio) — DermaGuard AI
================================================================================================
Jerarquía de 9 nodos especializados:
- Nivel 1 (Orquestador Raíz):
  * Clinical_Orchestrator_Agent
- Nivel 2 (Coordinadores de Dominio):
  * Vision_Coordinator (procesamiento paralelo Control 1 + Control 2)
  * Clinical_RAG_Coord (consultas dinámicas sin contaminación semántica)
  * LLM_Inference_Coord (supervisión de reintentos y contingencia)
  * Persistence_Coord (auditoría e integridad criptográfica)
- Nivel 3 (Sub-Agentes Operativos y Tools):
  * Guidelines_KB_Agent (Tool: KB 1 Criterios Clínicos)
  * Triage_Protocol_Agent (Tool: KB 2 Protocolos de Triage + Motor PROT-DERMA-2026-V2)
  * Prompt_Synthesis_Worker (Tool: Azure GPT-4o con 3 retries + backoff -> LM Studio -> Respaldo Matemático)
  * Audit_Security_Worker (Tool: API Segura de Base de Datos Propia SQLite/Pydantic + SHA-256 integral)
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
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from config import get_settings, resolve_azure_api_key
from llm_client import (
    LLMInferenceResult,
    build_clinical_prompt,
    build_deterministic_fallback,
    call_azure_openai,
    call_lm_studio,
)
from rag import query_kb1_criterios_clinicos, query_kb2_protocolos_triage
from triage import PROTOCOL_VERSION, TriageAssessment, evaluate_clinical_triage
from vision import calculate_differential_metrics, process_lesion_image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "dermaguard_clinical.db")
LOG_PATH = os.path.join(BASE_DIR, "dermaguard_observability.log")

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
                protocol_version TEXT NOT NULL DEFAULT 'PROT-DERMA-2026-V2',
                llm_provider TEXT NOT NULL DEFAULT 'azure_gpt4o',
                fallback_triggered INTEGER NOT NULL DEFAULT 0,
                kb1_sources_used TEXT NOT NULL,
                kb2_sources_used TEXT NOT NULL,
                clinical_report_excerpt TEXT NOT NULL,
                clinical_report_full TEXT NOT NULL DEFAULT '',
                integrity_sha256 TEXT NOT NULL
            )
            """
        )

        # Migración no destructiva para bases SQLite preexistentes
        existing_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(clinical_evaluations)").fetchall()
        }
        migrations = [
            ("study_code", "TEXT NOT NULL DEFAULT 'NO-ESPECIFICADO'"),
            ("anatomical_site", "TEXT NOT NULL DEFAULT 'No especificada'"),
            ("control_interval", "TEXT NOT NULL DEFAULT '6 meses (Estándar)'"),
            ("protocol_version", "TEXT NOT NULL DEFAULT 'PROT-DERMA-2026-V2'"),
            ("llm_provider", "TEXT NOT NULL DEFAULT 'azure_gpt4o'"),
            ("fallback_triggered", "INTEGER NOT NULL DEFAULT 0"),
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
                agent TEXT NOT NULL,
                action TEXT NOT NULL,
                latency_ms REAL NOT NULL,
                status TEXT NOT NULL,
                detail TEXT NOT NULL
            )
            """
        )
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
) -> Dict[str, Any]:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "trace_id": trace_id,
        "adk_level": level,
        "agent": agent_name,
        "action": action,
        "latency_ms": round(latency_ms, 2),
        "status": status,
        "detail": detail,
    }
    msg = (
        f"[trace={trace_id}] [{level}] {agent_name} -> {action} | "
        f"{entry['latency_ms']}ms | status={status} {detail}"
    )
    if status in ("ERROR", "TIMEOUT"):
        logger.error(msg)
    elif status in ("RETRY", "FALLBACK", "FALLBACK_LOCAL", "FALLBACK_MATH"):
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
                    timestamp, trace_id, adk_level, agent, action, latency_ms, status, detail
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["timestamp"],
                    entry["trace_id"],
                    entry["adk_level"],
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
    protocol_version: str = Field(default=PROTOCOL_VERSION)
    llm_provider: str = Field(default="azure_gpt4o")
    fallback_triggered: bool = False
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
        "protocol_version": record.protocol_version,
        "llm_provider": record.llm_provider,
        "fallback_triggered": bool(record.fallback_triggered),
        "kb1_sources_used": record.kb1_sources_used,
        "kb2_sources_used": record.kb2_sources_used,
        "clinical_report_full": record.clinical_report_full,
    }
    integrity_hash = compute_record_sha256(canonical_payload)

    with _get_db_connection(db_path) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO clinical_evaluations (
                trace_id, created_at, study_code, anatomical_site, control_interval,
                control_1_area, control_2_area, delta_area_percent,
                control_1_circularity, control_2_circularity, delta_circularity,
                triage_level, protocol_version, llm_provider, fallback_triggered,
                kb1_sources_used, kb2_sources_used,
                clinical_report_excerpt, clinical_report_full, integrity_sha256
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                record.protocol_version,
                record.llm_provider,
                1 if record.fallback_triggered else 0,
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
    }


def verify_clinical_record_integrity(
    record_id: int,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Recalcula el hash SHA-256 sobre el registro persistido para detectar cualquier alteración."""
    with _get_db_connection(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM clinical_evaluations WHERE id = ?", (record_id,)
        ).fetchone()
        if not row:
            return None
        r = dict(row)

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
        "protocol_version": r["protocol_version"],
        "llm_provider": r["llm_provider"],
        "fallback_triggered": bool(r["fallback_triggered"]),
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
                "SELECT timestamp, trace_id, adk_level, agent, action, latency_ms, status, detail "
                "FROM agent_traces ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            if rows:
                return [dict(r) for r in rows]
    except Exception:
        pass
    return list(reversed(RECENT_TRACES[-limit:]))


# ---------------------------------------------------------------------------
# 3. BASE DE NODOS MULTI-AGENTE (3 NIVELES DE PROFUNDIDAD)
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


# --- NIVEL 3: SUB-AGENTES DE TAREA OPERATIVA (4 Agentes) ---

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
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        triage: TriageAssessment = evaluate_clinical_triage(metrics)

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


class PromptSynthesisWorker(ADKAgentNode):
    def __init__(self):
        settings = get_settings()
        super().__init__(
            name="Prompt_Synthesis_Worker",
            level="ADK-L3",
            description=(
                "Ensambla contexto RAG dual y ejecuta inferencia resiliente: "
                "Azure GPT-4o (3 retries + backoff) -> LM Studio local -> Respaldo Matemático."
            ),
            timeout_sec=settings.azure_timeout_sec,
            tools=[call_azure_openai, call_lm_studio, build_deterministic_fallback],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        merged_context: str,
        clinical_context: Optional[Dict[str, str]] = None,
        triage: Optional[TriageAssessment] = None,
    ) -> Dict[str, Any]:
        settings = get_settings()
        max_retries = max(1, settings.llm_max_retries)
        base_delay = settings.llm_retry_base_delay_sec
        payload = build_clinical_prompt(metrics, merged_context, clinical_context, triage)

        logs: List[Dict[str, Any]] = []
        last_azure_err = ""

        # --- ANILLO 1: Azure OpenAI GPT-4o con reintentos reales y backoff exponencial ---
        for attempt in range(1, max_retries + 1):
            t0 = time.perf_counter()
            try:
                report = await asyncio.wait_for(
                    call_azure_openai(payload, timeout_sec=settings.azure_timeout_sec),
                    timeout=settings.azure_timeout_sec + 2.0,
                )
                dt = (time.perf_counter() - t0) * 1000
                status = "OK" if attempt == 1 else "RETRY"
                log = emit_agent_log(
                    trace_id, self.level, self.name,
                    f"azure_gpt4o (attempt {attempt}/{max_retries})",
                    dt, status, f"provider=azure_gpt4o report_chars={len(report)}",
                )
                logs.append(log)
                return {
                    "result": LLMInferenceResult(
                        report=report,
                        provider="azure_gpt4o",
                        fallback_triggered=False,
                        attempts=attempt,
                    ),
                    "logs": logs,
                }
            except Exception as exc:
                dt = (time.perf_counter() - t0) * 1000
                last_azure_err = str(exc) or exc.__class__.__name__
                is_timeout = isinstance(exc, (asyncio.TimeoutError, TimeoutError))
                err_status = "TIMEOUT" if is_timeout else ("RETRY" if attempt < max_retries else "ERROR")
                logs.append(
                    emit_agent_log(
                        trace_id, self.level, self.name,
                        f"azure_gpt4o_failed (attempt {attempt}/{max_retries})",
                        dt, err_status, last_azure_err[:180],
                    )
                )
                if attempt < max_retries:
                    await asyncio.sleep(base_delay * (2 ** (attempt - 1)))

        # --- ANILLO 2: Contingencia Local (LM Studio :1234) ---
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
                    attempts=max_retries + 1,
                    error_detail=f"Azure falló tras {max_retries} intentos: {last_azure_err}",
                ),
                "logs": logs,
            }
        except Exception as lm_exc:
            dt = (time.perf_counter() - t_lm) * 1000
            lm_err = str(lm_exc) or lm_exc.__class__.__name__
            combined_err = f"Azure: {last_azure_err} | LM Studio: {lm_err}"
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
                    attempts=max_retries + 1,
                    error_detail=combined_err,
                ),
                "logs": logs,
            }


class AuditSecurityWorker(ADKAgentNode):
    def __init__(self):
        super().__init__(
            name="Audit_Security_Worker",
            level="ADK-L3",
            description="Valida esquema Pydantic y persiste evaluación en SQLite con firma SHA-256 integral.",
            timeout_sec=get_settings().agent_timeout_sec,
            tools=[database_write_tool],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        triage: TriageAssessment,
        kb1_ctx: str,
        kb2_ctx: str,
        llm_result: LLMInferenceResult,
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
            protocol_version=triage.protocol_version,
            llm_provider=llm_result.provider,
            fallback_triggered=llm_result.fallback_triggered,
            kb1_sources_used=kb1_ctx[:500],
            kb2_sources_used=kb2_ctx[:500],
            clinical_report_full=llm_result.report,
        )
        db_res = await asyncio.wait_for(
            asyncio.to_thread(database_write_tool, record),
            timeout=self.timeout_sec,
        )
        dt = (time.perf_counter() - t0) * 1000
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "database_write_tool (SQLite/Pydantic/SHA-256)", dt, "OK",
            f"record_id={db_res['record_id']} provider={llm_result.provider} "
            f"sha256={db_res['integrity_sha256'][:12]}...",
        )
        return {"db_record": db_res, "log": log}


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
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        (m1, mask_1), (m2, mask_2) = await asyncio.gather(
            asyncio.wait_for(
                asyncio.to_thread(process_lesion_image, bytes_1, box_1),
                timeout=self.timeout_sec,
            ),
            asyncio.wait_for(
                asyncio.to_thread(process_lesion_image, bytes_2, box_2),
                timeout=self.timeout_sec,
            ),
        )
        diff = calculate_differential_metrics(m1, m2)
        dt = (time.perf_counter() - t0) * 1000
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "edge_cie_lab_morphometry_parallel", dt, "OK",
            f"delta_area={diff['delta_area_percent']}% delta_circ={diff['delta_circularity']} "
            f"scale_warning={diff['scale_warning']}",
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
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        queries = build_dynamic_rag_queries(metrics, clinical_context)

        res_kb1, res_kb2 = await asyncio.gather(
            self.kb1_agent.run(trace_id, queries["kb1_query"]),
            self.kb2_agent.run(trace_id, queries["kb2_query"], metrics),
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
        super().__init__(
            name="LLM_Inference_Coord",
            level="ADK-L2",
            description="Supervisa al worker de síntesis clínica y controla resiliencia activa-pasiva.",
            timeout_sec=get_settings().azure_timeout_sec,
            sub_agents=[self.synthesis_worker],
        )

    async def run(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        merged_context: str,
        clinical_context: Optional[Dict[str, str]] = None,
        triage: Optional[TriageAssessment] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        worker_res = await self.synthesis_worker.run(
            trace_id, metrics, merged_context, clinical_context, triage
        )
        llm_res: LLMInferenceResult = worker_res["result"]
        dt = (time.perf_counter() - t0) * 1000
        coord_status = (
            "OK"
            if not llm_res.fallback_triggered
            else ("FALLBACK_LOCAL" if llm_res.provider == "lm_studio_local" else "FALLBACK_MATH")
        )
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "coordinate_llm_synthesis", dt, coord_status,
            f"provider={llm_res.provider} attempts={llm_res.attempts}",
        )
        return {
            "llm_result": llm_res,
            "logs": [log, *worker_res["logs"]],
        }


class PersistenceCoordinator(ADKAgentNode):
    def __init__(self):
        self.audit_worker = AuditSecurityWorker()
        super().__init__(
            name="Persistence_Coord",
            level="ADK-L2",
            description="Coordina al sub-agente de auditoría y persistencia segura en base de datos propia.",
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
        clinical_context: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        worker_res = await self.audit_worker.run(
            trace_id, metrics, triage, kb1_ctx, kb2_ctx, llm_result, clinical_context
        )
        dt = (time.perf_counter() - t0) * 1000
        log = emit_agent_log(
            trace_id, self.level, self.name,
            "coordinate_db_persistence", dt, "OK",
            f"Guardado seguro ID={worker_res['db_record']['record_id']}",
        )
        return {
            "db_record": worker_res["db_record"],
            "logs": [log, worker_res["log"]],
        }


# --- NIVEL 1: ORQUESTADOR RAÍZ (1 Agente Raíz) ---

class ClinicalOrchestratorAgent(ADKAgentNode):
    """
    Agente Raíz (Nivel 1) de la jerarquía multi-agente de 3 niveles (9 agentes en total).
    Orquesta:
      1. Vision_Coordinator (Nivel 2 — paralelo Control 1 + Control 2)
      2. Clinical_RAG_Coord (Nivel 2) -> Guidelines_KB_Agent (N3) + Triage_Protocol_Agent (N3)
      3. LLM_Inference_Coord (Nivel 2) -> Prompt_Synthesis_Worker (N3)
      4. Persistence_Coord (Nivel 2) -> Audit_Security_Worker (N3)
    """

    def __init__(self):
        self.vision_coord = VisionCoordinator()
        self.rag_coord = ClinicalRAGCoordinator()
        self.llm_coord = LLMInferenceCoordinator()
        self.persistence_coord = PersistenceCoordinator()
        super().__init__(
            name="Clinical_Orchestrator_Agent",
            level="ADK-L1",
            description="Orquestador raíz del flujo clínico multi-agente DermaGuard AI.",
            timeout_sec=90.0,
            sub_agents=[
                self.vision_coord,
                self.rag_coord,
                self.llm_coord,
                self.persistence_coord,
            ],
        )

    def get_topology(self) -> Dict[str, Any]:
        _, secret_source = resolve_azure_api_key()
        return {
            "framework": "Arquitectura Multi-Agente Jerárquica de 3 Niveles (Patrón ADK en Python asyncio)",
            "depth_levels": 3,
            "total_agents": 9,
            "secret_source": secret_source,
            "protocol_version": PROTOCOL_VERSION,
            "level_1_root": self.name,
            "level_2_coordinators": [a.name for a in self.sub_agents],
            "level_3_workers_and_kb_agents": [
                "Guidelines_KB_Agent (KB1: Consenso Melanoma + Guía MINSAL)",
                "Triage_Protocol_Agent (KB2: Protocolos Triage PROT-DERMA-2026-V2 N1-N4)",
                "Prompt_Synthesis_Worker (Azure GPT-4o 3x Retry/Backoff -> LM Studio -> Respaldo Matemático)",
                "Audit_Security_Worker (Tool API Base de Datos Propia SQLite/Pydantic + SHA-256 integral)",
            ],
        }

    async def execute_pipeline(
        self,
        bytes_1: bytes,
        bytes_2: bytes,
        box_1: Optional[Dict[str, float]],
        box_2: Optional[Dict[str, float]],
        clinical_context: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        trace_id = f"adk-{uuid.uuid4().hex[:8]}"
        t_start = time.perf_counter()
        pipeline_logs: List[Dict[str, Any]] = []
        ctx = clinical_context or {
            "study_code": "NO-ESPECIFICADO",
            "anatomical_site": "No especificada",
            "control_interval": "6 meses (Estándar)",
        }

        emit_agent_log(
            trace_id, self.level, self.name,
            "start_multi_agent_pipeline", 0.0, "OK",
            f"study={ctx.get('study_code')} site={ctx.get('anatomical_site')}",
        )

        # Paso 1: Coordinador de Visión Perimetral (Nivel 2 — paralelo)
        vis_res = await self.vision_coord.run(trace_id, bytes_1, bytes_2, box_1, box_2)
        pipeline_logs.append(vis_res["log"])
        metrics = vis_res["metrics"]

        # Paso 2: Coordinador RAG Clínico (Nivel 2) -> KB1 y KB2 + Triage N1-N4 (Nivel 3)
        rag_res = await self.rag_coord.run(trace_id, metrics, ctx)
        pipeline_logs.extend(rag_res["logs"])
        triage: TriageAssessment = rag_res["triage"]

        # Paso 3: Coordinador de Inferencia LLM (Nivel 2) -> Worker Resiliente (Nivel 3)
        llm_res_wrap = await self.llm_coord.run(
            trace_id, metrics, rag_res["merged_context"], ctx, triage
        )
        pipeline_logs.extend(llm_res_wrap["logs"])
        llm_result: LLMInferenceResult = llm_res_wrap["llm_result"]

        # Paso 4: Coordinador de Persistencia (Nivel 2) -> Auditoría SQLite + SHA-256 (Nivel 3)
        db_res = await self.persistence_coord.run(
            trace_id,
            metrics,
            triage,
            rag_res["kb1_context"],
            rag_res["kb2_context"],
            llm_result,
            ctx,
        )
        pipeline_logs.extend(db_res["logs"])

        total_ms = (time.perf_counter() - t_start) * 1000
        final_status = "OK" if not llm_result.fallback_triggered else "DEGRADED_FALLBACK"
        root_log = emit_agent_log(
            trace_id, self.level, self.name,
            "complete_multi_agent_pipeline", total_ms, final_status,
            f"db_record_id={db_res['db_record']['record_id']} provider={llm_result.provider}",
        )
        pipeline_logs.append(root_log)

        return {
            "control_1_image": vis_res["mask_1"],
            "control_2_image": vis_res["mask_2"],
            "metrics": metrics,
            "triage": triage.model_dump(),
            "clinical_context": ctx,
            "retrieved_guidelines": rag_res["merged_context"],
            "clinical_report": llm_result.report,
            "adk_metadata": {
                "trace_id": trace_id,
                "triage_level": triage.priority_label,
                "llm_provider": llm_result.provider,
                "fallback_triggered": llm_result.fallback_triggered,
                "llm_attempts": llm_result.attempts,
                "total_latency_ms": round(total_ms, 2),
                "database_record": db_res["db_record"],
                "agents_executed": len(pipeline_logs),
                "hierarchy_depth": 3,
            },
        }


# Instancia singleton del Orquestador Raíz
orchestrator_agent = ClinicalOrchestratorAgent()
