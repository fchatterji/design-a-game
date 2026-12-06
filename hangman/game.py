"""Game table and the forms used by the game endpoints."""

import uuid

from pydantic import BaseModel
from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hangman.db import Base
from hangman.game_logic import get_secret_word
from hangman.user import User


class Game(Base):
    """Game object."""

    __tablename__ = "games"

    id: Mapped[int] = mapped_column(primary_key=True)
    urlsafe_key: Mapped[str] = mapped_column(String(32), unique=True)
    secret_word: Mapped[str]
    guessed_word: Mapped[str]
    attempts_remaining: Mapped[int] = mapped_column(default=9)
    game_over: Mapped[bool] = mapped_column(default=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    user: Mapped[User] = relationship()
    history: Mapped[list[str]] = mapped_column(MutableList.as_mutable(JSON), default=list)

    @classmethod
    def new_game(cls, user: User, attempts: int) -> "Game":
        """Create and return a new (unsaved) game."""
        secret_word = get_secret_word()
        return cls(
            urlsafe_key=uuid.uuid4().hex,
            user=user,
            secret_word=secret_word,
            guessed_word="*" * len(secret_word),
            attempts_remaining=attempts,
            game_over=False,
            history=[],
        )

    def to_form(self, message: str = "") -> "GameForm":
        """Return a form representation of the Game."""
        return GameForm(
            urlsafe_key=self.urlsafe_key,
            user_name=self.user.name,
            attempts_remaining=self.attempts_remaining,
            guessed_word=self.guessed_word,
            secret_word=self.secret_word,
            game_over=self.game_over,
            history=list(self.history),
            message=message,
        )

    def to_history_form(self) -> "GameHistoryForm":
        """Return a form representation of the history of the game."""
        return GameHistoryForm(urlsafe_key=self.urlsafe_key, history=list(self.history))


class GameForm(BaseModel):
    """GameForm for outbound game state information."""

    urlsafe_key: str
    attempts_remaining: int
    game_over: bool
    message: str
    user_name: str
    guessed_word: str
    secret_word: str
    history: list[str] = []


class GameForms(BaseModel):
    """Return multiple GameForms."""

    items: list[GameForm] = []


class NewGameForm(BaseModel):
    """Form to create a new game."""

    user_name: str
    attempts: int = 9


class GameHistoryForm(BaseModel):
    """GameForm for outbound game history information."""

    urlsafe_key: str
    history: list[str] = []


class MakeMoveForm(BaseModel):
    """Form to make a move in an existing game."""

    guess: str


class StringMessage(BaseModel):
    """StringMessage-- outbound (single) string message."""

    message: str
