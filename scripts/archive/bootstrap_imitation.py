"""Create a separate, bounded self-imitation candidate from a reviewed first life."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from stable_baselines3 import PPO
from sekirogym.imitation import trajectory_dataset,actor_metrics,rehearse


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,required=True)
    ap.add_argument('--trajectory',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--end-seconds',type=float,required=True)
    args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    torch.manual_seed(20261101)
    model=PPO.load(args.source,device='cpu')
    data=trajectory_dataset(args.trajectory,end_seconds=args.end_seconds)
    obs,actions=data['obs'],data['actions'];valid=data['validation'];train=~valid
    agreement=actor_metrics(model,obs,actions)['accuracy']
    if agreement<.95:raise RuntimeError(f'Reconstructed source action agreement too low: {agreement:.3f}')
    np.savez_compressed(args.output/'demonstration.npz',**data)
    with torch.no_grad():original=model.policy.get_distribution(torch.as_tensor(obs)).distribution.probs.clone()
    report=dict(source=str(args.source),source_sha256=hashlib.sha256(args.source.read_bytes()).hexdigest(),
                trajectory=str(args.trajectory),trajectory_sha256=hashlib.sha256(args.trajectory.read_bytes()).hexdigest(),
                rows=len(obs),training_rows=int(train.sum()),validation_rows=int(valid.sum()),
                end_seconds=args.end_seconds,reconstruction_agreement=agreement,
                before=actor_metrics(model,obs[valid],actions[valid]),epochs=[],offline_only=True,
                verified_full_win=False,
                limitation='One self-generated successful first life; not a human expert or evidence of a new victory')
    best=copy.deepcopy(model.policy.state_dict());best_optimizer=copy.deepcopy(model.policy.optimizer.state_dict())
    best_loss=report['before']['nll'];best_epoch=0
    for epoch in range(1,41):
        rehearse(model,obs[train],actions[train],learning_rate=5e-5,steps=4,seed=epoch)
        with torch.no_grad():
            current=model.policy.get_distribution(torch.as_tensor(obs)).distribution.probs
            kl=float((original*(original.clamp_min(1e-8).log()-current.clamp_min(1e-8).log())).sum(-1).mean())
        metrics=actor_metrics(model,obs[valid],actions[valid]);metrics.update(epoch=epoch,source_kl=kl)
        report['epochs'].append(metrics)
        if kl>.05:break
        if metrics['nll']<best_loss:
            best_loss=metrics['nll'];best=copy.deepcopy(model.policy.state_dict())
            best_optimizer=copy.deepcopy(model.policy.optimizer.state_dict());best_epoch=epoch
    model.policy.load_state_dict(best);model.policy.optimizer.load_state_dict(best_optimizer)
    model.save(args.output/'candidate.zip')
    report.update(selected_epoch=best_epoch,selected_auxiliary_steps=best_epoch*4,
                  after=actor_metrics(model,obs[valid],actions[valid]),
                  candidate_sha256=hashlib.sha256((args.output/'candidate.zip').read_bytes()).hexdigest())
    (args.output/'imitation.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='epochs'},indent=2))


if __name__=='__main__':main()
