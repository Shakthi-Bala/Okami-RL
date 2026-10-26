# Genichiro: continue the demonstrated baseline until noon Eastern

Authorized cutoff: October 26, 2026, 12:00 PM America/New_York (16:00 UTC, epoch 1793030400). Training ends at 11:20 AM; forty minutes are reserved for recorded real fights and verified save restoration.

Run: `runs/ppo_genichiro_baseline_v9`. Supervisor session: `20261026_081604`. The source is the preserved October 24 policy with one visually verified first deathblow in three real attempts and no complete two-life victories. Its 54,899-step checkpoint SHA-256 is `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`. Today's `initial_policy.zip` is an exact copy. The first learner log confirms loading 54,899 source steps; today's collection counter starts separately.

The October 25 candidate remains preserved. Its three real attempts did not reproduce the first-life milestone. Today's source choice is deliberate, rather than silently choosing the newest or an older initial seed.

## Readiness evidence

`runs/ppo_genichiro_baseline_v9/control_validation/validation.json` passed and reports the pre-fight save restored before the supervisor launched. Evidence includes three actual pause/resume cycles with opposite movement responses, scripted attack damage of 15.0% boss HP, and two guard trials with three measured damage-free blocks each. Scripted deflect trials recorded no beneficial posture events. These checks verify input delivery, not learned defense or a victory.

The validation MP4 was probed: H264 1280x720 at 24 fps and AAC stereo at 48 kHz. Training clips use the same settings and system-loopback audio when available; GIFs are silent previews. Full-fight evaluation uses the existing separate screen recorder.

## Training and evaluation

- First-life simulated practice, normal player max HP, 35% loss cutoff, 60-second limit. The previous 5% cutoff experiment did not demonstrate benefit.
- PPO: learning rate 0.0001, gamma 0.995, entropy coefficient 0.01, 512-step rollouts, target KL 0.03. Continue the existing net-posture reward and per-component reward audits; no speculative reward change is claimed as improvement.
- Disable the short pressure-score promotion gates for this run. Save candidates without replacing the demonstrated parent. Recovery resumes today's latest checkpoint and optimizer.
- At the end, alternate parent and candidate in up to two recorded real attempts each, under the same conditions. Each attempt records its exact policy hash. This remains a small comparison; both actual deathblows require video review and no full win is inferred from practice.
- Dated hash-verified parent and candidate archives are written during hourly/final reporting under `runs/daily_checkpoints/2026-10-26/ppo_genichiro_baseline_v9/`. Original models remain intact; weights and personal saves stay outside Git.
- Discord updates, sampled GIF/MP4 clips, local report commits, bounded recovery, and final save restoration enabled. No Git push.

Validation: 56 offline tests passed, including immutable checkpoint archives, rejection of partial ZIP saves, alternating evaluation order, and existing recovery/control/reward checks. No combat improvement is claimed at startup. Consult `supervisor.json`, `episodes.csv`, and `optimization.jsonl` for actual progress.

Live startup confirmation, approximately 04:24 AM Eastern: completed PPO updates and saved checkpoints at 512 and 1,024 new steps. A separate dated candidate copy was hash-verified at 512 steps. Early episodes were losses with no first-life breaks. Terminal pause failures still caused checkpoint recovery, so the throughput problem remains. Discord startup status was delivered. The first training media request encountered a screen-capture stall; the recorder has bounded restart logic, but no training GIF delivery is claimed in this snapshot.
