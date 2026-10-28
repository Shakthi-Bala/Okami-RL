# Genichiro: preserve the practice milestone and measure longer attempts

Authorized cutoff: **October 28, 2026, 9:30 AM America/New_York**, epoch `1793194200`. Training ends at 8:50 AM to reserve forty minutes for alternating recorded parent/candidate real fights and verified save restoration. The elapsed-time stop also retains a cleanup reserve. Run: `runs/ppo_genichiro_milestone_v12`, supervisor session `20261028_061712`.

## Parent selection and initial evidence

The parent is the policy saved at October 27's simulated first-life milestone: `ppo_genichiro_engagement_v10/milestones/life_1_step_17327.zip`, SHA-256 `2d6b277f00cbba95c6d061a53c0ad4eac2a14a5e92dc957428a05bcb7f0e8d61`, 17,327 source steps and optimizer update count 4600. The milestone episode recorded 401 policy steps, 55.1% boss HP damage and 20% player HP loss. It is **practice evidence**, not a verified real deathblow or a demonstrated full-fight winner. The original checkpoint and all later candidates remain preserved. Today's copied parent and dated archive were hash-verified.

Before training, one frozen deterministic real attempt used this exact checkpoint with read-only combat memory and no scripted assistance. It lost after about 82 seconds, with no first-life transition. Boss minimum HP was 1278/1598 and remaining posture 450/660; engagement was 99.0%. The policy selected 588 guard actions and 80 attacks in 821 samples. This establishes a measured starting point, not improved performance over earlier models.

A seeded sampled-action comparison was attempted because practice samples actions while prior evaluation used deterministic choices. It failed during pause preparation before sampled combat was recorded. Its report remains **inconclusive**, not a policy loss or a successful comparison. The run retains deterministic checks and final evaluation. Optional sampled evaluation support records mode and policy seed explicitly; policy sampling does not seed game physics.

Evidence folders: `milestone_initial_evaluation/` and `milestone_sampled_evaluation/` under the run directory.

## Changes tied to measured problems

- **Protect the milestone reference.** A passing non-winning engagement check cannot replace the explicit rollback reference. A candidate that actually takes a simulated life during a frozen check can become a separate practice champion. These are practice selections, not proof of superior real-fight win rate.
- **Check for sixty seconds.** Yesterday's simulated break took about forty seconds, beyond the previous thirty-second health check. Two frozen attempts now run up to sixty seconds each between twenty-five-minute training blocks, with a bounded check budget. Recorded life success takes priority over time spent retreating.
- **Reduce post-episode pause failures.** Yesterday's v10 logs contained 24 completed-episode pause recoveries and 15 rollout pause recoveries. After an episode is recorded, separate valid living actors using the same protected six-unit preparation point as the movement probe, then request the pause menu. This is outside policy combat and is not counted as learning experience. Missing actors or failed writes still require safe recovery. The initial live episodes exercised this preparation, but sustained throughput improvement is not established.
- **Freeze terminal features before preparation.** Capture the terminal observation, including move age, before repositioning or menu waits can advance its clocks. The source update applies on subsequent worker launches; the initial worker already used the new actor separation.
- **Harden full-fight preparation.** Separate actors under protection to request the menu, restore normal starting positions and stats while paused, then stop the guardian and replace the handle with read-only access. Actual evaluation combat still forbids stat refills and teleports.

PPO settings: learning rate 0.000025, entropy 0.01, gamma 0.995, 256-step rollouts, target KL 0.03. First-life practice retains normal maximum HP, 35% player HP loss cutoff, sixty-second episode limit and the engagement reward. Failed checks archive the candidate, restore the protected reference or a measured practice champion, reduce learning rate, and stop after repeated failures. Passing checks alone are not improvement claims.

## Startup verification

All **70 offline tests passed**, including protected-reference rollback despite another health reference, sixty-second command forwarding, success precedence, protected-only position writes, terminal-observation ordering, and read-only actual combat after writable preparation.

Live PPO update and checkpoint confirmed at **256 new steps**, optimizer update count 4610, approximate KL 0.000153. Early practice episodes were losses; no new first-life success is claimed. A dated updated candidate was archived separately.

Episode 3 MP4 and GIF were delivered to Discord. The MP4 was probed as H264 1280x720 at 24 fps with AAC stereo at 48 kHz. Training footage can contain preparation/reset boundaries; it is not a recorded full victory. Final real-fight recordings remain separate. Subsequent capture reliability still requires checking.

Supervisor PID at launch 42408 and initial learner PID 21924 are historical identifiers; verify current processes before any controller action. Automatic dated archives, descriptive local Git commits and authorized Discord updates remain enabled. No Git push. Consult `supervisor.json`, `optimization.jsonl`, `episodes_detail.jsonl` and `engagement_checks/` for actual progress.
