from __future__ import annotations

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from packages.core.redis import get_redis
from packages.core.security import decode_token

router = APIRouter(prefix="/ws", tags=["WebSockets"])


@router.websocket("/events")
async def events_socket(websocket: WebSocket) -> None:
    token = websocket.query_params.get("token") or websocket.cookies.get("access_token")
    if not token:
        await websocket.close(code=4401)
        return
    try:
        decode_token(token)
    except ValueError:
        await websocket.close(code=4401)
        return
    await websocket.accept()
    pubsub = get_redis().pubsub()
    await pubsub.subscribe("events")
    try:
        async for message in pubsub.listen():
            if message.get("type") != "message":
                continue
            data = message.get("data")
            try:
                payload = json.loads(data)
            except (TypeError, json.JSONDecodeError):
                payload = {"event": "raw", "payload": data}
            await websocket.send_json(payload)
    except WebSocketDisconnect:
        return
    finally:
        await pubsub.unsubscribe("events")
        await pubsub.close()

