from collections.abc import Generator
from datetime import timezone

from sqlalchemy import DateTime, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.config import settings

# Render (and Heroku before it) hand out Postgres connection strings using
# the legacy "postgres://" scheme; SQLAlchemy 1.4+ only recognizes
# "postgresql://" for the default psycopg2 dialect and raises on the old
# one. Normalizing here means DATABASE_URL can be used as-is regardless of
# which scheme the platform emits.
database_url = settings.database_url
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}

engine = create_engine(database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class AwareDateTime(TypeDecorator):
    """DateTime(timezone=True) that guarantees a timezone-aware Python value
    on read. SQLite hands back naive datetimes even for values that were
    written as UTC-aware, which silently breaks both Python-side arithmetic
    against a fresh aware datetime and, worse, API serialization: a naive
    value serializes without a UTC suffix, so `new Date(...)` on the frontend
    misinterprets it as local time instead of UTC. All values written through
    this app are UTC, so a naive value read back is always UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
