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

Results are appended below when the session ends.
