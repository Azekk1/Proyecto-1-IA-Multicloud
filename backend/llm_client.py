"""
Cliente de Inferencia Multi-Cloud (Plan C) — DermaGuard AI.
- Anillo 1 (Primario Cloud — Microsoft Azure): Azure AI Foundry (gpt-5.5) Stateless.
- Anillo 2 (Failover Activo Cloud — Google Cloud): Vertex AI / Gemini 3 Flash.
- Anillo 3 (Contingencia Edge — Local WAN Off): LM Studio (:1234).
- Anillo 4 (Determinista): Reporte Matemático basado en PROT-DERMA-2026-V2.

Plan C — Doble Lectura Condicional:
- En casos Nivel 1 Rojo (sospecha de melanoma / regresión / atipia severa), GCP Gemini 3 Flash
  actúa como auditor clínico independiente del informe generado por Azure GPT-5.5,
  contrastando contra métricas OpenCV y evidencia recuperada (KB1 + KB2) para evitar
  single-model bias y detectar alucinaciones o sub-triaje.
"""

import json
import re
from typing import Any, Dict, List, Literal, Optional

import httpx
from pydantic import BaseModel, Field

from clinical_nlp import AnamnesisAnalysis
from config import get_gcp_access_token, get_settings, resolve_azure_api_key
from triage import TriageAssessment, evaluate_clinical_triage

LLMProvider = Literal["azure_gpt4o", "gcp_gemini", "lm_studio_local", "math_fallback"]


class LLMInferenceResult(BaseModel):
    report: str
    provider: LLMProvider
    fallback_triggered: bool
    attempts: int
    error_detail: Optional[str] = None


class CrossCloudAuditResult(BaseModel):
    performed: bool = False
    auditor_provider: str = "none"
    concordance_score: Optional[int] = Field(default=None, ge=0, le=100)
    audit_passed: Optional[bool] = None
    discrepancies: List[str] = Field(default_factory=list)
    summary: str = "Doble lectura no requerida (solo activa en Nivel 1 Rojo)."


def _clean_guidelines_for_clinical_prompt(raw: str) -> str:
    """Reemplaza prefijos técnicos internos (KB1/KB2/Azure AI Search) por citas clínicas limpias."""
    cleaned = re.sub(
        r"\[(?:KB[12]:\s*)?([^|\]]+?)(?:\s*\|\s*Azure AI Search)?\]:",
        r"[\1]:",
        raw,
    )
    cleaned = cleaned.replace("PROT-DERMA-2026-V2 (Ficha Triage)", "Protocolo Clínico de Derivación Dermatológica")
    return cleaned


