"""Settings, read from environment variables (and `.env` for local development)."""
import os
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PLACEHOLDER_PREFIXES = ("dev-only", "replace-with", "change-me", "your-")
PLACEHOLDER_MARKERS = ("replace-with", "change-this", "changeme")
ENVIRONMENTS = ("development", "staging", "production")


class Settings(BaseSettings):
    app_name: str = "LegalShield API"
    # development: local machine. staging / production: deployed (strict secret checks).
    app_env: str = "development"
    database_url: str = "sqlite:///./legalshield.db"
    # Neon's direct (non-pooler) string, used only to create and migrate tables.
    database_url_unpooled: str | None = None
    # Create / upgrade tables and seed the statute records when the server starts.
    auto_init_db: bool = True

    jwt_secret_key: str = Field(
        default="dev-only-change-this-jwt-secret-before-production",
        min_length=32,
    )
    otp_pepper: str = Field(
        default="dev-only-change-this-otp-pepper-before-production",
        min_length=32,
    )
    cnic_encryption_key: str | None = None

    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    otp_expire_minutes: int = 5
    otp_max_attempts: int = 5
    otp_request_limit: int = 3
    otp_request_window_minutes: int = 10
    chat_max_chars: int = 1000
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_starttls: bool = True
    # Comma-separated web origins. Mobile apps are not affected by CORS.
    cors_origins: str = "*"
    api_prefix: str = "/api/v1"

    # Password of the local test accounts made by `python -m app.cli seed-demo`.
    demo_password: str | None = None

    # Rate limits (counted in the database, so they hold across server instances)
    login_rate_limit: int = 10
    login_rate_window_minutes: int = 10
    chat_rate_limit: int = 30
    chat_rate_window_minutes: int = 60

    # Chat
    chat_max_messages: int = 50
    chat_provider: str = "mock"

    # Statute dataset: None = serve unreviewed records everywhere except production.
    allow_unreviewed_sections: bool | None = None

    # Lawyer / NGO proof documents. Vercel rejects request bodies over 4.5 MB.
    proof_max_bytes: int = 4 * 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator(
        "database_url_unpooled",
        "cnic_encryption_key",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "smtp_from_email",
        "allow_unreviewed_sections",
        "demo_password",
        mode="before",
    )
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        """Treat an empty `KEY=` line in .env as "not set" for optional settings."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("app_env")
    @classmethod
    def _known_environment(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ENVIRONMENTS:
            raise ValueError(f"APP_ENV must be one of: {', '.join(ENVIRONMENTS)}")
        return cleaned

    @property
    def is_deployed(self) -> bool:
        return self.app_env != "development"

    @property
    def sqlalchemy_url(self) -> str:
        """Hosted Postgres providers hand out `postgres://` URLs; SQLAlchemy needs the driver name."""
        return self._with_driver(self.database_url)

    @property
    def migration_url(self) -> str:
        """The direct URL for schema changes, if it points at the same database as DATABASE_URL.

        A leftover direct URL for a different database is ignored, so migrations can
        never run against a database other than the one the application uses.
        """
        pooled = self.sqlalchemy_url
        if not self.database_url_unpooled:
            return pooled
        direct = self._with_driver(self.database_url_unpooled)
        return direct if direct == pooled.replace("-pooler.", ".", 1) else pooled

    @staticmethod
    def _with_driver(value: str) -> str:
        url = value.strip()
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url

    @property
    def serve_unreviewed_sections(self) -> bool:
        if self.allow_unreviewed_sections is not None:
            return self.allow_unreviewed_sections
        return self.app_env != "production"

    def validate_for_runtime(self, *, on_vercel: bool = False) -> None:
        """Refuse to start with a configuration that is unsafe or cannot work."""
        if on_vercel:
            if not self.is_deployed:
                raise RuntimeError("Set APP_ENV to 'staging' or 'production' on Vercel")
            if self.sqlalchemy_url.startswith("sqlite"):
                raise RuntimeError("Set DATABASE_URL to a PostgreSQL database: Vercel has no persistent disk")
        if not self.is_deployed:
            return
        for name, value in (("JWT_SECRET_KEY", self.jwt_secret_key), ("OTP_PEPPER", self.otp_pepper)):
            if value.lower().startswith(PLACEHOLDER_PREFIXES) or any(m in value.lower() for m in PLACEHOLDER_MARKERS):
                raise RuntimeError(f"{name} must be changed to a long random value when deployed")
        if not self.cnic_encryption_key:
            raise RuntimeError("CNIC_ENCRYPTION_KEY is required when deployed")
        if not all((self.smtp_host, self.smtp_username, self.smtp_password, self.smtp_from_email)):
            raise RuntimeError("SMTP settings are required when deployed")
        if self.app_env == "production":
            if self.serve_unreviewed_sections:
                raise RuntimeError("ALLOW_UNREVIEWED_SECTIONS must be false in production")
            if "*" in self.cors_origin_list:
                raise RuntimeError("CORS_ORIGINS must be explicit in production")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_for_runtime(on_vercel=bool(os.environ.get("VERCEL")))
    return settings
