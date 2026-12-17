"""Интеграционные тесты REST API: комнаты, игроки, банк вопросов и bot API."""
from __future__ import annotations

import io
import json
import zipfile

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.config import settings
from app.database import async_session_factory
from app.main import app
from app.models import Question, QuestionHistory
from app.routers import bank as bank_router
from app.runtime import engine
from app.seed_data import seed_database

pytestmark = pytest.mark.asyncio

BOT_HEADERS = {"X-Bot-Secret": "test-bot-secret"}

SIQ_XML = """<?xml version="1.0" encoding="utf-8"?>
<package name="Test">
  <rounds>
    <round name="Раунд 1">
      <themes>
        <theme name="География">
          <questions>
            <question price="500">
              <scenario>
                <atom type="say"><item>Столица Франции?</item></atom>
                <atom type="image"><item>images/paris.jpg</item></atom>
              </scenario>
              <right><answer><atom type="say"><item>Париж</item></atom></answer></right>
              <wrong>
                <answer><atom type="say"><item>Лондон</item></atom></answer>
                <answer><atom type="say"><item>Берлин</item></atom></answer>
                <answer><atom type="say"><item>Мадрид</item></atom></answer>
              </wrong>
            </question>
          </questions>
        </theme>
      </themes>
    </round>
  </rounds>
</package>
"""


@pytest_asyncio.fixture(autouse=True)
async def _seed(reset_database):
    await seed_database()


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


