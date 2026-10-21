# Genichiro overnight policy safeguards

The opening Genichiro run `ppo_genichiro_moves_v4` continues until 08:00 Eastern
on October 21, 2026, with the final 25 minutes reserved for real-fight evaluation.
The running worker is preserved. These changes take effect on its next scheduled
restart; no live policy weights or reward values are replaced.

Tutorial PPO updates now use a target KL of 0.03 to stop optimization epochs
early when the estimated policy change grows too large. This is a stability
measure, not evidence of better combat performance. Other targets retain their
existing behavior. `--target-kl 0` disables the limit.

`optimizer_config.json` records the actual configuration. `optimization.jsonl`
records KL, clipping, entropy loss, value loss and explained variance after
updates, omitting nonfinite values.

When an episode reaches a new simulated-life milestone, the behavior policy is
saved under `milestones/` after pausing the game and before PPO changes its
weights. `milestone_policy.json` links the policy to its episode evidence and
explicitly marks that no real victory is verified. Saved milestone evidence is
retained across worker restarts. These checkpoints are training candidates;
the planned final real-fight evaluation still uses the latest policy.

Validation: the existing 23 regression tests and three new training-health tests
passed, including pause-before-save ordering and milestone metadata on restart.
No victory or learning improvement is claimed from these offline checks.

Local commits and Discord progress media remain enabled. No push is performed.
