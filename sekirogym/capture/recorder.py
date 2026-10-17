"""Rolling screen recorder: keeps the last N seconds of the game window, saves GIFs on demand.

Capture runs in a separate process: dxcam (Desktop Duplication) can crash natively when the display
mode changes, and that must never take down a training run. The parent restarts the child if it dies.
"""
from __future__ import annotations

import ctypes
import multiprocessing as mp
import queue
import subprocess
import tempfile
import time
from pathlib import Path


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
    if r.r <= 0 or r.b <= 0:
        return None
    return pt[0], pt[1], pt[0] + r.r, pt[1] + r.b


def _encode_gif(frames, fps: int, path: Path, caption: str) -> None:
    import cv2
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(frames):
            if caption:
                f = f.copy()
                cv2.rectangle(f, (0, f.shape[0] - 24), (f.shape[1], f.shape[0]), (20, 20, 19), -1)
                cv2.putText(f, caption, (8, f.shape[0] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (236, 239, 240), 1, cv2.LINE_AA)
            cv2.imwrite(f"{tmp}/f{i:04d}.png", f)
        pal = f"{tmp}/pal.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", f"{tmp}/f%04d.png",
                        "-vf", "hqdn3d=3:3:8:8,palettegen=max_colors=96:stats_mode=diff", pal], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", f"{tmp}/f%04d.png",
                        "-i", pal, "-lavfi", "[0:v]hqdn3d=3:3:8:8[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle",
                        "-loop", "0", str(path)], check=True)


def _capture_loop(cmds: mp.Queue, results: mp.Queue, seconds: float, fps: int, width: int) -> None:
    import collections
    import cv2
    import dxcam
    frames = collections.deque(maxlen=int(seconds * fps))
    cam, region, period = None, None, 1.0 / fps
    while True:
        t0 = time.perf_counter()
        try:
            cmd = cmds.get_nowait()
        except queue.Empty:
            cmd = None
        if cmd is not None:
            if cmd[0] == "stop":
                return
            _, path, caption, secs = cmd
            fs = list(frames)[-int(secs * fps):] if secs else list(frames)
            try:
                if len(fs) >= 5:
                    _encode_gif(fs, fps, Path(path), caption)
                    results.put(path)
                else:
                    results.put(None)
            except Exception:
                results.put(None)
        try:
            if cam is None:
                region = sekiro_region()
                if region is None:
                    time.sleep(1.0)
                    continue
                cam = dxcam.create(output_color="BGR")
            frame = cam.grab(region=region)
            if frame is not None:
                h = int(frame.shape[0] * width / frame.shape[1])
                frames.append(cv2.resize(frame, (width, h), interpolation=cv2.INTER_AREA))
        except Exception:
            cam = None
            time.sleep(1.0)
        time.sleep(max(0.0, period - (time.perf_counter() - t0)))


class RollingRecorder:
    def __init__(self, seconds: float = 8.0, fps: int = 15, width: int = 480):
        self.args = (seconds, fps, width)
        self._start()

    def _start(self) -> None:
        ctx = mp.get_context("spawn")
        self.cmds, self.results = ctx.Queue(), ctx.Queue()
        self.proc = ctx.Process(target=_capture_loop, args=(self.cmds, self.results, *self.args), daemon=True)
        self.proc.start()

    def _ensure_alive(self) -> None:
        if not self.proc.is_alive():
            self._start()

    def save_gif(self, path: str | Path, caption: str = "", seconds: float | None = None,
                 timeout: float = 120.0) -> Path | None:
        """Ask the capture process to write a GIF of the buffered frames; waits for it to finish."""
        self._ensure_alive()
        self.cmds.put(("save", str(path), caption, seconds))
        try:
            out = self.results.get(timeout=timeout)
        except queue.Empty:
            return None
        finally:
            self._ensure_alive()  # a native crash mid-save leaves a fresh recorder behind
        return Path(out) if out else None

    def close(self) -> None:
        try:
            self.cmds.put(("stop",))
            self.proc.join(timeout=3)
        finally:
            if self.proc.is_alive():
                self.proc.terminate()
