"""Detect deterministic disengagement without treating survival as success."""
import statistics


def assess(report, controller):
    rows=[r for r in report.get('rows',[]) if r.get('controller')==controller]
    if not report.get('completed') or not report.get('checkpoint_restored') or len(rows)<2:
        return dict(status='inconclusive',reason='Incomplete frozen-policy benchmark')
    if any(r.get('lock_fraction',0)<.95 for r in rows):
        return dict(status='inconclusive',reason='Lock-on evidence insufficient')
    engaged=statistics.mean(r.get('engaged_fraction',0) for r in rows)
    damage=statistics.mean(r.get('peak_hp_damage',0) for r in rows)
    posture=statistics.mean(r.get('peak_posture_pressure',0) for r in rows)
    lives=statistics.mean(r.get('lives_taken',0) for r in rows)
    attacks=sum(r.get('action_counts',[0]*10)[1] for r in rows)
    moving=sum(sum(r.get('action_counts',[0]*10)[5:9]) for r in rows)
    ticks=sum(sum(r.get('action_counts',[0]*10)) for r in rows)
    collapsed=lives==0 and (engaged<.5 or (damage<.01 and posture<.02))
    return dict(status='reject' if collapsed else 'engaging',engaged_fraction=engaged,
                hp_damage=damage,posture_pressure=posture,lives_taken=lives,
                attacks=attacks,movement_fraction=moving/max(1,ticks),
                reason='Insufficient engagement or boss progress' if collapsed else
                       'Engagement check passed; no real-fight improvement inferred')


def adaptation(rejections, learning_rate, entropy):
    """One bounded adjustment, then stop rather than repeating failed experiments."""
    return dict(stop=rejections>=2,learning_rate=max(learning_rate*.5,.0000125),
                entropy=max(entropy,.02))
