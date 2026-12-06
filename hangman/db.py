"""Database setup: SQLAlchemy replaces the App Engine NDB datastore."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Declarative base for all tables."""


def make_sessionmaker(database_url: str) -> sessionmaker[Session]:
    """Create the engine and tables for database_url and return a session factory."""
    # Import the models so their tables are registered on Base.metadata.
    from hangman import game, score, user  # noqa: F401

    options: dict = {}
    if database_url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            # Share one connection so every session sees the same in-memory database.
            options["poolclass"] = StaticPool
    engine = create_engine(database_url, **options)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)
