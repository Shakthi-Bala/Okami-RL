import tempfile
import unittest
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch
from stable_baselines3 import PPO

from sekirogym.observation_history import ObservationHistory, expand_policy


class HistoryTests(unittest.TestCase):
    def test_causal_order_reset_and_sample_ownership(self):
        history = ObservationHistory(3, 2)
        first = np.array([1, 2], dtype=np.float32)
        np.testing.assert_array_equal(history.append(first), [1, 2, 1, 2, 1, 2])
        first[:] = 99
        np.testing.assert_array_equal(history.append([3, 4]), [1, 2, 1, 2, 3, 4])
        np.testing.assert_array_equal(history.append([5, 6]), [1, 2, 3, 4, 5, 6])
        history.clear()
        np.testing.assert_array_equal(history.append([7, 8]), [7, 8, 7, 8, 7, 8])

    def test_expansion_preserves_behavior_values_optimizer_and_source(self):
        class Env(gym.Env):
            observation_space = gym.spaces.Box(-1., 1., (48,), np.float32)
            action_space = gym.spaces.Discrete(10)
            def reset(self, *, seed=None, options=None):
                super().reset(seed=seed)
                return np.ones(48, dtype=np.float32) * .2, {}
            def step(self, action):
                return np.ones(48, dtype=np.float32) * .3, float(action == 1), True, False, {}
        source = PPO('MlpPolicy', Env(), n_steps=8, batch_size=8, n_epochs=1,
                     policy_kwargs=dict(net_arch=[8, 8]), device='cpu', seed=23)
        source.learn(8)
        source.sekiro_action_vocab = list(range(23))
        before = {name: value.clone() for name, value in source.policy.state_dict().items()}
        model = expand_policy(source, 6)
        inputs = torch.randn(20, 288)
        with torch.no_grad():
            torch.testing.assert_close(source.policy.get_distribution(inputs[:, -48:]).distribution.logits,
                                       model.policy.get_distribution(inputs).distribution.logits)
            torch.testing.assert_close(source.policy.predict_values(inputs[:, -48:]),
                                       model.policy.predict_values(inputs))
        for name, value in source.policy.state_dict().items():
            torch.testing.assert_close(value, before[name], rtol=0, atol=0)
        for old, new in zip(source.policy.parameters(), model.policy.parameters()):
            for key in ('exp_avg', 'exp_avg_sq'):
                left = source.policy.optimizer.state[old][key]
                right = model.policy.optimizer.state[new][key]
                if left.shape != right.shape:
                    self.assertEqual(torch.count_nonzero(right[:, :-48]).item(), 0)
                    torch.testing.assert_close(left, right[:, -48:])
                else:
                    torch.testing.assert_close(left, right)
        # Older samples can receive learning gradients, despite neutral startup.
        model.policy.optimizer.zero_grad()
        loss = model.policy.get_distribution(inputs).distribution.log_prob(torch.ones(20, dtype=torch.long)).mean()
        loss.backward()
        self.assertGreater(torch.count_nonzero(model.policy.mlp_extractor.policy_net[0].weight.grad[:, :-48]).item(), 0)
        model.policy.optimizer.step()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'history.zip'
            model.save(path)
            restored = PPO.load(path, device='cpu')
            self.assertEqual(restored.sekiro_history_length, 6)
            np.testing.assert_array_equal(model.predict(inputs.numpy(), deterministic=True)[0],
                                          restored.predict(inputs.numpy(), deterministic=True)[0])
        self.assertEqual(model.num_timesteps, source.num_timesteps)
        self.assertEqual(model._n_updates, source._n_updates)
        class ExpandedEnv(Env):
            observation_space = gym.spaces.Box(-1., 1., (288,), np.float32)
            def reset(self, *, seed=None, options=None):
                observation, info = super().reset(seed=seed, options=options)
                return np.tile(observation, 6), info
            def step(self, action):
                observation, reward, term, trunc, info = super().step(action)
                return np.tile(observation, 6), reward, term, trunc, info
        model.set_env(ExpandedEnv())
        model.learn(8)
        self.assertEqual(model._n_updates, source._n_updates + 1)
        self.assertGreater(torch.count_nonzero(model.policy.mlp_extractor.policy_net[0].weight[:, :-48]).item(), 0)


if __name__ == '__main__':
    unittest.main()
