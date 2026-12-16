"""Measure how far trained policies drift from a reference on a fixed set of real-fight contexts.

    python scripts/policy_drift.py REFERENCE.zip CANDIDATE.zip [CANDIDATE.zip ...]
        [--contexts runs/genichiro_threat_20261104/temperature_15/prior.npz]

Reports, per candidate: mean KL(reference || candidate), policy entropy, and the share of contexts
where the deterministic (argmax) action changed, with the most common flips. Deterministic checks
and real evaluations use argmax, so a candidate can change many decisions while its sampled
distribution barely moves (Dec 16: KL 0.008 flipped 10-11% of argmax actions, mostly toward idle).
Contexts wider than the model input are truncated (e.g. the 49th grab flag for 48-input policies).
"""
import argparse
import collections

import numpy as np
import torch
from stable_baselines3 import PPO

ACTIONS = ("idle", "attack", "deflect", "guard", "dodge", "forward", "back", "left", "right", "jump")


def action_probs(path, contexts):
    model = PPO.load(path, device="cpu")
    width = model.observation_space.shape[0]
    obs = torch.tensor(contexts[:, :width], dtype=torch.float32)
    with torch.no_grad():
        return model.policy.get_distribution(obs).distribution.probs.numpy()


def entropy(p):
    return float((-(p * np.log(p + 1e-9)).sum(1)).mean())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reference")
    ap.add_argument("candidates", nargs="+")
    ap.add_argument("--contexts", default="runs/genichiro_threat_20261104/temperature_15/prior.npz")
    args = ap.parse_args()
    contexts = np.load(args.contexts)["obs"]
    ref = action_probs(args.reference, contexts)
    print(f"reference {args.reference}: {len(contexts)} contexts, entropy {entropy(ref):.3f}")
    for path in args.candidates:
        cand = action_probs(path, contexts)
        kl = (ref * (np.log(ref + 1e-9) - np.log(cand + 1e-9))).sum(1).mean()
        flips = ref.argmax(1) != cand.argmax(1)
        common = collections.Counter(f"{ACTIONS[a]}->{ACTIONS[b]}"
                                     for a, b in zip(ref.argmax(1)[flips], cand.argmax(1)[flips])).most_common(5)
        print(f"{path}: entropy {entropy(cand):.3f}, KL {kl:.4f}, argmax flips {flips.mean():.1%} {common}")


if __name__ == "__main__":
    main()
