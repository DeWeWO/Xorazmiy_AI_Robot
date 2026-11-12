"""XORAZMIY AI ROBOT - CHEST DISPLAY SERVER (`ui/server.py`)

ARCHITECTURE.md Section 1 va Section 2 talablariga muvofiq:
FastAPI + WebSocket server (Ko'krak ekrani uchun).
- Telemetriya (Harorat, Namlik, Is Gazi)
- Kamera MJPEG video oqimi
- Is Gazi avtomatik trevoga integratsiyasi
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import threading
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
from services.camera_service import CameraService
from services.esp32_bridge import ESP32Bridge

try:
    import cv2
except ImportError:
    cv2 = None

logger = logging.getLogger("ScreenServer")

app = FastAPI(title="XORAZMIY AI ROBOT - Chest Display Server")

# Statik fayllarni ulash
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


def sync_background_images():
    """Loyiha root papkasi va ui/static/backgrounds dagi fon rasmlarini avtomatik sinxronlash."""
    bg_dir = os.path.join(static_dir, "backgrounds")
    os.makedirs(bg_dir, exist_ok=True)
    base_dir = str(config.BASE_DIR)

    if os.path.exists(base_dir):
        for fname in os.listdir(base_dir):
            lower = fname.lower()
            if (lower.startswith("xorazmiy_ai_") or lower.startswith("bg_")) and lower.endswith((".png", ".jpg", ".jpeg")):
                src = os.path.join(base_dir, fname)
                dst = os.path.join(bg_dir, fname)
                try:
                    if not os.path.exists(dst) or os.path.getsize(src) != os.path.getsize(dst):
                        shutil.copy2(src, dst)
                        logger.info(f"🖼️ [BG SYNC] '{fname}' muvaffaqiyatli sinxronlandi.")
                except Exception as e:
                    logger.warning(f"Fon rasmini sinxronlashda xatolik ({fname}): {e}")

sync_background_images()


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.latest_payload: Dict[str, Any] = {
            "state": "KUTISH (IDLE)",
            "screen_mode": "idle_presentation",
            "sensors": {
                "temperature": 24.0,
                "humidity": 45.0,
                "gas_ppm": 45,
                "gas_detected": False,
            },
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
        dead = []
        for conn in self.active_connections:
            try:
                await conn.send_json(message)
            except Exception:
                dead.append(conn)
        for d in dead:
            self.disconnect(d)


manager = ConnectionManager()
_robot_orchestrator = None


def set_robot_orchestrator(orchestrator):
    global _robot_orchestrator
    _robot_orchestrator = orchestrator


class AskRequest(BaseModel):
    query: str


@app.get("/")
async def root():
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(
            index_file,
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
    return JSONResponse({"status": "running", "robot": "XORAZMIY AI"})


@app.get("/api/backgrounds")
async def get_backgrounds():
    """Frontend slideshow uchun barcha mavjud fon rasmlari ro'yxatini qaytarish."""
    sync_background_images()
    bg_dir = os.path.join(static_dir, "backgrounds")
    images = []
    if os.path.exists(bg_dir):
        for fname in sorted(os.listdir(bg_dir)):
            if fname.lower().endswith((".png", ".jpg", ".jpeg")):
                images.append(f"/static/backgrounds/{fname}")
    if not images:
        images = ["/static/backgrounds/bg_blue.png", "/static/backgrounds/bg_white.png"]
    return JSONResponse({"status": "ok", "images": images})


@app.get("/api/background/{filename}")
async def get_single_background(filename: str):
    """Fon rasmini to'g'ridan-to'g'ri uzatish (kuchsiz kesh bilan)."""
    # 1. ui/static/backgrounds ichidan qidirish
    bg_path = os.path.join(static_dir, "backgrounds", filename)
    if os.path.exists(bg_path):
        return FileResponse(bg_path, headers={"Cache-Control": "no-cache"})
    # 2. Root papkadan qidirish
    root_path = os.path.join(str(config.BASE_DIR), filename)
    if os.path.exists(root_path):
        return FileResponse(root_path, headers={"Cache-Control": "no-cache"})
    return JSONResponse({"status": "error", "message": "Image not found"}, status_code=404)


@app.get("/health")
async def health():
    return {"status": "ok", "robot": "XORAZMIY AI ROBOT"}


@app.get("/api/status")
async def get_status():
    return {
        "status": "online",
        "latest": manager.latest_payload,
        "robot_attached": _robot_orchestrator is not None,
    }


@app.get("/api/camera/stream")
def camera_stream():
    """Jonli kamera video oqimi (MJPEG) - Yengil va barqaror."""
    cam = CameraService.get_instance()

    def _gen():
        try:
            while True:
                frame = cam.get_display_frame()
                if frame is not None and cv2 is not None:
                    ret, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                    if ret:
                        yield (
                            b"--frame\r\n"
                            b"Content-Type: image/jpeg\r\n\r\n"
                            + buffer.tobytes()
                            + b"\r\n"
                        )
                time.sleep(0.06)
        except Exception:
            pass

    return StreamingResponse(
        _gen(), media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/api/camera/snapshot")
def camera_snapshot():
    cam = CameraService.get_instance()
    frame = cam.get_display_frame()
    if frame is not None and cv2 is not None:
        ret, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if ret:
            return Response(content=buffer.tobytes(), media_type="image/jpeg")
    return Response(status_code=404)


@app.post("/api/wake")
async def trigger_wake():
    if _robot_orchestrator and hasattr(_robot_orchestrator, "trigger_wake"):
        _robot_orchestrator.trigger_wake()
        return {"status": "ok", "message": "Wake word triggered"}
    return JSONResponse({"status": "error", "message": "Robot not attached"}, status_code=503)


@app.post("/api/ask")
async def ask_question(req: AskRequest):
    if _robot_orchestrator and hasattr(_robot_orchestrator, "ask_question"):
        threading.Thread(target=_robot_orchestrator.ask_question, args=(req.query,), daemon=True).start()
        return {"status": "ok", "query": req.query}
    return JSONResponse({"status": "error", "message": "Robot not attached"}, status_code=503)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                payload = json.loads(data)
                cmd = payload.get("cmd")
                if cmd == "wake":
                    await trigger_wake()
                elif cmd == "ask":
                    q = payload.get("query", "")
                    if q and _robot_orchestrator:
                        threading.Thread(
                            target=_robot_orchestrator.ask_question,
                            args=(q,),
                            daemon=True,
                        ).start()
            except Exception:
                pass
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)

