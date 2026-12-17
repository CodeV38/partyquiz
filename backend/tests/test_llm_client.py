"""Тесты LLM-клиента: цепочка fallback, параметры DeepSeek/OpenRouter и обезличенный батч."""
from __future__ import annotations

import json

import httpx
import pytest

from app.config import settings
from app.services import ai_pack_generator, llm_client, question_generator
from app.services.llm_client import (
    LLMEndpoint,
    LLMNotConfiguredError,
    LLMRequestError,
    build_payload,
    complete_json,
    get_llm_endpoints,
)
from app.services.question_generator import generate_personal_questions_with_ai


class _FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("POST", "http://test/chat/completions")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError("http error", request=request, response=response)

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    def __init__(self, responses: list[_FakeResponse], captured: list[dict]):
        self._responses = list(responses)
        self._captured = captured

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, headers=None, json=None):
        self._captured.append({"url": url, "headers": headers, "payload": json})
        if not self._responses:
            raise AssertionError("Лишний запрос к LLM")
        return self._responses.pop(0)


def _install_fake_client(monkeypatch, responses: list[_FakeResponse]) -> list[dict]:
    captured: list[dict] = []
    factory = lambda timeout=None: _FakeAsyncClient(responses, captured)  # noqa: E731
    monkeypatch.setattr(llm_client.httpx, "AsyncClient", factory)
    return captured


def _completion(content: str) -> _FakeResponse:
    return _FakeResponse(200, {"choices": [{"message": {"content": content}}]})


def test_build_payload_deepseek_uses_thinking_and_json_mode():
    endpoint = LLMEndpoint("primary", "https://api.deepseek.com", "k", "deepseek-flash", thinking=False)
    payload = build_payload(endpoint, [{"role": "user", "content": "json"}])
    assert payload["thinking"] == {"type": "disabled"}
    assert payload["response_format"] == {"type": "json_object"}
    assert "reasoning" not in payload

    enabled = build_payload(
        LLMEndpoint("primary", "https://api.deepseek.com", "k", "deepseek-flash", thinking=True),
        [{"role": "user", "content": "json"}],
    )
    assert enabled["thinking"] == {"type": "enabled"}


def test_build_payload_openrouter_uses_reasoning_and_json_mode():
    endpoint = LLMEndpoint("primary", "https://openrouter.ai/api/v1", "k", "google/gemma-4-31b-it:free")
    payload = build_payload(endpoint, [{"role": "user", "content": "json"}])
    assert payload["reasoning"] == {"enabled": False}
    assert payload["response_format"] == {"type": "json_object"}
    assert "thinking" not in payload


def test_build_payload_generic_has_no_vendor_params_but_json_mode():
    endpoint = LLMEndpoint("primary", "https://api.example.com/v1", "k", "custom-model")
    payload = build_payload(endpoint, [{"role": "user", "content": "json"}])
    assert payload["response_format"] == {"type": "json_object"}
    assert "thinking" not in payload and "reasoning" not in payload


def test_get_llm_endpoints_resolves_primary_and_fallback(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "primary-key")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.deepseek.com")
    monkeypatch.setattr(settings, "llm_model", "deepseek-flash")
    monkeypatch.setattr(settings, "llm_thinking", False)
    monkeypatch.setattr(settings, "llm_fallback_api_key", "fallback-key")
    monkeypatch.setattr(settings, "llm_fallback_base_url", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(settings, "llm_fallback_model", "")

    endpoints = get_llm_endpoints()
    assert [e.name for e in endpoints] == ["primary", "fallback"]
    assert endpoints[0].base_url == "https://api.deepseek.com"
    assert endpoints[0].model == "deepseek-flash"
    assert endpoints[1].model == "openrouter/free"
    assert all(e.thinking is False for e in endpoints)


def test_get_llm_endpoints_empty_key_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "llm_fallback_api_key", "")
    assert get_llm_endpoints() == []