async def _create_room(client: httpx.AsyncClient, **payload) -> dict:
    body = {"title": "Вечер", **payload}
    response = await client.post("/api/rooms", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _join(client: httpx.AsyncClient, code: str, name: str, **extra) -> httpx.Response:
    return await client.post(f"/api/rooms/{code}/players", json={"name": name, **extra})


async def _survey_questions(client: httpx.AsyncClient) -> list[dict]:
    response = await client.get("/api/bot/survey-questions", headers=BOT_HEADERS)
    assert response.status_code == 200, response.text
    return response.json()


async def _submit_survey(
    client: httpx.AsyncClient,
    code: str,
    telegram_user_id: int,
    display_name: str,
    answers: list[tuple[int, str]],
) -> httpx.Response:
    return await client.post(
        "/api/bot/submissions",
        headers=BOT_HEADERS,
        json={
            "room_code": code,
            "telegram_user_id": telegram_user_id,
            "display_name": display_name,
            "answers": [
                {"survey_question_id": qid, "answer_text": text} for qid, text in answers
            ],
        },
    )


async def test_health_config_and_root(client: httpx.AsyncClient):
    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    config = await client.get("/api/config")
    assert config.status_code == 200
    assert config.json() == {
        "bot_username": "",
        "frontend_base_url": "http://localhost:5173",
        "admin_required": False,
    }

    root = await client.get("/")
    assert root.status_code == 200
    assert root.json()["name"] == "PartyQuiz API"


async def test_room_create_get_and_join_validation(client: httpx.AsyncClient):
    default_room = await client.post("/api/rooms", json={})
    assert default_room.status_code == 201
    default_data = default_room.json()
    assert default_data["room"]["title"] == "PartyQuiz"
    assert default_data["room"]["mode"] == "solo"
    assert default_data["room"]["status"] == "lobby"
    assert default_data["room"]["phase"] == "LOBBY"
    assert default_data["room"]["allow_self_answer"] is False
    assert len(default_data["room"]["code"]) == 5
    assert len(default_data["host_token"]) >= 20

    created = await _create_room(client, allow_self_answer=True)
    room = created["room"]
    code = room["code"]
    assert room["title"] == "Вечер"
    assert room["allow_self_answer"] is True

    fetched = await client.get(f"/api/rooms/{code.lower()}")
    assert fetched.status_code == 200
    assert fetched.json()["code"] == code

    assert (await client.get("/api/rooms/ZZZZZ")).status_code == 404

    anya = await _join(client, code, "  Аня  ")
    assert anya.status_code == 201, anya.text
    anya_data = anya.json()
    assert anya_data["name"] == "Аня"
    assert anya_data["room_code"] == code
    assert anya_data["player_token"]
    assert anya_data["telegram_linked"] is False

    # Дубликат имени без учёта регистра (включая кириллицу).
    duplicate = await _join(client, code, "аня")
    assert duplicate.status_code == 409
    assert "занято" in duplicate.json()["detail"]
    assert (await _join(client, code, "  АНЯ ")).status_code == 409

    boris = await _join(client, code, "Борис")
    assert boris.status_code == 201

    assert (await _join(client, code, "   ")).status_code == 422
    assert (await _join(client, code, "а" * 41)).status_code == 422

    refreshed = (await client.get(f"/api/rooms/{code}")).json()
    assert [p["name"] for p in refreshed["players"]] == ["Аня", "Борис"]
    assert all(p["score"] == 0 and p["is_connected"] is False for p in refreshed["players"])
    assert refreshed["rounds"] == []
    assert refreshed["survey_status"] == []
    # Токены игроков и хоста не утекают через публичный GET комнаты.
    assert "player_token" not in refreshed
    assert "host_token" not in refreshed
    assert created["host_token"] not in json.dumps(refreshed, ensure_ascii=False)


async def test_team_join_case_insensitive(client: httpx.AsyncClient):
    created = await _create_room(client, mode="team")
    code = created["room"]["code"]

    anya = await _join(client, code, "Аня", team_name="Красные")
    assert anya.status_code == 201, anya.text
    boris = await _join(client, code, "Борис", team_name="красные")
    vova = await _join(client, code, "Вова", team_name="  Синие ")
    gena = await _join(client, code, "Гена")

    red_id = anya.json()["team_id"]
    assert red_id is not None
    assert boris.json()["team_id"] == red_id
    assert boris.json()["team_name"] == "Красные"
    blue_id = vova.json()["team_id"]
    assert blue_id is not None and blue_id != red_id
    no_team_id = gena.json()["team_id"]
    assert no_team_id is not None and no_team_id not in (red_id, blue_id)
    assert gena.json()["team_name"] == "Без команды"

    room = (await client.get(f"/api/rooms/{code}")).json()
    teams = {t["name"]: t for t in room["teams"]}
    assert set(teams) == {"Красные", "Синие", "Без команды"}
    assert len({t["color"] for t in teams.values()}) == 3
    assert all(t["score"] == 0 for t in teams.values())


async def test_bot_auth_and_survey_questions(client: httpx.AsyncClient):
    assert (await client.get("/api/bot/survey-questions")).status_code == 401
    wrong = await client.get("/api/bot/survey-questions", headers={"X-Bot-Secret": "nope"})
    assert wrong.status_code == 401

    questions = await _survey_questions(client)
    assert len(questions) == 14
    for item in questions:
        assert set(item) == {"id", "slug", "prompt_for_bot", "quiz_template", "category"}
        assert item["prompt_for_bot"] and item["quiz_template"] and item["slug"]
    slugs = {q["slug"] for q in questions}
    assert len(slugs) == 14


async def test_bot_endpoint_503_when_secret_not_configured(client: httpx.AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "bot_api_secret", "")
    response = await client.get("/api/bot/survey-questions", headers=BOT_HEADERS)
    assert response.status_code == 503
    assert "BOT_API_SECRET" in response.json()["detail"]


async def test_bot_submission_and_bind_flow(client: httpx.AsyncClient):
    created = await _create_room(client)
    code = created["room"]["code"]
    questions = await _survey_questions(client)
    q0, q1, q2 = questions[0]["id"], questions[1]["id"], questions[2]["id"]

    missing_room = await _submit_survey(client, "NOPE1", 555, "Аня", [(q0, "Minecraft")])
    assert missing_room.status_code == 404
    assert (await client.get("/api/bot/submissions/NOPE1/555", headers=BOT_HEADERS)).status_code == 404

    submitted = await _submit_survey(
        client, code, 555, "Аня", [(q0, "Minecraft"), (q1, "Dota 2"), (999999, "Игнор")]
    )
    assert submitted.status_code == 200, submitted.text
    data = submitted.json()
    assert data["status"] == "saved"
    assert data["responses_count"] == 2
    assert data["suggested_name"] == "Аня"
    bind_token = data["bind_token"]
    assert bind_token
    assert data["play_url"] == f"http://localhost:5173/play/{code}?bind={bind_token}"

    room_info = await client.get(f"/api/bot/rooms/{code.lower()}", headers=BOT_HEADERS)
    assert room_info.status_code == 200
    assert room_info.json()["status"] == "lobby"
    assert room_info.json()["title"] == "Вечер"

    existing = await client.get(f"/api/bot/submissions/{code}/555", headers=BOT_HEADERS)
    assert existing.status_code == 200
    existing_data = existing.json()
    assert existing_data["display_name"] == "Аня"
    assert {a["survey_question_id"]: a["answer_text"] for a in existing_data["answers"]} == {
        q0: "Minecraft",
        q1: "Dota 2",
    }
    assert (await client.get(f"/api/bot/submissions/{code}/777", headers=BOT_HEADERS)).status_code == 404

    # Повторная отправка заменяет прежние ответы и переиспользует ссылку привязки.
    resubmitted = await _submit_survey(client, code, 555, "Аня", [(q0, "Dota 2")])
    assert resubmitted.status_code == 200
    assert resubmitted.json()["responses_count"] == 1
    assert resubmitted.json()["bind_token"] == bind_token

    # Сырые ответы анкеты не попадают в публичный GET комнаты.
    room_public = await client.get(f"/api/rooms/{code}")
    assert room_public.status_code == 200
    assert "Dota 2" not in room_public.text
    status = room_public.json()["survey_status"]
    assert status == [
        {
            "display_name": "Аня",
            "answered_count": 1,
            "total_questions": 14,
            "linked_player_id": None,
        }
    ]

    bind_info = await client.get(f"/api/rooms/{code}/bind/{bind_token}")
    assert bind_info.status_code == 200
    assert bind_info.json() == {
        "valid": True,
        "display_name": "Аня",
        "room_code": code,
        "room_title": "Вечер",
    }
    assert (await client.get(f"/api/rooms/{code}/bind/bad-token")).json()["valid"] is False

    # Привязка анкеты к уже вошедшему браузерному игроку.
    joined = await _join(client, code, "Аня")
    assert joined.status_code == 201
    player_id = joined.json()["player_id"]
    player_token = joined.json()["player_token"]
    assert joined.json()["telegram_linked"] is False

    bad_session = await client.post(
        f"/api/rooms/{code}/bind", json={"bind_token": bind_token, "player_token": "nope"}
    )
    assert bad_session.status_code == 401

    bound = await client.post(
        f"/api/rooms/{code}/bind", json={"bind_token": bind_token, "player_token": player_token}
    )
    assert bound.status_code == 200, bound.text
    assert bound.json()["telegram_linked"] is True
    assert bound.json()["id"] == player_id

    assert (await client.get(f"/api/rooms/{code}/bind/{bind_token}")).json()["valid"] is False
    reuse = await client.post(
        f"/api/rooms/{code}/bind", json={"bind_token": bind_token, "player_token": player_token}
    )
    assert reuse.status_code == 400

    room_after = (await client.get(f"/api/rooms/{code}")).json()
    assert room_after["survey_status"][0]["linked_player_id"] == player_id
    assert room_after["players"][0]["telegram_linked"] is True

    # Новая анкета того же Telegram не даёт привязать его ко второму игроку.
    second_player = await _join(client, code, "Борис")
    boris_token = second_player.json()["player_token"]
    new_submission = await _submit_survey(client, code, 555, "Аня", [(q0, "Minecraft"), (q2, "Синий")])
    assert new_submission.status_code == 200
    new_bind_token = new_submission.json()["bind_token"]
    conflict = await client.post(
        f"/api/rooms/{code}/bind", json={"bind_token": new_bind_token, "player_token": boris_token}
    )
    assert conflict.status_code == 409
    assert "другому игроку" in conflict.json()["detail"]

    # Вход нового игрока сразу с bind_token.
    other_submission = await _submit_survey(client, code, 556, "Боря", [(q0, "The Sims")])
    assert other_submission.status_code == 200
    other_token = other_submission.json()["bind_token"]
    joined_bound = await _join(client, code, "Боря", bind_token=other_token)
    assert joined_bound.status_code == 201, joined_bound.text
    assert joined_bound.json()["telegram_linked"] is True
    assert joined_bound.json()["name"] == "Боря"
    reused_join = await _join(client, code, "Гена", bind_token=other_token)
    assert reused_join.status_code == 400
    invalid_join = await _join(client, code, "Гена", bind_token="unknown")
    assert invalid_join.status_code == 400

    # Удаление анкеты отвязывает Telegram от игрока.
    deleted = await client.delete(f"/api/bot/submissions/{code}/555", headers=BOT_HEADERS)
    assert deleted.status_code == 204
    assert (await client.get(f"/api/bot/submissions/{code}/555", headers=BOT_HEADERS)).status_code == 404
    room_final = (await client.get(f"/api/rooms/{code}")).json()
    anya_row = next(p for p in room_final["players"] if p["name"] == "Аня")
    assert anya_row["telegram_linked"] is False
    assert (await client.get(f"/api/rooms/{code}/bind/{new_bind_token}")).json()["valid"] is False


async def test_survey_closed_after_game_start(client: httpx.AsyncClient):
    created = await _create_room(client)
    code = created["room"]["code"]
    questions = await _survey_questions(client)
    assert (await _submit_survey(client, code, 900, "Аня", [(questions[0]["id"], "Minecraft")])).status_code == 200

    bank = (await client.get("/api/bank/questions", params={"limit": 1})).json()
    assert bank["items"]
    built = await client.post(
        f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [bank["items"][0]["id"]]}
    )
    assert built.status_code == 201, built.text
    await engine.host_start_game(code)
    try:
        closed = await _submit_survey(client, code, 901, "Борис", [(questions[0]["id"], "Dota 2")])
        assert closed.status_code == 409
        assert "началась" in closed.json()["detail"]
        closed_join = await _join(client, code, "Борис")
        assert closed_join.status_code == 409
    finally:
        await engine.host_finish(code)


