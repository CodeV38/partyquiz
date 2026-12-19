"""Тесты игрового движка: фазы, механики ответов, BUZZ, пауза и восстановление."""
from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.database import async_session_factory
from app.game_engine import GameError, parse_state
from app.models import Answer, GameEvent, GameSession, Player, Question, Room, Round, Team
from app.runtime import engine
from app.utils import generate_token, now_ms

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture(autouse=True)
async def _cleanup_timers():
    yield
    for code in list(engine._timers):
        engine._cancel_timer(code)


def _mc_spec(**overrides: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "question_type": "multiple_choice",
        "options": ["A", "B", "C", "D"],
        "correct_option_index": 1,
        "correct_answer_text": "B",
        "points": 1000,
        "time_limit_sec": 20,
    }
    spec.update(overrides)
    return spec


async def _setup_room(
    code: str = "TEST1",
    *,
    mode: str = "solo",
    allow_self_answer: bool = False,
    players: list[tuple[str, str | None]] | None = None,
    questions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    players = players or [("Аня", None), ("Борис", None)]
    if questions is None:
        questions = [_mc_spec()]
    async with async_session_factory() as session:
        room = Room(
            code=code,
            title="Тестовый квиз",
            mode=mode,
            allow_self_answer=allow_self_answer,
            status="lobby",
            host_token=generate_token(16),
            version=1,
        )
        session.add(room)
        await session.flush()

        team_by_name: dict[str, Team] = {}
        if mode == "team":
            for idx, (_, team_name) in enumerate(players):
                name = (team_name or "Без команды").strip()
                if name not in team_by_name:
                    team = Team(
                        room_id=room.id,
                        name=name,
                        color=["#3B82F6", "#EF4444", "#10B981"][idx % 3],
                        score=0,
                    )
                    session.add(team)
                    await session.flush()
                    team_by_name[name] = team

        player_by_name: dict[str, Player] = {}
        for name, team_name in players:
            team = team_by_name.get((team_name or "Без команды").strip()) if mode == "team" else None
            player = Player(room_id=room.id, name=name, team_id=team.id if team else None)
            session.add(player)
            await session.flush()
            player_by_name[name] = player

        round_obj = Round(room_id=room.id, title="Раунд 1", category="general", order_index=0)
        session.add(round_obj)
        await session.flush()

        question_ids: list[int] = []
        for idx, spec in enumerate(questions):
            target_name = spec.get("target_name")
            target = player_by_name.get(target_name) if target_name else None
            question = Question(
                round_id=round_obj.id,
                question_type=spec.get("question_type", "multiple_choice"),
                text=spec.get("text", f"Вопрос {idx + 1}?"),
                options_json=spec.get("options"),
                correct_option_index=spec.get("correct_option_index"),
                correct_answer_text=spec.get("correct_answer_text"),
                time_limit_sec=spec.get("time_limit_sec", 20),
                points=spec.get("points", 1000),
                target_player_id=target.id if target else None,
                target_display_name=target.name if target else spec.get("target_display_name"),
                order_index=idx,
            )
            session.add(question)
            await session.flush()
            question_ids.append(question.id)

        await session.commit()
        return {
            "code": code,
            "room_id": room.id,
            "host_token": room.host_token,
            "players": {
                name: {"id": p.id, "team_id": p.team_id} for name, p in player_by_name.items()
            },
            "teams": {name: t.id for name, t in team_by_name.items()},
            "question_ids": question_ids,
        }


async def _get_room(code: str) -> Room:
    async with async_session_factory() as session:
        return (await session.execute(select(Room).where(Room.code == code))).scalar_one()


async def _state(code: str) -> dict[str, Any]:
    return parse_state(await _get_room(code))


async def _get_player(player_id: int) -> Player:
    async with async_session_factory() as session:
        return await session.get(Player, player_id)


async def _update_state(code: str, mutator) -> None:
    async with async_session_factory() as session:
        room = (await session.execute(select(Room).where(Room.code == code))).scalar_one()
        state = parse_state(room)
        mutator(state)
        room.state_json = json.dumps(state, ensure_ascii=False)
        await session.commit()


async def _answers(question_id: int) -> list[Answer]:
    async with async_session_factory() as session:
        return list(
            (await session.execute(select(Answer).where(Answer.question_id == question_id))).scalars().all()
        )


async def test_multiple_choice_full_flow_and_privacy():
    setup = await _setup_room()
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]
    boris = setup["players"]["Борис"]["id"]

    await engine.host_start_game(code)
    state = await _state(code)
    assert state["phase"] == "QUESTION_PREVIEW"
    room = await _get_room(code)
    assert room.status == "playing"
    assert state["session_id"]

    # До начала вопроса правильный ответ не раскрывается никому.
    preview = await engine.send_initial_state(code, "screen", None)
    assert preview["phase"] == "QUESTION_PREVIEW"
    assert preview["question"]["correct_option_index"] is None
    assert preview["question"]["correct_answer_text"] is None
    assert preview["timer"]["frozen"] is True

    await engine.host_show_question(code)
    state = await _state(code)
    assert state["phase"] == "ANSWERING"
    assert state["question_started_at_ms"] is not None
    assert state["deadline_at_ms"] > state["question_started_at_ms"]
    instance = state["question_instance_id"]

    screen = await engine.send_initial_state(code, "screen", None)
    anya_view = await engine.send_initial_state(code, "player", anya)
    assert screen["question"]["correct_option_index"] is None
    assert screen["question"]["correct_answer_text"] is None
    assert anya_view["question"]["correct_option_index"] is None
    assert anya_view["results"] is None
    assert screen["results"] is None
    assert anya_view["can"]["answer"] is True
    assert anya_view["can"]["already_answered"] is False
    assert anya_view["timer"]["frozen"] is False

    await engine.submit_answer(code, anya, instance, 1)
    anya_view = await engine.send_initial_state(code, "player", anya)
    boris_view = await engine.send_initial_state(code, "player", boris)
    assert anya_view["can"]["answer"] is False
    assert anya_view["can"]["already_answered"] is True
    assert boris_view["can"]["answer"] is True
    assert screen_privacy_safe(await engine.send_initial_state(code, "screen", None))

    with pytest.raises(GameError, match="уже ответили"):
        await engine.submit_answer(code, anya, instance, 0)
    with pytest.raises(GameError, match="неактуален"):
        await engine.submit_answer(code, boris, "wrong-instance", 1)
    with pytest.raises(GameError, match="Некорректный вариант"):
        await engine.submit_answer(code, boris, instance, 9)

    await engine.submit_answer(code, boris, instance, 0)
    assert (await _get_player(anya)).score == 1000
    assert (await _get_player(boris)).score == 0

    await engine.host_reveal(code)
    state = await _state(code)
    assert state["phase"] == "REVEAL"
    boris_view = await engine.send_initial_state(code, "player", boris)
    assert boris_view["question"]["correct_option_index"] == 1
    assert boris_view["question"]["correct_answer_text"] == "B"
    results = {item["player_name"]: item for item in boris_view["results"]}
    assert results["Аня"]["is_correct"] is True
    assert results["Аня"]["points_awarded"] == 1000
    assert results["Аня"]["selected_option_index"] == 1
    assert results["Борис"]["is_correct"] is False
    assert results["Борис"]["points_awarded"] == 0
    assert boris_view["leaderboard"][0]["name"] == "Аня"
    assert boris_view["leaderboard"][0]["score"] == 1000
    assert boris_view["can"]["answer"] is False

    await engine.host_next(code)
    assert (await _state(code))["phase"] == "ROUND_RESULTS"
    await engine.host_next(code)
    state = await _state(code)
    room = await _get_room(code)
    assert state["phase"] == "FINISHED"
    assert room.status == "finished"
    assert room.current_question_id is None
    async with async_session_factory() as session:
        game_session = await session.get(GameSession, state["session_id"])
        assert game_session is not None
        assert game_session.status == "finished"
        assert game_session.ended_at is not None


