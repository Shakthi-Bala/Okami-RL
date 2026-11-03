# Six-frame Genichiro experiment: no reliable combat improvement

The session started at **5:54 AM Eastern on November 3** and ended at **7:59 AM**, approximately six hours before the authorized 2 PM limit. Training stopped after the second rejection threshold, not because its time budget expired. The supervisor's final `budget_complete` label is misleading in this case: `training_stopped_reason` records the early-stop cause.

## What happened

The first frozen check rejected a candidate that repeatedly attacked without dealing boss HP or posture damage. The supervisor preserved that candidate, restored the history seed, halved learning rate from 0.000025 to 0.0000125, and increased entropy from 0.01 to 0.02. Three further checks failed to beat the retained pressure high-water mark. The second rejection then stopped training. This was the configured bounded retry behavior; no further experiment was automatically designed during the remaining time.

Run `ppo_genichiro_history_v16` collected **24,725 steps**, logged **95 completed PPO optimization records**, and completed **103 practice episodes, all losses**, with zero simulated life breaks. Some collected partial rollouts are not optimized. Six-frame actor/critic inputs did learn nonzero weights, but that is execution evidence rather than fighting improvement.

The first 20 versus last 20 practice episodes had mean accumulated boss HP damage of 12.08% versus 14.83%, player HP damage of 81.05% versus 80.23%, and returns of -8.07 versus -7.49. All forty were losses. These small training-statistic changes did not produce a life success or reliable frozen-policy improvement.

The final frozen check, two trials per policy, recorded:

| Controller | Mean boss HP damage | Mean peak posture pressure | Life breaks |
| --- | --- | --- | --- |
| Preserved history seed | 20.03% | 45.91% | 0/2 |
| Trained history candidate | 2.50% | 8.18% | 0/2 |

The candidate remained near the boss for approximately 94% of ticks, so this was not the earlier distant-strafing collapse. The final small sample suggests regression; it is not a precise estimate of relative skill. No continuation candidate achieved the configured material-gain criterion across the four checks.

## Real evaluation did not complete

The selected real-evaluation candidate was the separately preserved trained archive, SHA-256 `65dab61f849c42bbe67dc3078a6c32af6999658083b14513ca0fd42804b355ec`, with PPO update counter 4670. Candidate selection correctly avoided substituting the rolled-back seed.

However, the first original-policy attempt failed **before policy combat was released**, with `Evaluation setup lost boss lock-on; attempt not released to policy`. The evaluator then stopped. Consequently, there were **zero completed real comparison fights**, and the trained history policy has no completed real-fight evaluation from this session. This setup failure is not a policy loss. Zero verified wins must not be described as a completed two-life benchmark.

`latest.zip` was rolled back to seed weights/optimizer while retaining the 24,725 collected-step counter (update counter 3960; SHA-256 `408d08cf8bd685e55b9e13a96b990c63a7b70ac8f0115eef9d6065c30bcc0162`). It is not a newly improved 24,725-step policy. The original source and rejected trained archives are preserved separately.

## Operational evidence and remaining problems

Logs contain 95 native optimizer suspend/resume pairs, zero optimizer-pause recoveries, seven completed-episode pause recoveries, and eighteen combat setups. Approximately 41 minutes of nominal 10 Hz interaction were collected within the roughly two-hour session, including preparation, frozen checks and reset overhead. These numbers do not demonstrate combat improvement.

Two training MP4/GIF notification pairs were delivered. The first MP4 was independently verified as 1280x720, 24 fps, with AAC 48 kHz stereo system-loopback audio. These are training samples, not victory footage.

The experiment shows that adding half a second of history alone did not solve this configuration. Previously recorded control probes identified grabs/clinch sequences at action 4100 and a perilous warning around several held-guard damage events. The broad 3000-series attack flag and 23-ID vocabulary still omit a dedicated 4100 representation. The 35% player-HP practice cutoff and simulated life refills also remain different from actual low-HP, two-deathblow combat. These are concrete remaining limitations, not proof of a single cause. Move-specific response validation, appropriate threat inputs and a faithful deathblow task remain necessary work before another unchanged long PPO run is justified.

The status review at approximately **2:10 PM Eastern** found no Python/Sekiro controllers. The live save SHA-256 independently matched the immutable pre-fight backup, `d6f2a39fa81972d1350551fbc7b23a8017d438b513fd5301171616086a6b3cce`. Automatic result commits were pushed successfully. No training was restarted after the authorization cutoff.

Evidence: run `supervisor.json`, `optimization.jsonl`, `episodes_detail.jsonl`, the four `engagement_checks/*/decision.json` files, and `full_evaluation/20261103_105443/evaluation.json`. This verdict audits telemetry, logs and recording metadata; it claims no new visually verified deathblow.
