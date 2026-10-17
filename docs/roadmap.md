# SekiroGym — Reinforcement Learning for Sekiro: Shadows Die Twice

> A research roadmap for training RL agents to defeat Sekiro bosses, building a reusable
> environment, and turning the work into a publishable benchmark.
>
> **Audience:** a grad student strong in math, deep learning, and computer vision, new to RL.

---

## Table of Contents

1. [Project Goals](#1-project-goals)
2. [Prior Work and Where the Bar Is](#2-prior-work-and-where-the-bar-is)
3. [Research Questions (Decide Early)](#3-research-questions-decide-early)
4. [Hardware and Software Setup](#4-hardware-and-software-setup)
5. [Roadmap Overview](#5-roadmap-overview)
6. [Phase 0 — RL Foundations](#phase-0--rl-foundations-35-weeks)
7. [Phase 1 — Implement Algorithms Yourself](#phase-1--implement-algorithms-yourself-23-weeks)
8. [Phase 2 — Learn the Game and the Tooling](#phase-2--learn-the-game-and-the-tooling-23-weeks)
9. [Phase 3 — Build SekiroGym](#phase-3--build-sekirogym-48-weeks)
10. [Phase 4 — Human Demonstrations](#phase-4--human-demonstrations-12-weeks-ongoing)
11. [Phase 5 — First Boss: Baselines](#phase-5--first-boss-baselines-46-weeks)
12. [Phase 6 — Scale to More Bosses](#phase-6--scale-to-more-bosses-24-months)
13. [Phase 7 — Paper and Release](#phase-7--paper-and-release-12-months)
14. [Repository Structure](#repository-structure)
15. [Debugging and Common Pitfalls](#debugging-and-common-pitfalls)
16. [Resources](#resources)

---

## 1. Project Goals

| Level | Goal | Realistic outcome |
|---|---|---|
| Milestone 1 | Agent learns to deflect reliably against Hanbei the Undying | Working environment, sanity check |
| Milestone 2 | Agent beats **full Genichiro** (all phases) at a meaningful win rate | Likely beyond any public Sekiro RL result |
| Milestone 3 | Agents beat 4–6 bosses with a shared codebase and evaluation protocol | Workshop / IEEE CoG / AIIDE paper |
| Milestone 4 | Open benchmark + human demonstration dataset + baselines | NeurIPS Datasets & Benchmarks–style paper |
| Long-term dream | Every boss in the game | Multi-year effort; treat as stretch goal |

The main deliverable is not just "an agent that wins." It is **SekiroGym**: a clean, documented,
open-source environment others can use, with reproducible baselines.

---

## 2. Prior Work and Where the Bar Is

| Project | What it does | Takeaway |
|---|---|---|
| [alpha-sekiro](https://github.com/ChenWendi2001/alpha-sekiro) | DQN + vision models; beats **Genichiro phase 1**; uses `pymem`, `pydirectinput`, Reflections of Strength for resets; pinned to game v1.0.5 | Current best public Sekiro result I could find. Read the code. |
| [DQN_play_sekiro](https://github.com/analoganddigital/DQN_play_sekiro) | Pixel-based DQN, simple reward from health bars | The original, widely cited hobby project |
| [SoulsGym](https://github.com/amacati/SoulsGym) | Gymnasium envs for Dark Souls III bosses via memory read/write; runs game at 3x speed; ~45% win rate on Iudex Gundyr | **The architecture to copy.** Ground-truth state, memory-based resets. |
| [EldenRingAI](https://github.com/jameszampa/EldenRingAI) | Pixel-based agent vs. Tree Sentinel via capture card | Shows how painful pure-vision setups are |
| [HollowKnight_RL](https://github.com/seermer/HollowKnight_RL) | DQN variants on Hollow Knight bosses, good reference list | Good example of reward-shaping iteration |
| [Assetto Corsa Gym](https://github.com/dasGringuen/assetto_corsa_gym) ([paper](https://arxiv.org/abs/2407.16680)) | Commercial game → RL benchmark + human dataset; **NeurIPS 2024 D&B** | **The paper template to follow** |
| [TMRL](https://github.com/trackmania-rl/tmrl) | Real-time RL framework for Trackmania | Excellent reference for real-time pipelines and latency handling |
| [RLGym](https://rlgym.org) | Rocket League RL ecosystem | Shows what a mature game-RL community looks like |

**Gap you are filling:** no public Sekiro work uses rich memory-based state (boss animation ID + timing),
modern algorithms, human-demo bootstrapping, or a rigorous evaluation protocol.

---

## 3. Research Questions (Decide Early)

A paper without a research question is a project report. Pick 1–2 of these **before** building,
because they determine what you log and which ablations you need.

1. **State representation:** How much do memory features (animation ID, animation timer) help vs. pixels vs. both?
2. **Learning from humans:** How much does pretraining on human demonstrations (BC, offline RL) reduce
   training time compared to RL from scratch? Does fine-tuning surpass the demonstrator?
3. **Real-time RL:** How do action latency and control frequency affect learning in a game that requires
   frame-precise deflects? (See Ramstedt & Pal 2019; Bouteiller et al. 2021.)
4. **Generalization:** Does a boss-conditioned policy trained on N bosses transfer to an unseen boss
   faster than training from scratch?
5. **Game speed:** Does training at 2–3x game speed transfer to evaluation at 1x?

Each question implies ablations, multiple seeds, and a fixed evaluation protocol (see Phase 5).

---

## 4. Hardware and Software Setup

### Hardware
- **Windows 10/11** (the tools rely on Win32 APIs and DirectX)
- NVIDIA GPU with CUDA. The game and training share the GPU; ≥8 GB VRAM recommended, 12+ GB comfortable
- 16–32 GB RAM, SSD (load times affect reset speed)
- Optional: a second machine for training while the game PC only runs the game + inference

### Game
- **Sekiro: Shadows Die Twice** on **Steam**
- No online features and no anti-cheat; memory reading and mods are safe in this single-player game
- ⚠️ **Pin your game version.** Steam auto-updates. Record the version number and the hash of `sekiro.exe`
  in your repo. Memory addresses can change across versions.

### Tools
| Tool | Purpose |
|---|---|
| [Sekiro FPS Unlocker and More](https://github.com/uberhalit/sekirofpsunlockandmore) | Global game speed modifier (RAM patch only), borderless window, FPS unlock |
| [Cheat Engine](https://www.cheatengine.org) | Finding memory addresses and pointer chains |
| Community Sekiro cheat tables (search "Sekiro cheat table" on the FearlessRevolution forum) | Starting points for HP, posture, position, animation addresses |
| [Pymem](https://github.com/srounet/Pymem) | Read/write game memory from Python |
| [DXcam](https://github.com/ra1nty/DXcam) | Fast screen capture (for pixel observations and video logging) |
| [pydirectinput](https://github.com/learncodebygaming/pydirectinput) | DirectInput-compatible keyboard/mouse injection |
| [vgamepad](https://github.com/yannbouteiller/vgamepad) | Virtual Xbox controller (needs ViGEmBus driver) |
| [Gymnasium](https://gymnasium.farama.org) | Standard RL environment API |
| PyTorch, [CleanRL](https://github.com/vwxyzjn/cleanrl), [Stable-Baselines3](https://github.com/DLR-RM/stable-baselines3) | Algorithms |
| [Weights & Biases](https://wandb.ai) or TensorBoard | Experiment tracking |
| [rliable](https://github.com/google-research/rliable) | Statistically sound evaluation and plots |

---

## 5. Roadmap Overview

Approximate timeline for a grad student working part-time on this. Phases 0–2 can overlap.

| Phase | Duration | Output |
|---|---|---|
| 0. RL foundations | 3–5 weeks | Theory understood |
| 1. Implement algorithms | 2–3 weeks | Your own DQN + PPO that solve standard tasks |
| 2. Game + tooling | 2–3 weeks (parallel) | Bosses unlocked, memory addresses found |
| 3. Build SekiroGym | 4–8 weeks | Reliable Gymnasium environment |
| 4. Human demonstrations | 1–2 weeks, ongoing | Recorded (obs, action) dataset |
| 5. First boss baselines | 4–6 weeks | Genichiro results with proper evaluation |
| 6. Scale to more bosses | 2–4 months | Multi-boss benchmark |
| 7. Paper + release | 1–2 months | Paper, code, dataset, video |

**Total: ~9–12 months** to a strong submission. The environment (Phase 3) is where most projects fail;
budget time generously there.

---

## Phase 0 — RL Foundations (3–5 weeks)

Your math and DL background lets you move fast. Focus on what is genuinely new: credit assignment,
exploration, bootstrapping, non-stationary data, and the instability of RL training.

### Core path
1. **Sutton & Barto, *Reinforcement Learning: An Introduction* (2nd ed.)** — [free online](http://incompleteideas.net/book/the-book-2nd.html)
   - Read: Ch. 1, 3 (MDPs), 4 (DP), 5 (MC), 6 (TD), 9–10 (function approximation), 13 (policy gradient)
2. **OpenAI Spinning Up** — [spinningup.openai.com](https://spinningup.openai.com)
   - Read "Introduction to RL" parts 1–3 and the key papers list. Concise, math-first.
3. **Sergey Levine, CS 285 Deep RL (UC Berkeley)** — [course site](https://rail.eecs.berkeley.edu/deeprlcourse/)
   - Lectures on policy gradients, actor-critic, value methods, Q-learning, imitation learning, offline RL.
   - The single best grad-level deep RL course. Do at least some homework.
4. **Hugging Face Deep RL Course** — [huggingface.co/learn/deep-rl-course](https://huggingface.co/learn/deep-rl-course)
   - Practical, hands-on complement; includes a self-play unit.
5. **David Silver's RL course (UCL/DeepMind)** — [davidsilver.uk/teaching](https://www.davidsilver.uk/teaching/)
   - Classic lectures if you prefer video for fundamentals.

### Concepts you must be fluent in before Phase 3
- MDPs, returns, discounting, value/Q functions, Bellman equations
- On-policy vs. off-policy; replay buffers; target networks
- Policy gradient theorem, advantage estimation, **GAE**
- **PPO** (clipping, value loss, entropy bonus) and **DQN** (+ Rainbow components)
- Exploration (ε-greedy, entropy regularization)
- Partial observability (frame stacking, recurrent policies)
- Imitation learning: behavior cloning, distribution shift, DAgger
- Offline RL basics and why naive off-policy RL fails on fixed datasets

### Blog posts that will save you weeks
- Lilian Weng — [Policy Gradient Algorithms](https://lilianweng.github.io/posts/2018-04-08-policy-gradient/)
- Huang et al. — [The 37 Implementation Details of PPO](https://iclr-blog-track.github.io/2022/03/25/ppo-implementation-details/) ⭐
- Andy Jones — [Debugging RL, Without the Agonizing Pain](https://andyljones.com/posts/rl-debugging.html) ⭐
- Alex Irpan — [Deep Reinforcement Learning Doesn't Work Yet](https://www.alexirpan.com/2018/02/14/rl-hard.html) (calibrates expectations)
- John Schulman — "Nuts and Bolts of Deep RL Experimentation" (talk, search on YouTube)

---

## Phase 1 — Implement Algorithms Yourself (2–3 weeks)

Do not skip this. When your Sekiro agent fails, you need to know whether the bug is in the
algorithm, the environment, or the reward. That is only possible if you understand the algorithm
line by line.

1. **DQN from scratch** on `CartPole-v1`, then add target network, Double DQN, and n-step returns.
2. **PPO from scratch** on `LunarLander-v3`, following the "37 details" post. Compare against CleanRL's `ppo.py`.
3. **Pixel-based PPO/DQN** on Atari Pong or Breakout (`ale-py`). Your CV background shines here:
   frame preprocessing, frame stacking, CNN encoders.
4. **Behavior cloning → PPO fine-tuning** on LunarLander using demonstrations from a trained agent.
   This is a miniature version of your Sekiro pipeline.
5. **Evaluation discipline:** run 5 seeds per experiment, plot with `rliable` (IQM + confidence intervals).

**Recommended codebase:** [CleanRL](https://github.com/vwxyzjn/cleanrl). Single-file implementations
make it easy to modify algorithms for a custom real-time environment. Use SB3 for quick baselines.

---

## Phase 2 — Learn the Game and the Tooling (2–3 weeks, parallel)

### Play Sekiro yourself
- Understanding **posture, deflects, Mikiri Counter, perilous attacks, and deathblows** is essential
  for reward and action-space design.
- Beat the bosses you want to train on. **Reflections of Strength** (boss rematches at Sculptor's Idols)
  only unlocks bosses you have already defeated. This is your fast reset mechanism.
- Keep a backup of save files at key points (`%APPDATA%\Sekiro\<id>\S0000.sl2`).

### Learn Cheat Engine
- Work through Cheat Engine's built-in tutorial (`Help → Cheat Engine Tutorial`).
- Learn: value scanning, pointer scanning, pointer chains, AOB (array-of-bytes) signatures.
- **Use AOB signatures + pointer chains**, not static addresses, so your env survives restarts.

### Values to locate (and verify)
| Value | Why |
|---|---|
| Player HP / max HP | Reward, termination |
| Player posture | Reward, state |
| Boss HP / posture | Reward, state, phase detection |
| Player and boss position (x, y, z) and facing | Relative geometry features |
| **Boss animation ID** | The single most informative feature: tells the agent which attack is coming |
| **Boss animation elapsed time** | Lets the agent time deflects |
| Player animation / state flags | Know whether the agent can act (stagger, recovery) |
| Lock-on target | Ensure camera lock is active |
| Game speed variable | Set programmatically instead of via the GUI tool |

Validate each value by watching it in Cheat Engine while playing, and log it alongside screen captures.

---

## Phase 3 — Build SekiroGym (4–8 weeks)

### Architecture

```
┌──────────────┐   read/write    ┌──────────────────┐
│  Sekiro.exe  │◄───────────────►│  GameInterface   │  pymem, pointer chains, AOB scans
└──────┬───────┘                 └────────┬─────────┘
       │ frames (optional)                │ state dict
       ▼                                  ▼
┌──────────────┐                 ┌──────────────────┐
│ FrameGrabber │────────────────►│   SekiroEnv      │  Gymnasium API: reset(), step()
└──────────────┘                 │  - obs builder   │
┌──────────────┐   key events    │  - reward fn     │
│ InputDriver  │◄────────────────│  - termination   │
└──────────────┘                 │  - timing loop   │
                                 └────────┬─────────┘
                                          ▼
                                 ┌──────────────────┐
                                 │ Agent (PPO/DQN…) │
                                 └──────────────────┘
```

### Design decisions

**Control frequency.** Sekiro runs at 60 FPS. Choose a fixed decision rate (start with ~15–20 Hz)
and enforce it with a precise timing loop. Measure the **actual** end-to-end latency
(observation → network → keypress registered in game) and log it. Inconsistent timing is
the most common silent failure in real-time RL.

**Observation space (start with memory features, add pixels later as an ablation).**
- Player: HP, posture, normalized; animation/state flags
- Boss: HP, posture, phase indicator
- Geometry: relative position, distance, relative angle
- Boss animation ID (embedding or one-hot over observed IDs) + animation elapsed time
- Last action(s) taken (helps with latency and partial observability)
- Optional: stacked grayscale frames (84×84 or 128×128) for the pixel ablation

**Action space (discrete to start).**
`noop, attack, deflect (tap guard), guard (hold), release guard, dodge (+direction), jump, move (4–8 directions), mikiri counter`
- Treat tap vs. hold carefully; deflect timing depends on the press moment.
- Keep camera lock-on always active to avoid needing camera control.

**Reward (starting point, expect to iterate).**

```
r_t = + w1 * max(0, Δ boss_posture_damage)
      + w2 * max(0, Δ boss_hp_damage)
      + w3 * deflect_event
      - w4 * max(0, Δ player_hp_lost)
      - w5 * max(0, Δ player_posture_gained)
      + R_win  * boss_defeated
      - R_loss * player_died
      - c (small per-step time penalty, optional)
```
- Use only damage **dealt/taken** (positive deltas), because posture regenerates naturally.
- Log each reward component separately so you can see what the agent is actually optimizing.
- Watch for reward hacking (e.g., guarding forever, running away to avoid damage).

**Resets.**
1. On death or win: wait for the result, return to the Sculptor's Idol, re-enter Reflections of Strength.
2. Faster alternative (SoulsGym-style): write boss HP/posture, player HP, and positions directly to memory
   to restart the fight instantly without loading screens.
3. **Curriculum trick:** start episodes at a later phase by writing the boss phase state, so you can
   train phase 2 without replaying phase 1.

**Game speed.** Set the global speed via memory (as the FPS Unlocker does). If you train at 2–3x,
scale your decision loop accordingly, and **always evaluate at 1x**.

### Environment sanity checks (do all of these before any RL)
- [ ] Random agent runs 1,000 episodes without crashing or desyncing
- [ ] **Human-in-the-loop mode:** you play through the env wrapper with a controller, and the logged
      observations and rewards make sense (this mode also records demonstrations)
- [ ] **Scripted agent** (e.g., "press deflect when animation X reaches time T") deflects reliably;
      proves timing and observation are correct
- [ ] Reward components sum correctly and match on-screen events
- [ ] Reset works 100 times in a row unattended
- [ ] Measured latency and step rate are stable across hours of running

### Minimal skeleton

```python
import gymnasium as gym
import numpy as np
import time

class SekiroEnv(gym.Env):
    def __init__(self, game, inputs, hz=20, speed=1.0):
        self.game, self.inputs = game, inputs
        self.dt = 1.0 / (hz * speed)
        self.speed = speed
        self.action_space = gym.spaces.Discrete(N_ACTIONS)
        self.observation_space = gym.spaces.Box(-np.inf, np.inf, (OBS_DIM,), np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.inputs.release_all()
        self.game.reset_fight()          # memory writes or Reflections of Strength
        self.game.set_speed(self.speed)
        self.prev = self.game.read_state()
        self.t_next = time.perf_counter() + self.dt
        return self._obs(self.prev), {}

    def step(self, action):
        self.inputs.apply(action)
        while time.perf_counter() < self.t_next:   # fixed-rate loop
            pass
        self.t_next += self.dt
        state = self.game.read_state()
        reward, info = self._reward(self.prev, state)
        terminated = state["player_dead"] or state["boss_dead"]
        self.prev = state
        return self._obs(state), reward, terminated, False, info
```

---

## Phase 4 — Human Demonstrations (1–2 weeks, ongoing)

Record yourself fighting each boss **through the env wrapper**, so demonstrations share the exact
observation and action format the agent uses.

- Target: 50–200 fights per boss, including losses (useful for offline RL)
- Log: observations, actions, rewards, timestamps, game version, and optionally video
- Uses: behavior cloning initialization, offline RL, RLPD-style mixed replay, and a human baseline
  for the paper ("agent vs. human win rate")
- ⚠️ For public release, prefer releasing **state-action trajectories** rather than raw game video,
  and check the game's EULA before redistributing anything derived from game assets.

Relevant reading: VPT (Baker et al., 2022), AlphaStar (Vinyals et al., 2019), RLPD (Ball et al., 2023).

---

## Phase 5 — First Boss: Baselines (4–6 weeks)

### Curriculum
1. **Hanbei the Undying** — learn deflecting with no death/reset pressure
2. **Genichiro, phase 1** — match the best public result
3. **Genichiro, full fight** — your first headline result

### Baselines to run (same env, same budget)
| Method | Role |
|---|---|
| Random / scripted | Lower bound and sanity check |
| DQN / Rainbow | Comparison with prior Sekiro work |
| PPO (memory features) | Main on-policy baseline |
| PPO (pixels) and PPO (pixels + memory) | State-representation ablation |
| Behavior cloning | Imitation baseline |
| BC → PPO fine-tune, or RLPD / IQL | "Learning from humans" contribution |
| Human (you) | Reference point |

### Evaluation protocol (this is what makes it a paper)
- Fix the training budget (wall-clock hours **and** env steps)
- **≥5 seeds** per method if feasible (at minimum 3)
- Evaluate each checkpoint on **≥50 fights at 1x speed**, deterministic policy
- Report win rate, boss HP remaining at death, damage taken, fight duration
- Use `rliable`: IQM, bootstrap confidence intervals, performance profiles
- Read: Agarwal et al. 2021 and Henderson et al. 2018 before writing results

---

## Phase 6 — Scale to More Bosses (2–4 months)

- Suggested order (roughly increasing difficulty for RL): Gyoubu Oniwa (mounted, open arena,
  harder geometry), Lady Butterfly, Genichiro, Guardian Ape (phase transition), Corrupted Monk,
  Owl, Sword Saint Isshin (multi-phase, ranged attacks)
- Per-boss: find any new memory values, record demonstrations, train with the same protocol
- **Generalization experiment:** a single policy conditioned on a boss ID (or no ID) trained on
  several bosses; test transfer and fine-tuning speed on a held-out boss
- Handle phase transitions and cutscenes explicitly in the env (pause stepping during cutscenes)
- Keep a results table updated continuously; it becomes the paper's main table

---

## Phase 7 — Paper and Release (1–2 months)

### Target venues (check current calls for papers; deadlines move every year)
| Venue | Fit |
|---|---|
| NeurIPS / ICML / ICLR workshops (games, agents, RL) | First target, quick feedback |
| IEEE Conference on Games (CoG) | Strong fit for game-AI environments and agents |
| AIIDE (AAAI Conference on AI and Interactive Digital Entertainment) | Strong fit |
| Reinforcement Learning Conference (RLC) | If you have a solid RL contribution |
| NeurIPS Datasets & Benchmarks | If benchmark + dataset + baselines are strong (see Assetto Corsa Gym) |

### Paper skeleton (benchmark-style)
1. Introduction: why Souls-like combat is a hard, distinct RL problem (precise timing, partial
   observability, real time, sparse success)
2. Related work: game RL benchmarks, SoulsGym, prior Sekiro projects, real-time RL, learning from demos
3. SekiroGym: interface, observation/action/reward design, resets, timing, speed control
4. Dataset: human demonstrations, collection protocol, statistics
5. Experiments: baselines, ablations answering your research questions
6. Limitations: commercial game, Windows-only, non-determinism, version pinning
7. Release: code, dataset, trained checkpoints, video

### Reproducibility checklist
- [ ] Pinned game version and exe hash documented
- [ ] One-command setup script and a troubleshooting guide
- [ ] Configs for every experiment in the paper
- [ ] Trained checkpoints released
- [ ] Seeds, hardware, and wall-clock time reported
- [ ] Video of agent wins and failure cases

### Strongly recommended
Find a **mentor or co-author** (professor, postdoc, or PhD student in RL). Show them your research
question and evaluation plan at the end of Phase 3, before investing months in experiments.

---

## Repository Structure

```
sekirogym/
├── sekirogym/
│   ├── game/            # memory interface, pointer chains, AOB signatures, version table
│   ├── input/           # keyboard / virtual gamepad drivers
│   ├── capture/         # DXcam frame grabber
│   ├── envs/            # SekiroEnv base + per-boss configs (rewards, resets, phases)
│   ├── wrappers/        # frame stack, action repeat, latency logging, recording
│   └── utils/
├── agents/              # CleanRL-style single-file PPO, DQN, BC, RLPD
├── data/                # demonstration recorder + dataset tools
├── configs/             # experiment configs (one per paper experiment)
├── scripts/             # train.py, eval.py, record_demos.py, sanity_checks.py
├── docs/                # setup guide, memory map, troubleshooting
└── README.md
```

---

## Debugging and Common Pitfalls

| Symptom | Likely cause |
|---|---|
| Agent learns to guard forever or run away | Reward penalizes damage taken more than it rewards progress; add a time penalty or rebalance |
| Learning collapses after early progress | Learning rate too high, missing advantage normalization, value loss scale; check PPO details |
| Works one session, breaks after restart | Static addresses instead of pointer chains / AOB scans |
| Deflects never improve | Latency too high or inconsistent; decision rate too low; animation timer not in obs |
| Rewards look wrong | Posture regeneration counted as negative reward; double-counting on reset frames |
| Training at 3x does not transfer to 1x | Timing mismatch; evaluate at 1x regularly; consider training at 1.5–2x |
| Env silently desyncs over hours | Window focus lost, game paused, loading screen not detected; add watchdogs |

General rules: change one thing at a time, log everything (reward components, latency, action
histograms), and always watch videos of your agent, not just curves.

---

## Resources

### Books and courses
- Sutton & Barto — [Reinforcement Learning: An Introduction (2nd ed.)](http://incompleteideas.net/book/the-book-2nd.html)
- Sergey Levine — [CS 285: Deep Reinforcement Learning](https://rail.eecs.berkeley.edu/deeprlcourse/)
- OpenAI — [Spinning Up in Deep RL](https://spinningup.openai.com)
- Hugging Face — [Deep RL Course](https://huggingface.co/learn/deep-rl-course)
- David Silver — [RL Course](https://www.davidsilver.uk/teaching/)

### Practical guides
- [The 37 Implementation Details of PPO](https://iclr-blog-track.github.io/2022/03/25/ppo-implementation-details/)
- [Debugging RL, Without the Agonizing Pain](https://andyljones.com/posts/rl-debugging.html)
- [Deep RL Doesn't Work Yet](https://www.alexirpan.com/2018/02/14/rl-hard.html)
- [Lilian Weng — Policy Gradient Algorithms](https://lilianweng.github.io/posts/2018-04-08-policy-gradient/)

### Libraries
- [Gymnasium](https://gymnasium.farama.org) · [CleanRL](https://github.com/vwxyzjn/cleanrl) · [Stable-Baselines3](https://github.com/DLR-RM/stable-baselines3) · [rliable](https://github.com/google-research/rliable)
- [Pymem](https://github.com/srounet/Pymem) · [DXcam](https://github.com/ra1nty/DXcam) · [pydirectinput](https://github.com/learncodebygaming/pydirectinput) · [vgamepad](https://github.com/yannbouteiller/vgamepad) · [Cheat Engine](https://www.cheatengine.org)

### Key papers

**Value-based and policy-gradient foundations**
- Mnih et al. 2013 — Playing Atari with Deep RL (DQN) — [arXiv:1312.5602](https://arxiv.org/abs/1312.5602)
- Hessel et al. 2017 — Rainbow — [arXiv:1710.02298](https://arxiv.org/abs/1710.02298)
- Schulman et al. 2015 — GAE — [arXiv:1506.02438](https://arxiv.org/abs/1506.02438)
- Schulman et al. 2017 — PPO — [arXiv:1707.06347](https://arxiv.org/abs/1707.06347)
- Haarnoja et al. 2018 — Soft Actor-Critic — [arXiv:1801.01290](https://arxiv.org/abs/1801.01290)
- Andrychowicz et al. 2020 — What Matters in On-Policy RL — [arXiv:2006.05990](https://arxiv.org/abs/2006.05990)

**Vision-based and sample-efficient RL**
- Yarats et al. 2021 — DrQ-v2 — [arXiv:2107.09645](https://arxiv.org/abs/2107.09645)
- Hafner et al. 2023 — DreamerV3 — [arXiv:2301.04104](https://arxiv.org/abs/2301.04104)
- Schwarzer et al. 2023 — Bigger, Better, Faster (BBF) — [arXiv:2305.19452](https://arxiv.org/abs/2305.19452)

**Imitation, offline RL, and learning from demonstrations**
- Ross et al. 2011 — DAgger — [arXiv:1011.0686](https://arxiv.org/abs/1011.0686)
- Ho & Ermon 2016 — GAIL — [arXiv:1606.03476](https://arxiv.org/abs/1606.03476)
- Kumar et al. 2020 — CQL — [arXiv:2006.04779](https://arxiv.org/abs/2006.04779)
- Kostrikov et al. 2021 — IQL — [arXiv:2110.06169](https://arxiv.org/abs/2110.06169)
- Ball et al. 2023 — RLPD: Efficient Online RL with Offline Data — [arXiv:2302.02948](https://arxiv.org/abs/2302.02948) ⭐
- Baker et al. 2022 — Video PreTraining (VPT) — [arXiv:2206.11795](https://arxiv.org/abs/2206.11795) ⭐

**Real-time RL (directly relevant to deflect timing)**
- Ramstedt & Pal 2019 — Real-Time Reinforcement Learning — [arXiv:1911.04448](https://arxiv.org/abs/1911.04448)
- Bouteiller et al. 2021 — RL with Random Delays — [arXiv:2010.02966](https://arxiv.org/abs/2010.02966)

**Landmark game agents**
- Vinyals et al. 2019 — AlphaStar (Nature) — BC pretraining + RL at scale
- Berner et al. 2019 — OpenAI Five (Dota 2) — [arXiv:1912.06680](https://arxiv.org/abs/1912.06680)
- Wurman et al. 2022 — GT Sophy, Gran Turismo (Nature) — superhuman racing in a commercial game

**Benchmarks and evaluation**
- Remonda et al. 2024 — Assetto Corsa Gym, NeurIPS D&B — [arXiv:2407.16680](https://arxiv.org/abs/2407.16680) ⭐ (template)
- Henderson et al. 2018 — Deep RL That Matters — [arXiv:1709.06560](https://arxiv.org/abs/1709.06560)
- Agarwal et al. 2021 — Deep RL at the Edge of the Statistical Precipice — [arXiv:2108.13264](https://arxiv.org/abs/2108.13264) ⭐

### Game RL projects to study
- [SoulsGym](https://github.com/amacati/SoulsGym) — architecture reference
- [alpha-sekiro](https://github.com/ChenWendi2001/alpha-sekiro) — current Sekiro baseline
- [DQN_play_sekiro](https://github.com/analoganddigital/DQN_play_sekiro)
- [TMRL](https://github.com/trackmania-rl/tmrl) — real-time pipeline reference
- [Assetto Corsa Gym](https://github.com/dasGringuen/assetto_corsa_gym)
- [HollowKnight_RL](https://github.com/seermer/HollowKnight_RL)
- [EldenRingAI](https://github.com/jameszampa/EldenRingAI)
- [RLGym](https://rlgym.org)

---

*Start small: one boss, one research question, rigorous evaluation. Then scale.*