def screen_privacy_safe(view: dict[str, Any]) -> bool:
    return view["question"]["correct_option_index"] is None and view["results"] is None


async def test_speed_choice_bonus_decays_with_remaining_time():
    setup = await _setup_room(
        "SPD01",
        players=[("Аня", None), ("Борис", None), ("Вова", None), ("Гена", None)],
        questions=[_mc_spec(question_type="speed_choice", time_limit_sec=15, points=1000, correct_option_index=0)],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]
    boris = setup["players"]["Борис"]["id"]
    vova = setup["players"]["Вова"]["id"]
    gena = setup["players"]["Гена"]["id"]
    question_id = setup["question_ids"][0]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    # Три правильных ответа: с полным запасом времени, чуть позже и на исходе таймера.
    await engine.submit_answer(code, anya, instance, 0)
    await engine.submit_answer(code, boris, instance, 0)

    # Сжимаем дедлайн, чтобы бонус третьего игрока был заметно меньше.
    def shrink(state: dict[str, Any]) -> None:
        state["deadline_at_ms"] = now_ms() + 1000

    await _update_state(code, shrink)
    await engine.submit_answer(code, vova, instance, 0)
    # Неверный ответ очков не приносит.
    await engine.submit_answer(code, gena, instance, 1)

    scores = {pid: (await _get_player(pid)).score for pid in (anya, boris, vova, gena)}
    assert 1000 < scores[anya] <= 1500
    assert 1000 < scores[boris] <= 1500
    assert 1000 <= scores[vova] < scores[anya]
    assert scores[gena] == 0

    answers = {a.player_id: a for a in await _answers(question_id)}
    assert answers[anya].is_correct is True
    assert answers[anya].points_awarded == scores[anya]
    assert answers[vova].points_awarded == scores[vova]
    assert answers[gena].is_correct is False
    assert answers[gena].points_awarded == 0


