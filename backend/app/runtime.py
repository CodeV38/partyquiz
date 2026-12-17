"""Общие синглтоны рантайма backend."""
from __future__ import annotations

from app.game_engine import GameEngine
from app.ws_manager import ws_manager

engine = GameEngine(ws_manager)
