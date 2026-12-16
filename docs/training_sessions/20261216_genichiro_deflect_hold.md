# Genichiro session — December 16, 2026 (deflect-hold)

Cutoff: 1:00 PM Eastern (epoch 1797444000). Local commits only.

## 1. Re-test before training: v7 vs. the v18 practice milestone

Real fights, deterministic, read-only combat, no assistance. Folder
`runs/genichiro_20261216/milestone_real_eval`; numbers from `scripts/summarize_real_fight.py`
(combat = until the Wolf first reaches HP 1, which starts the story loss).

| # | Policy | Combat s | Boss HP dmg | Peak posture | Hits taken |
|---|--------|---------:|------------:|-------------:|-----------:|
| 1 | v7 (`361fc1da…`) | 24.1 | 15.0% | 21.7% | 4 |
| 2 | v18 milestone (`510b199c…`) | 24.6 | 10.0% | 10.0% | 5 |
| 3 | v7 | 22.6 | 10.0% | 10.0% | 4 |
| 4 | v18 milestone | 12.9 | 5.0% | 9.8% | 5 |

The v18 practice milestone did not transfer; v7 remains the base.

## 2. Diagnosis: where the Wolf gets hit

Across 46 recorded real fights (162 hits before Wolf HP 1): 87 hits came right after the 60 ms
deflect tap had released guard, 46 while attacking/approaching, 21 other, and only 8 through a
held guard. Defense, not offense, is the bottleneck.

## 3. Change: `deflect_hold` controller option (commit a85455e)

Deflect presses guard and keeps it held (Sekiro registers the deflect on the press). Consecutive
deflects keep holding; any other action releases guard. Off by default; stored as model metadata
`sekiro_deflect_hold` and honored by training, frozen checks, real evaluation and the supervisor.
The policy still chooses every action; this is not scripted defense.

Seed: v7 weights with only the flag set — `runs/genichiro_20261216/deflect_hold_seed_v7.zip`
(`ecb304cca763…`).

## 4. Pilot (real fights, alternating)

| # | Policy | Combat s | Boss HP dmg | Peak posture | Hits taken |
|---|--------|---------:|------------:|-------------:|-----------:|
| 1 | v7 + deflect_hold | 26.6 | 15.0% | 21.7% | 4 |
| 2 | v7 | 22.7 | 5.0% | 9.8% | 5 |
| 3 | v7 + deflect_hold | 35.0 | 25.0% | 37.9% | 5 |
| 4 | v7 | 50.8 | 30.0% | 44.4% | 3 |

Inconclusive at N=2: the variance between attempts of the same policy (5%–30%) is larger than any
difference between policies. Hit attribution in this pilot shows most hits follow a
`deflect → forward` flicker: the untrained v7 policy steps forward one tick after deflecting,
which releases guard regardless of the controller mode. Holding can only help once the policy
learns to keep choosing deflect/guard, which is what training is for.

## 5. Training

`ppo_genichiro_deflect_hold_v19`, supervised (session 20261216_101201), initialized from the
deflect-hold seed. Settings match the Nov 4 configuration except: no grab feature, no policy prior
(both were built for the 49-input seeds; v7 has 48 inputs), and `--deflect-hold`. Training stops at
12:15 PM Eastern, leaving 45 minutes for the final real comparison against original v7.

### v19 result: training made the frozen policy worse; stopped at 12:24 UTC

22,879 collected steps, 106 practice episodes, 0 simulated lives, 0 practice wins.

| Gate check | Candidate pressure | Seed (parent) pressure | Decision |
|-----------:|-------------------:|-----------------------:|----------|
| 1 | 0.141 | 0.490 | stale 1 |
| 2 | 0.143 | 0.347 | stale 2 |
| 3 | 0.168 | 0.229 | rejected → rollback to seed, entropy 0.02 |
| 4 | 0.061 | 0.204 | stale 1 (second block) |

