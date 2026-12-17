"""Зависимости FastAPI: проверка администратора и секрета Telegram-бота."""
from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, Query, status

from app.config import settings


def _secret_matches(expected: str, provided: str | None) -> bool:
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


def require_admin(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    token: str | None = Query(default=None),
) -> None:
    """Если ADMIN_TOKEN не задан — локальная разработка без токена; иначе обязателен."""
    if not settings.admin_token:
        return
    provided = x_admin_token or token
    if not _secret_matches(settings.admin_token, provided):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется токен администратора")


def require_bot_secret(x_bot_secret: str | None = Header(default=None, alias="X-Bot-Secret")) -> None:
    if not settings.bot_api_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="BOT_API_SECRET не настроен в .env",
        )
    if not _secret_matches(settings.bot_api_secret, x_bot_secret):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный секрет бота")
