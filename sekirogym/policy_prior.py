"""Explicit exploration temperature and soft policy anchoring between rollouts."""
import numpy as np
import torch
from stable_baselines3.common.policies import ActorCriticPolicy


class TemperaturePolicy(ActorCriticPolicy):
    def __init__(self,*args,temperature=1.5,**kwargs):
        if not 1. <= temperature <= 3.:raise ValueError('Unsupported exploration temperature')
        self.temperature=float(temperature)
        super().__init__(*args,**kwargs)

    def _get_action_dist_from_latent(self,latent_pi):
        return self.action_dist.proba_distribution(action_logits=self.action_net(latent_pi)/self.temperature)


class PerilousExplorationPolicy(ActorCriticPolicy):
    """Adds a fixed bonus to the dodge and jump logits while a perilous attack is in the observation.

    The bias is part of the policy, so PPO's log-probabilities stay consistent; the network can
    learn to cancel it. No parameters are added, so existing checkpoints load unchanged.
    """
    LOGIT_BONUS={4:3.5,9:4.5}   # dodge, jump: about 5-7% each from ~0.1% in v23_final
    # Observation 7 is seconds since the boss action started / 2. Each perilous attack hits at a
    # fixed time (trace, Dec 18: 3025 at 0.6 s, 3022 at 0.7-0.8 s, 3062 at 0.9 s); evading earlier
    # is over before the blade arrives. Explore only in the 0.3 s before the typical hit.
    # 3025 is left out: it tracked side-dodges and jumps at every tick (12 of 12 hit at 0.4-0.6 s
    # over all traces); a deflect at 0.2-0.6 s is the best of the available actions.
    WINDOWS={3022:(.4,.6),3062:(.6,.8)}   # seconds after the attack starts

    def _perilous_mask(self,obs):
        from sekirogym.envs.perilous import OBS_ONEHOT_OFFSET
        from sekirogym.envs.soldier_env import GENICHIRO_ACTION_VOCAB
        if obs.ndim!=2 or obs.shape[1]!=48:return None
        seconds=obs[:,7:8]*2
        mask=torch.zeros_like(seconds)
        for attack,(low,high) in self.WINDOWS.items():
            column=OBS_ONEHOT_OFFSET+GENICHIRO_ACTION_VOCAB.index(attack)
            mask=mask+obs[:,column:column+1]*((seconds>=low-1e-3)&(seconds<=high+1e-3)).to(obs.dtype)
        return mask.clamp(max=1.)

    def _bias(self,logits):
        mask=getattr(self,'_mask',None)
        if mask is None:return logits
        bonus=torch.zeros(logits.shape[1],device=logits.device)
        for action,value in self.LOGIT_BONUS.items():bonus[action]=value
        return logits+mask.to(logits.dtype)*bonus

    def _get_action_dist_from_latent(self,latent_pi):
        return self.action_dist.proba_distribution(action_logits=self._bias(self.action_net(latent_pi)))

    def forward(self,obs,deterministic=False):
        self._mask=self._perilous_mask(obs)
        return super().forward(obs,deterministic)

    def evaluate_actions(self,obs,actions):
        self._mask=self._perilous_mask(obs)
        return super().evaluate_actions(obs,actions)

    def get_distribution(self,obs):
        self._mask=self._perilous_mask(obs)
        return super().get_distribution(obs)


