# INFO: how to run SekiroGym and how the agent learned to beat Leader Yamauchi

## Opening Genichiro setup (2026-10-19)

### Full real-fight evaluation (prepare now, run when ready)

`python -u scripts/evaluate_tutorial_fight.py --attempts 3 --fight-seconds 180`

This is a frozen-policy test, not further training. It restores the verified first-life save before
each attempt. Once preparation finishes, it stops the training protection thread and reopens process
memory **read-only**: real damage, both actual lives, no early-loss threshold, refills, or simulated lives.
The default uses policy actions only. `--deathblow-assist` explicitly adds scripted deathblow button
presses and labels the run as assisted. A button press never counts as a completed deathblow.

Whole-fight MP4s, raw state traces, and `evaluation.json` are saved under `recordings/genichiro_eval_*`.
The recorder must start before the fight is released. Create `STOP` in that evaluation folder to stop.
The save is restored with the game closed after each attempt and on normal Python error cleanup.
Native process termination or power loss can bypass cleanup; the immutable backup remains available.
Lost actors/cutscenes are inconclusive. HP transitions are only candidate life evidence; review both
actual deathblows in the video before certifying a full win. This path still needs live validation.
It does not launch or schedule an evaluation just by being installed.

### First-posture-break practice

The new target `genichiro_tutorial` is the opening Ashina Reservoir encounter, before the prosthetic arm.
It is separate from rooftop Genichiro. Stage one is **one posture break**, not a full combat victory.
The controller uses the existing 48 memory features and 10 actions, at 10 Hz; screenshots are not policy inputs.

```powershell
python -u scripts/train_ppo.py --target genichiro_tutorial --run ppo_genichiro_tutorial_v1 --init-from ppo_yamauchi_2lives_v1 --hours 1 --max-seconds 45 --n-steps 256 --summary-minutes 10 --audio
```

- `sekirogym/envs/tutorial_env.py` handles continuous observation/action/reward, early losses, practice posture breaks,
  memory resets, intro handling, and restoration of the verified pre-fight save when the tutorial story exits.
- Maximum HP and invulnerability are not changed. Preparation refills HP/posture; policy episodes use ordinary HP.
- `saves/20261019_125351Z_genichiro_tutorial_pre_fight/S0000.sl2` is the immutable checkpoint. Its SHA256 is checked
  before each restore; the current save is preserved, Sekiro is closed, and the checkpoint is copied and checked.
- A restored save loads inside the secret passage. A successful load is not yet proof the intro has finished:
  the controller waits until the actual boss is locked on before collecting PPO transitions.
- During PPO updates the tutorial environment opens the pause menu. Discord sending and media encoding run in
  background workers, so they do not block combat control.
- GIFs are silent. MP4 clips optionally include system-output loopback audio, recorded in a separate process;
  a missing audio stream falls back to silent MP4. No microphone is opened.
  The audio worker retains only a rolling twelve seconds. Training samples are posted after episode 10
  and every 100 episodes, in addition to posture-break milestones; notification delivery is logged.
- Optional audio dependencies: `python -m pip install --target .deps --no-deps -r requirements-audio.txt`.
- Logs: `runs/ppo_genichiro_tutorial_v1/train.log`, `train.err.log`, `episodes.csv`, `latest.zip`.
  **Actual stepping** is marked `LIVE policy steps are running`; completed updates are marked
  `PPO update complete`. A saved model with zero timesteps is not evidence of training.
- Create `runs/ppo_genichiro_tutorial_v1/STOP` to stop after a policy step. Do not use the generic random/evaluation
  scripts for this target; the generic environment rejects unsafe tutorial death resets.
- Offline guard regressions: `python -m unittest discover -s tests -v`.
- Overnight supervision: `python -u scripts/supervise_tutorial.py --hours 6 --run ppo_genichiro_tutorial_v1`.
  Use `--adopt-pid <trainer PID>` when the trainer is already running. The supervisor prevents sleep during
  its budget, restarts failed workers, stops after three consecutive setup failures, and restores the
  verified checkpoint with Sekiro closed at the end. It writes `supervisor.json` under the run folder,
  posts a final Discord summary, and makes a local Git commit containing only its session report.

Earlier max-HP-buffer experiments were rejected by the live game and removed. Do not claim their offline tests
validate live tutorial safety. Any story exit requires checkpoint recovery and is not a successful episode.

