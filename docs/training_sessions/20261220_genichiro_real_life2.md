# Genichiro session — December 20, 2026 (real second-life practice)

Budget: until 11 AM Eastern. Plan from [December 19](20261219_genichiro_deflect_3025.md):
fine-tune from `v27_final` and look at Genichiro's second life, where the Wolf now dies.

## What kills the Wolf in the second life

Genichiro's real second life opens with a scripted rage combo: about 4.4 s of strikes, boss
action ID **41500**, while he says "I... will not be defeated... I cannot!". It appeared in
every real fight that reached his second life (v20, v23, v24, v25 and both v27 fights on
December 19). It did most of the damage in those second lives (351 of 398 HP in the two v27
fights). It is not in the policy's attack vocabulary, so the policy sees only "unknown
attack".

Practice never showed this opening. Practice lives are emulated by refilling Genichiro's HP
and posture, so there is no real deathblow and no real second life. 41500 appeared only 5
times in v27's 193 practice episodes, each time right after a deathblow animation (12000)
that slipped through the refill.

## `--real-life2` (commit 3cf9274)

Second-life practice starts begin with a scripted real deathblow:
- the guard stops refilling the boss;
- posture is set to 1 and the Wolf attacks until the posture break (8551) and the deathblow
  (12000) land;
- the policy takes over when Genichiro gets up.

The session reloads after any real deathblow, so first-life episodes always face his real
first life. A live test showed 41500 within 0.5 s of the hand-over in both episodes.

## v28 training

`runs/ppo_genichiro_reallife2_v28`:
- from `v27_final`, with the v27 flags plus `--real-life2`
  (`--life2-start-fraction .5`, Wolf HP 25–80% at second-life starts);
- 02:25–09:15 Eastern;
- 154 episodes, 42,627 steps, 0 practice wins.

Reloads made it about half as fast as December 19 (193 episodes). One trainer crash, at
07:41, after two game launches timed out; the supervisor relaunched. 1 of 77 scripted deathblows
missed and the reset recovered.

| Episodes (by thirds) | First-life starts: mean boss damage | Real second-life starts: mean boss damage, length |
|---|---:|---:|
| first | 24.3% | 8.1%, 21 s |
| middle | 26.3% | 9.8%, 21 s |
| last | 23.1% | 9.0%, 19 s |

HP lost to the 41500 combo fell from 40 (mean of the first 10 real second lives) to 14 (the
last 10). The Wolf still died about 20 s into every real second life, to other attacks.
No practice second life was won.

## Real fights (10 per policy, seeds 20261201–20261202)

`runs/genichiro_20261220/v28_real_eval_b{1,2}`, stochastic policy, alternating policies.

| Policy | Fights | First deathblows | Mean boss damage | Mean combat time |
|---|---:|---:|---:|---:|
| `v27_final` | 10 | **1** | **32.5%** | 33.8 s |
| `v28_final` (sha 1cd9e000) | 10 | 0 | 27.5% | 33.3 s |

The v27 deathblow (batch 1, fight 9) is verified on video: deathblow mark, deathblow
animation, life markers from two red to one red and one grey. The Wolf entered the second
life with **32 of 320 HP** and died 3 s later, during the 41500 combo.

Over December 19–20, `v27_final` has **3 first deathblows in 20 real fights**. In all three,
the Wolf entered the second life with 32–224 HP.

## Verdict

v28 does not beat `v27_final`; `v27_final` stays the best policy. Training against the real
second-life opening worked mechanically and cut combo damage in practice. But 42k steps
spread over both lives did not make the policy better in either. The Wolf's HP when the
second life starts is as much the problem as the second life itself.

## Next (morning plan)

- Spend first-life practice on taking less damage, not only on dealing it, so the Wolf reaches
  the second life with more HP.
- Run the scripted test (`scripts/probe_perilous.py`) on 41500, using `--real-life2`
  starts to trigger it, to find a response that avoids the combo (backing off, guard, deflect
  timing).
- Keep judging by 10+ real fights per policy.

## Afternoon: attack lab (14:45–16:30)

`scripts/probe_perilous.py` now tests several attacks at once, rotating responses per
attack (commit 98b03dc). `v27_final` fought between trials; at each start of a probed attack
within 6 m, the lab took over the controller and played one fixed response.

Results: 422 trials in 96 episodes, `runs/genichiro_20261220/attack_lab/trials.jsonl`. Trials
where Genichiro was interrupted or cancelled the attack before it would land are left out.
Rate = how often the Wolf lost HP.

| Attack | Lands | Best responses (hit rate) | No input | Hold guard |
|---|---:|---|---:|---:|
| 3065 | 0.3 s | **deflect at 0.25 s (0/7)**, **dodge back at 0.2 s (0/6)** | 8/8 | 7/8 |
| 3071 | 0.25 s | **dodge back at 0.2 s (0/4)**; everything else 4/4 or 4/5 | 4/4 | 4/5 |
| 3007 | 1.2 s | **jump at 0.3 s (0/8)**, side-dodge at 0.3 s (1/6) | 9/9 | 10/10 |
| 3022 | 0.7 s | **side-dodge (0/4)**, **jump (0/4)** at 0.3 s | 5/5 | 3/5 |
| 3006 | 0.5 s | hold guard (1/5); others 50–100% | 4/6 | 1/5 |
| 3028 | 1.6 s | too few trials (14 valid) | | |
| 3068 | 0.6 s | almost always cancelled early (8 valid of 71) | | |

**Each attack needs a different response,** sometimes very early: 3065 and 3071 must be
answered within 0.2–0.25 s. Guard and late deflects fail against almost all of them. A
backstep beats 3065 and 3071 but loses to 3007 and 3025. Since December 18 the policy's
dodge action is always a side-step, so it has no way to backstep.

## Next session

- Turn this table into per-attack nudges and rewards, as for 3025 (`PerilousCounterPolicy`,
  `COUNTER_RESPONSES`): deflect early for 3065, jump for 3007 and 3022, dodge for 3071.
- Make the dodge direction per attack: a backstep for 3065 and 3071, a side-step otherwise.
- Train from `v27_final` and judge by 10+ real fights per policy.
- More lab trials for 3006, 3028 and 41500 (with `--real-life2` starts).
