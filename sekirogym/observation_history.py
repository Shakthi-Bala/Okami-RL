"""Causal observation history shared by training and frozen fight evaluation."""
from collections import deque

import gymnasium as gym
import numpy as np


class ObservationHistory:
    def __init__(self, length, width=48):
        if not 1 <= length <= 16:
            raise ValueError('History length must be between 1 and 16')
        self.length, self.width = int(length), int(width)
        self.frames = deque(maxlen=self.length)

    def clear(self):
        self.frames.clear()

    def append(self, observation):
        observation = np.asarray(observation, dtype=np.float32)
        if observation.shape != (self.width,):
            raise ValueError('Unexpected observation width')
        # Pad with the first real sample, not a previous episode or zeros.
        if not self.frames:
            self.frames.extend(observation.copy() for _ in range(self.length))
        else:
            self.frames.append(observation.copy())
        return np.concatenate(self.frames)


def configure_history(env, length=1, grab_feature=False):
    env.grab_feature=bool(grab_feature)
    width=49 if grab_feature else 48
    env.observation_history = ObservationHistory(length,width)
    env.observation_space = gym.spaces.Box(-1., 1., (width * length,), np.float32)


def expand_policy(source, length, *, grab_feature=False, temperature=1.):
    """Preserve current-frame logits/value and Adam moments while adding history.

    Older-frame input weights/moments start at zero. Other learned tensors and
    optimizer slots are copied, so this is an architectural continuation, not
    random policy initialization. The source object is never mutated.
    """
    import copy
    import torch
    from stable_baselines3 import PPO

    if source.observation_space.shape != (48,):
        raise ValueError('Expansion requires an original 48-feature policy')
    if not (2 <= length <= 16 or length==1 and grab_feature):
        raise ValueError('Expansion requires history or a new grab feature')
    if not 1. <= temperature <= 3.:
        raise ValueError('Temperature must be between 1 and 3')
    policy_kwargs=copy.deepcopy(source.policy_kwargs)
    policy_class=source.policy_class
    if temperature!=1.:
        from sekirogym.policy_prior import TemperaturePolicy
        policy_class=TemperaturePolicy
        policy_kwargs['temperature']=temperature
    width=49 if grab_feature else 48
    columns=[None]*(width*length)
    start=(length-1)*width
    columns[start:start+48]=list(range(48))
    model = PPO(policy_class,
                env=None, _init_setup_model=False,
                policy_kwargs=policy_kwargs,
                n_steps=source.n_steps, batch_size=source.batch_size,
                n_epochs=source.n_epochs, learning_rate=source.learning_rate,
                gamma=source.gamma, gae_lambda=source.gae_lambda,
                clip_range=source.clip_range, ent_coef=source.ent_coef,
                vf_coef=source.vf_coef, max_grad_norm=source.max_grad_norm,
                target_kl=source.target_kl, device='cpu')
    model.observation_space = gym.spaces.Box(-1., 1., (width * length,), np.float32)
    model.action_space = source.action_space
    model.n_envs = 1
    model._setup_model()
    original = source.policy.state_dict()
    expanded = model.policy.state_dict()
    for name, value in original.items():
        target = expanded[name]
        if target.shape == value.shape:
            expanded[name] = value.clone()
        elif (name in ('mlp_extractor.policy_net.0.weight',
                       'mlp_extractor.value_net.0.weight')
              and target.shape == (value.shape[0], width * length)):
            target.zero_()
            for index,old_index in enumerate(columns):
                if old_index is not None:target[:,index]=value[:,old_index]
        else:
            raise ValueError(f'Unsupported policy architecture: {name}')
    model.policy.load_state_dict(expanded)
    optimizer = copy.deepcopy(source.policy.optimizer.state_dict())
    parameter_ids = [index for group in optimizer['param_groups'] for index in group['params']]
    parameters = list(model.policy.parameters())
    if len(parameter_ids) != len(parameters):
        raise ValueError('Optimizer parameter layout changed')
    for index, parameter in zip(parameter_ids, parameters):
        for name, value in optimizer['state'].get(index, {}).items():
            if not isinstance(value, torch.Tensor) or value.ndim == 0:
                continue
            if value.shape != parameter.shape:
                if value.ndim != 2 or value.shape[1] != 48 or parameter.shape[1] != width * length:
                    raise ValueError(f'Unsupported optimizer slot: {name}')
                slot = torch.zeros_like(parameter)
                for column,old_index in enumerate(columns):
                    if old_index is not None:slot[:,column]=value[:,old_index]
                optimizer['state'][index][name] = slot
    model.policy.optimizer.load_state_dict(optimizer)
    for name in ('sekiro_action_vocab', 'sekiro_guard_support', 'sekiro_guard_mode',
                 'sekiro_deathblow_assist', 'sekiro_deflect_hold', 'sekiro_side_dodge',
                 'sekiro_backstep_attacks', 'sekiro_reflexes'):
        if hasattr(source, name):
            setattr(model, name, copy.deepcopy(getattr(source, name)))
    model.sekiro_history_length = length
    model.sekiro_grab_feature=bool(grab_feature)
    model.sekiro_temperature=temperature
    model.num_timesteps = source.num_timesteps
    model._n_updates = source._n_updates
    return model
