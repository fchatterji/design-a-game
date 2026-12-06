"""Reminder emails for users with unfinished games (replaces App Engine mail)."""

import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from hangman.config import Settings
from hangman.game import Game
from hangman.user import User

logger = logging.getLogger(__name__)


def build_reminders(session: Session, settings: Settings) -> list[EmailMessage]:
    """Return one reminder email per unfinished game of each user with an email."""
    users = session.scalars(select(User).where(User.email.is_not(None)).order_by(User.id))
    reminders = []
    for user in users:
        games = session.scalars(
            select(Game).where(Game.user_id == user.id, Game.game_over.is_(False))
        )
        for _game in games:
            message = EmailMessage()
            message["From"] = settings.smtp_sender
            message["To"] = user.email
            message["Subject"] = "This is a reminder!"
            message.set_content(
                f"Hello {user.name}, you have an unfinished game at {settings.app_url}!"
            )
            reminders.append(message)
    return reminders


def send_reminders(session: Session, settings: Settings) -> int:
    """Send the reminder emails over SMTP and return how many there were.

    Without SMTP_HOST the reminders are only logged, so a local run never
    needs a mail server.
    """
    reminders = build_reminders(session, settings)
    if not settings.smtp_host:
        logger.info("SMTP_HOST is not set; %d reminder(s) not sent.", len(reminders))
        return len(reminders)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
        for message in reminders:
            smtp.send_message(message)
    return len(reminders)
