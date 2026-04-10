"""WebSocket handlers for real-time updates."""

import json
from typing import Dict, Set

from fastapi import WebSocket, WebSocketDisconnect


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {
            "dashboard": set(),
            "chat": set(),
        }

    async def connect(self, websocket: WebSocket, channel: str = "dashboard"):
        await websocket.accept()
        if channel not in self.active_connections:
            self.active_connections[channel] = set()
        self.active_connections[channel].add(websocket)

    def disconnect(self, websocket: WebSocket, channel: str = "dashboard"):
        self.active_connections.get(channel, set()).discard(websocket)

    async def broadcast(self, message: dict, channel: str = "dashboard"):
        disconnected = set()
        for connection in self.active_connections.get(channel, set()):
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.add(connection)
        for conn in disconnected:
            self.active_connections.get(channel, set()).discard(conn)


manager = ConnectionManager()


async def send_agent_status(
    agent_id: str, name: str, state: str, iterations: int = 0, tokens: int = 0
):
    await manager.broadcast(
        {
            "type": "agent_status",
            "payload": {
                "agent_id": agent_id,
                "name": name,
                "state": state,
                "iterations": iterations,
                "tokens": tokens,
            },
        }
    )


async def send_activity(
    agent_name: str, content: str, activity_type: str = "action", status: str = "running"
):
    await manager.broadcast(
        {
            "type": "activity",
            "payload": {
                "agent_name": agent_name,
                "content": content,
                "type": activity_type,
                "status": status,
            },
        }
    )
