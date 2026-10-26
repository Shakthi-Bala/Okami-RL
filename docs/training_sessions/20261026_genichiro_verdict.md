# Genichiro: candidate disengages instead of fighting

Reviewed October 26, 2026 after the noon-bounded run. This was not a successful combat improvement. The supervisor completed at approximately 11:38 AM Eastern and reports the pre-fight save restored.

## Saved learning and lineage

Run `runs/ppo_genichiro_baseline_v9` collected 70,818 new policy steps across 293 completed practice episodes, with 136 completed-update log records. Outcomes were 288 losses, four timeouts, and one arena exit; no simulated first-life breaks or practice victories occurred.

The explicit parent was the preserved October 24 policy with one previously visually verified first deathblow in three real attempts. Today's `initial_policy.zip` matches its SHA-256, `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`. The final candidate is different: `e0e209f3da3758eb174039f06dc7e8006724c5526235c21bd65e1a9797adfa0a`. Model metadata records optimizer updates increasing from 3960 to 5320. Learning did run; it did not produce a better demonstrated fighter.

Dated parent and candidate checkpoints were archived separately under `runs/daily_checkpoints/2026-10-26/ppo_genichiro_baseline_v9/`, including hourly candidate versions. The demonstrated parent was not replaced by the candidate. Original models remain preserved and model weights are excluded from Git.

## Matched real-fight evaluation

Evidence: `runs/ppo_genichiro_baseline_v9/full_evaluation/20261026_081604/evaluation.json` and each attempt's `states.jsonl` and `fight.mp4`. Policies alternated parent, candidate, parent, candidate. Combat memory was read-only, with no training guardian or scripted deathblow assistance. Both models recorded zero observed first-life transitions and zero full victories in these two attempts each. The parent's previously verified October 24 success remains historical evidence; it was not reproduced in this small comparison.

| Policy | Attempts | Result | Boss HP damage | Behavior |
| --- | --- | --- | --- | --- |
| Parent | 1 and 3 | Story exits after about 80 and 71 seconds | 80/1598 and 320/1598 | Engaged within five units for 95.5% and 93.9% of samples |
| Candidate | 2 and 4 | Both timed out at 180 seconds | Zero in both | Mean separation 16.8 and 16.7 units; within five units for only 0.22% of samples |

In **each** candidate attempt, the 1,800 action samples comprised 13 backward actions and 1,787 left actions, with zero attacks. Player HP stayed 320/320, boss HP stayed 1598/1598, and boss remaining posture stayed 660/660. Longer survival is therefore evidence of disengagement, not improved blocking, deflection, or boss damage. This conclusion comes from telemetry; it does not require interpreting a memory-only win candidate as a victory.

## Practice trend and limitations

First 50 versus last 50 practice episodes under the same 35% HP cutoff:

- Mean boss HP damage decreased from **12.24% to 9.61%**.
- Mean player HP loss decreased slightly from **79.06% to 76.13%**.
- Mean episode length increased from **213.8 to 289.7 policy steps**.
- Mean return worsened from **-7.01 to -7.85**.
- Neither window contained a first-life break or practice victory.

Practice samples actions stochastically, while frozen evaluation chooses deterministic actions. That distinction matters here: practice still engaged much of the time, but the final deterministic policy repeatedly selected movement that led out of combat range. The reward and training process did not prevent that behavior. These results establish the failure mode, not the unique causal contribution of any reward coefficient or PPO setting.

Recovery remained expensive: logs contain 97 successful combat setups, 51 completed-episode pause recoveries, 12 rollout pause recoveries, and 29 reset-recovery messages. The run's 70,818 steps at nominal 10 Hz represent about 1.97 hours of interaction within roughly seven hours allocated to training; the remainder included setup, menus, reloads, and optimization.

The first training media request stalled after a display transition. There are no MP4/GIF files in the run's training samples directory and no two-attachment training deliveries in the learner logs. Discord did deliver 42 text-only updates and 41 single-attachment updates, which include progress charts. Earlier validation footage had verified 720p video and stereo audio, but that does not establish reliable media capture through repeated training reloads.

## Consequence

Keep the demonstrated parent and this candidate separate. Do not promote the candidate based on survival duration or simply because it is newer. Before another long run, a shorter deterministic engagement check should catch the observed zero-attack behavior; reward changes must then be evaluated against boss damage, first-life success, and engagement rather than survival alone. No further fights were started during this review after the authorized noon cutoff.
