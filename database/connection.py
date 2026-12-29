"""SQLAlchemy database engine, session management, and safe initialization."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config.settings import get_settings

logger = logging.getLogger("researchpilot.database")


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker[Session]] = None


def _configure_sqlite_pragmas(dbapi_connection, connection_record) -> None:
    """Enable foreign keys and WAL mode for SQLite reliability."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
    except Exception:
        pass
    finally:
        cursor.close()


def get_engine(database_url: Optional[str] = None) -> Engine:
    """Return or initialize the SQLAlchemy engine."""
    global _engine, _SessionLocal
    if _engine is not None and database_url is None:
        return _engine

    url = database_url or get_settings().resolved_database_url
    connect_args = {"check_same_thread": False, "timeout": 30} if url.startswith("sqlite") else {}
    engine = create_engine(url, echo=False, future=True, connect_args=connect_args)

    if url.startswith("sqlite"):
        event.listen(engine, "connect", _configure_sqlite_pragmas)

    _engine = engine
    _SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the active sessionmaker factory."""
    global _SessionLocal
    if _SessionLocal is None:
        get_engine()
    assert _SessionLocal is not None
    return _SessionLocal


@contextmanager
def get_db() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session scope."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_engine(database_url: Optional[str] = None) -> Engine:
    """Dispose existing engine and bind a new one (used primarily in tests)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None
    return get_engine(database_url=database_url)


def _apply_safe_column_migrations(engine: Engine) -> None:
    """Add any missing columns on existing tables without destroying persisted data."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    for table_name, table in Base.metadata.tables.items():
        if table_name not in existing_tables:
            continue
        existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
        for col in table.columns:
            if col.name in existing_cols:
                continue
            col_type = col.type.compile(engine.dialect)
            default_clause = ""
            if col.nullable is False:
                if col.default is not None and isinstance(col.default.arg, (str, int, float, bool)):
                    val = col.default.arg
                    if isinstance(val, bool):
                        default_clause = f" DEFAULT {1 if val else 0}"
                    elif isinstance(val, str):
                        default_clause = f" DEFAULT '{val}'"
                    else:
                        default_clause = f" DEFAULT {val}"
                elif "INT" in col_type.upper():
                    default_clause = " DEFAULT 0"
                elif "BOOL" in col_type.upper():
                    default_clause = " DEFAULT 0"
                else:
                    default_clause = " DEFAULT ''"
            stmt = f'ALTER TABLE "{table_name}" ADD COLUMN "{col.name}" {col_type}{default_clause}'
            try:
                with engine.begin() as conn:
                    conn.execute(text(stmt))
                logger.info("Applied additive migration: %s", stmt)
            except Exception as exc:
                logger.warning("Skipped migration %s: %s", stmt, exc)


def init_db(database_url: Optional[str] = None) -> Engine:
    """Idempotently initialize all database tables without dropping existing data."""
    # Ensure all models are imported before create_all
    import database.models  # noqa: F401

    engine = get_engine(database_url=database_url)
    Base.metadata.create_all(bind=engine)
    _apply_safe_column_migrations(engine)
    logger.info("Database initialized successfully at %s", engine.url)
    return engine
