"""General utility functions."""

import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from hangman.game import Game

_KEY_PATTERN = re.compile(r"[0-9a-f]{32}")


def get_by_urlsafe(session: Session, urlsafe: str) -> Game | None:
    """Return the Game that the urlsafe key points to, or None if there is none.

    Raises:
        HTTPException(400): if the key is malformed.
    """
    if not _KEY_PATTERN.fullmatch(urlsafe):
        raise HTTPException(status_code=400, detail="Invalid Key")
    return session.scalar(select(Game).where(Game.urlsafe_key == urlsafe))
