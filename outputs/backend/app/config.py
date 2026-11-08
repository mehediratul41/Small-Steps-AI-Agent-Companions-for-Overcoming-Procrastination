from datetime import UTC, datetime
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .study import StudyInstrument


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_mode: Literal["development"] = "development"
    database_url: str = "sqlite:///./data/small_steps.db"
    ai_provider: Literal["mock", "gemini"] = "mock"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    cors_origins: list[str] = ["http://127.0.0.1:8787", "http://localhost:8787"]
    protocol_version: str = "development-v1"
    consent_version: str = "demo-consent-v1"
    account_enrollment: bool = True
    token_ttl_days: int = 7
    ai_requests_per_hour: int = 30
    study_start: datetime | None = None
    study_compressed: bool = False
    study_instrument: StudyInstrument | None = None

    @model_validator(mode="after")
    def validate_configuration(self):
        if self.study_start is not None:
            if self.study_start.tzinfo is None:
                raise ValueError("STUDY_START requires a timezone offset")
            if self.ai_provider != "mock":
                raise ValueError("The synthetic study requires the mock provider")
            if len(self.protocol_version) > 80 or not self.protocol_version:
                raise ValueError("Study protocol versions must be 1–80 characters")
            self.study_start = self.study_start.astimezone(UTC)
        if self.ai_provider == "gemini" and (
            not self.gemini_api_key.get_secret_value() or not self.gemini_model.strip()
        ):
            raise ValueError("Gemini requires GEMINI_API_KEY and GEMINI_MODEL")
        if not 1 <= self.token_ttl_days <= 90:
            raise ValueError("TOKEN_TTL_DAYS must be between 1 and 90")
        if not 1 <= self.ai_requests_per_hour <= 1000:
            raise ValueError("AI_REQUESTS_PER_HOUR must be between 1 and 1000")
        return self
