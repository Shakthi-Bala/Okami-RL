"""Gymnasium environment: duel one locked-on enemy in front of Leader Yamauchi (Ashina Outskirts).

One episode = one duel against a locked-on soldier, started next to it at full HP/posture on both
sides. Resets use memory writes (HP/posture restore + teleport), so no deaths or loading screens.

    win   : target posture broken (0) or target HP drops by WIN_HP_FRACTION
    loss  : player HP falls to LOSS_HP_FRACTION of max (episode ends before a real death)
    trunc : time limit, lost target, or player leaves the zone
"""
from __future__ import annotations

import ctypes
import random
import time
from dataclasses import dataclass, replace

import gymnasium as gym
import numpy as np

from sekirogym.game import CharacterState, SekiroMemory
from sekirogym.input import Gamepad

ACTIONS = ("idle", "attack", "deflect", "guard", "dodge", "forward", "back", "left", "right", "jump")
# Boss action ID that flickers for ~15 ms inside attacks without ending them.
FLICKER_ACTION_ID = 9999
STICK = {"forward": (0.0, 1.0), "back": (0.0, -1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}

# Enemy action IDs seen in soldier fights (docs/memory_map.md). Others map to "other" / "other attack".
ACTION_VOCAB = (3000, 3001, 3010, 3012, 3100, 8010, 8300, 8400, 8500, 8501, 8700, 8701,
                405001, 405002, 405003, 405010, 40000, 710, 12000, 12100, 14500, 0, -1)

# Opening Genichiro attack IDs (input size stays at 23).
GENICHIRO_ACTION_VOCAB = (3022,3003,3037,3025,3045,3007,3005,3006,3030,3062,3016,3020,
                         3092,3071,3068,3000,3050,3076,3004,3065,3002,3055,3028)

ANCHOR = (-197.6, -46.0, 275.5)   # known ground point; the player starts on this side of the target
Y_FLOOR = -53.0
# opponent presets: allowed max HP, zone centre (x, y, z), leash radius
TARGETS = {
    "soldier": {"hp_max": (195,), "zone": ANCHOR, "leash": 25.0},
    "heavy": {"hp_max": (313,), "zone": ANCHOR, "leash": 25.0},
    "soldiers": {"hp_max": (195, 313), "zone": ANCHOR, "leash": 25.0},
    # start: on Yamauchi's platform, 3.5 units north of his spawn (see scripts/find_arena_start.py).
    "yamauchi": {"hp_max": (1113,), "zone": (-198.9, -40.0, 243.2), "leash": 40.0, "start": (-198.9, -39.7, 239.7),
                 "home": (-198.9, -40.0, 243.2), "isolate": 30.0, "lives": 2},
    # Opening (tutorial) Genichiro; TutorialGenichiroEnv handles its resets.
    "genichiro_tutorial": {"hp_max": (1598,), "zone": (-394.22, -43.85, 188.36), "leash": 45.0,
                            "start": (-372.168, -46.284, 184.530),
                            "home": (-394.217, -43.847, 188.356), "lives": 1},
}


def _dist(a, b) -> float:
    return ((a.x - b.x) ** 2 + (a.z - b.z) ** 2) ** 0.5


@dataclass
class _Track:
    """Remembers when a character's action ID last changed."""
    action_id: int = -2
    since: float = 0.0

    def update(self, action_id: int, now: float) -> float:
        if action_id != self.action_id:
            self.action_id, self.since = action_id, now
        return now - self.since


class SoldierEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, target: str = "soldiers", hz: float = 10.0, max_seconds: float = 40.0,
                 win_hp_fraction: float = 0.6, loss_hp_fraction: float = 0.3, on_episode_end=None,
                 seed: int | None = None):
        super().__init__()
        if target == "genichiro_tutorial" and type(self) is SoldierEnv:
            raise ValueError("Tutorial Genichiro requires TutorialGenichiroEnv; generic death resets advance the story")
        cfg = TARGETS[target]
        self.target_name = target
        self.action_vocab=GENICHIRO_ACTION_VOCAB if target=='genichiro_tutorial' else ACTION_VOCAB
        self.allowed_hp_max, self.zone, self.leash = cfg["hp_max"], _P(*cfg["zone"]), cfg["leash"]
        self.start, self.home, self.isolate = cfg.get("start"), cfg.get("home"), cfg.get("isolate")
        # Multi-life bosses: a real final deathblow kills a mini-boss permanently (save file), so lives are
        # emulated: breaking life k (k < lives) gives LIFE_BONUS and refills the boss via memory write.
        self.lives = cfg.get("lives", 1)
        self.dt = 1.0 / hz
        self.max_steps = int(max_seconds * hz)
        self.win_hp_fraction = win_hp_fraction
        self.loss_hp_fraction = loss_hp_fraction
        self.on_episode_end = on_episode_end
        self.rng = random.Random(seed)

        self.game = SekiroMemory(writable=True)
        self.pad = Gamepad()
        self._user32 = ctypes.WinDLL("user32")
        self._user32.FindWindowW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p]
        self._user32.FindWindowW.restype=ctypes.c_void_p
        self._user32.GetForegroundWindow.argtypes=[]
        self._user32.GetForegroundWindow.restype=ctypes.c_void_p
        self._user32.SetForegroundWindow.argtypes=[ctypes.c_void_p]
        self._user32.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]

        n_vocab = len(ACTION_VOCAB) + 2
        self.obs_dim = 4 + 3 + 2 + n_vocab + 3 + len(ACTIONS) + 1
        self.observation_space = gym.spaces.Box(-1.0, 1.0, (self.obs_dim,), np.float32)
        self.action_space = gym.spaces.Discrete(len(ACTIONS))

        self.target_handle: int | None = None
        self.target_ins: int | None = None
        self.episode = 0
        self._chr_cache: list[int] = []
        self._chr_scan_t = -1e9

    def _focus(self) -> bool:
        hwnd = self._user32.FindWindowW(None, "Sekiro")
        if hwnd and self._user32.GetForegroundWindow() != hwnd:
            self._user32.ShowWindow(hwnd, 9)
            self._user32.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            if self._user32.GetForegroundWindow() != hwnd:
                # Windows only allows SetForegroundWindow after recent input; a synthetic Alt tap counts.
                self._user32.keybd_event(0x12, 0, 0, 0)       # VK_MENU down
                self._user32.keybd_event(0x12, 0, 0x0002, 0)  # VK_MENU up
                self._user32.SetForegroundWindow(hwnd)
                time.sleep(0.5)
        return bool(hwnd and self._user32.GetForegroundWindow()==hwnd)

    def _wait_in_game(self, timeout: float = 120.0) -> CharacterState:
        t0 = time.time()
        while time.time() - t0 < timeout:
            if not self.game.mem.is_alive():
                raise RuntimeError("sekiro.exe exited")
            me = self.game.read_player()
            if me is not None and not me.dead:
                return me
            time.sleep(0.25)
        raise RuntimeError("player not in game")

    def _soldiers(self) -> list[tuple[int, CharacterState]]:
        out = []
        for c in self.game.enemies():
            s = self.game._read_chr(c)
            if s and s.hp > 0 and s.hp_max in self.allowed_hp_max and _dist(s, self.zone) < self.leash:
                out.append((c, s))
        return out

    def _nearby_others(self, me: CharacterState) -> list[CharacterState]:
        now = time.perf_counter()
        if now - self._chr_scan_t > 1.0:
            self._chr_cache = [c for c in self.game.enemies() if c != self.target_ins]
            self._chr_scan_t = now
        out = []
        for c in self._chr_cache:
            s = self.game._read_chr(c)
            if s and s.hp > 0 and _dist(s, me) < 8.0:
                out.append(s)
        return out

    def _teleport_near(self, s: CharacterState) -> bool:
        if self.start is not None:
            x, y, z = self.start
        else:
            dx, dz = ANCHOR[0] - s.x, ANCHOR[2] - s.z
            n = max((dx * dx + dz * dz) ** 0.5, 1e-6)
            x, y, z = s.x + 2.5 * dx / n, s.y + 0.3, s.z + 2.5 * dz / n
        for _ in range(6):  # right after a respawn the first writes may not stick
            self.game.set_player_position(x, y, z)
            time.sleep(0.25)
            me = self.game.read_player()
            if me and abs(me.x - x) < 1.5 and abs(me.z - z) < 1.5:
                return True
        return False

    def _lock_on(self) -> int | None:
        for attempt in range(12):
            self.pad.press("lock_on"); time.sleep(0.12); self.pad.release("lock_on"); time.sleep(0.35)
            h = self.game.target_handle()
            if h is not None:
                return h
            self.pad.look(1.0, 0.0); time.sleep(0.2); self.pad.look(0.0, 0.0); time.sleep(0.1)
        return None

    def _face(self, tx: float, tz: float, step_s: float = 0.45) -> bool:
        """Turn the player toward (tx, tz).

        Movement is camera-relative, and lock-on with no target snaps the camera behind the player, so the
        camera's world forward vector f is measured from short probe moves. Any probe can be blocked by a wall,
        so several directions are tried and combined. Calibrated in game: right = (f.z, -f.x)."""
        to_forward = {  # probe stick -> function mapping its world displacement v to an estimate of f
            (1.0, 0.0): lambda v: np.array([-v[1], v[0]]),    # right r = (f.z, -f.x)  =>  f = (-r.z, r.x)
            (0.0, -1.0): lambda v: -v,                       # back = -f
            (-1.0, 0.0): lambda v: np.array([v[1], -v[0]]),  # left = -r
            (0.0, 1.0): lambda v: v,                         # forward
        }
        ests = []
        for stick, fn in to_forward.items():
            a = self.game.read_player()
            self.pad.move(*stick); time.sleep(0.45); self.pad.move(0.0, 0.0); time.sleep(0.3)
            b = self.game.read_player()
            if a is None or b is None:  # loading / game closing
                return False
            v = np.array([b.x - a.x, b.z - a.z])
            if np.linalg.norm(v) > 0.15:
                ests.append(fn(v) / np.linalg.norm(v))
            if len(ests) >= 2:
                break
        if not ests:
            return False
        f = np.mean(ests, axis=0); f /= max(np.linalg.norm(f), 1e-6)
        r = np.array([f[1], -f[0]])
        me = self.game.read_player()
        if me is None:
            return False
        d = np.array([tx - me.x, tz - me.z]); d /= max(np.linalg.norm(d), 1e-6)
        stick = np.array([d @ r, d @ f]); stick /= max(np.linalg.norm(stick), 1e-6)
        self.pad.move(float(stick[0]), float(stick[1])); time.sleep(step_s); self.pad.move(0.0, 0.0); time.sleep(0.3)
        return True

    def _check_target(self, handle: int | None):
        """(state, ChrIns) if the locked character is a valid opponent for this env, else (None, None)."""
        ins = self.game.find_chr(handle) if handle is not None else None
        t = self.game._read_chr(ins) if ins else None
        if t is None or t.hp_max not in self.allowed_hp_max or t.dead:
            return None, None
        return t, ins

    def _force_respawn(self) -> None:
        """All soldiers dead: kill the player so the area (and soldiers) reload at the idol."""
        self.pad.release_all()
        self.game.set_hp_posture(self.game.player_ins(), hp=0)
        time.sleep(3.0)
        t0 = time.time()
        while self.game.read_player() is not None and time.time() - t0 < 20:  # wait for the loading screen
            time.sleep(0.25)
        self._wait_in_game()
        time.sleep(1.5)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.pad.release_all()
        self._focus()
        reasons = []
        for attempt in range(8):
            me = self._wait_in_game()
            cands = self._soldiers()
            t_wait = time.time()
            while not cands and time.time() - t_wait < 15.0:  # after a respawn, enemies load a few seconds later
                time.sleep(1.0)
                cands = self._soldiers()
            if not cands:
                reasons.append("no candidates after 15 s -> respawn")
                self._force_respawn()
                continue
            ins, s = self.rng.choice(cands)
            if self.home is not None:  # bosses: put them back at their spawn so lock-on and spacing are repeatable
                self.game.set_position(ins, *self.home)
                if self.game.target_handle() is not None:
                    self.pad.tap("lock_on"); time.sleep(0.2)
            self.game.set_hp_posture(ins, s.hp_max, s.posture_max)
            self.game.set_hp_posture(self.game.player_ins(), me.hp_max, me.posture_max)
            if not self._teleport_near(s):
                reasons.append("teleport did not stick")
                continue
            time.sleep(0.3)
            if self.isolate:  # boss duel: remove other enemies near the arena so lock-on can only pick the boss
                for c in self.game.enemies():
                    o = self.game._read_chr(c)
                    if o and c != ins and o.hp > 0 and _dist(o, s) < self.isolate:
                        self.game.set_hp_posture(c, hp=0)
                time.sleep(0.3)
            if self.start is not None:  # fixed start: face the target so lock-on (camera snaps behind player) picks it
                if self.game.target_handle() is not None:
                    self.pad.tap("lock_on"); time.sleep(0.3)
                for _ in range(3):  # the first inputs after a reload can be dropped
                    if self._face(s.x, s.z):
                        break
            handle = self._lock_on()
            t, ins2 = self._check_target(handle)
            for flick in (1.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0):  # wrong enemy: flick the right stick to switch
                if t is not None or handle is None:
                    break
                self.pad.look(flick, 0.0); time.sleep(0.12); self.pad.look(0.0, 0.0); time.sleep(0.35)
                handle = self.game.target_handle()
                t, ins2 = self._check_target(handle)
            if t is None:
                reasons.append(f"lock-on got {handle and hex(handle)}")
                if handle is not None:
                    self.pad.tap("lock_on"); time.sleep(0.3)  # still the wrong enemy: drop the lock
                if attempt == 3:  # stuck: reload the area so every enemy is back at its spawn, then retry
                    reasons.append("forced area reload")
                    self._force_respawn()
                continue
            self.game.set_hp_posture(ins2, t.hp_max, t.posture_max)
            self.target_handle, self.target_ins = handle, ins2
            break
        else:
            raise RuntimeError(f"reset failed: could not start a duel ({'; '.join(reasons)})")

        self.episode += 1
        self.life = 1
        self.grace_until = 0.0
        self.steps = 0
        self.last_action = 0
        self.t_track, self.o_track = _Track(), _Track()
        self.ep_return = 0.0
        self.ep_start = time.time()
        time.sleep(0.2)
        self.prev = self._read()
        self.t_next = time.perf_counter() + self.dt
        return self._obs(self.prev), {"target": self.target_handle}

    def _read(self):
        me = self.game.read_player()
        tg = self.game._read_chr(self.target_ins) if self.target_ins else None
        if tg is not None and tg.handle != self.target_handle:
            tg = None
        tg = self._hold_through_flicker(tg)
        self._last_target_action = tg.action_id % 100_000_000 if tg is not None and tg.action_id >= 0 else None
        locked = self.game.target_handle() == self.target_handle
        others = self._nearby_others(me) if me else []
        return me, tg, locked, others

    # If True, deflect presses guard and keeps holding it (the deflect registers on the press), so a
    # mistimed deflect still blocks. False keeps the original 60 ms tap. Saved on models as sekiro_deflect_hold.
    deflect_hold = False
    # If True, dodge holds the stick sideways first: a side-step instead of a backstep while locked on.
    # A lunging perilous thrust catches a backstep. Saved on models as sekiro_side_dodge.
    side_dodge = False
    # Boss attacks that a dodge answers with a backstep even when side_dodge is on (attack lab, Dec 20).
    # Saved on models as sekiro_backstep_attacks.
    backstep_attacks = ()

    def _hold_through_flicker(self, tg):
        """Report the previous action ID while the boss's reads 9999.

        Genichiro's action ID reads 9999 for ~15 ms inside many attacks (in 28 of 41 probed
        3025s, at 0.41-0.43 s). A 10 Hz read landing on it split the attack and reset the
        action timer right before the hit.
        """
        if tg is None:
            return None
        if tg.action_id % 100_000_000 == FLICKER_ACTION_ID:
            held = getattr(self, '_held_action_id', None)
            return replace(tg, action_id=held) if held is not None else tg
        self._held_action_id = tg.action_id
        return tg

    def _apply(self, a: int) -> None:
        if getattr(self, 'reflex_active', False):  # a reflex owns the controller (sekirogym/reflexes.py)
            return
        name = ACTIONS[a]
        pad = self.pad
        holding = name == "guard" or (name == "deflect" and self.deflect_hold)
        if not holding:
            pad.release("guard")
        if name in STICK:
            pad.move(*STICK[name])
        else:
            pad.move(0.0, 0.0)
        if name == "attack":
            pad.tap("attack")
        elif name == "deflect":
            if not self.deflect_hold:
                pad.tap("guard", 0.06)
            elif ACTIONS[getattr(self, "last_action", 0)] != "deflect":
                # New deflect: re-press guard, then hold. Repeated deflects keep holding.
                pad.release("guard")
                time.sleep(0.02)
                pad.press("guard")
        elif name == "guard":
            pad.press("guard")
        elif name == "dodge":
            if self.side_dodge and getattr(self, '_last_target_action', None) not in self.backstep_attacks:
                pad.move(1.0, 0.0)
                time.sleep(0.02)
            pad.tap("dodge")
        elif name == "jump":
            pad.tap("jump")

    def step(self, action):
        a = int(action)
        self._apply(a)
        self.last_action = a
        while (rem := self.t_next - time.perf_counter()) > 0:  # fixed-rate loop
            time.sleep(min(rem, 0.002))
        late = time.perf_counter() - self.t_next
        self.t_next = (time.perf_counter() if late > self.dt else self.t_next) + self.dt
        self.steps += 1

        cur = self._read()
        me, tg, locked, _ = cur
        pme, ptg = self.prev[0], self.prev[1]
        info = {"target": self.target_handle, "late_s": late}

        if me is None or me.dead:
            reward, term, trunc, info["result"] = -5.0, True, False, "died"
        elif tg is None:
            reward, term, trunc, info["result"] = 0.0, False, True, "lost_target"
        else:
            if not locked and self.steps % 10 == 0:
                self.pad.tap("lock_on")  # re-acquire lock (env housekeeping, not an action)
            dealt_post = max(0, ptg.posture - tg.posture) / tg.posture_max
            dealt_hp = max(0, ptg.hp - tg.hp) / tg.hp_max
            took_hp = max(0, pme.hp - me.hp) / me.hp_max
            took_post = max(0, pme.posture - me.posture) / me.posture_max
            reward = 2.0 * dealt_post + 2.0 * dealt_hp - 2.0 * took_hp - 0.5 * took_post - 0.002
            info.update(dealt_post=dealt_post, dealt_hp=dealt_hp, took_hp=took_hp, took_post=took_post)
            term = trunc = False
            broken = tg.posture <= 0 or tg.hp <= 0 or tg.hp <= tg.hp_max * (1 - self.win_hp_fraction)
            if time.time() < self.grace_until:
                # Life transition: the game holds a posture-broken enemy at 0 until its stagger ends and can
                # overwrite the refill, so keep re-applying full HP/posture and don't count breaks yet.
                if tg.posture < 0.9 * tg.posture_max or tg.hp < 0.9 * tg.hp_max:
                    self.game.set_hp_posture(self.target_ins, tg.hp_max, tg.posture_max)
                broken = False
            if broken and self.life < self.lives:
                reward += 3.0
                info["life_taken"] = self.life
                if tg.hp <= 1:
                    info["real_deathblow"] = True  # the agent landed an actual deathblow before the refill
                print(f"[env] episode {self.episode}: life {self.life} taken at {self.steps / (1 / self.dt):.1f}s"
                      + (" (REAL deathblow landed)" if info.get("real_deathblow") else ""), flush=True)
                self.life += 1
                self.game.set_hp_posture(self.target_ins, tg.hp_max, tg.posture_max)  # next life: full HP/posture
                self.grace_until = time.time() + 4.0  # ~ the real second-life recovery time
            elif broken:
                reward += 5.0; term = True; info["result"] = "win"
            elif me.hp <= me.hp_max * self.loss_hp_fraction:
                reward -= 5.0; term = True; info["result"] = "loss"
            elif self.steps >= self.max_steps:
                trunc = True; info["result"] = "timeout"
            elif me.y < Y_FLOOR or _dist(me, self.zone) > self.leash:
                trunc = True; info["result"] = "left_zone"

        self.ep_return += reward
        if term or trunc:
            self.pad.release_all()
            self.pad.press("guard")  # stay safe while the learner updates / resets
            info.update(episode=self.episode, ep_return=self.ep_return, ep_steps=self.steps,
                        ep_seconds=time.time() - self.ep_start, lives_taken=self.life - 1 + (info.get("result") == "win"))
            if self.on_episode_end:
                self.on_episode_end(info)
        if me is not None:
            self.prev = cur
        return self._obs(cur), float(reward), term, trunc, info

    def _obs(self, cur, *, now=None) -> np.ndarray:
        me, tg, locked, others = cur
        now = time.perf_counter() if now is None else now
        v = []
        if me and tg:
            v += [me.hp / me.hp_max, me.posture / me.posture_max, tg.hp / tg.hp_max, tg.posture / tg.posture_max]
            v += [min(_dist(me, tg), 10.0) / 10.0, float(np.clip((tg.y - me.y) / 5.0, -1, 1)), float(tg.attacking)]
            life = 1 if getattr(self, 'mask_life', False) else self.life   # mask_life: policy always sees life 1
            v += [min(self.t_track.update(tg.action_id, now), 2.0) / 2.0, (life - 1) / max(1, self.lives - 1)]
            vocab=self.action_vocab
            onehot = [0.0] * (len(vocab) + 2)
            aid = tg.action_id % 100_000_000 if tg.action_id >= 0 else tg.action_id
            if aid in vocab:
                onehot[vocab.index(aid)] = 1.0
            else:
                onehot[-1 if tg.attacking else -2] = 1.0
            v += onehot
        else:
            v += [0.0] * (9 + len(ACTION_VOCAB) + 2)
        if me and others:
            o = min(others, key=lambda s: _dist(s, me))
            v += [min(_dist(o, me), 8.0) / 8.0, float(o.attacking), min(self.o_track.update(o.action_id, now), 2.0) / 2.0]
        else:
            v += [1.0, 0.0, 1.0]
        last = [0.0] * len(ACTIONS)
        last[self.last_action] = 1.0
        v += last + [float(locked)]
        if getattr(self,'grab_feature',False):
            v.append(float(bool(tg and tg.hp_max==1598 and tg.action_id%100_000_000==4100)))
        observation = np.asarray(v, dtype=np.float32)
        history = getattr(self, 'observation_history', None)
        return history.append(observation) if history else observation

    def pause(self) -> None:
        """Hold guard while the learner is busy (game keeps running)."""
        self.pad.release_all()
        self.pad.press("guard")

    def close(self) -> None:
        self.pad.release_all()
        self.pad.close()
        self.game.close()


class _P:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z
