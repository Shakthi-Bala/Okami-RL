"""Real boss fight with a trained policy: no emulated lives, no refills. Lands real deathblows. Records video.

    python -u scripts/defeat_boss.py --run ppo_yamauchi_2lives_v1 --target yamauchi --out recordings/yamauchi_defeat
WARNING: the final deathblow kills a mini-boss permanently in the save file (back up the save first).

The trained policy controls the fight. Training never allowed a real deathblow (the env refilled the boss at the
posture break), so one scripted rule is added: while the boss's posture is broken, press attack (= deathblow).
"""
import argparse
import pickle
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from stable_baselines3 import PPO  # noqa: E402

from sekirogym.envs import SoldierEnv  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="ppo_yamauchi_2lives_v1")
    ap.add_argument("--target", default="yamauchi")
    ap.add_argument("--out", default="recordings/yamauchi_defeat")
    ap.add_argument("--attempts", type=int, default=5)
    ap.add_argument("--fight-seconds", type=float, default=240.0)
    args = ap.parse_args()
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    stop = out.with_suffix(".stop")
    stop.unlink(missing_ok=True)

    model = PPO.load(ROOT / "runs" / args.run / "latest.zip", device="cpu")
    env = SoldierEnv(target=args.target, max_seconds=args.fight_seconds)
    g = env.game
    cap = subprocess.Popen([sys.executable, "-u", str(ROOT / "scripts" / "capture_video.py"),
                            str(out.with_suffix(".mp4")), str(stop), "30"], cwd=ROOT)
    states, events = [], []

    def log(msg):
        events.append((time.time(), msg))
        print(f"[fight] {msg}", flush=True)

    defeated = False
    try:
        time.sleep(3.0)
        for attempt in range(1, args.attempts + 1):
            obs, _ = env.reset()
            log(f"attempt {attempt}: duel started (both at full HP/posture, boss life 1)")
            env.life, deathblows, t0 = 1, 0, time.time()
            in_deathblow_until = 0.0
            while time.time() - t0 < args.fight_seconds:
                cur = env._read()
                me, tg = cur[0], cur[1]
                states.append({"t": time.time(), "me": me, "target": tg,
                               "attack": tg.action_id if tg and tg.attacking else None, "life": env.life})
                if me is None or me.dead:
                    log("player died: attempt failed")
                    break
                if tg is None or tg.dead or tg.hp <= 0:
                    if deathblows >= 2 or env.life == 2:
                        log(f"BOSS DEFEATED in {time.time() - t0:.1f}s (attempt {attempt})")
                        defeated = True
                    else:
                        log("target lost")
                    break
                if tg.posture <= 0 and time.time() > in_deathblow_until:
                    env.pad.release_all()
                    if ((me.x - tg.x) ** 2 + (me.z - tg.z) ** 2) ** 0.5 > 1.8:  # close in (lock-on: forward = toward)
                        env.pad.move(0.0, 1.0); time.sleep(0.35); env.pad.move(0.0, 0.0)
                    env.pad.tap("attack")  # posture broken: deathblow
                    deathblows += 1
                    in_deathblow_until = time.time() + 2.5
                    log(f"posture broken on life {env.life}: deathblow input #{deathblows}")
                elif time.time() > in_deathblow_until:
                    if tg.hp <= 1 and env.life == 1:
                        pass  # between lives: wait for the second life to rise
                    else:
                        action, _ = model.predict(env._obs(cur), deterministic=True)
                        env._apply(int(action))
                        env.last_action = int(action)
                if env.life == 1 and deathblows >= 1 and tg.hp >= 0.9 * tg.hp_max and time.time() > in_deathblow_until:
                    env.life = 2
                    log("second life started")
                time.sleep(env.dt)
            if defeated:
                env.pad.release_all()
                time.sleep(10.0)  # capture the aftermath (boss defeated text, drop)
                break
            env.pad.release_all()
            time.sleep(3.0)
    finally:
        env.pad.release_all()
        stop.write_text("stop")
        cap.wait(timeout=60)
        env.close()
        pickle.dump({"states": states, "events": events}, open(out.with_suffix(".pkl"), "wb"))
    print(f"[fight] done: defeated={defeated}, video {out.with_suffix('.mp4')}", flush=True)


if __name__ == "__main__":
    main()
