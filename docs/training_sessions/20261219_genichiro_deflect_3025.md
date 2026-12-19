# Genichiro session — December 19, 2026 (counter attack 3025)

Budget: until 11 AM Eastern (16:00 UTC). Plan from [December 18](20261218_genichiro_realfight.md):
measure which response beats perilous attack 3025 before training again.

## Scripted test of responses to 3025

`scripts/probe_perilous.py` (commits c2ecac9, 67d82e8): `v23_final` fights practice episodes;
a 5 ms memory poller detects the start of 3025 within 6 m, takes over the controller and plays
one fixed response at a fixed delay, then records whether the Wolf lost HP. 142 trials in 99
episodes (02:22–04:30 Eastern); 16 trials where Genichiro cancelled 3025 before 0.55 s are left
out. Output: `runs/genichiro_20261219/probe_3025/trials.jsonl`.

| Response | Trials | Hit | Blocked (posture only) |
|---|---:|---:|---:|
| no input | 12 | 92% | 0 |
| deflect at 0.30 s | 14 | 93% | 1 |
| deflect at 0.38 s | 12 | 42% | 7 |
| deflect at 0.45 s | 13 | 54% | 6 |
| **deflect at 0.52 s** | 13 | **15%** | 10 |
| deflect at 0.60 s | 13 | 100% | 0 |
| side-dodge left at 0.35 / 0.45 s | 13 / 13 | 54% / 23% | — |
| side-dodge right at 0.35 / 0.45 s | 12 / 11 | 42% / 36% | — |

3025 lands at 0.62 s (median; 0.60–0.72). It is a blockable thrust: a deflect about 0.1 s before
it lands blocks it 85% of the time. Yesterday's conclusion that nothing beats 3025 came from
policy traces, where the deflect timing was never this precise.

**Action-ID flicker.** The boss action ID reads 9999 for ~15 ms inside many attacks (in 28 of the
first 41 probed 3025s, at 0.41–0.43 s). A 10 Hz read landing on it showed the policy an "other"
action and reset the attack timer just before the deflect moment (about 10% of 3025s in v26's
training). The env now reports the previous action ID through 9999 (commit ad9c4f6).

## v27: per-attack counters

`--perilous-counters` (commit ad9c4f6, window set from the test):
- reward +0.3 when a perilous attack near the Wolf ends with no HP lost and its counter used:
  deflect for 3025, dodge or jump for 3022 and 3062;
- `PerilousCounterPolicy`: deflect logit +2 for 3025 at observed 0.35–0.50 s (the observed start
  lags the real one by 0–0.1 s), dodge/jump bias for 3022 and 3062 as on December 18.

Otherwise as v26: from `v23_final`, full-HP practice (5% loss threshold), half the episodes
starting in life 2, side-dodge, sampled policy, 25-minute chunks. Training until 09:35 Eastern,
then 20 alternating real fights, `v23_final` against `v27_final`, until 11:00.
