"""
Capa Forense Cross-Cloud en Google Cloud Platform — Santiago de Chile (southamerica-west1).
- Replica el sello criptográfico SHA-256 y metadatos anonimizados en Cloud Firestore Native.
- Archiva el recurso interoperable HL7 FHIR R4 JSON en Cloud Storage Bucket WORM (cifrado con Cloud KMS).
- Permite verificación cruzada en vivo: integridad local SQLite vs. registro inmutable en GCP Santiago.
- Zero Biometric Leakage: nunca transmite imágenes ni PII; usa OAuth2 Bearer vía IAM Least Privilege (ADC).
"""

import json
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import quote

import httpx
from pydantic import BaseModel

from config import get_gcp_access_token, get_settings

logger = logging.getLogger("DermaGuard.GCPAudit")


class GCPAuditSyncResult(BaseModel):
    status: str  # "synced" | "partial" | "skipped_unconfigured" | "error"
    gcp_region: str
    firestore_synced: bool = False
    gcs_worm_synced: bool = False
    firestore_doc_path: Optional[str] = None
    gcs_object_uri: Optional[str] = None
    latency_ms: float = 0.0
    detail: str = ""


def _to_firestore_fields(record: Dict[str, Any]) -> Dict[str, Any]:
    """Convierte un diccionario plano anonimizado al formato REST v1 de Cloud Firestore."""
    fields: Dict[str, Any] = {}
    for key, value in record.items():
        if value is None:
            fields[key] = {"nullValue": None}
        elif isinstance(value, bool):
            fields[key] = {"booleanValue": value}
        elif isinstance(value, int):
            fields[key] = {"integerValue": str(value)}
        elif isinstance(value, float):
            fields[key] = {"doubleValue": value}
        else:
            fields[key] = {"stringValue": str(value)}
    return fields


def _extract_firestore_string(doc_json: Dict[str, Any], field_name: str) -> Optional[str]:
    fields = doc_json.get("fields") or {}
    entry = fields.get(field_name) or {}
    val = entry.get("stringValue")
    return str(val) if val is not None else None


async def sync_record_to_gcp_santiago(
    record: Dict[str, Any],
    fhir_report: Dict[str, Any],
) -> GCPAuditSyncResult:
    """
    Replica el sello forense SHA-256 a Cloud Firestore y el archivo HL7 FHIR R4
    al bucket GCS WORM (cifrado con Cloud KMS) en southamerica-west1 (Santiago de Chile).
    """
    settings = get_settings()
    t0 = time.perf_counter()

    if not settings.enable_cross_cloud_audit or not settings.gcp_project_id:
        return GCPAuditSyncResult(
            status="skipped_unconfigured",
            gcp_region=settings.gcp_location,
            detail="GCP_PROJECT_ID no configurado; operando en modo auditoría local SQLite.",
        )

    token = await get_gcp_access_token()
    if not token:
        return GCPAuditSyncResult(
            status="skipped_unconfigured",
            gcp_region=settings.gcp_location,
            detail="Credenciales GCP ADC no encontradas (ejecuta gcloud auth application-default login).",
        )

    trace_id = str(record["trace_id"])
    headers = {"Authorization": f"Bearer {token}"}
    fs_synced = False
    gcs_synced = False
    fs_path: Optional[str] = None
    gcs_uri: Optional[str] = None
    errors = []

    # 1. Escritura en Cloud Firestore Native (southamerica-west1)
    fs_url = (
        f"https://firestore.googleapis.com/v1/projects/{settings.gcp_project_id}"
        f"/databases/{settings.gcp_firestore_database}/documents/clinical_evaluations/{quote(trace_id)}"
    )
    audit_payload = {
        "trace_id": trace_id,
        "study_code": record.get("study_code", "NO-ESPECIFICADO"),
        "created_at": record.get("created_at", ""),
        "anatomical_site": record.get("anatomical_site", ""),
        "control_interval": record.get("control_interval", ""),
        "delta_area_percent": float(record.get("delta_area_percent", 0.0)),
        "control_2_circularity": float(record.get("control_2_circularity", 0.0)),
        "triage_level": record.get("triage_level", ""),
        "protocol_version": record.get("protocol_version", "PROT-DERMA-2026-V2"),
        "llm_provider": record.get("llm_provider", "azure_gpt4o"),
        "fallback_triggered": bool(record.get("fallback_triggered", False)),
        "concordance_score": record.get("concordance_score"),
        "integrity_sha256": record.get("integrity_sha256", ""),
        "gcp_region": settings.gcp_location,
    }

    async with httpx.AsyncClient(timeout=12.0) as client:
        try:
            r_fs = await client.patch(
                fs_url,
                headers={**headers, "Content-Type": "application/json"},
                json={"fields": _to_firestore_fields(audit_payload)},
            )
            r_fs.raise_for_status()
            fs_synced = True
            fs_path = f"projects/{settings.gcp_project_id}/databases/{settings.gcp_firestore_database}/documents/clinical_evaluations/{trace_id}"
        except Exception as exc:
            errors.append(f"Firestore: {exc}")
            logger.warning("Fallo al sincronizar registro %s en GCP Firestore: %s", trace_id, exc)

        # 2. Archivo Inmutable HL7 FHIR R4 en Cloud Storage Bucket WORM (cifrado con KMS)
        if settings.gcp_forensic_bucket:
            object_name = f"fhir/{trace_id}.json"
            gcs_url = (
                f"https://storage.googleapis.com/upload/storage/v1/b/"
                f"{quote(settings.gcp_forensic_bucket)}/o?uploadType=media&name={quote(object_name)}"
            )
            try:
                fhir_bytes = json.dumps(fhir_report, ensure_ascii=False, indent=2).encode("utf-8")
                r_gcs = await client.post(
                    gcs_url,
                    headers={**headers, "Content-Type": "application/fhir+json"},
                    content=fhir_bytes,
                )
                r_gcs.raise_for_status()
                gcs_synced = True
                gcs_uri = f"gs://{settings.gcp_forensic_bucket}/{object_name}"
            except Exception as exc:
                errors.append(f"GCS WORM: {exc}")
                logger.warning("Fallo al archivar FHIR %s en GCS WORM: %s", trace_id, exc)

    dt_ms = round((time.perf_counter() - t0) * 1000, 2)
    if fs_synced and (gcs_synced or not settings.gcp_forensic_bucket):
        status = "synced"
        detail = f"Replicado en GCP {settings.gcp_location} (Firestore{' + GCS WORM' if gcs_synced else ''})"
    elif fs_synced or gcs_synced:
        status = "partial"
        detail = "; ".join(errors)
    else:
        status = "error"
        detail = "; ".join(errors)

    return GCPAuditSyncResult(
        status=status,
        gcp_region=settings.gcp_location,
        firestore_synced=fs_synced,
        gcs_worm_synced=gcs_synced,
        firestore_doc_path=fs_path,
        gcs_object_uri=gcs_uri,
        latency_ms=dt_ms,
        detail=detail,
    )


