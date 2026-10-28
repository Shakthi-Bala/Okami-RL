# Genichiro: better pressure in one fight, no first-life breakthrough

Reviewed October 28, 2026 after the authorized session ended. The supervisor reports `budget_complete` and a restored pre-fight save. No further training was started during this review.

The run saved **46,633 new steps**, with **177 completed PPO update records** and **212 completed practice episodes, all losses**. There were no simulated first-life breaks. The parent checkpoint remains unchanged and separate from the final candidate; dated archives exist for both and for tested candidates. Parent SHA-256: `2d6b277f00cbba95c6d061a53c0ad4eac2a14a5e92dc957428a05bcb7f0e8d61`. Candidate: `2c837d54346a3c426a023bb4eb1a9635bba4b6a0d5a353e2962dd5f6f001d073`.

## Matched real fights

Evidence: `runs/ppo_genichiro_milestone_v12/full_evaluation/20261028_061712/evaluation.json` and each attempt's telemetry/video. Order was parent, candidate, parent, candidate. All fights used deterministic frozen policies, read-only combat memory and no scripted deathblow assistance. All four remained in phase one with no first depletion or life transition.

| Policy | Boss HP damage, attempts 1 / 2 | Peak posture pressure | Recorded duration | First lives |
| --- | --- | --- | --- | --- |
| Parent | 10.0% / 15.0% | 13.3% / 45.3% | 74 / 81 seconds | 0/2 |
| Candidate | 30.0% / 15.0% | 76.2% / 35.3% | 112 / 79 seconds | 0/2 |

The first candidate fight was visibly worth reviewing: telemetry reached boss HP 1118/1598 and remaining posture 157/660. However, these are peak pressure measures, not a life taken or a near-certain victory. Both candidate attempts ended in story exits with player HP reaching one. They stayed within five units for about 98% of samples, so the previous distant-strafing failure was not reproduced. Two attempts per model are insufficient to establish a reliable performance increase.

## Practice trend and remaining failure

First fifty versus last fifty episodes: mean boss HP damage **10.21% to 11.11%**, player HP loss **80.79% to 80.91%**, episode steps **188.9 to 223.5**, and return **-8.01 to -8.68**. Neither window had a success. Longer episodes and a small damage increase did not establish better defense or first-life consistency.

All twelve frozen engagement checks passed. The checks established engagement and some boss progress; they did **not** require an improving trend or repeated life success. Consequently, the rollback mechanism never triggered while training remained on this losing plateau. Preserving the milestone and checking for sixty seconds addressed earlier weaknesses, but the acceptance criterion still fell short of measuring the user's objective. Another long run should not be justified solely by passing this engagement check.

Recovery overhead remained: 81 combat setups, 19 completed-episode pause recoveries and 16 rollout pause recoveries. Actor separation ran after 212 completed episodes but did not eliminate menu/reload costs. The nominal 10 Hz step count represents approximately 1.30 hours of policy interaction within roughly 6.55 hours allocated to training; remaining time included preparation, resets, frozen checks and optimization.

Two training notifications delivered MP4/GIF attachments. Initial training footage was verified as 720p/24 fps with stereo AAC audio; full fight recordings remain separate. Successful capture, passing tests and saved model updates are not evidence of a boss victory.

**Verdict:** one encouraging pressure result, zero first-life or full victories, and no reliable combat improvement established. Keep parent and candidate separate, retain the recordings, and revise the performance acceptance criterion before committing another long training window.
