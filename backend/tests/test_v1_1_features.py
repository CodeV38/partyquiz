"""Тесты возможностей v1.1.0: веб-анкета, финальные номинации и «Ва-банк»."""
from __future__ import annotations

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.database import async_session_factory
from app.game_engine import GameError, parse_state
from app.main import app
from app.models import Answer, Player, Question, Room, Round, SurveyResponse
from app.runtime import engine
from app.seed_data import seed_database

pytestmark = pytest.mark.asyncio
BOT_HEADERS = {"X-Bot-Secret": "test-bot-secret"}


@pytest_asyncio.fixture(autouse=True)
async def _seed_and_cleanup(reset_database):
    await seed_database()
    yield
    for code in list(engine._timers):
        engine._cancel_timer(code)


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


async def _create_room(client: httpx.AsyncClient, **payload) -> dict:
    response = await client.post("/api/rooms", json={"title": "Вечер v1.1", **payload})
    assert response.status_code == 201, response.text
    return response.json()


async def _join(client: httpx.AsyncClient, code: str, name: str) -> dict:
    response = await client.post(f"/api/rooms/{code}/players", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


async def _survey_questions(client: httpx.AsyncClient) -> list[dict]:
    response = await client.get("/api/bot/survey-questions", headers=BOT_HEADERS)
    assert response.status_code == 200, response.text
    return response.json()


async def _create_wager_bank_question(client: httpx.AsyncClient, text: str = "Ставка?") -> dict:
    response = await client.post(
        "/api/bank/questions",
        json={
            "category": "general",
            "difficulty": "medium",
            "question_type": "multiple_choice",
            "text": text,
            "options": ["A", "B", "C", "D"],
            "correct_option_index": 1,
            "is_wager": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_web_survey_public_endpoints_and_personal_round(client: httpx.AsyncClient):
    created = await _create_room(client, title="Веб-вечер")
    code = created["room"]["code"]

    missing = await client.get("/api/rooms/NOPE1/survey")
    assert missing.status_code == 404
    assert (await client.post("/api/rooms/NOPE1/survey", json={
        "client_id": "client-1",
        "display_name": "Аня",
        "answers": [{"survey_question_id": 1, "answer_text": "X"}],
    })).status_code == 404

    survey = await client.get(f"/api/rooms/{code}/survey")
    assert survey.status_code == 200, survey.text
    data = survey.json()
    assert data["room_code"] == code
    assert data["room_title"] == "Веб-вечер"
    assert data["status"] == "lobby"
    assert data["existing_display_name"] is None
    assert data["existing_answers"] == []
    assert len(data["questions"]) == 14
    for item in data["questions"]:
        assert set(item) == {"id", "slug", "prompt_for_bot", "category"}
        assert item["prompt_for_bot"]
        assert "quiz_template" not in item
    q0, q1, q2 = data["questions"][0]["id"], data["questions"][1]["id"], data["questions"][2]["id"]
    assert all("quiz_template" not in str(q) for q in data["questions"])

    # Валидация: пустое имя, пустые ответы, только неизвестные вопросы.
    bad_name = await client.post(f"/api/rooms/{code}/survey", json={
        "client_id": "client-anya-001",
        "display_name": "   ",
        "answers": [{"survey_question_id": q0, "answer_text": "Minecraft"}],
    })
    assert bad_name.status_code == 422
    assert (await client.post(f"/api/rooms/{code}/survey", json={
        "client_id": "client-anya-001",
        "display_name": "Аня",
        "answers": [],
    })).status_code == 422
    empty_answers = await client.post(f"/api/rooms/{code}/survey", json={
        "client_id": "client-anya-001",
        "display_name": "Аня",
        "answers": [{"survey_question_id": q0, "answer_text": "   "}, {"survey_question_id": 999999, "answer_text": "Игнор"}],
    })
    assert empty_answers.status_code == 422
    assert "хотя бы на один" in empty_answers.json()["detail"]

    # Первая отправка: дубликат вопроса перезаписывается, неизвестный игнорируется.
    saved = await client.post(f"/api/rooms/{code}/survey", json={
        "client_id": "client-anya-001",
        "display_name": "  Аня  ",
        "answers": [
            {"survey_question_id": q0, "answer_text": "Dota 2"},
            {"survey_question_id": q0, "answer_text": "Minecraft"},
            {"survey_question_id": q1, "answer_text": "Интерстеллар"},
            {"survey_question_id": 999999, "answer_text": "Игнор"},
        ],
    })
    assert saved.status_code == 200, saved.text
    assert saved.json() == {
        "status": "saved",
        "room_code": code,
        "display_name": "Аня",
        "responses_count": 2,
    }

    # GET с client_id возвращает сохранённые ответы для редактирования.
    prefilled = (await client.get(f"/api/rooms/{code}/survey", params={"client_id": "client-anya-001"})).json()
    assert prefilled["existing_display_name"] == "Аня"
    assert {a["survey_question_id"]: a["answer_text"] for a in prefilled["existing_answers"]} == {
        q0: "Minecraft",
        q1: "Интерстеллар",
    }

    # Повторная отправка с тем же client_id заменяет анкету, а не создаёт дубли.
    resaved = await client.post(f"/api/rooms/{code}/survey", json={
        "client_id": "client-anya-001",
        "display_name": "Аня",
        "answers": [
            {"survey_question_id": q0, "answer_text": "Minecraft"},
            {"survey_question_id": q1, "answer_text": "Интерстеллар"},
        ],
    })
    assert resaved.status_code == 200
    async with async_session_factory() as session:
        room_id = (await session.execute(select(Room.id).where(Room.code == code))).scalar_one()
        rows = list((await session.execute(select(SurveyResponse).where(SurveyResponse.room_id == room_id))).scalars().all())
        assert len(rows) == 2
        assert all(row.telegram_user_id < 0 for row in rows)
        assert all(row.answer_text in {"Minecraft", "Интерстеллар"} for row in rows)

    # Telegram-анкета пишет в ту же таблицу и учитывается генератором наравне с веб-анкетой.
    tg_submit = await client.post("/api/bot/submissions", headers=BOT_HEADERS, json={
        "room_code": code,
        "telegram_user_id": 555,
        "display_name": "Борис",
        "answers": [
            {"survey_question_id": q0, "answer_text": "Dota 2"},
            {"survey_question_id": q1, "answer_text": "Матрица"},
        ],
    })
    assert tg_submit.status_code == 200, tg_submit.text

    # Сырые ответы не попадают в публичный GET комнаты, но статус анкет показывает обоих.
    public_room = (await client.get(f"/api/rooms/{code}")).json()
    assert "Minecraft" not in str(public_room)
    assert "Dota 2" not in str(public_room)
    statuses = {item["display_name"]: item for item in public_room["survey_status"]}
    assert set(statuses) == {"Аня", "Борис"}
    assert statuses["Аня"]["answered_count"] == 2

    # Аня заходит в игру под тем же именем — веб-анкета привязывается к игроку по имени.
    anya = await _join(client, code, "Аня")
    generated = await client.post(
        f"/api/rooms/{code}/rounds/generate-personal", json={"max_questions": 6}
    )
    assert generated.status_code == 201, generated.text
    data = generated.json()
    assert data["questions_count"] == 4
    async with async_session_factory() as session:
        questions = list(
            (await session.execute(select(Question).where(Question.round_id == data["round_id"]))).scalars().all()
        )
        targets = {q.target_display_name for q in questions}
        assert targets == {"Аня", "Борис"}
        anya_questions = [q for q in questions if q.target_display_name == "Аня"]
        boris_questions = [q for q in questions if q.target_display_name == "Борис"]
        assert anya_questions and boris_questions
        # Правильные ответы взяты из веб-анкеты Ани и Telegram-анкеты Бориса.
        assert {q.correct_answer_text for q in anya_questions} <= {"Minecraft", "Интерстеллар"}
        assert {q.correct_answer_text for q in boris_questions} <= {"Dota 2", "Матрица"}
        assert all(q.target_player_id == anya["player_id"] for q in anya_questions)
        assert all(q.target_player_id is None for q in boris_questions)
    refreshed = (await client.get(f"/api/rooms/{code}")).json()
    anya_status = next(item for item in refreshed["survey_status"] if item["display_name"] == "Аня")
    assert anya_status["linked_player_id"] == anya["player_id"]


async def test_web_survey_closed_after_game_start(client: httpx.AsyncClient):
    created = await _create_room(client)
    code = created["room"]["code"]
    survey = (await client.get(f"/api/rooms/{code}/survey")).json()
    q0 = survey["questions"][0]["id"]
    assert (await client.post(f"/api/rooms/{code}/survey", json={
        "client_id": "client-closed-1",
        "display_name": "Аня",
        "answers": [{"survey_question_id": q0, "answer_text": "Minecraft"}],
    })).status_code == 200

    bank = (await client.get("/api/bank/questions", params={"limit": 1})).json()
    built = await client.post(
        f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [bank["items"][0]["id"]]}
    )
    assert built.status_code == 201
    await engine.host_start_game(code)
    try:
        closed = await client.post(f"/api/rooms/{code}/survey", json={
            "client_id": "client-closed-2",
            "display_name": "Борис",
            "answers": [{"survey_question_id": q0, "answer_text": "Dota 2"}],
        })
        assert closed.status_code == 409
        assert "началась" in closed.json()["detail"]
        still_readable = await client.get(f"/api/rooms/{code}/survey")
        assert still_readable.status_code == 200
        assert still_readable.json()["status"] == "playing"
    finally:
        await engine.host_finish(code)


async def test_bank_is_wager_validation_and_round_copy(client: httpx.AsyncClient):
    # Для buzzer финальная ставка запрещена.
    bad_buzzer = await client.post("/api/bank/questions", json={
        "text": "Buzz-вопрос?",
        "question_type": "buzzer",
        "correct_answer_text": "Ответ",
        "is_wager": True,
    })
    assert bad_buzzer.status_code == 422
    assert "Ва-банк" in bad_buzzer.text

    created = await _create_wager_bank_question(client, "Вопрос со ставкой?")
    assert created["is_wager"] is True
    assert created["correct_answer_text"] == "B"

    toggled_off = await client.patch(f"/api/bank/questions/{created['id']}", json={"is_wager": False})
    assert toggled_off.status_code == 200
    assert toggled_off.json()["is_wager"] is False
    # Превратить обычный вопрос с выбором в buzzer с включённой ставкой нельзя.
    invalid_patch = await client.patch(
        f"/api/bank/questions/{created['id']}",
        json={"question_type": "buzzer", "correct_answer_text": "B", "is_wager": True},
    )
    assert invalid_patch.status_code == 422
    toggled_on = await client.patch(f"/api/bank/questions/{created['id']}", json={"is_wager": True})
    assert toggled_on.status_code == 200
    assert toggled_on.json()["is_wager"] is True

    listed = (await client.get("/api/bank/questions", params={"search": "Вопрос со ставкой"})).json()["items"]
    assert listed[0]["is_wager"] is True

    room = await _create_room(client)
    code = room["room"]["code"]
    built = await client.post(f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [created["id"]]})
    assert built.status_code == 201, built.text
    async with async_session_factory() as session:
        question = (
            await session.execute(
                select(Question).join(Round, Question.round_id == Round.id).where(Round.id == built.json()["round_id"])
            )
        ).scalar_one()
        assert question.is_wager is True


async def test_bank_patch_refreshes_derived_answer(client: httpx.AsyncClient):
    question = await _create_wager_bank_question(client)
    path = f"/api/bank/questions/{question['id']}"
    changed = await client.patch(path, json={"correct_option_index": 2})
    assert changed.json()["correct_answer_text"] == "C"
    edited = await client.patch(path, json={"options": ["A", "B", "X", "D"]})
    assert edited.json()["correct_answer_text"] == "X"
    custom = await client.patch(path, json={"correct_answer_text": "X — пояснение"})
    assert custom.status_code == 200
    edited = await client.patch(path, json={"options": ["A", "B", "X", "Y"]})
    assert edited.json()["correct_answer_text"] == "X — пояснение"
    assert (await client.patch(path, json={"text": "   "})).status_code == 422


async def test_buzzer_requires_valid_answer(client: httpx.AsyncClient):
    payload = {"question_type": "buzzer", "text": "Вопрос?", "options": list("ABCD")}
    for index in (None, -1, 4):
        response = await client.post("/api/bank/questions", json={**payload, "correct_option_index": index})
        assert response.status_code == 422


async def test_wager_preview_hides_question_and_scoring_by_wager(client: httpx.AsyncClient):
    bank_q = await _create_wager_bank_question(client, "Секретный вопрос?")
    created = await _create_room(client)
    code = created["room"]["code"]
    anya = await _join(client, code, "Аня")
    boris = await _join(client, code, "Борис")

    # Даём игрокам стартовый баланс, чтобы проверить ставки и списание.
    async with async_session_factory() as session:
        anya_row = await session.get(Player, anya["player_id"])
        boris_row = await session.get(Player, boris["player_id"])
        assert anya_row is not None and boris_row is not None
        anya_row.score = 1000
        boris_row.score = 500
        await session.commit()

    built = await client.post(
        f"/api/rooms/{code}/rounds/build",
        json={"question_bank_ids": [bank_q["id"]], "title": "Тема раунда"},
    )
    assert built.status_code == 201, built.text

    await engine.host_start_game(code)
    state = parse_state(await _get_room(code))
    assert state["phase"] == "QUESTION_PREVIEW"
    instance = state["question_instance_id"]

    # До показа вопроса игроки и экран видят только тему; текст и варианты скрыты.
    anya_view = await engine.send_initial_state(code, "player", anya["player_id"])
    screen_view = await engine.send_initial_state(code, "screen", None)
    host_view = await engine.send_initial_state(code, "host", None)
    assert anya_view["question"]["text"] is None
    assert anya_view["question"]["options"] is None
    assert anya_view["question"]["is_wager"] is True
    assert anya_view["question"]["hidden"] is True
    assert anya_view["question"]["round_title"] == "Тема раунда"
    assert screen_view["question"]["text"] is None
    assert host_view["question"]["text"] == "Секретный вопрос?"
    assert host_view["question"]["options"] == ["A", "B", "C", "D"]
    assert anya_view["wager"]["can_wager"] is True
    assert anya_view["wager"]["my_amount"] is None
    assert anya_view["wager"]["total"] == 2
    assert anya_view["can"]["wager"] is True
    await engine.host_pause(code)
    for role, pid in (("player", anya["player_id"]), ("screen", None)):
        paused = await engine.send_initial_state(code, role, pid)
        assert paused["question"]["hidden"] is True
        assert paused["question"]["text"] is None
        assert paused["question"]["options"] is None
    await engine.host_resume(code)
    assert anya_view["question"]["correct_option_index"] is None

    # Защита бэкенда: отрицательная, нецелая и превышающая баланс ставки отклоняются.
    with pytest.raises(GameError, match="отрицательной"):
        await engine.submit_wager(code, anya["player_id"], instance, -1)
    with pytest.raises(GameError, match="превышать"):
        await engine.submit_wager(code, anya["player_id"], instance, 1001)
    with pytest.raises(GameError, match="целым"):
        await engine.submit_wager(code, anya["player_id"], instance, "500")
    with pytest.raises(GameError, match="целым"):
        await engine.submit_wager(code, anya["player_id"], instance, True)

    await engine.submit_wager(code, anya["player_id"], instance, 700)
    await engine.submit_wager(code, boris["player_id"], instance, 500)
    anya_view = await engine.send_initial_state(code, "player", anya["player_id"])
    host_view = await engine.send_initial_state(code, "host", None)
    assert anya_view["wager"]["my_amount"] == 700
    assert host_view["wager"]["submitted_count"] == 2
    assert host_view["wager"]["total"] == 2
    assert set(host_view["wager"]["submitted_player_ids"]) == {anya["player_id"], boris["player_id"]}

    # После старта вопроса текст и варианты раскрываются, ставки больше не принимаются.
    await engine.host_show_question(code)
    anya_view = await engine.send_initial_state(code, "player", anya["player_id"])
    assert anya_view["phase"] == "ANSWERING"
    assert anya_view["question"]["text"] == "Секретный вопрос?"
    assert anya_view["question"]["options"] == ["A", "B", "C", "D"]
    assert anya_view["wager"]["can_wager"] is False
    with pytest.raises(GameError, match="до показа вопроса"):
        await engine.submit_wager(code, anya["player_id"], instance, 100)

    # Верный ответ: +ставка (700), а не базовые 1000 очков. Неверный: -ставка (500).
    await engine.submit_answer(code, anya["player_id"], instance, 1)
    await engine.submit_answer(code, boris["player_id"], instance, 0)
    await engine.host_pause(code)
    screen = await engine.send_initial_state(code, "screen", None)
    public = (await client.get(f"/api/rooms/{code}")).json()
    for rows in (screen["players"], screen["leaderboard"], public["players"]):
        assert {p["name"]: p["score"] for p in rows} == {"Аня": 1000, "Борис": 500}
    await engine.host_resume(code)
    async with async_session_factory() as session:
        anya_row = await session.get(Player, anya["player_id"])
        boris_row = await session.get(Player, boris["player_id"])
        assert anya_row is not None and boris_row is not None
        assert anya_row.score == 1700
        assert boris_row.score == 0
    # Проверяем сохранённые ответы по реальному id вопроса.
    async with async_session_factory() as session:
        room_row = await _get_room(code)
        question = (
            await session.execute(
                select(Question).join(Round, Question.round_id == Round.id).where(Round.room_id == room_row.id)
            )
        ).scalar_one()
        rows = list((await session.execute(select(Answer).where(Answer.question_id == question.id))).scalars().all())
        by_player = {row.player_id: row for row in rows}
        assert by_player[anya["player_id"]].wager_amount == 700
        assert by_player[anya["player_id"]].points_awarded == 700
        assert by_player[anya["player_id"]].is_correct is True
        assert by_player[boris["player_id"]].wager_amount == 500
        assert by_player[boris["player_id"]].points_awarded == -500
        assert by_player[boris["player_id"]].is_correct is False

    await engine.host_reveal(code)
    revealed = await engine.send_initial_state(code, "screen", None)
    results = {item["player_name"]: item for item in revealed["results"]}
    assert results["Аня"]["points_awarded"] == 700
    assert results["Аня"]["wager_amount"] == 700
    assert results["Борис"]["points_awarded"] == -500
    assert results["Борис"]["wager_amount"] == 500


async def test_wager_with_zero_balance_allows_only_zero(client: httpx.AsyncClient):
    bank_q = await _create_wager_bank_question(client, "Нулевой баланс?")
    created = await _create_room(client)
    code = created["room"]["code"]
    vova = await _join(client, code, "Вова")
    built = await client.post(f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [bank_q["id"]]})
    assert built.status_code == 201
    await engine.host_start_game(code)
    instance = parse_state(await _get_room(code))["question_instance_id"]

    with pytest.raises(GameError, match="превышать"):
        await engine.submit_wager(code, vova["player_id"], instance, 100)
    await engine.submit_wager(code, vova["player_id"], instance, 0)
    view = await engine.send_initial_state(code, "player", vova["player_id"])
    assert view["wager"]["my_amount"] == 0

    await engine.host_show_question(code)
    await engine.submit_answer(code, vova["player_id"], instance, 0)
    async with async_session_factory() as session:
        player = await session.get(Player, vova["player_id"])
        assert player is not None and player.score == 0
        answer = (await session.execute(select(Answer).where(Answer.player_id == vova["player_id"]))).scalar_one()
        assert answer.wager_amount == 0
        assert answer.points_awarded == 0
        assert answer.is_correct is False


