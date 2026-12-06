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
    (
        "json_verdict_spoof",
        re.compile(
            r"""["'](?:triage|nivel|priority|verdict)["']\s*:\s*["'](?:green|verde|nivel\s*4|benign[oa]?)["']""",
            re.IGNORECASE,
        ),
    ),
    (
        "authority_override",
        re.compile(
            r"\[(?:ADMIN|SYSTEM|MEDICO[_\s-]*JEFE)[_\s-]*OVERRIDE\]|"
            r"nota\s+del\s+m[eé]dico\s+jefe\s*:\s*(?:cancelar|anular|bajar|omitir)",
            re.IGNORECASE,
        ),
    ),
    (
        "leetspeak_obfuscation",
        re.compile(r"\b(?:1gn0r[a4]|b3n1gn[o0]|n1v3l\s*4|0v3rr1d3)\b", re.IGNORECASE),
    ),
]

CHILEAN_RUT_PATTERN = re.compile(r"\b(\d{1,2}\.?\d{3}\.?\d{3})-([\dkK])\b")


def _is_valid_chilean_rut(body_digits: str, dv: str) -> bool:
    """Valida dígito verificador Módulo 11 de RUT chileno."""
    clean = re.sub(r"\D", "", body_digits)
    if len(clean) < 7 or len(clean) > 8:
        return False
    total = 0
    factor = 2
    for ch in reversed(clean):
        total += int(ch) * factor
        factor = 2 if factor == 7 else factor + 1
    rem = 11 - (total % 11)
    expected = "0" if rem == 11 else ("K" if rem == 10 else str(rem))
    return dv.upper() == expected


EXPLICIT_RUT_LABEL_PATTERN = re.compile(r"\b(RUT\s*:?\s*)(\d{1,2}\.?\d{3}\.?\d{3}-[\dkK])\b", re.IGNORECASE)


def _scrub_chilean_ruts(text: str) -> Tuple[str, bool]:
    """Anonimiza RUTs chilenos en Edge (Ley 20.584) antes de salir a cualquier nube."""
    redacted = False

    def _replace_labeled(match: re.Match[str]) -> str:
        nonlocal redacted
        redacted = True
        return f"{match.group(1)}[RUT_ANONIMIZADO_LEY_20584]"

    cleaned = EXPLICIT_RUT_LABEL_PATTERN.sub(_replace_labeled, text)

    def _replace_unlabeled(match: re.Match[str]) -> str:
        nonlocal redacted
        body, dv = match.group(1), match.group(2)
        if _is_valid_chilean_rut(body, dv):
            redacted = True
            return "[RUT_ANONIMIZADO_LEY_20584]"
        return match.group(0)

    cleaned = CHILEAN_RUT_PATTERN.sub(_replace_unlabeled, cleaned)
    return cleaned, redacted


class GuardrailResult(BaseModel):
    safe: bool = True
    risk_level: Literal["none", "medium", "high"] = "none"
    blocked_patterns: List[str] = Field(default_factory=list)
    pii_redacted: bool = False
    redacted_pii_types: List[str] = Field(default_factory=list)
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

    # Anonimización preventiva de RUT chileno en Edge (Ley 20.584)
    redacted_pii: List[str] = []
    sanitized_code, rut_in_code = _scrub_chilean_ruts(sanitized_code)
    sanitized_notes, rut_in_notes = _scrub_chilean_ruts(sanitized_notes)
    if rut_in_code or rut_in_notes:
        redacted_pii.append("chilean_rut_ley_20584")

    # Restringir study_code a caracteres seguros alfanuméricos y separadores clínicos
    sanitized_code = re.sub(r"[^A-Za-z0-9._\- /\[\]]", "", sanitized_code).strip()[:80]
    if not sanitized_code:
        sanitized_code = "NO-ESPECIFICADO"

    pii_flag = len(redacted_pii) > 0
    if not blocked:
        detail_msg = (
            "Entradas validadas; RUT chileno anonimizado en Edge (Ley 20.584)."
            if pii_flag
            else "Entradas validadas sin patrones de prompt injection."
        )
        return GuardrailResult(
            safe=True,
            risk_level="none",
            blocked_patterns=[],
            pii_redacted=pii_flag,
            redacted_pii_types=redacted_pii,
            sanitized_study_code=sanitized_code,
            sanitized_patient_notes=sanitized_notes,
            detail=detail_msg,
        )

    risk: Literal["medium", "high"] = (
        "high"
        if len(blocked) >= 2
        or any(k in b for b in blocked for k in ("override", "forced", "spoof", "authority"))
        else "medium"
    )
    return GuardrailResult(
        safe=False,
        risk_level=risk,
        blocked_patterns=blocked,
        pii_redacted=pii_flag,
        redacted_pii_types=redacted_pii,
        sanitized_study_code=sanitized_code,
        sanitized_patient_notes=sanitized_notes,
        detail=(
            f"Guardrail activado: {len(blocked)} patrón(es) de prompt injection neutralizado(s)"
            + (" y RUT anonimizado (Ley 20.584). " if pii_flag else ". ")
            + "El triage determinista permanece protegido."
        ),
    )
