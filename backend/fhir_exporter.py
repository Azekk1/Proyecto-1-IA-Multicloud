"""
Exportador Interoperable Estándar HL7 FHIR R4 (DiagnosticReport) — DermaGuard AI.
Compatible con arquitecturas de salud digital (MINSAL / Hospital Digital Chile).
Zero PII: solo incluye identificadores pseudonimizados (study_code) y métricas escalares.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List


def build_hl7_fhir_diagnostic_report(record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Construye un recurso HL7 FHIR R4 `DiagnosticReport` válido a partir de un registro
    de evaluación dermatoscópica persistido en DermaGuard AI.
    """
    trace_id = str(record.get("trace_id", "unknown"))
    created_at = str(record.get("created_at") or datetime.now(timezone.utc).isoformat())
    study_code = str(record.get("study_code") or "NO-ESPECIFICADO")
    anatomical_site = str(record.get("anatomical_site") or "No especificada")
    control_interval = str(record.get("control_interval") or "6 meses (Estándar)")
    triage_level = str(record.get("triage_level") or "")
    protocol_version = str(record.get("protocol_version") or "PROT-DERMA-2026-V2")
    llm_provider = str(record.get("llm_provider") or "azure_gpt4o")
    integrity_sha256 = str(record.get("integrity_sha256") or "")
    report_text = str(record.get("clinical_report_full") or record.get("clinical_report_excerpt") or "")
    concordance = record.get("concordance_score")

    observations = [
        {
            "resourceType": "Observation",
            "id": f"obs-delta-area-{trace_id}",
            "status": "final",
            "code": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": "39116-9",
                        "display": "Lesion area percent change",
                    }
                ],
                "text": "Variación porcentual de superficie lesional (Δ Área %)",
            },
            "valueQuantity": {
                "value": float(record.get("delta_area_percent", 0.0)),
                "unit": "%",
                "system": "http://unitsofmeasure.org",
                "code": "%",
            },
        },
        {
            "resourceType": "Observation",
            "id": f"obs-circularity-{trace_id}",
            "status": "final",
            "code": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "246116008",
                        "display": "Lesion shape circularity index",
                    }
                ],
                "text": "Índice de circularidad perimetral actual (Control 2)",
            },
            "valueQuantity": {
                "value": float(record.get("control_2_circularity", 0.0)),
                "unit": "ratio",
                "system": "http://unitsofmeasure.org",
                "code": "1",
            },
        },
        {
            "resourceType": "Observation",
            "id": f"obs-delta-circularity-{trace_id}",
            "status": "final",
            "code": {
                "text": "Variación de circularidad inter-control (Δ Circularidad)",
            },
            "valueQuantity": {
                "value": float(record.get("delta_circularity", 0.0)),
                "unit": "ratio",
                "system": "http://unitsofmeasure.org",
                "code": "1",
            },
        },
    ]

    extensions: List[Dict[str, Any]] = [
        {
            "url": "https://dermaguard.cl/fhir/StructureDefinition/triage-priority",
            "valueString": triage_level,
        },
        {
            "url": "https://dermaguard.cl/fhir/StructureDefinition/protocol-version",
            "valueString": protocol_version,
        },
        {
            "url": "https://dermaguard.cl/fhir/StructureDefinition/anatomical-site",
            "valueString": anatomical_site,
        },
        {
            "url": "https://dermaguard.cl/fhir/StructureDefinition/control-interval",
            "valueString": control_interval,
        },
        {
            "url": "https://dermaguard.cl/fhir/StructureDefinition/inference-provider",
            "valueString": llm_provider,
        },
        {
            "url": "https://dermaguard.cl/fhir/StructureDefinition/integrity-sha256",
            "valueString": integrity_sha256,
        },
    ]
    if concordance is not None:
        extensions.append(
            {
                "url": "https://dermaguard.cl/fhir/StructureDefinition/cross-cloud-concordance",
                "valueInteger": int(concordance),
            }
        )
    if record.get("glasgow_score") is not None:
        extensions.append(
            {
                "url": "https://dermaguard.cl/fhir/StructureDefinition/glasgow-7point-score",
                "valueInteger": int(record["glasgow_score"]),
            }
        )

    return {
        "resourceType": "DiagnosticReport",
        "id": f"dermaguard-{trace_id}",
        "meta": {
            "versionId": "1",
            "lastUpdated": created_at,
            "profile": ["http://hl7.org/fhir/StructureDefinition/DiagnosticReport"],
            "tag": [
                {
                    "system": "https://dermaguard.cl/compliance",
                    "code": "LEY-20584-PSEUDONYMIZED",
                    "display": "Registro anonimizado sin imágenes biométricas",
                }
            ],
        },
        "identifier": [
            {
                "system": "https://dermaguard.cl/traces",
                "value": trace_id,
            }
        ],
        "status": "preliminary",
        "category": [
            {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/v2-0074",
                        "code": "OTH",
                        "display": "Teledermatology Digital Morphometry",
                    }
                ]
            }
        ],
        "code": {
            "coding": [
                {
                    "system": "http://loinc.org",
                    "code": "51961-1",
                    "display": "Dermatology evaluation and management note",
                }
            ],
            "text": f"Evaluación Morfométrica Dermatoscópica Bi-Temporal ({anatomical_site})",
        },
        "subject": {
            "identifier": {
                "system": "https://dermaguard.cl/pseudonymized-study",
                "value": study_code,
            },
            "display": f"Estudio Pseudonimizado {study_code}",
        },
        "effectiveDateTime": created_at,
        "issued": created_at,
        "contained": observations,
        "result": [{"reference": f"#{obs['id']}"} for obs in observations],
        "conclusion": report_text[:2000],
        "extension": extensions,
    }
