"""User table and the forms used to return users from the API."""

from pydantic import BaseModel
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from hangman.db import Base


class User(Base):
    """User profile."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)
    email: Mapped[str | None]
    games_played: Mapped[int] = mapped_column(default=0)
    wins: Mapped[int] = mapped_column(default=0)

    @property
    def win_ratio(self) -> float:
        """Calculate the win ratio of a user."""
        if self.games_played > 0:
            return self.wins / self.games_played
        return 0.0

    def to_form(self) -> "UserForm":
        """Convert the user model to a user form."""
        return UserForm(
            name=self.name,
            email=self.email,
            games_played=self.games_played,
            wins=self.wins,
            win_ratio=self.win_ratio,
        )


class UserForm(BaseModel):
    """User Form."""

    name: str
    email: str | None = None
    games_played: int = 0
    wins: int = 0
    win_ratio: float = 0.0


class UserForms(BaseModel):
    """Return multiple User Forms."""

    items: list[UserForm] = []
