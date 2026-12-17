"""Генератор личных вопросов и дистракторов.

Чистые функции без зависимости от БД, чтобы их было легко тестировать.
"""
from __future__ import annotations

import json
import random
from typing import Any

from app.services.llm_client import (
    LLMNotConfiguredError,
    LLMRequestError,
    complete_json,
    get_llm_endpoints,
)

FALLBACK_POOLS: dict[str, list[str]] = {
    "games": ["Minecraft", "Dota 2", "The Witcher 3", "Fortnite", "GTA V", "Among Us", "Counter-Strike", "The Sims 4", "Elden Ring", "Portal 2"],
    "movies": ["Интерстеллар", "Матрица", "Титаник", "Начало", "Форрест Гамп", "Пятый элемент", "Назад в будущее", "Аватар", "Гарри Поттер", "Криминальное чтиво"],
    "series": ["Друзья", "Во все тяжкие", "Игра престолов", "Очень странные дела", "Шерлок", "Дом Дракона", "Ведьмак", "Чёрное зеркало", "Кухня", "Офис"],
    "cartoons": ["Шрек", "Король Лев", "Симпсоны", "Том и Джерри", "Зверополис", "Мадагаскар", "Гравити Фолз", "Рик и Морти", "Аладдин", "Мулан"],
    "color": ["синий", "красный", "зелёный", "жёлтый", "фиолетовый", "чёрный", "белый", "оранжевый", "розовый", "бирюзовый"],
    "food": ["пицца", "паста", "суши", "борщ", "пельмени", "шаурма", "бургер", "лазанья", "плов", "блины"],
    "city": ["Париж", "Токио", "Рим", "Барселона", "Нью-Йорк", "Лиссабон", "Прага", "Стамбул", "Вена", "Рейкьявик"],
    "superpower": ["полёт", "невидимость", "чтение мыслей", "телепортация", "суперсила", "управление временем", "сверхскорость", "превращение в животных", "левитация", "исцеление"],
    "habit": ["грызть ручки", "пить чай в три ночи", "разговаривать с собой", "ставить будильник за 10 минут", "ходить по комнате во время созвонов", "проверять холодильник просто так", "петь в душе", "забывать, зачем зашёл в комнату", "считать ступеньки", "переставлять вещи"],
    "music": ["The Beatles", "Queen", "Muse", "Radiohead", "Linkin Park", "Imagine Dragons", "Ария", "Кино", "Metallica", "Coldplay"],
    "drink": ["чай", "кофе", "какао", "лимонад", "морс", "апельсиновый сок", "минеральная вода", "смузи", "компот", "матча"],
    "book": ["Гарри Поттер", "Властелин колец", "Мастер и Маргарита", "1984", "Дюна", "Маленький принц", "Шерлок Холмс", "Игра престолов", "Автостопом по галактике", "Три товарища"],
    "talent": ["играть на гитаре", "готовить десерты", "рисовать", "быстро печатать", "запоминать имена", "танцевать", "пародировать голоса", "решать головоломки", "делать хорошие фото", "ориентироваться в городе"],
    "dream": ["космонавт", "врач", "учитель", "музыкант", "программист", "пожарный", "писатель", "дизайнер", "путешественник", "изобретатель"],
    "generic": ["кино", "музыка", "спорт", "путешествия", "книги", "кулинария", "технологии", "игры", "природа", "наука"],
}


def _visible_length(text: str) -> int:
    return len(text.strip())


def make_distractors(
    correct_answer: str,
    other_answers: list[str],
    category: str = "generic",
    rng: random.Random | None = None,
    count: int = 3,
) -> list[str]:
    """Подбирает уникальные неверные варианты: сначала чужие ответы, затем словарь."""
    rng = rng or random.Random()
    correct_key = correct_answer.strip().casefold()
    pool: list[str] = []
    seen = {correct_key}

    for answer in other_answers:
        cleaned = " ".join(str(answer).split())
        key = cleaned.casefold()
        if cleaned and key not in seen and _visible_length(cleaned) <= 120:
            seen.add(key)
            pool.append(cleaned)

    rng.shuffle(pool)
    result = pool[:count]

    if len(result) < count:
        fallback = FALLBACK_POOLS.get(category, FALLBACK_POOLS["generic"]) + FALLBACK_POOLS["generic"]
        for answer in fallback:
            key = answer.casefold()
            if key in seen:
                continue
            seen.add(key)
            result.append(answer)
            if len(result) == count:
                break

    # Крайний случай: если словарь исчерпан, добиваем нейтральными вариантами.
    suffix = 1
    while len(result) < count:
        candidate = f"Другой вариант {suffix}"
        suffix += 1
        if candidate.casefold() not in seen:
            seen.add(candidate.casefold())
            result.append(candidate)

    return result


