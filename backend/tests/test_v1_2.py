"""Репетиция и одноразовый вход на пульт."""
import asyncio

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.database import async_session_factory
from app.main import app
from app.models import QuestionHistory
from app.routers import rooms
from app.runtime import engine

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def client():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
        yield api
    for code in list(engine._timers):
        engine._cancel_timer(code)
    for task in list(engine.rehearsal.tasks.values()):
        task.cancel()
    rooms._tickets.clear()


async def test_remote_pairing(client):
    room, other = [(await client.post("/api/rooms", json={})).json() for _ in range(2)]
    path = "/api/rooms/" + room["room"]["code"] + "/remote"
    headers = {"X-Host-Token": room["host_token"]}
    assert (await client.post(path)).status_code == 403
    old = (await client.post(path, headers=headers)).json()
    new = (await client.post(path, headers=headers)).json()
    assert (await client.post(path + "/claim", json=old)).status_code == 403
    wrong = "/api/rooms/" + other["room"]["code"] + "/remote/claim"
    assert (await client.post(wrong, json=new)).status_code == 403
    results = await asyncio.gather(*(client.post(path + "/claim", json=new) for _ in range(2)))
    assert sorted(r.status_code for r in results) == [200, 403]
    assert next(r.json()["host_token"] for r in results if r.is_success) == room["host_token"]
    expired = (await client.post(path, headers=headers)).json()
    rooms._tickets[room["room"]["code"]] = (expired["ticket"], 0)
    assert (await client.post(path + "/claim", json=expired)).status_code == 403


async def test_rehearsal(client, monkeypatch):
    from app.services import rehearsal

    monkeypatch.setattr(rehearsal, "BOT_DELAY", 0.05)
    normal = (await client.post("/api/rooms", json={})).json()["room"]
    assert normal["players"] == [] and normal["rounds"] == []
    demo = (await client.post("/api/rooms", json={"rehearsal": True})).json()["room"]
    code = demo["code"]

    async def view():
        return await engine.send_initial_state(code, "screen", None)

    assert len(demo["players"]) == 3
    await engine.host_start_game(code)
    for i in range(4):
        if i == 3:
            await engine.rehearsal.tasks[code]
            assert (await view())["wager"]["submitted_count"] == 3
        await engine.host_show_question(code)
        if i == 0:
            await engine.host_pause(code)
            assert code not in engine.rehearsal.tasks
            await engine.host_resume(code)
        await engine.rehearsal.tasks[code]
        state = await view()
        if i == 2:
            assert state["phase"] == "BUZZER_LOCKED"
            await engine.host_judge_buzzer(code, False)
            await engine.rehearsal.tasks[code]
            assert (await view())["buzzer"]["winner_id"] != state["buzzer"]["winner_id"]
            await engine.host_judge_buzzer(code, True)
        else:
            assert state["answered_count"] == 3
            await engine.host_reveal(code)
        await engine.host_next(code)
    await engine.host_next(code)
    assert (await view())["phase"] == "FINISHED"
    assert code not in engine.rehearsal.tasks
    async with async_session_factory() as session:
        assert not (await session.execute(select(QuestionHistory))).first()