Pressure = boss HP damage + 0.5 × peak posture pressure, mean of two deterministic 60 s practice
fights. The candidate was below its own starting point in 4/4 checks. Historically (32 checks across
v8–v18) the candidate and parent run positions average the same survival, so run order does not
explain this. Sampled training episodes were flat to slightly worse (quarter means 22.0 → 19.9 →
19.8 → 18.5 s survival, about ±2 s standard error).

Diagnosis with `scripts/policy_drift.py` on 423 real v7 fight contexts: after ~10k steps the
candidate's mean KL from the seed was only 0.008 and its entropy was unchanged (1.075 vs 1.079), yet
11% of the deterministic (argmax) choices flipped, mostly `back → idle` and `attack → idle`. v7 sits
close to ties between actions, so small PPO updates change many greedy decisions, and both the gate
and the real evaluation are greedy. This matches the drift seen across v8–v18.

Because the second block was on the same path (two more stale checks would end it), I stopped it
with the supervisor's STOP file. That kills the trainer, writes the report, restores the save
(verified: live save `d6f2a39f…` equals the immutable backup) and skips the built-in 2+2 final
evaluation, which I replaced with a larger real comparison below.

## 6. Larger real comparison: deflect-hold has no measurable effect

`runs/genichiro_20261216/deflect_hold_real_n5`, 5 alternating attempts each, deterministic,
read-only combat, no assistance. Pooled with today's earlier real fights:

| Policy | Fights | Boss HP damage (mean ± sd) | Peak posture | Hits taken | Combat s |
|--------|------:|---------------------------:|-------------:|-----------:|---------:|
| v7 | 9 | 17.8% ± 8.0 | 26.2% | 3.8 | 27.1 |
| v7 + deflect_hold | 7 | 17.9% ± 8.1 | 26.8% | 4.0 | 26.6 |
| v18 milestone | 2 | 7.5% | 9.9% | 5.0 | 18.8 |

No first deathblow and no boss life transition in any of the 18 fights. Holding guard after a
deflect does not reduce hits: the hits come from the policy choosing to move or attack after
deflecting, not from the controller releasing guard. The option stays available (off by default)
but is not a fix.

## 7. v20: train and judge the sampled policy (stochastic mode)

PPO optimizes the sampled policy, but every gate check and real evaluation so far read out the
argmax, which flips on tiny updates. v20 (`ppo_genichiro_stochastic_v20`) starts from plain v7
(copy `runs/genichiro_20261216/v7_seed_copy.zip`, same SHA `361fc1da…`, no deflect-hold) with the
existing `--stochastic-policy` option: frozen gate checks and the final real comparison sample
actions with a fixed seed (20261028) for both policies. All other settings as v19.

Progress (frozen practice, sampled, 2 × 60 s fights per policy per check):

| Check | Steps | Candidate pressure | v7 pressure | Gate |
|------:|------:|-------------------:|------------:|------|
| 1 | 4,431 | 0.362 | 0.226 | improved |
| 2 | 11,184 | 0.218 | 0.249 | stale 1 |
| 3 | 16,565 | 0.480 | 0.226 | improved |

Drift of the check-3 candidate from v7: KL 0.030, entropy 1.118 (v7 1.079), 16% argmax flips,
mostly `attack → idle/back`. Practice evidence only; the real comparison decides.
| 4 | 23,861 | 0.121 | 0.355 | stale 1 |

Mean over four checks: candidate 0.295, v7 0.267, inside the noise. The check-3 candidate is kept
as `runs/genichiro_20261216/v20_check3_candidate.zip` (`ecc9522c…`).

**Interruption at 14:55 UTC.** The supervisor exited with `PermissionError: Access is denied` while
swapping `supervisor.tmp` over `supervisor.json`: my monitoring loop had the file open for a read,
and Windows refuses a rename over an open file. The existing error path archived the policies and
restored the save. Fix: `replace_state` retries the swap for about 5 s (commit abe6292, 2 tests).
Monitoring now reads only the per-check `decision.json` files.

