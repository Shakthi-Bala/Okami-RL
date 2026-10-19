"""Read-only setup inspection. Never connects a controller or writes game memory."""
import argparse
import dataclasses
import importlib.metadata
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sekirogym.game.memory import SekiroMemory, find_pid, MODULE_BASE, WORLD_CHR_MAN, PLAYER_INS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait", type=float, default=0)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    deadline = time.monotonic() + args.wait
    while True:
        pid = find_pid()
        report = {"pid": pid, "time": time.time()}
        if pid:
            with SekiroMemory(pid=pid) as game:
                me = game.read_player()
                world = game.mem.u64(MODULE_BASE + WORLD_CHR_MAN)
                player_ins = game.mem.u64(world + PLAYER_INS) if world else None
                enemies = [s for c in game.enemies() if (s := game._read_chr(c)) and not s.dead]
                if me:
                    enemies.sort(key=lambda s: (s.x-me.x)**2 + (s.z-me.z)**2)
                report.update(player=dataclasses.asdict(me) if me else None,
                              world=world, player_ins=player_ins,
                              player_header=game._chr_header(player_ins) if player_ins else None,
                              target=game.target_handle(),
                              enemies=[dataclasses.asdict(s) for s in enemies[:12]])
        if report.get("player") or time.monotonic() >= deadline:
            break
        time.sleep(0.5)
    report["packages"] = {}
    for name in ("numpy", "gymnasium", "stable-baselines3", "torch", "vgamepad", "dxcam",
                 "opencv-python", "soundcard", "sounddevice", "imageio-ffmpeg"):
        try:
            report["packages"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            report["packages"][name] = None
    report["ffmpeg"] = shutil.which("ffmpeg")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
