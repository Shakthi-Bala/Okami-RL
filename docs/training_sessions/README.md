# Genichiro training log

The experiment record for the opening Ashina Reservoir Genichiro fight. Each experiment has a
start note (the hypothesis and settings, written before the result was known) and a verdict
(measured outcome, including failures). Machine-written status reports from the training
supervisor are kept separately in [`reports/`](reports/).

Genichiro has **two lives**: a full win needs two deathblows. Every success before Dec 25 is a
first-life deathblow. The first full two-life victory came on Dec 25 (last row).

| Date | Experiment | Outcome |
|------|-----------|---------|
| Oct 21 | [Policy safeguards](20261021_policy_safeguards.md) | Overnight guards against collapsed policies |
| Oct 22 | [Reward experiment](20261022_reward_experiment.md) | Reward and policy checks |
| Oct 23 | [Verified control plan](20261023_verified_control_plan.md) | Validate menus and inputs before training |
| Oct 24 | [Recovery-verified start](20261024_verified_recovery_start.md) → [verdict](20261024_genichiro_verdict.md) | **First real deathblow**, 1 of 3 attempts (v7) |
| Oct 25 | [Lower-HP continuation](20261025_genichiro_continuation_start.md) → [verdict](20261025_genichiro_verdict.md) | Not reproduced |
| Oct 26 | [Baseline continuation](20261026_genichiro_baseline_start.md) → [verdict](20261026_genichiro_verdict.md) | Candidate disengaged instead of fighting |
| Oct 27 | [Engagement detection](20261027_genichiro_engagement_start.md), [extension](20261027_genichiro_extension.md) | Short gated blocks |
| Oct 28 | [Milestone preservation](20261028_genichiro_milestone_start.md) → [verdict](20261028_genichiro_verdict.md) | More pressure in one fight, no first life |
| Oct 31 | [Plateau detection](20261031_genichiro_plateau_start.md) | Bounded rollback on plateaus |
| Nov 1 | [Guard-assisted hybrid](20261101_genichiro_hybrid_start.md) → [verdict](20261101_genichiro_hybrid_verdict.md) | Baseline-level damage |
| Nov 1 | [Trajectory imitation](20261101_genichiro_imitation_start.md) → [verdict](20261101_genichiro_verdict.md) | No reliable improvement |
| Nov 3 | [Six-frame history](20261103_genichiro_history_start.md) → [verdict](20261103_genichiro_history_verdict.md) | No reliable improvement |
| Nov 4 | [Grab input, exploration, policy prior](20261104_genichiro_threat_start.md) | Practice milestone that did not transfer to real fights |
| Dec 16 | [Deflect-hold, sampled-policy training](20261216_genichiro_deflect_hold.md) | Deflect-hold: no effect. Sampled-mode training (v20): **real first deathblow**, 1 of 11 sampled fights |
| Dec 17 | [Long sampled-mode runs (v23, v24)](20261217_genichiro_long_sampled.md) | v23: **3 real first deathblows in 30 fights**; v24 (longer): 0 in 10; v25 (two-life practice): never reached life 2. Practice gate shown not to predict real fights |
| Dec 18 | [Train for the real fight (v26)](20261218_genichiro_realfight.md) | Full-HP and second-life practice, perilous-attack exploration, side-dodge. v26: 0 deathblows in 10 real fights (26.0% mean damage) against v23_final 0 in 10 (21.0%); attack 3025 tracks every evasion |
| Dec 19 | [Deflect perilous thrust 3025 (v27)](20261219_genichiro_deflect_3025.md) | Scripted test: a deflect 0.1 s before 3025 lands is hit 15% (no input 92%). Exact attack timer, per-attack counters. v27: **2 real first deathblows in 10 fights**, 39.5% mean damage, against v23_final 0 in 10 (16.6%) |
| Dec 20 | [Real second-life practice (v28)](20261220_genichiro_real_life2.md) | Genichiro's real second life opens with a 4.4 s rage combo (41500) that HP-refill practice never showed; `--real-life2` starts second lives with a scripted real deathblow. v28: 0 deathblows in 10 real fights (27.5%) against v27_final 1 in 10 (32.5%). Attack lab, 422 trials: each frequent attack needs its own response (early deflect or backstep for 3065, backstep for 3071, jump for 3007, side-dodge or jump for 3022) |
| Dec 21 | [Attack-lab counters (v29)](20261221_genichiro_lab_counters.md) | Lab responses as nudges and rewards, backstep against 3065 and 3071. In practice 3007 and 3065 hit less often. v29: 0 deathblows in 10 real fights (23.6%) against v27_final 1 in 10 (29.5%) |
| Dec 22 | [Lab reflexes (v30)](20261222_genichiro_reflexes.md) | The agent's measured responses to eight attacks played as reflexes. `v27_final` + reflexes: **16 real first deathblows in 71 fights** (23%, all video-verified, 45% damage) against 2 in 39 without (5%, 30%). v30 fine-tune with reflexes: 5 practice wins but 0/5 real. Full two-life wins: 0; the Wolf dies in the second life |
| Dec 23 | [Second-life lab](20261223_genichiro_life2_lab.md) | 156 probe trials from real second-life starts. Hold guard avoids 3030 (0/6 vs 8/9) and the rage combo 41500 (1/9 vs 4/10); both added as reflexes. Nothing avoids the grab 4100 yet. No real fights ran (a stopped probe hung) |
| Dec 24 | [Life-feature mask](20261224_genichiro_life_mask.md) | 123 real fights with `v27_final` + reflexes: **28 first deathblows** (23%, all video-verified), 0 full wins. The policy attacked 5-8% of the time in the second life (36% in the first). Masking its life feature raised that to 17% and second-life boss damage from 3% to 12% (max 35%; p = 0.027, 10 vs 18 second lives). 3030 hold-guard reflex removed (hit through the guard 6/6). Disk filled at 08:13 and stopped the morning |
| Dec 25 | [**Genichiro defeated**](20261225_genichiro_defeated.md) | Unattended watchdog session, 212 real fights with `v27_final` + reflexes + life mask: **first full two-life win** (`fights_10#5`; second-life posture break, final deathblow, defeat cutscene; video-verified), 39 first deathblows (18%). Lab: a jump at 0.40 s avoided the second-life killers 3067, 3020, 3062, 3016 and the grab (hit 0/19 against 13/22 with no input). The evaluator now flags a possible full win (boss HP stays at 1, not 0) |

**Main lesson so far (Dec 16):** fine-tuning judged on the greedy (argmax) policy degraded it in
every session, because the starting policy sits near ties between actions and tiny updates flip
many greedy choices. Training and evaluating the sampled policy instead produced the first
fine-tuned improvement.

**Dec 17:** the frozen-practice gate (two 60 s fights) rejected v23 in 6 of 6 checks, yet v23 matched
its parent in 30 real fights and landed the day's two first deathblows. Short practice checks are
too noisy to decide training; real fights decide.