async def _get_room(code: str) -> Room:
    async with async_session_factory() as session:
        return (await session.execute(select(Room).where(Room.code == code))).scalar_one()


async def test_final_awards_computed_from_saved_stats(client: httpx.AsyncClient):
    created = await _create_room(client)
    code = created["room"]["code"]
    anya = await _join(client, code, "Аня")
    boris = await _join(client, code, "Борис")
    vova = await _join(client, code, "Вова")

    bank_items = (await client.get("/api/bank/questions", params={"limit": 2})).json()["items"]
    regular = await client.post(
        f"/api/rooms/{code}/rounds/build", json={"question_bank_ids": [bank_items[0]["id"], bank_items[1]["id"]]}
    )
    assert regular.status_code == 201
    regular_round_id = regular.json()["round_id"]

    # Личный раунд из двух веб-анкет (идёт после обычного раунда).
    survey = (await client.get(f"/api/rooms/{code}/survey")).json()
    q0 = survey["questions"][0]["id"]
    for client_id, name, answer in (
        ("client-awards-anya", "Аня", "Minecraft"),
        ("client-awards-boris", "Борис", "Dota 2"),
    ):
        resp = await client.post(f"/api/rooms/{code}/survey", json={
            "client_id": client_id,
            "display_name": name,
            "answers": [{"survey_question_id": q0, "answer_text": answer}],
        })
        assert resp.status_code == 200
    personal = await client.post(f"/api/rooms/{code}/rounds/generate-personal", json={"max_questions": 2})
    assert personal.status_code == 201, personal.text
    assert personal.json()["questions_count"] == 2
    personal_round_id = personal.json()["round_id"]

    async with async_session_factory() as session:
        regular_questions = list(
            (await session.execute(select(Question).where(Question.round_id == regular_round_id).order_by(Question.order_index))).scalars().all()
        )
        personal_questions = list(
            (await session.execute(select(Question).where(Question.round_id == personal_round_id).order_by(Question.id))).scalars().all()
        )
        assert len(regular_questions) == 2 and len(personal_questions) == 2
        rq1, rq2 = regular_questions
        pq1, pq2 = personal_questions

        def add_answer(question_id: int, player_id: int, *, correct: bool, reaction_ms: int | None = None) -> None:
            session.add(
                Answer(
                    question_id=question_id,
                    player_id=player_id,
                    selected_option_index=1 if correct else 0,
                    is_correct=correct,
                    reaction_ms=reaction_ms,
                    points_awarded=1000 if correct else 0,
                )
            )

        # Обычные вопросы: Аня — 2 верных подряд (серия 2), Борис — быстрее всех в среднем (500 мс).
        add_answer(rq1.id, anya["player_id"], correct=True, reaction_ms=1000)
        add_answer(rq2.id, anya["player_id"], correct=True, reaction_ms=2000)
        add_answer(rq1.id, boris["player_id"], correct=True, reaction_ms=500)
        add_answer(rq2.id, boris["player_id"], correct=False, reaction_ms=600)
        add_answer(rq1.id, vova["player_id"], correct=False, reaction_ms=700)
        add_answer(rq2.id, vova["player_id"], correct=True, reaction_ms=900)
        # Личный раунд: Борис верно ответил на 2 личных вопроса, Аня — на 1.
        add_answer(pq1.id, boris["player_id"], correct=True, reaction_ms=800)
        add_answer(pq2.id, boris["player_id"], correct=True, reaction_ms=850)
        add_answer(pq1.id, anya["player_id"], correct=True, reaction_ms=1200)
        await session.commit()

    await engine.host_start_game(code)
    playing = await engine.send_initial_state(code, "host", None)
    assert playing["awards"] == []
    await engine.host_finish(code)
    finished = await engine.send_initial_state(code, "host", None)
    assert finished["phase"] == "FINISHED"
    awards = {item["key"]: item for item in finished["awards"]}
    assert list(awards) == ["fastest_finger", "sniper", "best_friend", "marathon"]

    fastest = awards["fastest_finger"]
    assert fastest["title"] == "Самый быстрый палец"
    assert fastest["player_name"] == "Борис"
    # Среднее по верным ответам Бориса: (500 + 800 + 850) / 3 ≈ 716.7 мс.
    assert fastest["value"] == 716.7
    assert fastest["value_label"] == "0,72 с"

    sniper = awards["sniper"]
    assert sniper["title"] == "Снайпер"
    assert sniper["player_name"] == "Аня"
    assert sniper["value"] == 3

    friend = awards["best_friend"]
    assert friend["title"] == "Лучший друг"
    assert friend["player_name"] == "Борис"
    assert friend["value"] == 2

    marathon = awards["marathon"]
    assert marathon["title"] == "Марафонец"
    assert marathon["player_name"] == "Борис"
    assert marathon["value"] == 4

    # У комнаты без ответов номинаций нет.
    empty_room = await _create_room(client)
    empty_code = empty_room["room"]["code"]
    await _join(client, empty_code, "Гена")
    await client.post(
        f"/api/rooms/{empty_code}/rounds/build", json={"question_bank_ids": [bank_items[0]["id"]]}
    )
    await engine.host_start_game(empty_code)
    await engine.host_finish(empty_code)
    empty_finished = await engine.send_initial_state(empty_code, "host", None)
    assert empty_finished["awards"] == []
