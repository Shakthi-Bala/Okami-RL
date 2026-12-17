"""Autonomous data-collection bot for the soldier group in front of Leader Yamauchi (Ashina Outskirts).

Teleports next to living soldiers, locks on, guards and attacks, teleports back after death or if it
leaves the zone, and records player/target/nearby-enemy state (incl. action queues) at ~20 Hz.
Physical controller must be unplugged (see docs/input.md). Run from the repo root:
    python scripts/soldier_bot.py data/raw/bot.pkl 300
"""
import ctypes, pickle, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sekirogym.game.memory import CHR_SET, CHR_SET_BYTES, ENEMY_INS_VTABLE, MODULE_BAG, SekiroMemory
from sekirogym.input import Gamepad

SPOT = (-197.6, -46.0, 275.5)        # a position the human stood on, next to the soldier group
LEASH = 25.0                          # max horizontal distance from SPOT before teleporting back
Y_FLOOR = -53.0                       # below this the bot has fallen off the ledge
NO_TARGET_TELEPORT_S = 3.0
DURATION = float(sys.argv[2]) if len(sys.argv) > 2 else 240
OUT = sys.argv[1]
ACTION_MOD = 0x80
QUEUES = (0x50, 0x70, 0x90, 0xB0)     # begin pointers; end pointer is +8

g = SekiroMemory(writable=True); m = g.mem
T0 = time.perf_counter()
def now(): return time.perf_counter() - T0
def log(*a): print(f"[{now():6.1f}s]", *a, flush=True)

def enemies():
    world = g._world(); arr = m.u64(world + CHR_SET) if world else None
    blk = m.read(arr, CHR_SET_BYTES) if arr else None
    out = []
    for q in {q for (q,) in struct.iter_unpack("<Q", blk or b"") if 0x10000 < q < 0x7FFFFFFFFFFF}:
        h = g._chr_header(q)
        if h and h[0] == ENEMY_INS_VTABLE: out.append(q)
    return out

def action_state(chr_ins):
    bag = m.u64(chr_ins + MODULE_BAG); mod = m.u64(bag + ACTION_MOD) if bag else None
    raw = m.read(mod, 0xD0) if mod else None
    if not raw: return None
    qs = []
    for off in QUEUES:
        b, e = struct.unpack_from("<QQ", raw, off)
        slot = m.read(b, 16) if b else None
        qs.append((b != e, struct.unpack("<4i", slot) if slot else None))
    return {"req": struct.unpack_from("<I", raw, 0x10)[0], "c8": struct.unpack_from("<i", raw, 0xC8)[0], "queues": qs}

def dist(a, b): return ((a.x - b.x) ** 2 + (a.z - b.z) ** 2) ** 0.5

class P:  # minimal xyz holder
    def __init__(self, x, y, z): self.x, self.y, self.z = x, y, z
SPOT_P = P(*SPOT)

def soldiers():
    out = []
    for c in enemies():
        s = g._read_chr(c)
        if s and s.hp > 0 and s.hp_max <= 600 and dist(s, SPOT_P) < LEASH: out.append(s)
    return out

def teleport_near(s, me):
    dx, dz = SPOT[0] - s.x, SPOT[2] - s.z; n = max((dx * dx + dz * dz) ** 0.5, 1e-6)
    x, z = s.x + 2.5 * dx / n, s.z + 2.5 * dz / n
    ok = g.set_player_position(x, s.y + 0.3, z)
    log(f"teleport next to soldier {s.handle:#x} (hp={s.hp}) at ({x:.1f},{s.y:.1f},{z:.1f}): {ok}")

