import unittest

import numpy as np

from sekirogym.envs.perilous import PERILOUS_ATTACKS, PerilousTracker, perilous_obs_indices
from sekirogym.envs.soldier_env import GENICHIRO_ACTION_VOCAB

DODGE, JUMP, GUARD = 4, 9, 3


class PerilousTrackerTests(unittest.TestCase):
    def run_attack(self, ticks, distance=3.0, bonus=.3):
        tracker = PerilousTracker(bonus)
        total = 0.
        for action_id, took_hp, action in ticks:
            total += tracker.update(action_id, took_hp, action, distance)
        return total, tracker.stats

    def test_evaded_unhurt_pays_bonus(self):
        total, stats = self.run_attack([(3025, 0, GUARD), (3025, 0, JUMP), (3025, 0, GUARD), (3000, 0, GUARD)])
        self.assertAlmostEqual(total, .3)
        self.assertEqual(stats, dict(seen=1, evaded=1, hit=0))

    def test_hit_pays_nothing_even_after_evasion(self):
        total, stats = self.run_attack([(3022, 0, DODGE), (3022, .3, GUARD), (3000, 0, GUARD)])
        self.assertEqual(total, 0.)
        self.assertEqual(stats['hit'], 1)

    def test_damage_on_closing_tick_counts_as_hit(self):
        total, stats = self.run_attack([(3062, 0, JUMP), (3000, .2, GUARD)])
        self.assertEqual(total, 0.)
        self.assertEqual(stats['hit'], 1)

    def test_no_evasion_pays_nothing(self):
        total, _ = self.run_attack([(3025, 0, GUARD), (3000, 0, GUARD)])
        self.assertEqual(total, 0.)

    def test_far_attack_is_ignored(self):
        total, stats = self.run_attack([(3025, 0, JUMP), (3000, 0, GUARD)], distance=9.)
        self.assertEqual(total, 0.)
        self.assertEqual(stats['seen'], 0)

    def test_normal_attacks_are_ignored(self):
        total, stats = self.run_attack([(3006, 0, JUMP), (3000, 0, GUARD)])
        self.assertEqual((total, stats['seen']), (0., 0))

    def test_obs_indices_match_vocab(self):
        self.assertEqual(perilous_obs_indices(GENICHIRO_ACTION_VOCAB), [9, 12, 18])
        self.assertEqual(len(PERILOUS_ATTACKS), 3)


class PerilousPolicyTests(unittest.TestCase):
    def setUp(self):
        import gymnasium as gym
        from stable_baselines3 import PPO
        from sekirogym.policy_prior import PerilousExplorationPolicy

        class Box48(gym.Env):
            observation_space = gym.spaces.Box(-1., 1., (48,), np.float32)
            action_space = gym.spaces.Discrete(10)
            def reset(self, *, seed=None, options=None): return np.zeros(48, np.float32), {}
            def step(self, action): return np.zeros(48, np.float32), 0., True, False, {}

        self.plain = PPO('MlpPolicy', Box48(), seed=0, device='cpu')
        self.biased = PPO(PerilousExplorationPolicy, Box48(), seed=0, device='cpu')
        self.biased.policy.load_state_dict(self.plain.policy.state_dict())

    def probs(self, model, obs):
        import torch
        with torch.no_grad():
            return model.policy.get_distribution(torch.tensor(obs)).distribution.probs.numpy()

    def test_bias_only_during_perilous_attacks(self):
        normal = np.zeros((1, 48), np.float32); normal[0, 9 + GENICHIRO_ACTION_VOCAB.index(3006)] = 1
        perilous = np.zeros((1, 48), np.float32); perilous[0, 9] = 1; perilous[0, 7] = .25   # 3022, 0.5 s in
        np.testing.assert_allclose(self.probs(self.plain, normal), self.probs(self.biased, normal), atol=1e-6)
        before, after = self.probs(self.plain, perilous)[0], self.probs(self.biased, perilous)[0]
        # Odds against guard rise by exactly the logit bonus (e^4.5 jump, e^3.5 dodge).
        self.assertAlmostEqual(np.log(after[JUMP] / after[GUARD]) - np.log(before[JUMP] / before[GUARD]), 4.5, places=4)
        self.assertAlmostEqual(np.log(after[DODGE] / after[GUARD]) - np.log(before[DODGE] / before[GUARD]), 3.5, places=4)

    def test_bias_only_in_window_before_the_hit(self):
        for column, seconds, expected in ((12, .1, False), (12, .4, False), (12, .9, False),
                                          (9, .5, True), (9, .2, False), (18, .7, True), (18, .4, False)):
            obs = np.zeros((1, 48), np.float32); obs[0, column] = 1; obs[0, 7] = seconds / 2
            same = np.allclose(self.probs(self.plain, obs), self.probs(self.biased, obs), atol=1e-6)
            self.assertEqual(not same, expected, (column, seconds))

    def test_training_log_probs_match_sampling_distribution(self):
        import torch
        obs = np.zeros((4, 48), np.float32); obs[:2, 9] = 1; obs[:, 7] = .25
        actions = torch.tensor([JUMP, DODGE, JUMP, GUARD])
        with torch.no_grad():
            _, log_prob, _ = self.biased.policy.evaluate_actions(torch.tensor(obs), actions)
            expected = self.biased.policy.get_distribution(torch.tensor(obs)).log_prob(actions)
        np.testing.assert_allclose(log_prob.numpy(), expected.numpy(), atol=1e-6)


