"""Точка входа Telegram-бота PartyQuiz (aiogram 3.x)."""
from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from config import get_config
from handlers import survey

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
logger = logging.getLogger("partyquiz_bot")

_PLACEHOLDER_TOKENS = {
    "your_telegram_bot_token",
    "your_bot_token",
    "bot_token",
    "token",
    "change_me",
    "changeme",
    "placeholder",
    "replace_me",
    "example",
}
_PLACEHOLDER_PREFIXES = ("your_", "your-", "change_me", "change-me", "placeholder", "replace_me", "replace-me", "xxx")


def is_placeholder_token(token: str) -> bool:
    """Проверяет, что BOT_TOKEN пустой или является заглушкой из .env.example."""
    value = (token or "").strip()
    if not value:
        return True
    lowered = value.lower()
    if lowered in _PLACEHOLDER_TOKENS:
        return True
    if lowered.startswith(_PLACEHOLDER_PREFIXES):
        return True
    # Значения вида <token> или ${BOT_TOKEN} тоже считаем заглушкой.
    return ("<" in value and ">" in value) or "${" in value


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(survey.router)
    return dp


async def main() -> None:
    config = get_config()
    if is_placeholder_token(config.bot_token):
        # Корректный выход с кодом 0, чтобы Docker (restart: on-failure) не перезапускал контейнер.
        logger.info("Telegram bot disabled: BOT_TOKEN not set")
        return
    if not config.bot_api_secret:
        logger.warning("Telegram bot disabled: BOT_API_SECRET not set")
        return

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = create_dispatcher()
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Начать анкету (ссылка с экрана)"),
            BotCommand(command="edit", description="Изменить ответы анкеты"),
            BotCommand(command="cancel", description="Прервать заполнение"),
        ]
    )
    logger.info("PartyQuiz bot started; backend=%s", config.backend_base_url)
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
