from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_SECRET = "local-development-only-secret"


class Settings(BaseSettings):
    """All runtime configuration. Values come from the environment or backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["local", "test", "production"] = "local"
    database_url: str = "postgresql+psycopg://cardmetric:cardmetric@localhost:5433/cardmetric"
    secret_key: SecretStr = SecretStr(INSECURE_SECRET)
    public_web_url: str = "http://localhost:3000"
    allowed_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    trust_proxy_headers: bool = False
    rate_limit_enabled: bool = True
    log_level: str = "INFO"

    user_session_days: int = 14
    admin_session_hours: int = 8
    db_pool_size: int = 10

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_starttls: bool = True
    mail_from: str = "CardMetric <no-reply@cardmetric.local>"

    storage_dir: str = "./storage"
    receipt_ocr_enabled: bool = True
    receipt_max_bytes: int = 5 * 1024 * 1024
    source_max_bytes: int = 10 * 1024 * 1024

    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    llm_timeout_seconds: int = 30

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def mail_configured(self) -> bool:
        return bool(self.smtp_host)

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url and self.llm_model)

    @model_validator(mode="after")
    def refuse_unsafe_production(self) -> "Settings":
        if not self.is_production:
            return self
        problems = []
        secret = self.secret_key.get_secret_value()
        if secret == INSECURE_SECRET or len(secret) < 32:
            problems.append("SECRET_KEY must be a random value of at least 32 characters")
        if not self.public_web_url.startswith("https://"):
            problems.append("PUBLIC_WEB_URL must use https")
        if any(not origin.startswith("https://") for origin in self.allowed_origins):
            problems.append("ALLOWED_ORIGINS must use https")
        if not self.mail_configured:
            problems.append("SMTP_HOST is required to send verification email")
        if problems:
            raise ValueError("; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
