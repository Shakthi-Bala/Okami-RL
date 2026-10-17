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

> **Status:** the game interface (state, control, resets) is working and tested. The Gymnasium
> wrapper and first PPO baseline are next. See [Roadmap](#roadmap).

## What works today

| Capability | Result |
|---|---|
| **Read game state from memory** | Player and boss HP, posture, position, lock-on target, enemy action ID. **~73 µs** per step for player + boss |
| **Survive deaths and restarts** | Static pointer chains re-resolved every read. Verified across deaths, area reloads, and full game restarts |
| **"Which attack is coming"** | Enemy action ID: 46 of 50 hits taken were preceded by a nearby enemy's attack ID, **median 729 ms** before impact |
| **Control the game** | Virtual Xbox 360 controller. Input registers in the game in **12–19 ms (~1 frame)** |
| **Fast resets** | Teleport by writing player position. No loading screens needed to restart a fight |
| **Autonomous play** | Scripted bot, 5 min hands-off: **11 kills, 3 deaths**, recovered from every death on its own |

## How it works

```mermaid
flowchart LR
    G["sekiro.exe<br/>(v1.06)"] -- "ReadProcessMemory<br/>pointer chains" --> M["SekiroMemory<br/>player · boss · lock-on · action ID"]
    M --> E["SekiroEnv<br/>(Gymnasium, in progress)"]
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

## Quick start

Requirements: Windows 10/11, *Sekiro* on Steam at **v1.06** ([hash](docs/game_version.md)), Python 3.10+ (tested on 3.13).

```bash
pip install vgamepad dxcam opencv-python pillow numpy
# install the ViGEmBus driver once (admin), then unplug any physical controller: see docs/input.md
python scripts/read_state.py --changes-only   # live player + lock-on target readout
python scripts/test_input.py                  # virtual-controller check + latency
python scripts/soldier_bot.py recordings/bot.pkl 300  # autonomous data-collection bot (Ashina Outskirts)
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
  game/memory.py      process memory access, pointer chains, CharacterState, teleport
  input/gamepad.py    virtual Xbox 360 controller with Sekiro bindings
  utils/discord.py    progress notifications (charts, GIFs) to a webhook
scripts/              live readout, input test, soldier bot, demo recorder, GIF maker
docs/                 memory map, input setup, pinned game version, full roadmap
```

## Roadmap

- [x] Memory interface: player, boss (lock-on), enemy action IDs, robust to deaths and restarts
- [x] Control: virtual controller, ~1-frame input latency, camera and lock-on
- [x] Reset primitive (teleport) and an autonomous bot that recovers from deaths
- [ ] `SekiroEnv` Gymnasium wrapper (observation, action space, reward, fixed-rate loop)
- [ ] Random-agent stability test (1,000 episodes), then a PPO baseline on a single enemy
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
