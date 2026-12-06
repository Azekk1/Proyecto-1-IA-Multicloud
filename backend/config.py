"""
Configuración centralizada y gestión segura de secretos para DermaGuard AI (Plan C Multi-Cloud).
- Microsoft Azure (eastus2): AI Foundry (gpt-5.5 + text-embedding-3-small) + Azure AI Search (KB1 + KB2) + Key Vault opcional.
- Google Cloud Platform (Santiago southamerica-west1): Firestore, GCS WORM (KMS), GCS KB Mirror, Vertex AI Gemini 3 Flash.
- Edge Local: OpenCV (DullRazor + CIE LAB) + ChromaDB Mirror + LM Studio (contingencia offline).
"""

import asyncio
import base64
import importlib
import logging
import os
import time
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")

logger = logging.getLogger("DermaGuard.Config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Nube 1: Microsoft Azure (Inferencia Primaria Stateless + AI Search RAG + Key Vault) ---
    azure_openai_endpoint: Optional[str] = None
    azure_openai_api_key: Optional[str] = None
    azure_openai_deployment: str = "gpt-5.5"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_api_version: str = "2025-04-01-preview"
    azure_search_endpoint: Optional[str] = None
    azure_search_api_key: Optional[str] = None
    azure_search_api_version: str = "2024-07-01"
    azure_search_kb1_index: str = "kb-criterios-clinicos"
    azure_search_kb2_index: str = "kb-protocolos-triage"
    azure_kb_storage_account: Optional[str] = None
    azure_key_vault_url: Optional[str] = None
    azure_key_vault_secret_name: str = "AZURE-OPENAI-API-KEY"

    # --- Nube 2: Google Cloud Platform (Santiago southamerica-west1 + Vertex AI) ---
    gcp_project_id: Optional[str] = None
    gcp_location: str = "southamerica-west1"  # Santiago de Chile (Firestore / GCS / KMS)
    gcp_vertex_location: str = "global"  # Endpoint Vertex AI Gemini 3 Flash
    gcp_gemini_model: str = "gemini-3-flash-preview"
    gemini_api_key: Optional[str] = None  # Opcional: Google AI Studio si no se usa Vertex ADC
    gcp_firestore_database: str = "(default)"
    gcp_forensic_bucket: Optional[str] = None
    gcp_clinical_kb_bucket: Optional[str] = None
    google_application_credentials: Optional[str] = None

    # Plan C — Activadores Multi-Cloud, Observabilidad Cloud, Secret Manager y Chaos Mode
    enable_cross_cloud_double_read: bool = True  # Doble lectura GCP solo en Nivel 1 Rojo
    enable_cross_cloud_audit: bool = True  # Replicación forense SHA-256 + FHIR a Santiago
    enable_gcp_cloud_logging: bool = True  # Envío de logs estructurados INFO/WARNING/ERROR a Cloud Logging
    enable_gcp_secret_manager: bool = True  # Resolución de secretos en runtime vía SA mínimo privilegio
    gcp_secret_azure_openai_key: str = "dermaguard-azure-openai-key"
    gcp_secret_edge_api_key: str = "dermaguard-edge-api-key"
    enable_chaos_mode: bool = True  # Permite simular caídas de nube en vivo

    # --- Capa Edge: Contingencia Local / On-Premise GPU (LM Studio :1234 / Ollama :11434) ---
    lm_studio_url: str = "http://127.0.0.1:1234/v1/chat/completions"
    ollama_openai_url: str = "http://127.0.0.1:11434/v1/chat/completions"
    local_llm_model: str = "qwen2.5-14b-instruct"
    default_routing_mode: str = "plan_c"  # "plan_c" | "finops_hybrid"

    # --- RAG ---
    rag_embedding_provider: str = "local"  # "local" | "azure"

    # --- Seguridad API ---
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    dermaguard_api_key: Optional[str] = None
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB por imagen
    rate_limit_per_minute: int = 30

    # --- Políticas de resiliencia y timeouts ---
    azure_timeout_sec: float = 45.0
    gcp_timeout_sec: float = 35.0
    lm_studio_timeout_sec: float = 30.0
    agent_timeout_sec: float = 15.0
    llm_max_retries: int = 3
    llm_retry_base_delay_sec: float = 0.8

    def get_allowed_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return [o for o in origins if o != "*"] or ["http://localhost:5173"]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


_KEY_VAULT_CACHE: Optional[Tuple[Optional[str], str]] = None


def reset_secret_cache() -> None:
    """Limpia caché de secretos (útil para tests y rotación en caliente)."""
    global _KEY_VAULT_CACHE
    _KEY_VAULT_CACHE = None


def access_gcp_secret_sync(
    secret_id: str,
    settings: Optional[Settings] = None,
) -> Tuple[Optional[str], Dict[str, Any]]:
    """
    Lee una versión de secreto en GCP Secret Manager (Santiago southamerica-west1)
    mediante OAuth2 Bearer de la Service Account de mínimo privilegio (`dermaguard-edge-sync`).
    Nunca registra ni expone el valor del secreto en logs ni metadatos.
    """
    cfg = settings or get_settings()
    t0 = time.perf_counter()

    if not cfg.gcp_project_id:
        return None, {
            "secret_id": secret_id,
            "authorized": False,
            "http_status": None,
            "detail": "GCP_PROJECT_ID no configurado.",
            "latency_ms": 0.0,
        }

    token = _get_gcp_access_token_sync()
    if not token:
        return None, {
            "secret_id": secret_id,
            "authorized": False,
            "http_status": None,
            "detail": "Token OAuth2 GCP no disponible.",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    url = (
        f"https://secretmanager.googleapis.com/v1/projects/{cfg.gcp_project_id}"
        f"/secrets/{secret_id}/versions/latest:access"
    )
    try:
        res = httpx.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=8.0,
        )
        dt_ms = round((time.perf_counter() - t0) * 1000, 2)
        if res.status_code == 200:
            body = res.json()
            encoded = (body.get("payload") or {}).get("data") or ""
            decoded = base64.b64decode(encoded).decode("utf-8").strip()
            return (
                decoded if decoded else None,
                {
                    "secret_id": secret_id,
                    "authorized": True,
                    "http_status": 200,
                    "resource_name": body.get("name"),
                    "region": cfg.gcp_location,
                    "latency_ms": dt_ms,
                    "detail": "Acceso autorizado por IAM Least Privilege (secretmanager.secretAccessor).",
                },
            )
        return None, {
            "secret_id": secret_id,
            "authorized": False,
            "http_status": res.status_code,
            "region": cfg.gcp_location,
            "latency_ms": dt_ms,
            "detail": f"HTTP {res.status_code}: {res.text[:180]}",
        }
    except Exception as exc:
        dt_ms = round((time.perf_counter() - t0) * 1000, 2)
        return None, {
            "secret_id": secret_id,
            "authorized": False,
            "http_status": None,
            "region": cfg.gcp_location,
            "latency_ms": dt_ms,
            "detail": str(exc)[:180],
        }


def resolve_azure_api_key(settings: Optional[Settings] = None) -> Tuple[Optional[str], str]:
    """
    Resuelve la API Key de Azure OpenAI priorizando gestores de secretos cloud:
    1) Azure Key Vault (si AZURE_KEY_VAULT_URL está configurado).
    2) GCP Secret Manager en Santiago (si ENABLE_GCP_SECRET_MANAGER + GCP_PROJECT_ID).
    3) Fallback controlado a variable de entorno / .env local.
    """
    global _KEY_VAULT_CACHE
    cfg = settings or get_settings()

    if _KEY_VAULT_CACHE is not None:
        return _KEY_VAULT_CACHE

    if cfg.azure_key_vault_url:
        try:
            azure_identity = importlib.import_module("azure.identity")
            azure_kv = importlib.import_module("azure.keyvault.secrets")

            credential = azure_identity.DefaultAzureCredential()
            client = azure_kv.SecretClient(vault_url=cfg.azure_key_vault_url, credential=credential)
            secret = client.get_secret(cfg.azure_key_vault_secret_name)
            if secret and secret.value:
                logger.info("Secreto Azure OpenAI resuelto desde Azure Key Vault.")
                _KEY_VAULT_CACHE = (secret.value, "azure_key_vault")
                return _KEY_VAULT_CACHE
        except Exception as exc:
            logger.warning(
                "No fue posible leer secreto desde Azure Key Vault (%s). "
                "Evaluando siguiente gestor de secretos.",
                exc,
            )

    if cfg.enable_gcp_secret_manager and cfg.gcp_project_id and cfg.gcp_secret_azure_openai_key:
        gcp_secret_val, meta = access_gcp_secret_sync(cfg.gcp_secret_azure_openai_key, cfg)
        if gcp_secret_val:
            logger.info(
                "Secreto Azure OpenAI resuelto en runtime desde GCP Secret Manager (%s) en %sms.",
                meta.get("resource_name", cfg.gcp_secret_azure_openai_key),
                meta.get("latency_ms", 0.0),
            )
            _KEY_VAULT_CACHE = (gcp_secret_val, "gcp_secret_manager")
            return _KEY_VAULT_CACHE
        logger.warning(
            "GCP Secret Manager no retornó el secreto %s (%s). Aplicando fallback local.",
            cfg.gcp_secret_azure_openai_key,
            meta.get("detail", "sin detalle"),
        )

    if cfg.azure_openai_api_key and cfg.azure_openai_api_key.strip():
        _KEY_VAULT_CACHE = (cfg.azure_openai_api_key.strip(), "env_local")
        return _KEY_VAULT_CACHE

    _KEY_VAULT_CACHE = (None, "unconfigured")
    return _KEY_VAULT_CACHE


def _get_gcp_access_token_sync() -> Optional[str]:
    """
    Obtiene un token OAuth2 Bearer para GCP priorizando:
    1) Service Account Least-Privilege (GOOGLE_APPLICATION_CREDENTIALS en .env o entorno).
    2) Application Default Credentials (gcloud auth application-default login / Workload Identity).
    """
    try:
        google_req = importlib.import_module("google.auth.transport.requests")
        scopes = ["https://www.googleapis.com/auth/cloud-platform"]
        cfg = get_settings()

        sa_path = cfg.google_application_credentials or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        if sa_path:
            resolved = sa_path if os.path.isabs(sa_path) else os.path.abspath(os.path.join(BASE_DIR, sa_path))
            if not os.path.exists(resolved):
                resolved_root = os.path.abspath(os.path.join(BASE_DIR, "..", sa_path))
                if os.path.exists(resolved_root):
                    resolved = resolved_root
            if os.path.exists(resolved):
                sa_mod = importlib.import_module("google.oauth2.service_account")
                credentials = sa_mod.Credentials.from_service_account_file(resolved, scopes=scopes)
                if not credentials.valid or not credentials.token:
                    credentials.refresh(google_req.Request())
                return str(credentials.token) if credentials.token else None

        google_auth = importlib.import_module("google.auth")
        credentials, _ = google_auth.default(scopes=scopes)
        if not credentials.valid or not credentials.token:
            credentials.refresh(google_req.Request())
        return str(credentials.token) if credentials.token else None
    except Exception as exc:
        logger.debug("GCP credenciales no disponibles en este entorno: %s", exc)
        return None


async def get_gcp_access_token() -> Optional[str]:
    """Versión asíncrona no bloqueante para obtener token Bearer de GCP."""
    return await asyncio.to_thread(_get_gcp_access_token_sync)


def probe_local_gpu_endpoint(settings: Optional[Settings] = None) -> Dict[str, Any]:
    """
    Sondea rápidamente (<0.35s) si existe un servidor LLM On-Premise activo en
    LM Studio (:1234) u Ollama (:11434) para enrutamiento híbrido FinOps / contingencia WAN Off.
    """
    cfg = settings or get_settings()
    candidates = [
        ("lm_studio", cfg.lm_studio_url),
        ("ollama", cfg.ollama_openai_url),
    ]
    for name, chat_url in candidates:
        if not chat_url:
            continue
        models_url = chat_url.replace("/chat/completions", "/models")
        try:
            res = httpx.get(models_url, timeout=0.35)
            if res.status_code == 200:
                body = res.json()
                models = [m.get("id") for m in (body.get("data") or []) if isinstance(m, dict) and m.get("id")]
                return {
                    "reachable": True,
                    "engine": name,
                    "active_url": chat_url,
                    "loaded_models": models[:5],
                }
        except Exception:
            continue
    return {
        "reachable": False,
        "engine": "none",
        "active_url": cfg.lm_studio_url,
        "loaded_models": [],
    }


def get_cloud_readiness(settings: Optional[Settings] = None) -> Dict[str, Any]:
    """Resume el estado de configuración de cada capa Multi-Cloud + Edge (sin exponer secretos)."""
    cfg = settings or get_settings()
    azure_key, azure_secret_source = resolve_azure_api_key(cfg)
    azure_ready = bool(cfg.azure_openai_endpoint and azure_key)
    azure_search_ready = bool(cfg.azure_search_endpoint and cfg.azure_search_api_key)
    gcp_gemini_ready = bool(cfg.gemini_api_key or cfg.gcp_project_id)
    gcp_forensic_ready = bool(cfg.gcp_project_id and cfg.enable_cross_cloud_audit)
    local_gpu = probe_local_gpu_endpoint(cfg)

    return {
        "architecture_plan": "Plan C + FinOps Híbrido — Edge GPU On-Premise + Microsoft Azure + Google Cloud (Santiago southamerica-west1)",
        "default_routing_mode": cfg.default_routing_mode,
        "layers": {
            "edge_local": {
                "configured": True,
                "role": "Visión CIE LAB ΔE76 (Zero Biometric Leakage) + ChromaDB Mirror + On-Premise GPU (LM Studio / Ollama)",
                "lm_studio_url": cfg.lm_studio_url,
                "ollama_openai_url": cfg.ollama_openai_url,
                "local_gpu_reachable": local_gpu["reachable"],
                "local_endpoint_active": local_gpu["active_url"] if local_gpu["reachable"] else None,
                "local_engine": local_gpu["engine"],
                "local_loaded_models": local_gpu["loaded_models"],
                "hardware_profile": "Edge On-Premise GPU (OpenAI-compatible :1234 / :11434)",
            },
            "azure_foundry": {
                "configured": azure_ready,
                "deployment": cfg.azure_openai_deployment,
                "secret_source": azure_secret_source,
                "ai_search_configured": azure_search_ready,
                "ai_search_indexes": [cfg.azure_search_kb1_index, cfg.azure_search_kb2_index],
                "role": "Inferencia Clínica Primaria Stateless (GPT-5.5) + RAG Híbrido Azure AI Search (KB1 + KB2)",
            },
            "gcp_vertex_gemini": {
                "configured": gcp_gemini_ready,
                "model": cfg.gcp_gemini_model,
                "auth_mode": "vertex_adc" if cfg.gcp_project_id and not cfg.gemini_api_key else ("gemini_api_key" if cfg.gemini_api_key else "unconfigured"),
                "double_read_level1_enabled": cfg.enable_cross_cloud_double_read,
                "role": "Failover Activo Multi-Cloud + Doble Lectura Independiente con KB1+KB2 en Nivel 1 Rojo",
            },
            "gcp_forensic_santiago": {
                "configured": gcp_forensic_ready,
                "project_id": cfg.gcp_project_id,
                "region": cfg.gcp_location,
                "firestore_database": cfg.gcp_firestore_database,
                "forensic_worm_bucket": cfg.gcp_forensic_bucket,
                "clinical_kb_mirror_bucket": cfg.gcp_clinical_kb_bucket,
                "cloud_logging_enabled": cfg.enable_gcp_cloud_logging,
                "secret_manager_enabled": cfg.enable_gcp_secret_manager,
                "role": "Residencia de Datos en Chile (Firestore + GCS WORM KMS + Cloud Logging + Secret Manager)",
            },
        },
        "chaos_mode_enabled": cfg.enable_chaos_mode,
    }
