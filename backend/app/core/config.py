"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings for the WatchDog API and worker processes."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    watchdog_env: str = Field(default="development")
    watchdog_app_name: str = Field(default="WatchDog")
    watchdog_api_prefix: str = Field(default="/api/v1")
    watchdog_log_level: str = Field(default="INFO")
    watchdog_cors_origins: str = Field(default="http://localhost:5173")

    database_url: str = Field(
        default="postgresql+psycopg://watchdog:change_me_in_local_env@localhost:5432/watchdog"
    )
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=100)

    redis_url: str = Field(default="redis://localhost:6379/0")
    celery_broker_url: str = Field(default="redis://localhost:6379/0")

    jwt_secret_key: str = Field(default="dev-only-insecure-secret-change-in-production-32bytes")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=15, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    credentials_encryption_key: str = Field(default="")
    cookie_secure: bool = Field(default=False)
    cookie_samesite: str = Field(default="lax")

    demo_mode: bool = Field(default=True)
    demo_max_monitors_per_session: int = Field(default=5, ge=1, le=50)
    simulation_lab_enabled: bool = Field(default=True)

    monitor_default_timeout_ms: int = Field(default=10000, ge=1000, le=30000)
    monitor_max_response_bytes: int = Field(default=1048576, ge=1024, le=10485760)

    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    smtp_from_email: str = Field(default="alerts@watchdog.local")
    smtp_use_tls: bool = Field(default=False)

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [
            origin.strip() for origin in self.watchdog_cors_origins.split(",") if origin.strip()
        ]

    def validate_production_secrets(self) -> None:
        """Fail fast if insecure default secrets are left enabled in production."""
        if self.watchdog_env != "production":
            return
        if (
            len(self.jwt_secret_key) < 32
            or "insecure" in self.jwt_secret_key
            or "replace" in self.jwt_secret_key
        ):
            raise ValueError("JWT_SECRET_KEY must be a secure >=32-char secret in production.")
        if not self.credentials_encryption_key or "replace" in self.credentials_encryption_key:
            raise ValueError("CREDENTIALS_ENCRYPTION_KEY must be configured in production.")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
