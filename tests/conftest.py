"""Shared fixtures: an app on an in-memory database with a fixed secret word."""

import pytest
from fastapi.testclient import TestClient

from hangman import cache
from hangman.api import API_PREFIX as API
from hangman.config import Settings
from hangman.main import create_app


@pytest.fixture
def secret_word(monkeypatch):
    """Make every new game use the word 'duck'."""
    monkeypatch.setattr("hangman.game.get_secret_word", lambda: "duck")
    return "duck"


@pytest.fixture
def app():
    cache.clear()
    yield create_app(Settings(database_url="sqlite://"))
    cache.clear()


@pytest.fixture
def client(app, secret_word):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_user(client):
    def _make_user(name="alice", email=None):
        params = {"user_name": name}
        if email:
            params["email"] = email
        response = client.post(f"{API}/user", params=params)
        assert response.status_code == 200
        return response.json()

    return _make_user


@pytest.fixture
def make_game(client, make_user):
    def _make_game(user_name="alice", attempts=None):
        body = {"user_name": user_name}
        if attempts is not None:
            body["attempts"] = attempts
        response = client.post(f"{API}/game", json=body)
        assert response.status_code == 200
        return response.json()

    return _make_game


@pytest.fixture
def move(client):
    def _move(key, guess):
        return client.put(f"{API}/game/move/{key}", json={"guess": guess})

    return _move
