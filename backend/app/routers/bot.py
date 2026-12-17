"""Внутренний API для Telegram-бота: вопросы анкеты и отправка ответов."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import require_bot_secret
from app.game_engine import parse_state
from app.models import Player, Room, SurveyQuestion, SurveyResponse, TelegramLink
from app.schemas import (
    BotAnswerIn,
    BotSubmissionExisting,
    BotSubmissionOut,
    BotSubmissionRequest,
    SurveyQuestionBotOut,
)
from app.utils import generate_token, utcnow

router = APIRouter(prefix="/api/bot", tags=["bot"], dependencies=[Depends(require_bot_secret)])


@router.get("/survey-questions", response_model=list[SurveyQuestionBotOut])
async def get_survey_questions(session: AsyncSession = Depends(get_db)) -> list[SurveyQuestionBotOut]:
    questions = list(
        (
            await session.execute(
                select(SurveyQuestion)
                .where(SurveyQuestion.is_active.is_(True))
                .order_by(SurveyQuestion.id)
            )
        )
        .scalars()
        .all()
    )
    return [
        SurveyQuestionBotOut(
            id=q.id,
            slug=q.slug,
            prompt_for_bot=q.prompt_for_bot,
            quiz_template=q.quiz_template,
            category=q.category,
        )
        for q in questions
    ]


async def _get_room(session: AsyncSession, code: str) -> Room:
    room = (
        await session.execute(select(Room).where(Room.code == code.strip().upper()))
    ).scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Комната не найдена")
    return room


@router.get("/rooms/{code}")
async def get_bot_room(code: str, session: AsyncSession = Depends(get_db)) -> dict:
    room = await _get_room(session, code)
    return {
        "code": room.code,
        "title": room.title,
        "mode": room.mode,
        "status": room.status,
        "phase": parse_state(room)["phase"],
        "allow_self_answer": room.allow_self_answer,
    }


@router.get("/submissions/{code}/{telegram_user_id}", response_model=BotSubmissionExisting)
async def get_submission(
    code: str, telegram_user_id: int, session: AsyncSession = Depends(get_db)
) -> BotSubmissionExisting:
    room = await _get_room(session, code)
    rows = list(
        (
            await session.execute(
                select(SurveyResponse)
                .where(
                    SurveyResponse.room_id == room.id,
                    SurveyResponse.telegram_user_id == telegram_user_id,
                )
                .order_by(SurveyResponse.id)
            )
        )
        .scalars()
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Анкета не найдена")
    return BotSubmissionExisting(
        room_code=room.code,
        telegram_user_id=telegram_user_id,
        display_name=rows[0].display_name,
        answers=[
            BotAnswerIn(survey_question_id=row.survey_question_id, answer_text=row.answer_text)
            for row in rows
        ],
    )


@router.post("/submissions", response_model=BotSubmissionOut)
async def submit_survey(payload: BotSubmissionRequest, session: AsyncSession = Depends(get_db)) -> BotSubmissionOut:
    room = await _get_room(session, payload.room_code)
    if room.status != "lobby":
        raise HTTPException(status_code=409, detail="Игра уже началась — анкета больше не принимается")

    display_name = " ".join(payload.display_name.split())[:80]
    if not display_name:
        raise HTTPException(status_code=422, detail="Пустое игровое имя")

    active_ids = set(
        (
            await session.execute(
                select(SurveyQuestion.id).where(SurveyQuestion.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )
    # Оставляем последний ответ на каждый вопрос, игнорируя неактивные/неизвестные вопросы.
    last_by_question: dict[int, str] = {}
    for answer in payload.answers:
        qid = answer.survey_question_id
        if qid not in active_ids:
            continue
        text = " ".join(answer.answer_text.split())[:500]
        if text:
            last_by_question[qid] = text

    await session.execute(
        delete(SurveyResponse).where(
            SurveyResponse.room_id == room.id,
            SurveyResponse.telegram_user_id == payload.telegram_user_id,
        )
    )
    for qid, text in last_by_question.items():
        session.add(
            SurveyResponse(
                room_id=room.id,
                telegram_user_id=payload.telegram_user_id,
                display_name=display_name,
                survey_question_id=qid,
                answer_text=text,
            )
        )

    # Переиспользуем неиспользованную ссылку, иначе создаём новую.
    link = (
        await session.execute(
            select(TelegramLink)
            .where(
                TelegramLink.room_id == room.id,
                TelegramLink.telegram_user_id == payload.telegram_user_id,
                TelegramLink.used_at.is_(None),
            )
            .order_by(TelegramLink.id.desc())
        )
    ).scalars().first()
    if link is None:
        link = TelegramLink(
            token=generate_token(24),
            room_id=room.id,
            telegram_user_id=payload.telegram_user_id,
            display_name=display_name,
        )
        session.add(link)
    else:
        link.display_name = display_name

    # Если игрок с этим Telegram уже есть в комнате — ссылка всё равно позволит войти,
    # но обычно браузерный профиль привязывается отдельно через POST /api/rooms/{code}/bind.
    await session.commit()
    base = settings.frontend_base_url.rstrip("/")
    play_url = f"{base}/play/{room.code}?bind={link.token}"
    return BotSubmissionOut(
        status="saved",
        responses_count=len(last_by_question),
        bind_token=link.token,
        play_url=play_url,
        suggested_name=display_name,
    )


@router.delete("/submissions/{code}/{telegram_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_submission(
    code: str, telegram_user_id: int, session: AsyncSession = Depends(get_db)
) -> Response:
    room = await _get_room(session, code)
    await session.execute(
        delete(SurveyResponse).where(
            SurveyResponse.room_id == room.id,
            SurveyResponse.telegram_user_id == telegram_user_id,
        )
    )
    await session.execute(
        delete(TelegramLink).where(
            TelegramLink.room_id == room.id,
            TelegramLink.telegram_user_id == telegram_user_id,
        )
    )
    player = (
        await session.execute(
            select(Player).where(
                Player.room_id == room.id,
                Player.telegram_user_id == telegram_user_id,
            )
        )
    ).scalar_one_or_none()
    if player:
        player.telegram_user_id = None
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
