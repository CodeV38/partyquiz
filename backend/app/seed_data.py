"""Загрузка стартовых данных: анкета для бота и общие вопросы."""
from __future__ import annotations

import json

from sqlalchemy import select

from app.config import settings
from app.database import async_session_factory
from app.models import QuestionBank, SurveyQuestion


async def seed_database() -> None:
    seed_dir = settings.seed_path

    survey_file = seed_dir / "survey_questions.json"
    if survey_file.exists():
        survey_items = json.loads(survey_file.read_text(encoding="utf-8"))
        async with async_session_factory() as session:
            existing_slugs = set((await session.execute(select(SurveyQuestion.slug))).scalars().all())
            for item in survey_items:
                slug = item["slug"]
                if slug in existing_slugs:
                    continue
                session.add(
                    SurveyQuestion(
                        slug=slug,
                        prompt_for_bot=item["prompt_for_bot"],
                        quiz_template=item["quiz_template"],
                        category=item.get("category", "general"),
                        is_active=item.get("is_active", True),
                    )
                )
                existing_slugs.add(slug)
            await session.commit()

    questions_file = seed_dir / "general_questions.json"
    if questions_file.exists():
        raw_questions = json.loads(questions_file.read_text(encoding="utf-8"))
        async with async_session_factory() as session:
            existing_texts = set(
                (await session.execute(select(QuestionBank.text))).scalars().all()
            )
            added = 0
            for item in raw_questions:
                text = item["text"].strip()
                if text in existing_texts:
                    continue
                options = item.get("options")
                correct_index = item.get("correct_option_index")
                if not options or len(options) != 4 or correct_index is None or not 0 <= correct_index < 4:
                    continue
                session.add(
                    QuestionBank(
                        category=item.get("category", "general"),
                        subcategory=item.get("subcategory"),
                        difficulty=item.get("difficulty", "medium"),
                        question_type=item.get("question_type", "multiple_choice"),
                        text=text,
                        media_type=item.get("media_type", "none"),
                        media_url=item.get("media_url"),
                        options_json=options,
                        correct_option_index=correct_index,
                        correct_answer_text=item.get("correct_answer_text") or options[correct_index],
                        source="seed",
                    )
                )
                existing_texts.add(text)
                added += 1
            await session.commit()
            if added:
                print(f"[seed] added {added} seed questions")
