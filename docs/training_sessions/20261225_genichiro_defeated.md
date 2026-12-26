# Dec 25: Genichiro defeated (both lives), policy + reflexes + life mask

The whole session ran unattended under the new [session watchdog](../../scripts/session_watchdog.py):
a second-life lab in the morning (04:30-08:13), then 15 batches of real fights from 08:13 to 23:05.
19 runs and 0 failures. Two batches ended early when the game's pause-menu check failed, and the next
batch started straight away.

**Result: one full two-life win** in 212 real fights: `fights_10`, attempt 5, at about 17:40. Policy
`v27_final` (sha256 769ae0dd), stochastic, with lab reflexes (current table) and the life-feature mask.
No human input, no scripted deathblow assistance.

<p align="center">
  <img src="../media/genichiro_full_win.gif" width="480" alt="Second-life posture break on Genichiro followed by the final deathblow">
</p>

## The winning fight
| Time | Telemetry | Video |
|---|---|---|
| 62 s | First deathblow (boss action 12000), HP 718 → 1, refills to 1598 at 66.5 s | One boss life marker goes grey |
| 68 s | Rage combo 41500; the hold-guard reflex holds through it | |
| 68-167 s | Boss HP 1598 → 698 in the second life; Wolf HP 224 → 96 (hits from 3065 and 3045) | |
| 167 s | Posture 0 (12100), final deathblow (12110), boss HP 1 | 168 s: deathblow mark, one red and one grey marker; 171 s: the Wolf's finishing slash |
| 175 s | Telemetry frozen at boss HP 1, Wolf alive | Defeat cutscene: Genichiro on his knees, "Bastard…" |

In the second life the reflexes fired 24 times and were hit once (a 3065 deflect). The Dec 25 jump
additions dodged 3067 five times and 3062 twice. Verification is in
`runs/genichiro_20261225/verified.txt` (not in git). A copy of the attempt folder is kept as
`FULL_WIN_fights_10_attempt_05`. A 40 s clip is in [genichiro_full_win.mp4](../media/genichiro_full_win.mp4).

The final deathblow leaves the boss at **1 HP, not 0**, so the evaluator's HP-0 victory check never
fired, and the attempt was labelled `story_exit_requires_review` like a loss. The evaluator now records
`final_depleted_at` (second-life HP ≤ 1) and sets `possible_full_win` on each attempt. Replaying all 380
logged fights from Dec 22-25 flags only this one. `verified_full_win` stays False until someone reviews
the footage.

## Morning lab: jumps against the second-life killers
157 probe trials, all starting from a real second life, with the life mask and reflexes on. A jump at
0.40 s was hit **0 / 19** times against 3067, 3020, 3062, 3016 and the grab 4100. With no input it was
hit 13 / 22. These five were added to the reflex table (`DEC25_ADDITIONS`).

## Real fights (all with the life mask)
| Reflex table | Fights | First deathblows | Second-life attack share | Second-life boss damage, mean / max | Median second-life survival | Full wins |
|---|---:|---:|---:|---:|---:|---:|
| Current (Dec 24 + Dec 25 jumps) | 140 | 26 (19%) | 16% | 11.9% / 100% | 22 s | **1** |
| Dec 24 (control) | 72 | 13 (18%) | 15% | 9.6% / 20% | 26 s | 0 |

The two tables are not clearly different apart from the win. The only second lives with 45% or more
boss damage all came from the current table: 45% (`fights_2#8`, posture 119 / 660), 50% (`fights_14#3`),
and the win. In real fights the jumps work against 3062, 3016 and 3067. They work less well against
3020, which hits when the Wolf is already mid-attack and often chains into the grab.

First deathblows dropped from 23% on Dec 24 to 18% today. Per-batch counts ranged from 1 to 6 out of 15,
and nothing in the logs points to a fault.

## Notes
- One win in 212 fights (about 0.5%). It is a real defeat, but not yet a repeatable one.
- The watchdog relaunched near-empty batches in the last five minutes, because the evaluator refuses to
  start a fight it cannot finish before the deadline. The session was stopped with its STOP file at
  23:06, and the pre-fight save was restored and verified (sha256 prefix d6f2a39fa81972d1).
