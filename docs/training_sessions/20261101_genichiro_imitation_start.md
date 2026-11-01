# Genichiro: successful-trajectory imitation followed by PPO

Authorized window: November 1, 2026, until **11:00 AM America/New_York**. Daylight saving time has ended: the cutoff is **16:00 UTC**, epoch **1793548800**. Training must end by 10:20 AM Eastern, leaving forty minutes for recorded real comparison and save restoration. No victory or improvement is asserted at startup.

October 31's plateau detector stopped training after 24,688 saved steps, 117 completed CSV episodes and no practice wins. Two rejections reduced the learning rate and restored the original policy. The final comparison consequently used two copies of the original policy weights, distinguished only by checkpoint metadata. All four real attempts stayed in phase one. Stopping the plateau was useful operationally, but it did not produce a better fighter.

## New learning method

Instead of another pure PPO continuation, this experiment rehearses the agent's own video-reviewed October 24 successful first life. The source policy remains unchanged at SHA-256 `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`. The recording is `runs/ppo_genichiro_verified_v7/full_evaluation/20261024_095457/attempt_02/states.jsonl`, SHA-256 `4373be1cf5c0ba61c4deb1f0e11235220b65f43de59c3e7bb27718960e7fd82e`. It is self-generated behavior from one successful first life followed by an eventual loss, not a human expert demonstration or a full victory.

Only the first 52.3 seconds, before the recorded second-life transition, are used. Reconstructed pre-action observations preserve action ID age and the previous action. Old telemetry omits nearby actors, so reconstruction is checked against the source policy: **99.62% recorded-action agreement** over 523 samples. The dataset has 423 training samples and 100 validation samples held out in contiguous five-second blocks. Adjacent temporal correlation and a single successful trajectory limit generalization claims.

A separate imitation candidate uses supervised actor updates, leaving critic weights unchanged. It selects the lowest held-out action negative log likelihood subject to mean KL from the original policy at most 0.05. For the first candidate, held-out NLL falls from 0.522 to 0.435, while held-out greedy agreement falls from 100% to 92%. Both measures are reported: better likelihood alone does not demonstrate a better fighter. Candidate SHA-256: `a0ec7d212bf57931cefd9a08801ca6f82dea5b9897f285937700eafa975858f9`.

A bounded frozen parent/candidate practice pilot runs before selecting the continuation. The initial candidate is not automatically promoted based on offline loss. During optional subsequent PPO continuation, four small actor rehearsal updates (learning rate 0.00001, up to 128 training examples each) occur only between completed PPO rollouts, with simulation paused or closed. PPO optimizer learning rates are restored after rehearsal; critic weights, observations, action meanings and timestep counters are unchanged by the auxiliary update. Rehearsal counts are logged separately in `imitation.jsonl`.

## Evaluation and safety

The supervisor now preserves a materially improved practice candidate for final evaluation before later rollback can erase it. If there was no such candidate, the last tested candidate archive remains available. Final comparison can explicitly use the original October 24 policy, rather than comparing two renamed parent copies. These choices and policy hashes must be read from actual final reports.

The immutable pre-fight save, normal max HP and read-only real evaluation remain mandatory. Practice refills and simulated life breaks remain clearly distinguished from real deathblows. Per-reset menu, movement and lock-on checks still apply; repeated setup/check failures and repeated plateaus stop further training. Discord media is optional; verify actual delivery and audio. Report commits and pushes remain enabled under the user's session instructions. Local secrets, saves, weights and INFO.md remain ignored.

Offline validation: 78 tests passed, including pre-action observation reconstruction, phase-two exclusion, actor learning without critic changes, restoration of PPO learning rate, and rehearsal ordering before the next rollout and any recovery reset. Actual pilot results and the selected run configuration will be appended once known.

## Pilot result and selected continuation

The completed pilot restored the checkpoint and obtained two frozen practice attempts per policy, with the original policy first, candidate second. This order and the small sample limit causal interpretation. Conditions were 60 seconds maximum, 35% remaining-player-HP loss cutoff and engagement reward.

| Policy | Boss HP damage in two trials | Peak posture pressure | Lives |
| --- | --- | --- | --- |
| Original | 20.0%, 0% | 46.4%, 0% | 0/2 |
| Imitation candidate | 50.1%, 20.0% | 96.8%, 25.8% | 0/2 |

