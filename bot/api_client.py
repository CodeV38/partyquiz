"""HTTP-клиент бота к внутреннему API PartyQuiz."""
from __future__ import annotations

from typing import Any

import httpx


class BackendError(RuntimeError):
    def __init__(self, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class BackendClient:
    def __init__(self, base_url: str, bot_secret: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.bot_secret = bot_secret
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"X-Bot-Secret": self.bot_secret}

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.request(method, url, headers=self._headers(), **kwargs)
        except httpx.HTTPError as exc:
            raise BackendError("Сервер PartyQuiz недоступен. Попробуйте чуть позже.") from exc
        if response.status_code == 204:
            return None
        if response.status_code >= 400:
            message = f"Ошибка сервера ({response.status_code})"
            try:
                payload = response.json()
                if isinstance(payload.get("detail"), str):
                    message = payload["detail"]
            except ValueError:
                pass
            raise BackendError(message, response.status_code)
        return response.json()

    async def get_room(self, room_code: str) -> dict[str, Any]:
        return await self._request("GET", f"/api/bot/rooms/{room_code}")

    async def get_survey_questions(self) -> list[dict[str, Any]]:
        return await self._request("GET", "/api/bot/survey-questions")

    async def get_submission(self, room_code: str, telegram_user_id: int) -> dict[str, Any] | None:
        try:
            return await self._request("GET", f"/api/bot/submissions/{room_code}/{telegram_user_id}")
        except BackendError as exc:
            if exc.status == 404:
                return None
            raise

    async def submit_survey(
        self,
        room_code: str,
        telegram_user_id: int,
        display_name: str,
        answers: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/bot/submissions",
            json={
                "room_code": room_code,
                "telegram_user_id": telegram_user_id,
                "display_name": display_name,
                "answers": answers,
            },
        )

    async def delete_submission(self, room_code: str, telegram_user_id: int) -> None:
        await self._request("DELETE", f"/api/bot/submissions/{room_code}/{telegram_user_id}")
