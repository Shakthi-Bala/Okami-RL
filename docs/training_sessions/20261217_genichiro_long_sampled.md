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
