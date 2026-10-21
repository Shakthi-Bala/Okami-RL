"""Transfer old policies without retaining incompatible action-ID input weights."""
import torch


def adapt_action_vocabulary(model,vocabulary,legacy_vocabulary):
    old=tuple(getattr(model,'sekiro_action_vocab',legacy_vocabulary))
    new=tuple(vocabulary)
    if len(new)!=len(old):raise ValueError('Vocabulary transfer must preserve observation size')
    changed=old!=new
    if changed:
        start,end=9,9+len(new)+2
        with torch.no_grad():
            for net in (model.policy.mlp_extractor.policy_net,model.policy.mlp_extractor.value_net):
                layer=next(layer for layer in net if isinstance(layer,torch.nn.Linear))
                if layer.in_features!=48:raise ValueError('Expected the existing 48-feature policy')
                layer.weight[:,start:end].zero_()
                for value in model.policy.optimizer.state.get(layer.weight,{}).values():
                    if isinstance(value,torch.Tensor) and value.shape==layer.weight.shape:
                        value[:,start:end].zero_()
    model.sekiro_action_vocab=list(new)
    return changed
