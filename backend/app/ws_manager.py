"""Менеджер WebSocket-подключений по комнатам."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket


@dataclass(eq=False)
class Connection:
    websocket: WebSocket
    room_code: str
    role: str  # screen | host | player
    player_id: int | None = None


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[str, set[Connection]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(
        self, room_code: str, websocket: WebSocket, role: str, player_id: int | None = None
    ) -> Connection:
        conn = Connection(websocket=websocket, room_code=room_code, role=role, player_id=player_id)
        async with self._lock:
            self._rooms[room_code].add(conn)
        return conn

    async def disconnect(self, conn: Connection) -> None:
        async with self._lock:
            room = self._rooms.get(conn.room_code)
            if room and conn in room:
                room.discard(conn)
                if not room:
                    self._rooms.pop(conn.room_code, None)

    def connections(self, room_code: str) -> list[Connection]:
        return list(self._rooms.get(room_code, set()))

    def player_connection(self, room_code: str, player_id: int) -> Connection | None:
        for conn in self._rooms.get(room_code, set()):
            if conn.role == "player" and conn.player_id == player_id:
                return conn
        return None

    async def send(self, conn: Connection, payload: dict[str, Any]) -> bool:
        try:
            await conn.websocket.send_json(payload)
            return True
        except Exception:
            await self.disconnect(conn)
            return False

    async def broadcast(self, room_code: str, payload: dict[str, Any]) -> None:
        # Копия списка, потому что send может удалить отвалившееся соединение.
        for conn in self.connections(room_code):
            await self.send(conn, payload)


ws_manager = ConnectionManager()
