"""Pure game rules plus the helper that closes a finished game."""

import datetime
import random
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from hangman.score import Score
from hangman.user import User

if TYPE_CHECKING:
    from hangman.game import Game

WORDS = ["cat", "dog", "duck", "hen", "horse", "Supercalifragilisticexpialidocious"]


def find_all_indexes(word: str, letter: str) -> list[int]:
    """Return the indexes of all occurrences of a letter in a string."""
    return [index for index, character in enumerate(word) if character == letter]


def get_secret_word() -> str:
    """Return a secret word for the game."""
    return random.choice(WORDS).lower()


def calculate_score(attempts_remaining: int, won: bool = False) -> int:
    """Calculate the score of the game."""
    if won:
        return 10 + 5 * attempts_remaining
    return 0


def update_user_statistics(user: User, won: bool = False) -> None:
    """Update the statistics (wins, games played) of a user."""
    if won:
        user.wins += 1
    user.games_played += 1


def end_game_and_save(session: Session, user: User, game: "Game", won: bool = False) -> None:
    """Record the score, update the user's statistics and mark the game over."""
    session.add(
        Score(
            user=game.user,
            date=datetime.date.today(),
            won=won,
            score=calculate_score(game.attempts_remaining, won=won),
        )
    )
    update_user_statistics(user, won=won)
    game.game_over = True
    session.commit()
