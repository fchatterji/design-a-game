"""Score table and the forms used to return scores from the API."""

import datetime

from pydantic import BaseModel
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hangman.db import Base
from hangman.user import User


class Score(Base):
    """Score object."""

    __tablename__ = "scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    user: Mapped[User] = relationship()
    date: Mapped[datetime.date]
    won: Mapped[bool]
    score: Mapped[int] = mapped_column(default=0)

    def to_form(self) -> "ScoreForm":
        """Return a form representation of the score."""
        return ScoreForm(
            user_name=self.user.name, won=self.won, date=str(self.date), score=self.score
        )


class ScoreForm(BaseModel):
    """ScoreForm for outbound Score information."""

    user_name: str
    date: str
    won: bool
    score: int


class ScoreForms(BaseModel):
    """Return multiple ScoreForms."""

    items: list[ScoreForm] = []
