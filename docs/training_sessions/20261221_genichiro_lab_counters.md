# Genichiro session — December 21, 2026 (attack-lab counters, v29)

Budget: until 11:30 AM Eastern. Plan from [December 20](20261220_genichiro_real_life2.md): train
with the attack-lab responses.

## `--lab-counters` (commit 1a39c9a)

- Nudges and evasion rewards from the lab, added to the 3025 and 3022 counters: deflect early
  (0.12–0.26 s) or dodge against 3065, dodge (0.08–0.22 s) against 3071, jump (0.22–0.4 s)
  against 3007.
- With `--side-dodge`, a dodge is now a backstep against 3065 and 3071 and a side-step
  otherwise (saved on models as `sekiro_backstep_attacks`).

## v29 training

`runs/ppo_genichiro_lab_v29`, from `v27_final` with the v27 flags plus `--lab-counters`
(no `--real-life2`); 03:35–10:00 Eastern; 254 episodes, 76,307 steps, 0 practice wins. Two
trainer crashes (game stuck on the pre-fight scene); the supervisor relaunched both times.

Share of each attack that hit the Wolf in practice:

| Attack | v29 first 80 episodes | v29 first 144 episodes | v27 training (Dec 19) |
|---|---:|---:|---:|
| 3065 | 31% | 41% | 47% |
| 3071 | 48% | 51% | 44% |
| 3007 | 19% | 19% | 25% |
| 3025 | 43% | 45% | 48% |

3007 (jump) and early 3065 improved; 3071 did not (it lands ~0.25 s after it starts, so at
10 decisions a second only the first one or two can answer it). Mean boss damage in
first-life practice episodes drifted from 27% to 22%.

## Real fights (10 per policy, seeds 20261221–20261222)

`runs/genichiro_20261221/v29_real_eval_b{1,2}`, stochastic policy, alternating policies.

| Policy | Fights | First deathblows | Mean boss damage | Mean combat time |
|---|---:|---:|---:|---:|
| `v27_final` | 10 | **1** (video-verified; batch 2 fight 5) | **29.5%** | 35.0 s |
| `v29_final` (sha 04f522f8) | 10 | 0 | 23.6% | 31.7 s |

## Verdict

v29 does not beat `v27_final`. Over December 19–21, `v27_final` has 4 first deathblows in 30
real fights; v28 and v29, both fine-tuned from it, have 0 in 20.

The scripted responses work when played at exact times, but nudging PPO toward them did not
carry over. Fine-tuning `v27_final` for more steps has made it worse three days running, so
further fine-tuning with the same optimizer settings is unlikely to help without a change.

## Next

- Play lab responses directly as reflexes: when the attack ID and timer match a lab entry,
  the env issues that response (tested at the 5 ms rate, like the probe) and the policy
  handles everything else. Evaluate as a policy-plus-reflex agent, labelled as such.
- Or lower the learning rate and keep fine-tuning shorter, checking real fights every ~20k
  steps rather than once at the end.