def build_clinical_prompt(
    metrics: Dict[str, Any],
    guidelines_context: str,
    clinical_context: Optional[Dict[str, str]] = None,
    triage: Optional[TriageAssessment] = None,
    anamnesis: Optional[AnamnesisAnalysis] = None,
) -> Dict[str, Any]:
    ctx = clinical_context or {}
    study_code = ctx.get("study_code") or "NO-ESPECIFICADO"
    anatomical_site = ctx.get("anatomical_site") or "No especificada"
    control_interval = ctx.get("control_interval") or "6 meses (Estándar)"

    triage_obj = triage or evaluate_clinical_triage(metrics, anamnesis)
    scale_note = ""
    if metrics.get("scale_warning"):
        scale_note = (
            f"\n- **Limitación técnica de escala:** {metrics.get('scale_note', 'Disparidad de resolución entre imágenes.')}"
        )

    quality_notes = metrics.get("quality_warnings") or []
    quality_block = (
        "\n- **Observaciones de calidad fotográfica:** " + "; ".join(str(q) for q in quality_notes)
        if quality_notes
        else ""
    )

    anamnesis_lines = []
    if anamnesis and anamnesis.chilean_expressions_normalized:
        anamnesis_lines.append(
            "- Hallazgos clínicos referidos en anamnesis: "
            + "; ".join(anamnesis.chilean_expressions_normalized)
        )
    if anamnesis and anamnesis.high_risk_context_flags:
        anamnesis_lines.append(
            "- Factores de riesgo y antecedentes: " + "; ".join(anamnesis.high_risk_context_flags)
        )
    contradictions = getattr(anamnesis, "contradiction_alerts", None) if anamnesis else None
    if contradictions:
        anamnesis_lines.append(
            "- Discrepancia clínica paciente vs. medición objetiva: " + "; ".join(contradictions)
        )
    anamnesis_block = "\n".join(anamnesis_lines) if anamnesis_lines else "- Sin síntomas adicionales referidos."

    rules_str = "; ".join(triage_obj.triggered_rules) if triage_obj.triggered_rules else "Sin criterios de alarma"
    clean_guidelines = _clean_guidelines_for_clinical_prompt(guidelines_context)
    hair_note = (
        "Se aplicó filtrado previo de artefactos pilosos en las fotografías."
        if (metrics.get("hair_removed_c1_percent", 0.0) or metrics.get("hair_removed_c2_percent", 0.0))
        else "Sin interferencia pilosa significativa."
    )

    prompt = f"""Eres un dermatólogo especialista en dermatoscopia digital y oncología cutánea. Redacta un informe clínico comparativo claro y accionable entre dos controles fotográficos basándote estrictamente en la morfometría ABCDE, la anamnesis y las guías clínicas MINSAL / Consenso Chileno de Melanoma.

### Antecedentes de la Consulta:
- Código de Ficha: {study_code}
- Localización Anatómica: {anatomical_site}
- Intervalo entre Controles: {control_interval}
{anamnesis_block}

### Morfometría Comparativa ABCDE (Control Basal vs. Control Actual):
- Variación de Superficie (Δ Área): {metrics.get('delta_area_percent')}% (Basal: {metrics.get('control_1_area')} px² | Actual: {metrics.get('control_2_area')} px²)
- Regularidad de Bordes (Índice de circularidad 0–1): Basal {metrics.get('control_1_circularity')} | Actual {metrics.get('control_2_circularity')} (Δ {metrics.get('delta_circularity')})
- Asimetría Axial (0–1): Basal {metrics.get('control_1_asymmetry', 0.0)} | Actual {metrics.get('control_2_asymmetry', 0.0)} (Δ {metrics.get('delta_asymmetry', 0.0)})
- Coloración / Heterogeneidad Cromática: Índice actual {metrics.get('control_2_color_dispersion', 0.0)} (Policromía sospechosa: {metrics.get('polychromy_warning', False)})
- Artefactos pilosos: {hair_note}{scale_note}{quality_block}

### Clasificación de Prioridad Clínica Obligatoria:
- Nivel de Prioridad: {triage_obj.priority_label}
- Puntaje Escala de 7 Puntos de Glasgow: {triage_obj.glasgow_score} puntos (umbral de derivación urgente >= 3)
- Plazo Máximo de Atención Especializada: {triage_obj.max_response_time}
- Criterios Clínicos Activados: {rules_str}

### Referencias Clínicas Oficiales (MINSAL / Consenso Melanoma / Derivación Dermatológica):
{clean_guidelines}

### Instrucciones de Redacción Médica:
1. Resume la evolución clínica ABCDE integrando localización anatómica ({anatomical_site}), intervalo ({control_interval}) y síntomas de la anamnesis.
2. Contrasta los cambios y valores absolutos (no confundas la variación Δ de circularidad con el índice actual) frente a las guías clínicas MINSAL, el Consenso de Melanoma y la Escala de 7 Puntos de Glasgow ({triage_obj.glasgow_score} pts).
3. Emite una conclusión clínica preliminar y conducta sugerida estrictamente coherente con {triage_obj.level_code} y el plazo {triage_obj.max_response_time} (nunca disminuyas el nivel de prioridad asignado).
4. Si existen observaciones de escala, desenfoque o exposición, menciónalas brevemente como limitaciones fotográficas a validar en dermatoscopia presencial.
5. Usa formato Markdown limpio con secciones numeradas y viñetas, tono médico formal y sin emojis.
6. IMPORTANTE — Lenguaje puramente clínico: NO menciones software, algoritmos ni arquitectura informática en el informe (evita palabras como OpenCV, DullRazor, CIE LAB, RAG, KB1, KB2, Edge, LLM, Azure, GCP o códigos internos de sistema).
"""

    return {
        "messages": [
            {
                "role": "system",
                "content": (
                    "Eres un médico dermatólogo experto en dermatoscopia digital, "
                    "morfometría lesional ABCDE y oncología cutánea. Redactas informes clínicos "
                    "formales exclusivamente en terminología médica, sin jerga informática."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.25,
        "max_tokens": 1500,
    }


def _adapt_payload_for_azure_deployment(payload: Dict[str, Any], deployment: str) -> Dict[str, Any]:
    """
    Adapta el payload Chat Completions para compatibilidad con modelos GPT-5.x / o-series:
    - Reemplaza `max_tokens` por `max_completion_tokens` (con margen >= 2048 para razonamiento).
    - Omite `temperature` personalizada en modelos de razonamiento GPT-5.x / o-series.
    - Usa `reasoning_effort = 'low'` para mantener baja latencia clínica interactiva.
    """
    body = dict(payload)
    dep_lower = deployment.lower()
    is_gpt5_or_reasoning = dep_lower.startswith(("gpt-5", "o1", "o3", "o4"))

    if is_gpt5_or_reasoning:
        req_tokens = int(body.pop("max_tokens", body.get("max_completion_tokens", 1500)))
        body["max_completion_tokens"] = max(req_tokens, 2048)
        body.pop("temperature", None)
        body.setdefault("reasoning_effort", "low")
    return body


async def call_azure_openai(payload: Dict[str, Any], timeout_sec: Optional[float] = None) -> str:
    """
    Anillo 1: Invoca Azure AI Foundry (gpt-5.5 / gpt-oss-120b / gpt-4o) de forma stateless.
    Soporta tanto el formato moderno Foundry OpenAI v1 (`/openai/v1/chat/completions` + `model`)
    como el formato clásico Azure OpenAI (`/openai/deployments/{deployment}/chat/completions`).
    Lanza excepción explícita ante fallo o falta de credenciales.
    """
    settings = get_settings()
    api_key, _ = resolve_azure_api_key(settings)

    if not settings.azure_openai_endpoint or not api_key:
        raise RuntimeError("Credenciales de Azure OpenAI no configuradas.")

    azure_base = settings.azure_openai_endpoint.rstrip("/")
    adapted_payload = _adapt_payload_for_azure_deployment(payload, settings.azure_openai_deployment)

    if azure_base.endswith("/openai/v1") or azure_base.endswith("/v1"):
        azure_url = f"{azure_base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "api-key": api_key,
            "Content-Type": "application/json",
        }
        adapted_payload["model"] = settings.azure_openai_deployment
    else:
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
        res = await client.post(azure_url, headers=headers, json=adapted_payload)
        res.raise_for_status()
        data = res.json()
        msg = data["choices"][0]["message"]
        content = msg.get("content") or msg.get("reasoning_content") or ""
        if not content.strip():
            raise ValueError("Azure OpenAI devolvió una respuesta vacía.")
        return content


def _openai_payload_to_gemini(payload: Dict[str, Any], force_json: bool = False) -> Dict[str, Any]:
    """Traduce un payload estilo OpenAI Chat Completions al formato nativo de Gemini/Vertex AI."""
    messages = payload.get("messages") or []
    system_parts: List[str] = []
    contents: List[Dict[str, Any]] = []

    for msg in messages:
        role = msg.get("role", "user")
        text = str(msg.get("content", ""))
        if role == "system":
            system_parts.append(text)
        else:
            gemini_role = "model" if role == "assistant" else "user"
            contents.append({"role": gemini_role, "parts": [{"text": text}]})

    # Los modelos Gemini 3 con razonamiento interno soportan thinkingLevel MINIMAL para baja latencia clínica (~3s)
    requested_tokens = int(payload.get("max_tokens", 1500))
    gen_config: Dict[str, Any] = {
        "temperature": float(payload.get("temperature", 0.25)),
        "maxOutputTokens": max(requested_tokens, 2048),
        "thinkingConfig": {"thinkingLevel": "MINIMAL"},
    }
    if force_json:
        gen_config["responseMimeType"] = "application/json"

    body: Dict[str, Any] = {
        "contents": contents,
        "generationConfig": gen_config,
    }
    if system_parts:
        body["systemInstruction"] = {"parts": [{"text": "\n".join(system_parts)}]}
    return body


async def call_gcp_gemini(
    payload: Dict[str, Any],
    timeout_sec: Optional[float] = None,
    force_json: bool = False,
) -> str:
    """
    Anillo 2 / Auditor Cruzado (Plan C): Invoca Gemini 2.5 Flash en Google Cloud.
    Prioriza Vertex AI con IAM Service Account / ADC (usando créditos GCP directamente)
    y soporta GEMINI_API_KEY como alternativa.
    """
    settings = get_settings()
    timeout = timeout_sec if timeout_sec is not None else settings.gcp_timeout_sec
    gemini_body = _openai_payload_to_gemini(payload, force_json=force_json)

    url: Optional[str] = None
    headers: Dict[str, str] = {"Content-Type": "application/json"}

    # Modo 1: Vertex AI con créditos GCP (IAM / ADC)
    if settings.gcp_project_id:
        token = await get_gcp_access_token()
        if token:
            loc = settings.gcp_vertex_location
            if loc == "global":
                base = "https://aiplatform.googleapis.com"
            else:
                base = f"https://{loc}-aiplatform.googleapis.com"
            url = (
                f"{base}/v1/projects/{settings.gcp_project_id}/locations/{loc}"
                f"/publishers/google/models/{settings.gcp_gemini_model}:generateContent"
            )
            headers["Authorization"] = f"Bearer {token}"

    # Modo 2: Google AI Studio API Key (si ADC no estuvo disponible o se configuró llave directa)
    if url is None and settings.gemini_api_key:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gcp_gemini_model}:generateContent?key={settings.gemini_api_key.strip()}"
        )

    if url is None:
        raise RuntimeError(
            "GCP Gemini no configurado (requiere GCP_PROJECT_ID + ADC o GEMINI_API_KEY)."
        )

    async with httpx.AsyncClient(timeout=timeout) as client:
        res = await client.post(url, headers=headers, json=gemini_body)
        res.raise_for_status()
        data = res.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("GCP Gemini devolvió respuesta sin candidatos.")
        parts = candidates[0].get("content", {}).get("parts") or []
        visible_parts = [str(p.get("text", "")) for p in parts if not p.get("thought")]
        text = "".join(visible_parts).strip()
        if not text:
            raise ValueError("GCP Gemini devolvió texto vacío.")
        return text


