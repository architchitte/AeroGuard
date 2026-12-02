import json
import logging
import os
from pathlib import Path
from typing import List, Optional, Union
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE_PATH = BASE_DIR / ".env"


class Settings(BaseSettings):
    # Air Quality API (WAQI)
    REALTIME_AQI_API_KEY: Optional[str] = None
    REALTIME_WAQI_API_KEY: Optional[str] = None
    WAQI_BASE_URL: str = "https://api.waqi.info"
    WAQI_TIMEOUT_SECONDS: float = 10.0
    WAQI_MAX_RETRIES: int = 2
    WAQI_CACHE_TTL_SECONDS: int = 300
    WAQI_NATIONWIDE_CACHE_TTL_SECONDS: int = 600

    # AI Provider API (Groq)
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_TIMEOUT_SECONDS: float = 15.0
    GROQ_MAX_RETRIES: int = 2

    # Independent Hugging Face model inference service
    ML_SERVICE_URL: Optional[str] = None
    ML_SERVICE_API_KEY: Optional[str] = None
    ML_SERVICE_TIMEOUT_SECONDS: float = Field(default=300.0, gt=0)
    ML_SERVICE_CONNECT_TIMEOUT_SECONDS: float = Field(default=15.0, gt=0)

    @field_validator("ML_SERVICE_URL")
    @classmethod
    def validate_ml_service_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        url = value.strip().rstrip("/")
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("ML_SERVICE_URL must be an absolute HTTP or HTTPS URL.")
        return url

    # Security & Configuration
    SECRET_KEY: str = "default_insecure_secret_key"
    JWT_SECRET_KEY: str = "default_insecure_jwt_key"
    DATABASE_URL: str = "sqlite:///./aeroguard.db"
    DEBUG: bool = False

    # CORS Origins (Handles both JSON lists and comma-separated strings)
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, list):
            return [str(i).strip() for i in v if str(i).strip()]
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return []
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        return [str(i).strip() for i in parsed if str(i).strip()]
                except json.JSONDecodeError:
                    pass
            return [i.strip() for i in raw.split(",") if i.strip()]
        return []

    @property
    def waqi_api_key(self) -> Optional[str]:
        """Resolve WAQI API token from supported environment keys."""
        key = self.REALTIME_AQI_API_KEY or self.REALTIME_WAQI_API_KEY
        return key.strip() if isinstance(key, str) and key.strip() else None

    @property
    def groq_api_key(self) -> Optional[str]:
        """Resolve Groq API key cleanly."""
        key = self.GROQ_API_KEY
        return key.strip() if isinstance(key, str) and key.strip() else None

    # Operational Settings
    MODEL_CACHE_TIMEOUT: int = 3600
    LOG_LEVEL: str = "INFO"
    MAX_REQUEST_SIZE: int = 1048576  # 1MB default

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        protected_namespaces=(),
        extra="ignore",
    )


settings = Settings()


def setup_logging() -> None:
    """Configure centralized structured application logging."""
    level_name = (settings.LOG_LEVEL or "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        force=False,
    )
    # Reduce noisy third-party loggers while preserving warnings/errors
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
