"""REST API комнат, игроков, команд, раундов и личного раунда."""
from __future__ import annotations

import hashlib
import hmac
import time
from collections import defaultdict

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.config import settings
from app.deps import require_admin
from app.game_engine import parse_state, visible_score
from app.models import (
    Player,
    PlayerSession,
    Question,
    QuestionBank,
    Round,
    Room,
    SurveyQuestion,
    SurveyResponse,
    Team,
    TelegramLink,
)
from app.runtime import engine
from app.schemas import (
    BindInfoOut,
    BuildRoundRequest,
    GeneratePersonalRequest,
    PlayerBindRequest,
    PlayerJoin,
    PlayerJoined,
    PlayerOut,
    RemotePairing,
    RoomCreate,
    RoomCreated,
    RoomOut,
    RoundBuilt,
    SurveyAnswerOut,
    SurveyPublicOut,
    SurveyPublicQuestionOut,
    SurveySubmissionOut,
    SurveySubmissionRequest,
)
from app.services.question_generator import generate_personal_questions_with_ai
from app.services.rehearsal import prepare_rehearsal
from app.utils import generate_room_code, generate_token, utcnow

router = APIRouter(prefix="/api/rooms", tags=["rooms"])

TEAM_COLORS = ["#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6", "#EC4899", "#06B6D4", "#84CC16"]
CATEGORY_TITLES = {
    "movies": "Фильмы",
    "cartoons": "Мультфильмы",
    "series": "Сериалы",
    "music": "Музыка",
    "games": "Игры",
    "general": "Общие знания",
    "personal": "Личный раунд",
    "custom": "Свой раунд",
}
DEFAULT_TIME = {"multiple_choice": 20, "speed_choice": 15, "buzzer": 30}
DEFAULT_POINTS = {"multiple_choice": 1000, "speed_choice": 1000, "buzzer": 1500}


async def serialize_room(session: AsyncSession, room: Room) -> RoomOut:
    state = parse_state(room)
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
    team_by_id = {t.id: t for t in teams}
    rounds = list(
        (await session.execute(select(Round).where(Round.room_id == room.id).order_by(Round.order_index, Round.id)))
        .scalars()
        .all()
    )
    counts_rows = (
        await session.execute(
            select(Question.round_id, func.count(Question.id))
            .join(Round, Question.round_id == Round.id)
            .where(Round.room_id == room.id)
            .group_by(Question.round_id)
        )
    ).all()
    counts = {rid: cnt for rid, cnt in counts_rows}

    total_survey_questions = (
        await session.execute(
            select(func.count(SurveyQuestion.id)).where(SurveyQuestion.is_active.is_(True))
        )
    ).scalar_one()
    survey_rows = (
        await session.execute(
            select(
                SurveyResponse.telegram_user_id,
                func.max(SurveyResponse.display_name),
                func.count(SurveyResponse.id),
            )
            .where(SurveyResponse.room_id == room.id)
            .group_by(SurveyResponse.telegram_user_id)
        )
    ).all()
    linked_by_tg = {p.telegram_user_id: p.id for p in players if p.telegram_user_id is not None}
    # Для веб-анкет (отрицательный синтетический id) связываем статус с игроком по имени.
    linked_by_name = {p.name.casefold(): p.id for p in players}

    return RoomOut(
        code=room.code,
        title=room.title,
        mode=room.mode,
        allow_self_answer=room.allow_self_answer,
        status=room.status,
        phase=state["phase"],
        players=[
            PlayerOut(
                id=p.id,
                name=p.name,
                team_id=p.team_id,
                team_name=team_by_id[p.team_id].name if p.team_id in team_by_id else None,
                score=visible_score(state, p),
                is_connected=p.is_connected,
                telegram_linked=p.telegram_user_id is not None,
            )
            for p in players
        ],
        teams=[{"id": t.id, "name": t.name, "color": t.color, "score": visible_score(state, t)} for t in teams],
        rounds=[
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "order_index": r.order_index,
                "questions_count": int(counts.get(r.id, 0)),
            }
            for r in rounds
        ],
        survey_status=[
            {
                "display_name": name,
                "answered_count": int(cnt),
                "total_questions": int(total_survey_questions),
                "linked_player_id": (
                    linked_by_tg.get(tg_id)
                    if tg_id >= 0
                    else linked_by_name.get(str(name or "").casefold())
                ),
            }
            for tg_id, name, cnt in survey_rows
        ],
        created_at=room.created_at,
    )


