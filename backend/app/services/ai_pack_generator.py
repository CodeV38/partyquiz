"""Опциональная генерация паков вопросов через OpenAI-совместимый LLM API.

Работает через цепочку primary -> fallback из ``llm_client``: если основная LLM
недоступна или вернула невалидный ответ, запрос автоматически повторяется на
резервной LLM (если она настроена).
"""
from __future__ import annotations

from typing import Any

from app.services.llm_client import (
    LLMNotConfiguredError,
    LLMRequestError,
    _extract_json,
    complete_json,
)
from app.services.pack_importers import normalize_question_item

__all__ = ["AIUnavailableError", "AIGenerationError", "generate_questions", "_extract_json"]


class AIUnavailableError(RuntimeError):
    pass


class AIGenerationError(RuntimeError):
    pass


def _build_validator(
    difficulty: str,
    category: str,
    count: int,
):
    """Возвращает валидатор ответа LLM для одного эндпоинта цепочки."""

    def validate(parsed: Any) -> list[dict[str, Any]]:
        raw_items = parsed.get("questions") if isinstance(parsed, dict) else parsed
        if not isinstance(raw_items, list):
            raise ValueError("LLM вернул не список вопросов")

        items: list[dict[str, Any]] = []
        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            candidate = dict(raw)
            candidate.setdefault("category", category)
            candidate.setdefault("difficulty", difficulty)
            candidate.setdefault("question_type", "multiple_choice")
            try:
                item = normalize_question_item(candidate)
            except ValueError:
                continue
            item["source"] = "ai_generated"
            items.append(item)
            if len(items) >= count:
                break
        if not items:
            raise ValueError("LLM не вернул ни одного корректного вопроса")
        return items

    return validate


async def generate_questions(
    topic: str,
    difficulty: str = "medium",
    category: str = "custom",
    count: int = 5,
) -> list[dict[str, Any]]:
    count = max(1, min(count, 15))
    prompt = (
        f"Придумай {count} развлекательных вопросов для квиза на тему «{topic}» "
        f"сложности {difficulty}. Верни строго JSON-объект вида "
        '{"questions": [{"text": "...", "options": ["...", "...", "...", "..."], '
        '"correct_option_index": 0, "correct_answer_text": "...", "difficulty": "' + difficulty + '"}]}. '
        "В каждом вопросе ровно 4 уникальных варианта, правильный ответ один, без пояснений и markdown."
    )
    messages = [
        {
            "role": "system",
            "content": "Ты составляешь корректные викторинные вопросы на русском языке. Отвечай только JSON.",
        },
        {"role": "user", "content": prompt},
    ]
    try:
        return await complete_json(
            messages,
            temperature=0.7,
            validator=_build_validator(difficulty, category, count),
        )
    except LLMNotConfiguredError as exc:
        raise AIUnavailableError("LLM_API_KEY не настроен в .env") from exc
    except LLMRequestError as exc:
        raise AIGenerationError(str(exc)) from exc