async def test_complete_json_falls_back_to_second_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "primary-key")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.deepseek.com")
    monkeypatch.setattr(settings, "llm_model", "deepseek-flash")
    monkeypatch.setattr(settings, "llm_thinking", False)
    monkeypatch.setattr(settings, "llm_fallback_api_key", "fallback-key")
    monkeypatch.setattr(settings, "llm_fallback_base_url", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(settings, "llm_fallback_model", "openrouter/free")

    captured = _install_fake_client(
        monkeypatch,
        [
            _FakeResponse(500, {"error": "down"}),
            _completion('{"ok": true}'),
        ],
    )
    result = await complete_json([{"role": "user", "content": "Answer in JSON"}])
    assert result == {"ok": True}
    assert len(captured) == 2
    assert captured[0]["url"] == "https://api.deepseek.com/chat/completions"
    assert captured[0]["payload"]["thinking"] == {"type": "disabled"}
    assert captured[1]["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured[1]["payload"]["reasoning"] == {"enabled": False}
    assert captured[1]["payload"]["model"] == "openrouter/free"


async def test_complete_json_retries_next_endpoint_on_invalid_payload(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "primary-key")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.deepseek.com")
    monkeypatch.setattr(settings, "llm_model", "deepseek-flash")
    monkeypatch.setattr(settings, "llm_thinking", False)
    monkeypatch.setattr(settings, "llm_fallback_api_key", "fallback-key")
    monkeypatch.setattr(settings, "llm_fallback_base_url", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(settings, "llm_fallback_model", "openrouter/free")

    _install_fake_client(
        monkeypatch,
        [_completion('{"broken": true}'), _completion('{"ok": 1}')],
    )

    def validator(parsed):
        if not parsed.get("ok"):
            raise ValueError("нет поля ok")
        return parsed

    assert await complete_json([{"role": "user", "content": "json"}], validator=validator) == {"ok": 1}


async def test_complete_json_raises_when_all_endpoints_fail(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "primary-key")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.deepseek.com")
    monkeypatch.setattr(settings, "llm_model", "deepseek-flash")
    monkeypatch.setattr(settings, "llm_thinking", False)
    monkeypatch.setattr(settings, "llm_fallback_api_key", "")
    _install_fake_client(monkeypatch, [_FakeResponse(503)])
    with pytest.raises(LLMRequestError):
        await complete_json([{"role": "user", "content": "json"}])


async def test_complete_json_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "llm_fallback_api_key", "")
    with pytest.raises(LLMNotConfiguredError):
        await complete_json([{"role": "user", "content": "json"}])


async def test_ai_pack_generator_uses_fallback_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "primary-key")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.deepseek.com")
    monkeypatch.setattr(settings, "llm_model", "deepseek-flash")
    monkeypatch.setattr(settings, "llm_thinking", False)
    monkeypatch.setattr(settings, "llm_fallback_api_key", "fallback-key")
    monkeypatch.setattr(settings, "llm_fallback_base_url", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(settings, "llm_fallback_model", "openrouter/free")

    valid = {
        "questions": [
            {
                "text": "Какая планета самая большая?",
                "options": ["Юпитер", "Марс", "Венера", "Меркурий"],
                "correct_option_index": 0,
            }
        ]
    }
    _install_fake_client(
        monkeypatch,
        [
            _completion("не json"),
            _completion(json.dumps(valid, ensure_ascii=False)),
        ],
    )
    items = await ai_pack_generator.generate_questions("Космос", "easy", "general", 1)
    assert len(items) == 1
    assert items[0]["text"] == "Какая планета самая большая?"
    assert items[0]["source"] == "ai_generated"
    assert items[0]["category"] == "general"


def _personal_fixture():
    questions = [{"id": 1, "quiz_template": "Любимая игра {name}?", "category": "games"}]
    responses = {
        1: [
            {"display_name": "Аня", "answer_text": "Minecraft", "telegram_user_id": 1},
            {"display_name": "Борис", "answer_text": "Dota 2", "telegram_user_id": 2},
        ]
    }
    return questions, responses


async def test_personal_questions_batch_is_strictly_anonymized(monkeypatch):
    questions, responses = _personal_fixture()
    captured: dict = {}

    monkeypatch.setattr(question_generator, "get_llm_endpoints", lambda: [object()])

    async def fake_complete_json(messages, **kwargs):
        captured["messages"] = messages
        captured["kwargs"] = kwargs
        return {
            0: ["The Sims 4", "Fortnite", "Terraria"],
            1: ["The Witcher 3", "Counter-Strike", "Portal 2"],
        }

    monkeypatch.setattr(question_generator, "complete_json", fake_complete_json)
    drafts = await generate_personal_questions_with_ai(questions, responses, max_questions=2, seed=42)

    assert len(drafts) == 2
    joined = json.dumps(captured["messages"], ensure_ascii=False)
    assert "Аня" not in joined
    assert "Борис" not in joined

    prompt = captured["messages"][1]["content"]
    payload = json.loads(prompt.split("Входные данные (JSON): ", 1)[1])
    assert len(payload["items"]) == 2
    assert all(set(item.keys()) == {"id", "category", "answer"} for item in payload["items"])
    assert {item["answer"] for item in payload["items"]} == {"Minecraft", "Dota 2"}
    assert all(item["category"] == "games" for item in payload["items"])

    for draft in drafts:
        assert len(draft["options"]) == 4
        assert draft["options"][draft["correct_option_index"]] == draft["correct_answer_text"]
        assert draft["text"].startswith("Любимая игра ")


async def test_personal_questions_fall_back_locally_when_llm_unavailable(monkeypatch):
    questions, responses = _personal_fixture()
    monkeypatch.setattr(question_generator, "get_llm_endpoints", lambda: [object()])

    async def failing_complete_json(messages, **kwargs):
        raise LLMRequestError("LLM API недоступен")

    monkeypatch.setattr(question_generator, "complete_json", failing_complete_json)
    drafts = await generate_personal_questions_with_ai(questions, responses, max_questions=2, seed=42)
    assert len(drafts) == 2
    assert all(len(d["options"]) == 4 for d in drafts)
    assert all(len({o.casefold() for o in d["options"]}) == 4 for d in drafts)


async def test_personal_questions_skip_llm_when_not_configured(monkeypatch):
    questions, responses = _personal_fixture()
    monkeypatch.setattr(question_generator, "get_llm_endpoints", lambda: [])

    async def must_not_be_called(*args, **kwargs):
        raise AssertionError("complete_json не должен вызываться без LLM_API_KEY")

    monkeypatch.setattr(question_generator, "complete_json", must_not_be_called)
    drafts = await generate_personal_questions_with_ai(questions, responses, max_questions=2, seed=42)
    assert len(drafts) == 2
