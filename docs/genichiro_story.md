# How the agent got to the Genichiro win

The full path from the first Genichiro deathblow (October 2026) to the two-life win (December 25, 2026).
The short version is in the [README](../README.md#genichiro-ashina-defeated); every experiment, including
the failed ones, is in the [training log](training_sessions/README.md).

## October: first real deathblow

The transfer target is the **opening Ashina Reservoir encounter**, before the prosthetic arm.
The Yamauchi policy was used to initialize a new PPO run against Genichiro, using the same
48 memory features and 10 controller actions.

<p align="center">
  <img src="media/genichiro_first_deathblow.gif" width="560" alt="Frozen PPO policy performing a real first deathblow on opening Genichiro; one boss life marker disappears, with one life remaining">
  <br>
  <sub><b>First real deathblow against Genichiro</b>, recorded October 24, 2026, in evaluation attempt 2 of 3.<br>
  One boss life taken; the agent later lost the fight. <a href="media/genichiro_first_deathblow.mp4">Watch the 14-second clip</a> (silent).</sub>
</p>

| Measure | Recorded result |
|---|---|
| Real first-life deathblow, frozen policy | **1 / 3 attempts**, visually verified; no scripted deathblow assistance |
| Full two-life victories | **0 / 3 attempts** |
| October 24 training run | **54,899 collected policy steps**, **286 completed practice episodes** |
| First-life breaks in early-stop practice | **0 / 286 episodes** |
| Mean boss HP damage, first / last 50 practice episodes | **11.49% / 13.72%** |

Practice stops at **35% player HP**; the real evaluation continues below that cutoff. The verified
deathblow occurred with **32 / 320 HP (10%)** remaining, explaining why the real fight reached a
milestone absent from early-stop practice. The damage trend suggests partial improvement; three
evaluation attempts do not establish reliable boss completion. See the
[reviewed results and limitations](training_sessions/20261024_genichiro_verdict.md).

A separate [full-fight evaluator](../scripts/evaluate_tutorial_fight.py) recorded all three real attempts.
It freezes the policy, stops the training protection thread, switches process memory to read-only
for combat, and records the entire attempt. Both actual deathblows must be confirmed in footage
before reporting a full win. Menu failures still require checkpoint replay. The first-life result has since been repeated
(below), and on Dec 25 the second life was completed too.

## December 16: train and judge the policy you actually optimize

**December 16 follow-up: train and judge the policy you actually optimize.** Fine-tuning the
October policy degraded it in every session when progress was judged on its greedy (argmax)
actions. The policy sits near ties between actions: a fine-tune with a KL of only 0.008 from the
original flipped **11%** of its greedy choices. Training and evaluating the *sampled* policy
instead gave the first fine-tuned improvement:

| Policy (real fights, sampled actions, no assistance) | Fights | Mean boss HP damage | First deathblows |
|---|---:|---:|---:|
| October policy | 3 | 11.7% | 0 |
| Fine-tuned in sampled mode (+55k steps) | 26 | 27.3% | **1** (video-verified) |
| Fine-tuned further, Dec 17 (+42k steps) | 30 | 26.7% | **3** (video-verified) |
| Fine-tuned further, Dec 17 (+82k steps) | 10 | 22.1% | 0 |

Small samples: this was a lead, not a solved fight. Short practice checks (two 60 s fights) turned out not to
predict real-fight results, so policies are compared in real fights only.

## December 19–23: the agent's own reflexes

 `v27_final` was fine-tuned to deflect
Genichiro's perilous thrust (attack 3025) at the right moment. An attack lab then measured, from
hundreds of practice trials, which fixed response (deflect, guard, jump or dodge, at what delay) avoids
each of his attacks. Those measured responses are played as **reflexes**: when a listed attack starts
within 6 m, a 5 ms thread takes the controller, plays the response, and hands control back when the
attack ends. Results with reflexes are always labelled *policy + reflexes*.

| `v27_final`, real fights, Dec 22 | Fights | Mean boss HP damage | Mean fight length | First deathblows |
|---|---:|---:|---:|---:|
| Policy alone | 39 | 29.7% | 32 s | 2 (5%) |
| Policy + reflexes | 71 | 45.3% | 60 s | **16 (23%)**, all video-verified |

The difference is unlikely to be chance (one-sided Fisher exact p = 0.014). Fine-tuning *with*
reflexes did not help: v30 won 5 practice fights but landed 0 deathblows in 5 real ones, the fourth
fine-tune in a row that improved in practice and got worse in real fights.

## The second life is the wall

 In 18 second lives the Wolf started with a median 148 / 320 HP,
survived a median 14 s, and took at most 35% of Genichiro's second health bar. Most deaths came from
his grab (4100), his rage combo (41500) and attack 3067. On Dec 23 a second lab started 70% of its
episodes in the real second life (156 trials): holding guard avoids 3030 (hit 0 / 6, against 8 / 9 with
no input) and the rage combo (1 / 9, against 4 / 10), and both were added to the reflexes. Nothing tried
that day avoided the grab. In real fights (Dec 24) the 3030 reflex backfired (3030 hit through the held
guard in 6 of 6 fights) and was removed; the rage-combo reflex was kept.

## Why the policy stopped fighting in the second life

 On Dec 24 (123 real fights, 28 video-verified
first deathblows) the policy chose attack on 36% of its steps in the first life but only 5-8% in the
second. Its observation includes a life feature that reads "second life"; in training it only saw that
value in practice second lives, where Genichiro still uses his first-life moves. Keeping the feature at
"first life" during the real second life (*policy + reflexes + life mask*):

| Second lives, Dec 24 | Count | Attack share | Mean boss damage | Max |
|---|---:|---:|---:|---:|
| Life feature normal | 18 | 5-8% | 3% | 10% |
| Life feature masked | 10 | 17% | **12%** | **35%** |

(one-sided Mann-Whitney p = 0.027 for damage). The Wolf now fights back in the second life.

## The win (Dec 25)

 A morning lab from real second-life starts found that a jump at 0.40 s avoids
3067, 3020, 3062, 3016 and the grab 4100 (hit 0 / 19 against 13 / 22 with no input). These were added
as reflexes. In 212 masked real fights the second lives that took 45% or more of Genichiro's HP all
used the new table, and one of them broke his second posture bar: the agent took the final deathblow
(`fights_10#5`). The final deathblow leaves him at 1 HP, not 0, so the evaluator now flags such
attempts as `possible_full_win` for video review.

Every experiment, including those that failed, is in the [training log](training_sessions/README.md).
