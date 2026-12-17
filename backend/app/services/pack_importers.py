"""Импорт паков вопросов из JSON и CSV."""
from __future__ import annotations

import csv
import io
import json
from typing import Any

ALLOWED_DIFFICULTIES = {"easy", "medium", "hard"}
ALLOWED_TYPES = {"multiple_choice", "speed_choice", "buzzer"}
ALLOWED_MEDIA = {"none", "image", "audio"}


def normalize_question_item(item: dict[str, Any]) -> dict[str, Any]:
    """Валидирует и нормализует один вопрос из внешнего пака."""
    if not isinstance(item, dict):
        raise ValueError("Элемент вопроса должен быть объектом")
    text = " ".join(str(item.get("text") or "").split())
    if len(text) < 3:
        raise ValueError("Текст вопроса слишком короткий")
    category = str(item.get("category") or "custom").strip()[:40] or "custom"
    difficulty = str(item.get("difficulty") or "medium").lower()
    if difficulty not in ALLOWED_DIFFICULTIES:
        raise ValueError(f"Недопустимая сложность: {difficulty}")
    question_type = str(item.get("question_type") or "multiple_choice").lower()
    if question_type not in ALLOWED_TYPES:
        raise ValueError(f"Недопустимый тип вопроса: {question_type}")
    media_type = str(item.get("media_type") or "none").lower()
    if media_type not in ALLOWED_MEDIA:
        raise ValueError(f"Недопустимый тип медиа: {media_type}")
    media_url = str(item.get("media_url") or "").strip() or None

    options = item.get("options")
    correct_index = item.get("correct_option_index")
    correct_text = str(item.get("correct_answer_text") or "").strip() or None

    if options is not None:
        if not isinstance(options, list) or len(options) != 4:
            raise ValueError("Нужно ровно 4 варианта ответа")
        options = [" ".join(str(option).split()) for option in options]
        if any(not option for option in options):
            raise ValueError("Пустой вариант ответа")
        if len({option.casefold() for option in options}) != 4:
            raise ValueError("Варианты ответа должны быть уникальны")
    else:
        options = None

    if question_type in ("multiple_choice", "speed_choice"):
        if not options:
            raise ValueError("Для вопроса с выбором нужны options")
        if not isinstance(correct_index, int) or not 0 <= correct_index < 4:
            raise ValueError("correct_option_index должен быть числом от 0 до 3")
        correct_text = correct_text or options[correct_index]
    else:
        if not correct_text and options and isinstance(correct_index, int) and 0 <= correct_index < 4:
            correct_text = options[correct_index]
        if not correct_text:
            raise ValueError("Для buzzer-вопроса нужен correct_answer_text")

    try:
        points = int(item.get("points", 1000))
    except (TypeError, ValueError):
        points = 1000
    try:
        time_limit = int(item.get("time_limit_sec", 20))
    except (TypeError, ValueError):
        time_limit = 20

    return {
        "category": category,
        "subcategory": (str(item.get("subcategory")).strip() or None) if item.get("subcategory") else None,
        "difficulty": difficulty,
        "question_type": question_type,
        "text": text,
        "media_type": media_type,
        "media_url": media_url,
        "options": options,
        "correct_option_index": correct_index if options else None,
        "correct_answer_text": correct_text,
        "points": max(100, points),
        "time_limit_sec": max(5, min(300, time_limit)),
        "source": "api_import",
    }


def parse_json_pack(data: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    try:
        parsed = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Файл не является корректным JSON") from exc
    if isinstance(parsed, dict):
        raw_items = parsed.get("questions") or parsed.get("items") or []
    elif isinstance(parsed, list):
        raw_items = parsed
    else:
        raise ValueError("Ожидается массив вопросов или объект с полем questions")
    if not isinstance(raw_items, list):
        raise ValueError("Поле questions должно быть массивом")

    items: list[dict[str, Any]] = []
    errors: list[str] = []
    for idx, raw in enumerate(raw_items, start=1):
        try:
            items.append(normalize_question_item(raw))
        except ValueError as exc:
            errors.append(f"Вопрос {idx}: {exc}")
    return items, errors


def parse_csv_pack(data: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1251", errors="replace")
    header_line = text.splitlines()[0] if text.splitlines() else ""
    delimiter = max((",", ";", "\t"), key=lambda candidate: header_line.count(candidate))
    if header_line.count(delimiter) == 0:
        delimiter = ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError("CSV пуст или не содержит заголовков")
    field_map = {name.strip().lower(): name for name in reader.fieldnames if name}
    if "text" not in field_map:
        raise ValueError("В CSV нет обязательной колонки text")

    items: list[dict[str, Any]] = []
    errors: list[str] = []
    for row_num, row in enumerate(reader, start=2):
        def get(key: str) -> str:
            original = field_map.get(key)
            return (row.get(original) or "").strip() if original else ""

        raw_options = get("options")
        options: list[str] | None = None
        if raw_options:
            if raw_options.startswith("["):
                try:
                    options = json.loads(raw_options)
                except json.JSONDecodeError:
                    options = None
            if options is None:
                separator = "|" if "|" in raw_options else ";"
                options = [part.strip() for part in raw_options.split(separator) if part.strip()]
        correct_raw = get("correct_option_index")
        try:
            correct_index = int(correct_raw) if correct_raw != "" else None
        except ValueError:
            correct_index = None
        item = {
            "category": get("category") or "custom",
            "subcategory": get("subcategory") or None,
            "difficulty": get("difficulty") or "medium",
            "question_type": get("question_type") or "multiple_choice",
            "text": get("text"),
            "media_type": get("media_type") or "none",
            "media_url": get("media_url") or None,
            "options": options,
            "correct_option_index": correct_index,
            "correct_answer_text": get("correct_answer_text") or None,
        }
        try:
            items.append(normalize_question_item(item))
        except ValueError as exc:
            errors.append(f"Строка {row_num}: {exc}")
    return items, errors
