import asyncio
import json
import logging
import threading
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

logger = logging.getLogger("ScreenServer")

app = FastAPI(title="XORAZMIY AI ROBOT - Chest Display Server")

# Statik fayllarni ulash
app.mount("/static", StaticFiles(directory="ui/static"), name="static")


class ConnectionManager:

    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.latest_payload: Dict[str, Any] = {
            "state": "KUTISH (IDLE)",
            "screen_mode": "idle_presentation",
            "sensors": {"temperature": 24.0, "humidity": 45.0},
            "payload": {},
        }

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        await websocket.send_json(self.latest_payload)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        self.latest_payload.update(message)
        dead_connections = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                dead_connections.append(connection)
        for dc in dead_connections:
            self.disconnect(dc)


manager = ConnectionManager()

# Global robot obyekti ko'rsatkichi
_robot_instance = None


def set_robot_instance(robot):
    global _robot_instance
    _robot_instance = robot


class AskRequest(BaseModel):
    query: str


class GestureRequest(BaseModel):
    name: str


class EyeRequest(BaseModel):
    state: str


@app.get("/")
async def get_index():
    return FileResponse("ui/static/index.html")


@app.get("/api/status")
async def get_status():
    return {
        "status": "online",
        "latest": manager.latest_payload,
        "robot_attached": _robot_instance is not None,
    }


@app.post("/api/wake")
async def trigger_wake():
    if _robot_instance:
        _robot_instance.wake_detector.trigger_wake()
        return {"status": "ok", "message": "Wake word triggered"}
    return JSONResponse(
        {"status": "error", "message": "Robot not attached"}, status_code=503
    )


@app.post("/api/ask")
async def ask_question(req: AskRequest):
    if _robot_instance:
        threading.Thread(
            target=_robot_instance.ask_question_direct,
            args=(req.query,),
            daemon=True,
        ).start()
        return {"status": "ok", "query": req.query}
    return JSONResponse(
        {"status": "error", "message": "Robot not attached"}, status_code=503
    )


@app.post("/api/gesture")
async def trigger_gesture(req: GestureRequest):
    if _robot_instance:
        _robot_instance.servos.execute_gesture(req.name, wait_complete=False)
        return {"status": "ok", "gesture": req.name}
    return JSONResponse(
        {"status": "error", "message": "Robot not attached"}, status_code=503
    )


@app.post("/api/eye")
async def set_eye(req: EyeRequest):
    if _robot_instance:
        _robot_instance.eyes.set_emotion(req.state)
        return {"status": "ok", "eye": req.state}
    return JSONResponse(
        {"status": "error", "message": "Robot not attached"}, status_code=503
    )


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            text = await websocket.receive_text()
            try:
                data = json.loads(text)
                action = data.get("action")
                if _robot_instance:
                    if action == "wake":
                        _robot_instance.wake_detector.trigger_wake()
                    elif action == "ask":
                        q = data.get("query", "")
                        if q:
                            threading.Thread(
                                target=_robot_instance.ask_question_direct,
                                args=(q,),
                                daemon=True,
                            ).start()
                    elif action == "gesture":
                        _robot_instance.servos.execute_gesture(
                            data.get("name", "wave_hand"), wait_complete=False
                        )
                    elif action == "eye":
                        _robot_instance.eyes.set_emotion(
                            data.get("state", "happy")
                        )
            except Exception as e:
                logger.error(f"WebSocket xabarini qayta ishlashda xato: {e}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
