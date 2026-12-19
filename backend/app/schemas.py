"""Pydantic-схемы запросов и ответов."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Difficulty = Literal["easy", "medium", "hard"]
QuestionType = Literal["multiple_choice", "speed_choice", "buzzer"]
MediaType = Literal["none", "image", "audio"]


class RoomCreate(BaseModel):
    rehearsal: bool = False
    title: str = Field(default="PartyQuiz", max_length=120)
    mode: Literal["solo", "team"] = "solo"
    allow_self_answer: bool = False


class RemotePairing(BaseModel):
    ticket: str = Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9_-]+$")


class PlayerJoin(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    team_name: str | None = Field(default=None, max_length=40)
    bind_token: str | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Имя не может быть пустым")
        return value


class PlayerBindRequest(BaseModel):
    bind_token: str
    player_token: str


class PlayerQuestionCreate(BaseModel):
    text: str = Field(min_length=3, max_length=400)
    correct_answer_text: str = Field(min_length=1, max_length=200)

    @field_validator("text", "correct_answer_text", mode="before")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        return " ".join(value.split()) if isinstance(value, str) else value


class PlayerQuestionOut(PlayerQuestionCreate):
    id: int
    player_name: str
    included: bool


class PlayerQuestionRound(BaseModel):
    question_ids: list[int] = Field(min_length=1, max_length=50)


class PlayerOut(BaseModel):
    id: int
    name: str
    team_id: int | None = None
    team_name: str | None = None
    score: int = 0
    is_connected: bool = False
    telegram_linked: bool = False


class TeamOut(BaseModel):
    id: int
    name: str
    color: str
    score: int


class RoundOut(BaseModel):
    id: int
    title: str
    category: str
    order_index: int
    questions_count: int


class SurveyStatusOut(BaseModel):
    display_name: str
    answered_count: int
    total_questions: int
    linked_player_id: int | None = None


class RoomOut(BaseModel):
    code: str
    title: str
    mode: str
    allow_self_answer: bool
    status: str
    phase: str
    players: list[PlayerOut] = []
    teams: list[TeamOut] = []
    rounds: list[RoundOut] = []
    survey_status: list[SurveyStatusOut] = []
    created_at: datetime | None = None


class RoomCreated(BaseModel):
    room: RoomOut
    host_token: str


class PlayerJoined(BaseModel):
    player_id: int
    player_token: str
    room_code: str
    name: str
    team_id: int | None = None
    team_name: str | None = None
    telegram_linked: bool = False


class BuildRoundRequest(BaseModel):
    question_bank_ids: list[int] | None = None
    category: str | None = None
    difficulty: Difficulty | None = None
    question_type: QuestionType | None = None
    count: int = Field(default=5, ge=1, le=50)
    exclude_played: bool = True
    title: str | None = Field(default=None, max_length=120)


class RoundBuilt(BaseModel):
    round_id: int
    title: str
    questions_count: int
    room: RoomOut


class GeneratePersonalRequest(BaseModel):
    max_questions: int = Field(default=10, ge=1, le=50)
    title: str | None = Field(default="Личный раунд", max_length=120)


class BankQuestionBase(BaseModel):
    category: str = Field(default="general", max_length=40)
    subcategory: str | None = Field(default=None, max_length=120)
    difficulty: Difficulty = "medium"
    question_type: QuestionType = "multiple_choice"
    text: str = Field(min_length=3)
    media_type: MediaType = "none"
    media_url: str | None = Field(default=None, max_length=500)
    options: list[str] | None = None
    correct_option_index: int | None = None
    correct_answer_text: str | None = None
    is_wager: bool = False

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Текст вопроса должен содержать минимум 3 символа")
        return value

    @field_validator("options")
    @classmethod
    def validate_options(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        cleaned = [str(item).strip() for item in value]
        if len(cleaned) != 4:
            raise ValueError("Нужно ровно 4 варианта ответа")
        if any(not item for item in cleaned):
            raise ValueError("Варианты ответа не могут быть пустыми")
        if len({item.casefold() for item in cleaned}) != 4:
            raise ValueError("Варианты ответа должны быть уникальными")
        return cleaned

    @model_validator(mode="after")
    def validate_answer_shape(self) -> "BankQuestionBase":
        if self.question_type in ("multiple_choice", "speed_choice"):
            if not self.options or self.correct_option_index is None:
                raise ValueError("Для вопроса с выбором нужны 4 варианта и correct_option_index")
            if not 0 <= self.correct_option_index < 4:
                raise ValueError("correct_option_index должен быть от 0 до 3")
        elif self.question_type == "buzzer":
            if self.correct_option_index is not None and (
                not self.options or not 0 <= self.correct_option_index < len(self.options)
            ):
                raise ValueError("Индекс должен указывать на существующий вариант ответа")
            if not (self.correct_answer_text or "").strip():
                if not self.options or self.correct_option_index is None:
                    raise ValueError("Для buzzer-вопроса нужен correct_answer_text")
                self.correct_answer_text = self.options[self.correct_option_index]
        if self.is_wager and self.question_type == "buzzer":
            raise ValueError("Финальная ставка «Ва-банк» доступна только для вопросов с выбором ответа")
        return self


class BankQuestionCreate(BankQuestionBase):
    source: str = "manual"


class BankQuestionUpdate(BaseModel):
    category: str | None = None
    subcategory: str | None = None
    difficulty: Difficulty | None = None
    question_type: QuestionType | None = None
    text: str | None = None
    media_type: MediaType | None = None
    media_url: str | None = None
    options: list[str] | None = None
    correct_option_index: int | None = None
    correct_answer_text: str | None = None
    is_wager: bool | None = None


class BankQuestionOut(BaseModel):
    id: int
    category: str
    subcategory: str | None = None
    difficulty: str
    question_type: str
    text: str
    media_type: str
    media_url: str | None = None
    options: list[str] | None = None
    correct_option_index: int | None = None
    correct_answer_text: str | None = None
    is_wager: bool = False
    source: str
    times_played: int = 0
    last_played_at: datetime | None = None
    created_at: datetime | None = None


class BankListOut(BaseModel):
    items: list[BankQuestionOut]
    total: int
    limit: int
    offset: int


class MusicSearchItem(BaseModel):
    track_name: str
    artist: str
    collection: str | None = None
    preview_url: str | None = None
    artwork_url: str | None = None
    track_url: str | None = None


class MusicSearchOut(BaseModel):
    items: list[MusicSearchItem]


class AIGenerateRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=120)
    difficulty: Difficulty = "medium"
    category: str = Field(default="custom", max_length=40)
    count: int = Field(default=5, ge=1, le=15)


class AIGenerateOut(BaseModel):
    items: list[dict[str, Any]]
    source: str = "llm"


class ImportReport(BaseModel):
    added: int = 0
    skipped: int = 0
    errors: list[str] = []


class SurveyQuestionBotOut(BaseModel):
    id: int
    slug: str
    prompt_for_bot: str
    quiz_template: str
    category: str


class BotAnswerIn(BaseModel):
    survey_question_id: int
    answer_text: str = Field(min_length=1, max_length=500)


class BotSubmissionRequest(BaseModel):
    room_code: str = Field(min_length=4, max_length=12)
    telegram_user_id: int
    display_name: str = Field(min_length=1, max_length=80)
    answers: list[BotAnswerIn] = []


class BotSubmissionOut(BaseModel):
    status: str
    responses_count: int
    bind_token: str
    play_url: str
    suggested_name: str


class BotSubmissionExisting(BaseModel):
    room_code: str
    telegram_user_id: int
    display_name: str
    answers: list[BotAnswerIn]


class BindInfoOut(BaseModel):
    valid: bool
    display_name: str | None = None
    room_code: str = ""
    room_title: str = ""


class SurveyPublicQuestionOut(BaseModel):
    id: int
    slug: str
    prompt_for_bot: str
    category: str


class SurveyAnswerOut(BaseModel):
    survey_question_id: int
    answer_text: str


class SurveyPublicOut(BaseModel):
    room_code: str
    room_title: str
    status: str
    phase: str
    questions: list[SurveyPublicQuestionOut] = []
    existing_display_name: str | None = None
    existing_answers: list[SurveyAnswerOut] = []


class SurveyAnswerIn(BaseModel):
    survey_question_id: int
    answer_text: str = Field(min_length=1, max_length=500)


class SurveySubmissionRequest(BaseModel):
    client_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)
    answers: list[SurveyAnswerIn] = Field(min_length=1)

    @field_validator("client_id", "display_name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Поле не может быть пустым")
        return cleaned


class SurveySubmissionOut(BaseModel):
    status: str = "saved"
    room_code: str
    display_name: str
    responses_count: int


class ConfigOut(BaseModel):
    bot_username: str = ""
    frontend_base_url: str = ""
    admin_required: bool = False


class MessageOut(BaseModel):
    ok: bool = True
    message: str = "ok"


class HealthOut(BaseModel):
    status: str = "ok"
