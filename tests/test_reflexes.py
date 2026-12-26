import time
import unittest
from types import SimpleNamespace

from sekirogym.reflexes import Reflexes, attach_to_training_env


class FakePad:
    def __init__(self):
        self.events = []

    def tap(self, button, hold=.05):
        self.events.append(('tap', button, time.perf_counter()))

    def press(self, button):
        self.events.append(('press', button, time.perf_counter()))

    def release(self, button):
        self.events.append(('release', button, time.perf_counter()))

    def move(self, x, y):
        self.events.append(('move', (x, y), time.perf_counter()))


class FakeGame:
    """Boss plays `timeline` [(seconds from start, action id), ...] at `distance` m from the Wolf."""

    def __init__(self, timeline, distance=3.):
        self.timeline, self.distance, self.start = timeline, distance, time.perf_counter()

    def read_player(self):
        return SimpleNamespace(x=0., z=0., hp=100)

    def _read_chr(self, ins):
        t = time.perf_counter() - self.start
        aid = [a for s, a in self.timeline if s <= t][-1]
        return SimpleNamespace(x=self.distance, z=0., action_id=aid)


def make_env(timeline, distance=3.):
    return SimpleNamespace(game=FakeGame(timeline, distance), pad=FakePad(), target_ins=1)


class ReflexTests(unittest.TestCase):
    def run_reflexes(self, env, seconds, table=None):
        reflexes = Reflexes(env, table)
        reflexes.enabled.set()
        active = []
        until = time.perf_counter() + seconds
        while time.perf_counter() < until:
            active.append(env.reflex_active)
            time.sleep(.01)
        reflexes.close()
        return reflexes, active

    def test_jump_at_delay_and_hand_back(self):
        env = make_env([(0, 0), (.1, 3007), (.9, 0)])
        reflexes, active = self.run_reflexes(env, 1.2)
        jumps = [e for e in env.pad.events if e[:2] == ('tap', 'jump')]
        self.assertEqual(len(jumps), 1)
        self.assertAlmostEqual(jumps[0][2] - env.game.start, .4, delta=.05)
        self.assertTrue(any(active) and not active[-1])
        self.assertEqual(reflexes.fired, 1)

    def test_far_or_unlisted_attack_is_ignored(self):
        env = make_env([(0, 0), (.1, 3007), (.9, 0)], distance=9.)
        reflexes, active = self.run_reflexes(env, 1.)
        self.assertFalse(any(active))
        env = make_env([(0, 0), (.1, 3005), (.9, 0)])
        reflexes, active = self.run_reflexes(env, 1.)
        self.assertFalse(any(active))
        self.assertEqual(reflexes.fired, 0)

    def test_attack_cancelled_before_delay_sends_nothing(self):
        env = make_env([(0, 0), (.1, 3025), (.3, 0)])
        reflexes, _ = self.run_reflexes(env, .9)
        self.assertFalse([e for e in env.pad.events if e[0] == 'tap'])
        self.assertEqual(reflexes.fired, 0)

    def test_flicker_does_not_end_attack(self):
        env = make_env([(0, 0), (.1, 3025), (.3, 9999), (.315, 3025), (1., 0)])
        reflexes, _ = self.run_reflexes(env, 1.2)
        taps = [e for e in env.pad.events if e[:2] == ('tap', 'guard')]
        self.assertEqual(len(taps), 1)
        self.assertAlmostEqual(taps[0][2] - env.game.start, .62, delta=.05)

    def test_hold_guard_released_when_attack_ends(self):
        env = make_env([(0, 0), (.1, 3006), (.5, 0)])
        self.run_reflexes(env, .8)
        kinds = [e[:2] for e in env.pad.events]
        self.assertIn(('press', 'guard'), kinds)
        self.assertEqual(kinds[-1], ('move', (0., 0.)))
        self.assertIn(('release', 'guard'), kinds[kinds.index(('press', 'guard')):])

    def test_per_attack_window_holds_longer(self):
        env = make_env([(0, 0), (.1, 41500), (3., 0)])
        reflexes = Reflexes(env, {41500: ('hold_guard', 0., 2.5)}, window=.5)
        reflexes.enabled.set()
        time.sleep(1.2)
        self.assertTrue(env.reflex_active)      # past the default .5 s window, still holding
        time.sleep(1.6)
        self.assertFalse(env.reflex_active)
        reflexes.close()

    def test_pause_freezes_reflex_clock(self):
        env = make_env([(0, 0), (.1, 3007), (2., 0)])
        reflexes = Reflexes(env)
        reflexes.enabled.set()
        time.sleep(.2)
        env.menu_paused = True
        time.sleep(.5)
        self.assertFalse([e for e in env.pad.events if e[0] == 'tap'])
        env.menu_paused = False
        time.sleep(.5)
        reflexes.close()
        jumps = [e for e in env.pad.events if e[:2] == ('tap', 'jump')]
        self.assertEqual(len(jumps), 1)
        self.assertAlmostEqual(jumps[0][2] - env.game.start, .9, delta=.06)

    def test_explore_picks_from_options_in_matching_state(self):
        def run(player_action):
            env = make_env([(0, 0), (.1, 3007), (.6, 0)])
            env.game.read_player = lambda: SimpleNamespace(x=0., z=0., hp=100, action_id=player_action, posture=50)
            reflexes = Reflexes(env, explore={(3007, 7): (('deflect', .1), ('dodge_left', .1))})
            reflexes.enabled.set()
            time.sleep(.8)
            reflexes.close()
            return [e[1] for e in env.pad.events if e[0] == 'tap']
        self.assertIn(run(7), (['guard'], ['dodge']))
        self.assertEqual(run(8), ['jump'])   # other states keep the table response

    def test_disabled_does_nothing(self):
        env = make_env([(0, 0), (.1, 3007), (.9, 0)])
        reflexes = Reflexes(env)
        time.sleep(.6)
        reflexes.close()
        self.assertFalse(env.pad.events)

    def test_unknown_response_rejected(self):
        with self.assertRaises(ValueError):
            Reflexes(make_env([(0, 0)]), {3007: ('backflip', .1)})

    def test_training_attachment_gates_on_episode(self):
        env = make_env([(0, 0)])
        env.reset = lambda **kw: ('obs', {})
        env.step = lambda a: ('obs', 0., a == 1, False, {})
        reflexes = attach_to_training_env(env)
        self.assertFalse(reflexes.enabled.is_set())
        env.reset()
        self.assertTrue(reflexes.enabled.is_set())
        env.step(0)
        self.assertTrue(reflexes.enabled.is_set())
        env.step(1)
        self.assertFalse(reflexes.enabled.is_set())
        reflexes.close()

    def test_env_apply_blocked_while_active(self):
        from sekirogym.envs.soldier_env import SoldierEnv
        env = SimpleNamespace(reflex_active=True, pad=FakePad())
        SoldierEnv._apply(env, 1)
        self.assertFalse(env.pad.events)


if __name__ == '__main__':
    unittest.main()
