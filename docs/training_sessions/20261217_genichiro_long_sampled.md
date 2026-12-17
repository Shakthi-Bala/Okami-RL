# Genichiro session — December 17, 2026 (long sampled-mode run)

Budget: until 3 PM Eastern (20:00 UTC).

## Plan

The December 16 log ended with `v20_final.zip` as the best policy (1 real first deathblow in
11 sampled fights, 29.1% mean boss HP) and two short continuations from it (v21: 25.7k steps,
v22: 15.5k) that did not improve it. Its recommendation was a single long, uninterrupted
sampled-mode run from `v20_final.zip`, judged on real fights rather than practice.

v23 (`ppo_genichiro_stochastic_v23`) uses the v22 settings unchanged so that the only difference
is training length:

- start from `runs/genichiro_20261216/v20_final.zip` (`f23459c2…`), sampled policy
  (`--stochastic-policy`), one practice life, loss at 35% Wolf HP, 90 s episodes;
- learning rate 1.25e-5, entropy 0.01, gamma 0.995, n_steps 256, engagement reward;
- performance gate against `v20_final.zip` with 60 s frozen practice checks.

Training started 07:58 UTC and runs until 18:15 UTC (1:15 PM Eastern). Then a sampled real
comparison of v23 against `v20_final.zip`, 10 alternating fights each (about 3.6 min per fight), no assistance,
scored on boss HP damage and how often Genichiro's second life is reached. Genichiro has two
lives, so a full win needs two deathblows.

Pre-fight save verified before start (`d6f2a39f…`).

## Progress

Frozen practice gate (sampled, 60 s, candidate vs `v20_final.zip`):

| Check | Steps | Candidate pressure | v20_final pressure | Gate |
|------:|------:|-------------------:|-------------------:|------|
| 1 | 5,915 | 0.226 | 0.313 | stale 1 |
| 2 | 10,503 | 0.343 | 0.390 | stale 2 |
| 3 | 17,649 | 0.177 | 0.307 | stale 3: **rejected** |

One game restart at 08:01 UTC (the stick-response check failed once; recovery relaunched the game
and training continued). The comtypes `access violation` traceback in `train.err.log` is printed
during that relaunch by the screen-capture cleanup and is ignored by Python.

### Fix: stick probe rejected working input (commit below)

The trainer exited at 08:50 UTC after two failed reset recoveries in a row. The probe failure is
not new: counting the rotated logs under `logs/`, it caused 21 reset recoveries in v20's 227
episodes, 16 in v21's 105 and 8 in v22's 63; v23 had 7 in its first ~40 plus the exit. Each costs a
game relaunch (about 2 minutes). In nearly every failure the first
push (right) moved the Wolf about 0 while the second push (left) moved him 0.25–1.05 units: the
pad works, but the first input after the teleport and unpause is swallowed by an animation. Every
retry re-teleports, so retries hit the same swallowed first push.

`_probe_opposite_inputs` now pushes right, left, right and accepts any consecutive pair of
opposite displacements (both > 0.08, as before). Logic in `opposite_pair`, 5 tests using the
logged values. Applies from the trainer restart after the supervisor's check 2.

### Rollback after check 3 (09:33 UTC)

Three stale checks in a row hit the gate's patience. The supervisor reloaded the `v20_final.zip`
weights into `latest.zip` (step count kept), raised entropy 0.01 → 0.02 and reset the stale count;
another three-check plateau stops training. The candidate scored below `v20_final.zip`, measured in
the same check each time, in 3/3 checks. This is the third continuation from `v20_final.zip` (after
v21 and v22) that measured worse in practice, so the ~17.6k steps discarded here repeat a pattern
rather than being bad luck. The tested candidates are archived under
`runs/daily_checkpoints/2026-12-17/ppo_genichiro_stochastic_v23/`.

If the second block also plateaus, the remaining time goes to more real fights instead: the
first-deathblow rate of `v20_final.zip` (1 in 11 so far) is the number that most needs more data.

Practice life-win (first life only) in episode 100 at 25,553 steps (39.2 s), about 8k steps into
the post-rollback block with entropy 0.02.

