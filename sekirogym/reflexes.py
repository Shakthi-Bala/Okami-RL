"""Reflexes: scripted responses to known Genichiro attacks, played at the timing the agent measured.

The responses come from the agent's own experiments (scripts/probe_perilous.py, Dec 19-20): for each
attack, the response and delay with the lowest hit rate. A 5 ms thread watches the boss action; when
a listed attack starts near the Wolf, it takes the controller, plays the response at its delay, and
hands control back when the attack ends. The policy's inputs are ignored meanwhile. Results with
reflexes are reported as policy + reflexes, never as the policy alone.
"""
import json
import math
import random
import threading
import time

FLICKER_ID = 9999     # the boss action reads 9999 for ~15 ms inside some attacks; it does not end them
# attack -> (response, delay in seconds after the attack starts); hit rates are from the probe trials
LAB_REFLEXES = {
    3025: ('deflect', .52),     # 2/14 hit (no input 11/15)
    3065: ('deflect', .25),     # 0/7 (no input 8/8)
    3071: ('dodge_back', .20),  # 0/4 (no input 4/5)
    3007: ('jump', .30),        # 0/14 (no input 9/15)
    3022: ('jump', .30),        # 0/4 (no input 5/5)
    3006: ('hold_guard', 0.),   # 1/12 (no input 4/12)
    # Added Dec 22 after the first real fights with reflexes (3068 did 7 hits in 10 fights):
    3068: ('hold_guard', 0.),   # 0/9 (dodge_back 6/9)
    3028: ('hold_guard', 0.),   # 0/3 (no input 2/3)
    # Added Dec 23 from second-life probe trials (70% of episodes started after a real deathblow):
    # 3030 hold guard (0/6 in the lab) was removed Dec 24: in real fights 3030 hit through the held
    # guard for 144 HP in 6 of 6 fights at 1.2-1.4 m; the policy on its own avoids it better.
    41500: ('hold_guard', 0., 2.5),      # second-life rage combo, hits 0.7-2.1 s: 1/9 (no input 4/10)
}
DEC23_ADDITIONS = (41500,)
DEC22_REFLEXES = {a: r for a, r in LAB_REFLEXES.items() if a not in DEC23_ADDITIONS}   # control arm
DEC24_REFLEXES = dict(LAB_REFLEXES)        # the table used in the Dec 24 real fights
TABLES = {'dec22': DEC22_REFLEXES, 'dec24': DEC24_REFLEXES}   # 'current' = LAB_REFLEXES, resolved at use
# Added Dec 25 from probe trials in the real second life with the life mask on (lab_1, 154 trials):
# jump at .40 s was hit 0/19 across these five attacks, against 13/22 with no input.
DEC25_ADDITIONS = {
    3067: ('jump', .40),   # 0/8 (no input 5/9)
    3020: ('jump', .40),   # 0/3 (no input 3/4)
    3062: ('jump', .40),   # 0/3 (no input 2/3)
    3016: ('jump', .40),   # 0/3 (no input 1/3)
    4100: ('jump', .40),   # grab: 0/2 (no input 2/3)
}
LAB_REFLEXES.update(DEC25_ADDITIONS)
# Training-only trials: 3025 deflects at .52 s fail when the Wolf's action reads 790060 at the attack start
# (7/7 hit in Dec 22 real fights, vs 1/15 from 790040). Rotate candidates there to measure a better response.
EXPLORE_3025 = {(3025, 790060): (('deflect', .52), ('deflect', .40), ('jump', .30), ('dodge_left', .45),
                                 ('hold_guard', 0.))}
RESPONSES = ('idle', 'deflect', 'hold_guard', 'dodge_left', 'dodge_right', 'dodge_back', 'jump')


def respond(pad, kind):
    if kind == 'deflect':
        pad.tap('guard', .06)
    elif kind == 'hold_guard':
        pad.press('guard')
    elif kind in ('dodge_left', 'dodge_right', 'dodge_back'):
        pad.move(*{'dodge_left': (-1., 0.), 'dodge_right': (1., 0.), 'dodge_back': (0., 0.)}[kind])
        time.sleep(.02)
        pad.tap('dodge')
    elif kind == 'jump':
        pad.tap('jump')


def boss_action(target):
    return target.action_id % 100_000_000 if target.action_id >= 0 else target.action_id


