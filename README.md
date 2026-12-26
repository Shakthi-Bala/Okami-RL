# SekiroGym

[![tests](https://github.com/Shakthi-Bala/SekiroGym/actions/workflows/tests.yml/badge.svg)](https://github.com/Shakthi-Bala/SekiroGym/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Reinforcement learning for *Sekiro: Shadows Die Twice*: a PPO agent that beat a two-life mini-boss and
then Genichiro Ashina, built on a game interface reverse-engineered from the game's memory.**

> **Status: final goal reached.** On Dec 25, 2026 the agent defeated Genichiro Ashina for real, taking
> both of his lives (policy + reflexes + life mask, 1 win in 212 real fights, verified in video).
> **Read the story:** [Teaching a reinforcement-learning agent to beat Genichiro](docs/writeup.md).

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
- **Found and fixed the practice-to-real gap with measurements, not guesses:** the agent's own
  lab-measured responses played as reflexes took real first deathblows from **5% to 23%**, and masking one
  misleading observation feature took second-life boss damage from **3% to 12%**. Every claim is checked
  against recorded video.
- **Learns from game memory, not pixels:** HP, posture, distance, and the enemy's **attack ID**, which fires
  a median **729 ms** before a hit lands.
- **Built from scratch:** pointer chains found by reverse engineering, a virtual Xbox controller (~1 frame
  input latency), instant resets by memory writes, and a fault-tolerant training loop that ran overnight
  unattended.

**Stack:** Python · PyTorch · Stable-Baselines3 (PPO) · Gymnasium · Win32 process-memory APIs · ViGEm virtual
gamepad · dxcam · NumPy · OpenCV

---

## Results

### Genichiro Ashina: defeated

The win shown at the top: his second-life posture breaks at 167 s, the agent performs the final
deathblow, and the defeat cutscene follows. Stochastic frozen policy, no human input, no scripted
deathblow assistance.

| `v27_final` + reflexes + life mask, real fights, Dec 25 | Result |
|---|---|
| Full two-life wins | **1 / 212** (`fights_10#5`), video-verified |
| First deathblows | 39 / 212 (18%) |
| Winning fight | first deathblow at 62 s; second life 100 s, boss HP 1598 → 698, then posture break → final deathblow; Wolf alive at 96 / 320 HP |

Full write-up of the winning session: [Dec 25 session log](docs/training_sessions/20261225_genichiro_defeated.md).

### How it got there

| Step | What changed | Real-fight result |
|---|---|---|
| Oct 24 | PPO warm-started from the Yamauchi policy | first real deathblow, 1 / 3 fights |
| Dec 16–17 | Train and judge the *sampled* policy, not argmax (a KL of 0.008 flipped 11% of greedy actions) | 3 deathblows in 30 fights |
| Dec 19 | Fine-tune to deflect the perilous thrust (`v27_final`) | 6 deathblows in 69 fights (policy alone, Dec 19–22; [clip](docs/media/genichiro_v27_deathblow.mp4)) |
| Dec 22 | **Reflexes**: the agent's lab-measured response to each attack, played by a 5 ms thread | 16 / 71 (23%) vs 2 / 39 without (p = 0.014) |
| Dec 24 | **Life mask**: the policy barely attacked in the second life because one observation feature read "second life"; masking it | second-life attack share 5–8% → 17%, damage 3% → 12% (p = 0.027) |
| Dec 25 | Jump reflexes against the second-life killers (lab: hit 0 / 19 vs 13 / 22) | **first full two-life win**, 1 / 212 |

Four fine-tunes in a row improved in practice and got worse in real fights, so every policy is judged
in real, recorded fights. Details and numbers: [How the agent got to the win](docs/genichiro_story.md).
Every experiment, including those that failed, is in the [training log](docs/training_sessions/README.md).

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

The tutorial Genichiro tools need your own save at the opening Genichiro fight (saves are personal and
not included) and a policy. The winning policy, `v27_final.zip`, is attached to the
[v1.0 release](../../releases); put it at `runs/genichiro_20261219/v27_final.zip`.

To pin your save: stand in the Ashina Reservoir field before the Genichiro fight, quit to the title
screen, close the game, and run `python scripts/pin_checkpoint.py`. It copies the save into `saves/`
and records its sha256 in `saves/checkpoint.json`; every restore between fights is checked against
that hash. (Alternatively, set `SEKIRO_CHECKPOINT` and `SEKIRO_CHECKPOINT_SHA256`.) Then:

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
scripts/archive/      tools from abandoned November experiments, kept for the training log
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
