"""Real-Time Incident Telemetry WebSocket Endpoint (/ws/incidents/{incident_id})."""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger("cloud_incident_intelligence.websocket")
ws_router = APIRouter()


class IncidentConnectionManager:
    """Manages active WebSocket subscriptions per incident for live telemetry streaming."""

    def __init__(self) -> None:
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, incident_id: str, websocket: WebSocket) -> None:
        """Accept a WebSocket connection and register it under incident_id."""
        await websocket.accept()
        self.active_connections.setdefault(incident_id, []).append(websocket)
        logger.debug("WebSocket connected for incident %s (total=%d)", incident_id, len(self.active_connections[incident_id]))

    def disconnect(self, incident_id: str, websocket: WebSocket) -> None:
        """Remove a closed or broken WebSocket connection cleanly."""
        conns = self.active_connections.get(incident_id)
        if not conns:
            return
        if websocket in conns:
            conns.remove(websocket)
        if not conns:
            self.active_connections.pop(incident_id, None)

    async def broadcast_incident_event(
        self,
        incident_id: str,
        event_type: str,
        payload: Dict[str, Any],
    ) -> None:
        """Push a structured telemetry event to all subscribers listening on incident_id."""
        conns = list(self.active_connections.get(incident_id, []))
        if not conns:
            return

        message = {
            "event": event_type,
            "incident_id": incident_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }

        stale: List[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(message)
            except Exception as exc:
                logger.debug("Removing stale WebSocket for %s: %s", incident_id, exc)
                stale.append(ws)

        for ws in stale:
            self.disconnect(incident_id, ws)


incident_ws_manager = IncidentConnectionManager()


@ws_router.websocket("/ws/incidents/{incident_id}")
async def incident_telemetry_stream(websocket: WebSocket, incident_id: str) -> None:
    """WebSocket stream delivering live incident state, specialist reports, and recovery events."""
    await incident_ws_manager.connect(incident_id, websocket)
    try:
        await websocket.send_json(
            {
                "event": "CONNECTED",
                "incident_id": incident_id,
                "status": "streaming",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json(
                    {
                        "event": "PONG",
                        "incident_id": incident_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
    except WebSocketDisconnect:
        incident_ws_manager.disconnect(incident_id, websocket)
    except Exception as exc:
        logger.debug("WebSocket closed for %s: %s", incident_id, exc)
        incident_ws_manager.disconnect(incident_id, websocket)
