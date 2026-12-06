# Hangman API

Backend API for a hangman game. Python 3.12, FastAPI, SQLAlchemy 2 + SQLite, managed with uv. Ported in 2026 from a Python 2 Google App Engine (Cloud Endpoints/NDB) project; keep the API shape of the original.

## Commands
- Install: `uv sync`
- Run: `uv run hangman` (uvicorn on 127.0.0.1:8080, never opens a browser; set `PORT` or use `uv run --env-file .env hangman`)
- Test: `uv run pytest`
- Lint / format: `uv run ruff check .` and `uv run ruff format .` (CI runs `ruff format --check .`)

## Architecture
- `hangman/main.py`: `create_app(settings)` builds the FastAPI app, stores a SQLAlchemy `sessionmaker` on `app.state`, mounts the API router and the `/crons/send_reminder` and `/tasks/cache_average_attempts` handlers. `run()` is the `hangman` script.
- `hangman/api.py`: every `/hangman/v1` endpoint; `get_session` dependency reads `request.app.state.sessionmaker`. The move flow (validation, reveal, win/lose) lives in `make_move`. `new_game` schedules `cache_average_attempts` as a background task.
- `hangman/game_logic.py`: word list, `find_all_indexes`, `calculate_score`, `update_user_statistics`, `end_game_and_save` (adds a Score, updates the user, sets `game_over`, commits).
- `hangman/game.py`, `user.py`, `score.py`: one SQLAlchemy table plus its Pydantic forms each (`to_form()` converts). `Game.history` is a JSON list (MutableList, so `.append` is tracked).
- `hangman/utils.py`: `get_by_urlsafe` looks up a game by its 32-hex key (400 if malformed).
- `hangman/cache.py`: in-process dict replacing memcache. `hangman/reminders.py`: reminder emails over SMTP or logged. `hangman/config.py`: env-var settings (see `.env.example`).

## Conventions
- Ruff (line length 100, rules E/F/W/I/B/UP/SIM); format with ruff.
- Keep form/field names, paths, HTTP methods and messages compatible with the original Endpoints API (README endpoint table).
- Errors are `HTTPException` with the original status codes (400/403/404/409).
- Tests use `create_app(Settings(database_url="sqlite://"))` and monkeypatch `hangman.game.get_secret_word` for a fixed word.

## Rules
- Public repo: no secrets, real emails or personal data in code, tests or history. `.env` and `*.db` stay untracked.
- Don't reintroduce App Engine / Google Cloud dependencies.
- Default branch is `master`: commit on it and push. No force-push.
