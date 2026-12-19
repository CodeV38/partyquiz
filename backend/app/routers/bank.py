"""API библиотеки вопросов: CRUD, медиа, импорт, музыка и AI-генерация."""
from __future__ import annotations

import mimetypes
import uuid
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import require_admin
from app.models import MediaAsset, QuestionBank
from app.schemas import (
    AIGenerateOut,
    AIGenerateRequest,
    BankListOut,
    BankQuestionCreate,
    BankQuestionOut,
    BankQuestionUpdate,
    ImportReport,
    MusicSearchOut,
)
from app.services.ai_pack_generator import AIGenerationError, AIUnavailableError, generate_questions
from app.services.music_search import search_itunes
from app.services.pack_importers import parse_csv_pack, parse_json_pack
from app.services.siq_importer import SiqImportError, parse_siq_bytes

router = APIRouter(prefix="/api/bank", tags=["bank"], dependencies=[Depends(require_admin)])

MANUAL_MEDIA_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp3", ".ogg", ".wav", ".m4a"}
MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
}
CHUNK = 1024 * 1024


def _bank_out(q: QuestionBank) -> BankQuestionOut:
    return BankQuestionOut(
        id=q.id,
        category=q.category,
        subcategory=q.subcategory,
        difficulty=q.difficulty,
        question_type=q.question_type,
        text=q.text,
        media_type=q.media_type,
        media_url=q.media_url,
        options=q.options_json,
        correct_option_index=q.correct_option_index,
        correct_answer_text=q.correct_answer_text,
        is_wager=bool(q.is_wager),
        source=q.source,
        times_played=q.times_played,
        last_played_at=q.last_played_at,
        created_at=q.created_at,
    )


