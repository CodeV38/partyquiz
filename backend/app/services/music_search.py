"""Поиск 30-секундных музыкальных превью через iTunes Search API."""
from __future__ import annotations

import time
from typing import Any

import httpx

ITUNES_URL = "https://itunes.apple.com/search"
_CACHE: dict[tuple[str, int], tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL = 600


def _map_item(item: dict[str, Any]) -> dict[str, Any]:
    artwork = item.get("artworkUrl100") or item.get("artworkUrl60")
    if isinstance(artwork, str):
        artwork = artwork.replace("100x100bb", "300x300bb")
    return {
        "track_name": str(item.get("trackName") or "Без названия"),
        "artist": str(item.get("artistName") or "Неизвестный исполнитель"),
        "collection": item.get("collectionName"),
        "preview_url": item.get("previewUrl"),
        "artwork_url": artwork,
        "track_url": item.get("trackViewUrl"),
    }


async def search_itunes(query: str, limit: int = 10) -> list[dict[str, Any]]:
    query = " ".join(query.split())
    if not query:
        return []
    limit = max(1, min(limit, 25))
    cache_key = (query.casefold(), limit)
    cached = _CACHE.get(cache_key)
    if cached and time.time() - cached[0] < _CACHE_TTL:
        return cached[1]

    params = {"term": query, "media": "music", "entity": "song", "limit": limit}
    headers = {"User-Agent": "PartyQuiz/1.0 (+local quiz app)"}
    async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
        response = await client.get(ITUNES_URL, params=params)
        response.raise_for_status()
        payload = response.json()
    items = [_map_item(item) for item in payload.get("results", []) if isinstance(item, dict)]
    _CACHE[cache_key] = (time.time(), items)
    return items
