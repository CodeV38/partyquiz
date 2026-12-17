"""Настройки Telegram-бота из корневого .env."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BOT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BOT_DIR.parent
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BOT_DIR / ".env")


@dataclass(frozen=True)
class BotConfig:
    bot_token: str
    bot_username: str
    backend_base_url: str
    bot_api_secret: str
    frontend_base_url: str


def get_config() -> BotConfig:
    return BotConfig(
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        bot_username=os.getenv("BOT_USERNAME", "").strip().lstrip("@"),
        backend_base_url=os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:8000").strip().rstrip("/"),
        bot_api_secret=os.getenv("BOT_API_SECRET", "").strip(),
        frontend_base_url=os.getenv("FRONTEND_BASE_URL", "http://localhost:5173").strip().rstrip("/"),
    )
