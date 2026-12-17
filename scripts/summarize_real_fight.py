"""Summarize real-fight evaluation traces (evaluate_tutorial_fight.py output) into comparable numbers.

    python scripts/summarize_real_fight.py runs/<...>/evaluation_folder [--json out.json]

Per attempt: controllable combat time (until the Wolf first reaches HP <= 1, which starts the story loss),
boss HP damage and peak posture pressure, lowest boss HP/posture, boss life transitions seen in HP,
action counts, and the fraction of ticks within 5 units of the boss. Telemetry only: deathblows and wins
still need video review.
"""
import argparse
import collections
import json
import math
from pathlib import Path

ACTIONS = ("idle", "attack", "deflect", "guard", "dodge", "forward", "back", "left", "right", "jump")


def summarize_attempt(states_path: Path) -> dict:
    rows = [json.loads(line) for line in states_path.read_text().splitlines() if line.strip()]
    rows = [r for r in rows if r.get("player") and r.get("boss")]
    if not rows:
        return dict(ticks=0)
    combat = []
    for r in rows:
        combat.append(r)
        if r["player"]["hp"] <= 1:
            break
    boss_hp_max, boss_post_max = rows[0]["boss"]["hp_max"], rows[0]["boss"]["posture_max"]
    boss_hp = [r["boss"]["hp"] for r in combat]
    boss_post = [r["boss"]["posture"] for r in combat]
    # A boss HP jump back toward max after a low value marks a life transition (second life rising).
    transitions = sum(1 for a, b in zip(boss_hp, boss_hp[1:]) if a <= 0.2 * boss_hp_max and b >= 0.9 * boss_hp_max)
    near = [math.hypot(r["player"]["x"] - r["boss"]["x"], r["player"]["z"] - r["boss"]["z"]) < 5 for r in combat]
    taken = (r.get("executed_action") if r.get("executed_action") is not None else r.get("action") for r in combat)
    executed = collections.Counter(ACTIONS[a] for a in taken if a is not None)
    player_hp = [r["player"]["hp"] for r in combat]
    hits_taken = sum(1 for a, b in zip(player_hp, player_hp[1:]) if b < a)
    return dict(
        ticks=len(combat),
        combat_seconds=round(combat[-1]["seconds"], 1),
        wolf_reached_hp1=combat[-1]["player"]["hp"] <= 1,
        boss_hp_damage=round(1 - min(boss_hp) / boss_hp_max, 4),
        boss_min_hp=min(boss_hp),
        peak_posture_pressure=round(1 - min(boss_post) / boss_post_max, 4),
        boss_min_posture=min(boss_post),
        boss_life_transitions=transitions,
        hits_taken=hits_taken,
        near_fraction=round(sum(near) / len(near), 3),
        actions=dict(executed.most_common()),
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    report = json.loads((args.folder / "evaluation.json").read_text())
    out = []
    for i, attempt in enumerate(report.get("attempts", []), 1):
        states = args.folder / f"attempt_{i:02}" / "states.jsonl"
        row = dict(attempt=i, policy=Path(attempt.get("policy", "?")).as_posix().split("runs/")[-1],
                   sha=attempt.get("policy_sha256", "")[:12], result=attempt.get("result"),
                   **(summarize_attempt(states) if states.exists() else dict(ticks=0)))
        out.append(row)
        print(f"#{i} {row['policy']} ({row['sha']}) {row['result']}: combat {row.get('combat_seconds')}s, "
              f"boss HP dmg {row.get('boss_hp_damage', 0):.1%} (min {row.get('boss_min_hp')}), "
              f"peak posture {row.get('peak_posture_pressure', 0):.1%}, transitions {row.get('boss_life_transitions')}, "
              f"hits taken {row.get('hits_taken')}, near {row.get('near_fraction')}, actions {row.get('actions')}")
    if args.json:
        args.json.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
