"""XORAZMIY AI ROBOT - CAMERA SERVICE (`services/camera_service.py`)

ARCHITECTURE.md Section 1 va 5 talablariga muvofiq:
- Raspberry Pi Camera (Picamera2 apparat drayveri orqali 640x480 BGR888, 0% CPU)
- UVC USB kamera zaxira fallback
- Kadrni tezkor olish va Base64 JPEG ga o'girish
- Ko'krak ekrani uchun kiber HUD ramkali display kadri
"""

from __future__ import annotations

import base64
import contextlib
import logging
import os
import sys
import threading
import time
from typing import Optional, Tuple

# Debian Bookworm dist-packages yo'li (.venv ichida Picamera2 ni yuklash uchun)
for dist_path in [
    "/usr/lib/python3/dist-packages",
    "/usr/local/lib/python3/dist-packages",
]:
    if dist_path not in sys.path and os.path.isdir(dist_path):
        sys.path.append(dist_path)

os.environ["OPENCV_LOG_LEVEL"] = "OFF"
os.environ["OPENCV_VIDEOIO_DEBUG"] = "0"


@contextlib.contextmanager
def suppress_c_stderr():
    try:
        null_fd = os.open(os.devnull, os.O_WRONLY)
        save_fd = os.dup(2)
        os.dup2(null_fd, 2)
        os.close(null_fd)
        yield
    except Exception:
        yield
    finally:
        try:
            os.dup2(save_fd, 2)
            os.close(save_fd)
        except Exception:
            pass


try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None

logger = logging.getLogger("CameraService")


