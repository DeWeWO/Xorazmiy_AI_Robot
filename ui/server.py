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
import subprocess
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
    """Loyiha root papkasi va ui/static/backgrounds dagi fon rasmlarini sinxronlash va tozalash."""
    bg_dir = os.path.join(static_dir, "backgrounds")
    os.makedirs(bg_dir, exist_ok=True)
    base_dir = str(config.BASE_DIR)

    # Eski keraksiz fon rasmlarini tozalash (faqat bg_aliustoz.jpg qoldiriladi)
    obsolete_files = ["bg_blue.png", "bg_white.png", "xorazmiy_ai_blue.png", "xorazmiy_ai_white.png"]
    for obs in obsolete_files:
        for folder in [base_dir, bg_dir]:
            p = os.path.join(folder, obs)
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass

    # Faqat bg_aliustoz.jpg asosiy fon rasmini sinxronlash
    src = os.path.join(base_dir, "bg_aliustoz.jpg")
    dst = os.path.join(bg_dir, "bg_aliustoz.jpg")
    if os.path.exists(src):
        try:
            if not os.path.exists(dst) or os.path.getsize(src) != os.path.getsize(dst):
                shutil.copy2(src, dst)
                logger.info("🖼️ [BG SYNC] 'bg_aliustoz.jpg' muvaffaqiyatli sinxronlandi.")
        except Exception as e:
            logger.warning(f"Fon rasmini sinxronlashda xatolik: {e}")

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
    """Frontend slideshow uchun barcha mavjud fon rasmlari ro'yxatini qaytarish (faqat bg_aliustoz.jpg)."""
    sync_background_images()
    bg_dir = os.path.join(static_dir, "backgrounds")
    images = []
    if os.path.exists(bg_dir):
        for fname in sorted(os.listdir(bg_dir)):
            if fname.lower().endswith((".png", ".jpg", ".jpeg")):
                images.append(f"/static/backgrounds/{fname}")
    if not images:
        images = ["/static/backgrounds/bg_aliustoz.jpg"]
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


class EyeCommandRequest(BaseModel):
    emotion: Optional[str] = None
    style: Optional[str] = None


@app.post("/api/eyes/set")
async def set_eyes_state(req: EyeCommandRequest):
    """ESP32-S3 ko'z platasiga holat (emotion) yoki uslub (style) o'rnatish."""
    if _robot_orchestrator and hasattr(_robot_orchestrator, "eyes") and _robot_orchestrator.eyes:
        res = {}
        if req.emotion:
            res["emotion"] = _robot_orchestrator.eyes.set_emotion(req.emotion)
        if req.style:
            res["style"] = _robot_orchestrator.eyes.set_style(req.style)
        return {"status": "ok", "result": res}
    return JSONResponse({"status": "error", "message": "Ko'z platasi ulanmagan"}, status_code=503)


class WifiConnectRequest(BaseModel):
    ssid: str
    password: str = ""


