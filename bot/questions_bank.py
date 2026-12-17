"""Вспомогательные функции для текстов вопросов анкеты.

Основной источник вопросов — backend (`/api/bot/survey-questions`),
чтобы бот и сайт всегда использовали один и тот же список.
"""
from __future__ import annotations

DEFAULT_SKIP_LABEL = "Пропустить"
DEFAULT_KEEP_LABEL = "Оставить как есть"
ANSWER_MAX_LENGTH = 300


def clean_answer(value: str | None) -> str:
    return " ".join((value or "").split())[:ANSWER_MAX_LENGTH]


def format_question(index: int, total: int, prompt: str, current_answer: str | None = None) -> str:
    lines = [f"Вопрос {index + 1} из {total}", "", prompt]
    if current_answer:
        lines.extend(["", f"Текущий ответ: {current_answer}"])
    return "\n".join(lines)


def parse_room_payload(raw: str | None) -> str | None:
    """Разбирает deep-link payload вида room_ABC12 или просто ABC12."""
    if not raw:
        return None
    payload = raw.strip()
    if payload.lower().startswith("room_"):
        payload = payload[5:]
    payload = payload.strip().upper()
    if 4 <= len(payload) <= 12 and payload.isalnum():
        return payload
    return None