class CameraService:
    """Kameradan tezkor va yengil surat olish servisi."""

    _instance: Optional[CameraService] = None

    @classmethod
    def get_instance(cls) -> CameraService:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, resolution: Tuple[int, int] = (640, 480)):
        self.resolution = resolution
        self.backend = "none"
        self.sensor_name = "Noma'lum"
        self.picam2 = None
        self.cap = None
        self._lock = threading.Lock()

        self._init_camera()

    @property
    def is_real_camera(self) -> bool:
        return self.backend in ["picamera2", "opencv_uvc", "opencv_generic"]

    def _init_camera(self):
        # 1. Picamera2 (RPi 5 rasmiy CSI kamerasi)
        if self._init_picamera2():
            return

        # 2. Linux USB UVC kamerasi
        if self._init_linux_usb():
            return

        # 3. OpenCV umumiy veb-kamera
        if self._init_opencv_standard():
            return

        self.backend = "simulation"
        self.sensor_name = "Virtual HUD Simulyator"
        logger.info("ℹ️ Kamera apparati topilmadi. Simulyatsiya rejimi faol.")

    def _init_picamera2(self) -> bool:
        try:
            from picamera2 import Picamera2

            picam2 = Picamera2()
            config = picam2.create_preview_configuration(
                main={"size": self.resolution, "format": "BGR888"}
            )
            picam2.configure(config)
            picam2.start()

            time.sleep(0.1)
            test_frame = picam2.capture_array()
            if test_frame is not None and test_frame.size > 0:
                self.picam2 = picam2
                self.backend = "picamera2"
                self.sensor_name = "Raspberry Pi CSI (Sony IMX500 / Picamera2)"
                logger.info(f"✅ [KAMERA] Picamera2 CSI kamera ulandi ({self.resolution[0]}x{self.resolution[1]}).")
                return True
            else:
                picam2.close()
        except Exception as e:
            logger.debug(f"Picamera2 ochilmadi: {e}")
            if "picam2" in locals():
                try:
                    picam2.close()
                except Exception:
                    pass
        return False

    def _init_linux_usb(self) -> bool:
        if os.name == "nt" or cv2 is None:
            return False

        by_id_dir = "/dev/v4l/by-id"
        candidates = []
        if os.path.isdir(by_id_dir):
            try:
                for entry in sorted(os.listdir(by_id_dir)):
                    if "index0" in entry or "video" in entry:
                        real_p = os.path.realpath(os.path.join(by_id_dir, entry))
                        candidates.append(real_p)
            except Exception:
                pass

        for dev_path in candidates:
            with suppress_c_stderr():
                try:
                    cap = cv2.VideoCapture(dev_path, cv2.CAP_V4L2)
                    if cap and cap.isOpened():
                        ret, frame = cap.read()
                        if ret and frame is not None:
                            self.cap = cap
                            self.backend = "opencv_uvc"
                            self.sensor_name = f"USB UVC ({dev_path})"
                            logger.info(f"✅ [KAMERA] USB UVC kamera ochildi: {self.sensor_name}")
                            return True
                        cap.release()
                except Exception:
                    pass
        return False

    def _init_opencv_standard(self) -> bool:
        if cv2 is None:
            return False
        for idx in [0, 1]:
            with suppress_c_stderr():
                try:
                    cap = cv2.VideoCapture(idx)
                    if cap and cap.isOpened():
                        ret, frame = cap.read()
                        if ret and frame is not None:
                            self.cap = cap
                            self.backend = "opencv_generic"
                            self.sensor_name = f"Veb-kamera (Index {idx})"
                            logger.info(f"✅ [KAMERA] Veb-kamera ochildi: {self.sensor_name}")
                            return True
                        cap.release()
                except Exception:
                    pass
        return False

    def capture_frame(self) -> Optional[np.ndarray]:
        """Eng yangi kamera kadrini BGR numpy array sifatida olish."""
        with self._lock:
            # 1. Picamera2
            if self.picam2 is not None:
                try:
                    return self.picam2.capture_array()
                except Exception as e:
                    logger.debug(f"Picamera2 capture xatosi: {e}")
                    return None

            # 2. OpenCV VideoCapture
            if self.cap is not None and self.cap.isOpened():
                ret, frame = self.cap.read()
                if ret and frame is not None and frame.size > 0:
                    return frame
                return None

            return None

    def capture_base64_jpeg(self, quality: int = 75, resize_to: Tuple[int, int] = (640, 480)) -> Optional[str]:
        """Kamera kadrini olib, Base64 JPEG data URL formatida qaytarish."""
        frame = self.capture_frame()
        if frame is None:
            # Simulyatsiya kadri
            frame = self.get_display_frame()

        if frame is None or cv2 is None:
            return None

        if resize_to and (frame.shape[1], frame.shape[0]) != resize_to:
            frame = cv2.resize(frame, resize_to)

        ret, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not ret:
            return None

        b64 = base64.b64encode(buffer).decode("utf-8")
        return f"data:image/jpeg;base64,{b64}"

    def get_display_frame(self) -> np.ndarray:
        """Ko'krak ekrani va video stream uchun kibernetik HUD overlayli kadr."""
        frame = self.capture_frame()
        now_str = time.strftime("%H:%M:%S")

        if frame is not None and cv2 is not None:
            disp = frame.copy()
            h, w = disp.shape[:2]
            cv2.rectangle(disp, (15, 15), (w - 15, h - 15), (0, 240, 255), 1)
            cv2.putText(
                disp,
                f"AI CAM [{self.sensor_name}] | ACTIVE FEED | {now_str}",
                (25, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 240, 255),
                2,
            )
            return disp

        # Simulyatsiya kadri
        h, w = 360, 480
        if np is None or cv2 is None:
            return None

        sim = np.zeros((h, w, 3), dtype=np.uint8)
        sim[:] = (20, 15, 10)
        for gx in range(0, w, 40):
            cv2.line(sim, (gx, 0), (gx, h), (35, 25, 20), 1)
        for gy in range(0, h, 40):
            cv2.line(sim, (0, gy), (w, gy), (35, 25, 20), 1)

        cx, cy = w // 2, h // 2
        cv2.circle(sim, (cx, cy), 50, (0, 240, 255), 1)
        cv2.circle(sim, (cx, cy), 6, (0, 255, 128), -1)
        cv2.line(sim, (cx - 70, cy), (cx + 70, cy), (0, 240, 255), 1)
        cv2.line(sim, (cx, cy - 70), (cx, cy + 70), (0, 240, 255), 1)

        cv2.putText(
            sim,
            f"AI VISION HUD | VIRTUAL MOCK | {now_str}",
            (15, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 240, 255),
            1,
        )
        return sim

    def release(self):
        with self._lock:
            if self.picam2:
                try:
                    self.picam2.stop()
                    self.picam2.close()
                except Exception:
                    pass
                self.picam2 = None
            if self.cap:
                try:
                    self.cap.release()
                except Exception:
                    pass
                self.cap = None
        logger.info("Kamera servisi resurslari tozalandi.")

