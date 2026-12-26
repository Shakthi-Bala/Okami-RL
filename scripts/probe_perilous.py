"""Measure which fixed response avoids Genichiro attacks, with exact timing.

A frozen policy fights practice episodes. A memory poller (5 ms) detects the start of a probed
attack within 6 m, takes over the controller, plays one scripted response at a fixed delay after
the attack starts, and records whether the Wolf lost HP before the attack ended. Responses rotate
per attack so each (attack, condition) pair gets the same number of trials. Practice only: the guard ends each episode at
the loss threshold, as in training.
"""
import argparse, json, math, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sekirogym.reflexes import FLICKER_ID, RESPONSES, respond

DEFAULT_CONDITIONS = ('idle@0', 'deflect@.30', 'deflect@.38', 'deflect@.45', 'deflect@.52', 'deflect@.60',
                      'dodge_left@.35', 'dodge_left@.45', 'dodge_right@.35', 'dodge_right@.45')


def parse_condition(text):
    kind, delay = text.split('@')
    if kind not in RESPONSES:
        raise ValueError(f'unknown response {kind!r}')
    return kind, float(delay)


class Prober:
    def __init__(self, env, attacks, conditions, out, near=6., window=1.6, player_state=None):
        self.attacks = (attacks,) if isinstance(attacks, int) else tuple(attacks)
        self.env, self.conditions, self.out = env, conditions, out
        self.near, self.window, self.player_state = near, window, player_state
        self.active = threading.Event()      # set while an episode is running
        self.busy = threading.Event()        # set while a probe owns the controller
        self.stop = threading.Event()
        self.counts = {(a, c): 0 for a in self.attacks for c in conditions}
        self.trials = 0
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _read(self):
        env = self.env
        me = env.game.read_player()
        tg = env.game._read_chr(env.target_ins) if getattr(env, 'target_ins', None) else None
        return me, tg

    def _next_condition(self, attack):
        return min(self.conditions, key=lambda c: (self.counts[attack, c], self.conditions.index(c)))

    def _loop(self):
        previous = None
        while not self.stop.is_set():
            time.sleep(.005)
            if not self.active.is_set():
                previous = None
                continue
            try:
                me, tg = self._read()
            except Exception:
                continue
            if not me or not tg:
                continue
            aid = tg.action_id % 100_000_000 if tg.action_id >= 0 else tg.action_id
            if aid == FLICKER_ID:
                continue
            started = aid in self.attacks and previous != aid
            previous = aid
            if self.player_state is not None and getattr(me, 'action_id', None) != self.player_state:
                started = False
            if started and getattr(self.env, 'reflex_active', False):
                started = False              # a reflex owns the controller
            if started and math.hypot(me.x - tg.x, me.z - tg.z) <= self.near:
                self._probe(time.perf_counter(), me, tg, aid)
                previous = aid

    def _probe(self, start, me0, tg0, attack):
        env, pad = self.env, self.env.pad
        name = self._next_condition(attack)
        kind, delay = parse_condition(name)
        original = env._apply
        env._apply = lambda a: None          # the env loop keeps stepping but sends no input
        self.busy.set()
        reflexes = getattr(self, 'reflexes', None)
        if reflexes:
            reflexes.enabled.clear()         # no reflex may take the pad during a trial
        samples, pressed, ended, other_since = [], None, None, None
        try:
            pad.release('guard'); pad.move(0., 0.)
            while (t := time.perf_counter() - start) < self.window:
                if pressed is None and t >= delay:
                    if kind != 'idle':
                        respond(pad, kind)
                    pressed = t
                me, tg = self._read()
                if me and tg:
                    aid = tg.action_id % 100_000_000 if tg.action_id >= 0 else tg.action_id
                    samples.append((round(t, 4), me.hp, me.posture, aid,
                                    round(math.hypot(me.x - tg.x, me.z - tg.z), 2)))
                    if aid in (attack, FLICKER_ID):
                        other_since = None
                    elif other_since is None:
                        other_since = t
                    if ended is None and other_since is not None and t - other_since >= .04:
                        ended = other_since
                    if ended is not None and t > ended + .15:
                        break
                time.sleep(.004)
        finally:
            pad.release('guard'); pad.move(0., 0.)
            env._apply = original
            if reflexes and self.active.is_set():
                reflexes.enabled.set()
            self.busy.clear()
        hp_drop = next((s[0] for s in samples if s[1] < me0.hp and (ended is None or s[0] <= ended + .15)), None)
        posture_drop = next((s[0] for s in samples if s[2] < me0.posture), None)
        row = dict(attack=attack, condition=name, kind=kind, delay=delay, pressed=pressed, start_distance=round(
            math.hypot(me0.x - tg0.x, me0.z - tg0.z), 2), hp_before=me0.hp, hp_after=samples[-1][1] if samples else None,
            hit=hp_drop is not None, hit_time=hp_drop, posture_time=posture_drop, attack_end=ended,
            player_action=getattr(me0, 'action_id', None), episode=getattr(env, 'episode', None), wall_time=time.time(), samples=samples)
        with self.out.open('a') as f:
            f.write(json.dumps(row) + '\n')
        self.counts[attack, name] += 1
        self.trials += 1
        print(f'[probe] #{self.trials} {attack} {name}: {"HIT" if row["hit"] else "clear"} '
              f'(hit {hp_drop}, end {ended}, d {row["start_distance"]})', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--checkpoint', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--attack', type=int, nargs='+', default=[3025])
    ap.add_argument('--window', type=float, default=1.6, help='longest time to follow one attack (s)')
    ap.add_argument('--conditions', nargs='+', default=list(DEFAULT_CONDITIONS))
    ap.add_argument('--trials-per-condition', type=int, default=15)
    ap.add_argument('--loss-hp-fraction', type=float, default=.05)
    ap.add_argument('--seconds', type=float, default=180)
    ap.add_argument('--deadline-epoch', type=float, required=True)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--driver', choices=('policy', 'guard'), default='policy',
                    help="who plays between probes: the checkpoint, or a Wolf that only holds guard")
    ap.add_argument('--player-state', type=int, help="probe only attacks that start while the Wolf's action reads this ID")
    ap.add_argument('--life2-start-fraction', type=float, default=0., help='share of episodes that start in the boss second life')
    ap.add_argument('--real-life2', action='store_true', help='second-life starts begin with a scripted real deathblow')
    ap.add_argument('--mask-life', action='store_true', help="the policy's life feature always reads the first life")
    ap.add_argument('--reflexes', action='store_true', help='play the lab reflexes for attacks that are not being probed')
    args = ap.parse_args()
    for c in args.conditions:
        parse_condition(c)

    from stable_baselines3 import PPO
    from sekirogym.envs.tutorial_env import TutorialGenichiroEnv
    from sekirogym.envs.soldier_env import GENICHIRO_ACTION_VOCAB
    from sekirogym.observation_history import configure_history

    args.output.mkdir(parents=True, exist_ok=True)
    trials = args.output / 'trials.jsonl'
    (args.output / 'config.json').write_text(json.dumps(dict(vars(args), checkpoint=str(args.checkpoint),
                                                             output=str(args.output)), indent=2))
    model = PPO.load(args.checkpoint, device='cpu')
    model.set_random_seed(args.seed)
    env = TutorialGenichiroEnv(practice_lives=2, loss_hp_fraction=args.loss_hp_fraction,
                               reward_mode='engagement', max_seconds=args.seconds,
                               life2_start_fraction=args.life2_start_fraction, real_life2=args.real_life2)
    configure_history(env, int(getattr(model, 'sekiro_history_length', 1)), bool(getattr(model, 'sekiro_grab_feature', False)))
    env.action_vocab = tuple(getattr(model, 'sekiro_action_vocab', GENICHIRO_ACTION_VOCAB))
    env.deflect_hold = bool(getattr(model, 'sekiro_deflect_hold', False))
    env.side_dodge = bool(getattr(model, 'sekiro_side_dodge', False))
    env.backstep_attacks = tuple(getattr(model, 'sekiro_backstep_attacks', ()))
    env.mask_life = args.mask_life
    reflexes = None
    if args.reflexes:
        from sekirogym.reflexes import LAB_REFLEXES, Reflexes
        table = {a: r for a, r in LAB_REFLEXES.items() if a not in args.attack}
        reflexes = Reflexes(env, table, log=args.output / 'reflexes.jsonl')
    prober = Prober(env, args.attack, list(args.conditions), trials, window=args.window, player_state=args.player_state)
    prober.reflexes = reflexes
    target = args.trials_per_condition * len(args.conditions) * len(args.attack)
    episodes = 0
    try:
        while prober.trials < target:
            if time.time() > args.deadline_epoch or env.stop_file.exists():
                print('[probe] deadline or STOP reached', flush=True)
                break
            obs, _ = env.reset()
            episodes += 1
            prober.active.set()
            if reflexes:
                reflexes.enabled.set()
            while True:
                if time.time() > args.deadline_epoch:
                    break
                action = 3 if args.driver == 'guard' else int(model.predict(obs, deterministic=False)[0])
                obs, _, term, trunc, info = env.step(action)
                if term or trunc:
                    break
            while prober.busy.is_set():
                time.sleep(.01)
            prober.active.clear()
            if reflexes:
                reflexes.enabled.clear()
            print(f'[probe] episode {episodes} {info.get("result")}: {prober.trials}/{target} trials', flush=True)
    finally:
        prober.stop.set()
        if reflexes:
            reflexes.close()
        env.close()
        from sekirogym.envs.tutorial_env import restore_checkpoint
        restore_checkpoint()
        print('[probe] pre-fight save restored', flush=True)
    print(f'[probe] done: {prober.trials} trials in {episodes} episodes', flush=True)


if __name__ == '__main__':
    import os, traceback
    code = 0
    try:
        main()
    except BaseException:
        traceback.print_exc()
        code = 1
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(code)   # env threads (guard, menu monitor) are not daemons and kept a failed run alive for hours