class SideDodgeTests(unittest.TestCase):
    def apply(self, side_dodge):
        from sekirogym.envs.soldier_env import SoldierEnv, ACTIONS
        events = []

        class Pad:
            def move(self, x, y): events.append(('move', x, y))
            def tap(self, button, *a): events.append(('tap', button))
            def press(self, button): events.append(('press', button))
            def release(self, button): events.append(('release', button))

        env = SoldierEnv.__new__(SoldierEnv)
        env.pad, env.side_dodge, env.deflect_hold = Pad(), side_dodge, False
        env._apply(ACTIONS.index('dodge'))
        return events

    def test_default_dodge_is_neutral_backstep(self):
        events = self.apply(False)
        self.assertEqual(events[-2:], [('move', 0.0, 0.0), ('tap', 'dodge')])

    def test_side_dodge_holds_stick_sideways_before_press(self):
        events = self.apply(True)
        self.assertEqual(events[-2:], [('move', 1.0, 0.0), ('tap', 'dodge')])



class FlickerTests(unittest.TestCase):
    def state(self, aid):
        from sekirogym.game import CharacterState
        return CharacterState(1, 100, 100, 50, 50, 0., 0., 0., aid)

    def test_9999_reports_previous_action(self):
        from sekirogym.envs.soldier_env import SoldierEnv
        env = SoldierEnv.__new__(SoldierEnv)
        self.assertEqual(env._hold_through_flicker(self.state(3025)).action_id, 3025)
        self.assertEqual(env._hold_through_flicker(self.state(9999)).action_id, 3025)
        self.assertEqual(env._hold_through_flicker(self.state(100009999)).action_id, 3025)
        self.assertEqual(env._hold_through_flicker(self.state(3000)).action_id, 3000)
        self.assertIsNone(env._hold_through_flicker(None))


class CounterTrackerTests(unittest.TestCase):
    def test_deflect_counts_for_3025_only(self):
        from sekirogym.envs.perilous import COUNTER_RESPONSES, PerilousTracker
        tracker = PerilousTracker(.3, responses=COUNTER_RESPONSES)
        DEFLECT = 2
        reward = sum(tracker.update(a, 0, act, 3.) for a, act in [(3025, GUARD), (3025, DEFLECT), (3000, GUARD)])
        self.assertAlmostEqual(reward, .3)
        reward = sum(tracker.update(a, 0, act, 3.) for a, act in [(3022, DEFLECT), (3000, GUARD)])
        self.assertEqual(reward, 0.)
        reward = sum(tracker.update(a, 0, act, 3.) for a, act in [(3025, JUMP), (3000, GUARD)])
        self.assertEqual(reward, 0.)

    def test_default_tracker_unchanged(self):
        from sekirogym.envs.perilous import PerilousTracker
        tracker = PerilousTracker(.3)
        self.assertAlmostEqual(sum(tracker.update(a, 0, act, 3.) for a, act in [(3025, JUMP), (3000, GUARD)]), .3)


