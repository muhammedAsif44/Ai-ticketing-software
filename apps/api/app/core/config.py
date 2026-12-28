"""App settings, read from environment variables and the repo-root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# apps/api/app/core/config.py -> parents[4] is the repo root, where .env lives.
REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        # .env also holds values for Docker and later steps; ignore those here.
        extra="ignore",
    )

    database_url: str


@lru_cache
def get_settings() -> Settings:
    # pyright cannot see that pydantic-settings fills required fields from env.
    return Settings()  # pyright: ignore[reportCallIssue]