async def test_bank_crud_filters_and_validation(client: httpx.AsyncClient):
    listed = await client.get("/api/bank/questions")
    assert listed.status_code == 200
    data = listed.json()
    assert data["total"] == 30
    assert len(data["items"]) == 30
    assert all(item["source"] == "seed" and item["times_played"] == 0 for item in data["items"])

    movies = (await client.get("/api/bank/questions", params={"category": "movies"})).json()
    assert movies["total"] == 5
    assert all(item["category"] == "movies" for item in movies["items"])

    easy = (await client.get("/api/bank/questions", params={"difficulty": "easy"})).json()
    assert easy["total"] >= 1
    assert all(item["difficulty"] == "easy" for item in easy["items"])

    music = (await client.get("/api/bank/questions", params={"category": "music", "limit": 2, "offset": 1})).json()
    assert music["total"] == 6
    assert len(music["items"]) == 2
    assert music["limit"] == 2 and music["offset"] == 1

    # Поиск без учёта регистра для кириллицы.
    for term in ("оскар", "ОСКАР", "  Оскар  "):
        found = await client.get("/api/bank/questions", params={"search": term})
        assert found.status_code == 200
        result = found.json()
        assert result["total"] >= 1, term
        assert all("оскар" in item["text"].casefold() for item in result["items"])
    assert (await client.get("/api/bank/questions", params={"search": "нетакоговопроса"})).json()["total"] == 0

    unplayed = (await client.get("/api/bank/questions", params={"only_unplayed": True})).json()
    assert unplayed["total"] == 30

    sorted_by_text = await client.get("/api/bank/questions", params={"sort": "text", "limit": 200})
    assert sorted_by_text.status_code == 200
    assert len(sorted_by_text.json()["items"]) == 30
    assert (await client.get("/api/bank/questions", params={"limit": 0})).status_code == 422
    assert (await client.get("/api/bank/questions", params={"limit": 201})).status_code == 422

    created = await client.post(
        "/api/bank/questions",
        json={
            "category": "custom",
            "difficulty": "hard",
            "question_type": "multiple_choice",
            "text": "Новый вопрос?",
            "options": ["1", "2", "3", "4"],
            "correct_option_index": 2,
        },
    )
    assert created.status_code == 201, created.text
    question = created.json()
    assert question["id"] > 0
    assert question["source"] == "manual"
    assert question["correct_answer_text"] == "3"
    assert question["times_played"] == 0
    question_id = question["id"]

    assert (
        await client.post(
            "/api/bank/questions",
            json={
                "text": "Мало вариантов?",
                "question_type": "multiple_choice",
                "options": ["1", "2", "3"],
                "correct_option_index": 0,
            },
        )
    ).status_code == 422

    assert (
        await client.post(
            "/api/bank/questions",
            json={"text": "Нет ответа?", "question_type": "buzzer"},
        )
    ).status_code == 422

    buzzer = await client.post(
        "/api/bank/questions",
        json={"text": "Кто ведущий?", "question_type": "buzzer", "correct_answer_text": "Я"},
    )
    assert buzzer.status_code == 201
    buzzer_id = buzzer.json()["id"]
    assert buzzer.json()["options"] is None
    assert buzzer.json()["correct_answer_text"] == "Я"

    # Нельзя превратить buzzer в вопрос с выбором без вариантов.
    invalid_patch = await client.patch(
        f"/api/bank/questions/{buzzer_id}", json={"question_type": "multiple_choice"}
    )
    assert invalid_patch.status_code == 422

    patched = await client.patch(
        f"/api/bank/questions/{question_id}",
        json={"text": "Обновлённый вопрос?", "difficulty": "easy"},
    )
    assert patched.status_code == 200
    assert patched.json()["text"] == "Обновлённый вопрос?"
    assert patched.json()["difficulty"] == "easy"
    assert patched.json()["correct_answer_text"] == "3"
    assert (await client.patch("/api/bank/questions/99999", json={"text": "Нет"})).status_code == 404

    assert (await client.delete(f"/api/bank/questions/{question_id}")).status_code == 204
    assert (await client.delete(f"/api/bank/questions/{question_id}")).status_code == 404
    after_delete = (await client.get("/api/bank/questions", params={"search": "Обновлённый"})).json()
    assert after_delete["total"] == 0


