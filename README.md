# SekiroGym

**Reinforcement learning for *Sekiro: Shadows Die Twice*: a PPO agent that beat a two-life mini-boss and
then Genichiro Ashina, built on a game interface reverse-engineered from the game's memory.**

> **Status: final goal reached.** On Dec 25, 2026 the agent defeated Genichiro Ashina for real, taking
> both of his lives (policy + reflexes + life mask, 1 win in 212 real fights, verified in video). See
> [the win](#genichiro-ashina-defeated) below.

<p align="center">
  <img src="docs/media/genichiro_full_win.gif" width="560" alt="Genichiro's second-life posture breaks and the agent performs the final deathblow">
  <br>
  <sub><b>The agent defeating Genichiro Ashina for real</b>: his second-life posture breaks and the agent takes the final deathblow.<br>
  Policy + reflexes + life mask, December 25, 2026. Clip: <a href="docs/media/genichiro_full_win.mp4">genichiro_full_win.mp4</a> (40 s, silent)</sub>
</p>

### Highlights

- **Genichiro defeated, both lives** (Dec 25): second-life posture break and final deathblow by the
  frozen policy + reflexes + life mask, in **1 of 212** real fights, verified in video. Rare, not yet
  repeatable.
- **30 / 30 wins** in frozen-policy evaluation against the mini-boss Leader Yamauchi, through **both of his
  lives**. Training full-win rate went **12% → 96%** in ~6 h of real-time play. A random agent broke
  his first life in 0 of 8 duels.
- **First real Genichiro deathblow**, verified in video from **1 of 3** frozen-policy evaluation attempts,
  with read-only combat memory and no scripted deathblow assistance. The best policy so far (`v27_final`,
  trained to deflect Genichiro's perilous thrust at the right moment) landed **6 first deathblows in 69**
  real fights on its own ([clip](docs/media/genichiro_v27_deathblow.mp4)). Playing the agent's own
  lab-measured responses as reflexes (policy + reflexes) raised that to **16 in 71** (23% against 5% on
  the same day, all video-verified).
- **Learns from game memory, not pixels:** HP, posture, distance, and the enemy's **attack ID**, which fires
  a median **729 ms** before a hit lands.
- **Built from scratch:** pointer chains found by reverse engineering, a virtual Xbox controller (~1 frame
  input latency), instant resets by memory writes, and a fault-tolerant training loop that ran overnight
  unattended.

**Stack:** Python · PyTorch · Stable-Baselines3 (PPO) · Gymnasium · Win32 process-memory APIs · ViGEm virtual
gamepad · dxcam · NumPy · OpenCV

---

## Results

### Leader Yamauchi: full two-life fight

| | Result |
|---|---|
| **Real defeat** (no memory writes during the fight) | Killed on the **first attempt in 15.7 s**: two real deathblows, recorded below |
| **Frozen-policy evaluation** (30 duels, deterministic) | **30 / 30 full wins**, 2.00 / 2 lives taken, median **22 s**, 0 losses |
| **Training** (751 episodes, 179k steps, ~6 h) | full-win rate **12% → 96%** (rolling 50), lives taken 0.5 → 1.94 |
| **Random agent** | 0 / 8 duels reached even the first posture break |

<p align="center">
  <img src="docs/media/yamauchi_defeat.gif" width="560" alt="Trained PPO agent defeating Leader Yamauchi: first deathblow, his second life rising, second deathblow">
  <br>
  <sub><b>The trained agent defeating Leader Yamauchi for real</b>: posture break → deathblow → his second life → second deathblow.<br>
  First attempt, 15.7 s. Full video: <a href="docs/media/yamauchi_defeat.mp4">yamauchi_defeat.mp4</a></sub>
</p>

<p align="center">
  <img src="docs/media/two_life_training.png" width="820" alt="Training curves for the two-life fight: full-win rate rising from about 12 percent to 96 percent, lives taken per duel rising from 0.5 to 1.94">
</p>

**How the two lives work.** Yamauchi's second life starts only after the first deathblow. A real final
deathblow kills a mini-boss **permanently in the save file**, so during training the second life is
**emulated**: breaking life 1 (posture → 0 or 60% HP) gives +3 and refills him through a memory write,
with a 4 s grace period (his real recovery time). Breaking life 2 is the win (+5). For the **real defeat**,
the frozen policy fought with no emulation. One scripted rule was added, pressing attack while his
posture is broken, because training never let the agent take a deathblow.

### Genichiro Ashina: defeated

The win shown at the top: his second-life posture breaks at 167 s, the agent performs the final
deathblow, and the defeat cutscene follows. Stochastic frozen policy, no human input, no scripted
deathblow assistance.

| `v27_final` + reflexes + life mask, real fights, Dec 25 | Result |
|---|---|
| Full two-life wins | **1 / 212** (`fights_10#5`), video-verified |
| First deathblows | 39 / 212 (18%) |
| Winning fight | first deathblow at 62 s; second life 100 s, boss HP 1598 → 698, then posture break → final deathblow; Wolf alive at 96 / 320 HP |

The road there is below and in the [Dec 25 session log](docs/training_sessions/20261225_genichiro_defeated.md).

### Genichiro Ashina: first real deathblow

The transfer target is the **opening Ashina Reservoir encounter**, before the prosthetic arm.
The Yamauchi policy was used to initialize a new PPO run against Genichiro, using the same
48 memory features and 10 controller actions.

<p align="center">
  <img src="docs/media/genichiro_first_deathblow.gif" width="560" alt="Frozen PPO policy performing a real first deathblow on opening Genichiro; one boss life marker disappears, with one life remaining">
  <br>
  <sub><b>First real deathblow against Genichiro</b>, recorded October 24, 2026, in evaluation attempt 2 of 3.<br>
  One boss life taken; the agent later lost the fight. <a href="docs/media/genichiro_first_deathblow.mp4">Watch the 14-second clip</a> (silent).</sub>
</p>

| Measure | Recorded result |
|---|---|
| Real first-life deathblow, frozen policy | **1 / 3 attempts**, visually verified; no scripted deathblow assistance |
| Full two-life victories | **0 / 3 attempts** |
| October 24 training run | **54,899 collected policy steps**, **286 completed practice episodes** |
| First-life breaks in early-stop practice | **0 / 286 episodes** |
| Mean boss HP damage, first / last 50 practice episodes | **11.49% / 13.72%** |

Practice stops at **35% player HP**; the real evaluation continues below that cutoff. The verified
deathblow occurred with **32 / 320 HP (10%)** remaining, explaining why the real fight reached a
milestone absent from early-stop practice. The damage trend suggests partial improvement; three
evaluation attempts do not establish reliable boss completion. See the
[reviewed results and limitations](docs/training_sessions/20261024_genichiro_verdict.md).

A separate [full-fight evaluator](scripts/evaluate_tutorial_fight.py) recorded all three real attempts.
It freezes the policy, stops the training protection thread, switches process memory to read-only
for combat, and records the entire attempt. Both actual deathblows must be confirmed in footage
before reporting a full win. Menu failures still require checkpoint replay. The first-life result has since been repeated
(below), and on Dec 25 the second life was completed too.

**December 16 follow-up: train and judge the policy you actually optimize.** Fine-tuning the
October policy degraded it in every session when progress was judged on its greedy (argmax)
actions. The policy sits near ties between actions: a fine-tune with a KL of only 0.008 from the
original flipped **11%** of its greedy choices. Training and evaluating the *sampled* policy
instead gave the first fine-tuned improvement:

| Policy (real fights, sampled actions, no assistance) | Fights | Mean boss HP damage | First deathblows |
|---|---:|---:|---:|
| October policy | 3 | 11.7% | 0 |
| Fine-tuned in sampled mode (+55k steps) | 26 | 27.3% | **1** (video-verified) |
| Fine-tuned further, Dec 17 (+42k steps) | 30 | 26.7% | **3** (video-verified) |
| Fine-tuned further, Dec 17 (+82k steps) | 10 | 22.1% | 0 |

Small samples: this was a lead, not a solved fight. Short practice checks (two 60 s fights) turned out not to
predict real-fight results, so policies are compared in real fights only.

**December 19–23 follow-up: the agent's own reflexes.** `v27_final` was fine-tuned to deflect
Genichiro's perilous thrust (attack 3025) at the right moment. An attack lab then measured, from
hundreds of practice trials, which fixed response (deflect, guard, jump or dodge, at what delay) avoids
each of his attacks. Those measured responses are played as **reflexes**: when a listed attack starts
within 6 m, a 5 ms thread takes the controller, plays the response, and hands control back when the
attack ends. Results with reflexes are always labelled *policy + reflexes*.

| `v27_final`, real fights, Dec 22 | Fights | Mean boss HP damage | Mean fight length | First deathblows |
|---|---:|---:|---:|---:|
| Policy alone | 39 | 29.7% | 32 s | 2 (5%) |
| Policy + reflexes | 71 | 45.3% | 60 s | **16 (23%)**, all video-verified |

The difference is unlikely to be chance (one-sided Fisher exact p = 0.014). Fine-tuning *with*
reflexes did not help: v30 won 5 practice fights but landed 0 deathblows in 5 real ones, the fourth
fine-tune in a row that improved in practice and got worse in real fights.

**The second life is the wall.** In 18 second lives the Wolf started with a median 148 / 320 HP,
survived a median 14 s, and took at most 35% of Genichiro's second health bar. Most deaths came from
his grab (4100), his rage combo (41500) and attack 3067. On Dec 23 a second lab started 70% of its
episodes in the real second life (156 trials): holding guard avoids 3030 (hit 0 / 6, against 8 / 9 with
no input) and the rage combo (1 / 9, against 4 / 10), and both were added to the reflexes. Nothing tried
that day avoided the grab. In real fights (Dec 24) the 3030 reflex backfired (3030 hit through the held
guard in 6 of 6 fights) and was removed; the rage-combo reflex was kept.

**Why the policy stopped fighting in the second life.** On Dec 24 (123 real fights, 28 video-verified
first deathblows) the policy chose attack on 36% of its steps in the first life but only 5-8% in the
second. Its observation includes a life feature that reads "second life"; in training it only saw that
value in practice second lives, where Genichiro still uses his first-life moves. Keeping the feature at
"first life" during the real second life (*policy + reflexes + life mask*):

| Second lives, Dec 24 | Count | Attack share | Mean boss damage | Max |
|---|---:|---:|---:|---:|
| Life feature normal | 18 | 5-8% | 3% | 10% |
| Life feature masked | 10 | 17% | **12%** | **35%** |

(one-sided Mann-Whitney p = 0.027 for damage). The Wolf now fights back in the second life.

**The win (Dec 25).** A morning lab from real second-life starts found that a jump at 0.40 s avoids
3067, 3020, 3062, 3016 and the grab 4100 (hit 0 / 19 against 13 / 22 with no input). These were added
as reflexes. In 212 masked real fights the second lives that took 45% or more of Genichiro's HP all
used the new table, and one of them broke his second posture bar: the agent took the final deathblow
(`fights_10#5`, above). The final deathblow leaves him at 1 HP, not 0, so the evaluator now flags such
attempts as `possible_full_win` for video review.

Every experiment, including those that failed, is in the [training log](docs/training_sessions/README.md).

### Learning progression

| Stage | Opponent | Result |
|---|---|---|
| 1 | Ashina soldiers (posture 35–120) | win rate up to **96%**, time to win 4.1 s → 3.0 s (679 episodes) |
| 2 | Yamauchi, first posture break | **26% → 54%** peak (264 episodes), warm-started from stage 1 |
| 3 | Yamauchi, both lives | **12% → 96%**, then **30 / 30** in evaluation (warm-started from stage 2) |

<details>
<summary>Stage 1–2 training curves</summary>
<p align="center">
  <img src="docs/media/training_results.png" width="820" alt="Rolling 50-episode win rate against soldiers (rising to 96 percent) and against Yamauchi's first life (26 percent to a 54 percent peak)">
</p>
</details>

**Caveats:** single seed, one fixed start position, and a policy warm-started across stages.

---

## How it works

```mermaid
flowchart LR
    G["sekiro.exe<br/>(v1.06)"] -- "ReadProcessMemory<br/>pointer chains" --> M["SekiroMemory<br/>player · boss · lock-on · action ID"]
    M --> E["SoldierEnv<br/>(Gymnasium, 10 Hz)"]
    E --> A["PPO agent<br/>(Stable-Baselines3)"]
    A -- "action" --> P["Gamepad<br/>virtual Xbox 360 (ViGEm)"]
    P -- "XInput" --> G
    M -- "WriteProcessMemory<br/>(instant resets)" --> G
```

<p align="center">
  <img src="docs/media/demo.gif" width="520" alt="Autonomous bot fighting soldiers with a live overlay of HP, posture, lock-on target, and enemy attack IDs read from game memory">
  <br>
  <sub>What the agent "sees": state read live from game memory (no screen parsing).
  The red banner is an enemy attack ID firing ~0.7 s before the hit.</sub>
</p>

- **Observation** (memory only): HP and posture of both sides, distance, the enemy's action ID (one-hot)
  and time since it changed, the boss's current life, the nearest other enemy, and the last action.
- **Actions:** 10 discrete inputs (attack, deflect, guard, dodge, move ×4, jump, idle) sent through a
  virtual controller at a fixed 10 Hz (step timing late p50 **0.3 ms**, max 1.9 ms).
- **Reward:** damage dealt minus damage taken (HP and posture deltas only, so natural posture
  regeneration is never rewarded), plus win/loss bonuses.
- **Resets:** soldiers and Yamauchi use HP/posture restoration and teleportation between episodes.
  Tutorial Genichiro adds verified save restoration and game relaunch when memory resets fail or the story advances.

### Reverse-engineering highlights

Full details in [docs/memory_map.md](docs/memory_map.md).

- **Player:** `[sekiro.exe+0x3D7A1E0] → +0x88 → +0x1FF8 → +0x18` reaches the stats module (HP `+0x130`,
  posture `+0x148`), found by structural pointer search and validated with vtable checks. It survives
  deaths, area reloads, and full game restarts, and a read takes **~73 µs** for player plus boss.
- **Boss via lock-on:** `[[sekiro.exe+0x3D78058]+0x28]` holds the target's handle, resolved through the
  global character set. A first attempt through an offset inside `WorldChrMan` broke after a death,
  because the object was reallocated with a different layout.
- **Attack anticipation:** enemy `[[ModuleBag+0x80]+0xC8]` is the current action ID. 3000-series values
  are attacks: 46 of 50 hits taken were preceded by one. This was found by correlating hits on an autonomous
  bot with enemy memory over 3,584 frames.
- **Posture counts down in memory**, the opposite of the on-screen bar.

### Engineering challenges

- **Lock-on snaps the camera behind the player** when no target is in view, undoing camera sweeps. The env
  measures camera-relative movement from position deltas and turns the player toward the boss first.
- **A wall between player and boss:** start positions are validated, not guessed. `scripts/find_arena_start.py`
  tests a ring of points for solid ground, a reachable path, and lock-on.
- **Fake wins from game state:** a posture-broken boss is held at 0 posture until his stagger ends, which
  overwrote the life refill and counted life 2 as broken 0.3 s later. A 4 s grace period fixed it.
- **Arena isolation:** other enemies near the boss are cleared at reset (as in SoulsGym), so lock-on can
  only pick the boss.
- **Unattended overnight runs:** screen capture runs in its own process, because native crashes on
  display-mode changes were killing training. Training runs under an auto-restart supervisor that
  resumes from checkpoints, and win GIFs and progress charts post to Discord. Real-fight sessions run
  under a [session watchdog](scripts/session_watchdog.py) that kills stalled batches, restores the
  save, stops on low disk, and keeps going until a deadline (the Genichiro win came from one of these).
- **Windows focus:** a minimized game silently ignores the controller, and a missing Xbox Game Bar
  protocol handler stole focus on every controller connect. Fixed with a no-op handler.

---

## Quick start

Setup references: [controller and driver](docs/input.md) and [memory interface](docs/memory_map.md).

Requirements: Windows 10/11, *Sekiro* on Steam at **v1.06** ([hash](docs/game_version.md)), Python 3.10+ (tested on 3.13).
If the game is not in the default Steam folder, set `SEKIRO_EXE` to the full path of `sekiro.exe`.
Optional: copy `.env.example` to `.env` and set a Discord webhook to get progress posts with charts and GIFs.

```bash
pip install -r requirements.txt
# install the ViGEmBus driver once (admin), then unplug any physical controller: see docs/input.md
python scripts/read_state.py --changes-only   # live player + lock-on target readout
python scripts/random_agent.py 5 yamauchi     # env sanity check with a random policy
python scripts/train_ppo.py --target yamauchi --max-seconds 90 --run my_run   # train (create runs/my_run/STOP to stop)
python scripts/evaluate.py --run my_run --target yamauchi --episodes 30        # frozen-policy evaluation
python scripts/defeat_boss.py --run my_run --target yamauchi                   # real fight + video (permanent kill!)
```

The tutorial Genichiro tools require a verified local pre-fight save and a trained model checkpoint;
personal saves and model weights are excluded from this repository. With those configured locally:

```bash
python scripts/evaluate_tutorial_fight.py --attempts 3 --fight-seconds 180
python -m unittest discover -s tests -v   # offline guard and evaluation checks; does not launch the game
```

The full-fight evaluator uses policy actions only by default. Its optional `--deathblow-assist`
adds a scripted deathblow button press and labels the evaluation as assisted. Reports and complete
recordings are written under `recordings/genichiro_eval_*`; the pre-fight save is restored between
attempts and during normal cleanup. Every real fight is recorded this way, and each deathblow
reported here was checked in the video.

The winning setup (`v27_final` + reflexes + life mask, sampled actions) as an unattended session:

```bash
# edit "deadline" in the plan first; it restarts stalled batches, restores the save, and posts Discord alerts
python scripts/session_watchdog.py scripts/session_plans/genichiro_masked_fights.json --dir runs/my_session
# end early: create runs/my_session/STOP
```

One batch by hand: `scripts/evaluate_tutorial_fight.py --checkpoint <policy.zip> --reflexes-for 0
--mask-life-for 0 --stochastic --attempts 5 --fight-seconds 240`. Attempts where Genichiro drops to
1 HP in his second life are flagged `possible_full_win` for video review.

```python
from sekirogym.game import SekiroMemory

with SekiroMemory() as game:
    me, boss = game.read_player(), game.read_target()
    print(me.hp, me.posture, boss.hp, boss.posture, boss.attacking)
```

## Repository layout

```
sekirogym/
  game/memory.py      process memory access, pointer chains, CharacterState, HP/posture/position writes
  input/gamepad.py    virtual Xbox 360 controller with Sekiro bindings
  envs/soldier_env.py Gymnasium duel env (soldiers / heavy / Yamauchi presets), instant memory resets
  envs/tutorial_env.py opening Genichiro practice, preparation protection, verified save recovery
  evaluation.py      conservative life-transition evidence; full wins require footage review
  reflexes.py         lab-measured responses to Genichiro's attacks, played by a 5 ms thread
  capture/recorder.py rolling screen recorder in its own process; saves win GIFs
  utils/discord.py    progress notifications (charts, GIFs) to a webhook
scripts/              training, evaluation, real-fight + video, attack lab (probe_perilous.py),
                      session watchdog, arena-start finder, readouts, recorders
docs/                 memory map, input setup, pinned game version
docs/training_sessions/  experiment log: plans and verdicts for every Genichiro session
tests/                offline tests (no game needed): rewards, gates, controller, evaluation
```

## Roadmap

- [x] Memory interface: player, boss (lock-on), enemy action IDs, robust to deaths and restarts
- [x] Control: virtual controller, ~1-frame input latency, camera and lock-on
- [x] Gymnasium env: fixed-rate loop, instant memory resets, isolated boss arena
- [x] PPO baselines: soldiers (96%), Yamauchi first life (54%), Yamauchi both lives (96%, eval 30/30)
- [x] **Leader Yamauchi defeated for real** (two deathblows, first attempt, recorded)
- [x] Opening Genichiro integration and three recorded real fights with read-only combat memory
- [x] **First real Genichiro deathblow**, performed by the policy and verified in footage
- [x] Fine-tuned policy reproduces a real first deathblow (sampled-mode training, Dec 16)
- [x] Repeatable first-life deathblows on Genichiro: **16 in 71** real fights with policy + reflexes (Dec 22)
- [x] Survive Genichiro's second life: rage-combo reflex (Dec 23), life-feature mask (Dec 24, second-life damage 3% → 12%), second-life jump reflexes (Dec 25)
- [x] **Genichiro defeated for real: both deathblows, recorded** (Dec 25, 1 of 212 fights; final goal, the project ends here)

## Related work

[SoulsGym](https://github.com/amacati/SoulsGym) (Dark Souls III, architecture reference) ·
[alpha-sekiro](https://github.com/ChenWendi2001/alpha-sekiro) ·
[DQN_play_sekiro](https://github.com/analoganddigital/DQN_play_sekiro) ·
[Assetto Corsa Gym](https://github.com/dasGringuen/assetto_corsa_gym) ·
[TMRL](https://github.com/trackmania-rl/tmrl)

## Notes

Research project for a single-player, offline game. Memory reading/writing touches only the local
game process. No game assets are redistributed. You need your own copy of *Sekiro*.

## License

The code is released under the [MIT License](LICENSE). *Sekiro: Shadows Die Twice* and the gameplay
footage in `docs/media/` belong to FromSoftware and Activision; this project is not affiliated with
or endorsed by them.

**Author:** S B Shakthi Bala
