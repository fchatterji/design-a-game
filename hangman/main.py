"""Application factory, cron/task handlers and the `hangman` run command."""

import logging
import smtplib

import uvicorn
from fastapi import FastAPI, HTTPException, Response

from hangman.api import cache_average_attempts, router
from hangman.config import Settings, load_settings
from hangman.db import make_sessionmaker
from hangman.reminders import send_reminders

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app with its database."""
    settings = settings or load_settings()
    app = FastAPI(title="hangman", version="v1")
    app.state.settings = settings
    app.state.sessionmaker = make_sessionmaker(settings.database_url)
    app.include_router(router)

    @app.get("/crons/send_reminder")
    def send_reminder() -> dict[str, int]:
        """Email each user with an email a reminder about each unfinished game."""
        with app.state.sessionmaker() as session:
            try:
                sent = send_reminders(session, settings)
            except (OSError, smtplib.SMTPException) as error:
                logger.exception("Sending reminders failed")
                raise HTTPException(status_code=502, detail="Could not send reminders") from error
        return {"reminders": sent}

    @app.post("/tasks/cache_average_attempts", status_code=204)
    def update_average_moves_remaining() -> Response:
        """Refresh the cached average attempts remaining."""
        cache_average_attempts(app.state.sessionmaker)
        return Response(status_code=204)

    return app


def run() -> None:
    """Run the API server (entry point for `uv run hangman`)."""
    logging.basicConfig(level=logging.INFO)
    settings = load_settings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)
