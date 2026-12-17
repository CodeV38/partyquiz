"""Игровой движок PartyQuiz: фазы, таймеры, ответы, BUZZ и восстановление."""
from __future__ import annotations

import asyncio
import json
import logging
import math
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models import (
    Answer,
    GameEvent,
    GameSession,
    Player,
    Question,
    QuestionBank,
    QuestionHistory,
    Round,
    Room,
    ScoreEvent,
    Team,
    utcnow,
)
from app.utils import iso_now, now_ms
from app.ws_manager import ConnectionManager

logger = logging.getLogger(__name__)

ACTIVE_QUESTION_PHASES = {"QUESTION_PREVIEW", "ANSWERING", "BUZZER_LOCKED", "REVEAL", "PAUSED"}
MAX_WS_MESSAGE = 16 * 1024


class GameError(Exception):
    """Ошибка игрового действия, которую безопасно показать клиенту."""


@dataclass
class RoomContext:
    room: Room
    state: dict[str, Any]
    rounds: list[Round]
    questions_by_round: dict[int, list[Question]]
    active_rounds: list[tuple[Round, list[Question]]]
    players: list[Player]
    teams: list[Team]
    answers: list[Answer]
    current_round: Round | None
    current_questions: list[Question]
    current_question: Question | None


def default_state() -> dict[str, Any]:
    return {
        "phase": "LOBBY",
        "round_index": 0,
        "question_index": 0,
        "question_instance_id": None,
        "question_started_at_ms": None,
        "deadline_at_ms": None,
        "remaining_ms_at_lock": None,
        "buzzer_winner_id": None,
        "buzzer_winner_name": None,
        "buzzer_winner_at": None,
        "buzzer_winner_ms": None,
        "buzzer_failed_player_ids": [],
        "buzzer_failed_team_ids": [],
        "paused_from_phase": None,
        "paused_remaining_ms": 0,
        "session_id": None,
    }


def parse_state(room: Room) -> dict[str, Any]:
    base = default_state()
    if room.state_json:
        try:
            loaded = json.loads(room.state_json)
            if isinstance(loaded, dict):
                base.update(loaded)
        except (ValueError, TypeError):
            pass
    base.setdefault("buzzer_failed_player_ids", [])
    base.setdefault("buzzer_failed_team_ids", [])
    return base


def _save_state(room: Room, state: dict[str, Any]) -> None:
    room.state_json = json.dumps(state, ensure_ascii=False)
    room.version = (room.version or 0) + 1
    room.updated_at = utcnow()


