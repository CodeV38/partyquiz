"""Тесты генератора личных вопросов и дистракторов."""
from __future__ import annotations

import random

import pytest

from app.services.question_generator import (
    FALLBACK_POOLS,
    generate_personal_question,
    generate_personal_questions,
    make_distractors,
)


def test_distractors_prefer_other_answers_and_are_unique():
    distractors = make_distractors("Minecraft", ["Minecraft", "Dota 2", "dota 2", "The Sims", "Portal 2"], "games", random.Random(1))
    assert len(distractors) == 3
    assert len({d.casefold() for d in distractors}) == 3
    assert all(d.casefold() != "minecraft" for d in distractors)
    assert "Dota 2" in distractors


def test_distractors_fallback_for_unknown_category():
    distractors = make_distractors("Уникальный ответ", [], "unknown_category", random.Random(2))
    assert len(distractors) == 3
    assert len({d.casefold() for d in distractors}) == 3
    assert "Уникальный ответ".casefold() not in {d.casefold() for d in distractors}
    assert any(d in FALLBACK_POOLS["generic"] for d in distractors)


def test_generate_personal_question_has_four_options_and_correct_index():
    result = generate_personal_question(
        template="Какая любимая игра у {name}?",
        target_name="Аня",
        correct_answer="Minecraft",
        other_answers=["Dota 2", "The Sims 4"],
        category="games",
        rng=random.Random(3),
    )
    assert result["text"] == "Какая любимая игра у Аня?"
    assert len(result["options"]) == 4
    assert len({o.casefold() for o in result["options"]}) == 4
    assert result["options"][result["correct_option_index"]] == "Minecraft"
    assert result["correct_answer_text"] == "Minecraft"


def test_generate_personal_questions_respects_max_and_skips_empty_answers():
    questions = [
        {"id": 1, "quiz_template": "Любимая игра {name}?", "category": "games"},
        {"id": 2, "quiz_template": "Любимый фильм {name}?", "category": "movies"},
    ]
    responses = {
        1: [
            {"display_name": "Аня", "answer_text": "Minecraft", "telegram_user_id": 1},
            {"display_name": "Борис", "answer_text": "Dota 2", "telegram_user_id": 2},
            {"display_name": "Вова", "answer_text": "  ", "telegram_user_id": 3},
        ],
        2: [
            {"display_name": "Аня", "answer_text": "Интерстеллар", "telegram_user_id": 1},
        ],
    }
    drafts = generate_personal_questions(questions, responses, max_questions=2, seed=42)
    assert len(drafts) == 2
    assert all(len(d["options"]) == 4 for d in drafts)
    assert all(d["correct_answer_text"] for d in drafts)
    texts = [d["text"] for d in drafts]
    assert all("Вова" not in text for text in texts)
    # Детерминированность при одинаковом seed.
    assert drafts == generate_personal_questions(questions, responses, max_questions=2, seed=42)


@pytest.mark.parametrize("category", ["movies", "series", "cartoons", "color", "food", "city", "superpower", "habit", "music", "drink", "book", "talent", "dream"])
def test_fallback_pools_have_enough_items(category: str):
    assert len(FALLBACK_POOLS[category]) >= 3