async def _get_room_or_404(session: AsyncSession, code: str) -> Room:
    room = (
        await session.execute(select(Room).where(Room.code == code.strip().upper()))
    ).scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Комната не найдена")
    return room


@router.post("", response_model=RoomCreated, status_code=status.HTTP_201_CREATED)
async def create_room(payload: RoomCreate, session: AsyncSession = Depends(get_db)) -> RoomCreated:
    code = ""
    for _ in range(20):
        candidate = generate_room_code(5)
        exists = (await session.execute(select(Room.id).where(Room.code == candidate))).scalar_one_or_none()
        if not exists:
            code = candidate
            break
    if not code:
        raise HTTPException(status_code=500, detail="Не удалось сгенерировать код комнаты")
    room = Room(
        code=code,
        title=payload.title.strip() or "PartyQuiz",
        mode=payload.mode,
        allow_self_answer=payload.allow_self_answer,
        status="lobby",
        host_token=generate_token(24),
        version=1,
    )
    session.add(room)
    if payload.rehearsal:
        await prepare_rehearsal(session, room)
    await session.commit()
    await session.refresh(room)
    return RoomCreated(room=await serialize_room(session, room), host_token=room.host_token)


# Одноразовые коды привязаны к комнате и сбрасываются при перезапуске.
_tickets: dict[str, tuple[str, float]] = {}


@router.post("/{code}/host-access", dependencies=[Depends(require_admin)])
async def recover_host_access(code: str, session: AsyncSession = Depends(get_db)) -> dict:
    if not settings.admin_token:
        raise HTTPException(403, "Восстановление доступно только с настроенным токеном администратора")
    room = await _get_room_or_404(session, code)
    return {"host_token": room.host_token}


@router.post("/{code}/remote")
async def issue_remote(code: str, x_host_token: str = Header(default=""),
                       session: AsyncSession = Depends(get_db)) -> dict:
    room = await _get_room_or_404(session, code)
    if not hmac.compare_digest(x_host_token.encode(), room.host_token.encode()):
        raise HTTPException(403, "Требуется доступ ведущего")
    now = time.monotonic()
    for key, (_, deadline) in list(_tickets.items()):
        if deadline <= now:
            del _tickets[key]
    ticket = generate_token(24)
    _tickets[room.code] = (ticket, now + 120)
    return {"ticket": ticket}


@router.post("/{code}/remote/claim")
async def claim_remote(code: str, payload: RemotePairing, session: AsyncSession = Depends(get_db)) -> dict:
    room = await _get_room_or_404(session, code)
    ticket, deadline = _tickets.get(room.code, ("", 0))
    if time.monotonic() >= deadline or not hmac.compare_digest(ticket, payload.ticket):
        raise HTTPException(403, "QR-код недействителен. Создайте новый на пульте.")
    del _tickets[room.code]
    return {"host_token": room.host_token}


@router.get("/{code}", response_model=RoomOut)
async def get_room(code: str, session: AsyncSession = Depends(get_db)) -> RoomOut:
    room = await _get_room_or_404(session, code)
    return await serialize_room(session, room)


def _web_survey_user_id(client_id: str) -> int:
    """Стабильный отрицательный id для веб-анкеты (не пересекается с Telegram id)."""
    digest = hashlib.sha256(client_id.strip().encode("utf-8")).hexdigest()[:15]
    return -(int(digest, 16) + 1)