Post-rollback gate: check 4 at 25,896 steps 0.200 vs 0.233 (stale 1), check 5 at 34,316 steps
0.150 vs 0.281 (stale 2). Second practice life-win in episode 150 at 37,804 steps (39.7 s).

### v23 result: stopped at 10:55 UTC after a second plateau

Check 6 at 41,859 steps: 0.280 vs 0.342, the third stale check of the second block, so the
supervisor stopped training ("no further blind training"). 2 practice life-wins in ~170 episodes
(both in the entropy-0.02 block); save restored and verified (`d6f2a39f…`).

In all 6 frozen-practice checks the candidate scored below `v20_final.zip` measured in the same
check (sign test p = 1/64). After v21 and v22, this is a consistent result: with these settings,
further PPO updates from `v20_final.zip` make the practice policy worse, even though sampled
training itself occasionally takes a practice life.

A rollback saves the `v20_final.zip` weights under a new file hash, so the supervisor's
`latest_candidate_*` archives after a rollback are not trained policies (weight L1 distance to
`v20_final.zip` = 0). The end-of-training policy is `tested_candidate_4b86a06439ee.zip` (L1 63.6),
kept as `runs/genichiro_20261217/v23_final.zip` (`4b86a064…`).

## Real comparison (sampled, seed 20261028, no assistance)

`v20_final.zip` vs `v23_final.zip`, 15 alternating fights each, 180 s, started 10:57 UTC. The
evaluator allows at most 5 attempts per policy per run, so this is three batches
(`runs/genichiro_20261217/v23_real_eval_b{1,2,3}`) with sampling seeds 20261028, 20261029 and
20261030.

| Policy | Fights | Boss HP damage per fight | Mean | First deathblows |
|--------|------:|--------------------------|-----:|-----------------:|
| v20_final | 15 | 5, 15, 20, 35, 15 / 35, 15, 15, 25, 15 / 60, 15, 30, 50, 40% | 26.0% | 0 / 15 |
| v23_final | 15 | 35, 25, 25, 15, 45 / 20, 5, 20, 10, 30 / 20, 15, **100**, 20, 10% | 26.3% | **1 / 15** |

**Batch 3, attempt 6 (v23_final): real first deathblow.** Boss HP 698 → 1 at 47.9 s, second life
rising at 50.2 s (HP 1 → 1598, posture refilled); evaluator evidence phase 2, `deathblow_inputs: 0`,
no guard or deathblow assistance, `deterministic: false`. Video-checked: at 44–46 s two red life
markers and ~45% HP; 47.3–49 s the Wolf's deathblow thrust; at 52 s one marker grey and the HP bar
full (`v23_real_eval_b3/attempt_06/fight.mp4`, clip `deathblow_clip.mp4`). The Wolf then lasted
40.4 s into the second life, dealing 15% HP and 9% peak posture before losing: not a full win.
Pre-fight save restored after every batch (`d6f2a39f…`).

`summarize_real_fight.py` crashed on a tick with no recorded action; fixed (commit cba581b).

### What this says

- Real fights: v23_final and v20_final are tied on damage (26.3% vs 26.0%), with 1 vs 0 first
  deathblows in 15 each. `v20_final.zip` pooled with December 16: 1 first deathblow in 26 fights,
  27.3% mean damage.
- The practice gate ranked v23 below v20_final in 6/6 checks, but the real fights do not show it.
  The 60 s frozen-practice check (2 fights) does not predict real-fight performance well enough to
  stop training on, and it stopped v23 twice.

## v24: continue from v23_final without the plateau gate

`ppo_genichiro_stochastic_v24`: start from `v23_final.zip`, entropy 0.02 (the block that produced
v23_final), other settings as v23, **without `--performance-gate`**. The engagement checks still run
and still reject a policy that stops engaging (safety), but a practice plateau no longer rolls
training back. Training 12:55–17:55 UTC, then a 20-fight sampled real comparison of v24 vs
v23_final (two 5+5 batches) before 20:00 UTC.

### v24 result

