"""
Observabilidad Cloud Real — Google Cloud Logging (REST API v2).
================================================================
Envía trazas estructuradas (INFO / WARNING / ERROR) del orquestador ADK,
reintentos con backoff exponencial, timeouts y auditoría multi-cloud a
Cloud Logging (projects/{project_id}/logs/dermaguard-multicloud-adk)
usando la Service Account de mínimo privilegio (`roles/logging.logWriter`).

Cumple directamente con los criterios de observabilidad real consultable:
  * Logs consultables vía `gcloud logging read` o Cloud Console.
  * Severidades reales INFO / WARNING / ERROR con `trace_id`, `parent_agent`,
    `adk_level`, `agent`, `action`, `latency_ms` y `detail`.
  * Cero fotos ni PII en los payloads enviados (Ley 20.584).
"""

import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx
from pydantic import BaseModel, Field

from config import get_gcp_access_token, get_settings

CLOUD_LOG_ID = "dermaguard-multicloud-adk"


class CloudLoggingShipResult(BaseModel):
    status: str  # "shipped" | "skipped_unconfigured" | "error"
    log_name: Optional[str] = None
    entries_sent: int = 0
    severities: Dict[str, int] = Field(default_factory=dict)
    latency_ms: float = 0.0
    detail: str = ""


def map_status_to_cloud_severity(status: str) -> str:
    """Mapea estados operativos ADK a severidades estándar de Cloud Logging."""
    st = (status or "OK").upper()
    if st in ("ERROR", "TIMEOUT", "TAMPER_ALERT"):
        return "ERROR"
    if st in (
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
        return "WARNING"
    return "INFO"


async def ship_trace_batch_to_cloud_logging(
    entries: List[Dict[str, Any]],
    log_id: str = CLOUD_LOG_ID,
) -> CloudLoggingShipResult:
    """
    Envía un lote de trazas ADK estructuradas a Google Cloud Logging en una sola
    petición HTTP autenticada con OAuth2 Bearer (Service Account `roles/logging.logWriter`).
    """
    settings = get_settings()
    t0 = time.perf_counter()

    if not settings.enable_gcp_cloud_logging or not settings.gcp_project_id:
        return CloudLoggingShipResult(
            status="skipped_unconfigured",
            detail="Cloud Logging deshabilitado o GCP_PROJECT_ID no configurado.",
        )

    if not entries:
        return CloudLoggingShipResult(
            status="shipped",
            log_name=f"projects/{settings.gcp_project_id}/logs/{log_id}",
            entries_sent=0,
            detail="Sin entradas que enviar.",
        )

    token = await get_gcp_access_token()
    if not token:
        return CloudLoggingShipResult(
            status="skipped_unconfigured",
            detail="Credenciales GCP no disponibles para Cloud Logging.",
        )

    full_log_name = f"projects/{settings.gcp_project_id}/logs/{quote(log_id, safe='')}"
    severities_count: Dict[str, int] = {"INFO": 0, "WARNING": 0, "ERROR": 0}
    cloud_entries: List[Dict[str, Any]] = []

    for item in entries:
        sev = map_status_to_cloud_severity(str(item.get("status", "OK")))
        severities_count[sev] = severities_count.get(sev, 0) + 1
        trace_id = str(item.get("trace_id", "unknown"))
        agent = str(item.get("agent", "unknown"))
        adk_level = str(item.get("adk_level", "ADK"))
        status = str(item.get("status", "OK"))

        cloud_entries.append(
            {
                "logName": full_log_name,
                "resource": {
                    "type": "global",
                    "labels": {"project_id": settings.gcp_project_id},
                },
                "severity": sev,
                "timestamp": item.get("timestamp"),
                "labels": {
                    "service": "dermaguard-ai",
                    "trace_id": trace_id,
                    "agent": agent,
                    "adk_level": adk_level,
                    "status": status,
                },
                "jsonPayload": {
                    "trace_id": trace_id,
                    "parent_agent": item.get("parent_agent"),
                    "adk_level": adk_level,
                    "agent": agent,
                    "action": str(item.get("action", "")),
                    "latency_ms": float(item.get("latency_ms", 0.0)),
                    "status": status,
                    "detail": str(item.get("detail", ""))[:600],
                    "gcp_region": settings.gcp_location,
                },
            }
        )

    url = "https://logging.googleapis.com/v2/entries:write"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    body = {
        "entries": cloud_entries,
        "partialSuccess": True,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(url, headers=headers, json=body)
            res.raise_for_status()
        dt_ms = round((time.perf_counter() - t0) * 1000, 2)
        return CloudLoggingShipResult(
            status="shipped",
            log_name=f"projects/{settings.gcp_project_id}/logs/{log_id}",
            entries_sent=len(cloud_entries),
            severities=severities_count,
            latency_ms=dt_ms,
            detail=(
                f"{len(cloud_entries)} eventos enviados a Cloud Logging "
                f"(INFO={severities_count['INFO']}, WARNING={severities_count['WARNING']}, "
                f"ERROR={severities_count['ERROR']})."
            ),
        )
    except Exception as exc:
        dt_ms = round((time.perf_counter() - t0) * 1000, 2)
        return CloudLoggingShipResult(
            status="error",
            log_name=f"projects/{settings.gcp_project_id}/logs/{log_id}",
            entries_sent=0,
            severities=severities_count,
            latency_ms=dt_ms,
            detail=f"Error al enviar logs a Cloud Logging: {str(exc)[:220]}",
        )