async def verify_record_against_gcp_santiago(
    trace_id: str,
    local_sha256: str,
) -> Dict[str, Any]:
    """
    Consulta el documento inmutable en Cloud Firestore (Santiago) y verifica bit a bit
    que el hash SHA-256 coincida con el registro local en SQLite.
    """
    settings = get_settings()
    if not settings.enable_cross_cloud_audit or not settings.gcp_project_id:
        return {
            "configured": False,
            "reachable": False,
            "gcp_region": settings.gcp_location,
            "gcp_sha256": None,
            "cross_cloud_match": None,
            "detail": "Auditoría cross-cloud GCP no configurada en entorno.",
        }

    token = await get_gcp_access_token()
    if not token:
        return {
            "configured": True,
            "reachable": False,
            "gcp_region": settings.gcp_location,
            "gcp_sha256": None,
            "cross_cloud_match": None,
            "detail": "Token GCP ADC no disponible.",
        }

    fs_url = (
        f"https://firestore.googleapis.com/v1/projects/{settings.gcp_project_id}"
        f"/databases/{settings.gcp_firestore_database}/documents/clinical_evaluations/{quote(trace_id)}"
    )
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(fs_url, headers={"Authorization": f"Bearer {token}"})
            if res.status_code == 404:
                return {
                    "configured": True,
                    "reachable": True,
                    "gcp_region": settings.gcp_location,
                    "gcp_sha256": None,
                    "cross_cloud_match": False,
                    "detail": "Registro no encontrado en GCP Firestore Santiago.",
                }
            res.raise_for_status()
            gcp_hash = _extract_firestore_string(res.json(), "integrity_sha256")
            matched = bool(gcp_hash and gcp_hash == local_sha256)
            return {
                "configured": True,
                "reachable": True,
                "gcp_region": settings.gcp_location,
                "gcp_sha256": gcp_hash,
                "cross_cloud_match": matched,
                "detail": (
                    "Coincidencia criptográfica verificada entre SQLite Edge y GCP Santiago."
                    if matched
                    else "ALERTA FORENSE: Discrepancia entre hash local y registro en GCP Santiago."
                ),
            }
    except Exception as exc:
        return {
            "configured": True,
            "reachable": False,
            "gcp_region": settings.gcp_location,
            "gcp_sha256": None,
            "cross_cloud_match": None,
            "detail": f"Error al consultar GCP Firestore: {exc}",
        }
