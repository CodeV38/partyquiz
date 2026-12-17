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


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(survey.router)
    return dp


async def main() -> None:
    config = get_config()
    if not config.bot_token:
        print("BOT_TOKEN не задан в .env — Telegram-бот не запущен.")
        return
    if not config.bot_api_secret:
        print("BOT_API_SECRET не задан в .env — запросы к backend будут отклонены.")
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
