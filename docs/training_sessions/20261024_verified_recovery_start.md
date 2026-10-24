# Opening Genichiro: recovery-verified startup

Snapshot: October 24, 2026, approximately 06:02 Eastern. User cutoff: 13:00 Eastern.

The live control gate passed before PPO resumed. It verified three actual menu pause/resume cycles, opposite stick movement, attack effects, and defensive posture effects in two separate deflect trials. In the passing gate, scripted attacks dealt 15.0% boss HP damage and reached 25.8% posture pressure; two deflect trials each reached 4.5% posture pressure. These are scripted diagnostics, not learned victories or proof of perfect deflections.

The learner subsequently saved a policy at 1,681 collected steps. Two completed PPO updates are recorded in `optimization.jsonl`, at steps 512 and 1,681. Early interrupted workers also collected partial rollouts, so the collected-step counter is not a count of optimized samples. The first eight completed episodes were losses, with no first-life breaks. Improvement has not been established.

## Repairs and checks

- Require stable visual menu detection before accepting pause/resume.
- Keep HP damage across menu transitions in the reward calculation.
- Request episode media before waiting for the menu, preserving actual policy footage.
- Return valid completed episodes when their subsequent pause fails, then rebuild from the verified file checkpoint.
- If a rollout-end pause fails, close the game and restore the checkpoint, finish PPO optimization on the collected combat rollout, and reset the vector environment and learner observation together before collecting again.
- Keep menu checks in place: no menu frames are accepted as combat actions.

All 46 offline tests passed, including a real two-rollout PPO regression with a forced pause failure. Live recovery also retained the same learner process through a checkpoint reload and completed its next update at step 1,681. Menu inputs remain intermittent; recovery still costs a replay of the opening sequence. Sustained throughput and learning quality need the remaining session's evidence.

Posted validation clips were probed as H.264 1280 x 720 with AAC 48 kHz stereo system-output audio. GIFs are smaller previews. No microphone is used.

## Active supervision

Run: `ppo_genichiro_verified_v7`. Current direct supervisor session: `20261024_095457`. The earlier validation wrapper ended during controlled debugging; `supervisor.json` is the active status source.

The supervisor resumes `latest.zip`, uses the net-posture reward with terminal HP captured before safety refill, compares frozen policies before promotion, posts Discord updates/media, and commits local reports without pushing. It is configured to finish before 13:00 Eastern: training around 12:30, followed by a reserved 25-minute recorded two-life evaluation and verified save restoration.

Local evidence under `runs/ppo_genichiro_verified_v7/`:

- `control_validation_20261024_093014_1/validation.json`
- `supervisor.json`, `train.log`, `episodes.csv`, `episodes_detail.jsonl`
- `optimization.jsonl`, `latest.zip`, `samples/`, `full_evaluation/`

Practice uses simulated posture breaks. A real two-life victory requires deathblow evidence and video review; none is claimed here.
