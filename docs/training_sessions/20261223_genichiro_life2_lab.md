# Dec 23: second-life attack lab

Plan: measure responses to the attacks that end Genichiro's second life (grab 4100, rage combo 41500, 3067)
and to 3030, add the winners to the reflex table, then spend the rest of the session on real fights with
`v27_final` + reflexes. Only the lab part ran (see "What went wrong").

## Lab (04:10-06:56, `scripts/probe_perilous.py`)
70% of episodes started in the real second life (scripted deathblow), with the existing reflexes playing
for attacks not under test. 156 trials in two runs (97 with early timings, 59 with late timings).

| Attack | No input | Best response | Note |
|---|---:|---|---|
| 3030 | hit 8/9 | hold guard: 0/6 | every dodge and jump timing was hit at least half the time |
| 41500 (rage combo) | hit 4/10 | hold guard for 2.5 s: 1/9 | lasts over 2.5 s, hits land 0.7-2.1 s in |
| 4100 (grab) | hit 3/4 | none | connects ~1.28 s in, starts within 1 m; 0.15-0.9 s jumps/dodges/guard all hit |
| 3067 | 0/1 | - | too rare to measure (7 trials) |

Added to `LAB_REFLEXES`: 3030 hold guard, 41500 hold guard with a 2.5 s window (reflexes now take an
optional per-attack window).

## What went wrong
At 06:56 the lab was stopped early with the STOP file so real fights could start. The STOP check raised
during the next reset; the probe restored the pre-fight save but the process stayed alive (non-daemon
env threads), so its completion never arrived and the real-fight batches were never started. No real
fights ran today. Fixed: the probe now always exits after cleanup.

## Next
Run the real-fight batches (`runs/genichiro_20261223/run_batches.sh`: `v27_final` + updated reflexes)
and compare with Dec 22 (16 first deathblows in 71 with the old table).
