"""Evaluate a frozen PPO policy: N episodes, no learning; stats + win GIFs to runs/<run>/eval and Discord.

    python -u scripts/evaluate.py --run ppo_yamauchi_2lives_v1 --target yamauchi --episodes 30 --max-seconds 90
"""
import argparse
import collections
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from stable_baselines3 import PPO  # noqa: E402

from sekirogym.capture import RollingRecorder  # noqa: E402
from sekirogym.envs import SoldierEnv  # noqa: E402
from sekirogym.utils import notify  # noqa: E402


def main() -> None:
    import faulthandler
    faulthandler.dump_traceback_later(300, repeat=True)  # if an episode stalls, print where every 5 min
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--target", default="yamauchi")
    ap.add_argument("--episodes", type=int, default=30)
    ap.add_argument("--max-seconds", type=float, default=90.0)
    ap.add_argument("--stochastic", action="store_true", help="sample actions instead of taking the argmax")
    ap.add_argument("--gifs", type=int, default=3, help="save GIFs of the first N wins")
    args = ap.parse_args()

    run_dir = ROOT / "runs" / args.run
    out = run_dir / "eval"
    out.mkdir(parents=True, exist_ok=True)
    rec = RollingRecorder(seconds=10.0, fps=15, width=480)
    env = SoldierEnv(target=args.target, max_seconds=args.max_seconds)
    model = PPO.load(run_dir / "latest.zip", device="cpu")
    episodes, gifs = [], []
    try:
        for ep in range(args.episodes):
            obs, _ = env.reset()
            done = False
            while not done:
                action, _ = model.predict(obs, deterministic=not args.stochastic)
                obs, _, term, trunc, info = env.step(action)
                done = term or trunc
            row = {k: info.get(k) for k in ("result", "ep_return", "ep_seconds", "lives_taken")}
            faulthandler.dump_traceback_later(300, repeat=True)  # reset the stall timer after each episode
            episodes.append(row)
            print(f"[eval] ep {ep + 1}/{args.episodes}: {row['result']:<9s} lives {row['lives_taken']}  "
                  f"return {row['ep_return']:+.2f}  {row['ep_seconds']:.1f}s", flush=True)
            if row["result"] == "win" and len(gifs) < args.gifs:
                g = rec.save_gif(out / f"eval_win_{len(gifs) + 1}.gif",
                                 caption=f"Frozen PPO policy - full 2-life win vs Yamauchi - {row['ep_seconds']:.0f}s")
                if g:
                    gifs.append(g)
    finally:
        env.close()
        rec.close()

    n = len(episodes)
    res = collections.Counter(e["result"] for e in episodes)
    summary = {
        "run": args.run, "target": args.target, "episodes": n, "policy": "stochastic" if args.stochastic else "deterministic",
        "win_rate": res["win"] / max(1, n), "results": dict(res),
        "mean_lives_taken": statistics.mean(e["lives_taken"] or 0 for e in episodes) if n else 0,
        "mean_return": statistics.mean(e["ep_return"] for e in episodes) if n else 0,
        "median_win_seconds": statistics.median([e["ep_seconds"] for e in episodes if e["result"] == "win"]) if res["win"] else None,
        "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    (out / "eval.json").write_text(json.dumps({"summary": summary, "episodes": episodes}, indent=2))
    print("[eval] summary:", json.dumps(summary), flush=True)
    try:
        notify(f"🧪 **Evaluation** of frozen `{args.run}` ({summary['policy']}), {n} two-life duels vs Yamauchi:\n"
               f"- full wins (both lives): **{res['win']}/{n} ({summary['win_rate']:.0%})**\n"
               f"- mean lives taken: **{summary['mean_lives_taken']:.2f} / 2**\n"
               f"- results: {dict(res)}\n"
               f"- median time to a full win: {summary['median_win_seconds'] or '-'} s", files=gifs or None)
    except Exception as e:
        print(f"[eval] discord failed: {e}", flush=True)


if __name__ == "__main__":
    main()
