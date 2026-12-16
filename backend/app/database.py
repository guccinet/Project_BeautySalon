from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Base class for SQLAlchemy ORM models."""


def normalize_database_url(database_url: str) -> str:
    url = database_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    return url


def _make_engine(database_url: str) -> Engine:
    normalized = normalize_database_url(database_url)
    if normalized.startswith("sqlite"):
        return create_engine(
            normalized,
            connect_args={"check_same_thread": False},
            future=True,
        )
    return create_engine(
        normalized,
        pool_pre_ping=True,
        pool_recycle=300,
        future=True,
    )


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def ensure_schema_columns(target_engine: Engine) -> None:
    """Safely add newly introduced columns to existing SQLite tables if missing."""
    if not str(target_engine.url).startswith("sqlite"):
        return

    migrations = {
        "shop_settings": [
            ("reminder_minutes_before", "INTEGER NOT NULL DEFAULT 30"),
            ("admin_password_hash", "VARCHAR(256)"),
        ],
        "bookings": [
            ("reminder_sent_at", "DATETIME"),
        ],
    }

    with target_engine.begin() as conn:
        for table_name, columns in migrations.items():
            rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
            if not rows:
                continue
            existing = {row[1] for row in rows}
            for col_name, col_def in columns:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
