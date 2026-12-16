"""Controller contract for the deflect action: original 60 ms tap vs. press-and-hold."""
import unittest

from sekirogym.envs.soldier_env import ACTIONS, SoldierEnv


class FakePad:
    def __init__(self):
        self.calls = []

    def press(self, name):
        self.calls.append(("press", name))

    def release(self, name):
        self.calls.append(("release", name))

    def tap(self, name, hold_s=0.05):
        self.calls.append(("tap", name, hold_s))

    def move(self, x, y):
        self.calls.append(("move", x, y))


def make_env(deflect_hold):
    env = SoldierEnv.__new__(SoldierEnv)  # no game process needed for _apply
    env.pad = FakePad()
    env.deflect_hold = deflect_hold
    env.last_action = 0
    return env


def step(env, name):
    env.pad.calls.clear()
    env._apply(ACTIONS.index(name))
    env.last_action = ACTIONS.index(name)
    return [c for c in env.pad.calls if c[0] != "move"]


class DeflectHoldTests(unittest.TestCase):
    def test_default_keeps_original_tap(self):
        env = make_env(False)
        self.assertEqual(step(env, "deflect"), [("release", "guard"), ("tap", "guard", 0.06)])

    def test_hold_mode_presses_and_keeps_guard(self):
        env = make_env(True)
        calls = step(env, "deflect")
        self.assertEqual(calls, [("release", "guard"), ("press", "guard")])
        self.assertNotIn(("tap", "guard", 0.06), calls)

    def test_hold_mode_does_not_spam_consecutive_presses(self):
        env = make_env(True)
        step(env, "deflect")
        self.assertEqual(step(env, "deflect"), [])  # still holding from the first press

    def test_hold_mode_repress_after_guard_is_a_new_deflect(self):
        env = make_env(True)
        step(env, "guard")
        self.assertEqual(step(env, "deflect"), [("release", "guard"), ("press", "guard")])

    def test_other_actions_still_release_guard(self):
        env = make_env(True)
        step(env, "deflect")
        self.assertEqual(step(env, "attack"), [("release", "guard"), ("tap", "attack", 0.05)])
        step(env, "deflect")
        self.assertIn(("release", "guard"), step(env, "forward"))

    def test_guard_action_unchanged(self):
        for hold in (False, True):
            env = make_env(hold)
            self.assertEqual(step(env, "guard"), [("press", "guard")])


if __name__ == "__main__":
    unittest.main()
