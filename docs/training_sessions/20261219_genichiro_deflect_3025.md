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

## Training v27: what changed during the run

- **04:36:** started with the deflect window at observed 0.35–0.50 s. The first 22 episodes showed
  deflects at the right ticks still hit 68%: at 10 Hz the observed attack start lagged the real one
  by 0–0.1 s, so the policy could not tell which tick lands in the window.
- **05:04 (commit 7a315ed):** the 5 ms guard thread stamps each boss action change and the env uses
  that stamp, so observation 7 is exact; window moved to 0.46–0.56 s. 3025 hit rate 64% → 56%.
- **07:05 (commit 496325f):** the policy still deflected at every tick of 3025 (10–40% each), so the
  prior became +3.5 for deflect at 0.46–0.56 s and −2.5 at 0.15–0.45 s. Deflects moved to the window
  tick, and 3025 near the Wolf was hit **45% (67 cases)**, from 60–64%.
- **08:17:** one trainer crash, "Second-life start HP not applied" (2 of ~75 second-life resets); the
  supervisor relaunched it. The write is now retried (commit 611ac04).

Training ended at 09:33: **56,630 steps, 193 episodes, 1 practice win** (episode 153, a full
two-life practice win from life 1 in 60.5 s; v26 had 0 in 346). Save restored (`d6f2a39f…`).
`v27_final.zip` sha256 `769ae0dd…`.

## Real fights: v23_final against v27_final

20 sampled real fights, alternating, two batches of 10 (seeds 20261191, 20261192), 09:33–10:49.
Output in `runs/genichiro_20261219/v27_real_eval_b{1,2}`. Save restored after both batches.

| Policy | Fights | First deathblows | Mean boss damage | Damage per fight |
|---|---:|---:|---:|---|
| `v23_final` | 10 | 0 | 16.6% | 10, 5, 5, 16, 15, 40, 15, 25, 30, 5 |
| **`v27_final`** | 10 | **2** | **39.5%** | 55, 15, **100**, 25, **100**, 10, 25, 40, 5, 20 |

Both deathblows were verified in video (boss life markers: two red, then one red and one grey, with
the deathblow animation between):
- batch 1 fight 6: posture broken at 50.9 s, deathblow at 53.6 s, second life from 55.8 s
  ([clip](../media/genichiro_v27_deathblow.mp4); full clip in `attempt_06/deathblow_clip.mp4`);
- batch 1 fight 10: posture broken at 32.8 s, deathblow at 35.4 s, second life from 37.7 s.

The Wolf lost in Genichiro's second life both times. No full two-life win yet.

Perilous attacks within 6 m in these fights: `v27_final` 18 seen, 5 hit (28%; **3025: 2 of 12**);
`v23_final` 12 seen, 6 hit (50%; 3025: 6 of 10).

**Verdict:** `v27_final` is the new best policy. It is the first policy whose real-fight damage clearly
exceeds `v23_final`'s in the same session (39.5% against 16.6%), with 2 first deathblows in 10 fights
(`v23_final`: 3 in 50 over all sessions), and the deflect timing learned in practice carried over to
the real fight (3025 hit 17% against 60%).

## Next

1. Fine-tune from `v27_final` with the same setup; the life-2 phase is now what loses the fight.
2. Check Genichiro's life-2 attacks for new perilous IDs (the Wolf dies there both times).
3. Judge again by 10+ real fights per policy.
