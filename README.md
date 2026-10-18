# SekiroGym

**A reinforcement-learning environment for *Sekiro: Shadows Die Twice*, built by reverse-engineering the game's memory.**

<p align="center">
  <img src="docs/media/demo.gif" width="560" alt="Autonomous bot fighting soldiers in Sekiro, with a live overlay of HP, posture, lock-on target, and enemy attack IDs read from game memory">
  <br>
  <sub>An autonomous bot fights soldiers through a virtual Xbox controller. The overlay is read live from game memory (no screen parsing).<br>
  The red banner appears when an enemy's attack ID fires, ~0.7 s before the hit lands.</sub>
</p>

Souls-like boss fights are a hard RL problem: precise timing (deflects), partial observability,
real-time control, and sparse success. SekiroGym exposes the game as a Gymnasium-style environment
with ground-truth state, so agents can learn from the same signals a skilled player reacts to.

> **Status:** a PPO agent trained only on memory features beats the mini-boss **Leader Yamauchi**
> through **both of his lives in 30 of 30** frozen-policy evaluation duels (random agent: 0 of 8 first-life
> breaks). See [Full two-life fight](#full-two-life-fight-vs-leader-yamauchi) and [Roadmap](#roadmap).

## What works today

| Capability | Result |
|---|---|
| **Read game state from memory** | Player and boss HP, posture, position, lock-on target, enemy action ID. **~73 µs** per step for player + boss |
| **Survive deaths and restarts** | Static pointer chains re-resolved every read. Verified across deaths, area reloads, and full game restarts |
| **"Which attack is coming"** | Enemy action ID: 46 of 50 hits taken were preceded by a nearby enemy's attack ID, **median 729 ms** before impact |
| **Control the game** | Virtual Xbox 360 controller. Input registers in the game in **12–19 ms (~1 frame)** |
| **Fast resets** | HP/posture restore + teleport by memory write. No deaths or loading screens between episodes |
| **Gymnasium environment** | `SoldierEnv`: fixed 10 Hz loop (late p50 **0.3 ms**, max 1.9 ms), 10 discrete actions, damage-delta reward, isolated boss arena |
| **Learning** | PPO in real time at 1× speed: soldiers up to **96%**. Yamauchi full two-life fight **12% → 96%** in training, **30 / 30** in evaluation |

## How it works

```mermaid
flowchart LR
    G["sekiro.exe<br/>(v1.06)"] -- "ReadProcessMemory<br/>pointer chains" --> M["SekiroMemory<br/>player · boss · lock-on · action ID"]
    M --> E["SoldierEnv<br/>(Gymnasium)"]
    E --> A["Agent<br/>(PPO / DQN / BC)"]
    A -- "action" --> P["Gamepad<br/>virtual Xbox 360 (ViGEmBus)"]
    P -- "XInput" --> G
    M -- "WriteProcessMemory<br/>(teleport reset)" --> G
```

**Reverse-engineering highlights** (full details in [docs/memory_map.md](docs/memory_map.md)):

- **Player:** `[sekiro.exe+0x3D7A1E0] → +0x88 → +0x1FF8 → +0x18` reaches the stats module (HP `+0x130`,
  posture `+0x148`), found by structural pointer search and validated with vtable checks.
- **Boss via lock-on:** `[[sekiro.exe+0x3D78058]+0x28]` holds the target's handle, resolved to the
  character through the global character set. A first attempt through an offset inside `WorldChrMan`
  broke after a death, because the object was reallocated with a different layout. The static
  lock-on manager survives reloads.
- **Attack anticipation:** enemy `[[ModuleBag+0x80]+0xC8]` holds the current action ID. 3000-series
  values are attacks, held for the whole swing. This was discovered by correlating hits on an
  autonomous bot with enemy memory over 3,584 frames.
- **Posture counts down in memory** (on-screen bar is inverted). Rewards use only damage deltas so
  natural regeneration is never rewarded.

## Full two-life fight vs. Leader Yamauchi

<p align="center">
  <img src="docs/media/yamauchi_defeat.gif" width="480" alt="Trained agent defeating Leader Yamauchi for real: first deathblow, his second life, second deathblow">
  <br>
  <sub><b>The real defeat</b> (both deathblows, no memory writes during the fight). Full video: <a href="docs/media/yamauchi_defeat.mp4">yamauchi_defeat.mp4</a></sub>
</p>

**Real kill, first attempt, 15.7 s.** The frozen policy fought Yamauchi with **no emulation and no
refills**. It broke his posture (180 → 0), landed the first deathblow, his second life rose with full
HP and posture, and it broke him again for the second deathblow. One scripted rule was added: while
the boss's posture is broken, press attack (the deathblow input). Training never let the agent take a
deathblow, because the env refilled the boss at the posture break. Script: `scripts/defeat_boss.py`.

Yamauchi has **two lives**: his second life starts only after the first deathblow. An episode is a
**win** only when **both** lives are broken (posture to 0, or 60% HP taken, on each life).

| | Result |
|---|---|
| **Frozen-policy evaluation** (30 duels, deterministic) | **30 / 30 full wins**, 2.00 / 2 lives taken, median **22 s** per fight, 0 losses |
| Training (751 episodes, 179k steps, ~6 h real time) | full-win rate **12% → 96%** (rolling 50), lives taken 0.5 → 1.94 |
| Random agent | 0 / 8 duels reached even the first posture break |

<p align="center">
  <img src="docs/media/two_life_training.png" width="820" alt="Two-life training curves: full-win rate rising from about 12 percent to 96 percent, and lives taken per duel rising from 0.5 to 1.94">
</p>

How the second life is handled: a real final deathblow kills a mini-boss **permanently in the save
file**, so lives are **emulated**. Breaking life 1 gives +3 reward and refills Yamauchi through a memory
write, with a 4 s grace period (about his real recovery time, and long enough for the game to release
its posture-broken state). Breaking life 2 is the win (+5). The current life is part of the observation.
No real deathblow landed during training.

Caveats: single seed, one fixed start position, emulated second life (no deathblow animation), and a
policy warm-started from the earlier Yamauchi and soldier runs. Next up: multiple seeds, randomized
starts, and a second boss.

## First training results

<p align="center">
  <img src="docs/media/training_results.png" width="820" alt="Rolling 50-episode win rate of PPO against Ashina soldiers (rising to 96%) and against Leader Yamauchi (rising from 26% to a 54% peak; random agent 0%)">
</p>

PPO (Stable-Baselines3, MLP 128×128) on memory features only: HP and posture of both sides, distance,
the enemy's action ID (one-hot) plus time since it changed, the nearest other enemy, and the last action.
A **win** is breaking the enemy's posture (the deathblow opening) or taking 60% of its HP. A **loss** is
the agent dropping to 30% HP. Everything runs in real time at 1× game speed on one PC.

| Opponent | Episodes | Win rate (first 50 → last 50) | Best 50-episode window | Median time to win |
|---|---|---|---|---|
| Ashina soldiers | 679 | 68% → 82% | **96%** | 4.1 s → 3.0 s |
| Leader Yamauchi (mini-boss) | 264 | 26% → 42% | **54%** | 11.0 s → 8.7 s |
| Random agent vs. Yamauchi | 8 | 0% | – | – |

The Yamauchi policy was warm-started from the soldier policy. Engineering lessons from getting
hours-long unattended training to work:

- **Lock-on snaps the camera behind the player** when no target is in view, which undoes camera sweeps.
  The env measures camera-relative movement from position deltas and turns the player toward the boss first.
- **Arena isolation:** other enemies near the boss are cleared at reset (as in SoulsGym's boss arenas), so
  lock-on can only pick the boss.
- **Start positions are validated, not guessed:** `scripts/find_arena_start.py` tests a ring of points for
  solid ground, a reachable path, and lock-on. The first start had a wall between player and boss.
- **Process isolation:** screen capture (dxcam) can crash natively on display-mode changes, so it runs in
  its own process, and training runs under an auto-restart supervisor that resumes from checkpoints.
- The game must stay the **foreground window**. A minimized game silently ignores the virtual controller.

Caveat: these are single-seed runs with the win defined as the first posture break, not a full
two-deathblow kill. Multi-seed evaluation, full-fight episodes, and 1×-speed evaluation of frozen
checkpoints are next.

## Quick start

Requirements: Windows 10/11, *Sekiro* on Steam at **v1.06** ([hash](docs/game_version.md)), Python 3.10+ (tested on 3.13).

```bash
pip install -r requirements.txt
# install the ViGEmBus driver once (admin), then unplug any physical controller: see docs/input.md
python scripts/read_state.py --changes-only   # live player + lock-on target readout
python scripts/test_input.py                  # virtual-controller check + latency
python scripts/random_agent.py 5 yamauchi     # env sanity check with a random policy
python scripts/train_ppo.py --target yamauchi --max-seconds 90 --run my_run   # train (create runs/my_run/STOP to stop)
python scripts/evaluate.py --run my_run --target yamauchi --episodes 30        # frozen-policy evaluation
python scripts/soldier_bot.py recordings/bot.pkl 300  # scripted data-collection bot (Ashina Outskirts)
python scripts/record_demo.py recordings/demo 90      # record gameplay + per-frame memory readout
```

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
  capture/recorder.py rolling screen recorder in its own process; saves win GIFs
  utils/discord.py    progress notifications (charts, GIFs) to a webhook
scripts/              training, random agent, arena-start finder, live readout, input test, bot, recorders
docs/                 memory map, input setup, pinned game version, full roadmap
```

## Roadmap

- [x] Memory interface: player, boss (lock-on), enemy action IDs, robust to deaths and restarts
- [x] Control: virtual controller, ~1-frame input latency, camera and lock-on
- [x] Reset primitive (teleport) and an autonomous bot that recovers from deaths
- [x] Gymnasium env (observation, action space, reward, fixed-rate loop, instant resets, isolated arena)
- [x] First PPO baselines: soldiers (up to 96%) and Leader Yamauchi (up to 54% posture breaks, random 0%)
- [x] Full-fight episodes (both of Yamauchi's lives): **30 / 30** in frozen-policy evaluation
- [x] **Leader Yamauchi defeated for real** (two deathblows, first attempt, recorded)
- [ ] Multi-seed evaluation, randomized starts, deflect-aware reward
- [ ] Human demonstrations, BC → RL fine-tuning, then bosses (Genichiro and beyond)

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
