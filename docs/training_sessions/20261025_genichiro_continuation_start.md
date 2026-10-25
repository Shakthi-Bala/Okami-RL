# Genichiro continuation: lower-HP practice from the verified deathblow policy

Startup snapshot, October 25, 2026. User cutoff: **14:00 America/New_York** (18:00 UTC).

The new run, `ppo_genichiro_continuation_v8`, starts from an exact, preserved copy of yesterday's 54,899-step policy. Its SHA-256 matches the policy recorded in the real evaluation that produced the visually verified first deathblow. Yesterday's policy and results remain preserved in `ppo_genichiro_verified_v7`.

## Practice and comparison settings

- One simulated life, normal 320 maximum player HP, 90-second episode limit.
- Loss cutoff reduced from 35% to **5% HP**. The verified real deathblow occurred at 32/320 HP (10%), below the previous practice cutoff. This change allows practice to reach that state; deaths still require verified file-checkpoint restoration.
- Net-posture reward, learning rate 0.0001, gamma 0.995, entropy coefficient 0.01, PPO rollout length 512, target KL 0.03.
- Frozen policy comparisons use the same HP cutoff and reward mode, with trials up to 60 seconds and a bounded comparison budget. They no longer silently use the old 35% cutoff and 30-second trials.
- New-run step counters start at zero; the parent checkpoint's 54,899 steps are recorded separately in `continuation.json`.

## Control evidence

Today's captured trials verified three actual pause/resume cycles, opposite stick responses, and attack damage. The fixed scripted deflect routine produced no repeatable posture effects. Guard telemetry, however, showed **three and four distinct damage-free blocks in two trials**: player posture decreased during enemy attacks without HP loss through the following three 10 Hz ticks.

The readiness criterion now accepts repeatable measured guard responses or repeatable defensive boss-posture effects. It verifies defensive input delivery, not successful deflect timing or boss completion. Four new offline checks reject delayed HP damage, missing follow-up samples, non-guard actions, and insufficient repetition.

The original validation report is preserved unchanged. `control_evidence_review.json` records the revised criterion, event evidence, and hashes of the raw report and telemetry. The obsolete scripted-deflect-only retry was stopped; the verified save was restored before direct supervision began.

## Actual startup evidence

All **52 offline tests passed**. The live trainer loaded the selected 54,899-step source policy, collected new combat data, completed a PPO update, and saved `latest.zip` at **512 new steps**. The initial five completed episodes were losses; no new practice win or full victory is claimed. Checkpoint recovery remains necessary when menu or lock-on preparation fails.

The episode-3 GIF and MP4 were delivered to Discord. The MP4 was probed as H.264 1280 x 720 with AAC 48 kHz stereo system-output audio. No microphone is used.

Active supervisor session: `20261025_085050`. Current status is `runs/ppo_genichiro_continuation_v8/supervisor.json`, not the earlier validation wrapper's stopped/failed status. Training is bounded to **13:35 Eastern**, with the final 25 minutes reserved for recorded, read-only, two-life evaluation and save restoration before 14:00. Local report commits use descriptive result titles; no push is performed.

Inspect `continuation.json`, `control_evidence_review.json`, `optimization.jsonl`, `episodes_detail.jsonl`, and the final evaluation report for the result. Comparisons with yesterday's practice totals must account for the different HP cutoff and episode limit.
