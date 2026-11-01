# Genichiro: successful-trajectory imitation followed by PPO

Authorized window: November 1, 2026, until **11:00 AM America/New_York**. Daylight saving time has ended: the cutoff is **16:00 UTC**, epoch **1793548800**. Training must end by 10:20 AM Eastern, leaving forty minutes for recorded real comparison and save restoration. No victory or improvement is asserted at startup.

October 31's plateau detector stopped training after 24,688 saved steps, 117 completed CSV episodes and no practice wins. Two rejections reduced the learning rate and restored the original policy. The final comparison consequently used two copies of the original policy weights, distinguished only by checkpoint metadata. All four real attempts stayed in phase one. Stopping the plateau was useful operationally, but it did not produce a better fighter.

## New learning method

Instead of another pure PPO continuation, this experiment rehearses the agent's own video-reviewed October 24 successful first life. The source policy remains unchanged at SHA-256 `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`. The recording is `runs/ppo_genichiro_verified_v7/full_evaluation/20261024_095457/attempt_02/states.jsonl`, SHA-256 `4373be1cf5c0ba61c4deb1f0e11235220b65f43de59c3e7bb27718960e7fd82e`. It is self-generated behavior from one successful first life followed by an eventual loss, not a human expert demonstration or a full victory.

Only the first 52.3 seconds, before the recorded second-life transition, are used. Reconstructed pre-action observations preserve action ID age and the previous action. Old telemetry omits nearby actors, so reconstruction is checked against the source policy: **99.62% recorded-action agreement** over 523 samples. The dataset has 423 training samples and 100 validation samples held out in contiguous five-second blocks. Adjacent temporal correlation and a single successful trajectory limit generalization claims.

A separate imitation candidate uses supervised actor updates, leaving critic weights unchanged. It selects the lowest held-out action negative log likelihood subject to mean KL from the original policy at most 0.05. For the first candidate, held-out NLL falls from 0.522 to 0.435, while held-out greedy agreement falls from 100% to 92%. Both measures are reported: better likelihood alone does not demonstrate a better fighter. Candidate SHA-256: `a0ec7d212bf57931cefd9a08801ca6f82dea5b9897f285937700eafa975858f9`.

A bounded frozen parent/candidate practice pilot runs before selecting the continuation. The initial candidate is not automatically promoted based on offline loss. During optional subsequent PPO continuation, one small actor rehearsal update (learning rate 0.00001, up to 128 training examples) occurs only between completed PPO rollouts, with simulation paused or closed. PPO optimizer learning rates are restored after rehearsal; critic weights, observations, action meanings and timestep counters are unchanged by the auxiliary update. Rehearsal counts are logged separately in `imitation.jsonl`.

## Evaluation and safety

The supervisor now preserves a materially improved practice candidate for final evaluation before later rollback can erase it. If there was no such candidate, the last tested candidate archive remains available. Final comparison can explicitly use the original October 24 policy, rather than comparing two renamed parent copies. These choices and policy hashes must be read from actual final reports.

The immutable pre-fight save, normal max HP and read-only real evaluation remain mandatory. Practice refills and simulated life breaks remain clearly distinguished from real deathblows. Per-reset menu, movement and lock-on checks still apply; repeated setup/check failures and repeated plateaus stop further training. Discord media is optional; verify actual delivery and audio. Report commits and pushes remain enabled under the user's session instructions. Local secrets, saves, weights and INFO.md remain ignored.

Offline validation: 78 tests passed, including pre-action observation reconstruction, phase-two exclusion, actor learning without critic changes, restoration of PPO learning rate, and rehearsal ordering before the next rollout and any recovery reset. Actual pilot results and the selected run configuration will be appended once known.
