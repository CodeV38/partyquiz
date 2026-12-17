"""Асинхронное подключение к SQLite через SQLAlchemy 2.x."""
from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import event, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import resolve_database_url, settings

DATABASE_URL = resolve_database_url(settings.database_url)
_is_sqlite = DATABASE_URL.startswith("sqlite")

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    future=True,
    connect_args={"check_same_thread": False, "timeout": 30} if _is_sqlite else {},
)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


if _is_sqlite:

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            # Встроенный lower() в SQLite не работает с кириллицей, поэтому
            # регистронезависимый поиск и проверка дублей идут через casefold().
            dbapi_connection.create_function(
                "casefold",
                1,
                lambda value: value.casefold() if isinstance(value, str) else value,
            )
        finally:
            cursor.close()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        yield session


def _apply_sqlite_migrations(sync_conn) -> None:
    """Лёгкие миграции SQLite для колонок, добавленных после первых релизов.

    Alembic в проекте не настроен, поэтому для уже существующей локальной БД
    добавляем недостающие колонки через ALTER TABLE (create_all их не добавляет).
    """
    inspector = inspect(sync_conn)
    tables = set(inspector.get_table_names())

    def existing_columns(table: str) -> set[str]:
        if table not in tables:
            return set()
        return {column["name"] for column in inspector.get_columns(table)}

    statements: list[str] = []
    if "is_wager" not in existing_columns("question_bank"):
        statements.append("ALTER TABLE question_bank ADD COLUMN is_wager BOOLEAN NOT NULL DEFAULT 0")
    if "is_wager" not in existing_columns("questions"):
        statements.append("ALTER TABLE questions ADD COLUMN is_wager BOOLEAN NOT NULL DEFAULT 0")
    if "wager_amount" not in existing_columns("answers"):
        statements.append("ALTER TABLE answers ADD COLUMN wager_amount INTEGER")
    for statement in statements:
        sync_conn.execute(text(statement))


async def init_db() -> None:
    # Импорт нужен, чтобы все модели были зарегистрированы в metadata.
    from app import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if _is_sqlite:
            await conn.run_sync(_apply_sqlite_migrations)


async def drop_db() -> None:
    from app import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