async def _read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail=f"Файл больше {max_bytes // (1024 * 1024)} МБ")
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/questions", response_model=BankListOut)
async def list_questions(
    category: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    media_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    question_type: str | None = Query(default=None),
    only_unplayed: bool = Query(default=False),
    search: str | None = Query(default=None),
    sort: str = Query(default="newest"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db),
) -> BankListOut:
    filters = []
    if category:
        filters.append(QuestionBank.category == category)
    if difficulty:
        filters.append(QuestionBank.difficulty == difficulty)
    if media_type:
        filters.append(QuestionBank.media_type == media_type)
    if source:
        filters.append(QuestionBank.source == source)
    if question_type:
        filters.append(QuestionBank.question_type == question_type)
    if only_unplayed:
        filters.append(QuestionBank.times_played == 0)
    if search:
        term = search.strip().casefold()
        if term:
            filters.append(func.casefold(QuestionBank.text).contains(term, autoescape=True))

    total = (
        await session.execute(select(func.count()).select_from(QuestionBank).where(*filters))
    ).scalar_one()

    order_map = {
        "newest": (QuestionBank.created_at.desc(), QuestionBank.id.desc()),
        "oldest": (QuestionBank.created_at.asc(), QuestionBank.id.asc()),
        "times_played": (QuestionBank.times_played.asc(), QuestionBank.id.desc()),
        "text": (QuestionBank.text.asc(),),
    }
    order_by = order_map.get(sort, order_map["newest"])
    rows = list(
        (
            await session.execute(
                select(QuestionBank).where(*filters).order_by(*order_by).offset(offset).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return BankListOut(items=[_bank_out(q) for q in rows], total=total, limit=limit, offset=offset)


@router.post("/questions", response_model=BankQuestionOut, status_code=status.HTTP_201_CREATED)
async def create_question(payload: BankQuestionCreate, session: AsyncSession = Depends(get_db)) -> BankQuestionOut:
    question = QuestionBank(
        category=payload.category,
        subcategory=payload.subcategory,
        difficulty=payload.difficulty,
        question_type=payload.question_type,
        text=payload.text.strip(),
        media_type=payload.media_type,
        media_url=payload.media_url,
        options_json=payload.options,
        correct_option_index=payload.correct_option_index,
        correct_answer_text=payload.correct_answer_text
        or (payload.options[payload.correct_option_index] if payload.options and payload.correct_option_index is not None else None),
        is_wager=payload.is_wager,
        source="manual",
        times_played=0,
    )
    session.add(question)
    await session.commit()
    await session.refresh(question)
    return _bank_out(question)


@router.patch("/questions/{question_id}", response_model=BankQuestionOut)
async def update_question(
    question_id: int, payload: BankQuestionUpdate, session: AsyncSession = Depends(get_db)
) -> BankQuestionOut:
    question = await session.get(QuestionBank, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Вопрос не найден")
    changes = payload.model_dump(exclude_unset=True)
    merged = {
        "category": question.category,
        "subcategory": question.subcategory,
        "difficulty": question.difficulty,
        "question_type": question.question_type,
        "text": question.text,
        "media_type": question.media_type,
        "media_url": question.media_url,
        "options": question.options_json,
        "correct_option_index": question.correct_option_index,
        "correct_answer_text": question.correct_answer_text,
        "is_wager": bool(question.is_wager),
    }
    merged.update(changes)
    old_index = question.correct_option_index
    if (
        "correct_answer_text" not in changes
        and ("options" in changes or "correct_option_index" in changes)
        and question.options_json
        and old_index is not None
        and 0 <= old_index < len(question.options_json)
        and question.correct_answer_text == question.options_json[old_index]
        and merged["correct_option_index"] is not None
    ):
        # Обновляем производный текст, сохраняя заданное вручную пояснение.
        merged["correct_answer_text"] = None
    try:
        validated = BankQuestionBaseAdapter.validate(merged)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    for field_name in (
        "category",
        "subcategory",
        "difficulty",
        "question_type",
        "text",
        "media_type",
        "media_url",
        "correct_option_index",
        "correct_answer_text",
        "is_wager",
    ):
        setattr(question, field_name, validated[field_name])
    question.options_json = validated["options"]
    await session.commit()
    await session.refresh(question)
    return _bank_out(question)


class BankQuestionBaseAdapter:
    @staticmethod
    def validate(data: dict) -> dict:
        # Используем ту же Pydantic-валидацию, что и при создании.
        from app.schemas import BankQuestionBase

        model = BankQuestionBase(**data)
        return {
            "category": model.category,
            "subcategory": model.subcategory,
            "difficulty": model.difficulty,
            "question_type": model.question_type,
            "text": model.text.strip(),
            "media_type": model.media_type,
            "media_url": model.media_url,
            "options": model.options,
            "correct_option_index": model.correct_option_index,
            "correct_answer_text": model.correct_answer_text
            or (model.options[model.correct_option_index] if model.options and model.correct_option_index is not None else None),
            "is_wager": model.is_wager,
        }


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(question_id: int, session: AsyncSession = Depends(get_db)) -> Response:
    question = await session.get(QuestionBank, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Вопрос не найден")
    await session.delete(question)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/media", status_code=status.HTTP_201_CREATED)
async def upload_media(file: UploadFile = File(...), session: AsyncSession = Depends(get_db)) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in MANUAL_MEDIA_EXT:
        raise HTTPException(status_code=400, detail="Разрешены только изображения и аудио: png, jpg, gif, webp, mp3, ogg, wav, m4a")
    data = await _read_upload_limited(file, settings.max_upload_mb * 1024 * 1024)
    if not data:
        raise HTTPException(status_code=400, detail="Пустой файл")
    safe_name = f"{uuid.uuid4().hex}{suffix}"
    target = (settings.media_path / safe_name).resolve()
    if settings.media_path.resolve() not in target.parents:
        raise HTTPException(status_code=400, detail="Некорректный путь файла")
    target.write_bytes(data)
    url = f"/media/{safe_name}"
    mime_type = MIME_BY_EXT.get(suffix) or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
    asset = MediaAsset(
        filename=safe_name,
        original_name=(file.filename or "")[:255],
        mime_type=mime_type,
        size=len(data),
        url=url,
    )
    session.add(asset)
    await session.commit()
    return {"url": url, "filename": safe_name, "size": len(data), "mime_type": mime_type}


async def _bulk_insert(session: AsyncSession, items: list[dict], default_source: str, skip_errors: list[str]) -> tuple[int, int]:
    existing_texts = set(
        (await session.execute(select(QuestionBank.text))).scalars().all()
    )
    existing_keys = {text.casefold() for text in existing_texts}
    added = 0
    skipped = 0
    for item in items:
        key = item["text"].casefold()
        if key in existing_keys:
            skipped += 1
            continue
        session.add(
            QuestionBank(
                category=item.get("category", "custom"),
                subcategory=item.get("subcategory"),
                difficulty=item.get("difficulty", "medium"),
                question_type=item.get("question_type", "multiple_choice"),
                text=item["text"],
                media_type=item.get("media_type", "none"),
                media_url=item.get("media_url"),
                options_json=item.get("options"),
                correct_option_index=item.get("correct_option_index"),
                correct_answer_text=item.get("correct_answer_text"),
                is_wager=bool(item.get("is_wager", False)),
                source=item.get("source") or default_source,
                times_played=0,
            )
        )
        existing_keys.add(key)
        added += 1
    return added, skipped


@router.post("/import/json", response_model=ImportReport)
async def import_json(file: UploadFile = File(...), session: AsyncSession = Depends(get_db)) -> ImportReport:
    data = await _read_upload_limited(file, 5 * 1024 * 1024)
    try:
        items, errors = parse_json_pack(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    added, skipped = await _bulk_insert(session, items, "api_import", errors)
    await session.commit()
    return ImportReport(added=added, skipped=skipped, errors=errors)


@router.post("/import/csv", response_model=ImportReport)
async def import_csv(file: UploadFile = File(...), session: AsyncSession = Depends(get_db)) -> ImportReport:
    data = await _read_upload_limited(file, 5 * 1024 * 1024)
    try:
        items, errors = parse_csv_pack(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    added, skipped = await _bulk_insert(session, items, "api_import", errors)
    await session.commit()
    return ImportReport(added=added, skipped=skipped, errors=errors)


@router.post("/import/siq", response_model=ImportReport)
async def import_siq(
    file: UploadFile = File(...),
    category: str = Form(default="custom"),
    difficulty: str = Form(default="medium"),
    session: AsyncSession = Depends(get_db),
) -> ImportReport:
    if difficulty not in ("easy", "medium", "hard"):
        raise HTTPException(status_code=400, detail="Недопустимая сложность")
    max_archive_mb = max(settings.max_upload_mb, 50)
    data = await _read_upload_limited(file, max_archive_mb * 1024 * 1024)
    try:
        result = parse_siq_bytes(
            data,
            settings.media_path,
            category=category.strip()[:40] or "custom",
            difficulty=difficulty,
            max_archive_mb=max_archive_mb,
            max_unpacked_mb=settings.max_siq_unpacked_mb,
            max_files=settings.max_siq_files,
        )
    except SiqImportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    added, skipped = await _bulk_insert(session, result.questions, "siq_import", result.skipped)
    try:
        await session.commit()
    except Exception:
        result.cleanup()
        raise
    if added == 0:
        result.cleanup()
    return ImportReport(added=added, skipped=skipped, errors=result.skipped)


@router.get("/music-search", response_model=MusicSearchOut)
async def music_search(q: str = Query(min_length=1, max_length=120), limit: int = Query(default=10, ge=1, le=25)) -> MusicSearchOut:
    try:
        items = await search_itunes(q, limit)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"iTunes Search API недоступен: {exc}") from exc
    return MusicSearchOut(items=items)


@router.post("/generate-ai", response_model=AIGenerateOut)
async def generate_ai(payload: AIGenerateRequest) -> AIGenerateOut:
    try:
        items = await generate_questions(payload.topic, payload.difficulty, payload.category, payload.count)
    except AIUnavailableError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return AIGenerateOut(items=items, source="llm")
