"""Tests for the reminder emails cron handler."""

from fastapi.testclient import TestClient

from hangman.api import API_PREFIX as API
from hangman.config import Settings
from hangman.main import create_app
from hangman.reminders import build_reminders, send_reminders


def test_reminders_go_to_users_with_email_and_unfinished_games(app, client, make_user, make_game):
    make_user("alice", email="alice@example.com")
    make_user("bob")
    make_user("carol", email="carol@example.com")
    make_game("alice")
    make_game("alice")
    make_game("bob")
    finished = make_game("carol")["urlsafe_key"]
    client.put(f"{API}/game/cancel/{finished}")

    settings = Settings(app_url="http://hangman.test")
    with app.state.sessionmaker() as session:
        reminders = build_reminders(session, settings)

    assert [message["To"] for message in reminders] == ["alice@example.com"] * 2
    assert reminders[0]["Subject"] == "This is a reminder!"
    assert "Hello alice, you have an unfinished game at http://hangman.test!" in (
        reminders[0].get_content()
    )


def test_send_reminders_without_smtp_only_counts(app, client, make_user, make_game):
    make_user("alice", email="alice@example.com")
    make_game("alice")
    with app.state.sessionmaker() as session:
        assert send_reminders(session, Settings()) == 1

    assert client.get("/crons/send_reminder").json() == {"reminders": 1}


def test_send_reminders_uses_smtp_when_configured(app, client, make_user, make_game, monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port):
            sent.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def send_message(self, message):
            sent.append(message["To"])

    monkeypatch.setattr("hangman.reminders.smtplib.SMTP", FakeSMTP)
    make_user("alice", email="alice@example.com")
    make_game("alice")

    with app.state.sessionmaker() as session:
        count = send_reminders(session, Settings(smtp_host="mail.test", smtp_port=2525))

    assert count == 1
    assert sent == [("mail.test", 2525), "alice@example.com"]


def test_cron_returns_502_when_smtp_fails(secret_word, monkeypatch):
    def broken_smtp(host, port):
        raise ConnectionRefusedError

    monkeypatch.setattr("hangman.reminders.smtplib.SMTP", broken_smtp)
    app = create_app(Settings(database_url="sqlite://", smtp_host="mail.test"))
    with TestClient(app) as client:
        client.post(f"{API}/user", params={"user_name": "alice", "email": "alice@example.com"})
        client.post(f"{API}/game", json={"user_name": "alice"})
        response = client.get("/crons/send_reminder")

    assert response.status_code == 502
    assert response.json()["detail"] == "Could not send reminders"
