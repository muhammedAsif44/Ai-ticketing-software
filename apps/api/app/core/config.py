"""App settings.

Read from real environment variables first, then from apps/api/.env if that
file exists. In production there is no .env file: the host sets the variables.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# apps/api/app/core/config.py -> parents[2] is apps/api, where .env lives.
API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=API_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    # Separate database for pytest, so tests never wipe development data.
    test_database_url: str | None = None


@lru_cache
def get_settings() -> Settings:
    # pyright cannot see that pydantic-settings fills required fields from env.
    return Settings()  # pyright: ignore[reportCallIssue]
