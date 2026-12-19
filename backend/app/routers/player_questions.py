"""Личные предложения вопросов в комнату и сборка раунда ведущим."""
from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Player, PlayerQuestion, PlayerSession, Question, Room, Round
from app.routers.rooms import _get_room_or_404, serialize_room
from app.runtime import engine
from app.schemas import PlayerQuestionCreate, PlayerQuestionOut, PlayerQuestionRound, RoundBuilt

router = APIRouter(prefix="/api/rooms", tags=["player questions"])


async def _player(session: AsyncSession, room: Room, token: str) -> Player:
    player = (await session.execute(
        select(Player).join(PlayerSession).where(
            Player.room_id == room.id, PlayerSession.token == token,
            PlayerSession.revoked_at.is_(None)
        )
    )).scalar_one_or_none()
    if not player:
        raise HTTPException(403, "Войдите в игру")
    return player


def _host(room: Room, token: str) -> None:
    if not token or not hmac.compare_digest(token.encode(), room.host_token.encode()):
        raise HTTPException(403, "Требуется доступ ведущего")


def _out(item: PlayerQuestion, player: Player) -> PlayerQuestionOut:
    return PlayerQuestionOut(id=item.id, player_name=player.name, text=item.text,
                             correct_answer_text=item.correct_answer_text,
                             included=item.game_question_id is not None)


@router.get("/{code}/player-questions/mine", response_model=list[PlayerQuestionOut])
async def my_questions(code: str, x_player_token: str = Header(default=""),
                       session: AsyncSession = Depends(get_db)):
    room = await _get_room_or_404(session, code)
    player = await _player(session, room, x_player_token)
    rows = (await session.execute(select(PlayerQuestion).where(
        PlayerQuestion.room_id == room.id, PlayerQuestion.player_id == player.id
    ).order_by(PlayerQuestion.id))).scalars().all()
    return [_out(item, player) for item in rows]


@router.post("/{code}/player-questions", status_code=201, response_model=PlayerQuestionOut)
async def propose_question(code: str, payload: PlayerQuestionCreate, x_player_token: str = Header(default=""),
                           session: AsyncSession = Depends(get_db)):
    async with engine.lock_for(code.strip().upper()):
        room = await _get_room_or_404(session, code)
        player = await _player(session, room, x_player_token)
        if room.status != "lobby":
            raise HTTPException(409, "Игра началась, приём вопросов закрыт")
        previous = (await session.execute(select(PlayerQuestion).where(
            PlayerQuestion.room_id == room.id, PlayerQuestion.player_id == player.id
        ))).scalars().all()
        if any(item.text.casefold() == payload.text.casefold() for item in previous):
            raise HTTPException(409, "Вы уже отправили такой вопрос")
        if len(previous) >= 10:
            raise HTTPException(409, "Можно предложить не более 10 вопросов")
        item = PlayerQuestion(room_id=room.id, player_id=player.id, **payload.model_dump())
        session.add(item)
        await session.commit()
        return _out(item, player)


@router.get("/{code}/player-questions", response_model=list[PlayerQuestionOut])
async def list_questions(code: str, x_host_token: str = Header(default=""),
                         session: AsyncSession = Depends(get_db)):
    room = await _get_room_or_404(session, code)
    _host(room, x_host_token)
    rows = (await session.execute(select(PlayerQuestion, Player).join(Player).where(
        PlayerQuestion.room_id == room.id
    ).order_by(PlayerQuestion.id))).all()
    return [_out(item, player) for item, player in rows]


@router.post("/{code}/player-questions/build", status_code=201, response_model=RoundBuilt)
async def build_player_round(code: str, payload: PlayerQuestionRound, x_host_token: str = Header(default=""),
                             session: AsyncSession = Depends(get_db)):
    async with engine.lock_for(code.strip().upper()):
        room = await _get_room_or_404(session, code)
        _host(room, x_host_token)
        if room.status != "lobby":
            raise HTTPException(409, "Игра началась")
        ids = list(dict.fromkeys(payload.question_ids))
        rows = (await session.execute(select(PlayerQuestion, Player).join(Player).where(
            PlayerQuestion.room_id == room.id, PlayerQuestion.id.in_(ids)
        ))).all()
        by_id = {item.id: (item, player) for item, player in rows}
        if len(by_id) != len(ids) or any(item.game_question_id is not None for item, _ in rows):
            raise HTTPException(409, "Выберите новые вопросы этой комнаты")
        last_index = (await session.execute(select(func.max(Round.order_index)).where(
            Round.room_id == room.id
        ))).scalar_one()
        rnd = Round(room_id=room.id, title="Вопросы от игроков", category="player_questions",
                    order_index=0 if last_index is None else last_index + 1)
        session.add(rnd)
        await session.flush()
        for index, item_id in enumerate(ids):
            item, player = by_id[item_id]
            question = Question(round_id=rnd.id, order_index=index, question_type="buzzer",
                                text=item.text, correct_answer_text=item.correct_answer_text,
                                target_player_id=player.id, time_limit_sec=30, points=1500)
            session.add(question)
            await session.flush()
            item.game_question_id = question.id
        await session.commit()
        result = RoundBuilt(round_id=rnd.id, title=rnd.title, questions_count=len(ids),
                            room=await serialize_room(session, room))
        await engine.publish_room(room.code)
        return result