@router.get("/{code}/survey", response_model=SurveyPublicOut)
async def get_web_survey(
    code: str,
    client_id: str | None = Query(default=None, max_length=128),
    session: AsyncSession = Depends(get_db),
) -> SurveyPublicOut:
    room = await _get_room_or_404(session, code)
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
    existing_name: str | None = None
    existing_answers: list[SurveyAnswerOut] = []
    if client_id and client_id.strip():
        web_uid = _web_survey_user_id(client_id)
        rows = list(
            (
                await session.execute(
                    select(SurveyResponse)
                    .where(
                        SurveyResponse.room_id == room.id,
                        SurveyResponse.telegram_user_id == web_uid,
                    )
                    .order_by(SurveyResponse.survey_question_id)
                )
            )
            .scalars()
            .all()
        )
        if rows:
            existing_name = rows[0].display_name
            existing_answers = [
                SurveyAnswerOut(survey_question_id=row.survey_question_id, answer_text=row.answer_text)
                for row in rows
            ]
    return SurveyPublicOut(
        room_code=room.code,
        room_title=room.title,
        status=room.status,
        phase=parse_state(room)["phase"],
        questions=[
            SurveyPublicQuestionOut(
                id=q.id,
                slug=q.slug,
                prompt_for_bot=q.prompt_for_bot,
                category=q.category,
            )
            for q in questions
        ],
        existing_display_name=existing_name,
        existing_answers=existing_answers,
    )


