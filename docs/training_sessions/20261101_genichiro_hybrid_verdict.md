# Guard-assisted Genichiro trial: baseline-level damage, no life success

Run `ppo_genichiro_hybrid_v15` ended at approximately **4:14 PM Eastern**, before the 4:30 PM authorization limit. Training ended by 4 PM. Fresh process inventory found no Python/game controllers, and the live save SHA-256 matches the immutable pre-fight backup: `d6f2a39fa81972d1350551fbc7b23a8017d438b513fd5301171616086a6b3cce`. No new training was started for this review.

## Combat outcome

**41 completed practice episodes, all losses; zero simulated first lives.** The run saved **6810 collected steps** and **25 completed PPO update records**. Partial collected experience is not necessarily optimized. Unlike the earlier rollback run, final evaluation actually used the trained final continuation, SHA-256 `9bf0219cd6a5b626e8ef4d78424a2f709c1174d0d43220b08fe3a90de8f87968` (PPO update counter 4210). The unchanged original has SHA-256 `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`.

Final recorded real evaluation alternated original, hybrid, original, hybrid. All four attempts completed; all remained in phase one, with no boss HP depletion or life transition.

| Controller | Boss HP damage, two attempts | Peak posture pressure | First lives / full wins |
| --- | --- | --- | --- |
| Original, unassisted | 20.0%, 15.0% | 21.8%, 21.7% | 0/2, 0/2 |
| Final trained hybrid | 20.0%, 15.0% | 21.8%, 21.8% | 0/2, 0/2 |

Both hybrid attempts used explicit scripted guard assistance and had scripted deathblow completion enabled. No deathblow inputs were triggered because the required opportunity was never reached. Combat memory was read-only; training protection/refills were stopped. This comparison does not demonstrate improved fighting ability.

Evidence: `runs/ppo_genichiro_hybrid_v15/full_evaluation/20261101_200848/evaluation.json` and each attempt's telemetry/video. This review uses telemetry and recording metadata; it does not claim a visually verified positive deathblow milestone.

## What the diagnostics establish

Before player HP first reached one, the hybrid executed guard on approximately **52% and 38%** of action ticks, versus **6% and 5%** for the original. Six of the hybrid's seven observed HP-damage events followed a guard command. That establishes that the fallback did not reliably prevent damage. It does not establish whether each command was accepted as an in-game block, whether Wolf was committed/staggered, or whether the attack required a different response. Those distinctions need move-specific clip analysis and acceptance/timing checks.

The recordings continue through the tutorial loss/story sequence: total attempt durations were approximately 73–79 seconds. Time until player HP first reached one was approximately **20.5/23.2 seconds** for the original and **26.2/20.2 seconds** for the hybrid. Full-recording action counts and duration must not be presented as controllable-combat guarding/survival statistics.

Practice first ten versus last ten episodes: boss HP damage **12.52% to 7.51%**, player HP damage **77.50% to 78.25%**, mean steps **178.9 to 126.2**, and return **-7.13 to -8.02**. All twenty were losses. The earlier single frozen practice comparison favored the updated hybrid over its seed on a two-trial pressure heuristic, but the final real comparison did not show a benefit.

## Optimizer pause result

The native process pause ran **16 suspend/resume cycles**, all successfully resumed, spanning **0.081–0.164 seconds** (mean approximately 0.098 seconds). The two workers using it logged **zero optimizer-menu failures**. The earlier menu-based worker logged two such failures. This validates the new optimization pause path in this run; it does not isolate a controlled overall throughput increase or show combat improvement.

Reset costs remain: eleven combat setups and two completed-episode pause recoveries across worker logs. The total 10 Hz collected-step count represents about **11.4 minutes of nominal interaction**, versus roughly 51 minutes allocated to training including preparation, reset, checks and optimization. Eliminating optimizer-menu failures alone did not eliminate the remaining data bottleneck.

Full diagnostic pilot clips and four real-fight recordings are retained. A diagnostic guard-event contact sheet was delivered to Discord. Logs contain no successful training MP4/GIF pair notification in this run; do not claim such delivery. Changes and automatic result reports were pushed. All original, hybrid-seed, tested and final checkpoints remain separately preserved.

**Verdict:** the control/instrumentation changes ran, but the final assisted agent matched baseline damage and lost both real fights. The next useful experiment is move-specific defensive-response validation, including whether guard inputs were accepted, rather than more whole-fight PPO with this unchanged fallback.
