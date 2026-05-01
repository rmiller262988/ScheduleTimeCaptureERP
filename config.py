import os
import secrets
from urllib.parse import parse_qs, urlparse

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


from typing import ClassVar

class Settings(BaseSettings):
    APP_ENV: str = "development"
    DATABASE_URL: str = ""
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    APP_BASE_URL: str = "http://localhost:3000"
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PRICE_ID: str = ""
    REDIS_URL: str = ""
    SUBSCRIPTION_CACHE_TTL_SECONDS: int = 300

    # Azure Marketplace SaaS Fulfillment
    AZURE_MARKETPLACE_TENANT_ID: str = ""
    AZURE_MARKETPLACE_CLIENT_ID: str = ""
    AZURE_MARKETPLACE_CLIENT_SECRET: str = ""
    AZURE_MARKETPLACE_WEBHOOK_SECRET: str = ""

    # Dynamically select env file based on APP_ENV
    env_file: ClassVar[str] = os.getenv("APP_ENV", "development").lower()
    if env_file == "sandbox":
        model_config: ClassVar = SettingsConfigDict(env_file=".env.sandbox")
    else:
        model_config: ClassVar = SettingsConfigDict(env_file=".env")

    @field_validator("JWT_SECRET")
    @classmethod
    def jwt_secret_must_be_set(cls, v: str) -> str:
        if not v and "PYTEST_CURRENT_TEST" not in os.environ:
            raise ValueError(
                "JWT_SECRET must be set to a strong random value. "
                "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
            )
        # In tests, fall back to a valid ephemeral secret so token operations work.
        return v or secrets.token_hex(32)

    @staticmethod
    def _db_url_uses_tls(database_url: str) -> bool:
        if not database_url or database_url.startswith("sqlite"):
            return True

        parsed = urlparse(database_url)
        scheme = parsed.scheme.lower()
        params = parse_qs(parsed.query)
        sslmode = (params.get("sslmode", [""])[0] or "").lower()
        ssl_flag = (params.get("ssl", [""])[0] or "").lower()

        if scheme.startswith("postgres"):
            return sslmode in {"require", "verify-ca", "verify-full"} or ssl_flag in {"1", "true", "require"}

        return True

    @model_validator(mode="after")
    def validate_transport_security(self):
        strict_envs = {"staging", "preprod", "production"}
        if self.APP_ENV.lower() not in strict_envs:
            return self

        if not self.APP_BASE_URL.startswith("https://"):
            raise ValueError("APP_BASE_URL must use https:// in staging/preprod/production")

        if self.DATABASE_URL and not self._db_url_uses_tls(self.DATABASE_URL):
            raise ValueError(
                "DATABASE_URL must enable TLS in staging/preprod/production "
                "(for PostgreSQL use sslmode=require|verify-ca|verify-full)"
            )

        if self.REDIS_URL and not self.REDIS_URL.startswith("rediss://"):
            raise ValueError("REDIS_URL must use rediss:// in staging/preprod/production")

        return self


settings = Settings()