@router.post("/{code}/survey", response_model=SurveySubmissionOut)
async def submit_web_survey(
    code: str,
    payload: SurveySubmissionRequest,
    session: AsyncSession = Depends(get_db),
) -> SurveySubmissionOut:
    room = await _get_room_or_404(session, code)
    if room.status != "lobby":
        raise HTTPException(status_code=409, detail="Игра уже началась — анкета больше не принимается")

    display_name = " ".join(payload.display_name.split())[:80]
    if not display_name:
        raise HTTPException(status_code=422, detail="Пустое игровое имя")

    active_ids = set(
        (
            await session.execute(select(SurveyQuestion.id).where(SurveyQuestion.is_active.is_(True)))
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
        text_value = " ".join(answer.answer_text.split())[:500]
        if text_value:
            last_by_question[qid] = text_value
    if not last_by_question:
        raise HTTPException(status_code=422, detail="Ответьте хотя бы на один вопрос анкеты")

    web_uid = _web_survey_user_id(payload.client_id)
    # Повторная отправка с тем же client_id заменяет прежние ответы (защита от дублей).
    await session.execute(
        delete(SurveyResponse).where(
            SurveyResponse.room_id == room.id,
            SurveyResponse.telegram_user_id == web_uid,
        )
    )
    for qid, text_value in last_by_question.items():
        session.add(
            SurveyResponse(
                room_id=room.id,
                telegram_user_id=web_uid,
                display_name=display_name,
                survey_question_id=qid,
                answer_text=text_value,
            )
        )
    await session.commit()
    return SurveySubmissionOut(
        status="saved",
        room_code=room.code,
        display_name=display_name,
        responses_count=len(last_by_question),
    )


@router.get("/{code}/bind/{token}", response_model=BindInfoOut)
async def get_bind_info(code: str, token: str, session: AsyncSession = Depends(get_db)) -> BindInfoOut:
    room = await _get_room_or_404(session, code)
    link = (
        await session.execute(
            select(TelegramLink).where(TelegramLink.token == token, TelegramLink.room_id == room.id)
        )
    ).scalar_one_or_none()
    if not link or link.used_at is not None:
        return BindInfoOut(valid=False, room_code=room.code, room_title=room.title)
    return BindInfoOut(valid=True, display_name=link.display_name, room_code=room.code, room_title=room.title)


@router.post("/{code}/players", response_model=PlayerJoined, status_code=status.HTTP_201_CREATED)
async def join_room(code: str, payload: PlayerJoin, session: AsyncSession = Depends(get_db)) -> PlayerJoined:
    room = await _get_room_or_404(session, code)
    if room.status != "lobby":
        raise HTTPException(status_code=409, detail="Игра уже началась, вход в лобби закрыт")

    duplicate = (
        await session.execute(
            select(Player.id).where(Player.room_id == room.id, func.casefold(Player.name) == payload.name.casefold())
        )
    ).scalar_one_or_none()
    if duplicate:
        raise HTTPException(status_code=409, detail="Это имя уже занято в комнате — выберите другое")

    team: Team | None = None
    if room.mode == "team":
        team_name = (payload.team_name or "").strip() or "Без команды"
        team = (
            await session.execute(
                select(Team).where(Team.room_id == room.id, func.casefold(Team.name) == team_name.casefold())
            )
        ).scalar_one_or_none()
        if team is None:
            teams_count = (
                await session.execute(select(func.count(Team.id)).where(Team.room_id == room.id))
            ).scalar_one()
            team = Team(
                room_id=room.id,
                name=team_name[:60],
                color=TEAM_COLORS[int(teams_count) % len(TEAM_COLORS)],
                score=0,
            )
            session.add(team)
            await session.flush()

    telegram_user_id: int | None = None
    link: TelegramLink | None = None
    if payload.bind_token:
        link = (
            await session.execute(
                select(TelegramLink).where(
                    TelegramLink.token == payload.bind_token,
                    TelegramLink.room_id == room.id,
                    TelegramLink.used_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if not link:
            raise HTTPException(status_code=400, detail="Ссылка привязки недействительна или уже использована")
        existing_link = (
            await session.execute(
                select(Player.id).where(Player.room_id == room.id, Player.telegram_user_id == link.telegram_user_id)
            )
        ).scalar_one_or_none()
        if existing_link:
            raise HTTPException(status_code=409, detail="Этот Telegram уже привязан к игроку в комнате")
        telegram_user_id = link.telegram_user_id

    player = Player(
        room_id=room.id,
        team_id=team.id if team else None,
        name=payload.name,
        telegram_user_id=telegram_user_id,
    )
    session.add(player)
    await session.flush()
    token = generate_token(24)
    session.add(PlayerSession(player_id=player.id, token=token, last_seen_at=utcnow()))
    if link:
        link.used_at = utcnow()
    await session.commit()
    await engine.publish_room(room.code)
    return PlayerJoined(
        player_id=player.id,
        player_token=token,
        room_code=room.code,
        name=player.name,
        team_id=player.team_id,
        team_name=team.name if team else None,
        telegram_linked=telegram_user_id is not None,
    )


@router.post("/{code}/bind", response_model=PlayerOut)
async def bind_existing_player(
    code: str, payload: PlayerBindRequest, session: AsyncSession = Depends(get_db)
) -> PlayerOut:
    room = await _get_room_or_404(session, code)
    session_row = (
        await session.execute(
            select(PlayerSession)
            .join(Player, PlayerSession.player_id == Player.id)
            .where(
                PlayerSession.token == payload.player_token,
                PlayerSession.revoked_at.is_(None),
                Player.room_id == room.id,
            )
        )
    ).scalar_one_or_none()
    if not session_row:
        raise HTTPException(status_code=401, detail="Сессия игрока недействительна")
    player = await session.get(Player, session_row.player_id)
    if player is None:
        raise HTTPException(status_code=401, detail="Игрок не найден")
    link = (
        await session.execute(
            select(TelegramLink).where(
                TelegramLink.token == payload.bind_token,
                TelegramLink.room_id == room.id,
                TelegramLink.used_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=400, detail="Ссылка привязки недействительна или уже использована")
    another = (
        await session.execute(
            select(Player.id).where(
                Player.room_id == room.id,
                Player.telegram_user_id == link.telegram_user_id,
                Player.id != player.id,
            )
        )
    ).scalar_one_or_none()
    if another:
        raise HTTPException(status_code=409, detail="Этот Telegram уже привязан к другому игроку")
    player.telegram_user_id = link.telegram_user_id
    link.used_at = utcnow()
    await session.commit()
    team = await session.get(Team, player.team_id) if player.team_id else None
    await engine.publish_room(room.code)
    return PlayerOut(
        id=player.id,
        name=player.name,
        team_id=player.team_id,
        team_name=team.name if team else None,
        score=visible_score(parse_state(room), player),
        is_connected=player.is_connected,
        telegram_linked=True,
    )


def _question_from_bank(bank: QuestionBank, round_id: int, order_index: int) -> Question:
    qtype = bank.question_type
    return Question(
        round_id=round_id,
        source_bank_id=bank.id,
        question_type=qtype,
        text=bank.text,
        media_type=bank.media_type,
        media_url=bank.media_url,
        options_json=bank.options_json,
        correct_option_index=bank.correct_option_index,
        correct_answer_text=bank.correct_answer_text or "",
        time_limit_sec=DEFAULT_TIME.get(qtype, 20),
        points=DEFAULT_POINTS.get(qtype, 1000),
        is_wager=bool(bank.is_wager) and qtype in ("multiple_choice", "speed_choice"),
        order_index=order_index,
    )


@router.post("/{code}/rounds/build", response_model=RoundBuilt, status_code=status.HTTP_201_CREATED)
async def build_round(
    code: str, payload: BuildRoundRequest, session: AsyncSession = Depends(get_db)
) -> RoundBuilt:
    room = await _get_room_or_404(session, code)
    if room.status != "lobby":
        raise HTTPException(status_code=409, detail="Раунды можно собирать только в лобби")

    existing_rounds = list(
        (await session.execute(select(Round).where(Round.room_id == room.id))).scalars().all()
    )
    next_order = max((r.order_index for r in existing_rounds), default=-1) + 1

    bank_questions: list[QuestionBank] = []
    if payload.question_bank_ids:
        ids = list(dict.fromkeys(payload.question_bank_ids))
        rows = (
            await session.execute(select(QuestionBank).where(QuestionBank.id.in_(ids)))
        ).scalars().all()
        by_id = {row.id: row for row in rows}
        bank_questions = [by_id[qid] for qid in ids if qid in by_id]
        if not bank_questions:
            raise HTTPException(status_code=400, detail="Выбранные вопросы не найдены")
    else:
        if not payload.category and not payload.difficulty and not payload.question_type:
            raise HTTPException(status_code=400, detail="Укажите вопросы вручную или фильтры для случайного подбора")
        stmt = select(QuestionBank)
        if payload.category:
            stmt = stmt.where(QuestionBank.category == payload.category)
        if payload.difficulty:
            stmt = stmt.where(QuestionBank.difficulty == payload.difficulty)
        if payload.question_type:
            stmt = stmt.where(QuestionBank.question_type == payload.question_type)
        used_rows = (
            await session.execute(
                select(Question.source_bank_id)
                .join(Round, Question.round_id == Round.id)
                .where(Round.room_id == room.id, Question.source_bank_id.is_not(None))
            )
        ).scalars().all()
        used_ids = {qid for qid in used_rows if qid is not None}
        if used_ids:
            stmt = stmt.where(QuestionBank.id.not_in(used_ids))
        if payload.exclude_played:
            stmt = stmt.where(QuestionBank.times_played == 0)
        stmt = stmt.order_by(func.random()).limit(payload.count)
        bank_questions = list((await session.execute(stmt)).scalars().all())
        if not bank_questions:
            raise HTTPException(status_code=400, detail="Нет подходящих вопросов по выбранным фильтрам")

    category = payload.category or bank_questions[0].category or "custom"
    title = payload.title or f"{CATEGORY_TITLES.get(category, category)}"
    if any(r.title == title for r in existing_rounds):
        title = f"{title} {next_order + 1}"
    round_obj = Round(room_id=room.id, title=title[:120], category=category, order_index=next_order)
    session.add(round_obj)
    await session.flush()
    for idx, bank_q in enumerate(bank_questions):
        session.add(_question_from_bank(bank_q, round_obj.id, idx))
    await session.commit()
    await engine.publish_room(room.code)
    return RoundBuilt(
        round_id=round_obj.id,
        title=round_obj.title,
        questions_count=len(bank_questions),
        room=await serialize_room(session, room),
    )


@router.post("/{code}/rounds/generate-personal", response_model=RoundBuilt, status_code=status.HTTP_201_CREATED)
async def generate_personal_round(
    code: str, payload: GeneratePersonalRequest, session: AsyncSession = Depends(get_db)
) -> RoundBuilt:
    room = await _get_room_or_404(session, code)
    if room.status != "lobby":
        raise HTTPException(status_code=409, detail="Личный раунд можно собрать только в лобби")

    survey_questions = list(
        (
            await session.execute(
                select(SurveyQuestion).where(SurveyQuestion.is_active.is_(True)).order_by(SurveyQuestion.id)
            )
        )
        .scalars()
        .all()
    )
    responses = list(
        (
            await session.execute(
                select(SurveyResponse)
                .where(SurveyResponse.room_id == room.id)
                .order_by(SurveyResponse.id)
            )
        )
        .scalars()
        .all()
    )
    if not responses:
        raise HTTPException(status_code=400, detail="В комнате пока нет заполненных анкет")

    grouped: dict[int, list[dict]] = defaultdict(list)
    for response in responses:
        grouped[response.survey_question_id].append(
            {
                "display_name": response.display_name,
                "answer_text": response.answer_text,
                "telegram_user_id": response.telegram_user_id,
            }
        )
    q_dicts = [
        {"id": q.id, "quiz_template": q.quiz_template, "category": q.category} for q in survey_questions
    ]
    drafts = await generate_personal_questions_with_ai(
        q_dicts, grouped, max_questions=payload.max_questions, seed=room.id * 7919
    )
    if not drafts:
        raise HTTPException(status_code=400, detail="Не удалось собрать личные вопросы из анкет")

    players = list(
        (await session.execute(select(Player).where(Player.room_id == room.id))).scalars().all()
    )
    player_by_tg = {p.telegram_user_id: p.id for p in players if p.telegram_user_id is not None}
    # Веб-анкеты не привязаны к Telegram, поэтому ищем игрока по имени в комнате.
    player_by_name = {p.name.casefold(): p.id for p in players}
    existing_rounds = list(
        (await session.execute(select(Round).where(Round.room_id == room.id))).scalars().all()
    )
    next_order = max((r.order_index for r in existing_rounds), default=-1) + 1
    round_obj = Round(
        room_id=room.id,
        title=(payload.title or "Личный раунд")[:120],
        category="personal",
        order_index=next_order,
    )
    session.add(round_obj)
    await session.flush()
    for idx, draft in enumerate(drafts):
        target_name = str(draft.get("target_display_name") or "")
        target_pid = player_by_tg.get(draft.get("target_telegram_user_id"))
        if target_pid is None:
            target_pid = player_by_name.get(target_name.casefold())
        session.add(
            Question(
                round_id=round_obj.id,
                source_bank_id=None,
                question_type="multiple_choice",
                text=draft["text"],
                media_type="none",
                media_url=None,
                options_json=draft["options"],
                correct_option_index=draft["correct_option_index"],
                correct_answer_text=draft["correct_answer_text"],
                time_limit_sec=20,
                points=1200,
                target_display_name=draft["target_display_name"],
                target_player_id=target_pid,
                order_index=idx,
            )
        )
    await session.commit()
    await engine.publish_room(room.code)
    return RoundBuilt(
        round_id=round_obj.id,
        title=round_obj.title,
        questions_count=len(drafts),
        room=await serialize_room(session, room),
    )
