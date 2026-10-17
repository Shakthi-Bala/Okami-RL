"""Run a uniform-random agent in SoldierEnv: env sanity / stability check.

    python scripts/random_agent.py 20
"""
import collections
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sekirogym.envs import SoldierEnv  # noqa: E402


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    env = SoldierEnv(target=sys.argv[2] if len(sys.argv) > 2 else "soldiers", seed=0)
    results, returns, lates = collections.Counter(), [], []
    try:
        for ep in range(n):
            t0 = time.time()
            obs, info = env.reset()
            t_reset = time.time() - t0
            done = False
            while not done:
                obs, r, term, trunc, info = env.step(env.action_space.sample())
                lates.append(info["late_s"])
                done = term or trunc
            results[info["result"]] += 1
            returns.append(info["ep_return"])
            print(f"ep {ep + 1:3d}: target {info['target']:#x}  result={info['result']:<10s} return={info['ep_return']:+6.2f} "
                  f"steps={info['ep_steps']:3d} ({info['ep_seconds']:.1f}s)  reset={t_reset:.1f}s", flush=True)
    finally:
        env.close()
    lates_ms = sorted(x * 1000 for x in lates)
    print(f"\nresults: {dict(results)}  mean return {statistics.mean(returns):+.2f}")
    print(f"step timing: late p50 {lates_ms[len(lates_ms) // 2]:.1f} ms, p99 {lates_ms[int(len(lates_ms) * 0.99)]:.1f} ms, max {lates_ms[-1]:.1f} ms")


if __name__ == "__main__":
    main()
