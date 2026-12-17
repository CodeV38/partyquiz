"""Опциональная генерация паков вопросов через OpenAI-совместимый LLM API."""
from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config import settings
from app.services.pack_importers import normalize_question_item


class AIUnavailableError(RuntimeError):
    pass


class AIGenerationError(RuntimeError):
    pass


def _extract_json(content: str) -> Any:
    text = content.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = min([pos for pos in (text.find("{"), text.find("[")) if pos >= 0], default=-1)
        end = max(text.rfind("}"), text.rfind("]"))
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


async def generate_questions(
    topic: str,
    difficulty: str = "medium",
    category: str = "custom",
    count: int = 5,
) -> list[dict[str, Any]]:
    if not settings.openai_api_key:
        raise AIUnavailableError("OPENAI_API_KEY не настроен в .env")
    count = max(1, min(count, 15))
    prompt = (
        f"Придумай {count} развлекательных вопросов для квиза на тему «{topic}» "
        f"сложности {difficulty}. Верни строго JSON-объект вида "
        '{"questions": [{"text": "...", "options": ["...", "...", "...", "..."], '
        '"correct_option_index": 0, "correct_answer_text": "...", "difficulty": "' + difficulty + '"}]}. '
        "В каждом вопросе ровно 4 уникальных варианта, правильный ответ один, без пояснений и markdown."
    )
    url = settings.openai_base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    payload = {
        "model": settings.openai_model,
        "messages": [
            {"role": "system", "content": "Ты составляешь корректные викторинные вопросы на русском языке. Отвечай только JSON."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        raise AIGenerationError(f"LLM API недоступен: {exc}") from exc

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIGenerationError("LLM API вернул неожиданный ответ") from exc

    try:
        parsed = _extract_json(content)
    except (ValueError, json.JSONDecodeError) as exc:
        raise AIGenerationError("LLM вернул не-JSON ответ") from exc

    raw_items = parsed.get("questions") if isinstance(parsed, dict) else parsed
    if not isinstance(raw_items, list):
        raise AIGenerationError("LLM вернул не список вопросов")

    items: list[dict[str, Any]] = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        raw.setdefault("category", category)
        raw.setdefault("difficulty", difficulty)
        raw.setdefault("question_type", "multiple_choice")
        try:
            item = normalize_question_item(raw)
        except ValueError:
            continue
        item["source"] = "ai_generated"
        items.append(item)
        if len(items) >= count:
            break
    if not items:
        raise AIGenerationError("LLM не вернул ни одного корректного вопроса")
    return items