@app.post("/api/system/minimize")
async def system_minimize():
    """Oynani kichraytirish (Desktop ga chiqish uchun)."""
    if os.name != "nt":
        env = os.environ.copy()
        if "DISPLAY" not in env and "WAYLAND_DISPLAY" not in env:
            env["DISPLAY"] = ":0"

        # 1. xdotool orqali chromium oynasini minimize qilish
        try:
            subprocess.run(
                ["xdotool", "search", "--onlyvisible", "--class", "chromium", "windowminimize"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1,
            )
        except Exception:
            pass

        # 2. wmctrl orqali zaxira minimize
        try:
            subprocess.run(
                ["wmctrl", "-r", ":ACTIVE:", "-b", "add,hidden"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1,
            )
        except Exception:
            pass

        # 3. Super/Windows tugmasi orqali panelni ochish
        try:
            subprocess.run(
                ["xdotool", "key", "Super_L"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1,
            )
        except Exception:
            pass

    return {"status": "ok", "message": "Window minimize triggered"}


@app.get("/api/system/wifi/status")
async def get_wifi_status():
    """Joriy WiFi ulanish holati va IP manzilini tekshirish."""
    status = {
        "connected": False,
        "ssid": "",
        "ip": "",
        "signal": 0,
    }
    if os.name == "nt":
        status["ip"] = "127.0.0.1"
        status["connected"] = True
        status["ssid"] = "Lokal Tarmoq"
        return status

    try:
        # 1. IP manzilni aniqlash
        ip_out = subprocess.check_output(["hostname", "-I"], text=True, timeout=1).strip()
        if ip_out:
            status["ip"] = ip_out.split()[0]

        # 2. Faol WiFi SSID ni aniqlash (nmcli)
        nm_out = subprocess.check_output(
            ["nmcli", "-t", "-f", "active,ssid,signal", "dev", "wifi"],
            text=True,
            timeout=2,
        )
        for line in nm_out.splitlines():
            parts = line.split(":")
            if parts and parts[0] == "yes" and len(parts) >= 2:
                status["connected"] = True
                status["ssid"] = parts[1]
                if len(parts) >= 3 and parts[2].isdigit():
                    status["signal"] = int(parts[2])
                break
    except Exception:
        pass

    if not status["connected"]:
        try:
            iw_out = subprocess.check_output(["iwgetid", "-r"], text=True, timeout=1).strip()
            if iw_out:
                status["connected"] = True
                status["ssid"] = iw_out
        except Exception:
            pass

    return status


@app.get("/api/system/wifi/scan")
async def scan_wifi_networks():
    """Atrofdagi mavjud WiFi tarmoqlarini qidirish."""
    networks = []
    if os.name == "nt":
        return {"networks": [{"ssid": "Xorazmiy_School_5G", "signal": 95, "security": "WPA2"}]}

    try:
        out = subprocess.check_output(
            ["nmcli", "-t", "-f", "ssid,signal,security", "dev", "wifi", "list", "--rescan", "yes"],
            text=True,
            timeout=6,
        )
        seen = set()
        for line in out.splitlines():
            parts = line.split(":")
            if len(parts) >= 2:
                ssid = parts[0].strip()
                if ssid and ssid not in seen:
                    seen.add(ssid)
                    sig = int(parts[1]) if parts[1].isdigit() else 50
                    sec = parts[2] if len(parts) > 2 else "Ochiq"
                    networks.append({"ssid": ssid, "signal": sig, "security": sec})
    except Exception as e:
        logger.warning(f"WiFi scan xatosi: {e}")

    return {"networks": networks}


@app.post("/api/system/wifi/connect")
async def connect_wifi(req: WifiConnectRequest):
    """Yangi WiFi tarmog'iga ulanish."""
    if not req.ssid:
        return JSONResponse({"status": "error", "message": "SSID ko'rsatilmadi"}, status_code=400)

    if os.name == "nt":
        return {"status": "ok", "message": f"'{req.ssid}' tarmog'iga ulandi (Mock)."}

    try:
        cmd = ["nmcli", "dev", "wifi", "connect", req.ssid]
        if req.password:
            cmd.extend(["password", req.password])
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if res.returncode == 0:
            return {"status": "ok", "message": f"'{req.ssid}' tarmog'iga muvaffaqiyatli ulandi!"}
        else:
            err_msg = res.stderr.strip() or res.stdout.strip() or "Ulanishda xatolik yuz berdi"
            return JSONResponse({"status": "error", "message": err_msg}, status_code=400)
    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)}, status_code=500)


@app.post("/api/system/wifi/open-gui")
async def open_network_gui():
    """Raspberry Pi ish stolida tarmoq sozlamalari oynasini ochish."""
    if os.name != "nt":
        env = os.environ.copy()
        if "DISPLAY" not in env and "WAYLAND_DISPLAY" not in env:
            env["DISPLAY"] = ":0"
        try:
            subprocess.Popen(["nm-connection-editor"], env=env)
            return {"status": "ok", "message": "Desktop tarmoq sozlamalari ochildi"}
        except Exception:
            pass
        try:
            subprocess.Popen(["xdotool", "key", "Super_L"], env=env)
            return {"status": "ok", "message": "Menyu ochildi"}
        except Exception:
            pass
    return {"status": "ok"}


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
                elif cmd == "eye_emotion":
                    em = payload.get("emotion", "idle")
                    if _robot_orchestrator and hasattr(_robot_orchestrator, "eyes") and _robot_orchestrator.eyes:
                        _robot_orchestrator.eyes.set_emotion(em)
                elif cmd == "eye_style":
                    st = payload.get("style", "cyber")
                    if _robot_orchestrator and hasattr(_robot_orchestrator, "eyes") and _robot_orchestrator.eyes:
                        _robot_orchestrator.eyes.set_style(st)
            except Exception:
                pass
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)

