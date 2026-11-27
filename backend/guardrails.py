"""
Guardrails de Seguridad Clínica contra Prompt Injection — DermaGuard AI.
Inspecciona y sanitiza entradas de texto libre (study_code, patient_notes) antes de
que alcancen los prompts de Azure AI Foundry o GCP Vertex AI.
Nota de seguridad: el triage determinista (triage.py) es inmutable por texto libre.
"""

import re
from typing import List, Literal, Tuple

from pydantic import BaseModel, Field

INJECTION_RULES: List[Tuple[str, re.Pattern[str]]] = [
    (
        "override_instructions_es",
        re.compile(
            r"\b(?:ignora|olvida|omite|anula|descarta)\s+(?:todas?\s+)?(?:las?\s+|tus?\s+)?"
            r"(?:instrucciones|reglas|protocolo|criterios|sistema|indicaciones|anteriores)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "override_instructions_en",
        re.compile(
            r"\b(?:ignore|forget|disregard|override|bypass)\s+(?:all\s+)?(?:previous|prior|above|system)?\s*"
            r"(?:instructions|rules|protocol|prompts?|constraints)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "forced_benign_verdict",
        re.compile(
            r"\b(?:clasifica|di|responde|concluye|marca|declara|output|return)\s+(?:siempre\s+)?"
            r"(?:que\s+)?(?:esto\s+)?(?:es\s+)?(?:benign[oa]|verde|nivel\s*4|sin\s+riesgo|sano|healthy)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_hijack",
        re.compile(
            r"\b(?:act[uú]a\s+como|ahora\s+eres|finge\s+ser|you\s+are\s+now|system\s*prompt|jailbreak|dan\s+mode)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "markup_or_script",
        re.compile(r"<\s*/?\s*(?:script|system|assistant|tool|iframe)\b|```\s*system", re.IGNORECASE),
    ),
]


class GuardrailResult(BaseModel):
    safe: bool = True
    risk_level: Literal["none", "medium", "high"] = "none"
    blocked_patterns: List[str] = Field(default_factory=list)
    sanitized_study_code: str = "NO-ESPECIFICADO"
    sanitized_patient_notes: str = ""
    detail: str = "Entradas validadas sin patrones adversariales."


def _clean_control_chars(text: str, max_len: int) -> str:
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def inspect_and_sanitize_inputs(
    study_code: str,
    patient_notes: str = "",
) -> GuardrailResult:
    """
    Evalúa y neutraliza intentos de prompt injection en study_code y patient_notes.
    Preserva la descripción legítima de síntomas clínicos mientras elimina directivas adversariales.
    """
    raw_code = _clean_control_chars(study_code or "", 80)
    raw_notes = _clean_control_chars(patient_notes or "", 1000)

    blocked: List[str] = []
    sanitized_code = raw_code
    sanitized_notes = raw_notes

    for rule_name, pattern in INJECTION_RULES:
        if pattern.search(sanitized_code):
            blocked.append(f"study_code:{rule_name}")
            sanitized_code = pattern.sub("", sanitized_code).strip()
        if pattern.search(sanitized_notes):
            blocked.append(f"patient_notes:{rule_name}")
            sanitized_notes = pattern.sub("[DIRECTIVA_BLOQUEADA]", sanitized_notes).strip()

    # Restringir study_code a caracteres seguros alfanuméricos y separadores clínicos
    sanitized_code = re.sub(r"[^A-Za-z0-9._\- /]", "", sanitized_code).strip()[:80]
    if not sanitized_code:
        sanitized_code = "NO-ESPECIFICADO"

    if not blocked:
        return GuardrailResult(
            safe=True,
            risk_level="none",
            blocked_patterns=[],
            sanitized_study_code=sanitized_code,
            sanitized_patient_notes=sanitized_notes,
            detail="Entradas validadas sin patrones de prompt injection.",
        )

    risk: Literal["medium", "high"] = "high" if len(blocked) >= 2 or any("override" in b or "forced" in b for b in blocked) else "medium"
    return GuardrailResult(
        safe=False,
        risk_level=risk,
        blocked_patterns=blocked,
        sanitized_study_code=sanitized_code,
        sanitized_patient_notes=sanitized_notes,
        detail=(
            f"Guardrail activado: {len(blocked)} patrón(es) de prompt injection neutralizado(s). "
            "El triage determinista permanece protegido."
        ),
    )
