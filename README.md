# SekiroGym

**Reinforcement learning for *Sekiro: Shadows Die Twice*: a PPO agent that learned to beat a two-life
mini-boss, built on a game interface reverse-engineered from the game's memory.**

<p align="center">
  <img src="docs/media/yamauchi_defeat.gif" width="560" alt="Trained PPO agent defeating Leader Yamauchi: first deathblow, his second life rising, second deathblow">
  <br>
  <sub><b>The trained agent defeating Leader Yamauchi for real</b>: posture break → deathblow → his second life → second deathblow.<br>
  First attempt, 15.7 s. Full video: <a href="docs/media/yamauchi_defeat.mp4">yamauchi_defeat.mp4</a></sub>
</p>

### Highlights

- **30 / 30 wins** in frozen-policy evaluation against the mini-boss Leader Yamauchi, through **both of his
  lives**. Training full-win rate went **12% → 96%** in ~6 h of real-time play. A random agent broke
  his first life in 0 of 8 duels.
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
| **Real defeat** (no memory writes during the fight) | Killed on the **first attempt in 15.7 s**: two real deathblows, recorded above |
| **Frozen-policy evaluation** (30 duels, deterministic) | **30 / 30 full wins**, 2.00 / 2 lives taken, median **22 s**, 0 losses |
| **Training** (751 episodes, 179k steps, ~6 h) | full-win rate **12% → 96%** (rolling 50), lives taken 0.5 → 1.94 |
| **Random agent** | 0 / 8 duels reached even the first posture break |

<p align="center">
  <img src="docs/media/two_life_training.png" width="820" alt="Training curves for the two-life fight: full-win rate rising from about 12 percent to 96 percent, lives taken per duel rising from 0.5 to 1.94">
</p>

**How the two lives work.** Yamauchi's second life starts only after the first deathblow. A real final
deathblow kills a mini-boss **permanently in the save file**, so during training the second life is
**emulated**: breaking life 1 (posture → 0 or 60% HP) gives +3 and refills him through a memory write,
with a 4 s grace period (his real recovery time). Breaking life 2 is the win (+5). For the **real defeat**,
the frozen policy fought with no emulation. One scripted rule was added, pressing attack while his
posture is broken, because training never let the agent take a deathblow.

### Genichiro Ashina: transfer-learning experiment

The next target is the **opening Ashina Reservoir encounter**, before the prosthetic arm.
The Yamauchi policy was used to initialize a new PPO run against Genichiro, using the same
48 memory features and 10 controller actions.

<p align="center">
  <img src="docs/media/genichiro_training.gif" width="560" alt="PPO training against tutorial Genichiro, showing close-range combat and sword impacts; this is a training sample, not a victory">
  <br>
  <sub><b>Genichiro training footage</b>, sampled from episode 100. This attempt ended in an early-loss reset.<br>
  Original 8-second clip: <a href="docs/media/genichiro_training.mp4">genichiro_training.mp4</a></sub>
</p>

| Measure | Recorded result |
|---|---|
| Unattended session | Six-hour budget completed |
| Saved totals, including setup trials | **119,530 policy steps**, **928 completed episodes** |
| First-posture-break practice | **0 posture breaks**; a full two-life victory has not been demonstrated |
| Mean episode duration, first / last 100 | **9.7 s / 22.5 s**; longer episodes alone do not establish better combat skill |

This experiment extends the system to a new boss and exposes its current bottleneck:
**lock-on failures during resets caused repeated game reloads**. Preparation refills HP/posture;
practice episodes stop after substantial player damage or the first posture break. Those conditions
are different from a real two-life fight. The [session report](docs/training_sessions/20261019_140520_genichiro.md)
records the outcome.

A separate [full-fight evaluator](scripts/evaluate_tutorial_fight.py) is prepared for live validation.
It freezes the policy, stops the training protection thread, switches process memory to read-only
for combat, and records the entire attempt. Both actual deathblows must be confirmed in footage
before reporting a full win. Reliable resets and successful two-life evaluation remain open work.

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

**Caveats:** single seed, one fixed start position, and a policy warm-started across stages. Multi-seed
evaluation and randomized starts are next.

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
  resumes from checkpoints, and win GIFs and progress charts post to Discord.
- **Windows focus:** a minimized game silently ignores the controller, and a missing Xbox Game Bar
  protocol handler stole focus on every controller connect. Fixed with a no-op handler.

---

## Quick start

Setup references: [controller and driver](docs/input.md), [memory interface](docs/memory_map.md),
and [research roadmap](docs/roadmap.md).

Requirements: Windows 10/11, *Sekiro* on Steam at **v1.06** ([hash](docs/game_version.md)), Python 3.10+ (tested on 3.13).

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
attempts and during normal cleanup. This evaluation path has passed offline checks and still needs live validation.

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
  capture/recorder.py rolling screen recorder in its own process; saves win GIFs
  utils/discord.py    progress notifications (charts, GIFs) to a webhook
scripts/              training, evaluation, real-fight + video, arena-start finder, readouts, recorders
docs/                 memory map, input setup, pinned game version, full research roadmap
```

## Roadmap

- [x] Memory interface: player, boss (lock-on), enemy action IDs, robust to deaths and restarts
- [x] Control: virtual controller, ~1-frame input latency, camera and lock-on
- [x] Gymnasium env: fixed-rate loop, instant memory resets, isolated boss arena
- [x] PPO baselines: soldiers (96%), Yamauchi first life (54%), Yamauchi both lives (96%, eval 30/30)
- [x] **Leader Yamauchi defeated for real** (two deathblows, first attempt, recorded)
- [x] Opening Genichiro integration, six-hour transfer-learning experiment, recorded progress and session report
- [ ] Reliable Genichiro reset recovery and live validation of the real two-life evaluator
- [ ] Verified two-life Genichiro victory
- [ ] Multi-seed evaluation, randomized starts, deflect-aware reward
- [ ] Bosses: Lady Butterfly, Genichiro, and beyond; human demonstrations and BC → RL fine-tuning

Full research plan, related work, and evaluation protocol: [docs/roadmap.md](docs/roadmap.md).

## Related work

[SoulsGym](https://github.com/amacati/SoulsGym) (Dark Souls III, architecture reference) ·
[alpha-sekiro](https://github.com/ChenWendi2001/alpha-sekiro) ·
[DQN_play_sekiro](https://github.com/analoganddigital/DQN_play_sekiro) ·
[Assetto Corsa Gym](https://github.com/dasGringuen/assetto_corsa_gym) ·
[TMRL](https://github.com/trackmania-rl/tmrl)

## Notes

Research project for a single-player, offline game. Memory reading/writing touches only the local
game process. No game assets are redistributed. You need your own copy of *Sekiro*.

**Author:** S B Shakthi Bala