frames, chr_list, last_scan = [], [], -9
no_target_since, last_target_state, last_save = 0.0, None, 0.0
deaths = kills = 0
with Gamepad() as pad:
    u = ctypes.WinDLL("user32"); hwnd = u.FindWindowW(None, "Sekiro"); u.ShowWindow(hwnd, 9); u.SetForegroundWindow(hwnd)
    time.sleep(0.5); pad.tap("jump"); time.sleep(1.5)
    state, phase_t, last_lock_try, prev_target = "teleport", now(), -9, None
    while now() < DURATION:
        tick = now()
        me = g.read_player()
        if me is None:
            if state != "loading": log("loading / no player"); pad.release_all()
            state = "loading"; time.sleep(0.2); continue
        if state == "loading":
            state, phase_t = "teleport", tick; time.sleep(1.5); continue
        if me.dead:
            if state != "dead": deaths += 1; log(f"PLAYER DIED (#{deaths})"); pad.release_all()
            state = "dead"; time.sleep(0.2); continue
        if state == "teleport":
            ok = g.set_player_position(*SPOT); log(f"teleport to soldiers: {ok}"); time.sleep(0.8)
            state, phase_t = "fight", now(); pad.press("guard"); continue

        if me.y < Y_FLOOR or dist(me, SPOT_P) > LEASH:
            log(f"left the zone (pos {me.x:.1f},{me.y:.1f},{me.z:.1f}) -> teleport back"); pad.release_all()
            g.set_player_position(*SPOT); time.sleep(0.8); pad.press("guard"); continue
        if tick - last_save > 30:
            pickle.dump(frames, open(OUT, "wb")); last_save = tick
        if tick - last_scan > 1.0:
            chr_list = [c for c in enemies() if (s := g._read_chr(c)) and s.hp > 0 and dist(s, me) < 25]; last_scan = tick
        target = g.read_target()
        th = target.handle if target else None
        if th != prev_target:
            log(f"target -> {th and hex(th)} " + (f"hp={target.hp}/{target.hp_max} posture={target.posture}/{target.posture_max} dist={dist(target, me):.1f}" if target else ""))
            if prev_target is not None and target is None:
                now_s = g.read_chr_by_handle(prev_target)
                if (now_s and now_s.dead) or (last_target_state and last_target_state.hp <= 0):
                    kills += 1; log(f"KILL {prev_target:#x} (kills={kills})")
                else:
                    log(f"lost lock on {prev_target:#x} (hp {now_s.hp if now_s else '?'})")
            prev_target = th
        if target: last_target_state = target; no_target_since = tick

        # --- policy ---
        if target is None and tick - no_target_since > NO_TARGET_TELEPORT_S:
            cands = soldiers()
            if cands:
                teleport_near(min(cands, key=lambda s: dist(s, me)), me); time.sleep(0.6)
                pad.press("lock_on"); time.sleep(0.12); pad.release("lock_on"); time.sleep(0.3)
            no_target_since = now()
            continue
        if target is not None and dist(target, SPOT_P) > LEASH:
            log(f"target {target.handle:#x} is outside the zone -> drop lock"); pad.tap("lock_on"); time.sleep(0.3); continue
        if target is None:
            pad.move(0, 0)
            if tick - last_lock_try > 1.0:
                pad.tap("lock_on"); last_lock_try = tick
                if g.target_handle() is None:
                    pad.look(1.0, 0); time.sleep(0.25); pad.look(0, 0)
        else:
            d = dist(target, me)
            pad.move(0, 1.0 if d > 2.8 else 0.0)
            if target.posture == 0:
                pad.tap("attack")                                  # deathblow
            elif (tick - phase_t) % 1.8 < 0.05:
                pad.release("guard"); pad.tap("attack"); time.sleep(0.35); pad.tap("attack"); time.sleep(0.25); pad.press("guard")

        # --- record ---
        rec = {"t": tick, "me": me, "target": target, "enemies": {}}
        for c in chr_list:
            s = g._read_chr(c)
            if s: rec["enemies"][s.handle] = (s, action_state(c))
        frames.append(rec)
        time.sleep(max(0, 0.05 - (now() - tick)))
    pad.release_all()

pickle.dump(frames, open(OUT, "wb"))
log(f"done: {len(frames)} frames, deaths={deaths}, kills={kills} -> {OUT}")
