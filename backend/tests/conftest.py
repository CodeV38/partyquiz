"""Общие фикстуры тестов backend."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest_asyncio

# Важно: переменные окружения должны быть заданы до импорта app.database/app.config.
_TEST_DB = Path(tempfile.gettempdir()) / f"partyquiz_test_{os.getpid()}.db"
for _suffix in ("", "-wal", "-shm"):
    try:
        Path(str(_TEST_DB) + _suffix).unlink()
    except FileNotFoundError:
        pass

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///" + _TEST_DB.as_posix()
os.environ["BOT_API_SECRET"] = "test-bot-secret"
os.environ["ADMIN_TOKEN"] = ""
os.environ["FRONTEND_BASE_URL"] = "http://localhost:5173"
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_FALLBACK_API_KEY"] = ""


@pytest_asyncio.fixture(autouse=True)
async def reset_database():
    from app.database import drop_db, init_db

    await drop_db()
    await init_db()
    yield
