# Genichiro session — December 22, 2026 (lab reflexes, v30)

Budget: until 7:00 PM Eastern. Plan from [December 21](20261221_genichiro_lab_counters.md):
fine-tuning `v27_final` toward the lab responses regressed three days running, so play the
responses directly instead.

## Reflexes (commits aa9d722, 207ac3c, e101079, ae7c1c0, 2541658)

`sekirogym/reflexes.py`: a 5 ms thread watches Genichiro's action. When a listed attack starts
within 6 m, it takes the controller, plays the response with the lowest hit rate in the agent's
own probe trials (Dec 19–20), and hands control back when the attack ends. The policy's inputs
are ignored meanwhile. Results with reflexes are labelled **policy + reflexes**.

| Attack | Reflex | Probe hit rate | No input |
|---|---|---:|---:|
| 3025 (perilous thrust) | deflect at 0.52 s | 2/14 | 11/15 |
| 3065 | deflect at 0.25 s | 0/7 | 8/8 |
| 3071 | backstep at 0.20 s | 0/4 | 4/5 |
| 3007 | jump at 0.30 s | 0/14 | 9/15 |
| 3022 (perilous sweep) | jump at 0.30 s | 0/4 | 5/5 |
| 3006 | hold guard | 1/12 | 4/12 |
| 3068 (added after batch 1) | hold guard | 0/9 | 0/9 |
| 3028 (added after batch 1) | hold guard | 0/3 | 2/3 |

- `evaluate_tutorial_fight.py --reflexes-for N` plays checkpoint N with reflexes; models trained
  with `--reflexes` (saved as `sekiro_reflexes`) always play with them, also in
  `benchmark_tutorial.py`.
- The reflex clock freezes and no input is sent while the game is paused (optimizer process
  suspension or menu), so a reflex never fires late or presses buttons in a menu.

## Real fights: `v27_final` with and without reflexes

`runs/genichiro_20261222/reflex_eval_b{1,2}`, stochastic policy (seeds 20261222–20261223), the
same checkpoint alternating without and with reflexes, 5 fights each per batch. Batch 2 used the
table with 3068 and 3028 added.

| Policy | Fights | First deathblows | Mean boss damage | Mean combat time |
|---|---:|---:|---:|---:|
| `v27_final` | 10 | 0 | 32.5% | 34.8 s |
| `v27_final` + reflexes | 10 | **2** (video-verified: batch 1 fights 6 and 8) | **41.5%** | **58.0 s** |

Batch 1 alone: reflexes 2/5 (59.0% damage) vs 0/5 (36.1%); batch 2: reflexes 0/5 (24.0%) vs
0/5 (29.0%), though reflex fights still lasted longer (49 s vs 35 s).
Both deathblows were followed by a death in Genichiro's second life (the Wolf entered it with
128 and 32 HP).

Reflex outcomes in the 10 reflex fights (hit / reflexes that pressed):

| Attack | Hit |
|---|---:|
| 3007 | 0/18 |
| 3065 | 1/11 |
| 3022 | 0/8 |
| 3071 | 1/10 |
| 3006 | 2/20 |
| 3068 | 0/6 |
| 3028 | 0/1 |
| 3025 | 9/24 |

**3025 depends on the Wolf's state.** When the Wolf's action read 790040 at the thrust's start,
the deflect worked 14 of 15 times; from 790060 it failed 7 of 7. Distance does not explain it
(almost all starts at 3.2 m). Training now logs the Wolf's state on every reflex and, in state
790060 only, samples one of five responses (deflect 0.52 or 0.40 s, jump, side-dodge, hold guard)
to find one that works.

## v30 training

`runs/ppo_genichiro_reflex_v30`, from `v27_final` with reflexes on, starting 06:10 Eastern. Same
settings as v29 (engagement reward, lr 1.25e-5, entropy 0.02, two practice lives, half of resets
in the second life, side-dodge) except no lab counters, perilous counters or perilous bonus,
which the reflexes replace.
06:10–11:58 Eastern: 195 episodes, 91,118 steps, **5 practice wins** (two simulated lives in one
episode; v29 had 0 in 254 episodes). Saved as `runs/genichiro_20261222/v30_noon.zip`
(sha 1235c922).

Reflexes in practice (hit / pressed): 3068 0/252, 3007 1/277, 3071 3/125, 3028 2/129,
3022 4/79, 3006 17/388, 3065 27/193, 3025 50/384. 3025 from state 790060: deflect 0.52 s 6/10,
deflect 0.40 s 8/17, jump 5/12, hold guard 5/13, side-dodge 6/16. No response fixes that state.

## Midday real fights: v30 against `v27_final`, both with reflexes

`runs/genichiro_20261222/v30_noon_eval`, seed 20261224, alternating.

| Policy | Fights | First deathblows | Mean boss damage | Mean combat time |
|---|---:|---:|---:|---:|
| `v27_final` + reflexes | 5 | **1** (video-verified: fight 1) | **53.0%** | **65.0 s** |
| v30 (91k steps) + reflexes | 5 | 0 | 22.0% | 30.6 s |

The fourth fine-tune in a row (v28, v29, v30) that improved in practice and got worse in real
fights. Training stopped here; the afternoon went to real fights with `v27_final`.

**Second lives.** In all three first deathblows today the Wolf entered the second life with
128, 32 and 128 of 320 HP and died to the grab 4100 (2 hits), 3076, or the rage combo 41500 and
3020. Losing less HP in the first life matters more than the second-life opening.

**Guarding lab (aborted).** A probe with a Wolf that only holds guard (`--driver guard`) got no
trials in 3 episodes: Genichiro idled (action 21000) 4 m away, and the guarding Wolf reads
790010, not 790060. So 790060 is not plain guarding; its meaning is still unknown.
