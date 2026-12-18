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
    # Observation 7 is seconds since the boss action started / 2. Only evasions in the first
    # 0.3 s avoided perilous attacks in practice; later ones were hit and taught "evading is bad".
    EARLY_TIMER=.15

    def _perilous_mask(self,obs):
        from sekirogym.envs.perilous import perilous_obs_indices
        from sekirogym.envs.soldier_env import GENICHIRO_ACTION_VOCAB
        if obs.ndim!=2 or obs.shape[1]!=48:return None
        perilous=obs[:,perilous_obs_indices(GENICHIRO_ACTION_VOCAB)].sum(1,keepdim=True).clamp(max=1.)
        return perilous*(obs[:,7:8]<=self.EARLY_TIMER).to(obs.dtype)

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
