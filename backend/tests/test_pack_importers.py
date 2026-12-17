"""Тесты импорта JSON/CSV паков."""
from __future__ import annotations

import json

import pytest

from app.services.pack_importers import normalize_question_item, parse_csv_pack, parse_json_pack


def test_parse_json_pack_collects_errors_without_crashing():
    payload = {
        "questions": [
            {"text": "Вопрос 1?", "options": ["A", "B", "C", "D"], "correct_option_index": 1, "category": "general"},
            {"text": "Плохой", "options": ["A", "B"], "correct_option_index": 0},
        ]
    }
    items, errors = parse_json_pack(json.dumps(payload).encode("utf-8"))
    assert len(items) == 1
    assert len(errors) == 1
    assert items[0]["correct_option_index"] == 1
    assert items[0]["source"] == "api_import"


def test_parse_csv_pack_with_pipe_options_and_cp1251():
    content = "text;category;difficulty;options;correct_option_index\nСтолица России?;general;easy;Москва|Париж|Лондон|Рим;0\n"
    items, errors = parse_csv_pack(content.encode("cp1251"))
    assert errors == []
    assert len(items) == 1
    assert items[0]["options"][0] == "Москва"
    assert items[0]["text"] == "Столица России?"


def test_normalize_buzzer_requires_answer():
    with pytest.raises(ValueError):
        normalize_question_item({"text": "Кто это?", "question_type": "buzzer"})
    item = normalize_question_item({"text": "Кто это?", "question_type": "buzzer", "correct_answer_text": "Аня"})
    assert item["question_type"] == "buzzer"
    assert item["correct_answer_text"] == "Аня"