class Reflexes:
    """Plays `table` responses while `enabled` is set. `env.reflex_active` blocks the policy's inputs."""

    def __init__(self, env, table=None, near=6., window=1.6, log=None, explore=None):
        self.env, self.table = env, dict(LAB_REFLEXES if table is None else table)
        self.explore = dict(explore or {})
        for kind, *_ in list(self.table.values()) + [o for options in self.explore.values() for o in options]:
            if kind not in RESPONSES:
                raise ValueError(f'unknown response {kind!r}')
        self.near, self.window, self.log = near, window, log
        self.enabled, self.stop = threading.Event(), threading.Event()
        self.fired = 0
        self.counts = {}
        env.reflex_active = False
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _read(self):
        env = self.env
        me = env.game.read_player()
        tg = env.game._read_chr(env.target_ins) if getattr(env, 'target_ins', None) else None
        return me, tg

    def _release(self):
        pad = self.env.pad
        pad.release('guard')
        pad.move(0., 0.)
        self.env.reflex_active = False

    def close(self):
        self.stop.set()
        self.enabled.clear()
        self.thread.join(timeout=2)

    def _paused(self):
        env = self.env
        guardian = getattr(env, 'guardian', None)
        return bool(getattr(env, '_process_pause', None) or getattr(env, 'menu_paused', False)
                    or getattr(guardian, 'optimizer_paused', False))

    def _loop(self):
        previous, current = None, None
        last = time.perf_counter()
        while not self.stop.is_set():
            time.sleep(.005)
            now = time.perf_counter()
            elapsed, last = now - last, now
            if self._paused():
                # The game is frozen (optimizer or menu pause): freeze the reflex clock and send nothing.
                if current:
                    current['start'] += elapsed
                continue
            if not self.enabled.is_set():
                if current:
                    self._finish(current, 'disabled')
                previous = current = None
                continue
            try:
                me, tg = self._read()
            except Exception:
                continue
            if not me or not tg:
                continue
            aid = boss_action(tg)
            if aid == FLICKER_ID:
                continue
            if aid != previous and aid in self.table and math.hypot(me.x - tg.x, me.z - tg.z) <= self.near:
                if current:
                    self._finish(current, 'chained')
                kind, delay, *rest = self.table[aid]
                window = rest[0] if rest else self.window   # long combos can hold the response longer
                player_action = getattr(me, 'action_id', None)
                options = self.explore.get((aid, player_action))
                if options:
                    kind, delay = random.choice(options)[:2]   # uniform: the trainer restarts every chunk
                current = dict(attack=aid, kind=kind, delay=delay, window=window, start=now, pressed=None, ended=None,
                               hp=me.hp, distance=round(math.hypot(me.x - tg.x, me.z - tg.z), 2),
                               player_action=player_action, player_posture=getattr(me, 'posture', None),
                               explored=bool(options))
                self.env.pad.release('guard')
                self.env.pad.move(0., 0.)
                self.env.reflex_active = True
            previous = aid
            if not current:
                continue
            t = now - current['start']
            if aid != current['attack']:
                current['ended'] = current['ended'] or t
            else:
                current['ended'] = None
            if current['pressed'] is None and t >= current['delay'] and current['ended'] is None:
                if current['kind'] != 'idle':
                    respond(self.env.pad, current['kind'])
                current['pressed'] = round(t, 3)
            current['hp_after'] = me.hp
            ended = current['ended'] is not None and t - current['ended'] >= .04
            if ended or t >= current['window']:
                self._finish(current, 'ended' if ended else 'window')
                current = None

    def _finish(self, current, how):
        self._release()
        self.fired += current['pressed'] is not None
        key = (current['attack'], current['kind'])
        self.counts[key] = self.counts.get(key, 0) + 1
        if self.log:
            row = {k: v for k, v in current.items() if k != 'start'}
            row.update(how=how, hit=current.get('hp_after', current['hp']) < current['hp'], wall_time=time.time())
            with open(self.log, 'a') as f:
                f.write(json.dumps(row) + '\n')


def attach_to_training_env(env, table=None, log=None, explore=EXPLORE_3025):
    """Enable reflexes only between a finished reset() and the episode's end."""
    reflexes = Reflexes(env, table, log=log, explore=explore)
    reset, step = env.reset, env.step

    def reset_with_reflexes(*args, **kwargs):
        reflexes.enabled.clear()
        result = reset(*args, **kwargs)
        reflexes.enabled.set()
        return result

    def step_with_reflexes(action):
        result = step(action)
        if result[2] or result[3]:
            reflexes.enabled.clear()
        return result

    env.reset, env.step = reset_with_reflexes, step_with_reflexes
    env.reflexes = reflexes
    return reflexes