Training resumed in the same run folder from `latest.zip` (23,861 steps) until 17:10 UTC, without
the supervisor's built-in final evaluation: a fresh supervisor would lose the gate history and
could pick the wrong candidate. The final real comparison is run explicitly instead.
| 5 | 31,285 | 0.383 | 0.157 | improved (resumed supervisor) |
| 6 | ~38,000 | 0.261 | 0.515 | stale 1 |
| 7 | ~46,000 | 0.231 | 0.519 | stale 2 |

Seven-check means: candidate 0.293, v7 0.318 — a tie in frozen practice. But sampled training
produced **3 practice life-wins** (episodes 32, 141, 187 at 7.5k, 33.0k and 44.8k steps; 227
episodes), against 0 in v19 (106 episodes) and 1 in v18 (~200). v20 ended at 54,905 steps;
save restored and verified.

Policies kept: check-3 `v20_check3_candidate.zip` (`ecc9522c…`), check-5
`v20_check5_candidate.zip` (`3b12a628…`, KL 0.090 from v7, 23% argmax flips), final
`v20_final.zip` (`f23459c2…`), all under `runs/genichiro_20261216/`.

## 8. Final real comparison (sampled, seed 20261028, read-only combat, no assistance)

`runs/genichiro_20261216/v20_final_real_eval`, 3 alternating fights per policy:

| Policy | Boss HP damage per fight | Mean | Peak posture mean | Hits | Combat s |
|--------|--------------------------|-----:|------------------:|-----:|---------:|
| v7 | 20%, 10%, 5% | 11.7% | 15.2% | 3.3 | 21.8 |
| v20 check-5 (31k) | 25%, 15%, 15% | 18.4% | 23.0% | 3.3 | 29.7 |
| v20 final (54.9k) | 10%, 5%, **99.9%** | 38.3% | 39.4% | 4.0 | 34.3 |

**Attempt 9 (v20 final): real first deathblow.** Posture broken at 43.3 s (HP 958 → 1), boss rose
for his second life at 45.5 s (HP 1 → 1598); evaluator evidence phase 2, `deathblow_inputs: 0`,
no guard or deathblow assistance, `deterministic: false`. Video-checked: the 42.5 s frame shows two
deathblow markers, 44.5 s shows the Wolf's deathblow thrust, 46 s shows one marker left
(`attempt_09/fight.mp4`, clip `deathblow_clip.mp4`). The Wolf then lost in phase 2: not a full win.

## Verdict

- Deflect-hold: no effect in real fights (n = 9 vs 7). Kept as an off-by-default option.
- Deterministic fine-tuning (v19): worse than its seed in 4/4 gate checks; stopped.
- Sampled-policy training and evaluation (v20): frozen practice gate tied with v7, but 3 practice
  life-wins during training and one real, video-verified first deathblow in 3 sampled real fights,
  where v7 sampled dealt at most 20% HP. N = 3 per policy is far too small to call v20 better than
  v7 — v7 deterministic also landed 1 first deathblow in 3 real attempts on Oct 24 — but it is the
  first first-life success since then and the first ever from a fine-tuned policy.
- Next: more sampled real fights of `v20_final.zip` vs v7 (both sampled and greedy) to estimate
  the first-life rate; continue sampled-mode training from `v20_final.zip`.

## 9. Afternoon extension (until 4 PM Eastern): two-life practice, v21

Genichiro has two lives; a real win needs two deathblows, and everything above (including v20's
real deathblow and its 3 practice wins) is first-life only. v21 (`ppo_genichiro_twolife_v21`)
continues from `v20_final.zip` in sampled mode with `--practice-lives 2`: after the first posture
break the boss refills and the episode continues on the Wolf's remaining HP (loss still at 35%),
so a practice win needs both lives. Episode cap raised 90 → 180 s, gate checks 60 → 90 s; parent
for the gate is `v20_final.zip`. Training until 20:10 UTC, then a sampled real comparison of v21
against v20_final, finished before 21:00 UTC.