class CounterPolicyTests(unittest.TestCase):
    def test_deflect_bias_for_3025_dodge_jump_for_3022(self):
        import gymnasium as gym
        import torch
        from stable_baselines3 import PPO
        from sekirogym.policy_prior import PerilousCounterPolicy

        class Box48(gym.Env):
            observation_space = gym.spaces.Box(-np.inf, np.inf, (48,), np.float32)
            action_space = gym.spaces.Discrete(10)
            def reset(self, *, seed=None, options=None): return np.zeros(48, np.float32), {}
            def step(self, action): return np.zeros(48, np.float32), 0., True, False, {}

        plain = PPO('MlpPolicy', Box48(), seed=0, device='cpu')
        counter = PPO(PerilousCounterPolicy, Box48(), seed=0, device='cpu')
        counter.policy.load_state_dict(plain.policy.state_dict())

        def logp(model, column, seconds):
            obs = np.zeros((1, 48), np.float32); obs[0, column] = 1; obs[0, 7] = seconds / 2
            with torch.no_grad():
                return model.policy.get_distribution(torch.tensor(obs)).distribution.logits.numpy()[0]

        def gain(column, seconds, action):
            a, b = logp(plain, column, seconds), logp(counter, column, seconds)
            return (b[action] - b[GUARD]) - (a[action] - a[GUARD])

        self.assertAlmostEqual(gain(12, .5, 2), 3.5, places=4)      # 3025: deflect
        self.assertAlmostEqual(gain(12, .3, 2), -2.5, places=4)     # too early: discouraged
        self.assertAlmostEqual(gain(12, .1, 2), 0., places=4)
        self.assertAlmostEqual(gain(12, .35, JUMP), 0., places=4)
        self.assertAlmostEqual(gain(12, .6, 2), 0., places=4)       # too late
        self.assertAlmostEqual(gain(9, .5, JUMP), 4.5, places=4)    # 3022: jump
        self.assertAlmostEqual(gain(9, .5, 2), 0., places=4)
        obs = np.zeros((3, 48), np.float32); obs[:, 12] = 1; obs[:, 7] = .25
        acts = torch.tensor([2, JUMP, GUARD])
        with torch.no_grad():
            _, lp, _ = counter.policy.evaluate_actions(torch.tensor(obs), acts)
            expected = counter.policy.get_distribution(torch.tensor(obs)).log_prob(acts)
        np.testing.assert_allclose(lp.numpy(), expected.numpy(), atol=1e-6)



class PreciseTimerTests(unittest.TestCase):
    def test_guard_stamp_sets_action_start(self):
        from sekirogym.envs.soldier_env import _Track
        from sekirogym.envs.tutorial_env import TutorialGenichiroEnv, TutorialGuard
        from sekirogym.game import CharacterState
        guard = TutorialGuard.__new__(TutorialGuard)
        guard._stamp_boss_action(3000, now=9.0)
        guard._stamp_boss_action(3025, now=10.0)
        guard._stamp_boss_action(9999, now=10.4)        # flicker ignored
        guard._stamp_boss_action(3025, now=10.45)       # same action: keeps the first stamp
        self.assertEqual(guard.boss_action, (3025, 10.0))
        env = TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian, env.t_track = guard, _Track(3000, 9.0)
        seen = []
        import sekirogym.envs.soldier_env as soldier
        original = soldier.SoldierEnv._obs
        soldier.SoldierEnv._obs = lambda self, cur, now=None: seen.append(self.t_track.update(cur[1].action_id, now))
        try:
            boss = CharacterState(1, 100, 100, 50, 50, 0., 0., 0., 3025)
            env._obs((None, boss, True, []), now=10.08)
            self.assertAlmostEqual(seen[-1], .08)        # exact age, not 0
            env._obs((None, boss, True, []), now=10.18)
            self.assertAlmostEqual(seen[-1], .18)
            env.t_track = _Track(3000, 9.0)
            env._obs((None, boss, True, []), now=10.5)  # stamp too old: fall back to the 10 Hz time
            self.assertAlmostEqual(seen[-1], 0.)
        finally:
            soldier.SoldierEnv._obs = original


if __name__ == '__main__':
    unittest.main()


