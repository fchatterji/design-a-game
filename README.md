# Hangman API

A backend API for the hangman game: users play games, and can see scores, high scores, rankings and the history of each game.

## Status
Done. Originally a 2017 Udacity Full Stack Nanodegree project on Google App Engine (Python 2); ported in 2026 to Python 3.12 + FastAPI + SQLite so it runs locally again with the same API.

## Quick start
```powershell
uv sync
uv run hangman
```
The API listens on http://127.0.0.1:8080 and stores data in `hangman.db` (SQLite, created on first run). Interactive API docs are at http://127.0.0.1:8080/docs.

To change the port, database or email settings, copy `.env.example` to `.env`, edit it, and run `uv run --env-file .env hangman`.

## Usage
Hangman is a word guessing game. A new game picks a random word from a small list. Each turn you guess a letter (or the whole word); a correct letter is revealed everywhere it appears, a wrong one costs an attempt. You lose when you run out of attempts (9 by default).

Score per finished game: 10 points for a win plus 5 per attempt remaining; 0 for a loss. Cancelled games get no score.

How to play:
1. Create a user: `POST /hangman/v1/user?user_name=alice`
2. Create a game: `POST /hangman/v1/game` with `{"user_name": "alice"}` and keep the returned `urlsafe_key`.
3. Guess: `PUT /hangman/v1/game/move/{urlsafe_key}` with `{"guess": "a"}`.
4. Resume with `GET /hangman/v1/game/{urlsafe_key}`, or cancel with `PUT /hangman/v1/game/cancel/{urlsafe_key}`.

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8080/hangman/v1/user?user_name=alice"
$game = Invoke-RestMethod -Method Post http://127.0.0.1:8080/hangman/v1/game -ContentType application/json -Body '{"user_name": "alice"}'
Invoke-RestMethod -Method Put "http://127.0.0.1:8080/hangman/v1/game/move/$($game.urlsafe_key)" -ContentType application/json -Body '{"guess": "e"}'
```

Endpoints (all under `/hangman/v1`):

| Name | Method | Path | Input | Returns |
|---|---|---|---|---|
| create_user | POST | `/user` | query `user_name`, optional `email` | UserForm; 409 if the name is taken |
| new_game | POST | `/game` | body `user_name`, optional `attempts` (default 9) | GameForm; 404 if the user doesn't exist |
| get_game | GET | `/game/{urlsafe_game_key}` | | GameForm |
| get_game_history | GET | `/game/history/{urlsafe_game_key}` | | GameHistoryForm (list of moves) |
| cancel_game | PUT | `/game/cancel/{urlsafe_game_key}` | | GameForm; 403 if the game is over |
| make_move | PUT | `/game/move/{urlsafe_game_key}` | body `guess` | GameForm; 403 if over, 400 for empty, non-letter or already revealed guesses |
| get_scores | GET | `/scores` | | ScoreForms |
| get_high_scores | GET | `/highscores` | | ScoreForms, highest first |
| get_user_scores | GET | `/scores/user/{user_name}` | | ScoreForms; 404 if no such user |
| get_user_games | GET | `/games/user/{user_name}` | | GameForms of active games; 404 if no such user |
| get_user_rankings | GET | `/rankings` | | UserForms ranked by wins, then win ratio |
| get_average_attempts_remaining | GET | `/games/average_attempts` | | StringMessage with the cached average attempts left in active games |

Unknown game keys return 404, malformed ones 400. Errors have the FastAPI shape `{"detail": "..."}`.

Background handlers (were App Engine cron and task queue URLs):
- `GET /crons/send_reminder` emails each user with an email one reminder per unfinished game. It sends over SMTP when `SMTP_HOST` is set, otherwise it only logs the count. Nothing schedules it any more: call it from Task Scheduler or cron if you want daily reminders.
- `POST /tasks/cache_average_attempts` refreshes the cached average. It also runs after each new game.

## Project structure
```
hangman/
  main.py         app factory, cron/task handlers, `hangman` run command
  api.py          the /hangman/v1 endpoints and the move logic
  game_logic.py   word list, scoring, user statistics, ending a game
  game.py         Game table + game forms
  user.py         User table + user forms
  score.py        Score table + score forms
  reminders.py    reminder emails (SMTP or log)
  db.py           SQLAlchemy engine, tables, session factory
  cache.py        in-process cache (was memcache)
  config.py       settings from environment variables
  utils.py        game lookup by urlsafe key
tests/            pytest: game rules, every endpoint, reminders
Design.txt        original design notes (Udacity submission)
```

## Development
```powershell
uv run pytest                                  # tests
uv run ruff check . ; uv run ruff format --check .   # lint + format check
uv run ruff format .                           # format
```
Tests cover the pure game rules (letter positions, scoring, statistics, win ratio, new game setup), every API endpoint including win/lose/cancel flows and error codes, the average-attempts cache, and reminder emails with a fake SMTP server. They use an in-memory SQLite database. CI (GitHub Actions) runs lint and tests on every push and pull request to `master`.

## Notes
What was broken: the app only ran on the Python 2.7 App Engine runtime with webapp2, protorpc, Cloud Endpoints v1, NDB, memcache, the task queue and App Engine mail. All of these are shut down, the old `udacity-hangman.appspot.com` deployment is gone, and the code was Python 2 only.

What replaced what, and why (smallest local equivalent that keeps the API):
- Cloud Endpoints + protorpc → FastAPI routes + Pydantic forms. Same paths, methods, parameters and response fields; the prefix moved from `/_ah/api/hangman/v1` to `/hangman/v1`, and the API Explorer is replaced by `/docs`.
- NDB datastore → SQLAlchemy 2 + SQLite (`DATABASE_URL`). NDB urlsafe keys → opaque 32-character hex game keys.
- memcache → an in-process cache (the value is lost on restart and repopulates on the next new game).
- Task queue → a FastAPI background task.
- App Engine mail + `cron.yaml` → `/crons/send_reminder` with optional SMTP; scheduling is left to the OS.
- `app.yaml`, `cron.yaml`, `index.yaml` were removed; integer fields are now JSON numbers rather than Endpoints' int64 strings.

Small fixes made during the port: `make_move` on an unknown game returns 404 instead of crashing, the "Game created" history entry is now saved, the already-tried check uses the lowercased guess, and two messages got their missing spaces back. As in the original, game responses include `secret_word`, and the "already tried" check only catches letters that were revealed.

Licence: the original README said the project was not licensed; it is now MIT (see `LICENSE`).
