"""Точка входа FastAPI для PartyQuiz."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.routers import bank, bot, player_questions, rooms, ws
from app.runtime import engine
from app.schemas import ConfigOut, HealthOut
from app.seed_data import seed_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("partyquiz")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    await seed_database()
    recovered = await engine.recover_rooms()
    if recovered:
        logger.info("Игры, переведённые в паузу после перезапуска: %s", recovered)
    yield


app = FastAPI(title="PartyQuiz API", version="1.2.0", lifespan=lifespan)

# В локальной сети фронтенд может открываться по IP ноутбука, поэтому CORS открыт.
# В продакшене фронтенд и API обычно раздаются с одного домена через reverse proxy.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/media", StaticFiles(directory=str(settings.media_path)), name="media")

app.include_router(rooms.router)
app.include_router(player_questions.router)
app.include_router(bank.router)
app.include_router(bot.router)
app.include_router(ws.router)


@app.get("/health", response_model=HealthOut, tags=["system"])
async def health() -> HealthOut:
    return HealthOut(status="ok")


@app.get("/api/config", response_model=ConfigOut, tags=["system"])
async def public_config() -> ConfigOut:
    return ConfigOut(
        bot_username=settings.bot_username or "",
        frontend_base_url=settings.frontend_base_url,
        admin_required=bool(settings.admin_token),
    )


@app.get("/", tags=["system"])
async def root() -> dict:
    return {"name": "PartyQuiz API", "docs": "/docs", "health": "/health"}
