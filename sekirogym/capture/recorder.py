"""Rolling screen recorder: keeps the last N seconds of the game window, saves GIFs on demand."""
from __future__ import annotations

import collections
import ctypes
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import cv2
import dxcam


class _Rect(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


def sekiro_region() -> tuple[int, int, int, int] | None:
    u = ctypes.WinDLL("user32")
    hwnd = u.FindWindowW(None, "Sekiro")
    if not hwnd or u.IsIconic(hwnd):
        return None
    r = _Rect()
    u.GetClientRect(hwnd, ctypes.byref(r))
    pt = (ctypes.c_long * 2)(0, 0)
    u.ClientToScreen(hwnd, pt)
    return pt[0], pt[1], pt[0] + r.r, pt[1] + r.b


class RollingRecorder:
    def __init__(self, seconds: float = 8.0, fps: int = 15, width: int = 480):
        self.fps, self.width = fps, width
        self.frames: collections.deque = collections.deque(maxlen=int(seconds * fps))
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._cam = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        period = 1.0 / self.fps
        while not self._stop.is_set():
            t0 = time.perf_counter()
            try:
                if self._cam is None:
                    region = sekiro_region()
                    if region is None:
                        time.sleep(1.0)
                        continue
                    self._cam = dxcam.create(output_color="BGR")
                    self._region = region
                frame = self._cam.grab(region=self._region)
                if frame is not None:
                    h = int(frame.shape[0] * self.width / frame.shape[1])
                    small = cv2.resize(frame, (self.width, h), interpolation=cv2.INTER_AREA)
                    with self._lock:
                        self.frames.append(small)
            except Exception:
                self._cam = None
                time.sleep(1.0)
            time.sleep(max(0.0, period - (time.perf_counter() - t0)))

    def save_gif(self, path: str | Path, caption: str = "", seconds: float | None = None) -> Path | None:
        with self._lock:
            frames = list(self.frames)
        if seconds:
            frames = frames[-int(seconds * self.fps):]
        if len(frames) < 5:
            return None
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            for i, f in enumerate(frames):
                if caption:
                    f = f.copy()
                    cv2.rectangle(f, (0, f.shape[0] - 24), (f.shape[1], f.shape[0]), (20, 20, 19), -1)
                    cv2.putText(f, caption, (8, f.shape[0] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (236, 239, 240), 1, cv2.LINE_AA)
                cv2.imwrite(f"{tmp}/f{i:04d}.png", f)
            pal = f"{tmp}/pal.png"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(self.fps), "-i", f"{tmp}/f%04d.png",
                            "-vf", "hqdn3d=3:3:8:8,palettegen=max_colors=96:stats_mode=diff", pal], check=True)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(self.fps), "-i", f"{tmp}/f%04d.png",
                            "-i", pal, "-lavfi", "[0:v]hqdn3d=3:3:8:8[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle",
                            "-loop", "0", str(path)], check=True)
        return path

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)
