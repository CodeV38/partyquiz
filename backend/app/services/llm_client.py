"""Общий клиент OpenAI-совместимых LLM с цепочкой primary -> fallback.

Поддерживает:
- DeepSeek: отключение/включение рассуждений через ``thinking``;
- OpenRouter: отключение/включение рассуждений через ``reasoning.enabled``;
- прочие OpenAI-совместимые API: без вендорских параметров;
- JSON-режим (``response_format: {"type": "json_object"}``) для всех запросов.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Callable, TypeVar
from urllib.parse import urlparse

import httpx

from app.config import settings

T = TypeVar("T")

DEFAULT_LLM_BASE_URL = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_MODEL = "deepseek-flash"
DEFAULT_OPENROUTER_MODEL = "openrouter/free"


class LLMNotConfiguredError(RuntimeError):
    """Ни один LLM-эндпоинт не настроен (LLM_API_KEY пуст)."""


class LLMRequestError(RuntimeError):
    """Не удалось получить валидный JSON ни от одного LLM-эндпоинта."""


@dataclass(frozen=True)
class LLMEndpoint:
    """Одно звено цепочки LLM (основное или резервное)."""

    name: str
    base_url: str
    api_key: str
    model: str
    thinking: bool = False


def _provider_kind(base_url: str) -> str:
    """Определяет вендора по хосту, чтобы выбрать синтаксис отключения рассуждений."""
    host = (urlparse(base_url).netloc or base_url).lower()
    if "openrouter" in host:
        return "openrouter"
    if "deepseek" in host:
        return "deepseek"
    return "generic"


def _guess_model(base_url: str, fallback_model: str) -> str:
    """Подбирает модель по умолчанию для известных хостов."""
    kind = _provider_kind(base_url)
    if kind == "openrouter":
        return DEFAULT_OPENROUTER_MODEL
    if kind == "deepseek":
        return DEFAULT_DEEPSEEK_MODEL
    return fallback_model


def get_llm_endpoints() -> list[LLMEndpoint]:
    """Собирает список доступных эндпоинтов: основная LLM, затем резервная."""
    endpoints: list[LLMEndpoint] = []
    thinking = bool(settings.llm_thinking)

    primary_base = (settings.llm_base_url or DEFAULT_LLM_BASE_URL).strip()
    primary_model = (settings.llm_model or "").strip() or _guess_model(primary_base, DEFAULT_DEEPSEEK_MODEL)
    primary_key = (settings.llm_api_key or "").strip()
    if primary_key:
        endpoints.append(
            LLMEndpoint(
                name="primary",
                base_url=primary_base.rstrip("/"),
                api_key=primary_key,
                model=primary_model,
                thinking=thinking,
            )
        )

    fallback_key = (settings.llm_fallback_api_key or "").strip()
    if fallback_key:
        fallback_base = (settings.llm_fallback_base_url or "").strip() or primary_base
        fallback_model = (settings.llm_fallback_model or "").strip() or _guess_model(fallback_base, primary_model)
        endpoints.append(
            LLMEndpoint(
                name="fallback",
                base_url=fallback_base.rstrip("/"),
                api_key=fallback_key,
                model=fallback_model,
                thinking=thinking,
            )
        )

    return endpoints


def build_payload(
    endpoint: LLMEndpoint,
    messages: list[dict[str, str]],
    *,
    temperature: float | None = 0.7,
) -> dict[str, Any]:
    """Собирает тело запроса к /chat/completions под конкретного провайдера."""
    payload: dict[str, Any] = {
        "model": endpoint.model,
        "messages": messages,
        # JSON-режим используем всегда: промпты требуют ответ строго в JSON.
        "response_format": {"type": "json_object"},
    }
    if temperature is not None:
        payload["temperature"] = temperature

    kind = _provider_kind(endpoint.base_url)
    if kind == "deepseek":
        payload["thinking"] = {"type": "enabled" if endpoint.thinking else "disabled"}
    elif kind == "openrouter":
        payload["reasoning"] = {"enabled": endpoint.thinking}
    # Для прочих OpenAI-совместимых API вендорские параметры не добавляем.

    return payload


def _extract_json(content: str) -> Any:
    """Извлекает JSON из ответа модели, снимая возможные markdown-ограждения."""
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


async def complete_json(
    messages: list[dict[str, str]],
    *,
    temperature: float | None = 0.7,
    validator: Callable[[Any], T] | None = None,
    timeout: float = 60.0,
) -> T:
    """Отправляет запрос в JSON-режиме и перебирает эндпоинты до первого успешного.

    ``validator`` вызывается для каждого ответа и должен вернуть нормализованный
    результат или бросить ``ValueError``; в последнем случае пробуется следующий
    эндпоинт цепочки.
    """
    endpoints = get_llm_endpoints()
    if not endpoints:
        raise LLMNotConfiguredError("LLM_API_KEY не настроен в .env")

    errors: list[str] = []
    async with httpx.AsyncClient(timeout=timeout) as client:
        for endpoint in endpoints:
            url = endpoint.base_url.rstrip("/") + "/chat/completions"
            headers = {
                "Authorization": f"Bearer {endpoint.api_key}",
                "Content-Type": "application/json",
            }
            payload = build_payload(endpoint, messages, temperature=temperature)
            try:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    raise ValueError("LLM вернул пустой ответ")
                parsed = _extract_json(content)
                return validator(parsed) if validator is not None else parsed  # type: ignore[return-value]
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
                errors.append(f"{endpoint.name} ({endpoint.model}): {exc}")

    raise LLMRequestError("LLM API недоступен: " + "; ".join(errors))