This is the working notebook for the project: **how to set up and run everything**, and **every problem we
hit, what we tried, and what worked** on the way from "read one HP value" to "a trained agent kills Leader
Yamauchi through both of his lives". For the overview, see [README.md](README.md).

---

## Contents

1. [Current state](#1-current-state)
2. [One-time setup](#2-one-time-setup)
3. [Before every session](#3-before-every-session)
4. [Running things](#4-running-things)
5. [Trained models and outputs](#5-trained-models-and-outputs)
6. [The environment in detail](#6-the-environment-in-detail)
7. [PPO configuration](#7-ppo-configuration)
8. [What we tried, and what made it work](#8-what-we-tried-and-what-made-it-work)
9. [Results at each stage](#9-results-at-each-stage)
10. [Troubleshooting](#10-troubleshooting)
11. [Known limitations and next steps](#11-known-limitations-and-next-steps)

---

## 1. Current state

| Item | Status |
|---|---|
| Game | *Sekiro* v1.06 (Steam build 5794815), see [docs/game_version.md](docs/game_version.md) |
| Best model | `runs/ppo_yamauchi_2lives_v1/latest.zip` (local only, `runs/` is git-ignored) |
| Evaluation | **30 / 30** full two-life wins vs. Leader Yamauchi (frozen, deterministic policy) |
| Real kill | Yamauchi **defeated for real** on 2026-10-18, first attempt, 15.7 s ([video](docs/media/yamauchi_defeat.mp4)) |
| Save file | Yamauchi is now **permanently dead** in the live save. Backups are in `saves/` (see below) |

⚠️ To train or evaluate against Yamauchi again, restore the **pre-defeat** save first
([Restoring a save](#restoring-a-save)).

---

## 2. One-time setup

### Software

1. **Windows 10/11** and *Sekiro* on Steam at **v1.06**. Set Steam to "only update when I launch".
2. **Python 3.10+** (we use 3.13), then:
   ```bash
   pip install -r requirements.txt
   ```
   This installs numpy, gymnasium, stable-baselines3, torch, vgamepad, dxcam, opencv-python, pillow, and matplotlib.
3. **ViGEmBus driver** (virtual Xbox controller, needs admin). The installer ships inside vgamepad:
   `<site-packages>/vgamepad/win/vigem/install/x64/ViGEmBusSetup_x64.msi`.
   Check with PowerShell: `Get-Service ViGEmBus` should show `Running`.
4. **ffmpeg** on PATH (for GIFs and compressed video). We used `winget install Gyan.FFmpeg`.
5. *(Optional)* **Discord webhook** for progress posts: create `.env` in the repo root containing
   `DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...`. It is git-ignored; never commit it.

### Stop the Xbox Game Bar pop-up (important)

Every time a (virtual) Xbox controller connects, Windows tries to open the Xbox Game Bar. If Game Bar is
not installed, a **"Get an app to open this 'ms-gamebar' link"** dialog appears and **steals focus from the
game**, and the controller then stops working. Fix it once (current user only, reversible), in PowerShell:

```powershell
New-Item -Path "HKCU:\Software\Microsoft\GameBar" -Force | Out-Null
New-ItemProperty -Path "HKCU:\Software\Microsoft\GameBar" -Name UseNexusForGameBarEnabled -PropertyType DWord -Value 0 -Force
foreach ($p in "ms-gamebar", "ms-gamingoverlay") {
  $k = "HKCU:\Software\Classes\$p"
  New-Item -Path "$k\shell\open\command" -Force | Out-Null
  Set-ItemProperty $k "(default)" "URL:$p"
  New-ItemProperty $k "URL Protocol" -PropertyType String -Value "" -Force | Out-Null
  New-ItemProperty $k "NoOpenWith" -PropertyType String -Value "" -Force | Out-Null
  Set-ItemProperty "$k\shell\open\command" "(default)" "`"$env:SystemRoot\System32\systray.exe`""
}
```

To undo, delete `HKCU:\Software\Classes\ms-gamebar` and `ms-gamingoverlay`, and set the DWORD back to 1.

### Game settings

- **60 FPS**, game speed **100%**. All timings in this project were measured this way.
- *(Recommended)* **Borderless window** via *Sekiro FPS Unlocker and More*. Exclusive fullscreen minimizes
  itself when it loses focus.

---

## 3. Before every session

| Check | Why |
|---|---|
| **Unplug or turn off the physical controller** | Sekiro reads only XInput **slot 0**. A physical pad takes slot 0 and the virtual pad is ignored |
| **Sekiro open, loaded in game, in the foreground** | A minimized or background game **silently ignores** the virtual controller |
| **Don't use the PC while it runs** | Clicking another window steals focus. Windows blocks scripts from taking focus back |
| **Disable sleep / screen lock** for long runs | Lock or sleep stops input |
| **Back up the save** before anything that can kill a boss | Mini-boss kills are **permanent** |
| Stand near the **Ashina Outskirts** idol by Yamauchi | All presets (soldiers, Yamauchi) are in this area |

### Backing up a save

```powershell
$src = Get-ChildItem "$env:APPDATA\Sekiro" -Recurse -Filter S0000.sl2 | Select-Object -First 1
$dst = "saves\$(Get-Date -Format yyyyMMdd_HHmmss)"; New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item $src.FullName $dst
```

### Restoring a save

**Close Sekiro first**, then copy the backup over the live file:

```powershell
$live = Get-ChildItem "$env:APPDATA\Sekiro" -Recurse -Filter S0000.sl2 | Select-Object -First 1
Copy-Item "saves\20261018_072533\S0000.sl2" $live.FullName -Force   # pre-defeat: Yamauchi alive
```

Existing backups:
- `saves/20261018_072533`: **before** the kill (Yamauchi alive, use this to train or evaluate again)
- `saves/20261018_191954_yamauchi_defeated`: **after** the kill

---

## 4. Running things

All commands run from the repo root. Long jobs print progress. `-u` keeps the output unbuffered.

### 4.1 Sanity checks

```bash
python scripts/read_state.py --changes-only   # live player + lock-on target HP/posture/position
python scripts/test_input.py                  # virtual pad: 8 jumps, press -> lift-off latency
python scripts/random_agent.py 5 yamauchi     # 5 random-policy duels: tests reset, lock-on, timing
python scripts/find_arena_start.py yamauchi   # test start positions around a boss (ground/path/lock-on)
```

`random_agent.py` should print one line per episode and a step-timing summary
(late p50 ~0.3 ms). If reset fails, see [Troubleshooting](#10-troubleshooting).

### 4.2 Training

```bash
python -u scripts/train_ppo.py --target <preset> --max-seconds <episode limit> --hours <limit> \
       --run <run name> [--init-from <other run>]
```

- **Presets:** `soldiers` (195/313 HP), `heavy` (313 only), `yamauchi` (two lives).
- **Resume:** rerunning with the same `--run` resumes from `runs/<run>/latest.zip`.
- **Warm start:** `--init-from <run>` loads that run's `latest.zip` when the new run has none yet.
- **Stop cleanly:** create an empty file `runs/<run>/STOP`. Training saves and exits within a step.
- **Checkpoints:** every 5,000 steps in `runs/<run>/checkpoints/`, plus `latest.zip`.
- **Logs:** `runs/<run>/episodes.csv` (one row per episode) and `runs/<run>/progress.png`.
  If `.env` is set, there are also Discord posts: win GIFs (first 10, then every 25th) and a progress chart every 30 min.

The exact commands that produced the Yamauchi agent (each stage warm-starts from the previous one):

```bash
# Stage 1: soldiers
python -u scripts/train_ppo.py --target soldiers --hours 8 --run ppo_soldiers_v1
# Stage 2: Yamauchi, first posture break (v1 had a bad start position; v2 is the fixed one)
python -u scripts/train_ppo.py --target yamauchi --max-seconds 60 --init-from ppo_soldiers_v1 --hours 6 --run ppo_yamauchi_v1
python -u scripts/train_ppo.py --target yamauchi --max-seconds 60 --init-from ppo_yamauchi_v1 --hours 6 --run ppo_yamauchi_v2
# Stage 3: Yamauchi, both lives
python -u scripts/train_ppo.py --target yamauchi --max-seconds 90 --init-from ppo_yamauchi_v2 --hours 6 --run ppo_yamauchi_2lives_v1
```

**Unattended runs: use the supervisor loop.** It restarts training (resuming from the checkpoint) if
anything crashes, until the time is up or `STOP` exists:

```bash
RUN=ppo_yamauchi_2lives_v1; end=$((SECONDS + 6*3600)); n=0
while [ $SECONDS -lt $end ] && [ ! -f runs/$RUN/STOP ]; do
  n=$((n+1)); left=$(( (end - SECONDS) / 60 )); echo "[supervisor] launch #$n, ${left} min left"
  python -u scripts/train_ppo.py --target yamauchi --max-seconds 90 --init-from ppo_yamauchi_v2 \
      --hours $(python -c "print(round($left/60, 3))") --run $RUN
  sleep 10
done
```

### 4.3 Evaluation (frozen policy, no learning)

```bash
python -u scripts/evaluate.py --run ppo_yamauchi_2lives_v1 --target yamauchi --episodes 30 --max-seconds 90
```

This writes `runs/<run>/eval/eval.json` (summary plus every episode) and GIFs of the first 3 wins, and posts to
Discord. Default is the **deterministic** policy. Add `--stochastic` to sample actions. A watchdog prints a
stack trace every 5 minutes if an episode stalls.

### 4.4 Real boss fight plus video (permanent kill!)

```bash
python -u scripts/defeat_boss.py --run ppo_yamauchi_2lives_v1 --target yamauchi --out recordings/yamauchi_defeat
```

- No emulated lives or memory refills: a real fight. Up to 5 attempts, 240 s each.
- The trained policy fights. **One scripted rule** is added: while the boss's posture is broken, press
  attack (= deathblow). Training never let the agent take a deathblow, because the env refilled the boss first.
- It records the whole thing via `scripts/capture_video.py`, a separate process at 1080p30, and writes:
  `<out>.mp4` (raw), `<out>.times.npy` (frame timestamps), `<out>.pkl` (per-step game state and events).
- Sekiro **autosaves** after the kill. Back up the save afterward.

### 4.5 Media for the README or Discord

```bash
# compressed 720p MP4 (about 4 MB for 26 s), cutting a time window out of the raw recording
ffmpeg -ss 4.5 -t 26 -i recordings/yamauchi_defeat.mp4 -vf scale=1280:-2 -c:v libx264 -preset slow -crf 30 \
       -pix_fmt yuv420p -movflags +faststart docs/media/yamauchi_defeat.mp4
# GIF (keep under ~9 MB): 10 fps, 480 px, denoise, 96 colors, no dithering
ffmpeg -ss 8.5 -t 14 -i recordings/yamauchi_defeat.mp4 -vf "fps=10,scale=480:-1:flags=lanczos,hqdn3d=3:3:8:8,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" -loop 0 docs/media/yamauchi_defeat.gif
# HUD-overlay GIF from a record_demo.py recording (scripted soldier bot plus memory readout)
python scripts/record_demo.py recordings/demo1 90
python scripts/make_demo_gif.py recordings/demo1 28.0 39.6 docs/media/demo.gif 560
```

Snow particles change every frame, so GIFs compress badly. The denoise filter (`hqdn3d`) and `dither=none` are what keep them small.

---

## 5. Trained models and outputs

All under `runs/` (**git-ignored, local only**; back this folder up yourself).

| Run | Opponent | Episodes / steps | Use |
|---|---|---|---|
| `ppo_soldiers_v1` | soldiers | 679 / 36k | stage 1 |
| `ppo_yamauchi_v1` | Yamauchi, 1 life (start behind a wall) | 82 / 15k | superseded |
| `ppo_yamauchi_v2` | Yamauchi, 1 life (fixed start) | 264 / 26k | stage 2 |
| **`ppo_yamauchi_2lives_v1`** | **Yamauchi, both lives** | **751 / 179k** | **final model** |

Each run folder contains `latest.zip`, `checkpoints/step_*.zip`, `episodes.csv`, `progress.png`, `wins/*.gif`, and
`eval/` (if evaluated). Load a model with:

```python
from stable_baselines3 import PPO
model = PPO.load("runs/ppo_yamauchi_2lives_v1/latest.zip", device="cpu")
```

---

## 6. The environment in detail

`sekirogym/envs/soldier_env.py` (`SoldierEnv`, Gymnasium API).

### Episode

1. **Reset** (about 2–20 s):
   - restore HP and posture on both sides
   - for Yamauchi: teleport him to his spawn, clear other enemies within 30 units, and teleport the player to the validated start
   - turn the player to face the target, lock on, and verify the lock is the right enemy
2. **Step** at a fixed **10 Hz**: apply an action, wait for the tick, read state, compute the reward.
3. **End** when one of these happens:

| Result | Condition | Reward |
|---|---|---|
| `win` | target posture 0, or HP down 60% (**on the last life**) | +5 |
| life taken (Yamauchi, life 1) | same condition on life 1. The env refills the boss and the episode continues | +3 |
| `loss` | player HP ≤ 30% of max (ends before a real death) | −5 |
| `died` | player actually died | −5 |
| `timeout` / `left_zone` / `lost_target` | time limit, fell or wandered off, target vanished | 0 (truncation) |

### Per-step reward

```
r = 2·(posture damage dealt / max) + 2·(HP damage dealt / max)
  − 2·(HP lost / max) − 0.5·(posture damage taken / max) − 0.002
```

Only **decreases** count. Posture regenerates on its own, so rewarding increases would pay the agent for waiting.

### Observation (48 floats in [−1, 1])

| Slice | Content |
|---|---|
| 4 | player HP, player posture, target HP, target posture (fractions of max; posture = *remaining*) |
| 3 | distance to target, height difference, target is attacking (3000-series action ID) |
| 2 | time since the target's action ID changed (capped at 2 s), **boss life index** (0 = life 1, 1 = life 2) |
| 25 | one-hot of the target's action ID over 23 known IDs, plus "other" and "other attack" |
| 3 | nearest other enemy: distance, attacking flag, time since its action changed |
| 10 | one-hot of the last action |
| 1 | lock-on is on the target |

### Actions (10, discrete)

`idle, attack, deflect (60 ms guard tap), guard (hold), dodge, forward, back, left, right, jump`.
Lock-on is kept by the env, not the agent.

---

## 7. PPO configuration

Stable-Baselines3 `PPO("MlpPolicy")` on CPU:

| Parameter | Value |
|---|---|
| network | MLP 128×128 (separate policy/value heads, SB3 default) |
| n_steps / batch_size / n_epochs | 1024 / 128 / 10 |
| gamma / gae_lambda | 0.98 / 0.95 |
| learning rate | 3e-4 |
| entropy coefficient | 0.01 |

During each PPO update the game keeps running, so the env **holds guard** (`pause()` in a rollout-end callback)
until stepping resumes.

---

## 8. What we tried, and what made it work

Grouped by area. Each entry is **problem → what we tried → what worked**.

### 8.1 Reading the game (memory)

- **Finding HP/posture.** A community cheat table gave the offsets (HP `+0x130`, posture `+0x148`), but it
  found the player through a code hook, which Python can't easily use. Raw addresses also **break on every
  death** (the player object is freed and reallocated).
  - Tried: a shallow 2-level pointer search. It found 5 chains, and **all failed** after a death (coincidences).
  - Worked: a **structural search** following how FromSoftware games organize characters:
    `[sekiro.exe+0x3D7A1E0] (WorldChrMan) → +0x88 (player) → +0x1FF8 (module bag) → +0x18 (stats)`.
    It was verified across deaths, area reloads, and full game restarts.
- **Posture counts down in memory** (120 = safe, 0 = broken), the opposite of the on-screen bar. This was
  found from 20 Hz logs and set the reward's sign.
- **Boss state.** Enemies use the same stats layout, so the job was to find *which* enemy is the boss.
  - First attempt: the lock-on handle at `WorldChrMan+0xC978`. It worked for one session, then **broke after a
    death**: WorldChrMan was reallocated with a different layout.
  - Worked: the **static lock-on manager** `[[sekiro.exe+0x3D78058]+0x28]` (vtable-checked), resolving the
    handle to the character by scanning the character set at `[WorldChrMan+0x31B0]`.
- **"Which attack is coming."** The player's own animation ID was never found in a stable form, after
  4 approaches: diffing 1,000+ regions, high-rate sampling, held-state snapshots, and value scans for
  known animation IDs. Each one only found event slots that flicker. The agent knows its own actions anyway,
  so we stopped. For **enemies**, a scripted bot fought soldiers for 5 minutes while all enemy fields were
  recorded, and correlating with hits found `[[module bag+0x80]+0xC8]`: **3000-series = attacks**.
  It preceded 46 of 50 hits by a median **729 ms**.

### 8.2 Controlling the game (input)

- **Virtual pad ignored:** the physical controller held XInput slot 0. **Unplug it.**
- **The first input after connecting is dropped.** Every script sends a throwaway jump first.
- **True input latency** is 12–19 ms (~1 frame), measured from the game's input-request bitmask
  (`[module bag+0x80]+0x10`). The 215 ms "press to lift-off" number includes the jump wind-up animation.
- **Focus:** a minimized or background game ignores input. Windows blocks scripts from taking focus. Fix:
  keep the game in front and leave the PC alone.
- **Game Bar pop-up** stole focus on every pad connect. Fixed with the registry entries in §2.

### 8.3 Building the environment

- **Resets:** writing HP, posture, and position (teleport) makes resets instant. A teleport right after a
  respawn needs 1–3 retries before it sticks.
- **Soldiers were too easy:** a random agent won 3 of 3 (posture 35 breaks fast). That made them a good
  stage 1 for learning the basics, but not proof of learning, so we moved on to tougher enemies and Yamauchi.
- **Lock-on picked the wrong enemy:** flicking the right stick switches targets, but it wasn't reliable near
  Yamauchi. The **heavy soldier** next to his arena kept stealing the lock. Worked: **arena isolation**, which
  sets HP to 0 for other enemies within 30 units at reset (they return on area reload), like SoulsGym's boss arenas.
- **Lock-on found nothing at all:** pressing lock-on with no target in view **snaps the camera behind the
  player**, undoing every camera sweep. Worked: **turn the player to face the boss** before locking. Movement
  is camera-relative, so the env measures which world direction "stick forward/right" moves the player
  (from position deltas), then steps toward the boss.
  - Bug 1: 0.2 s probes were too short (no movement registered), so they were made 0.45 s.
  - Bug 2: "forward" was often **blocked by a wall**. Worked: probe right, back, left, and forward, and combine
    whichever moved, using the calibrated mapping `right = (f.z, −f.x)`.
- **A wall between the player and Yamauchi:** the first start position (where the human first locked on)
  had a wall in between, so duels stalled and inputs did nothing. Worked: `scripts/find_arena_start.py`
  tests a ring of points around the boss for solid ground, a reachable path, and lock-on. New start:
  3.5 units north of his spawn, on his platform. An earlier *computed* start fell **out of the map**.
- **Reset after a real death** raced the area reload: no enemies were found, so the env "forced a respawn"
  (killing the player) in a loop. Worked: wait up to 15 s for enemies to load first, and force an area
  reload only after 4 failed lock-on attempts.

### 8.4 Two lives (the full fight)

- **Problem:** a real final deathblow kills a mini-boss **permanently in the save**, so training can't use
  real kills.
- **Worked:** **emulate the second life.** Breaking life 1 gives +3 and refills the boss via memory write.
  Breaking life 2 is the win. The life index uses a previously always-zero observation slot, so the stage-2
  policy could still be **warm-started** (same input size).
- **Bug: fake wins.** Life 2 "broke" **0.3 s** after life 1. The game holds a posture-broken enemy at 0
  until the stagger ends and **overwrote the refill**. Worked: a **4 s grace period** that re-applies full
  HP/posture and ignores breaks (about his real recovery time). The fake-win data was deleted and training restarted.
- A flag reports any **real deathblow** that lands before the refill. None did in 751 training episodes.

### 8.5 Keeping hours-long training alive

| Problem | Fix |
|---|---|
| Crash: TensorBoard not installed | removed TB logging (CSV + Discord instead) |
| **dxcam crashed natively** when focusing the game changed the display mode, killing training before episode 1 | screen capture runs in a **separate process** that is restarted if it dies |
| Python output buffered when piped (empty logs) | `python -u` everywhere |
| Any crash during an overnight run | **supervisor loop** that resumes from `latest.zip` (§4.2) |
| PPO updates freeze the agent while the game keeps going | `pause()` holds guard during updates |
| Evaluation **hung** after episode 1 (cause not found) | killed and reran; added a `faulthandler` stall watchdog |

### 8.6 Learning strategy

- **Curriculum by warm start:** soldiers → Yamauchi first life → Yamauchi both lives. Each stage started from the
  previous policy, so the agent kept its attack/guard rhythm instead of relearning from scratch.
- **Memory features instead of pixels:** the enemy action ID plus "time since it changed" give the agent
  *which* attack and *when*. That's what makes deflect timing learnable with a small MLP.
- **Reward shaping on damage deltas** (not absolute values) so posture regeneration and refills never pay.
- **Episode lengths** grew with the task: 40 s (soldiers) → 60 s (one life) → 90 s (two lives).

### 8.7 The real kill

- The trained policy never practiced a deathblow, so `defeat_boss.py` adds one rule: **posture broken →
  step in if more than 1.8 units away → press attack**. Everything else is the frozen policy.
- Result: first attempt, **15.7 s**. Posture 180 → 0 → deathblow (HP 1) → second life rises (full HP/posture)
  → posture → 0 → deathblow (HP 0). The first press connected (deathblow animation at +0.6 s, HP 1 at
  +1.0 s). A second press 2.5 s later was redundant, sent while his posture still read 0 during recovery.

---

## 9. Results at each stage

| Stage | Run | Result |
|---|---|---|
| Random agent vs. soldiers | – | 3 / 3 wins (soldiers too easy to show learning) |
| Random agent vs. Yamauchi | – | 0 / 8 first-life breaks |
| 1. Soldiers | `ppo_soldiers_v1` | win rate 54% (ep 100) → **96%** best window, time to win 4.1 → 3.0 s |
| 2a. Yamauchi, 1 life (wall start) | `ppo_yamauchi_v1` | ~38%, many stalled duels (wall), lock-on failures |
| 2b. Yamauchi, 1 life (fixed start) | `ppo_yamauchi_v2` | **26% → 42%**, best **54%**; time to win 11.0 → 8.7 s |
| 3. Yamauchi, both lives | `ppo_yamauchi_2lives_v1` | **12% → 96%** full wins (rolling 50); lives taken 0.5 → 1.94 |
| Evaluation | frozen stage 3 | **30 / 30** full wins, median 22 s, 0 losses |
| Real fight | `defeat_boss.py` | **killed**, first attempt, 15.7 s |

Training curves: [docs/media/two_life_training.png](docs/media/two_life_training.png),
[docs/media/training_results.png](docs/media/training_results.png).

---

## 10. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Character doesn't react at all | physical pad in slot 0; game not in front; Game Bar pop-up | unplug the pad; click the game; apply the §2 registry fix |
| First action of a script ignored | first input after connecting is dropped | send a throwaway input (scripts already do) |
| `reset failed: lock-on got None` | game not focused; player facing a wall; wrong start | check focus; run `find_arena_start.py` |
| `reset failed: lock-on got 0x1000c019` | another enemy steals lock-on | arena isolation (`"isolate"` in the preset) |
| `reset failed: no candidates` | enemies still loading after a death, or the boss is dead | wait; for Yamauchi, restore the pre-defeat save |
| Wins appear within a second of a life being taken | grace period missing | keep the 4 s grace logic in `SoldierEnv.step` |
| HP reads garbage like `-1516326856` | object freed during load | normal; readers return `None` until valid |
| Training dies with an access violation | dxcam crash in the main process | capture must run in its own process (already does) |
| Log file stays empty | Python output buffering | use `python -u` |
| Evaluation stalls | unknown hang (seen once) | the watchdog prints the location; kill and rerun |

---

## 11. Known limitations and next steps

**Limitations:**
- single training seed per stage, one fixed start position
- the second life is emulated during training (the real kill used one scripted deathblow rule)
- Windows only, *Sekiro* v1.06 only, real time only
- the game must stay focused
- the player's own animation ID was not found; the agent relies on its last action instead

**Next:**
1. Restore the pre-defeat save; retrain with **3–5 seeds** and **randomized start positions**, and report mean ± CI.
2. A **deflect-aware reward**: reward successful deflects directly (posture damage dealt while guarding).
3. A **second boss** (Lady Butterfly or Genichiro): new presets, arena start search, multi-life handling.
4. Learn the deathblow press instead of scripting it (a "deathblow" phase in the env).
5. Human demonstrations plus behavior cloning to bootstrap new bosses faster.
