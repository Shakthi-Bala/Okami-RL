# Genichiro continuation: checkpoint lineage verified, no first-life progress reproduced

Reviewed October 25, 2026, after training and recorded evaluation completed. The game is closed and the pre-fight checkpoint was restored.

## Outcome

The run collected 70,085 new policy steps across 251 completed practice episodes, with 132 completed-update records. There were zero practice first-life breaks. All three real evaluation attempts remained in phase 1; no first-life depletion or full victory was recorded. Yesterday's policy had one visually verified first deathblow in three real attempts. Today's result does not reproduce that milestone, and three attempts per day are insufficient for a reliable statistical comparison.

Today's minimum observed boss HP across the three real fights was 1,358, 1,518, and 1,278 out of 1,598. Their recorded durations were approximately 67, 66, and 72 seconds before story exit.

## It did continue from yesterday's checkpoint

Yesterday's `ppo_genichiro_verified_v7/latest.zip` and today's preserved `ppo_genichiro_continuation_v8/initial_policy.zip` have the identical SHA-256:

`361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`

The first worker log explicitly records loading that 54,899-step source policy. The new day's collected-step counter started at zero; the learned policy and saved optimizer were loaded. The final candidate is different, with SHA-256 `3879ec640113aa8da6e4ea90db355d60c75dbbf8ebbb69989fc70f15af4da46b` and 70,085 new collected steps. Sixteen step-checkpoint files were also saved under the run's `checkpoints/` directory.

## Observed limitations

- **The lower HP cutoff did not produce successful practice.** Reducing it from 35% to 5% allowed low-HP states but episodes lost an average of 99.0% player HP, with no first-life breaks. Mean boss HP damage increased only from 15.29% in the first 50 episodes to 18.15% in the last 50; player HP loss stayed approximately 99%.
- **Model selection was too weak to establish real-fight improvement.** Comparisons used two practice trials per policy and a score based on boss HP damage plus half of peak posture pressure. The run rolled back once, retained once, and promoted once, despite no first-life success. Final real evaluation used the latest weights, after further updates beyond the last comparison winner. The practice winner and final candidate are therefore different checkpoints.
- **Recovery consumed much of the window.** Logs contain 131 successful combat setups, 78 completed-episode pause recoveries, 18 rollout-end pause recoveries, and 27 reset-recovery messages. The training window was 8.74 hours; 70,085 steps at the nominal 10 Hz represent about 1.95 hours of policy interaction. Other time included preparation, reloads, menus, comparisons, and optimization.
- **The training task remains a first-life proxy.** Full two-life completion was evaluated but not trained end to end. Reliable first-life success and adequate remaining player HP have not been established.

These observations identify concrete weaknesses; this single run does not isolate each change's causal contribution. Starting from learned weights does not guarantee that subsequent PPO updates improve them. The change to a 5% cutoff and the small pressure-based comparisons did not demonstrate the intended benefit.

## Preserved daily policies

Hash-verified, separate copies now exist locally:

- `runs/daily_checkpoints/2026-10-24/verified_first_deathblow_361fc1dabb47.zip`
- `runs/daily_checkpoints/2026-10-25/final_candidate_3879ec640113.zip`
- `runs/daily_checkpoints/2026-10-25/practice_comparison_candidate_e94a12b3055d.zip`

Each has JSON metadata. `runs/daily_checkpoints/index.json` records lineage and keeps yesterday's demonstrated policy separate from today's unproven candidates. Original checkpoints remain unchanged. Model files remain local and excluded from Git.

The validation launcher now requires an explicit parent checkpoint instead of silently defaulting to an old 5,000-step seed. This prevents an accidental old-seed start in future launches; that old default was **not used for today's run**. Both launcher regression checks passed.

Before replacing the demonstrated baseline, a candidate needs repeated matched real-fight evaluation rather than promotion based only on a small pressure-score comparison. No further fights or training were started after today's cutoff.
