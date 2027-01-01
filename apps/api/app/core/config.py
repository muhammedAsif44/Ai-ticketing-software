"""App settings.

Read from real environment variables first, then from apps/api/.env if that
file exists. In production there is no .env file: the host sets the variables.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# apps/api/app/core/config.py -> parents[2] is apps/api, where .env lives.
API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=API_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Unset means production: a forgotten setting must not loosen anything.
    # Local development sets ENVIRONMENT=development in apps/api/.env.
    environment: Literal["development", "test", "production"] = "production"

    database_url: str
    # Separate database for pytest, so tests never wipe development data.
    test_database_url: str | None = None
    redis_url: str = "redis://127.0.0.1:6389/0"

    # --- Logs and error alerts ---
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Empty: json in production, text elsewhere.
    log_format: Literal["json", "text"] | None = None
    # From your Sentry project. Empty: no alerts are sent.
    sentry_dsn: str | None = None
    # The version running, e.g. a git commit. Shown on Sentry alerts.
    release: str | None = None

    # --- Auth ---
    # Signs every token. Long and random; different in every environment.
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    invite_token_hours: int = 72
    password_reset_minutes: int = 30
    # Secure cookies are only sent over HTTPS. Local development runs on plain
    # http://localhost, so apps/api/.env sets COOKIE_SECURE=false there.
    # Production must keep it true (checked below).
    cookie_secure: bool = True
    # lax (default): the browser sends login cookies only when the app is the
    # page you opened. none: also inside a frame on another site, such as an
    # editor's built-in browser panel. none needs COOKIE_SECURE=true; Chrome
    # and Edge accept Secure cookies on http://localhost. CSRF stays protected
    # by the X-CSRF-Token header check either way.
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    login_max_attempts: int = 5
    login_window_seconds: int = 15 * 60

    # --- Limits ---
    # Per signed-in person.
    tickets_per_hour: int = 20
    replies_per_10_minutes: int = 60
    invites_per_hour: int = 20
    # Per computer (IP address).
    resets_per_ip_per_hour: int = 10
    # Largest request body: 5 files of 10 MB, plus some room.
    request_max_bytes: int = 55 * 1024 * 1024

    # --- Tickets ---
    # The start of every ticket number: IT-2026-1045. Choose it before going
    # live: changing it later changes how every ticket number is shown.
    ticket_prefix: str = Field(default="IT", pattern=r"^[A-Z]{1,10}$")

    # --- Email ---
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1035
    # Production mail servers usually need these. Mailpit does not.
    smtp_starttls: bool = False
    smtp_username: str | None = None
    smtp_password: str | None = None
    mail_from: str = "Ticketing System <no-reply@ticketing.example>"
    # Where links in emails point (the web app).
    web_base_url: str = "http://localhost:5180"
    # The support mailbox. Ticket emails say "reply to this address".
    support_email: str = "support@ticketing.example"
    # Reading the support mailbox (IMAP). No host: the worker does not read mail.
    imap_host: str | None = None
    imap_port: int = 993
    imap_ssl: bool = True
    imap_username: str | None = None
    imap_password: str | None = None
    imap_folder: str = "INBOX"
    mail_poll_seconds: int = 60
    # More emails than this from one sender in an hour are ignored (mail loops).
    inbound_per_sender_hour: int = 20
    # Bigger emails are recorded and skipped, without downloading them.
    inbound_max_bytes: int = 25 * 1024 * 1024
    # The name your mail provider writes at the start of its
    # Authentication-Results header, e.g. mx.google.com. When set, an email is
    # accepted only if that server reports dmarc=pass. Required in production
    # when mail is read.
    mail_auth_server: str | None = None

    # --- Files (S3 or any S3-compatible store; SeaweedFS locally) ---
    s3_endpoint_url: str | None = "http://127.0.0.1:8333"
    # The address browsers use for download links, when it differs from the
    # one above (production: the app's own https address). Empty: the same.
    s3_public_url: str | None = None
    s3_region: str = "us-east-1"
    s3_bucket: str = "attachments"
    # Empty: boto3 finds credentials itself (environment, instance role).
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    attachment_max_bytes: int = 10 * 1024 * 1024
    attachment_max_files: int = 5
    # Download links work this many seconds, then expire.
    attachment_link_seconds: int = 60

    @model_validator(mode="after")
    def production_is_safe(self) -> Self:
        if self.environment == "production" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true in production (HTTPS only).")
        if self.environment == "production" and self.has_example_secret():
            raise ValueError(
                "An example password or secret from .env.example is still set. "
                "(For local development set ENVIRONMENT=development.)"
            )
        if (
            self.environment == "production"
            and self.imap_host
            and not self.mail_auth_server
        ):
            raise ValueError("MAIL_AUTH_SERVER is required in production to read mail.")
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SAMESITE=none needs COOKIE_SECURE=true.")
        return self

    def has_example_secret(self) -> bool:
        secrets = (self.jwt_secret, self.database_url)
        return (
            any("change-me" in value for value in secrets)
            or self.s3_access_key == "local-dev"
            or self.s3_secret_key == "local-dev-secret"
            or self.imap_password == "local-dev"
        )


@lru_cache
def get_settings() -> Settings:
    # pyright cannot see that pydantic-settings fills required fields from env.
    return Settings()  # pyright: ignore[reportCallIssue]
