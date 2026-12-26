# Teaching a reinforcement-learning agent to beat Genichiro

*How a PPO agent learned to defeat Genichiro Ashina, the prologue boss of Sekiro: Shadows Die Twice, by reading
the game's memory. It took two months, four failed fine-tunes, and one misleading input feature.*

![The agent's final deathblow on Genichiro](media/genichiro_full_win.gif)

## The setup

Sekiro has no API for bots. Everything the agent sees and does goes through an interface I
reverse-engineered:

- **Observation.** Pointer chains into the game process give the HP and posture of both fighters,
  their positions, and the boss's current **action ID**. An attack ID appears a median 729 ms before the
  hit lands, so the agent gets warning without having to parse pixels. That is 48 numbers in total,
  read at 10 Hz.
- **Actions.** A virtual Xbox controller (ViGEm) with 10 discrete actions: attack, deflect, guard,
  dodge, four movement directions, jump, idle.
- **Resets.** Memory writes restore HP and posture between practice episodes. A verified copy of the
  pre-fight save is restored between real fights.

The agent is plain PPO from Stable-Baselines3. It first learned on Ashina soldiers (96% wins), then on
the mini-boss Leader Yamauchi (30 / 30 wins through both of his lives), and then started on Genichiro.

## Practice is not the real fight

Genichiro has two lives: a win needs two deathblows. Real fights are expensive (about four minutes
each, including the save restore), so the agent trains in **practice**: memory resets, early stops, and
an emulated second life. Every result I report comes from **real fights**: a frozen policy, read-only
memory, the whole fight recorded on video, and every deathblow checked in the footage.

The gap between practice and real fights became the main topic of the project. Four fine-tunes in a
row (v28, v29, v30, and earlier ones) improved in practice and got worse in real fights. Two findings
came out of that.

**1. Judge the policy you actually run.** I first evaluated the greedy (argmax) policy. The trained
policy sits close to ties between actions: a fine-tune with a KL divergence of only 0.008 from the
original flipped 11% of its greedy choices. Training and evaluating the *sampled* policy gave the
first fine-tune that improved real fights instead of degrading them.

**2. Short practice checks do not predict real fights.** A gate of two 60 s practice fights rejected
a policy that then did better than its predecessor in real fights, in 6 of 6 checks. Since then, policies are compared in
real fights only.

## Reflexes: let the agent measure its own counters

The best policy, `v27_final`, landed a first deathblow in about 1 of 12 real fights. Its deaths came
from a handful of attacks it never learned to answer reliably. Instead of hand-coding counters, which
would be a human demonstration in disguise, I built an **attack lab**. Practice episodes in which, when
a given attack starts, the agent plays one fixed response (deflect, guard, jump or dodge at a given
delay), and the lab records whether the attack hits. After hundreds of trials, each attack has a
measured best response.

Those responses are played as **reflexes**: a 5 ms thread watches the boss's action ID, takes the
controller when a listed attack starts within 6 m, plays the measured response, and hands control back.

| `v27_final`, real fights, same day | Fights | First deathblows |
|---|---:|---:|
| Policy alone | 39 | 2 (5%) |
| Policy + reflexes | 71 | **16 (23%)** |

(one-sided Fisher exact p = 0.014). Lab results do not always transfer, though. Holding guard
against one attack worked in 6 of 6 lab trials and failed in 6 of 6 real fights, so I removed it.
Every reflex is checked again in real fights.

## The second life, and one misleading feature

With first deathblows coming regularly, the second life became the wall. The Wolf died there every
time, usually after taking only a few percent of the boss's second health bar. The telemetry showed something odd: the policy chose
attack on **36%** of its steps in the first life and only **5–8%** in the second.

The cause was one input. The observation includes the boss's current life, `(life − 1) / (lives − 1)`,
which reads 1 in the real second life. In training, the agent had only seen that value in emulated
second lives, where the boss still used his first-life moves. In the real second life the feature
put the policy in a part of its input space it had barely trained on, and it played passively there.

The fix was a single change: keep that feature at "first life" during the real second life (the
**life mask**).

| Second lives | Count | Attack share | Mean boss damage | Max |
|---|---:|---:|---:|---:|
| Life feature normal | 18 | 5–8% | 3% | 10% |
| Life feature masked | 10 | 17% | **12%** | 35% |

(one-sided Mann-Whitney p = 0.027 for damage). Nothing else changed, and the first life was the same
in both arms.

## The win

The last piece was a second lab, this time starting from real second lives. A jump 0.40 s after the
attack starts avoided five of the second-life killers, including his grab: hit 0 of 19 times, against
13 of 22 with no input. Those jumps were added as reflexes.

On December 25 the system ran unattended for 18 hours under a watchdog that restarts stalled batches
and restores the save. In fight 5 of batch 10:

- **62 s:** first deathblow.
- **68 s:** his second life opens with a rage combo; the guard reflex holds through it.
- **68–167 s:** his HP falls from 1598 to 698. The new jump reflexes dodge two of his attacks seven
  times.
- **167 s:** his posture breaks; the agent takes the final deathblow. The defeat cutscene plays. The Wolf
  is alive with 96 / 320 HP.

That was **1 win in 212 real fights**. It was rare, but it was real, and verified frame by frame
against the telemetry. One last surprise: the final deathblow leaves the boss at 1 HP, not 0, so my
evaluator had recorded the win the same way as a loss. It now flags such fights for review.

## What I would tell someone starting a similar project

- **Measure on the real task early, and keep measuring there.** Most of the two months went into
  improvements that existed only in practice.
- **Read the policy's behaviour, not only its reward.** The life-mask fix came from a simple per-life
  count of how often the policy attacked.
- **Let the agent find its own answers, then check them.** The reflexes are the agent's own measured
  responses, not human demonstrations, and they are re-tested in real fights because lab results can
  fail to transfer.
- **Make unattended runs boring.** Disk-full crashes, hung processes, and expired monitors cost more
  hours than any modelling mistake. A watchdog with stall detection, save restores and alerts fixed
  that.

Code, session logs and videos: this repository. The day-by-day record, including every failed
experiment, is in the [training log](training_sessions/README.md).
