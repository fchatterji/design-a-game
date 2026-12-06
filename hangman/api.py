"""The hangman API: routes that replace the old Cloud Endpoints service.

Paths, HTTP methods, parameters and response fields match the original
`hangman v1` Endpoints API; only the prefix changed (see README).
"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from hangman import cache
from hangman.game import (
    Game,
    GameForm,
    GameForms,
    GameHistoryForm,
    MakeMoveForm,
    NewGameForm,
    StringMessage,
)
from hangman.game_logic import end_game_and_save, find_all_indexes
from hangman.score import Score, ScoreForms
from hangman.user import User, UserForm, UserForms
from hangman.utils import get_by_urlsafe

API_PREFIX = "/hangman/v1"
MEMCACHE_MOVES_REMAINING = "MOVES_REMAINING"
GAME_OVER_MESSAGE = "Illegal action: Game is already over."

router = APIRouter(prefix=API_PREFIX)


def get_session(request: Request) -> Iterator[Session]:
    """Yield a database session for one request."""
    with request.app.state.sessionmaker() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def get_user_by_name(session: Session, user_name: str) -> User:
    """Return the user called user_name or raise 404."""
    user = session.scalar(select(User).where(User.name == user_name))
    if not user:
        raise HTTPException(status_code=404, detail="A User with that name does not exist!")
    return user


def get_game_or_404(session: Session, urlsafe_game_key: str) -> Game:
    """Return the game for urlsafe_game_key or raise 404."""
    game = get_by_urlsafe(session, urlsafe_game_key)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found!")
    return game


@router.post("/user", response_model=UserForm)
def create_user(session: SessionDep, user_name: str, email: str | None = None) -> UserForm:
    """Create a User. The name must be unique (409 otherwise)."""
    if session.scalar(select(User).where(User.name == user_name)):
        raise HTTPException(status_code=409, detail="A User with that name already exists!")

    user = User(name=user_name, email=email, games_played=0, wins=0)
    session.add(user)
    session.commit()
    return user.to_form()


@router.post("/game", response_model=GameForm)
def new_game(
    request: Request, session: SessionDep, form: NewGameForm, background_tasks: BackgroundTasks
) -> GameForm:
    """Create a new game for an existing user (404 if the user doesn't exist)."""
    user = get_user_by_name(session, form.user_name)

    game = Game.new_game(user, form.attempts)
    game.history.append("Game created")
    session.add(game)
    session.commit()

    # Updating the average is not needed to create the game, so it runs after
    # the response (this replaces the App Engine task queue).
    background_tasks.add_task(cache_average_attempts, request.app.state.sessionmaker)
    return game.to_form("Good luck playing hangman!")


@router.get("/game/{urlsafe_game_key}", response_model=GameForm)
def get_game(session: SessionDep, urlsafe_game_key: str) -> GameForm:
    """Return the state of a game."""
    return get_game_or_404(session, urlsafe_game_key).to_form()


@router.get("/game/history/{urlsafe_game_key}", response_model=GameHistoryForm)
def get_game_history(session: SessionDep, urlsafe_game_key: str) -> GameHistoryForm:
    """Return the history of a game as a list of strings."""
    return get_game_or_404(session, urlsafe_game_key).to_history_form()


@router.put("/game/cancel/{urlsafe_game_key}", response_model=GameForm)
def cancel_game(session: SessionDep, urlsafe_game_key: str) -> GameForm:
    """Cancel a game in progress (403 if it is already over)."""
    game = get_game_or_404(session, urlsafe_game_key)
    if game.game_over:
        raise HTTPException(status_code=403, detail=GAME_OVER_MESSAGE)

    game.history.append("game cancelled")
    game.game_over = True
    session.commit()
    return game.to_form("You have canceled the game")


@router.put("/game/move/{urlsafe_game_key}", response_model=GameForm)
def make_move(session: SessionDep, urlsafe_game_key: str, form: MakeMoveForm) -> GameForm:
    """Guess a letter, or the whole word, in a game.

    Raises 403 if the game is over and 400 if the guess is empty, contains
    anything other than letters, or is a letter already revealed.
    """
    game = get_game_or_404(session, urlsafe_game_key)
    user = game.user
    guess = form.guess.lower()

    if game.game_over:
        raise HTTPException(status_code=403, detail=GAME_OVER_MESSAGE)
    if len(guess) == 0:
        raise HTTPException(status_code=400, detail="Please enter a letter!")
    if not guess.isalpha():
        raise HTTPException(status_code=400, detail="Only letters are allowed :)")
    if guess in game.guessed_word:
        raise HTTPException(status_code=400, detail="You have already tried this letter :)")

    # First check if the user has guessed the whole word correctly
    if guess == game.secret_word:
        game.history.append(f"Guessed {guess}, game won, this was the secret word!")
        game.guessed_word = game.secret_word
        end_game_and_save(session, user, game, won=True)
        return game.to_form("You win!")

    positions = find_all_indexes(game.secret_word, guess)
    guess_is_correct = bool(positions)
    if guess_is_correct:
        word_list = list(game.guessed_word)
        for position in positions:
            word_list[position] = guess
        game.guessed_word = "".join(word_list)
    else:
        game.attempts_remaining -= 1

    if game.guessed_word == game.secret_word:
        game.history.append(f"Guessed: {guess}, game won. The secret word was {game.secret_word}")
        end_game_and_save(session, user, game, won=True)
        return game.to_form("You win!")

    if game.attempts_remaining >= 1:
        game.history.append(
            f"Guessed: {guess}, which is {guess_is_correct}. "
            f"{game.attempts_remaining} attempts remaining"
        )
        session.commit()
        return game.to_form("play again!")

    game.history.append(f"Guessed: {guess}, game lost. The secret word was {game.secret_word}")
    end_game_and_save(session, user, game, won=False)
    return game.to_form("No attempts remaining, you lost :(")


@router.get("/scores", response_model=ScoreForms)
def get_scores(session: SessionDep) -> ScoreForms:
    """Return all the scores."""
    scores = session.scalars(select(Score).order_by(Score.id))
    return ScoreForms(items=[score.to_form() for score in scores])


@router.get("/highscores", response_model=ScoreForms)
def get_high_scores(session: SessionDep) -> ScoreForms:
    """Return all the scores, highest first."""
    scores = session.scalars(select(Score).order_by(Score.score.desc(), Score.id))
    return ScoreForms(items=[score.to_form() for score in scores])


@router.get("/scores/user/{user_name}", response_model=ScoreForms)
def get_user_scores(session: SessionDep, user_name: str) -> ScoreForms:
    """Return the scores of one user (404 if the user doesn't exist)."""
    user = get_user_by_name(session, user_name)
    scores = session.scalars(select(Score).where(Score.user_id == user.id).order_by(Score.id))
    return ScoreForms(items=[score.to_form() for score in scores])


@router.get("/games/user/{user_name}", response_model=GameForms)
def get_user_games(session: SessionDep, user_name: str) -> GameForms:
    """Return the active games of one user (404 if the user doesn't exist)."""
    user = get_user_by_name(session, user_name)
    games = session.scalars(
        select(Game).where(Game.user_id == user.id, Game.game_over.is_(False)).order_by(Game.id)
    )
    return GameForms(items=[game.to_form() for game in games])


@router.get("/rankings", response_model=UserForms)
def get_user_rankings(session: SessionDep) -> UserForms:
    """Return users ranked by wins, ties broken by win ratio."""
    users = session.scalars(select(User).order_by(User.id)).all()
    users = sorted(users, key=lambda u: u.win_ratio, reverse=True)
    users = sorted(users, key=lambda u: u.wins, reverse=True)
    return UserForms(items=[user.to_form() for user in users])


@router.get("/games/average_attempts", response_model=StringMessage)
def get_average_attempts() -> StringMessage:
    """Return the cached average number of attempts remaining in active games."""
    return StringMessage(message=cache.get_value(MEMCACHE_MOVES_REMAINING) or "")


def cache_average_attempts(make_session: sessionmaker[Session]) -> None:
    """Cache the average attempts remaining of active games."""
    with make_session() as session:
        games = session.scalars(select(Game).where(Game.game_over.is_(False))).all()
    if games:
        average = sum(game.attempts_remaining for game in games) / len(games)
        cache.set_value(MEMCACHE_MOVES_REMAINING, f"The average moves remaining is {average:.2f}")
