# October 22: Genichiro reward and policy checks

The user authorized training until 08:00 America/New_York on October 22, 2026,
with local commits and Discord updates. Earlier runs and immutable saves remain
preserved. Training focuses on one simulated posture-break life before attempting
both actual lives in the final recorded evaluation.

The legacy reward gave positive credit for posture damage and no debit when the
boss regenerated that posture. A damage/regeneration cycle could therefore earn
positive reward without lasting pressure. The opt-in `net-posture` mode subtracts
the same six-times-normalized value for natural posture recovery. Guardian
refills at life/episode boundaries are excluded. HP damage/loss, posture-break,
disengagement, evasion and time costs otherwise remain unchanged. This corrects
a demonstrated reward loophole; it is not proof of the cause of every failed run
or of improved learning. Returns across the two reward modes are not comparable.

Episode logs and Discord summaries also expose separate posture/HP credit,
HP-loss/recovery/other costs, and boundary adjustments. Their signed balance can
be checked against episode return. The observed boss-move clock now excludes
simulation pauses during optimization; previously a paused move could appear
older solely because the learner was updating. A regression test covers this.

A short initial benchmark compares earlier and final v4 frozen policies against
explicitly labeled scripted guard/reactive diagnostics under the same practice
settings. It measures peak boss HP damage and peak posture pressure rather than
accumulated positive damage. These are practice tests with early-loss protection,
not actual boss defeats. Two attempts per policy give provisional evidence only.

With `--policy-gates`, the supervisor runs another frozen comparison after each
completed hourly worker when time permits. It preserves `best_practice.zip`,
promotes a candidate with better life milestones or a margin of partial progress,
and rolls back clear regressions while preserving the rejected model. It does
not infer improvement from longer episodes or training return. Invalid lock-on
or incomplete comparisons are inconclusive. All decisions retain local evidence.
The final real evaluation still uses the latest policy, which may differ from
the provisional best practice checkpoint when a comparison is inconclusive.

Thirty-two offline checks passed before launch, including posture-regeneration
cycles, exclusion of artificial refills, noisy comparison margins, and invalid
lock-on. A first benchmark attempt encountered a duplicate episode-metadata
logging error; that error was corrected and the checkpoint was restored before
repeating the benchmark. No learning success is inferred from these checks.

Runtime logs, benchmark results and artifacts are ignored by Git. Hourly session
reports and source changes are committed locally; nothing is pushed. Discord
receives important updates and game clips. The supervisor reserves the last
25 minutes for real evaluation and restores the save with the game closed.

## Initial live benchmark and chosen run

The repeated benchmark completed and restored the checkpoint. All four controls
had zero life milestones across two attempts each (30-second limit, 35% player
HP loss cutoff, one simulated life). The following are means of peak progress:

| Controller | Boss HP damage | Posture pressure |
|---|---:|---:|
| v4 step 5,000 | 7.51% | 16.36% |
| v4 final policy | 0% | 2.27% |
| Scripted held guard | 0% | 2.27% |
| Scripted reactive | 5.01% | 8.94% |

The early learned checkpoint was selected provisionally. No scripted controls or
demonstration cloning are used in PPO training. One lock-reset failure during
benchmarking required an in-process checkpoint recovery. Benchmark clips reached
Discord; an actual MP4 was verified as H.264 1280x720 with AAC 48 kHz stereo audio.
Raw evidence is under `runs/genichiro_benchmark_20261022b/`.

The supervised run is `ppo_genichiro_pressure_v5`, initialized from v4
`checkpoints/step_5000.zip`. Hard deadline: October 22, 08:00 Eastern (12:00 UTC,
epoch 1792670400); training ends at 07:35 to reserve real-evaluation time.
Configuration: one simulated life, 60-second episodes, 35% player HP loss cutoff,
net-posture reward, gamma .995, entropy .01, learning rate .00015, 512-step PPO
rollouts and target KL .03. The lower entropy coefficient reduces the exploration
incentive relative to v4; improvement still requires live comparison evidence.
Hourly report commits, comparisons, 720p stereo progress clips, and bounded
checkpoint recovery are enabled. Create `STOP` under this run folder to stop.

The first live reward audits reconciled with recorded returns, but exposed a
measurement limitation: the guardian's safety refill could hide the final
threshold-crossing HP damage from the learner. The guardian now preserves that
actual player sample and the terminal transition uses it before calculating
reward and observation. A guard regression checks that the sample retains the
damaged HP after the actual memory has been refilled. A graceful worker restart
loads this correction while preserving learned weights and the absolute cutoff.