async def test_late_answer_auto_reveals_and_is_rejected():
    setup = await _setup_room("LATE1")
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    await _update_state(code, lambda state: state.update({"deadline_at_ms": now_ms() - 50}))

    with pytest.raises(GameError, match="истекло"):
        await engine.submit_answer(code, anya, instance, 1)
    state = await _state(code)
    assert state["phase"] == "REVEAL"
    assert (await _get_player(anya)).score == 0
    assert await _answers(setup["question_ids"][0]) == []


async def test_timeout_handler_reveals_and_persists_state():
    setup = await _setup_room("TIME1", questions=[_mc_spec(time_limit_sec=1)])
    code = setup["code"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    await _update_state(code, lambda state: state.update({"deadline_at_ms": now_ms() - 10}))
    await engine._on_timeout(code, instance)

    state = await _state(code)
    assert state["phase"] == "REVEAL"
    assert state["deadline_at_ms"] is None
    assert (await _get_room(code)).status == "playing"


async def test_timer_auto_reveals_after_time_limit():
    setup = await _setup_room("TIME2", questions=[_mc_spec(time_limit_sec=1)])
    code = setup["code"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    assert (await _state(code))["phase"] == "ANSWERING"

    await asyncio.sleep(1.4)
    state = await _state(code)
    assert state["phase"] == "REVEAL"
    assert state["deadline_at_ms"] is None


async def test_buzzer_single_winner_privacy_wrong_then_right():
    setup = await _setup_room(
        "BUZ01",
        players=[("Аня", None), ("Борис", None), ("Вова", None)],
        questions=[
            {
                "question_type": "buzzer",
                "correct_answer_text": "Париж",
                "options": None,
                "correct_option_index": None,
                "points": 1500,
                "time_limit_sec": 30,
            }
        ],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]
    boris = setup["players"]["Борис"]["id"]
    names = {anya: "Аня", boris: "Борис"}

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    # Одновременные нажатия: ровно один победитель, второй получает GameError.
    results = await asyncio.gather(
        engine.press_buzzer(code, anya, instance),
        engine.press_buzzer(code, boris, instance),
        return_exceptions=True,
    )
    assert sum(1 for r in results if r is None) == 1
    assert sum(1 for r in results if isinstance(r, GameError)) == 1

    state = await _state(code)
    assert state["phase"] == "BUZZER_LOCKED"
    winner_id = state["buzzer_winner_id"]
    loser_id = boris if winner_id == anya else anya
    assert winner_id in (anya, boris)
    assert state["buzzer_winner_name"] == names[winner_id]
    assert state["buzzer_winner_at"]
    assert state["buzzer_winner_ms"]
    assert state["remaining_ms_at_lock"] > 0
    assert state["deadline_at_ms"] is None
    assert (await _get_room(code)).buzzer_winner_id == winner_id

    # Приватность: правильный ответ в BUZZER_LOCKED видит только ведущий.
    screen = await engine.send_initial_state(code, "screen", None)
    host = await engine.send_initial_state(code, "host", None)
    winner_view = await engine.send_initial_state(code, "player", winner_id)
    loser_view = await engine.send_initial_state(code, "player", loser_id)
    assert screen["question"]["correct_answer_text"] is None
    assert winner_view["question"]["correct_answer_text"] is None
    assert loser_view["question"]["correct_answer_text"] is None
    assert host["question"]["correct_answer_text"] == "Париж"
    assert screen["results"] is None and winner_view["results"] is None
    assert screen["buzzer"]["locked"] is True
    assert screen["buzzer"]["winner_id"] == winner_id
    assert host["buzzer"]["winner_id"] == winner_id
    assert winner_view["can"]["buzz"] is False
    assert loser_view["can"]["buzz"] is False

    # Неверный ответ: фаза возвращается в ANSWERING, победитель больше не может жать BUZZ.
    await engine.host_judge_buzzer(code, False)
    state = await _state(code)
    assert state["phase"] == "ANSWERING"
    assert state["buzzer_winner_id"] is None
    assert state["remaining_ms_at_lock"] is None
    assert state["deadline_at_ms"] > now_ms()
    assert winner_id in state["buzzer_failed_player_ids"]
    winner_view = await engine.send_initial_state(code, "player", winner_id)
    loser_view = await engine.send_initial_state(code, "player", loser_id)
    assert winner_view["can"]["buzz"] is False
    assert loser_view["can"]["buzz"] is True
    assert winner_view["question"]["correct_answer_text"] is None
    assert (await _get_room(code)).buzzer_winner_id is None

    with pytest.raises(GameError, match="ошиблись"):
        await engine.press_buzzer(code, winner_id, instance)

    # Второй игрок жмёт BUZZ и получает верный вердикт ведущего.
    await engine.press_buzzer(code, loser_id, instance)
    state = await _state(code)
    assert state["phase"] == "BUZZER_LOCKED"
    assert state["buzzer_winner_id"] == loser_id

    await engine.host_judge_buzzer(code, True)
    state = await _state(code)
    assert state["phase"] == "REVEAL"
    assert (await _get_player(loser_id)).score == 1500
    assert (await _get_player(winner_id)).score == 0

    revealed = await engine.send_initial_state(code, "screen", None)
    assert revealed["question"]["correct_answer_text"] == "Париж"
    assert revealed["leaderboard"][0]["name"] == names[loser_id]
    assert revealed["leaderboard"][0]["score"] == 1500
    results = revealed["results"]
    assert len(results) == 1
    assert results[0]["player_id"] == loser_id
    assert results[0]["is_correct"] is True
    assert results[0]["points_awarded"] == 1500

    answers = await _answers(setup["question_ids"][0])
    assert len(answers) == 1
    assert answers[0].player_id == loser_id
    assert answers[0].is_correct is True
    assert answers[0].points_awarded == 1500


async def test_buzzer_wrong_with_no_time_left_goes_to_reveal():
    setup = await _setup_room(
        "BUZ02",
        players=[("Аня", None), ("Борис", None)],
        questions=[
            {
                "question_type": "buzzer",
                "correct_answer_text": "Ответ",
                "options": None,
                "correct_option_index": None,
                "points": 1500,
                "time_limit_sec": 30,
            }
        ],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]
    await engine.press_buzzer(code, anya, instance)

    await _update_state(code, lambda state: state.update({"remaining_ms_at_lock": 0}))
    await engine.host_judge_buzzer(code, False)

    state = await _state(code)
    assert state["phase"] == "REVEAL"
    assert anya in state["buzzer_failed_player_ids"]
    assert (await _get_player(anya)).score == 0


@pytest.mark.parametrize("kind", ["speed_choice", "buzzer"])
async def test_reaction_excludes_pause(monkeypatch, kind):
    data = await _setup_room(questions=[_mc_spec(question_type=kind)])
    code = data["code"]
    pid = data["players"]["Аня"]["id"]
    clock = now_ms()
    monkeypatch.setattr("app.game_engine.now_ms", lambda: clock)
    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]
    clock += 150
    await engine.host_pause(code)
    clock += 30000
    await engine.host_resume(code)
    clock += 250
    if kind == "buzzer":
        await engine.press_buzzer(code, pid, instance)
        clock += 5000
        await engine.host_judge_buzzer(code, True)
    else:
        await engine.submit_answer(code, pid, instance, 1)
        await engine.host_reveal(code)
    view = await engine.send_initial_state(code, "screen", None)
    assert view["results"][0]["reaction_ms"] == 400


@pytest.mark.parametrize("kind", ["multiple_choice", "buzzer"])
async def test_deadline_is_exclusive(monkeypatch, kind):
    data = await _setup_room(questions=[_mc_spec(question_type=kind)])
    code = data["code"]
    pid = data["players"]["Аня"]["id"]
    await engine.host_start_game(code)
    await engine.host_show_question(code)
    state = await _state(code)
    monkeypatch.setattr("app.game_engine.now_ms", lambda: state["deadline_at_ms"])
    with pytest.raises(GameError, match="истекло"):
        if kind == "buzzer":
            await engine.press_buzzer(code, pid, state["question_instance_id"])
        else:
            await engine.submit_answer(code, pid, state["question_instance_id"], 1)


async def test_boolean_is_not_an_option_index():
    data = await _setup_room()
    code = data["code"]
    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]
    with pytest.raises(GameError, match="Некорректный вариант"):
        await engine.submit_answer(code, data["players"]["Аня"]["id"], instance, True)


