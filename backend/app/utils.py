"""Общие утилиты: коды комнат, токены, время."""
from __future__ import annotations

import secrets
import time
from datetime import datetime, timezone

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_room_code(length: int = 5) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def generate_token(nbytes: int = 24) -> str:
    return secrets.token_urlsafe(nbytes)


def now_ms() -> int:
    return int(time.time() * 1000)


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