Training ran 12:57–17:54 UTC: 343 practice episodes, 82,136 collected steps, 2 practice life-wins
(episodes 138 and 153, first life only), no rejections. Save restored and verified (`d6f2a39f…`).
Final policy `runs/genichiro_20261217/v24_final.zip` (`32f74a32…`).

Frozen practice checks (sampled, 2 × 60 s, engagement only):

| Check | Steps | Boss HP damage | Posture pressure | Status |
|------:|------:|---------------:|-----------------:|--------|
| 1 | 8,466 | 13% | 21% | engaging |
| 2 | 16,578 | 3% | 6% | engaging |
| 3 | 25,003 | 13% | 19% | engaging |
| 4 | 32,383 | 8% | 18% | engaging |
| 5 | 40,836 | 3% | 6% | engaging |
| 6 | 48,355 | 30% | 39% | engaging |
| 7 | 57,031 | 13% | 19% | engaging |
| 8 | 63,225 | 8% | 13% | engaging |
| 9 | 70,421 | 18% | 25% | engaging |
| 10 | 78,406 | 10% | 24% | engaging |

The checks moved between 3% and 30% damage with no trend, the same noise level that made the
plateau gate unreliable.

## Real comparison: v24_final vs v23_final (sampled, no assistance)

Two batches of 5 + 5 alternating fights (`runs/genichiro_20261217/v24_real_eval_b{1,2}`, seeds
20261041 and 20261042), started 17:54 UTC.

| Policy | Fights | Boss HP damage per fight | Mean | First deathblows |
|--------|------:|--------------------------|-----:|-----------------:|
| v23_final | 10 | 5, 15, 5, 20, 35 / 20, 10, 15, **100**, 20% | 24.5% | **1 / 10** |
| v24_final | 10 | 20, 41, 20, 20, 30 / 20, 30, 5, 20, 15% | 22.1% | 0 / 10 |

**Batch 2, attempt 7 (v23_final): second real first deathblow.** Boss HP to 1 at 64.1 s, second life
rising at 66.8 s; evidence phase 2, `deathblow_inputs: 0`, no assistance, `deterministic: false`.
Video-checked: two red markers at 60.1 and 62.6 s, the Wolf's deathblow with the HP bar empty and
one marker grey at 65.1 s, HP bar full with one marker at 68.8 s
(`v24_real_eval_b2/attempt_07/fight.mp4`, clip `deathblow_clip.mp4`). The Wolf, already low, lost
2.2 s into the second life. v24's best fight reached 96% posture (batch 1, attempt 4) without a break.
Save restored and verified after both batches (`d6f2a39f…`).

## End of day (3 PM Eastern)

| Policy | Real fights (sampled, no assistance) | Mean boss HP damage | First deathblows |
|--------|------:|-----:|-----:|
| v20_final (Dec 16) | 26 | 27.3% | 1 |
| **v23_final** | 25 | 25.6% | **2** |
| v24_final | 10 | 22.1% | 0 |

- **Best policy: `runs/genichiro_20261217/v23_final.zip` (`4b86a064…`)**, 2 video-verified first
  deathblows in 25 real fights. The difference from v20_final (1 in 26) is not statistically
  meaningful; mean damage is the same within noise for all three.
- Genichiro has two lives: 0 full wins, and no fight has done more than 15% to the second life.
- The frozen-practice gate (2 × 60 s) does not predict real fights: it rejected v23 in 6/6 checks,
  yet v23 matched or beat its parent in real fights. Judge policies in real fights.
- Fixed today: the stick probe's swallowed-first-push false failures (6bf4b8c) and a crash in
  `summarize_real_fight.py` (cba581b).
- Next: the bottleneck is now the second life. Each deathblow left the Wolf with little HP
  (life 2 lasted 40 s and 2 s). Two-life practice from `v23_final.zip`, with the second life
  starting from the Wolf's real remaining HP, is the next experiment.

## Extension (until 5:30 PM Eastern): v25, two-life practice from v23_final