class GameEngine:
    def __init__(self, manager: ConnectionManager) -> None:
        self.manager = manager
        self._locks: dict[str, asyncio.Lock] = {}
        self._timers: dict[str, asyncio.Task[Any]] = {}

    def lock_for(self, room_code: str) -> asyncio.Lock:
        return self._locks.setdefault(room_code, asyncio.Lock())

    # ------------------------------------------------------------------ таймеры
    def _cancel_timer(self, room_code: str) -> None:
        task = self._timers.pop(room_code, None)
        if task and task is not asyncio.current_task() and not task.done():
            task.cancel()

    def _schedule_timeout(self, room_code: str, instance_id: str, delay_ms: int) -> None:
        self._cancel_timer(room_code)

        async def worker() -> None:
            try:
                await asyncio.sleep(max(0.0, delay_ms / 1000))
            except asyncio.CancelledError:
                return
            if self._timers.get(room_code) is asyncio.current_task():
                self._timers.pop(room_code, None)
            await self._on_timeout(room_code, instance_id)

        task = asyncio.create_task(worker())
        self._timers[room_code] = task
        task.add_done_callback(lambda t: t.exception() if not t.cancelled() and t.exception() else None)

    async def _on_timeout(self, room_code: str, instance_id: str) -> None:
        try:
            async with self.lock_for(room_code):
                async with async_session_factory() as session:
                    room = await self._get_room(session, room_code)
                    if not room:
                        return
                    state = parse_state(room)
                    if (
                        room.status != "playing"
                        or state["phase"] != "ANSWERING"
                        or state.get("question_instance_id") != instance_id
                        or not state.get("deadline_at_ms")
                    ):
                        return
                    now = now_ms()
                    if now < state["deadline_at_ms"]:
                        self._schedule_timeout(room_code, instance_id, state["deadline_at_ms"] - now)
                        return
                    await self._enter_reveal(session, room, state, "timeout")
                    _save_state(room, state)
                    await session.commit()
                await self._publish(
                    room_code,
                    [{"type": "question_revealed", "reason": "timeout"}],
                )
        except Exception:
            logger.exception("Ошибка таймера комнаты %s", room_code)

    # ------------------------------------------------------------------ БД-контекст
    async def _get_room(self, session: AsyncSession, room_code: str) -> Room | None:
        code = room_code.strip().upper()
        return (
            await session.execute(select(Room).where(Room.code == code))
        ).scalar_one_or_none()

    async def _load_ctx(self, session: AsyncSession, room: Room) -> RoomContext:
        state = parse_state(room)
        rounds = list(
            (
                await session.execute(
                    select(Round).where(Round.room_id == room.id).order_by(Round.order_index, Round.id)
                )
            )
            .scalars()
            .all()
        )
        all_questions = list(
            (
                await session.execute(
                    select(Question)
                    .join(Round, Question.round_id == Round.id)
                    .where(Round.room_id == room.id)
                    .order_by(Round.order_index, Round.id, Question.order_index, Question.id)
                )
            )
            .scalars()
            .all()
        )
        by_round: dict[int, list[Question]] = {}
        for question in all_questions:
            by_round.setdefault(question.round_id, []).append(question)
        active_rounds = [(rnd, by_round.get(rnd.id, [])) for rnd in rounds if by_round.get(rnd.id)]

        players = list(
            (await session.execute(select(Player).where(Player.room_id == room.id).order_by(Player.id)))
            .scalars()
            .all()
        )
        teams = list(
            (await session.execute(select(Team).where(Team.room_id == room.id).order_by(Team.id)))
            .scalars()
            .all()
        )

        current_round: Round | None = None
        current_questions: list[Question] = []
        current_question: Question | None = None
        ri, qi = state.get("round_index", 0), state.get("question_index", 0)
        if 0 <= ri < len(active_rounds):
            current_round, current_questions = active_rounds[ri]
            if 0 <= qi < len(current_questions):
                current_question = current_questions[qi]

        answers: list[Answer] = []
        if current_question is not None:
            answers = list(
                (
                    await session.execute(
                        select(Answer).where(Answer.question_id == current_question.id).order_by(Answer.id)
                    )
                )
                .scalars()
                .all()
            )

        return RoomContext(
            room=room,
            state=state,
            rounds=rounds,
            questions_by_round=by_round,
            active_rounds=active_rounds,
            players=players,
            teams=teams,
            answers=answers,
            current_round=current_round,
            current_questions=current_questions,
            current_question=current_question,
        )

    def _remaining_ms(self, state: dict[str, Any], now: int) -> int:
        phase = state.get("phase")
        if phase == "ANSWERING" and state.get("deadline_at_ms"):
            return max(0, int(state["deadline_at_ms"]) - now)
        if phase == "BUZZER_LOCKED":
            return max(0, int(state.get("remaining_ms_at_lock") or 0))
        if phase == "PAUSED":
            return max(0, int(state.get("paused_remaining_ms") or 0))
        return 0

    # ------------------------------------------------------------------ сериализация
    def _build_state(self, ctx: RoomContext, role: str, player_id: int | None) -> dict[str, Any]:
        room = ctx.room
        state = ctx.state
        phase = state["phase"]
        now = now_ms()
        q = ctx.current_question if phase in ACTIVE_QUESTION_PHASES else None
        if phase == "PAUSED" and state.get("paused_from_phase") in (None, "ROUND_RESULTS"):
            q = ctx.current_question

        player_by_id = {p.id: p for p in ctx.players}
        team_by_id = {t.id: t for t in ctx.teams}
        viewer = player_by_id.get(player_id) if role == "player" and player_id else None

        answered_player_ids = [a.player_id for a in ctx.answers]
        answered_team_ids = [a.team_id for a in ctx.answers if a.team_id is not None]
        is_observer = bool(q and q.target_player_id and viewer and q.target_player_id == viewer.id and not room.allow_self_answer)
        viewer_already = False
        if viewer and q:
            viewer_already = viewer.id in answered_player_ids or (
                room.mode == "team" and viewer.team_id is not None and viewer.team_id in answered_team_ids
            )

        revealed = phase in ("REVEAL",) or (phase == "FINISHED" and q is not None)
        # Ведущему правильный ответ нужен для вердикта в BUZZ; игроки и экран его не видят.
        host_buzzer_hint = role == "host" and phase == "BUZZER_LOCKED" and q is not None
        show_correct = revealed or host_buzzer_hint
        question_payload: dict[str, Any] | None = None
        if q is not None:
            question_payload = {
                "id": q.id,
                "instance_id": state.get("question_instance_id"),
                "number": state.get("question_index", 0) + 1,
                "total": len(ctx.current_questions),
                "text": q.text,
                "question_type": q.question_type,
                "media_type": q.media_type,
                "media_url": q.media_url,
                "options": q.options_json,
                "time_limit_sec": q.time_limit_sec,
                "points": q.points,
                "target_display_name": q.target_display_name,
                "is_personal": bool(q.target_display_name or q.target_player_id),
                "round_title": ctx.current_round.title if ctx.current_round else None,
                "round_category": ctx.current_round.category if ctx.current_round else None,
                "correct_option_index": q.correct_option_index if show_correct else None,
                "correct_answer_text": q.correct_answer_text if show_correct else None,
            }

        round_index = state.get("round_index", 0)
        round_payload = None
        if 0 <= round_index < len(ctx.active_rounds):
            rnd = ctx.active_rounds[round_index][0]
            round_payload = {
                "id": rnd.id,
                "index": round_index,
                "total": len(ctx.active_rounds),
                "title": rnd.title,
                "category": rnd.category,
            }

        remaining = self._remaining_ms(state, now)
        if phase == "LOBBY":
            remaining = 0
        elif phase == "QUESTION_PREVIEW" and q:
            remaining = q.time_limit_sec * 1000

        timer_payload = {
            "started_at_ms": state.get("question_started_at_ms"),
            "deadline_at_ms": state.get("deadline_at_ms"),
            "remaining_ms": remaining,
            "frozen": phase in ("BUZZER_LOCKED", "PAUSED", "QUESTION_PREVIEW", "REVEAL")
            or phase in ("LOBBY", "ROUND_RESULTS", "FINISHED"),
        }

        can_answer = bool(
            viewer
            and q
            and phase == "ANSWERING"
            and q.question_type in ("multiple_choice", "speed_choice")
            and not is_observer
            and not viewer_already
            and remaining > 0
        )
        failed_players = set(state.get("buzzer_failed_player_ids") or [])
        failed_teams = set(state.get("buzzer_failed_team_ids") or [])
        can_buzz = bool(
            viewer
            and q
            and phase == "ANSWERING"
            and q.question_type == "buzzer"
            and not is_observer
            and viewer.id not in failed_players
            and (viewer.team_id is None or viewer.team_id not in failed_teams)
            and remaining > 0
        )
        can_host = role == "host"

        buzzer_winner_id = state.get("buzzer_winner_id")
        winner = player_by_id.get(buzzer_winner_id) if buzzer_winner_id else None
        buzzer_payload = {
            "winner_id": buzzer_winner_id,
            "winner_name": winner.name if winner else state.get("buzzer_winner_name"),
            "winner_at": state.get("buzzer_winner_at"),
            "failed_player_ids": sorted(failed_players),
            "failed_team_ids": sorted(failed_teams),
            "locked": phase == "BUZZER_LOCKED",
            "can_buzz": can_buzz,
        }

        leaderboard: list[dict[str, Any]] = []
        if room.mode == "team":
            ordered_teams = sorted(ctx.teams, key=lambda t: (-t.score, t.name.casefold()))
            for idx, team in enumerate(ordered_teams, start=1):
                leaderboard.append(
                    {
                        "rank": idx,
                        "id": team.id,
                        "name": team.name,
                        "score": team.score,
                        "color": team.color,
                        "is_current": bool(viewer and viewer.team_id == team.id),
                    }
                )
        else:
            ordered_players = sorted(ctx.players, key=lambda p: (-p.score, p.name.casefold()))
            for idx, player in enumerate(ordered_players, start=1):
                leaderboard.append(
                    {
                        "rank": idx,
                        "id": player.id,
                        "name": player.name,
                        "score": player.score,
                        "is_current": bool(viewer and viewer.id == player.id),
                    }
                )

        results = None
        if revealed and q is not None:
            results = []
            for answer in ctx.answers:
                p = player_by_id.get(answer.player_id)
                t = team_by_id.get(answer.team_id) if answer.team_id else None
                results.append(
                    {
                        "player_id": answer.player_id,
                        "player_name": p.name if p else "Игрок",
                        "team_id": answer.team_id,
                        "team_name": t.name if t else None,
                        "selected_option_index": answer.selected_option_index,
                        "is_correct": answer.is_correct,
                        "points_awarded": answer.points_awarded,
                        "reaction_ms": answer.reaction_ms,
                    }
                )

        eligible_count = len(ctx.teams) if room.mode == "team" else len(ctx.players)
        if q and q.target_player_id and not room.allow_self_answer and room.mode == "solo":
            eligible_count = max(0, eligible_count - 1)

        players_payload = []
        for p in ctx.players:
            team = team_by_id.get(p.team_id) if p.team_id else None
            players_payload.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "team_id": p.team_id,
                    "team_name": team.name if team else None,
                    "score": p.score,
                    "is_connected": p.is_connected,
                }
            )
        teams_payload = [
            {"id": t.id, "name": t.name, "color": t.color, "score": t.score} for t in ctx.teams
        ]

        return {
            "code": room.code,
            "title": room.title,
            "mode": room.mode,
            "status": room.status,
            "phase": phase,
            "allow_self_answer": room.allow_self_answer,
            "version": room.version,
            "server_now_ms": now,
            "round": round_payload,
            "rounds": [
                {
                    "id": r.id,
                    "title": r.title,
                    "category": r.category,
                    "order_index": r.order_index,
                    "questions_count": len(ctx.questions_by_round.get(r.id, [])),
                }
                for r in ctx.rounds
            ],
            "question": question_payload,
            "timer": timer_payload,
            "buzzer": buzzer_payload,
            "players": players_payload,
            "teams": teams_payload,
            "leaderboard": leaderboard,
            "answered_count": len({a.team_id if room.mode == "team" and a.team_id else a.player_id for a in ctx.answers}),
            "total_eligible": eligible_count,
            "answered_player_ids": answered_player_ids,
            "answered_team_ids": answered_team_ids,
            "results": results,
            "can": {
                "answer": can_answer,
                "buzz": can_buzz,
                "is_observer": is_observer,
                "host": can_host,
                "already_answered": viewer_already,
            },
            "viewer": {"role": role, "player_id": player_id},
            "paused_from_phase": state.get("paused_from_phase") if phase == "PAUSED" else None,
        }

    async def _publish(self, room_code: str, events: list[dict[str, Any]] | None = None) -> None:
        async with async_session_factory() as session:
            room = await self._get_room(session, room_code)
            if not room:
                return
            ctx = await self._load_ctx(session, room)
        for conn in self.manager.connections(room.code):
            state = self._build_state(ctx, conn.role, conn.player_id)
            await self.manager.send(conn, {"type": "room_state", "state": state})
        for event in events or []:
            await self.manager.broadcast(room.code, event)

    async def publish_room(self, room_code: str, events: list[dict[str, Any]] | None = None) -> None:
        """Публичный способ разослать актуальное состояние (например, после REST-изменений)."""
        await self._publish(room_code.strip().upper(), events)

    async def send_initial_state(self, room_code: str, role: str, player_id: int | None) -> dict[str, Any] | None:
        async with async_session_factory() as session:
            room = await self._get_room(session, room_code)
            if not room:
                return None
            ctx = await self._load_ctx(session, room)
        return self._build_state(ctx, role, player_id)

    # ------------------------------------------------------------------ логирование
    async def _log_event(
        self,
        session: AsyncSession,
        room: Room,
        state: dict[str, Any],
        event_type: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        session.add(
            GameEvent(
                room_id=room.id,
                session_id=state.get("session_id"),
                event_type=event_type,
                payload_json=payload or {},
            )
        )

    async def _award_points(
        self,
        session: AsyncSession,
        room: Room,
        question: Question,
        player: Player,
        points: int,
        reason: str = "correct",
    ) -> None:
        if points <= 0:
            return
        player.score += points
        team_id = player.team_id
        if team_id:
            team = await session.get(Team, team_id)
            if team:
                team.score += points
        session.add(
            ScoreEvent(
                room_id=room.id,
                question_id=question.id,
                player_id=player.id,
                team_id=team_id,
                delta=points,
                reason=reason,
            )
        )

    async def _mark_question_shown(
        self, session: AsyncSession, room: Room, state: dict[str, Any], question: Question
    ) -> None:
        if not question.source_bank_id:
            return
        bank = await session.get(QuestionBank, question.source_bank_id)
        if bank is None:
            return
        bank.times_played = (bank.times_played or 0) + 1
        bank.last_played_at = utcnow()
        session.add(QuestionHistory(question_bank_id=bank.id, room_id=room.id, played_at=utcnow()))

    # ------------------------------------------------------------------ переходы
    async def _enter_preview(
        self,
        session: AsyncSession,
        room: Room,
        state: dict[str, Any],
        round_index: int,
        question_index: int,
        round_obj: Round,
        questions: list[Question],
        reason: str = "",
    ) -> None:
        q = questions[question_index]
        state["round_index"] = round_index
        state["question_index"] = question_index
        state["question_instance_id"] = str(uuid.uuid4())
        state["phase"] = "QUESTION_PREVIEW"
        state["question_started_at_ms"] = None
        state["deadline_at_ms"] = None
        state["remaining_ms_at_lock"] = None
        state["buzzer_winner_id"] = None
        state["buzzer_winner_name"] = None
        state["buzzer_winner_at"] = None
        state["buzzer_winner_ms"] = None
        state["buzzer_failed_player_ids"] = []
        state["buzzer_failed_team_ids"] = []
        state["paused_from_phase"] = None
        state["paused_remaining_ms"] = 0
        room.current_question_id = q.id
        room.current_round_id = round_obj.id
        room.buzzer_winner_id = None
        self._cancel_timer(room.code)
        await self._mark_question_shown(session, room, state, q)
        await self._log_event(
            session,
            room,
            state,
            "question_preview",
            {"question_id": q.id, "round_id": round_obj.id, "reason": reason},
        )

    async def _enter_reveal(
        self,
        session: AsyncSession,
        room: Room,
        state: dict[str, Any],
        reason: str,
    ) -> None:
        state["phase"] = "REVEAL"
        state["deadline_at_ms"] = None
        state["remaining_ms_at_lock"] = None
        self._cancel_timer(room.code)
        await self._log_event(session, room, state, "question_revealed", {"reason": reason})

    async def _finish_game(
        self, session: AsyncSession, room: Room, state: dict[str, Any], reason: str
    ) -> None:
        state["phase"] = "FINISHED"
        state["deadline_at_ms"] = None
        state["remaining_ms_at_lock"] = None
        state["paused_from_phase"] = None
        state["paused_remaining_ms"] = 0
        room.status = "finished"
        room.current_question_id = None
        room.current_round_id = None
        room.buzzer_winner_id = None
        self._cancel_timer(room.code)
        session_id = state.get("session_id")
        if session_id:
            game_session = await session.get(GameSession, session_id)
            if game_session:
                game_session.status = "finished"
                game_session.ended_at = utcnow()
                game_session.state_json = json.dumps(state, ensure_ascii=False)
        await self._log_event(session, room, state, "game_finished", {"reason": reason})

    # ------------------------------------------------------------------ действия ведущего
    async def host_start_game(self, room_code: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                if room.status != "lobby":
                    raise GameError("Игра уже начата или завершена")
                ctx = await self._load_ctx(session, room)
                if not ctx.active_rounds:
                    raise GameError("Сначала соберите хотя бы один вопрос")
                state = default_state()
                round_obj, questions = ctx.active_rounds[0]
                state["round_index"] = 0
                state["question_index"] = 0
                game_session = GameSession(room_id=room.id, status="playing")
                session.add(game_session)
                await session.flush()
                state["session_id"] = game_session.id
                room.status = "playing"
                await self._enter_preview(session, room, state, 0, 0, round_obj, questions, reason="start_game")
                await self._log_event(session, room, state, "game_started", {})
                _save_state(room, state)
                await session.commit()
            await self._publish(code)

    async def host_show_question(self, room_code: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                if state["phase"] != "QUESTION_PREVIEW":
                    raise GameError("Сейчас нельзя запустить вопрос")
                ctx = await self._load_ctx(session, room)
                q = ctx.current_question
                if q is None:
                    raise GameError("Текущий вопрос не найден")
                now = now_ms()
                duration_ms = max(1, q.time_limit_sec) * 1000
                state["phase"] = "ANSWERING"
                state["question_started_at_ms"] = now
                state["deadline_at_ms"] = now + duration_ms
                state["remaining_ms_at_lock"] = None
                state["buzzer_failed_player_ids"] = []
                state["buzzer_failed_team_ids"] = []
                await self._log_event(session, room, state, "question_started", {"question_id": q.id})
                _save_state(room, state)
                await session.commit()
                self._schedule_timeout(code, state["question_instance_id"], duration_ms)
            await self._publish(code, [{"type": "question_started", "question_id": q.id}])

    async def host_reveal(self, room_code: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                if state["phase"] == "REVEAL":
                    return
                if state["phase"] not in ("QUESTION_PREVIEW", "ANSWERING", "BUZZER_LOCKED"):
                    raise GameError("Сейчас нельзя открыть ответ")
                await self._enter_reveal(session, room, state, "host_reveal")
                _save_state(room, state)
                await session.commit()
            await self._publish(code, [{"type": "question_revealed", "reason": "host_reveal"}])

    async def host_judge_buzzer(self, room_code: str, correct: bool) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                if state["phase"] != "BUZZER_LOCKED" or not state.get("buzzer_winner_id"):
                    raise GameError("Сейчас никто не ждёт вердикта")
                ctx = await self._load_ctx(session, room)
                q = ctx.current_question
                winner = await session.get(Player, state["buzzer_winner_id"])
                if q is None or winner is None or winner.room_id != room.id:
                    raise GameError("Победитель BUZZ не найден")
                if correct:
                    existing = (
                        await session.execute(
                            select(Answer).where(Answer.question_id == q.id, Answer.player_id == winner.id)
                        )
                    ).scalar_one_or_none()
                    if existing is None:
                        started = state.get("question_started_at_ms") or now_ms()
                        reaction_ms = max(0, int(state.get("buzzer_winner_ms") or now_ms()) - int(started))
                        session.add(
                            Answer(
                                question_id=q.id,
                                player_id=winner.id,
                                team_id=winner.team_id,
                                selected_option_index=None,
                                is_correct=True,
                                reaction_ms=reaction_ms,
                                points_awarded=q.points,
                                answered_at=utcnow(),
                            )
                        )
                    await self._award_points(session, room, q, winner, q.points, reason="buzzer_correct")
                    await self._log_event(
                        session,
                        room,
                        state,
                        "buzzer_judged",
                        {"correct": True, "player_id": winner.id, "question_id": q.id},
                    )
                    await self._enter_reveal(session, room, state, "buzzer_correct")
                    _save_state(room, state)
                    await session.commit()
                    await self._publish(
                        code,
                        [
                            {"type": "question_revealed", "reason": "buzzer_correct"},
                            {"type": "leaderboard_updated"},
                        ],
                    )
                else:
                    failed_players = list(state.get("buzzer_failed_player_ids") or [])
                    if winner.id not in failed_players:
                        failed_players.append(winner.id)
                    state["buzzer_failed_player_ids"] = failed_players
                    if winner.team_id is not None:
                        failed_teams = list(state.get("buzzer_failed_team_ids") or [])
                        if winner.team_id not in failed_teams:
                            failed_teams.append(winner.team_id)
                        state["buzzer_failed_team_ids"] = failed_teams
                    remaining = max(0, int(state.get("remaining_ms_at_lock") or 0))
                    state["buzzer_winner_id"] = None
                    state["buzzer_winner_name"] = None
                    state["buzzer_winner_at"] = None
                    state["buzzer_winner_ms"] = None
                    state["remaining_ms_at_lock"] = None
                    room.buzzer_winner_id = None
                    await self._log_event(
                        session,
                        room,
                        state,
                        "buzzer_judged",
                        {"correct": False, "player_id": winner.id, "question_id": q.id},
                    )
                    if remaining <= 0:
                        await self._enter_reveal(session, room, state, "buzzer_wrong_timeout")
                        _save_state(room, state)
                        await session.commit()
                        await self._publish(code, [{"type": "question_revealed", "reason": "timeout"}])
                    else:
                        state["phase"] = "ANSWERING"
                        state["deadline_at_ms"] = now_ms() + remaining
                        _save_state(room, state)
                        await session.commit()
                        self._schedule_timeout(code, state["question_instance_id"], remaining)
                        await self._publish(
                            code,
                            [{"type": "buzzer_reset", "failed_player_id": winner.id}],
                        )

    async def host_next(self, room_code: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                if state["phase"] not in ("REVEAL", "ROUND_RESULTS"):
                    raise GameError("Сейчас нельзя перейти к следующему вопросу")
                ctx = await self._load_ctx(session, room)
                ri = state.get("round_index", 0)
                qi = state.get("question_index", 0)
                event_payload: list[dict[str, Any]] = []
                if state["phase"] == "REVEAL":
                    if 0 <= ri < len(ctx.active_rounds):
                        rnd, questions = ctx.active_rounds[ri]
                    else:
                        raise GameError("Раунд не найден")
                    if qi + 1 < len(questions):
                        await self._enter_preview(session, room, state, ri, qi + 1, rnd, questions, reason="next_question")
                        event_payload = [{"type": "question_started", "question_id": questions[qi + 1].id}]
                    else:
                        state["phase"] = "ROUND_RESULTS"
                        state["deadline_at_ms"] = None
                        state["remaining_ms_at_lock"] = None
                        room.current_question_id = None
                        self._cancel_timer(code)
                        await self._log_event(session, room, state, "round_finished", {"round_id": rnd.id})
                        event_payload = [{"type": "leaderboard_updated"}]
                    _save_state(room, state)
                    await session.commit()
                    await self._publish(code, event_payload)
                else:
                    next_ri = ri + 1
                    if next_ri < len(ctx.active_rounds):
                        rnd, questions = ctx.active_rounds[next_ri]
                        await self._enter_preview(
                            session, room, state, next_ri, 0, rnd, questions, reason="next_round"
                        )
                        _save_state(room, state)
                        await session.commit()
                        await self._publish(code, [{"type": "question_started", "question_id": questions[0].id}])
                    else:
                        await self._finish_game(session, room, state, "completed")
                        _save_state(room, state)
                        await session.commit()
                        await self._publish(code, [{"type": "game_finished"}])

    async def host_pause(self, room_code: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                phase = state["phase"]
                if phase in ("LOBBY", "FINISHED", "CANCELLED", "PAUSED", "ROUND_RESULTS"):
                    raise GameError("Сейчас нельзя поставить игру на паузу")
                remaining = self._remaining_ms(state, now_ms())
                if phase == "QUESTION_PREVIEW":
                    ctx = await self._load_ctx(session, room)
                    remaining = (ctx.current_question.time_limit_sec * 1000) if ctx.current_question else 0
                state["paused_from_phase"] = phase
                state["paused_remaining_ms"] = remaining
                state["phase"] = "PAUSED"
                state["deadline_at_ms"] = None
                state["remaining_ms_at_lock"] = None
                self._cancel_timer(code)
                await self._log_event(session, room, state, "game_paused", {"from_phase": phase})
                _save_state(room, state)
                await session.commit()
            await self._publish(code)

    async def host_resume(self, room_code: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            schedule: tuple[str, int] | None = None
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                if state["phase"] != "PAUSED":
                    raise GameError("Игра не на паузе")
                prev = state.get("paused_from_phase") or "QUESTION_PREVIEW"
                remaining = max(0, int(state.get("paused_remaining_ms") or 0))
                state["paused_from_phase"] = None
                state["paused_remaining_ms"] = 0
                if prev == "ANSWERING":
                    if remaining <= 0:
                        await self._enter_reveal(session, room, state, "resume_timeout")
                    else:
                        state["phase"] = "ANSWERING"
                        state["deadline_at_ms"] = now_ms() + remaining
                        schedule = (state["question_instance_id"], remaining)
                elif prev == "BUZZER_LOCKED":
                    state["phase"] = "BUZZER_LOCKED"
                    state["remaining_ms_at_lock"] = remaining
                    state["deadline_at_ms"] = None
                else:
                    state["phase"] = prev
                await self._log_event(session, room, state, "game_resumed", {"to_phase": state["phase"]})
                _save_state(room, state)
                await session.commit()
            if schedule:
                self._schedule_timeout(code, schedule[0], schedule[1])
            await self._publish(code)

    async def host_finish(self, room_code: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                if room.status != "playing":
                    raise GameError("Игра не запущена")
                state = parse_state(room)
                await self._finish_game(session, room, state, "host_finish")
                _save_state(room, state)
                await session.commit()
            await self._publish(code, [{"type": "game_finished"}])

    # ------------------------------------------------------------------ действия игроков
    async def submit_answer(
        self, room_code: str, player_id: int, instance_id: str, option_index: int
    ) -> None:
        code = room_code.strip().upper()
        auto_revealed = False
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                if room.status != "playing" or state["phase"] != "ANSWERING":
                    raise GameError("Сейчас нельзя отвечать")
                if state.get("question_instance_id") != instance_id:
                    raise GameError("Этот вопрос уже неактуален")
                ctx = await self._load_ctx(session, room)
                q = ctx.current_question
                if q is None:
                    raise GameError("Вопрос не найден")
                if q.question_type not in ("multiple_choice", "speed_choice"):
                    raise GameError("В этом вопросе нельзя выбрать вариант")
                options = q.options_json or []
                if not isinstance(option_index, int) or not 0 <= option_index < len(options):
                    raise GameError("Некорректный вариант ответа")
                player = await session.get(Player, player_id)
                if player is None or player.room_id != room.id:
                    raise GameError("Игрок не найден в комнате")
                if q.target_player_id == player.id and not room.allow_self_answer:
                    raise GameError("На своём вопросе нельзя отвечать")
                now = now_ms()
                deadline = state.get("deadline_at_ms")
                if not deadline or now > deadline:
                    await self._enter_reveal(session, room, state, "answer_after_timeout")
                    _save_state(room, state)
                    await session.commit()
                    auto_revealed = True
                else:
                    if player.id in [a.player_id for a in ctx.answers]:
                        raise GameError("Вы уже ответили на этот вопрос")
                    if room.mode == "team" and player.team_id is not None and player.team_id in [
                        a.team_id for a in ctx.answers if a.team_id is not None
                    ]:
                        raise GameError("Ваша команда уже ответила на этот вопрос")
                    correct = q.correct_option_index == option_index
                    started = int(state.get("question_started_at_ms") or now)
                    reaction_ms = max(0, now - started)
                    points = 0
                    if correct:
                        base = q.points
                        if q.question_type == "speed_choice":
                            duration_ms = max(1, q.time_limit_sec * 1000)
                            remaining = max(0, int(deadline) - now)
                            bonus = round(base * 0.5 * remaining / duration_ms)
                            points = base + bonus
                        else:
                            points = base
                    session.add(
                        Answer(
                            question_id=q.id,
                            player_id=player.id,
                            team_id=player.team_id,
                            selected_option_index=option_index,
                            is_correct=correct,
                            reaction_ms=reaction_ms,
                            points_awarded=points,
                            answered_at=utcnow(),
                        )
                    )
                    await self._award_points(session, room, q, player, points, reason=q.question_type)
                    await self._log_event(
                        session,
                        room,
                        state,
                        "answer_submitted",
                        {"question_id": q.id, "player_id": player.id},
                    )
                    _save_state(room, state)
                    await session.commit()
            if auto_revealed:
                await self._publish(code, [{"type": "question_revealed", "reason": "timeout"}])
                raise GameError("Время на ответ истекло")
            await self._publish(code)

    async def press_buzzer(self, room_code: str, player_id: int, instance_id: str) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                room = await self._get_room(session, code)
                if not room:
                    raise GameError("Комната не найдена")
                state = parse_state(room)
                if room.status != "playing" or state["phase"] != "ANSWERING":
                    raise GameError("Сейчас нельзя нажать BUZZ")
                if state.get("question_instance_id") != instance_id:
                    raise GameError("Этот вопрос уже неактуален")
                ctx = await self._load_ctx(session, room)
                q = ctx.current_question
                if q is None or q.question_type != "buzzer":
                    raise GameError("В этом вопросе нет BUZZ")
                player = await session.get(Player, player_id)
                if player is None or player.room_id != room.id:
                    raise GameError("Игрок не найден в комнате")
                if q.target_player_id == player.id and not room.allow_self_answer:
                    raise GameError("На своём вопросе нельзя отвечать")
                if player.id in (state.get("buzzer_failed_player_ids") or []):
                    raise GameError("Вы уже ошиблись в этом вопросе")
                if player.team_id is not None and player.team_id in (state.get("buzzer_failed_team_ids") or []):
                    raise GameError("Ваша команда уже ошиблась в этом вопросе")
                now = now_ms()
                deadline = state.get("deadline_at_ms")
                if not deadline or now > deadline:
                    raise GameError("Время на вопрос истекло")
                remaining = max(0, int(deadline) - now)
                state["phase"] = "BUZZER_LOCKED"
                state["buzzer_winner_id"] = player.id
                state["buzzer_winner_name"] = player.name
                state["buzzer_winner_at"] = iso_now()
                state["buzzer_winner_ms"] = now
                state["remaining_ms_at_lock"] = remaining
                state["deadline_at_ms"] = None
                room.buzzer_winner_id = player.id
                self._cancel_timer(code)
                started = int(state.get("question_started_at_ms") or now)
                await self._log_event(
                    session,
                    room,
                    state,
                    "buzzer_pressed",
                    {"player_id": player.id, "question_id": q.id, "reaction_ms": now - started},
                )
                _save_state(room, state)
                await session.commit()
            await self._publish(
                code,
                [
                    {
                        "type": "buzzer_locked",
                        "player_id": player.id,
                        "player_name": player.name,
                        "reaction_ms": now - started,
                    }
                ],
            )

    async def set_player_connected(self, room_code: str, player_id: int, connected: bool) -> None:
        code = room_code.strip().upper()
        async with self.lock_for(code):
            async with async_session_factory() as session:
                player = await session.get(Player, player_id)
                if not player:
                    return
                player.is_connected = connected
                await session.commit()
            await self._publish(code)

    # ------------------------------------------------------------------ восстановление
    async def recover_rooms(self) -> int:
        """Переводит активные игры в паузу после перезапуска сервера."""
        recovered = 0
        async with async_session_factory() as session:
            rooms = list(
                (await session.execute(select(Room).where(Room.status == "playing"))).scalars().all()
            )
            for room in rooms:
                state = parse_state(room)
                phase = state.get("phase")
                if phase in ("LOBBY", "FINISHED", "CANCELLED", "PAUSED"):
                    continue
                remaining = self._remaining_ms(state, now_ms())
                state["paused_from_phase"] = phase
                state["paused_remaining_ms"] = remaining
                state["phase"] = "PAUSED"
                state["deadline_at_ms"] = None
                state["remaining_ms_at_lock"] = None
                _save_state(room, state)
                session.add(
                    GameEvent(
                        room_id=room.id,
                        session_id=state.get("session_id"),
                        event_type="server_restart_recovery",
                        payload_json={"from_phase": phase, "remaining_ms": remaining},
                    )
                )
                recovered += 1
            if recovered:
                await session.commit()
                logger.info("Recovered %s rooms into PAUSED", recovered)
        return recovered


# Глобальные экземпляры создаются в main после менеджера, но удобно иметь фабрику.
def create_engine(manager: ConnectionManager) -> GameEngine:
    return GameEngine(manager)
