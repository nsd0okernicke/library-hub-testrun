"""Runtime settings for the catalog service (pydantic-settings)."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class CatalogSettings(BaseSettings):
    """Environment configuration for the catalog service.

    Values are read from the environment (``CATALOG_`` prefix).
    """

    model_config = SettingsConfigDict(env_prefix="CATALOG_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://catalog:catalog@localhost:5432/catalog_db"
    host: str = "0.0.0.0"
    port: int = 8000
