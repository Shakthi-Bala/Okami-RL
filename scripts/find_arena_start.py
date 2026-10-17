"""Find a player start position next to a boss with solid ground and a clear path (no wall in between).

    python scripts/find_arena_start.py yamauchi
For candidate points on a ring around the boss's home, teleport there and check:
  ground  - the player doesn't fall (height stays near the boss's platform)
  reach   - stepping toward the boss actually closes the distance
  lock    - lock-on picks the boss
"""
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sekirogym.envs import SoldierEnv  # noqa: E402


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "yamauchi"
    env = SoldierEnv(target=target, seed=0)
    g, pad = env.game, env.pad
    results = []
    try:
        env._focus(); env._wait_in_game()
        pad.tap("jump"); time.sleep(1.2)  # first input after connecting is dropped
        hx, hy, hz = env.home
        for radius in (3.5, 5.0):
            for deg in range(0, 360, 45):
                me = env._wait_in_game()
                cands = env._soldiers()
                if not cands:
                    print("boss not found"); break
                ins, boss = cands[0]
                for c in g.enemies():  # isolate
                    o = g._read_chr(c)
                    if o and c != ins and o.hp > 0 and ((o.x - hx) ** 2 + (o.z - hz) ** 2) ** 0.5 < 30:
                        g.set_hp_posture(c, hp=0)
                if g.target_handle() is not None:
                    pad.tap("lock_on"); time.sleep(0.3)
                g.set_position(ins, hx, hy, hz)
                g.set_hp_posture(ins, boss.hp_max, boss.posture_max)
                g.set_hp_posture(g.player_ins(), me.hp_max, me.posture_max)
                x, z = hx + radius * math.cos(math.radians(deg)), hz + radius * math.sin(math.radians(deg))
                g.set_player_position(x, hy + 0.3, z)
                ys = []
                for _ in range(10):
                    time.sleep(0.2)
                    p = g.read_player()
                    ys.append(p.y if p else -999)
                p = g.read_player()
                ground = p is not None and min(ys) > hy - 1.5 and math.hypot(p.x - x, p.z - z) < 2.0
                reach = lock = False
                d0 = d1 = float("nan")
                if ground:
                    b = g._read_chr(ins)
                    d0 = math.hypot(p.x - b.x, p.z - b.z)
                    env._face(b.x, b.z)
                    p2, b2 = g.read_player(), g._read_chr(ins)
                    d1 = math.hypot(p2.x - b2.x, p2.z - b2.z)
                    reach = d1 < d0 - 0.4 or d1 < 2.0
                    pad.press("lock_on"); time.sleep(0.12); pad.release("lock_on"); time.sleep(0.45)
                    lock = g.target_handle() == boss.handle
                row = (radius, deg, round(x, 2), round(hy + 0.3, 2), round(z, 2), ground, reach, lock, round(d0, 1), round(d1, 1))
                results.append(row)
                print(f"r={radius} deg={deg:3d} pos=({x:.1f},{hy + 0.3:.1f},{z:.1f})  ground={ground}  reach={reach} "
                      f"(dist {d0:.1f} -> {d1:.1f})  lock={lock}", flush=True)
    finally:
        pad.release_all(); env.close()
    good = [r for r in results if r[5] and r[6] and r[7]]
    print("\nGOOD STARTS (ground + reach + lock):")
    for r in good:
        print(f"  {r[2:5]}  (radius {r[0]}, {r[1]} deg)")
    if not good:
        print("  none")


if __name__ == "__main__":
    main()
