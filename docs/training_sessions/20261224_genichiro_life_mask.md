# Dec 24: real fights with the second-life reflexes, and the life-feature finding

123 real fights with `v27_final` + reflexes (03:30-08:13 and 10:55-14:45). **28 first deathblows**
(23%), all checked in the video (one red and one grey boss life marker). Full two-life wins: **0**.

## Reflex table in real fights
- **3030 hold guard removed.** The lab (Dec 23) found hold guard avoided 3030 in 0 / 6 trials. In real
  fights 3030 hit through the held guard for 144 HP in 6 / 6 fights at 1.2-1.4 m, while the control arm
  (Dec 22 table, no 3030 reflex) took almost no 3030 damage. Removed after the first batch.
- **41500 hold guard (second-life rage combo) kept**: it held through the combo without damage in some
  second lives and was broken through for 128 HP in one.

## The policy stops attacking in the second life
In the first 14 second lives (all arms) the policy chose attack on 5-8% of its steps, against 36% in the
first life, and took at most 10% of Genichiro's second health bar. The observation includes a life
feature, `(life - 1) / (lives - 1)`, which is 1 in the real second life. `v27_final` only saw that value
in practice second lives, where the boss still uses his first-life moves.

Test (`evaluate_tutorial_fight.py --mask-life-for N`): keep the life feature at "first life" during the
second life. Nothing else changes, and in the first life the two arms are identical.

| Second lives (Dec 24) | Count | Attack share | Mean boss damage | Max | Median survival |
|---|---:|---:|---:|---:|---:|
| Life feature masked | 10 | 17% | **12.1%** | **35%** | 26 s |
| Life feature normal (both tables) | 18 | 5-8% | 3% | 10% | 18-26 s |

One-sided Mann-Whitney: boss damage p = 0.027, attack share p = 0.004. The 35% (fight `eval_d2#2`) and
15% (`eval_d2#5`) second-life damage are visible in the boss health bar in the video. Masked fights are
reported as *policy + reflexes + life mask*.

The Wolf still dies in every second life (grab 4100, 3062, 3016, 3020, 3067). Masking makes it fight
back; it does not yet make it survive long enough to break a second posture bar or HP bar.

## What went wrong
- **Disk full at 08:13.** 2,464 automatic pre-restore save backups (25 GB) and fight videos (~250 MB each,
  90 GB in `runs/`) filled the drive. Every batch after that failed, the last save restore failed, and
  my progress monitor had expired without being re-armed, so nothing ran from 08:13 to 10:37. With the
  user's go-ahead: old backups deleted (newest 20 kept), 366 videos of fights without a deathblow
  deleted (telemetry kept). Fixes: `restore_checkpoint` keeps only the newest 20 backups;
  `--prune-videos` deletes a fight's video when its telemetry shows no deathblow; the batch runner stops
  below 10 GB free, kills stalled batches, and backs off on repeated failures.
- The pre-fight save was restored and verified (sha256 prefix d6f2a39fa81972d1) before the afternoon
  batches and at the end.

## Next
- Keep the life mask for real fights.
- Second life still lasts ~26 s. Candidates: reflexes for the second-life killers (3062, 3016, 3020) from
  probe trials with the mask on, and fine-tuning with masked real second-life starts.
