"""
Configuración centralizada y gestión segura de secretos para DermaGuard AI.
Soporta Azure Key Vault (opcional mediante DefaultAzureCredential) con fallback a .env local.
"""

import logging
import os
from functools import lru_cache
from typing import List, Optional, Tuple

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

    # Azure AI Foundry / Azure OpenAI
    azure_openai_endpoint: Optional[str] = None
    azure_openai_api_key: Optional[str] = None
    azure_openai_deployment: str = "gpt-4o"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_api_version: str = "2024-08-01-preview"

    # Azure Key Vault (opcional en producción cloud)
    azure_key_vault_url: Optional[str] = None
    azure_key_vault_secret_name: str = "AZURE-OPENAI-API-KEY"

    # Contingencia local (LM Studio)
    lm_studio_url: str = "http://127.0.0.1:1234/v1/chat/completions"

    # RAG
    rag_embedding_provider: str = "local"  # "local" | "azure"

    # Seguridad API
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    dermaguard_api_key: Optional[str] = None
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB por imagen
    rate_limit_per_minute: int = 30

    # Políticas de resiliencia y timeouts
    azure_timeout_sec: float = 45.0
    lm_studio_timeout_sec: float = 30.0
    agent_timeout_sec: float = 15.0
    llm_max_retries: int = 3
    llm_retry_base_delay_sec: float = 0.8

    def get_allowed_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        # Evitar wildcard inseguro si se habilitan credenciales
        return [o for o in origins if o != "*"] or ["http://localhost:5173"]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


_KEY_VAULT_CACHE: Optional[Tuple[Optional[str], str]] = None


def reset_secret_cache() -> None:
    """Limpia caché de secretos (útil para tests y rotación en caliente)."""
    global _KEY_VAULT_CACHE
    _KEY_VAULT_CACHE = None


def resolve_azure_api_key(settings: Optional[Settings] = None) -> Tuple[Optional[str], str]:
    """
    Resuelve la API Key de Azure OpenAI priorizando Azure Key Vault si está configurado,
    con fallback controlado a variables de entorno / .env local.

    Retorna: (api_key, secret_source) donde secret_source es:
      - 'azure_key_vault'
      - 'env_local'
      - 'unconfigured'
    """
    global _KEY_VAULT_CACHE
    cfg = settings or get_settings()

    if _KEY_VAULT_CACHE is not None:
        return _KEY_VAULT_CACHE

    if cfg.azure_key_vault_url:
        try:
            import importlib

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
                "Aplicando fallback a variable de entorno local.",
                exc,
            )

    if cfg.azure_openai_api_key and cfg.azure_openai_api_key.strip():
        _KEY_VAULT_CACHE = (cfg.azure_openai_api_key.strip(), "env_local")
        return _KEY_VAULT_CACHE

    _KEY_VAULT_CACHE = (None, "unconfigured")
    return _KEY_VAULT_CACHE