class RealLife2Tests(unittest.TestCase):
    def test_guard_counts_deathblows_once_each(self):
        from sekirogym.envs.tutorial_env import TutorialGuard
        guard = TutorialGuard.__new__(TutorialGuard)
        guard.deathblows = 0
        for action in (8551, 12000, 9999, 12000, 3076, 41500, 12000):
            guard._stamp_boss_action(action, now=1.0)
        self.assertEqual(guard.deathblows, 2)

    def test_real_life2_needs_second_life_starts(self):
        from sekirogym.envs import tutorial_env
        env = tutorial_env.TutorialGenichiroEnv.__new__(tutorial_env.TutorialGenichiroEnv)
        with self.assertRaises(ValueError):
            tutorial_env.TutorialGenichiroEnv.__init__(env, practice_lives=2, real_life2=True)


class LabCounterTests(unittest.TestCase):
    def test_lab_policy_biases(self):
        import gymnasium as gym
        import torch
        from stable_baselines3 import PPO
        from sekirogym.policy_prior import LabCounterPolicy
        from sekirogym.envs.perilous import OBS_ONEHOT_OFFSET
        from sekirogym.envs.soldier_env import GENICHIRO_ACTION_VOCAB as V

        class Box48(gym.Env):
            observation_space = gym.spaces.Box(-np.inf, np.inf, (48,), np.float32)
            action_space = gym.spaces.Discrete(10)
            def reset(self, *, seed=None, options=None): return np.zeros(48, np.float32), {}
            def step(self, action): return np.zeros(48, np.float32), 0., True, False, {}

        plain = PPO('MlpPolicy', Box48(), seed=0, device='cpu')
        lab = PPO(LabCounterPolicy, Box48(), seed=0, device='cpu')
        lab.policy.load_state_dict(plain.policy.state_dict())

        def gain(attack, seconds, action):
            obs = np.zeros((1, 48), np.float32); obs[0, OBS_ONEHOT_OFFSET + V.index(attack)] = 1; obs[0, 7] = seconds / 2
            with torch.no_grad():
                a, b = (m.policy.get_distribution(torch.tensor(obs)).distribution.logits.numpy()[0] for m in (plain, lab))
            return (b[action] - b[GUARD]) - (a[action] - a[GUARD])

        self.assertAlmostEqual(gain(3065, .2, 2), 3.0, places=4)
        self.assertAlmostEqual(gain(3065, .2, 4), 2.0, places=4)
        self.assertAlmostEqual(gain(3065, .4, 2), 0., places=4)
        self.assertAlmostEqual(gain(3071, .15, 4), 3.5, places=4)
        self.assertAlmostEqual(gain(3007, .3, JUMP), 4.0, places=4)
        self.assertAlmostEqual(gain(3025, .5, 2), 3.5, places=4)       # 3025 counters kept

    def test_lab_tracker_rewards_new_attacks(self):
        from sekirogym.envs.perilous import LAB_RESPONSES, PerilousTracker
        tracker = PerilousTracker(.3, responses=LAB_RESPONSES)
        self.assertAlmostEqual(sum(tracker.update(a, 0, act, 3.) for a, act in [(3071, 4), (3000, GUARD)]), .3)
        self.assertEqual(sum(tracker.update(a, 0, act, 3.) for a, act in [(3007, GUARD), (3000, GUARD)]), 0.)
        self.assertEqual(sum(tracker.update(a, 5, act, 3.) for a, act in [(3065, 2), (3000, GUARD)]), 0.)  # hit

    def test_dodge_backsteps_only_against_listed_attacks(self):
        from sekirogym.envs.soldier_env import SoldierEnv
        moves = []

        class Pad:
            def release(self, *a): pass
            def press(self, *a): pass
            def tap(self, *a, **k): pass
            def move(self, x, y): moves.append((x, y))

        env = SoldierEnv.__new__(SoldierEnv)
        env.pad, env.side_dodge, env.backstep_attacks = Pad(), True, (3065, 3071)
        env._last_target_action = 3065; env._apply(4)
        self.assertEqual(moves[-1], (0.0, 0.0))                          # backstep
        env._last_target_action = 3025; env._apply(4)
        self.assertEqual(moves[-1], (1.0, 0.0))                          # side-step
