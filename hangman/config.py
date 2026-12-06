"""Settings read from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the API server."""

    database_url: str = "sqlite:///hangman.db"
    host: str = "127.0.0.1"
    port: int = 8080
    app_url: str = "http://127.0.0.1:8080"
    smtp_host: str = ""
    smtp_port: int = 25
    smtp_sender: str = "noreply@localhost"


def load_settings() -> Settings:
    """Build Settings from the environment, falling back to the defaults."""
    defaults = Settings()
    return Settings(
        database_url=os.environ.get("DATABASE_URL", defaults.database_url),
        host=os.environ.get("HOST", defaults.host),
        port=int(os.environ.get("PORT", defaults.port)),
        app_url=os.environ.get("APP_URL", defaults.app_url),
        smtp_host=os.environ.get("SMTP_HOST", defaults.smtp_host),
        smtp_port=int(os.environ.get("SMTP_PORT", defaults.smtp_port)),
        smtp_sender=os.environ.get("SMTP_SENDER", defaults.smtp_sender),
    )
