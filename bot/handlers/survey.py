"""FSM-опросник Telegram-бота: имя, вопросы, пропуск, /edit и привязка к комнате."""
from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardRemove,
)

from api_client import BackendClient, BackendError
from config import BotConfig, get_config
from questions_bank import DEFAULT_KEEP_LABEL, DEFAULT_SKIP_LABEL, clean_answer, format_question, parse_room_payload

router = Router(name="survey")

config: BotConfig = get_config()
api = BackendClient(config.backend_base_url, config.bot_api_secret)


class SurveyFlow(StatesGroup):
    waiting_room = State()
    waiting_name = State()
    answering = State()


def _skip_keyboard(editing: bool) -> InlineKeyboardMarkup:
    buttons = []
    if editing:
        buttons.append(InlineKeyboardButton(text=f"✅ {DEFAULT_KEEP_LABEL}", callback_data="survey:keep"))
    buttons.append(InlineKeyboardButton(text=f"⏭ {DEFAULT_SKIP_LABEL}", callback_data="survey:skip"))
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def _link_keyboard(play_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🎮 Войти в игру", url=play_url)]]
    )


async def _send_question(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    questions: list[dict[str, Any]] = data.get("questions", [])
    index: int = int(data.get("index", 0))
    if index >= len(questions):
        await _finish_survey(message, state)
        return
    question = questions[index]
    answers: dict[str, str] = data.get("answers", {})
    current = answers.get(str(question["id"]))
    editing = bool(data.get("editing"))
    await state.set_state(SurveyFlow.answering)
    await message.answer(
        format_question(index, len(questions), question["prompt_for_bot"], current if editing else None),
        reply_markup=_skip_keyboard(editing),
    )


async def _finish_survey(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    room_code: str | None = data.get("room_code")
    display_name: str | None = data.get("display_name")
    answers: dict[str, str] = data.get("answers", {})
    if not room_code or not display_name:
        await state.clear()
        await message.answer("Не удалось сохранить анкету: потеряны данные комнаты. Откройте ссылку заново.")
        return
    payload = [
        {"survey_question_id": int(qid), "answer_text": text}
        for qid, text in answers.items()
        if text.strip()
    ]
    try:
        result = await api.submit_survey(
            room_code=room_code,
            telegram_user_id=message.from_user.id,
            display_name=display_name,
            answers=payload,
        )
    except BackendError as exc:
        await state.set_state(None)
        await message.answer(
            f"😔 Не получилось сохранить анкету: {exc.message}\n"
            "Проверьте, что игра ещё в лобби, и попробуйте /start room_" + room_code
        )
        return

    await state.set_state(None)
    # Данные оставляем в FSM, чтобы команда /edit работала без повторного deep-link.
    await message.answer(
        f"✨ Анкета сохранена! Ответов: {result.get('responses_count', len(payload))}.\n"
        "Перед стартом игры можно изменить ответы командой /edit.\n\n"
        "Когда будешь готов — нажми кнопку ниже и входи в игру.",
        reply_markup=_link_keyboard(result["play_url"]),
    )


async def _begin_survey(message: Message, state: FSMContext, room_code: str, editing: bool = False) -> None:
    try:
        room = await api.get_room(room_code)
    except BackendError as exc:
        await message.answer(f"😔 Комната не найдена: {exc.message}\nПроверьте код или откройте QR-код заново.")
        return
    if room.get("status") != "lobby":
        await message.answer("Игра в этой комнате уже началась — анкета больше не принимается.")
        return
    try:
        questions = await api.get_survey_questions()
    except BackendError as exc:
        await message.answer(f"😔 Не удалось получить вопросы: {exc.message}")
        return
    if not questions:
        await message.answer("Для этой игры пока нет вопросов анкеты.")
        return

    existing = None
    if editing:
        try:
            existing = await api.get_submission(room_code, message.from_user.id)
        except BackendError as exc:
            await message.answer(f"😔 Не удалось загрузить анкету: {exc.message}")
            return
        if not existing:
            await message.answer("Сохранённой анкеты пока нет — сначала заполни её через /start room_" + room_code)
            return

    data: dict[str, Any] = {
        "room_code": room["code"],
        "room_title": room.get("title") or f"Комната {room['code']}",
        "questions": questions,
        "index": 0,
        "editing": editing,
    }
    if existing:
        data["display_name"] = existing.get("display_name") or message.from_user.first_name or "Игрок"
        data["answers"] = {
            str(item["survey_question_id"]): item["answer_text"] for item in existing.get("answers", [])
        }
        await state.set_data(data)
        await message.answer(
            f"✏️ Редактируем анкету для игры «{data['room_title']}».\n"
            "Отправь новый ответ, нажми «Оставить как есть» или «Пропустить»."
        )
        await _send_question(message, state)
    else:
        data["answers"] = {}
        await state.set_data(data)
        await state.set_state(SurveyFlow.waiting_name)
        await message.answer(
            f"Привет! Это анкета для игры «{data['room_title']}» (код {data['room_code']}).\n\n"
            "Как тебя зовут в игре? Напиши имя или ник, которое увидят друзья.",
            reply_markup=ReplyKeyboardRemove(),
        )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, command: CommandObject) -> None:
    await state.clear()
    room_code = parse_room_payload(command.args)
    if not room_code:
        await state.set_state(SurveyFlow.waiting_room)
        await message.answer(
            "Привет! Я собираю секретные анкеты для личного раунда PartyQuiz 🕵️\n\n"
            "Открой ссылку с экрана ведущего или отправь код комнаты, например: <code>room_ABC12</code>"
        )
        return
    await _begin_survey(message, state, room_code, editing=False)


@router.message(SurveyFlow.waiting_room)
async def waiting_room(message: Message, state: FSMContext) -> None:
    room_code = parse_room_payload(message.text)
    if not room_code:
        await message.answer("Не похоже на код комнаты. Попробуй формат <code>room_ABC12</code>.")
        return
    await _begin_survey(message, state, room_code, editing=False)


@router.message(Command("edit"))
async def cmd_edit(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    room_code = data.get("room_code")
    if not room_code:
        await message.answer(
            "Не вижу активной комнаты. Открой ссылку с экрана ведущего или отправь /start room_КОД, затем заполни анкету."
        )
        return
    await _begin_survey(message, state, room_code, editing=True)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    saved_room = data.get("room_code")
    await state.clear()
    if saved_room:
        await state.set_data({"room_code": saved_room})
    await message.answer("Хорошо, прервались. Заполнить анкету заново: /start room_" + (saved_room or "КОД"), reply_markup=ReplyKeyboardRemove())


@router.message(SurveyFlow.waiting_name)
async def process_name(message: Message, state: FSMContext) -> None:
    name = " ".join((message.text or "").split())[:80]
    if len(name) < 2:
        await message.answer("Имя слишком короткое — напиши хотя бы 2 символа.")
        return
    await state.update_data(display_name=name)
    await _send_question(message, state)


@router.callback_query(F.data.in_({"survey:skip", "survey:keep"}))
async def process_skip(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    data = await state.get_data()
    questions: list[dict[str, Any]] = data.get("questions", [])
    if not questions:
        await callback.message.answer("Анкета уже завершена. Начать заново: /start room_КОД")
        return
    index = int(data.get("index", 0))
    if index >= len(questions):
        await _finish_survey(callback.message, state)
        return
    qid = str(questions[index]["id"])
    answers: dict[str, str] = dict(data.get("answers", {}))
    if callback.data == "survey:skip":
        answers.pop(qid, None)
    # При survey:keep текущий ответ остаётся без изменений.
    await state.update_data(answers=answers, index=index + 1)
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await _send_question(callback.message, state)


@router.message(SurveyFlow.answering, F.text, ~F.text.startswith("/"))
async def process_answer(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    questions: list[dict[str, Any]] = data.get("questions", [])
    index = int(data.get("index", 0))
    if index >= len(questions):
        await _finish_survey(message, state)
        return
    answer = clean_answer(message.text)
    if not answer:
        await message.answer("Пустой ответ не подойдёт. Напиши что-нибудь или нажми «Пропустить».")
        return
    qid = str(questions[index]["id"])
    answers: dict[str, str] = dict(data.get("answers", {}))
    answers[qid] = answer
    await state.update_data(answers=answers, index=index + 1)
    await _send_question(message, state)


@router.message(SurveyFlow.answering)
async def process_answering_fallback(message: Message) -> None:
    await message.answer("Напиши ответ текстом или воспользуйся кнопками под вопросом.")