def generate_personal_question(
    *,
    template: str,
    target_name: str,
    correct_answer: str,
    other_answers: list[str],
    category: str = "generic",
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Собирает один личный вопрос с 4 вариантами и индексом правильного."""
    rng = rng or random.Random()
    correct = " ".join(str(correct_answer).split())
    distractors = make_distractors(correct, other_answers, category=category, rng=rng)
    options = [correct, *distractors]
    rng.shuffle(options)
    return {
        "text": template.format(name=target_name),
        "options": options,
        "correct_option_index": options.index(correct),
        "correct_answer_text": correct,
    }


def generate_personal_questions(
    questions: list[dict[str, Any]],
    responses_by_question: dict[int, list[dict[str, Any]]],
    *,
    max_questions: int = 10,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """Строит список личных вопросов из анкет.

    questions: [{id, quiz_template, category}]
    responses_by_question: {question_id: [{display_name, answer_text, telegram_user_id}]}
    """
    rng = random.Random(seed)
    drafts: list[dict[str, Any]] = []

    for question in questions:
        qid = question["id"]
        responses = responses_by_question.get(qid, [])
        if not responses:
            continue
        template = question["quiz_template"]
        category = question.get("category", "generic")
        for target in responses:
            correct = " ".join(str(target.get("answer_text", "")).split())
            if not correct:
                continue
            others = [
                str(item.get("answer_text", ""))
                for item in responses
                if item is not target and item.get("display_name") != target.get("display_name")
            ]
            built = generate_personal_question(
                template=template,
                target_name=target["display_name"],
                correct_answer=correct,
                other_answers=others,
                category=category,
                rng=rng,
            )
            built.update(
                {
                    "survey_question_id": qid,
                    "target_display_name": target["display_name"],
                    "target_telegram_user_id": target.get("telegram_user_id"),
                }
            )
            drafts.append(built)

    rng.shuffle(drafts)
    return drafts[:max_questions]


def _collect_personal_specs(
    questions: list[dict[str, Any]],
    responses_by_question: dict[int, list[dict[str, Any]]],
    *,
    max_questions: int,
    rng: random.Random,
) -> list[dict[str, Any]]:
    """Собирает заготовки личных вопросов (без вариантов ответа) в случайном порядке."""
    specs: list[dict[str, Any]] = []
    for question in questions:
        qid = question["id"]
        responses = responses_by_question.get(qid, [])
        if not responses:
            continue
        template = question["quiz_template"]
        category = question.get("category", "generic")
        for target in responses:
            correct = " ".join(str(target.get("answer_text", "")).split())
            if not correct:
                continue
            other_answers = [
                str(item.get("answer_text", ""))
                for item in responses
                if item is not target and item.get("display_name") != target.get("display_name")
            ]
            specs.append(
                {
                    "survey_question_id": qid,
                    "template": template,
                    "category": category,
                    "target_name": target["display_name"],
                    "telegram_user_id": target.get("telegram_user_id"),
                    "correct_answer": correct,
                    "other_answers": other_answers,
                }
            )
    rng.shuffle(specs)
    return specs[:max_questions]


def _parse_distractors_response(
    parsed: Any,
    specs_by_id: dict[int, dict[str, Any]],
) -> dict[int, list[str]]:
    """Валидирует ответ LLM: id, список уникальных непустых дистракторов (до 3)."""
    raw_items = parsed.get("items") if isinstance(parsed, dict) else parsed
    if not isinstance(raw_items, list):
        raise ValueError("LLM вернул не список дистракторов")

    result: dict[int, list[str]] = {}
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        try:
            item_id = int(raw.get("id"))
        except (TypeError, ValueError):
            continue
        spec = specs_by_id.get(item_id)
        if spec is None:
            continue
        values = raw.get("distractors")
        if not isinstance(values, list):
            continue
        seen = {spec["correct_answer"].casefold()}
        clean: list[str] = []
        for value in values:
            candidate = " ".join(str(value).split())
            key = candidate.casefold()
            if not candidate or len(candidate) > 120 or key in seen:
                continue
            seen.add(key)
            clean.append(candidate)
            if len(clean) >= 3:
                break
        if clean:
            result[item_id] = clean

    if not result:
        raise ValueError("LLM не вернул ни одного корректного дистрактора")
    return result


async def _generate_distractors_batch(specs: list[dict[str, Any]]) -> dict[int, list[str]]:
    """Один обезличенный батч-запрос к LLM: только id, категория и правильный ответ.

    Имена участников, шаблоны вопросов и прочие персональные данные не отправляются.
    При недоступности LLM возвращает пустой словарь — вызывающий код добирает
    дистракторы локально.
    """
    if not specs or not get_llm_endpoints():
        return {}

    specs_by_id: dict[int, dict[str, Any]] = {}
    payload_items: list[dict[str, Any]] = []
    for idx, spec in enumerate(specs):
        specs_by_id[idx] = spec
        payload_items.append(
            {
                "id": idx,
                "category": spec["category"],
                "answer": spec["correct_answer"],
            }
        )

    prompt = (
        "Для каждого элемента входного JSON придумай 3 правдоподобных неверных варианта ответа "
        "(дистрактора) на ту же тему, что и правильный ответ. Не повторяй правильный ответ и не дублируй "
        "варианты. Верни строго JSON-объект вида "
        '{"items": [{"id": 0, "distractors": ["...", "...", "..."]}]}. '
        "Без имён, пояснений и markdown.\n"
        f"Входные данные (JSON): {json.dumps({'items': payload_items}, ensure_ascii=False)}"
    )
    messages = [
        {
            "role": "system",
            "content": "Ты придумываешь неверные варианты ответов для квиза на русском языке. Отвечай только JSON.",
        },
        {"role": "user", "content": prompt},
    ]
    try:
        return await complete_json(
            messages,
            temperature=0.7,
            validator=lambda parsed: _parse_distractors_response(parsed, specs_by_id),
        )
    except (LLMNotConfiguredError, LLMRequestError):
        return {}


async def generate_personal_questions_with_ai(
    questions: list[dict[str, Any]],
    responses_by_question: dict[int, list[dict[str, Any]]],
    *,
    max_questions: int = 10,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """Строит личные вопросы, генерируя дистракторы одним обезличенным батчем через LLM.

    Цепочка: основная LLM -> резервная LLM (внутри ``complete_json``) -> локальный
    fallback (ответы других участников + встроенный словарь ``make_distractors``).
    """
    rng = random.Random(seed)
    specs = _collect_personal_specs(questions, responses_by_question, max_questions=max_questions, rng=rng)
    if not specs:
        return []

    ai_distractors = await _generate_distractors_batch(specs)
    drafts: list[dict[str, Any]] = []
    for idx, spec in enumerate(specs):
        correct = spec["correct_answer"]
        # Сначала идут сгенерированные LLM варианты, затем ответы других игроков;
        # make_distractors отфильтрует дубли и добьёт недостающее из словаря.
        candidates = [*ai_distractors.get(idx, []), *spec["other_answers"]]
        distractors = make_distractors(correct, candidates, category=spec["category"], rng=rng)
        options = [correct, *distractors]
        rng.shuffle(options)
        drafts.append(
            {
                "text": spec["template"].format(name=spec["target_name"]),
                "options": options,
                "correct_option_index": options.index(correct),
                "correct_answer_text": correct,
                "survey_question_id": spec["survey_question_id"],
                "target_display_name": spec["target_name"],
                "target_telegram_user_id": spec["telegram_user_id"],
            }
        )
    return drafts
