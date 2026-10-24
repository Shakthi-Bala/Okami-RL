# Genichiro result: one visually verified first deathblow, no full victory

Reviewed October 24, 2026, after the unattended session. Training stopped and the verified pre-fight checkpoint was restored.

## Real evaluation

The frozen policy took Genichiro's first actual life in **one of three recorded attempts**. Video from attempt 2 shows two red boss life markers before the deathblow, Wolf performing the deathblow, one marker becoming gray, and combat continuing with one red marker and refilled boss HP. Review frames at approximately video seconds 49, 51, and 53 confirm the transition.

This was policy-driven: deathblow assistance was disabled, the training guardian was stopped, and combat memory was read-only. Telemetry records boss HP at 1 and posture at zero around fight seconds 50.0–52.2, then full boss HP at 52.3. Wolf had 32/320 HP during the transition.

**There were no full two-life victories in the three attempts.** A single first-life success does not establish reliable boss completion.

Local evidence under `runs/ppo_genichiro_verified_v7/`:

- `full_evaluation/20261024_095457/evaluation.json`
- `full_evaluation/20261024_095457/attempt_02/fight.mp4`
- `full_evaluation/20261024_095457/attempt_02/states.jsonl`
- `review/first_real_deathblow.mp4` (14-second review excerpt; silent)
- `review/first_real_deathblow.gif`

## Training trend

The run recorded 286 completed practice episodes, 54,899 saved collected timesteps, and 103 completed-update log records. Compare the first and last 50 practice episodes:

| Metric | First 50 | Last 50 |
|---|---:|---:|
| Mean boss HP damage | 11.49% | 13.72% |
| Mean policy steps per episode | 168.74 | 236.50 |
| Mean episode return | -7.079 | -6.914 |
| Simulated first-life breaks | 0 | 0 |

These descriptive changes suggest partial improvement, not a controlled estimate of reliable success. All 286 practice episodes ended in loss. Practice stopped at 35% player HP; the real evaluation continued below that cutoff, including the first deathblow at 10% player HP. Practice failure counts and the real first-life result therefore measure different conditions.

The last short frozen-policy comparison favored the candidate: mean boss HP damage increased from 15.0% to 20.0%, and mean peak posture pressure from 30.2% to 53.3%. Each policy had only two attempts, so this is provisional evidence. The session included one rollback and two promotions.

The useful result is an actual first-life deathblow plus modest damage improvement. Second-life completion and repeatability remain unproven. Menu failures still consumed time through checkpoint replay, although recovery preserved the learner's completed rollouts.