async def test_bank_admin_token_enforcement(client: httpx.AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "admin_token", "top-secret")
    assert (await client.get("/api/bank/questions")).status_code == 401
    assert (await client.get("/api/bank/questions", headers={"X-Admin-Token": "wrong"})).status_code == 401
    ok_header = await client.get("/api/bank/questions", headers={"X-Admin-Token": "top-secret"})
    assert ok_header.status_code == 200
    ok_query = await client.get("/api/bank/questions", params={"token": "top-secret", "limit": 1})
    assert ok_query.status_code == 200
    assert (await client.get("/api/config")).json()["admin_required"] is True


def _build_siq() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("content.xml", SIQ_XML.encode("utf-8"))
        archive.writestr("images/paris.jpg", b"\xff\xd8\xff\xd9fakejpeg")
    return buffer.getvalue()


async def test_bank_imports_and_media_upload(client: httpx.AsyncClient, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    media_dir = tmp_path

    # JSON: один валидный вопрос и один с ошибкой; повторный импорт отбрасывает дубль.
    pack = {
        "questions": [
            {
                "text": "Импортированный вопрос?",
                "options": ["A", "B", "C", "D"],
                "correct_option_index": 1,
                "category": "general",
            },
            {"text": "Битый вопрос", "options": ["A", "B"], "correct_option_index": 0},
        ]
    }
    json_bytes = json.dumps(pack, ensure_ascii=False).encode("utf-8")
    first = await client.post(
        "/api/bank/import/json",
        files={"file": ("pack.json", json_bytes, "application/json")},
    )
    assert first.status_code == 200, first.text
    assert first.json()["added"] == 1
    assert first.json()["skipped"] == 0
    assert len(first.json()["errors"]) == 1

    second = await client.post(
        "/api/bank/import/json",
        files={"file": ("pack.json", json_bytes, "application/json")},
    )
    assert second.status_code == 200
    assert second.json()["added"] == 0
    assert second.json()["skipped"] == 1

    imported = (await client.get("/api/bank/questions", params={"search": "Импортированный"})).json()
    assert imported["total"] == 1
    assert imported["items"][0]["source"] == "api_import"
    assert imported["items"][0]["correct_answer_text"] == "B"

    bad_json = await client.post(
        "/api/bank/import/json",
        files={"file": ("bad.json", b"not-a-json", "application/json")},
    )
    assert bad_json.status_code == 400

    # CSV в cp1251 с разделителем «;».
    csv_text = (
        "text;category;difficulty;options;correct_option_index\n"
        "Столица Германии?;general;easy;Берлин|Париж|Рим|Мадрид;0\n"
    )
    csv_response = await client.post(
        "/api/bank/import/csv",
        files={"file": ("pack.csv", csv_text.encode("cp1251"), "text/csv")},
    )
    assert csv_response.status_code == 200, csv_response.text
    assert csv_response.json()["added"] == 1
    assert csv_response.json()["errors"] == []
    found_csv = (await client.get("/api/bank/questions", params={"search": "германии"})).json()
    assert found_csv["total"] == 1
    assert found_csv["items"][0]["options"][0] == "Берлин"

    # .siq с изображением: медиа распаковывается в media_dir.
    siq_response = await client.post(
        "/api/bank/import/siq",
        files={"file": ("pack.siq", _build_siq(), "application/zip")},
        data={"category": "general", "difficulty": "easy"},
    )
    assert siq_response.status_code == 200, siq_response.text
    assert siq_response.json()["added"] == 1
    assert siq_response.json()["errors"] == []
    found_siq = (await client.get("/api/bank/questions", params={"search": "Столица Франции"})).json()
    assert found_siq["total"] == 1
    siq_item = found_siq["items"][0]
    assert siq_item["source"] == "siq_import"
    assert siq_item["media_type"] == "image"
    assert siq_item["media_url"].startswith("/media/siq_")
    extracted = media_dir / siq_item["media_url"].removeprefix("/media/")
    assert extracted.exists()
    assert extracted.read_bytes().startswith(b"\xff\xd8")

    # Загрузка собственного медиа.
    uploaded = await client.post(
        "/api/bank/media",
        files={"file": ("picture.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
    )
    assert uploaded.status_code == 201, uploaded.text
    media = uploaded.json()
    assert media["url"].startswith("/media/") and media["url"].endswith(".png")
    assert media["size"] == 12
    assert media["mime_type"] == "image/png"
    assert (media_dir / media["filename"]).exists()

    bad_ext = await client.post(
        "/api/bank/media",
        files={"file": ("evil.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    empty = await client.post(
        "/api/bank/media",
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert empty.status_code == 400

    ai_unavailable = await client.post(
        "/api/bank/generate-ai", json={"topic": "Космос", "difficulty": "easy", "count": 3}
    )
    assert ai_unavailable.status_code == 400
    assert "OPENAI_API_KEY" in ai_unavailable.json()["detail"]


async def test_music_search_endpoint(client: httpx.AsyncClient, monkeypatch):
    async def fake_search(query: str, limit: int):
        assert query == "Daft Punk"
        assert limit == 3
        return [
            {
                "track_name": "One More Time",
                "artist": "Daft Punk",
                "collection": "Discovery",
                "preview_url": "https://example.com/preview.m4a",
                "artwork_url": None,
                "track_url": "https://example.com/track",
            }
        ]

    async def failing_search(query: str, limit: int):
        raise httpx.ConnectError("network down")

    monkeypatch.setattr(bank_router, "search_itunes", fake_search)
    response = await client.get("/api/bank/music-search", params={"q": "Daft Punk", "limit": 3})
    assert response.status_code == 200
    assert response.json()["items"][0]["track_name"] == "One More Time"

    monkeypatch.setattr(bank_router, "search_itunes", failing_search)
    failed = await client.get("/api/bank/music-search", params={"q": "Daft Punk"})
    assert failed.status_code == 502
    assert "iTunes" in failed.json()["detail"]

    assert (await client.get("/api/bank/music-search", params={"q": ""})).status_code == 422


async def test_rounds_build_manual_and_random(client: httpx.AsyncClient):
    created = await _create_room(client)
    code = created["room"]["code"]
    assert (await _join(client, code, "Аня")).status_code == 201

    bank_items = (await client.get("/api/bank/questions", params={"limit": 5})).json()["items"]
    first_id, second_id = bank_items[0]["id"], bank_items[1]["id"]

    manual = await client.post(
        f"/api/rooms/{code}/rounds/build",
        json={"question_bank_ids": [first_id, second_id], "title": "Мой раунд"},
    )
    assert manual.status_code == 201, manual.text
    manual_data = manual.json()
    assert manual_data["title"] == "Мой раунд"
    assert manual_data["questions_count"] == 2
    assert len(manual_data["room"]["rounds"]) == 1
    assert manual_data["room"]["rounds"][0]["questions_count"] == 2
    assert manual_data["room"]["rounds"][0]["category"] == bank_items[0]["category"]

    duplicate_title = await client.post(
        f"/api/rooms/{code}/rounds/build",
        json={"question_bank_ids": [first_id], "title": "Мой раунд"},
    )
    assert duplicate_title.status_code == 201
    assert duplicate_title.json()["title"] == "Мой раунд 2"

    random_round = await client.post(
        f"/api/rooms/{code}/rounds/build",
        json={"category": "movies", "count": 2},
    )
    assert random_round.status_code == 201, random_round.text
    assert random_round.json()["title"] == "Фильмы"
    assert random_round.json()["questions_count"] == 2

    # Второй случайный раунд той же категории не повторяет уже собранные вопросы.
    second_random = await client.post(
        f"/api/rooms/{code}/rounds/build",
        json={"category": "movies", "count": 2},
    )
    assert second_random.status_code == 201, second_random.text
    assert second_random.json()["questions_count"] == 2

    room = (await client.get(f"/api/rooms/{code}")).json()
    assert len(room["rounds"]) == 4
    assert sum(r["questions_count"] for r in room["rounds"]) == 7

    # Собранные вопросы ещё не считаются сыгранными.
    bank_after_build = (await client.get("/api/bank/questions", params={"limit": 200})).json()["items"]
    by_id = {item["id"]: item for item in bank_after_build}
    assert by_id[first_id]["times_played"] == 0
    assert by_id[second_id]["times_played"] == 0

    assert (await client.post(f"/api/rooms/{code}/rounds/build", json={})).status_code == 400
    assert (
        await client.post(f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [999999]})
    ).status_code == 400
    no_match = await client.post(
        f"/api/rooms/{code}/rounds/build",
        json={"category": "general", "question_type": "buzzer", "count": 5},
    )
    assert no_match.status_code == 400
    assert "Нет подходящих" in no_match.json()["detail"]
    assert (
        await client.post(f"/api/rooms/{code}/rounds/build", json={"category": "movies", "count": 51})
    ).status_code == 422

    # После старта игры раунды собирать нельзя, а первый показанный вопрос растёт в статистике.
    await engine.host_start_game(code)
    try:
        locked = await client.post(
            f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [first_id]}
        )
        assert locked.status_code == 409
        after_start = (await client.get("/api/bank/questions", params={"limit": 200})).json()["items"]
        by_id_after = {item["id"]: item for item in after_start}
        assert by_id_after[first_id]["times_played"] == 1
        assert by_id_after[second_id]["times_played"] == 0
        async with async_session_factory() as session:
            history = list(
                (
                    await session.execute(
                        select(QuestionHistory).where(QuestionHistory.question_bank_id == first_id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(history) == 1
    finally:
        await engine.host_finish(code)


async def test_personal_round_generation(client: httpx.AsyncClient):
    created = await _create_room(client)
    code = created["room"]["code"]
    questions = await _survey_questions(client)

    empty = await client.post(f"/api/rooms/{code}/rounds/generate-personal", json={"max_questions": 3})
    assert empty.status_code == 400
    assert "анкет" in empty.json()["detail"]

    q0, q1, q2 = questions[0]["id"], questions[1]["id"], questions[2]["id"]
    anya_submission = await _submit_survey(
        client,
        code,
        101,
        "Аня",
        [(q0, "Minecraft"), (q1, "Интерстеллар"), (q2, "Синий")],
    )
    assert anya_submission.status_code == 200
    boris_submission = await _submit_survey(
        client,
        code,
        102,
        "Борис",
        [(q0, "Dota 2"), (q1, "Матрица"), (q2, "Зелёный")],
    )
    assert boris_submission.status_code == 200

    joined = await _join(
        client, code, "Аня", bind_token=anya_submission.json()["bind_token"]
    )
    assert joined.status_code == 201, joined.text
    anya_player_id = joined.json()["player_id"]

    generated = await client.post(
        f"/api/rooms/{code}/rounds/generate-personal",
        json={"max_questions": 6, "title": "Личный раунд"},
    )
    assert generated.status_code == 201, generated.text
    data = generated.json()
    assert data["title"] == "Личный раунд"
    assert data["questions_count"] == 6
    personal_round = next(r for r in data["room"]["rounds"] if r["id"] == data["round_id"])
    assert personal_round["category"] == "personal"
    assert personal_round["questions_count"] == 6

    async with async_session_factory() as session:
        rows = list(
            (
                await session.execute(select(Question).where(Question.round_id == data["round_id"]))
            )
            .scalars()
            .all()
        )
        assert len(rows) == 6
        targets = {row.target_display_name for row in rows}
        assert targets == {"Аня", "Борис"}
        for row in rows:
            assert row.question_type == "multiple_choice"
            assert row.source_bank_id is None
            assert row.options_json is not None and len(row.options_json) == 4
            assert len({o.casefold() for o in row.options_json}) == 4
            assert row.correct_option_index is not None
            assert 0 <= row.correct_option_index < 4
            assert row.options_json[row.correct_option_index] == row.correct_answer_text
            assert row.time_limit_sec == 20
            assert row.points == 1200
            if row.target_display_name == "Аня":
                assert row.target_player_id == anya_player_id
            else:
                assert row.target_player_id is None

        anya_rows = [row for row in rows if row.target_display_name == "Аня"]
        answers_by_qid = {(qid, "Аня"): value for qid, value in ((q0, "Minecraft"), (q1, "Интерстеллар"), (q2, "Синий"))}
        for row in anya_rows:
            # Правильный ответ — именно ответ Ани, а не другого участника.
            assert row.correct_answer_text in {v for (_, name), v in answers_by_qid.items() if name == "Аня"}
            assert row.correct_answer_text not in {"Dota 2", "Матрица", "Зелёный"}

    assert (
        await client.post(f"/api/rooms/{code}/rounds/generate-personal", json={"max_questions": 0})
    ).status_code == 422


async def test_personal_round_requires_lobby(client: httpx.AsyncClient):
    created = await _create_room(client)
    code = created["room"]["code"]
    questions = await _survey_questions(client)
    assert (await _submit_survey(client, code, 201, "Аня", [(questions[0]["id"], "Minecraft")])).status_code == 200

    bank = (await client.get("/api/bank/questions", params={"limit": 1})).json()
    built = await client.post(
        f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [bank["items"][0]["id"]]}
    )
    assert built.status_code == 201
    await engine.host_start_game(code)
    try:
        response = await client.post(f"/api/rooms/{code}/rounds/generate-personal", json={"max_questions": 1})
        assert response.status_code == 409
    finally:
        await engine.host_finish(code)
