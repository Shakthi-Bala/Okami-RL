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


def performance_check(candidate, parent, history, *, patience=3):
    """Bound a losing plateau; small practice samples never establish real wins.

    Compare the parent in the same benchmark and retain a high-water mark across
    checks. Survival and engagement alone cannot reset the stagnation counter.
    Inconclusive checks leave history untouched.
    """
    history=dict(history)
    if candidate['status']=='inconclusive' or parent['status']=='inconclusive':
        return dict(status='inconclusive',reason='Matched practice evidence incomplete'),history
    if candidate['status']=='reject':return candidate,history
    score=lambda row: row['hp_damage']+.5*row['posture_pressure']
    baseline=score(parent)
    best=max(baseline,history.get('best_pressure',baseline))
    best_lives=max(parent['lives_taken'],history.get('best_lives',parent['lives_taken']))
    margin=max(.03,.15*best)
    lives=candidate['lives_taken'];pressure=score(candidate)
    improved=(lives>best_lives or (lives==best_lives and pressure>best+margin))
    stale=0 if improved else history.get('stale_checks',0)+1
    # Repeatedly reproducing a life success is useful even without higher peaks.
    if lives>0 and lives>=best_lives:stale=0
    rejected=stale>=patience or lives<parent['lives_taken']
    history.update(best_pressure=max(best,pressure) if improved else best,
                   best_lives=max(best_lives,lives),stale_checks=stale)
    result=dict(candidate,status='reject' if rejected else 'engaging',
                pressure=pressure,parent_pressure=baseline,improved=improved,
                stale_checks=stale,reason=(
                    'Repeated practice plateau or fewer lives than matched parent' if rejected else
                    'Provisional practice progress' if improved else
                    'No material practice gain; bounded observation continues'))
    return result,history
