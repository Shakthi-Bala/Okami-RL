"""Print live player state at a fixed rate. Run from the repo root: python scripts/read_state.py"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sekirogym.game import SekiroMemory  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hz", type=float, default=20.0)
    ap.add_argument("--seconds", type=float, default=0, help="0 = run until Ctrl+C")
    ap.add_argument("--changes-only", action="store_true", help="print only when HP/posture change")
    args = ap.parse_args()

    dt = 1.0 / args.hz
    with SekiroMemory() as game:
        t0 = t_next = time.perf_counter()
        prev = "unset"
        while not args.seconds or time.perf_counter() - t0 < args.seconds:
            s = game.read_player()
            e = game.read_target() if s else None
            key = None if s is None else (s.hp, s.posture, e and (e.handle, e.hp, e.posture))
            if not args.changes_only or key != prev:
                t = time.perf_counter() - t0
                if s is None:
                    print(f"{t:8.2f}s  no player (menu / loading)")
                else:
                    target = (f"  | target {e.handle:#x} hp={e.hp:5d}/{e.hp_max}  posture={e.posture:4d}/{e.posture_max}"
                              if e else "  | no lock-on")
                    print(f"{t:8.2f}s  hp={s.hp:4d}/{s.hp_max}  posture={s.posture:4d}/{s.posture_max}"
                          f"  pos=({s.x:8.2f}, {s.y:7.2f}, {s.z:8.2f}){'  DEAD' if s.dead else ''}{target}")
                prev = key
            t_next += dt
            sleep = t_next - time.perf_counter()
            if sleep > 0:
                time.sleep(sleep)
            else:
                t_next = time.perf_counter()  # fell behind; don't burst to catch up


if __name__ == "__main__":
    main()
