"""Конфигурация приложения из переменных окружения и .env."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Настройки backend. Секреты никогда не должны иметь значений по умолчанию."""

    database_url: str = f"sqlite+aiosqlite:///{(PROJECT_ROOT / 'data' / 'partyquiz.db').as_posix()}"
    frontend_base_url: str = "http://localhost:5173"
    backend_base_url: str = "http://127.0.0.1:8000"

    admin_token: str = ""
    bot_api_secret: str = ""

    bot_token: str = ""
    bot_username: str = ""

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    max_upload_mb: int = 25
    max_siq_unpacked_mb: int = 200
    max_siq_files: int = 500

    media_dir: str = str(PROJECT_ROOT / "data" / "media")
    seed_dir: str = str(PROJECT_ROOT / "data")

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def media_path(self) -> Path:
        path = Path(self.media_dir)
        if not path.is_absolute():
            path = (PROJECT_ROOT / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def seed_path(self) -> Path:
        path = Path(self.seed_dir)
        if not path.is_absolute():
            path = (PROJECT_ROOT / path).resolve()
        return path


def resolve_database_url(url: str) -> str:
    """Преобразует относительный путь SQLite в абсолютный относительно корня проекта."""
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return url
    raw = url[len(prefix):]
    if raw == ":memory:" or raw.startswith("file:"):
        return url
    path = Path(raw)
    if path.is_absolute():
        return prefix + path.as_posix()
    # В .env.example путь указан как ../data/... относительно каталога backend.
    base = PROJECT_ROOT / "backend" if raw.startswith("..") else PROJECT_ROOT
    return prefix + (base / path).resolve().as_posix()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
