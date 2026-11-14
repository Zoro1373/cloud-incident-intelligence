"""Core application configuration using Pydantic Settings.

Ensures strict typing, environment variable loading, and SecretStr masking for sensitive credentials.
"""

from typing import List
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # Project metadata
    PROJECT_NAME: str = "Cloud Infrastructure Incident Intelligence & Autonomous Recovery System"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "dev"
    LOG_LEVEL: str = "INFO"

    # CORS configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ]

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://app_user:app_password@localhost:5432/incident_db"
    AUDIT_DATABASE_URL: str = "postgresql+asyncpg://audit_writer:audit_password@localhost:5432/incident_db"

    # Hindsight Persistent Memory
    HINDSIGHT_BASE_URL: str = "https://api.hindsight.vectorize.io"
    HINDSIGHT_API_KEY: SecretStr = SecretStr("hs_live_placeholder_key_for_development")
    HINDSIGHT_BANK_VERIFIED: str = "iir-verified"
    HINDSIGHT_BANK_INVESTIGATIONS: str = "iir-investigations"
    HINDSIGHT_BANK_ID: str = "iir-verified"

    # LLM Settings
    LLM_PROVIDER: str = "gemini"
    LLM_MODEL: str = "gemini-1.5-pro"
    LLM_API_KEY: SecretStr = SecretStr("AIzaSyPlaceholderKeyForDevelopmentOnly_35c")

    # Security & Tokens
    SUPERVISOR_SIGNING_KEY: SecretStr = SecretStr("dev_supervisor_signing_key_secret_256bit_placeholder_hex")
    JWT_SECRET: SecretStr = SecretStr("dev_jwt_secret_key_change_me_in_production_min_32_chars")

    # Kubernetes Access
    KUBECONFIG_READONLY: str = "/etc/kube/readonly.kubeconfig"
    KUBECONFIG_EXECUTOR: str = "/etc/kube/executor.kubeconfig"

    @property
    def is_hindsight_configured(self) -> bool:
        """Check if a non-placeholder Hindsight API key is configured."""
        val = self.HINDSIGHT_API_KEY.get_secret_value()
        return bool(val and not val.startswith("hs_live_placeholder"))

    @property
    def is_llm_configured(self) -> bool:
        """Check if a non-placeholder LLM API key is configured."""
        val = self.LLM_API_KEY.get_secret_value()
        return bool(val and not val.startswith("AIzaSyPlaceholder"))

    @property
    def is_supervisor_configured(self) -> bool:
        """Check if a non-placeholder supervisor signing key is configured."""
        val = self.SUPERVISOR_SIGNING_KEY.get_secret_value()
        return bool(val and not val.startswith("dev_supervisor_signing_key_secret"))


# Global singleton settings instance
settings = Settings()

