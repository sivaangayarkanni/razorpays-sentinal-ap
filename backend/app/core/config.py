"""Application settings loaded from environment variables."""
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Sentinel-AP"
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api/v1"
    enable_demo: bool = False
    enable_docs: bool = False

    # Database
    database_url: str = "postgresql+asyncpg://sentinel:sentinel@localhost:5432/sentinel_ap"
    database_url_sync: str = "postgresql://sentinel:sentinel@localhost:5432/sentinel_ap"
    # If Postgres is unreachable (common on Render free tier with no DB),
    # fall back to a local SQLite file so the API can still boot.
    allow_sqlite_fallback: bool = True
    sqlite_fallback_url: str = "sqlite+aiosqlite:///./sentinel_ap.db"

    # Redis (optional for the web API — required only by the ARQ worker)
    redis_url: str = "redis://localhost:6379/0"

    # Auth
    jwt_secret: str = "change-me-in-production-use-long-random-string"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24
    admin_email: str = "admin@sentinel-ap.local"
    admin_password: str = ""
    admin_password_hash: str = ""

    # Razorpay (test keys — never hardcode production secrets)
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""  # optional; if empty, webhook skips verify in test
    # Ignored. Mock orders are never created; missing keys fail closed.
    razorpay_mock: bool = False

    # Bank health defaults
    bank_health_threshold: float = 0.95
    bank_health_mock_success_rate: float = 0.98

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:3001,https://sentinel-ap.vercel.app"

    def model_post_init(self, __context) -> None:
        """Normalize Render/Heroku/Neon-style postgres URLs for asyncpg + sync drivers."""
        url = self.database_url
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+asyncpg" not in url:
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)

        if url.startswith("postgresql+asyncpg://"):
            parts = urlsplit(url)
            if parts.query:
                query_params = []
                has_ssl = False
                sslmode_val = None
                for k, v in parse_qsl(parts.query, keep_blank_values=True):
                    if k == "channel_binding":
                        continue
                    if k == "sslmode":
                        sslmode_val = v
                        continue
                    if k == "ssl":
                        has_ssl = True
                    query_params.append((k, v))
                if sslmode_val and not has_ssl:
                    ssl_map = {
                        "require": "require",
                        "verify-ca": "require",
                        "verify-full": "require",
                        "prefer": "prefer",
                        "allow": "allow",
                        "disable": "disable",
                    }
                    query_params.append(("ssl", ssl_map.get(sslmode_val, "require")))
                url = urlunsplit(parts._replace(query=urlencode(query_params)))

        object.__setattr__(self, "database_url", url)

        sync = self.database_url_sync
        if sync.startswith("postgres://"):
            sync = "postgresql://" + sync[len("postgres://") :]
        if sync.startswith("postgresql+asyncpg://"):
            sync = sync.replace("postgresql+asyncpg://", "postgresql://", 1)
        object.__setattr__(self, "database_url_sync", sync)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
