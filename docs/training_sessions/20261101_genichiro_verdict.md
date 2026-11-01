# Genichiro imitation experiment: no reliable combat improvement

Reviewed the completed November 1 run `ppo_genichiro_imitation_v14`. It ended at approximately 10:09 AM Eastern, before the 11:00 AM cutoff. Fresh process inventory found no game or Python controllers, and the live save SHA-256 matches the immutable pre-fight backup: `d6f2a39fa81972d1350551fbc7b23a8017d438b513fd5301171616086a6b3cce`.

The run saved **23,147 collected steps**, **87 completed PPO update records**, and **348 auxiliary rehearsal minibatches**. All **117 completed practice episodes were losses**, with zero simulated first-life breaks. Collected steps include partial experience that was not optimized; the initial 126-step low-HP attempt had no PPO update. Two plateau rejections caused rollback, one learning-rate/entropy adjustment, then an early stop. These are operational decisions using small practice samples, not proof that every rejected policy was worse than the parent.

## Actual real-fight comparison

Final evaluation compared the original October 24 policy with the **preserved imitation seed**, not the later rejected PPO weights. Original SHA-256: `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`. Imitation seed: `a0ec7d212bf57931cefd9a08801ca6f82dea5b9897f285937700eafa975858f9`.

| Policy | Completed real fights | Boss HP damage | Peak posture pressure | Duration | First lives / full wins |
| --- | --- | --- | --- | --- | --- |
| Original | 1 | 15.0% | 21.7% | 87.7 seconds | 0 / 0 |
| Imitation seed | 1 | 20.0% | 29.1% | 86.2 seconds | 0 / 0 |

Both ended in story exits with player HP reaching one. Telemetry remained in phase one with no boss HP depletion or life transition. The next original-policy attempt failed **before combat** because setup lost lock-on; it is inconclusive, not an additional policy loss. Evaluation stopped at that error, leaving just one completed fight per policy. Combat used frozen deterministic policies, read-only memory and no scripted deathblow assistance. Footage exists, but this review does not claim visual confirmation of a positive deathblow milestone.

Evidence: `runs/ppo_genichiro_imitation_v14/full_evaluation/20261101_114642/evaluation.json` and `attempt_01` / `attempt_02` telemetry and recordings. The small damage difference cannot establish reliable improvement. The earlier two-trial practice pilot's 35% versus 10% average HP damage was not established as a repeatable advantage in the final real comparison.

## What training changed

Rehearsal ran as implemented: four actor updates between PPO rollouts, with restored PPO learning rates. Logged rehearsal NLL fell from approximately 0.428 to 0.391. That measures matching the single successful recording, not boss-fight competence. The six frozen continuation checks produced no life successes and no material gain under the configured high-water criterion. Two cycles of three stale checks triggered rollback.

First 25 corrected-cutoff episodes versus last 25: boss HP damage **10.21% to 10.81%**, player HP damage **78.36% to 77.99%**, mean steps **164.6 to 169.8**, mean return **-8.01 to -7.70**. All fifty were losses. The initial 5%-HP episode is excluded from the first window because it used a different cutoff and entered a story exit. The corrected live cutoff was 35%; low-HP samples remained in rehearsal.

The last rejected trained candidate is archived separately at SHA-256 `064b8592c4527be36b23f7b368d6f0252cbd9a9daca6003145888db2db835ec2` (23,147 collected steps, PPO update counter 4410). After rollback, `latest.zip` has SHA-256 `240bac770469afbb7e89f4fc2d9ed88735e71abb0b725c3eee8f1bf102aba20d` and the imitation seed's weights/optimizer (update counter 3960), retaining the collected-step counter. It must not be described as a successfully improved 23,147-step policy.

## Remaining limitations

One successful self-generated trajectory did not establish a general defensive strategy. Better imitation loss and an encouraging initial pilot were insufficient evidence of combat learning. The current small-sample practice gate can bound an unproductive run, but cannot validate consistent real progress. Real evaluation still failed its second paired round during setup.

Recovery overhead also persisted: logs show 35 combat setups, six completed-episode pause recoveries and eleven rollout-pause recoveries. The farther entrance preparation code was used after scheduled worker reloads (97 logged terminal separations), but aggregate logs do not isolate a causal throughput gain. The 10 Hz collected-step count represents roughly 39 minutes of nominal policy interaction, while the run also spent time preparing, resetting, benchmarking and optimizing.

Two training notifications delivered MP4/GIF pairs; initial sample media was verified as 720p/24 fps with stereo AAC. Commits and report pushes succeeded; originals and rejected candidates remain preserved. No new training was started for this review.

**Verdict:** no first-life or full-fight breakthrough, and no reliable improvement established. The imitation-plus-PPO experiment ran and adapted, but did not solve the combat-learning failure.