class PerilousCounterPolicy(PerilousExplorationPolicy):
    """Per-attack exploration: deflect against 3025, dodge or jump against 3022 and 3062.

    Windows are in seconds since the attack started (observation 7 x 2). The tutorial env takes
    the start from its 5 ms guard thread, so an action chosen at observed t lands at about t.
    3025 hits at ~0.62 s. Probe (Dec 19, 126 trials): hit rate with no input 92%; deflect at
    real 0.30 s 93%, 0.38 s 42%, 0.45 s 54%, 0.52 s 15%, 0.60 s 100%.
    """
    # (attack, window, logit bonus per action). With +2 in the window alone, v27 kept deflecting
    # at every tick of 3025 (10-40% each, 0.1-0.7 s); early deflects are now discouraged too.
    COUNTERS=((3025,(.46,.56),{2:3.5}),
              (3025,(.15,.45),{2:-2.5}),
              (3022,(.4,.6),{4:3.5,9:4.5}),
              (3062,(.6,.8),{4:3.5,9:4.5}))

    def _perilous_mask(self,obs):
        from sekirogym.envs.perilous import OBS_ONEHOT_OFFSET
        from sekirogym.envs.soldier_env import GENICHIRO_ACTION_VOCAB
        if obs.ndim!=2 or obs.shape[1]!=48:return None
        seconds=obs[:,7:8]*2
        bonus=torch.zeros(obs.shape[0],10,dtype=obs.dtype,device=obs.device)
        for attack,(low,high),actions in self.COUNTERS:
            column=OBS_ONEHOT_OFFSET+GENICHIRO_ACTION_VOCAB.index(attack)
            active=obs[:,column:column+1]*((seconds>=low-1e-3)&(seconds<=high+1e-3)).to(obs.dtype)
            row=torch.zeros(10,dtype=obs.dtype,device=obs.device)
            for action,value in actions.items():row[action]=value
            bonus=bonus+active*row
        return bonus

    def _bias(self,logits):
        bonus=getattr(self,'_mask',None)
        return logits if bonus is None else logits+bonus.to(logits.dtype)


class LabCounterPolicy(PerilousCounterPolicy):
    """PerilousCounterPolicy plus the attack-lab responses (Dec 20, 422 scripted trials).

    3065 lands ~0.3 s: deflect at 0.25 s 0/7 hit, backstep at 0.2 s 0/6 (no input 8/8).
    3071 lands ~0.25 s: backstep at 0.2 s 0/4 (no input 4/4). 3007: jump at 0.3 s 0/8 (no input 9/9).
    Windows are about one 10 Hz tick wide so a decision falls inside each.
    """
    COUNTERS=PerilousCounterPolicy.COUNTERS+(
        (3065,(.12,.26),{2:3.0,4:2.0}),
        (3071,(.08,.22),{4:3.5}),
        (3007,(.22,.4),{9:4.0}))


def stabilize_actor(model,observations,probabilities,*,target_kl=.03,steps=16,learning_rate=2.5e-5,seed=0):
    """Restore a bounded soft prior on recorded non-grab contexts only.

    This preserves all ten action probabilities, unlike hard-action imitation.
    The critic is excluded. This is a data-specific drift constraint, not a
    global trust-region guarantee or an expert demonstration.
    """
    if len(observations)!=len(probabilities) or len(observations)<50:
        raise ValueError('Insufficient policy-prior data')
    if not np.isfinite(observations).all() or not np.isfinite(probabilities).all():
        raise ValueError('Nonfinite policy-prior data')
    if probabilities.shape!=(len(observations),10) or (probabilities<0).any() or not np.allclose(probabilities.sum(1),1,atol=1e-5):
        raise ValueError('Invalid policy probabilities')
    random=np.random.default_rng(seed)
    selected=random.choice(len(observations),min(256,len(observations)),replace=False)
    obs=torch.as_tensor(observations[selected],device=model.device)
    prior=torch.as_tensor(probabilities[selected],device=model.device)
    optimizer=model.policy.optimizer;rates=[g['lr'] for g in optimizer.param_groups]
    losses=[]
    def divergence():
        current=model.policy.get_distribution(obs).distribution.probs
        return (prior*(prior.clamp_min(1e-8).log()-current.clamp_min(1e-8).log())).sum(-1).mean()
    try:
        for group in optimizer.param_groups:group['lr']=learning_rate
        for _ in range(steps):
            optimizer.zero_grad(set_to_none=True)
            loss=divergence()
            if not torch.isfinite(loss):raise ValueError('Nonfinite policy-prior loss')
            losses.append(float(loss.detach()))
            if losses[-1]<=target_kl:break
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.policy.parameters(),.5)
            optimizer.step()
        with torch.no_grad():after=float(divergence())
    finally:
        optimizer.zero_grad(set_to_none=True)
        for group,rate in zip(optimizer.param_groups,rates):group['lr']=rate
    return dict(steps=sum(loss>target_kl for loss in losses),kl_before=losses[0],kl_after=after,
                target_kl=target_kl,within_target=after<=target_kl,learning_rate=learning_rate)
