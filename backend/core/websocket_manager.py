"""
SwarmDev — WebSocket Manager (v2, Phase 1 fix)

Changes:
- broadcast: collect dead connections then remove them after iteration
  (mutating the list inside a loop caused IndexError / skipped entries).
- broadcast: log errors at WARNING level so event delivery failures are
  visible without crashing the orchestrator.
- connect/disconnect: thread-safe list copies to avoid race conditions
  when multiple coroutines broadcast simultaneously.
"""

import json
import logging
from typing import Dict, List
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    def __init__(self):
        self.connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, session_id: str, websocket: WebSocket):
        await websocket.accept()
        if session_id not in self.connections:
            self.connections[session_id] = []
        self.connections[session_id].append(websocket)

    def disconnect(self, session_id: str, websocket: WebSocket):
        if session_id in self.connections:
            self.connections[session_id] = [
                ws for ws in self.connections[session_id] if ws != websocket
            ]
            if not self.connections[session_id]:
                del self.connections[session_id]

    async def broadcast(self, session_id: str, message: dict):
        """
        Send message to all connections for session_id.

        Phase 1 fix: iterate over a snapshot so that removing dead
        connections during the loop cannot skip entries or corrupt the
        list.  Dead connections are removed after the loop completes.
        """
        connections = list(self.connections.get(session_id, []))
        dead = []
        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception as exc:
                logger.warning(
                    "WebSocket send failed for session %s: %s", session_id, exc
                )
                dead.append(ws)

        # Remove dead connections after iteration (safe mutation)
        for ws in dead:
            self.disconnect(session_id, ws)

    def get_connection_count(self, session_id: str) -> int:
        return len(self.connections.get(session_id, []))
