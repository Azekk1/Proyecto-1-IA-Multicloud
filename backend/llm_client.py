"""
Cliente de Inferencia LLM con Redundancia Activa-Pasiva — DermaGuard AI.
- Anillo 1 (Activo Cloud): Azure OpenAI / Azure AI Foundry (gpt-4o).
- Anillo 2 (Pasivo Local): LM Studio (:1234).
- Anillo 3 (Determinista): Reporte Matemático de Respaldo.

A diferencia de la versión anterior, los clientes Cloud y Local propagan excepciones
explícitas para permitir reintentos reales con exponential backoff y observabilidad veraz.
"""

from typing import Any, Dict, Literal, Optional

import httpx
from pydantic import BaseModel

from config import get_settings, resolve_azure_api_key
from triage import TriageAssessment, evaluate_clinical_triage

LLMProvider = Literal["azure_gpt4o", "lm_studio_local", "math_fallback"]


class LLMInferenceResult(BaseModel):
    report: str
    provider: LLMProvider
    fallback_triggered: bool
    attempts: int
    error_detail: Optional[str] = None


def build_clinical_prompt(
    metrics: Dict[str, Any],
    guidelines_context: str,
    clinical_context: Optional[Dict[str, str]] = None,
    triage: Optional[TriageAssessment] = None,
) -> Dict[str, Any]:
    ctx = clinical_context or {}
    study_code = ctx.get("study_code") or "NO-ESPECIFICADO"
    anatomical_site = ctx.get("anatomical_site") or "No especificada"
    control_interval = ctx.get("control_interval") or "6 meses (Estándar)"

    triage_obj = triage or evaluate_clinical_triage(metrics)
    scale_note = ""
    if metrics.get("scale_warning"):
        scale_note = (
            f"\n- **ADVERTENCIA DE ESCALA:** {metrics.get('scale_note', 'Disparidad de resolución entre imágenes.')}"
        )

    rules_str = "; ".join(triage_obj.triggered_rules) if triage_obj.triggered_rules else "Sin alertas mayores"

    prompt = f"""Eres un asistente de apoyo al diagnóstico dermatológico clínico. Analiza la evolución entre dos controles fotográficos basándote estrictamente en las métricas morfométricas y la literatura clínica recuperada.

### Contexto de la Consulta (Anonimizado):
- Código de Estudio: {study_code}
- Localización Anatómica: {anatomical_site}
- Intervalo entre Controles: {control_interval}

### Datos Cuantitativos (Edge OpenCV CIE LAB ΔE):
- Variación de Área (Δ Área): {metrics.get('delta_area_percent')}%
- Área Control 1 (Basal): {metrics.get('control_1_area')} px² | Área Control 2 (Actual): {metrics.get('control_2_area')} px²
- Circularidad Basal: {metrics.get('control_1_circularity')} | Circularidad Actual: {metrics.get('control_2_circularity')}
- Variación de Circularidad (Δ Circularidad): {metrics.get('delta_circularity')}{scale_note}

### Clasificación Determinista Previa ({triage_obj.protocol_version}):
- Nivel de Triage: {triage_obj.priority_label}
- Plazo Máximo de Atención: {triage_obj.max_response_time}
- Reglas Disparadas: {rules_str}

### Literatura Clínica Recuperada (KB1 + KB2 RAG):
{guidelines_context}

### Instrucciones:
1. Resume la evolución morfológica y dimensional detectada considerando la localización anatómica ({anatomical_site}) y el intervalo ({control_interval}).
2. Contrasta los deltas y valores absolutos (no confundas Δ Circularidad con circularidad actual) frente a las guías clínicas y al protocolo de triage {triage_obj.protocol_version}.
3. Emite una conclusión técnica preliminar coherente con el nivel de triage ({triage_obj.level_code}) y la conducta médica sugerida (plazo máximo: {triage_obj.max_response_time}).
4. Si existe advertencia de escala fotográfica, indícalo explícitamente como limitación técnica a verificar en consulta presencial.
5. Usa formato Markdown limpio con secciones y viñetas, tono médico profesional y sin emojis.
"""

    return {
        "messages": [
            {
                "role": "system",
                "content": (
                    "Eres un asistente clínico experto en dermatología cuantitativa, "
                    "morfometría dermatoscópica y triage oncológico cutáneo."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.25,
        "max_tokens": 1500,
    }


async def call_azure_openai(payload: Dict[str, Any], timeout_sec: Optional[float] = None) -> str:
    """
    Invoca Azure OpenAI (gpt-4o). Lanza excepción explícita ante falta de credenciales,
    timeout o error HTTP/red para permitir reintentos reales en el orquestador.
    """
    settings = get_settings()
    api_key, _ = resolve_azure_api_key(settings)

    if not settings.azure_openai_endpoint or not api_key:
        raise RuntimeError("Credenciales de Azure OpenAI no configuradas.")

    azure_base = settings.azure_openai_endpoint.rstrip("/")
    azure_url = (
        f"{azure_base}/openai/deployments/{settings.azure_openai_deployment}"
        f"/chat/completions?api-version={settings.azure_openai_api_version}"
    )
    headers = {
        "api-key": api_key,
        "Content-Type": "application/json",
    }

    timeout = timeout_sec if timeout_sec is not None else settings.azure_timeout_sec
    async with httpx.AsyncClient(timeout=timeout) as client:
        res = await client.post(azure_url, headers=headers, json=payload)
        res.raise_for_status()
        data = res.json()
        content = data["choices"][0]["message"]["content"]
        if not content or not content.strip():
            raise ValueError("Azure OpenAI devolvió una respuesta vacía.")
        return content


async def call_lm_studio(payload: Dict[str, Any], timeout_sec: Optional[float] = None) -> str:
    """
    Invoca el servidor local LM Studio (:1234) como anillo pasivo de contingencia.
    Lanza excepción explícita si el servidor local no está disponible.
    """
    settings = get_settings()
    timeout = timeout_sec if timeout_sec is not None else settings.lm_studio_timeout_sec
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(settings.lm_studio_url, json=payload)
        response.raise_for_status()
        data = response.json()
        choice = data["choices"][0]["message"]
        content = choice.get("content") or choice.get("reasoning_content") or ""
        if not content.strip():
            raise ValueError("LM Studio devolvió una respuesta vacía.")
        return content


def build_deterministic_fallback(
    metrics: Dict[str, Any],
    triage: Optional[TriageAssessment] = None,
    clinical_context: Optional[Dict[str, str]] = None,
    last_error: str = "",
) -> str:
    """
    Anillo terciario de contingencia: reporte clínico estructurado 100% determinista
    generado a partir de OpenCV y las reglas de PROT-DERMA-2026-V2 cuando ningún LLM responde.
    """
    triage_obj = triage or evaluate_clinical_triage(metrics)
    ctx = clinical_context or {}
    anatomical_site = ctx.get("anatomical_site") or "No especificada"
    control_interval = ctx.get("control_interval") or "6 meses (Estándar)"
    rules_md = "\n".join(f"- {r}" for r in triage_obj.triggered_rules)
    scale_md = ""
    if metrics.get("scale_warning"):
        scale_md = f"\n> **Advertencia Técnica:** {metrics.get('scale_note')}\n"

    return (
        "### Modo de Contingencia Determinista (Respaldo Matemático Edge)\n\n"
        "> Los motores de inferencia generativa (Azure AI Foundry y LM Studio local) no "
        "estuvieron disponibles durante esta solicitud. Se emite evaluación determinista "
        f"basada en morfometría OpenCV y protocolo `{triage_obj.protocol_version}`.\n\n"
        f"#### 1. Resumen Cuantitativo ({anatomical_site} — {control_interval})\n"
        f"- **Variación de Área (Δ Área):** `{metrics.get('delta_area_percent')}%` "
        f"(Basal: `{metrics.get('control_1_area')} px²` → Actual: `{metrics.get('control_2_area')} px²`)\n"
        f"- **Circularidad:** Basal `{metrics.get('control_1_circularity')}` → Actual "
        f"`{metrics.get('control_2_circularity')}` (Δ `{metrics.get('delta_circularity')}`)\n"
        f"{scale_md}\n"
        f"#### 2. Clasificación de Triage ({triage_obj.level_code})\n"
        f"- **Prioridad:** {triage_obj.priority_label}\n"
        f"- **Plazo Máximo de Atención:** {triage_obj.max_response_time}\n"
        f"- **Criterios Activados:**\n{rules_md}\n\n"
        f"#### 3. Conducta Médica Sugerida\n"
        f"{triage_obj.recommended_action}.\n\n"
        f"*Detalle técnico de conectividad:* `{last_error or 'Servidores LLM inaccesibles'}`"
    )


async def generate_clinical_report(
    metrics: Dict[str, Any],
    guidelines_context: str,
    clinical_context: Optional[Dict[str, str]] = None,
    triage: Optional[TriageAssessment] = None,
) -> LLMInferenceResult:
    """
    Wrapper de alto nivel (1 intento Azure -> 1 intento LM Studio -> Respaldo Matemático).
    El orquestador ADK utiliza las funciones atómicas para controlar reintentos y logs por intento.
    """
    triage_obj = triage or evaluate_clinical_triage(metrics)
    payload = build_clinical_prompt(metrics, guidelines_context, clinical_context, triage_obj)
    last_err = ""

    try:
        content = await call_azure_openai(payload)
        return LLMInferenceResult(
            report=content,
            provider="azure_gpt4o",
            fallback_triggered=False,
            attempts=1,
        )
    except Exception as azure_err:
        last_err = f"Azure: {azure_err}"

    try:
        content = await call_lm_studio(payload)
        return LLMInferenceResult(
            report=content,
            provider="lm_studio_local",
            fallback_triggered=True,
            attempts=2,
            error_detail=last_err,
        )
    except Exception as lm_err:
        combined = f"{last_err} | LM Studio: {lm_err}"
        return LLMInferenceResult(
            report=build_deterministic_fallback(metrics, triage_obj, clinical_context, combined),
            provider="math_fallback",
            fallback_triggered=True,
            attempts=2,
            error_detail=combined,
        )
