from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    MODEL_DIR: Path = SERVICE_DIR / "app" / "models"
    PORT: int = 7860
    ML_SERVICE_API_KEY: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file=str(SERVICE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