Both of today's real deathblows left the Wolf with little HP for the second life (40 s and 2 s
survived), so the second life is the bottleneck. v25 (`ppo_genichiro_twolife_v25`) starts from
`v23_final.zip` with `--practice-lives 2`: after the first posture break the boss refills and the
episode continues on the Wolf's remaining HP, so a practice win needs both lives. 180 s episodes,
90 s engagement checks, entropy 0.02, no plateau gate. Compared with v21 (the same idea from
v20_final on December 16, which reached life 2 once in 105 episodes), the starting policy is
stronger and the gate cannot roll training back.

Training 19:44–21:40 UTC, then 5 + 5 alternating sampled real fights against `v23_final.zip`
(`runs/genichiro_20261217/v25_real_eval`, seed 20261051), finishing before 22:30 UTC.

### v25 result: two-life practice never reached the second life

Training 19:44–21:39 UTC: 127 practice episodes, 29,954 steps, **0 episodes reached life 2**, 0 wins.
Checks (90 s): 3%, 3%, 5% boss HP damage. Save restored and verified (`d6f2a39f…`); final policy
`runs/genichiro_20261217/v25_final.zip` (`8948a08f…`).

Real comparison (`v25_real_eval`, 5 + 5 alternating, sampled seed 20261051, no assistance):

| Policy | Boss HP damage per fight | Mean | First deathblows |
|--------|--------------------------|-----:|-----------------:|
| v23_final | **100**, 10, 15, 25, 10% | 32.0% | **1 / 5** |
| v25_final | 15, 20, 15, 0, 25% | 15.0% | 0 / 5 |

**Attempt 1 (v23_final): third real first deathblow today.** Boss HP to 1 at 55.7 s, second life
rising at 58.0 s; evidence phase 2, `deathblow_inputs: 0`, no assistance, `deterministic: false`.
Video-checked: two red markers at 51.7 and 54.2 s, the Wolf's deathblow with an empty HP bar and one
grey marker at 56.7 s, full HP bar with one marker at 60.0 s (`v25_real_eval/attempt_01/fight.mp4`,
clip `deathblow_clip.mp4`). The Wolf lasted 33.6 s in the second life with 0% HP damage and 8% peak
posture: not a full win. Save restored and verified (`d6f2a39f…`).

## Final standing, December 17

| Policy | Real fights | Mean boss HP damage | First deathblows (video-verified) |
|--------|------:|-----:|-----:|
| v20_final (Dec 16) | 26 | 27.3% | 1 |
| **v23_final** | **30** | **26.7%** | **3** |
| v24_final | 10 | 22.1% | 0 |
| v25_final | 5 | 15.0% | 0 |

`runs/genichiro_20261217/v23_final.zip` (`4b86a064…`) is the best policy: 3 first deathblows in
30 real fights (10%). Genichiro has two lives; 0 full wins. In the three second lives reached, the
Wolf survived 40.4, 2.2 and 33.6 s and dealt at most 15% HP. Two-life practice from v23 (v25) could
not create second-life experience: none of 127 episodes reached it, as with v21 (1 of 105). The
second life needs a training setup that starts there (boss in life 2, the Wolf at a realistic HP)
rather than waiting for a rare first break.

## Plan for the next session (decided at the end of December 17)

Today's 60 real fights explain the plateau: the Wolf dies after about 4 hits (prologue fight: no
gourd, Attack Power 1); practice episodes end at 35% Wolf HP, so training never covers a long
fight at low HP; the second life is almost never reached in practice; and the policy jumps 0.0%
and dodges 0.3% of the time. The next session does these, in order, before any other training:

1. Train for the real fight: practice episodes run down to near-zero Wolf HP instead of ending at 35%.
2. Practice the second life directly: some episodes start in Genichiro's second life with the Wolf
   at a realistic HP.
3. Fix the unavoidable hits: check whether the boss attacks that hit most often (IDs 3025, 3022,
   3065, 3006) are perilous sweeps or thrusts; if so, add a reward or observation cue so jumping
   (or a mikiri counter) against them is learned.
4. Then train longer runs from `v23_final.zip` and judge only by 10+ real fights.