### v21 result: two-life practice did not improve on v20_final

25,694 collected steps, 105 practice episodes (all losses; 0 two-life practice wins). One episode
(102, at 24.9k steps) took the first practice life and continued into the second for 62.8 s before
the loss cutoff. Gate (sampled, 90 s): candidate vs v20_final 0.235/0.066 (improved), 0.083/0.235,
0.163/0.650 — mean 0.16 vs 0.32. Save restored and verified. Final policy
`runs/genichiro_20261216/v21_final.zip` (`3eac46ec…`).

Real comparison (`runs/genichiro_20261216/v21_real_eval`, sampled seed 20261028, 4 alternating fights
each, no assistance), pooled with v20_final's 3 earlier sampled fights:

| Policy | Fights | Boss HP damage per fight | Mean | Peak posture | Reached life 2 |
|--------|------:|--------------------------|-----:|-------------:|---------------:|
| v20_final | 7 | 30, 35, 20, 40, 10, 5, 100% | 34.3% | 39.3% | 1 / 7 |
| v21_final | 4 | 15, 15, 25, 20% | 18.8% | 26.6% | 0 / 4 |

No fight today got near the second deathblow. **Best policy at the end of the day:
`v20_final.zip`** — 1 first-life deathblow in 7 sampled real fights and the highest mean damage of
any policy tested today (v7 deterministic 17.8% over 9 fights, v7 sampled 11.7% over 3).

Next: train from `v20_final.zip` with two-life practice but a longer budget (one 2-hour block gave
a single life-1 take), or curriculum first on the life-1 break rate in sampled mode; measure in
real fights the rate of reaching life 2 and the damage dealt in life 2.

## 10. Evening extension (until 6 PM Eastern): v22, one-life sampled practice

The second life was reached in only 1 of 105 v21 practice episodes, so two-life practice gave
almost no learning signal there. The bottleneck is the first-life (posture-break) rate, which was
also where sampled-mode training showed real gains (v20). v22 (`ppo_genichiro_stochastic_v22`)
continues from `v20_final.zip` with the v20 settings (`--practice-lives 1`, 90 s episodes, 60 s
gate checks, gate parent `v20_final.zip`) until 22:20 UTC, then a sampled real comparison against
v20_final scored on boss damage and how often Genichiro's second life is reached.

### v22 result: no improvement over v20_final

15,518 collected steps, 63 practice episodes, 0 practice life-wins; one gate check (candidate
0.072 vs v20_final 0.406). Save restored and verified. Policy `runs/genichiro_20261216/v22_final.zip`
(`ddb24441…`).

Real comparison (`runs/genichiro_20261216/v22_real_eval`, sampled seed 20261028, 4 alternating fights
each, no assistance); v20_final pooled over all 11 of its sampled real fights today:

| Policy | Fights | Boss HP damage per fight | Mean | Peak posture mean | Reached life 2 |
|--------|------:|--------------------------|-----:|------------------:|---------------:|
| v20_final | 11 | 10, 5, 100, 30, 35, 20, 40, 30, 5, 25, 20% | 29.1% | 36.3% | 1 / 11 |
| v22_final | 4 | 25, 5, 15, 5% | 12.5% | 40.0% | 0 / 4 |

v22 keeps posture pressure up but converts less of it into HP damage. **End of day: `v20_final.zip`
remains the best policy** (1 first deathblow in 11 sampled real fights). Genichiro has two lives;
there are still 0 full wins and no second-life deathblow.

Short continuations (v21: 25.7k steps, v22: 15.5k) from v20_final have not improved it so far.
Next: a longer uninterrupted sampled-mode run from v20_final (several hours), judged on the real
first-deathblow rate over ≥10 fights before moving to two-life practice.
