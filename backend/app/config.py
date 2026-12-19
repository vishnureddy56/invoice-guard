"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized settings for the InvoiceGuard backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "InvoiceGuard API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    debug: bool = True

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Google Gemini API configuration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Persistence & private storage
    database_path: str = "./invoiceguard.db"
    private_storage_dir: str = "./storage"

    # Validation & verification thresholds
    max_upload_size_mb: int = 15
    confidence_review_threshold: float = 0.80
    math_tolerance: float = 0.02

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        if self.is_production and "*" in origins:
            raise ValueError("Wildcard '*' CORS_ORIGINS is not allowed in production.")
        return origins

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def database_file_path(self) -> Path:
        return Path(self.database_path).resolve()

    @property
    def storage_path(self) -> Path:
        return Path(self.private_storage_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
