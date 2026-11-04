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
