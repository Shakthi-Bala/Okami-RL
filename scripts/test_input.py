"""Check that the virtual controller drives Sekiro, and measure input latency.

Stand still on flat ground (e.g. next to a Sculptor's Idol), then run from the repo root:
    python scripts/test_input.py
Latency = time from the virtual jump press until the player's height (y) starts rising in memory.
"""
import argparse
import ctypes
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sekirogym.game import SekiroMemory  # noqa: E402
from sekirogym.input import Gamepad  # noqa: E402

_user32 = ctypes.WinDLL("user32", use_last_error=True)


def focus_sekiro() -> bool:
    hwnd = _user32.FindWindowW(None, "Sekiro")
    if not hwnd:
        return False
    _user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    return bool(_user32.SetForegroundWindow(hwnd))


def wait_for_rise(game: SekiroMemory, y0: float, timeout_s: float, threshold: float) -> float | None:
    t0 = time.perf_counter()
    while (t := time.perf_counter() - t0) < timeout_s:
        s = game.read_player()
        if s and s.y > y0 + threshold:
            return t
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=8)
    ap.add_argument("--threshold", type=float, default=0.02, help="height rise (game units) that counts as a jump")
    ap.add_argument("--no-focus", action="store_true", help="don't bring the Sekiro window to the front")
    args = ap.parse_args()

    with SekiroMemory() as game, Gamepad() as pad:
        s = game.read_player()
        if s is None:
            sys.exit("Player not in game (menu/loading). Load in and stand still first.")
        if not args.no_focus:
            print("focused Sekiro window:", focus_sekiro())
        time.sleep(1.0)

        latencies = []
        for i in range(args.trials):
            time.sleep(1.5)  # let the previous jump land
            y0 = game.read_player().y
            pad.tap("jump")
            lat = wait_for_rise(game, y0, timeout_s=1.0, threshold=args.threshold)
            print(f"trial {i + 1}: " + (f"{lat * 1000:6.1f} ms" if lat is not None else "no jump detected"))
            if lat is not None:
                latencies.append(lat * 1000)

        print()
        if not latencies:
            print("No response. Check: game window focused, ViGEmBus installed, no menu open.")
            return
        print(f"jumps detected: {len(latencies)}/{args.trials}")
        print(f"latency ms: median {statistics.median(latencies):.1f}, min {min(latencies):.1f}, max {max(latencies):.1f}"
              + (f", stdev {statistics.stdev(latencies):.1f}" if len(latencies) > 1 else ""))


if __name__ == "__main__":
    main()
