"""WebSocket-роут для экрана, пульта ведущего и игроков."""
from __future__ import annotations

import hmac
import json
import logging
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from starlette.websockets import WebSocketDisconnected

from app.database import async_session_factory
from app.game_engine import GameError, MAX_WS_MESSAGE
from app.models import Player, PlayerSession, Room
from app.runtime import engine
from app.utils import utcnow
from app.ws_manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter()


async def _send_error(websocket: WebSocket, message: str) -> None:
    try:
        await websocket.send_json({"type": "error", "message": message})
    except Exception:
        pass


@router.websocket("/ws/{room_code}")
async def game_socket(
    websocket: WebSocket,
    room_code: str,
    role: str = Query(default="screen"),
    token: str | None = Query(default=None),
) -> None:
    role = role.lower().strip()
    code = room_code.strip().upper()
    if role not in ("screen", "host", "player"):
        await websocket.close(code=4400)
        return

    player_id: int | None = None
    async with async_session_factory() as session:
        room = (await session.execute(select(Room).where(Room.code == code))).scalar_one_or_none()
        if not room:
            await websocket.close(code=4404)
            return
        if role == "host":
            if not token or not hmac.compare_digest(token, room.host_token):
                await websocket.close(code=4401)
                return
        elif role == "player":
            if not token:
                await websocket.close(code=4401)
                return
            player_session = (
                await session.execute(
                    select(PlayerSession)
                    .join(Player, PlayerSession.player_id == Player.id)
                    .where(
                        PlayerSession.token == token,
                        PlayerSession.revoked_at.is_(None),
                        Player.room_id == room.id,
                    )
                )
            ).scalar_one_or_none()
            if not player_session:
                await websocket.close(code=4401)
                return
            player_id = player_session.player_id
            player_session.last_seen_at = utcnow()
            await session.commit()

    await websocket.accept()
    conn = await ws_manager.connect(code, websocket, role, player_id)
    if role == "player" and player_id is not None:
        await engine.set_player_connected(code, player_id, True)
    initial = await engine.send_initial_state(code, role, player_id)
    if initial is not None:
        await ws_manager.send(conn, {"type": "room_state", "state": initial})

    try:
        while True:
            raw = await websocket.receive_text()
            if len(raw.encode("utf-8")) > MAX_WS_MESSAGE:
                await _send_error(websocket, "Сообщение слишком большое")
                continue
            try:
                data: Any = json.loads(raw)
            except json.JSONDecodeError:
                await _send_error(websocket, "Некорректный JSON")
                continue
            if not isinstance(data, dict):
                await _send_error(websocket, "Ожидается JSON-объект")
                continue
            msg_type = str(data.get("type") or "")
            try:
                if msg_type == "ping":
                    await websocket.send_json({"type": "pong"})
                elif role == "host" and msg_type == "host_start_game":
                    await engine.host_start_game(code)
                elif role == "host" and msg_type == "host_show_question":
                    await engine.host_show_question(code)
                elif role == "host" and msg_type == "host_reveal":
                    await engine.host_reveal(code)
                elif role == "host" and msg_type == "host_judge_buzzer":
                    correct = data.get("correct")
                    if not isinstance(correct, bool):
                        raise GameError("Параметр correct должен быть true или false")
                    await engine.host_judge_buzzer(code, correct)
                elif role == "host" and msg_type == "host_next":
                    await engine.host_next(code)
                elif role == "host" and msg_type == "host_pause":
                    await engine.host_pause(code)
                elif role == "host" and msg_type == "host_resume":
                    await engine.host_resume(code)
                elif role == "host" and msg_type == "host_finish":
                    await engine.host_finish(code)
                elif role == "player" and msg_type == "submit_answer":
                    if player_id is None:
                        raise GameError("Игрок не определён")
                    instance_id = str(data.get("question_instance_id") or "")
                    option_index = data.get("selected_option_index")
                    await engine.submit_answer(code, player_id, instance_id, option_index)  # type: ignore[arg-type]
                elif role == "player" and msg_type == "submit_wager":
                    if player_id is None:
                        raise GameError("Игрок не определён")
                    instance_id = str(data.get("question_instance_id") or "")
                    await engine.submit_wager(code, player_id, instance_id, data.get("amount"))
                elif role == "player" and msg_type == "press_buzzer":
                    if player_id is None:
                        raise GameError("Игрок не определён")
                    instance_id = str(data.get("question_instance_id") or "")
                    await engine.press_buzzer(code, player_id, instance_id)
                else:
                    raise GameError("Действие недоступно для этой роли")
            except GameError as exc:
                await _send_error(websocket, str(exc))
            except Exception:
                logger.exception("Ошибка обработки WebSocket-сообщения %s в комнате %s", msg_type, code)
                await _send_error(websocket, "Внутренняя ошибка сервера")
    except (WebSocketDisconnect, WebSocketDisconnected):
        pass
    except Exception:
        logger.exception("WebSocket-соединение комнаты %s аварийно завершилось", code)
    finally:
        await ws_manager.disconnect(conn)
        if role == "player" and player_id is not None:
            if ws_manager.player_connection(code, player_id) is None:
                try:
                    await engine.set_player_connected(code, player_id, False)
                except Exception:
                    logger.exception("Не удалось отметить отключение игрока %s", player_id)
