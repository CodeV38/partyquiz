import httpx
import pytest

from app.game_engine import GameError
from app.main import app
from app.runtime import engine


@pytest.mark.asyncio
async def test_player_questions_are_private_and_build_once():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
        created = (await api.post("/api/rooms", json={"allow_self_answer": True})).json()
        code = created["room"]["code"]
        path = f"/api/rooms/{code}/player-questions"
        host = {"X-Host-Token": created["host_token"]}
        author = (await api.post(f"/api/rooms/{code}/players", json={"name":"Автор"})).json()
        other = (await api.post(f"/api/rooms/{code}/players", json={"name":"Игрок"})).json()
        author_headers = {"X-Player-Token": author["player_token"]}
        other_headers = {"X-Player-Token": other["player_token"]}
        payload = {"text":"Столица Италии?", "correct_answer_text":"Рим"}
        assert (await api.post(path, json=payload)).status_code == 403
        assert (await api.post(path, json={"text":"   ", "correct_answer_text":"Рим"}, headers=author_headers)).status_code == 422
        response = await api.post(path, json=payload, headers=author_headers)
        assert response.status_code == 201
        question_id = response.json()["id"]
        assert (await api.post(path, json=payload, headers=author_headers)).status_code == 409
        assert (await api.get(path, headers=other_headers)).status_code == 403
        assert (await api.get(path+"/mine", headers=other_headers)).json() == []
        assert (await api.get(path+"/mine", headers=author_headers)).json()[0]["correct_answer_text"] == "Рим"
        assert (await api.get(path, headers=host)).json()[0]["correct_answer_text"] == "Рим"
        public = (await api.get(f"/api/rooms/{code}")).text
        assert "Столица Италии" not in public and "correct_answer_text" not in public
        build = {"question_ids":[question_id]}
        assert (await api.post(path+"/build", json=build, headers=other_headers)).status_code == 403
        assert (await api.post(path+"/build", json={"question_ids":[question_id+1]}, headers=host)).status_code == 409
        created_round = await api.post(path+"/build", json=build, headers=host)
        assert created_round.status_code == 201
        assert created_round.json()["questions_count"] == 1
        assert (await api.post(path+"/build", json=build, headers=host)).status_code == 409
        await engine.host_start_game(code)
        assert (await api.post(path, json={"text":"Столица Франции?", "correct_answer_text":"Париж"}, headers=author_headers)).status_code == 409
        await engine.host_show_question(code)
        try:
            a = await engine.send_initial_state(code, "player", author["player_id"])
            b = await engine.send_initial_state(code, "player", other["player_id"])
            assert a["can"]["is_observer"] and not a["question"]["is_personal"]
            assert a["total_eligible"] == 1
            assert not b["can"]["is_observer"] and b["question"]["correct_answer_text"] is None
            instance = b["question"]["instance_id"]
            with pytest.raises(GameError):
                await engine.press_buzzer(code, author["player_id"], instance)
            await engine.press_buzzer(code, other["player_id"], instance)
            await engine.host_judge_buzzer(code, True)
            screen = await engine.send_initial_state(code, "screen", None)
            assert screen["question"]["correct_answer_text"] == "Рим"
        finally:
            engine._cancel_timer(code)


@pytest.mark.asyncio
async def test_host_access_recovery_requires_configured_admin(monkeypatch):
    from app.config import settings

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
        created = (await api.post("/api/rooms", json={})).json()
        path = f"/api/rooms/{created['room']['code']}/host-access"
        assert (await api.post(path)).status_code == 403
        monkeypatch.setattr(settings, "admin_token", "qa-admin-token")
        assert (await api.post(path)).status_code == 401
        assert (await api.post(path, headers={"X-Admin-Token":"wrong"})).status_code == 401
        result = await api.post(path, headers={"X-Admin-Token":"qa-admin-token"})
        assert result.json()["host_token"] == created["host_token"]
