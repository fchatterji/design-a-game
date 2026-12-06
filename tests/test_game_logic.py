"""Unit tests for the game rules and model helpers."""

import pytest

from hangman.game import Game
from hangman.game_logic import (
    WORDS,
    calculate_score,
    find_all_indexes,
    get_secret_word,
    update_user_statistics,
)
from hangman.user import User


def test_find_all_indexes_returns_every_position():
    assert find_all_indexes("horse", "o") == [1]
    assert find_all_indexes("supercalifragilisticexpialidocious", "s") == [0, 16, 33]


def test_find_all_indexes_misses_return_empty():
    assert find_all_indexes("cat", "z") == []
    assert find_all_indexes("cat", "ca") == []


def test_secret_word_is_lowercase_and_from_the_word_list():
    allowed = {word.lower() for word in WORDS}
    for _ in range(50):
        word = get_secret_word()
        assert word in allowed
        assert word == word.lower()


@pytest.mark.parametrize(
    ("attempts_remaining", "won", "expected"),
    [(0, True, 10), (3, True, 25), (9, True, 55), (5, False, 0), (0, False, 0)],
)
def test_calculate_score(attempts_remaining, won, expected):
    assert calculate_score(attempts_remaining, won=won) == expected


def test_update_user_statistics_counts_wins_and_games():
    user = User(name="bob", wins=0, games_played=0)
    update_user_statistics(user, won=True)
    update_user_statistics(user, won=False)
    update_user_statistics(user, won=True)
    assert (user.wins, user.games_played) == (2, 3)


def test_win_ratio():
    assert User(name="new", wins=0, games_played=0).win_ratio == 0.0
    assert User(name="half", wins=1, games_played=2).win_ratio == 0.5


def test_new_game_hides_the_secret_word(monkeypatch):
    monkeypatch.setattr("hangman.game.get_secret_word", lambda: "horse")
    game = Game.new_game(User(name="bob", wins=0, games_played=0), attempts=4)
    assert game.secret_word == "horse"
    assert game.guessed_word == "*****"
    assert game.attempts_remaining == 4
    assert game.game_over is False
    assert game.history == []
    assert len(game.urlsafe_key) == 32
