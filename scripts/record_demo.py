"""Record gameplay video plus a per-frame memory readout while the soldier bot plays.

Run from the repo root (physical controller unplugged):
    python scripts/record_demo.py recordings/demo 90
Writes <out>.mp4 (game window, 30 FPS) and <out>.pkl (per-frame state for overlays).
"""
import ctypes
import pickle
import subprocess
import sys
import time
from pathlib import Path

import cv2
import dxcam

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sekirogym.game import SekiroMemory  # noqa: E402

FPS = 30


class _Rect(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


def game_region() -> tuple[int, int, int, int]:
    u = ctypes.WinDLL("user32")
    hwnd = u.FindWindowW(None, "Sekiro")
    if not hwnd:
        sys.exit("Sekiro window not found")
    for _ in range(20):  # restoring a minimized game can take a few seconds
        u.ShowWindow(hwnd, 9)
        u.SetForegroundWindow(hwnd)
        time.sleep(0.5)
        if not u.IsIconic(hwnd):
            break
    else:
        sys.exit("could not restore the Sekiro window")
    time.sleep(1.0)
    r = _Rect()
    u.GetClientRect(hwnd, ctypes.byref(r))
    pt = (ctypes.c_long * 2)(0, 0)
    u.ClientToScreen(hwnd, pt)
    return pt[0], pt[1], pt[0] + r.r, pt[1] + r.b


def nearby_attacking(game: SekiroMemory, me, radius: float = 4.5) -> int | None:
    """Action ID of the nearest attacking enemy within radius (via the lock-on target), else None."""
    t = game.read_target()
    if t and t.attacking and ((t.x - me.x) ** 2 + (t.z - me.z) ** 2) ** 0.5 < radius:
        return t.action_id
    return None


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "recordings/demo")
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 90
    out.parent.mkdir(parents=True, exist_ok=True)

    region = game_region()
    w, h = region[2] - region[0], region[3] - region[1]
    print(f"capturing region {region} ({w}x{h})", flush=True)

    bot = subprocess.Popen([sys.executable, "-u", str(ROOT / "scripts" / "soldier_bot.py"),
                            str(out.with_suffix(".bot.pkl")), str(seconds + 5)], cwd=ROOT)
    time.sleep(4.0)  # let the bot connect its controller and teleport

    cam = dxcam.create(output_color="BGR")
    cam.start(region=region, target_fps=FPS)
    writer = cv2.VideoWriter(str(out.with_suffix(".mp4")), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (w, h))
    states = []
    game = SekiroMemory()
    t0 = time.perf_counter()
    try:
        while time.perf_counter() - t0 < seconds:
            frame = cam.get_latest_frame()
            me = game.read_player()
            tgt = game.read_target() if me else None
            states.append({"t": time.perf_counter() - t0, "me": me, "target": tgt,
                           "attack": nearby_attacking(game, me) if me else None})
            writer.write(frame)
    finally:
        cam.stop()
        writer.release()
        bot.wait()
    pickle.dump({"fps": FPS, "size": (w, h), "states": states}, open(out.with_suffix(".pkl"), "wb"))
    print(f"wrote {len(states)} frames -> {out.with_suffix('.mp4')}", flush=True)


if __name__ == "__main__":
    main()
