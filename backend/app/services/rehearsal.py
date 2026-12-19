"""Автономный пробный раунд без записей в истории банка вопросов."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Player, Question, Room, Round

if TYPE_CHECKING:
    from app.game_engine import GameEngine, RoomContext

logger = logging.getLogger(__name__)
BOT_DELAY = 1.25


async def prepare_rehearsal(session: AsyncSession, room: Room) -> None:
    room.title = "Репетиция"
    room.mode = "solo"
    await session.flush()
    players = [Player(room_id=room.id, name=f"Бот · {name}", is_connected=True)
               for name in ("Ася", "Лев", "Мира")]
    rnd = Round(room_id=room.id, title="Пробный раунд", category="general", order_index=0)
    session.add_all([rnd, *players])
    await session.flush()
    room.state_json = json.dumps({"bot_ids": [player.id for player in players]})
    for index, (kind, text, options, answer) in enumerate([
        ("multiple_choice", "Сколько струн у классической гитары?", ["4", "5", "6", "7"], "6"),
        ("speed_choice", "Какой месяц короче остальных?", ["Январь", "Февраль", "Март", "Май"], "Февраль"),
        ("buzzer", "Как называется самая большая планета Солнечной системы?", None, "Юпитер"),
        ("multiple_choice", "Какой город стоит на Неве?", ["Омск", "Казань", "Санкт-Петербург", "Тула"], "Санкт-Петербург"),
    ]):
        session.add(Question(
            round_id=rnd.id, order_index=index, question_type=kind, text=text,
            options_json=options, correct_answer_text=answer,
            correct_option_index=options.index(answer) if options else None,
            is_wager=index == 3, time_limit_sec=15,
        ))


class Rehearsal:
    def __init__(self) -> None:
        self.tasks: dict[str, asyncio.Task] = {}

    def update(self, engine: GameEngine, ctx: RoomContext) -> None:
        state, q, code = ctx.state, ctx.current_question, ctx.room.code
        bots = state.get("bot_ids")
        if not bots:
            return
        phase = state["phase"]
        active = q and (phase == "ANSWERING" or (phase == "QUESTION_PREVIEW" and q.is_wager))
        task = self.tasks.get(code)
        if not active:
            if task and task is not asyncio.current_task():
                task.cancel()
            self.tasks.pop(code, None)
            return
        if task and not task.done():
            return
        excluded = {a.player_id for a in ctx.answers} | set(state["buzzer_failed_player_ids"])
        if phase == "QUESTION_PREVIEW":
            excluded.update(int(pid) for pid in state["wagers"])
        waiting = [p for p in ctx.players if p.id in bots and p.id not in excluded]
        if waiting:
            self.tasks[code] = asyncio.create_task(self._play(engine, ctx, waiting))

    async def _play(self, engine: GameEngine, ctx: RoomContext, waiting: list[Player]) -> None:
        from app.game_engine import GameError

        q, state, code = ctx.current_question, ctx.state, ctx.room.code
        instance = state["question_instance_id"]
        try:
            for player in waiting:
                await asyncio.sleep(BOT_DELAY)
                if state["phase"] == "QUESTION_PREVIEW":
                    await engine.submit_wager(code, player.id, instance, player.score // 2)
                elif q.question_type == "buzzer":
                    await engine.press_buzzer(code, player.id, instance)
                    break
                else:
                    offset = (state["bot_ids"].index(player.id) + q.order_index) % 3
                    choice = (q.correct_option_index + (offset == 1)) % len(q.options_json)
                    await engine.submit_answer(code, player.id, instance, choice)
        except GameError:
            # Ведущий мог переключить вопрос во время ожидания.
            pass
        except Exception:
            logger.exception("Ошибка репетиции в комнате %s", code)
        finally:
            if self.tasks.get(code) is asyncio.current_task():
                self.tasks.pop(code, None)