async def test_team_mode_scores_and_one_answer_per_team():
    setup = await _setup_room(
        "TEAM1",
        mode="team",
        players=[("Аня", "Красные"), ("Борис", "Красные"), ("Вова", "Синие"), ("Гена", "Синие")],
        questions=[_mc_spec(correct_option_index=2, points=1000)],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]
    boris = setup["players"]["Борис"]["id"]
    vova = setup["players"]["Вова"]["id"]
    gena = setup["players"]["Гена"]["id"]
    red_id = setup["teams"]["Красные"]
    blue_id = setup["teams"]["Синие"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    await engine.submit_answer(code, anya, instance, 2)
    with pytest.raises(GameError, match="команда уже ответила"):
        await engine.submit_answer(code, boris, instance, 2)
    await engine.submit_answer(code, vova, instance, 0)

    assert (await _get_player(anya)).score == 1000
    assert (await _get_player(boris)).score == 0
    async with async_session_factory() as session:
        red = await session.get(Team, red_id)
        blue = await session.get(Team, blue_id)
        assert red is not None and blue is not None
        assert red.score == 1000
        assert blue.score == 0

    gena_view = await engine.send_initial_state(code, "player", gena)
    assert gena_view["mode"] == "team"
    assert [entry["name"] for entry in gena_view["leaderboard"]] == ["Красные", "Синие"]
    assert all(t["score"] == 0 for t in gena_view["teams"] + gena_view["leaderboard"])
    assert gena_view["leaderboard"][1]["is_current"] is True
    assert gena_view["answered_count"] == 2
    assert gena_view["total_eligible"] == 2
    assert gena_view["can"]["answer"] is False  # команда Синие уже ответила

    anya_view = await engine.send_initial_state(code, "player", anya)
    assert anya_view["leaderboard"][0]["is_current"] is True

    await engine.host_reveal(code)
    revealed = await engine.send_initial_state(code, "screen", None)
    assert revealed["leaderboard"][0]["score"] == 1000
    results = {item["player_name"]: item for item in revealed["results"]}
    assert results["Аня"]["team_name"] == "Красные"
    assert results["Вова"]["team_name"] == "Синие"


async def test_team_buzzer_failed_team_blocks_teammate():
    setup = await _setup_room(
        "TEAM2",
        mode="team",
        players=[("Аня", "Красные"), ("Борис", "Красные"), ("Вова", "Синие")],
        questions=[
            {
                "question_type": "buzzer",
                "correct_answer_text": "Правильный ответ",
                "options": None,
                "correct_option_index": None,
                "points": 1500,
                "time_limit_sec": 30,
            }
        ],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]
    boris = setup["players"]["Борис"]["id"]
    vova = setup["players"]["Вова"]["id"]
    red_id = setup["teams"]["Красные"]
    blue_id = setup["teams"]["Синие"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    await engine.press_buzzer(code, anya, instance)
    await engine.host_judge_buzzer(code, False)

    state = await _state(code)
    assert red_id in state["buzzer_failed_team_ids"]
    boris_view = await engine.send_initial_state(code, "player", boris)
    vova_view = await engine.send_initial_state(code, "player", vova)
    assert boris_view["can"]["buzz"] is False
    assert vova_view["can"]["buzz"] is True

    with pytest.raises(GameError, match="команда уже ошиблась"):
        await engine.press_buzzer(code, boris, instance)

    await engine.press_buzzer(code, vova, instance)
    await engine.host_judge_buzzer(code, True)

    assert (await _get_player(vova)).score == 1500
    async with async_session_factory() as session:
        red = await session.get(Team, red_id)
        blue = await session.get(Team, blue_id)
        assert red is not None and blue is not None
        assert red.score == 0
        assert blue.score == 1500


async def test_personal_question_observer_cannot_answer():
    setup = await _setup_room(
        "PER01",
        allow_self_answer=False,
        players=[("Аня", None), ("Борис", None)],
        questions=[_mc_spec(target_name="Аня", points=1200, correct_option_index=0)],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]
    boris = setup["players"]["Борис"]["id"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    anya_view = await engine.send_initial_state(code, "player", anya)
    boris_view = await engine.send_initial_state(code, "player", boris)
    screen_view = await engine.send_initial_state(code, "screen", None)
    assert anya_view["question"]["is_personal"] is True
    assert anya_view["question"]["target_display_name"] == "Аня"
    assert anya_view["can"]["is_observer"] is True
    assert anya_view["can"]["answer"] is False
    assert boris_view["can"]["is_observer"] is False
    assert boris_view["can"]["answer"] is True
    assert anya_view["total_eligible"] == 1
    assert screen_view["total_eligible"] == 1

    with pytest.raises(GameError, match="своём вопросе"):
        await engine.submit_answer(code, anya, instance, 0)
    await engine.submit_answer(code, boris, instance, 0)
    assert (await _get_player(boris)).score == 1200
    assert (await _get_player(anya)).score == 0


async def test_personal_question_allow_self_answer():
    setup = await _setup_room(
        "PER02",
        allow_self_answer=True,
        players=[("Аня", None), ("Борис", None)],
        questions=[_mc_spec(target_name="Аня", points=1200, correct_option_index=0)],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    anya_view = await engine.send_initial_state(code, "player", anya)
    assert anya_view["can"]["is_observer"] is False
    assert anya_view["can"]["answer"] is True
    assert anya_view["total_eligible"] == 2

    await engine.submit_answer(code, anya, instance, 0)
    assert (await _get_player(anya)).score == 1200


async def test_pause_resume_and_server_restart_recovery():
    setup = await _setup_room("PAUSE1")
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]

    with pytest.raises(GameError, match="не на паузе"):
        await engine.host_resume(code)

    await asyncio.sleep(0.05)
    await engine.host_pause(code)
    state = await _state(code)
    assert state["phase"] == "PAUSED"
    assert state["paused_from_phase"] == "ANSWERING"
    assert 0 < state["paused_remaining_ms"] <= 20000
    assert state["deadline_at_ms"] is None

    with pytest.raises(GameError, match="нельзя отвечать"):
        await engine.submit_answer(code, anya, instance, 1)
    paused_view = await engine.send_initial_state(code, "player", anya)
    assert paused_view["can"]["answer"] is False
    assert paused_view["paused_from_phase"] == "ANSWERING"
    assert paused_view["timer"]["frozen"] is True

    with pytest.raises(GameError, match="нельзя поставить игру на паузу"):
        await engine.host_pause(code)

    await engine.host_resume(code)
    state = await _state(code)
    assert state["phase"] == "ANSWERING"
    assert state["deadline_at_ms"] is not None
    assert state["paused_from_phase"] is None
    view = await engine.send_initial_state(code, "player", anya)
    assert view["can"]["answer"] is True
    assert view["paused_from_phase"] is None

    # Симулируем перезапуск сервера: комната «зависла» в ANSWERING.
    await _update_state(code, lambda st: st.update({"deadline_at_ms": now_ms() + 5000}))
    recovered = await engine.recover_rooms()
    assert recovered == 1
    state = await _state(code)
    assert state["phase"] == "PAUSED"
    assert state["paused_from_phase"] == "ANSWERING"
    assert 0 < state["paused_remaining_ms"] <= 5000
    assert state["deadline_at_ms"] is None
    async with async_session_factory() as session:
        events = list(
            (
                await session.execute(
                    select(GameEvent).where(
                        GameEvent.room_id == setup["room_id"],
                        GameEvent.event_type == "server_restart_recovery",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1
        assert events[0].payload_json["from_phase"] == "ANSWERING"

    # Повторное восстановление уже не трогает комнату на паузе.
    assert await engine.recover_rooms() == 0

    await engine.host_resume(code)
    state = await _state(code)
    assert state["phase"] == "ANSWERING"
    assert state["deadline_at_ms"] is not None
    await engine.submit_answer(code, anya, instance, 1)
    assert (await _get_player(anya)).score == 1000


async def test_pause_resume_during_buzzer_lock():
    setup = await _setup_room(
        "PAUSE2",
        players=[("Аня", None), ("Борис", None)],
        questions=[
            {
                "question_type": "buzzer",
                "correct_answer_text": "Ответ",
                "options": None,
                "correct_option_index": None,
                "points": 1500,
                "time_limit_sec": 30,
            }
        ],
    )
    code = setup["code"]
    anya = setup["players"]["Аня"]["id"]

    await engine.host_start_game(code)
    await engine.host_show_question(code)
    instance = (await _state(code))["question_instance_id"]
    await engine.press_buzzer(code, anya, instance)
    locked = await _state(code)
    remaining = locked["remaining_ms_at_lock"]
    assert remaining > 0

    await engine.host_pause(code)
    paused = await _state(code)
    assert paused["phase"] == "PAUSED"
    assert paused["paused_from_phase"] == "BUZZER_LOCKED"
    assert paused["paused_remaining_ms"] == remaining
    with pytest.raises(GameError, match="никто не ждёт"):
        await engine.host_judge_buzzer(code, True)

    await engine.host_resume(code)
    resumed = await _state(code)
    assert resumed["phase"] == "BUZZER_LOCKED"
    assert resumed["remaining_ms_at_lock"] == remaining
    assert resumed["deadline_at_ms"] is None
    assert resumed["buzzer_winner_id"] == anya

    await engine.host_judge_buzzer(code, True)
    assert (await _state(code))["phase"] == "REVEAL"
    assert (await _get_player(anya)).score == 1500


async def test_host_finish_and_invalid_transitions():
    setup = await _setup_room("FIN01")
    code = setup["code"]

    with pytest.raises(GameError, match="нельзя открыть ответ"):
        await engine.host_reveal(code)
    await _setup_room("EMPTY", questions=[])
    with pytest.raises(GameError, match="Сначала соберите"):
        await engine.host_start_game("EMPTY")

    await engine.host_start_game(code)
    with pytest.raises(GameError, match="уже начата"):
        await engine.host_start_game(code)
    await engine.host_finish(code)
    state = await _state(code)
    assert state["phase"] == "FINISHED"
    assert (await _get_room(code)).status == "finished"
    with pytest.raises(GameError, match="не запущена"):
        await engine.host_finish(code)
    with pytest.raises(GameError, match="не найдена"):
        await engine.host_start_game("NOPE1")


async def test_history_and_times_played_increment_for_bank_question():
    from app.models import QuestionBank, QuestionHistory, ScoreEvent

    async with async_session_factory() as session:
        bank = QuestionBank(
            category="general",
            difficulty="easy",
            question_type="multiple_choice",
            text="Вопрос из банка?",
            options_json=["A", "B", "C", "D"],
            correct_option_index=0,
            correct_answer_text="A",
            source="seed",
            times_played=0,
        )
        session.add(bank)
        await session.flush()
        room = Room(code="HIST1", title="История", mode="solo", status="lobby", host_token=generate_token(8))
        session.add(room)
        await session.flush()
        round_obj = Round(room_id=room.id, title="Раунд", category="general", order_index=0)
        session.add(round_obj)
        await session.flush()
        question = Question(
            round_id=round_obj.id,
            source_bank_id=bank.id,
            question_type="multiple_choice",
            text=bank.text,
            options_json=["A", "B", "C", "D"],
            correct_option_index=0,
            correct_answer_text="A",
            time_limit_sec=20,
            points=1000,
            order_index=0,
        )
        session.add(question)
        player = Player(room_id=room.id, name="Аня")
        session.add(player)
        await session.commit()
        bank_id, player_id, question_id = bank.id, player.id, question.id

    await engine.host_start_game("HIST1")
    await engine.host_show_question("HIST1")
    instance = (await _state("HIST1"))["question_instance_id"]
    await engine.submit_answer("HIST1", player_id, instance, 0)

    async with async_session_factory() as session:
        bank = await session.get(QuestionBank, bank_id)
        assert bank is not None
        assert bank.times_played == 1
        assert bank.last_played_at is not None
        history = list(
            (await session.execute(select(QuestionHistory).where(QuestionHistory.question_bank_id == bank_id)))
            .scalars()
            .all()
        )
        assert len(history) == 1
        score_events = list(
            (await session.execute(select(ScoreEvent).where(ScoreEvent.question_id == question_id)))
            .scalars()
            .all()
        )
        assert len(score_events) == 1
        assert score_events[0].delta == 1000
        assert score_events[0].player_id == player_id