The candidate's average HP damage was 35.0% versus 10.0%; neither policy took a life. This supports a bounded continuation of the imitation hypothesis, not a verified real improvement. Pilot JSON SHA-256: `0f6b093b91e46a9fdebe6985b4101383bf24d8c0c9365ca3f6a8f406cb8e4fbe`. Actual source/candidate comparison also confirmed all six critic tensors remained identical, while actor weights changed; PPO update counters stayed at 3960, and the selected bootstrap involved 68 separate auxiliary optimizer steps.

Run `ppo_genichiro_imitation_v14` launched at approximately 06:42 AM Eastern (supervisor PID 23788; verify current inventory). It starts from an exact hash-checked copy of the imitation candidate, retaining its optimizer state. The original source and candidate are separately preserved. Dataset SHA-256: `3f47ff8b64a6b7f2a959276f8cbfe5a58cf7a93c3e301aa647cc5a872266a03f`.

Initial continuation settings: PPO learning rate 0.000025, entropy 0.005, gamma 0.995, 256-step rollouts, target KL 0.03, four rehearsal updates between rollouts at 0.00001, engagement reward, one simulated practice life, 90-second maximum and initially a 5% remaining-HP loss cutoff. **The cutoff was corrected to 35% after the first live episode, as documented below.** The original lower cutoff was intended to admit the 10%-HP region of the earlier real deathblow; lowering it alone failed on October 25. Frozen continuation checks compare against the imitation seed under matching current practice settings; final recorded real evaluation explicitly compares the preserved selected candidate with the original October 24 policy.

Twenty-five-minute workers, bounded plateau adaptation and save recovery remain active. Training ends no later than 10:20 AM Eastern, final cleanup no later than 11:00 AM. The separately preserved imitation seed remains available for final evaluation if further PPO regresses. Code and startup description were pushed in `604c842`; actual new PPO/rehearsal progress is pending verification at launch.

## Live correction at 06:46 AM Eastern

The first live practice loss at the 5% cutoff entered the story sequence, failed menu preparation and required a full checkpoint reload. This repeated the known overhead of the earlier low-HP experiment. The controller was stopped normally, save restoration verified, and its state/logs/stop marker preserved in `low_hp_setup_attempt`. One episode and 126 collected steps were saved, **without a completed new PPO update**. This partial rollout is not counted as optimized experience.

The same run resumed at approximately 06:46:42 AM Eastern, with the **35% cutoff used in the pilot** and all imitation/PPO settings retained. Supervisor PID at restart: 20036; consult current state for live process evidence. Low-HP demonstration samples remain in rehearsal; real evaluation retains no early HP cutoff. The first episode is retained in logs as a different-cutoff attempt, so it must be excluded from later practice trend comparisons. The deadline remains 11:00 AM; no time was added for recovery.

At approximately 06:49:36 AM Eastern the resumed run completed and saved its first new PPO update at counter **382**: 126 earlier unoptimized steps plus **256 freshly optimized steps**. PPO update count advanced from 3960 to 3970. Four actual rehearsal optimizer steps followed (`mean_nll=0.4280`, learning rate 0.00001); PPO learning rate was restored to 0.000025. Separate optimization/rehearsal logs, `startup_confirmed.json` and a dated hash-verified candidate archive preserve the evidence. The first corrected-cutoff episode was a loss, and no new life success or reliable combat improvement is claimed. The bounded supervisor remains active; later verdicts must read actual final comparisons rather than treat this startup proof as performance evidence.

Episode-three sample files were created; ffprobe verified H.264 1280x720 at 24 fps and AAC stereo at 48 kHz in the MP4. This is training footage, potentially including preparation boundaries, not victory evidence.

Another observed preparation failure left the boss attacking and Wolf staggered despite separation at the six-unit probe point. A source change now reuses the known encounter entrance `(-372.168, -46.284, 184.530)` and allows 1.2 seconds of protected guard recovery before requesting the terminal menu. It runs only after terminal reward/observation capture, and only with preparation protection. All 78 offline tests pass, including protection and terminal-sample preservation. The already running worker retains its loaded code until the next scheduled worker restart; no throughput gain is claimed before live confirmation.
