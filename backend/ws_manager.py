"""
ws_manager.py
-------------
Tracks active WebSocket connections for the live stream overlay
and broadcasts events (e.g. new Superchats) to all connected clients.
"""

from typing import List
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_json(self, data: dict):
        # Iterate over a copy since we may mutate the list on failure
        stale_connections = []
        for connection in list(self.active_connections):
            try:
                await connection.send_json(data)
            except Exception:
                stale_connections.append(connection)

        for dead in stale_connections:
            self.disconnect(dead)


manager = ConnectionManager()
