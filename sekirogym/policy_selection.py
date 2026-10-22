"""Conservative decisions from small, explicitly provisional practice benchmarks."""
import statistics


def summary(rows,controller):
    rows=[r for r in rows if r['controller']==controller]
    if len(rows)<2 or any(r.get('lock_fraction',0)<.95 for r in rows):return None
    return dict(episodes=len(rows),life_rate=statistics.mean(r.get('lives_taken',0) for r in rows),
                pressure=statistics.mean(r['peak_hp_damage']+.5*r['peak_posture_pressure'] for r in rows))


def decision(champion,candidate):
    if champion is None or candidate is None:return 'inconclusive'
    if candidate['life_rate']>champion['life_rate']:return 'promote'
    if candidate['life_rate']<champion['life_rate']:return 'rollback'
    margin=max(.015,.1*champion['pressure'])
    if candidate['pressure']>champion['pressure']+margin:return 'promote'
    if candidate['pressure']<champion['pressure']-max(.03,.25*champion['pressure']):return 'rollback'
    return 'retain'