async def audit_clinical_report_cross_cloud(
    primary_report: str,
    metrics: Dict[str, Any],
    triage: TriageAssessment,
    guidelines_context: str = "",
) -> CrossCloudAuditResult:
    """
    Agente Nivel 3 (Plan C): Doble Lectura Independiente Cross-Cloud.
    Solo se ejecuta cuando el triage determinista es Nivel 1 Rojo y el informe provino
    de Azure AI Foundry, utilizando GCP Vertex AI Gemini 3 Flash para verificar ausencia
    de alucinaciones numéricas, apego a KB1+KB2 (MINSAL/Melanoma) y urgencia <= 48-72h.
    """
    azure_model = get_settings().azure_openai_deployment
    kb_section = (
        f"\n### Evidencia Clínica Oficial de Referencia (KB1 + KB2 — MINSAL/Consenso Melanoma):\n"
        f"{guidelines_context[:1800]}\n"
        if guidelines_context.strip()
        else ""
    )
    audit_prompt = f"""Eres un dermatólogo oncólogo auditor independiente (Segunda Lectura Cross-Cloud).
Evalúa si el siguiente informe redactado por otro sistema de IA ({azure_model}) es fiel a las métricas reales, a la evidencia KB1+KB2 y al protocolo {triage.protocol_version}.

### Métricas Reales (OpenCV):
- Δ Área: {metrics.get('delta_area_percent')}% (Basal: {metrics.get('control_1_area')} px² -> Actual: {metrics.get('control_2_area')} px²)
- Circularidad: Basal {metrics.get('control_1_circularity')} -> Actual {metrics.get('control_2_circularity')} (Δ Circularidad: {metrics.get('delta_circularity')})
- Asimetría Axial: Basal {metrics.get('control_1_asymmetry', 0.0)} -> Actual {metrics.get('control_2_asymmetry', 0.0)} | Policromía: {metrics.get('polychromy_warning', False)}
- Escala 7 Puntos de Glasgow: {triage.glasgow_score} pts | Triage Determinista Obligatorio: {triage.priority_label} | Plazo: {triage.max_response_time}
- Reglas activadas: {'; '.join(triage.triggered_rules)}{kb_section}

### Informe Completo a Auditar:
{primary_report[:8000]}

Responde EXCLUSIVAMENTE un JSON válido con esta estructura:
{{
  "concordance_score": <entero 0 a 100>,
  "audit_passed": <true o false>,
  "discrepancies": [<lista de strings vacia si no hay errores; lista de errores si alucino cifras o subestimo urgencia>],
  "summary": "<resumen clinico en 1 frase sobre concordancia entre Azure {azure_model} y auditoria GCP>"
}}"""

    payload = {
        "messages": [
            {
                "role": "system",
                "content": "Eres un auditor clínico estricto de seguridad del paciente. Responde solo JSON.",
            },
            {"role": "user", "content": audit_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 2048,
    }

    try:
        raw = await call_gcp_gemini(payload, timeout_sec=25.0, force_json=True)
        # Limpiar posibles fences Markdown si el modelo las agregó
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
        parsed = json.loads(cleaned)
        score = int(parsed.get("concordance_score", 90))
        score = max(0, min(100, score))
        discrepancies = [str(d) for d in (parsed.get("discrepancies") or [])]
        passed = bool(parsed.get("audit_passed", score >= 75 and len(discrepancies) == 0))
        summary = str(
            parsed.get("summary")
            or "Doble lectura independiente GCP completada sin discrepancias mayores."
        )
        return CrossCloudAuditResult(
            performed=True,
            auditor_provider="gcp_gemini",
            concordance_score=score,
            audit_passed=passed,
            discrepancies=discrepancies,
            summary=summary,
        )
    except Exception as exc:
        return CrossCloudAuditResult(
            performed=False,
            auditor_provider="gcp_gemini",
            concordance_score=None,
            audit_passed=None,
            discrepancies=[],
            summary=f"Doble lectura GCP omitida por disponibilidad/configuración: {exc}",
        )


async def call_lm_studio(payload: Dict[str, Any], timeout_sec: Optional[float] = None) -> str:
    """
    Anillo 3 / Nodo On-Premise GPU (Edge Local):
    Invoca LM Studio (:1234) y, si no está disponible, intenta automáticamente Ollama (:11434)
    mediante endpoint compatible OpenAI `/v1/chat/completions`.
    """
    settings = get_settings()
    timeout = timeout_sec if timeout_sec is not None else settings.lm_studio_timeout_sec
    errors: List[str] = []

    endpoints: List[tuple[str, str, Optional[str]]] = [
        ("LM Studio", settings.lm_studio_url, None),
    ]
    if settings.ollama_openai_url and settings.ollama_openai_url != settings.lm_studio_url:
        endpoints.append(("Ollama", settings.ollama_openai_url, settings.local_llm_model))

    async with httpx.AsyncClient(timeout=timeout) as client:
        for engine_name, url, default_model in endpoints:
            body = dict(payload)
            if default_model and not body.get("model"):
                body["model"] = default_model
            try:
                response = await client.post(url, json=body)
                response.raise_for_status()
                data = response.json()
                choice = data["choices"][0]["message"]
                content = choice.get("content") or choice.get("reasoning_content") or ""
                if not content.strip():
                    raise ValueError(f"{engine_name} devolvió una respuesta vacía.")
                return content
            except Exception as exc:
                errors.append(f"{engine_name} ({url}): {exc}")

    raise RuntimeError(" | ".join(errors))


def build_deterministic_fallback(
    metrics: Dict[str, Any],
    triage: Optional[TriageAssessment] = None,
    clinical_context: Optional[Dict[str, str]] = None,
    last_error: str = "",
) -> str:
    """
    Anillo 4 (Determinista): reporte clínico estructurado 100% determinista
    basado en OpenCV y PROT-DERMA-2026-V2 cuando ninguna nube ni LM Studio responde.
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
        "> Los motores de inferencia generativa (Azure AI Foundry, GCP Vertex AI y LM Studio local) no "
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
    """Wrapper secuencial de alto nivel: Azure -> GCP Gemini -> LM Studio -> Respaldo Matemático."""
    triage_obj = triage or evaluate_clinical_triage(metrics)
    payload = build_clinical_prompt(metrics, guidelines_context, clinical_context, triage_obj)
    errors: List[str] = []

    try:
        content = await call_azure_openai(payload)
        return LLMInferenceResult(report=content, provider="azure_gpt4o", fallback_triggered=False, attempts=1)
    except Exception as exc:
        errors.append(f"Azure: {exc}")

    try:
        content = await call_gcp_gemini(payload)
        return LLMInferenceResult(
            report=content,
            provider="gcp_gemini",
            fallback_triggered=True,
            attempts=2,
            error_detail=" | ".join(errors),
        )
    except Exception as exc:
        errors.append(f"GCP: {exc}")

    try:
        content = await call_lm_studio(payload)
        return LLMInferenceResult(
            report=content,
            provider="lm_studio_local",
            fallback_triggered=True,
            attempts=3,
            error_detail=" | ".join(errors),
        )
    except Exception as exc:
        errors.append(f"LM Studio: {exc}")
        combined = " | ".join(errors)
        return LLMInferenceResult(
            report=build_deterministic_fallback(metrics, triage_obj, clinical_context, combined),
            provider="math_fallback",
            fallback_triggered=True,
            attempts=3,
            error_detail=combined,
        )
