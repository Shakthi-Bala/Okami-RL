"""Measured defensive-input evidence, separate from policy skill or victory."""


def verified_guard_blocks(samples):
    """Require posture cost and no HP loss through the next three 10 Hz ticks."""
    events=[]
    for index in range(1,len(samples)-3):
        before,current=samples[index-1],samples[index]
        previous,player,boss=before.get('player'),current.get('player'),current.get('boss')
        if current.get('action')!=3 or not previous or not player or not boss:continue
        if not 3000<=boss['action_id']%100_000_000<4000:continue
        spent=previous['posture']-player['posture']
        if spent<=0 or previous['hp']<=0:continue
        window=samples[index:index+4]
        if not all(row.get('player') and row['player']['hp']>=previous['hp'] for row in window):continue
        tick=current['tick']
        if events and tick-events[-1]['tick']<3:continue
        events.append(dict(tick=tick,posture_spent=spent,hp=previous['hp'],boss_action=boss['action_id']))
    return events


def defensive_control_evidence(trials):
    deflect=sum(row['mode']=='deflect' and row.get('defensive_posture_events',0)>0 for row in trials)
    guard=sum(row['mode']=='guard' and row.get('verified_guard_blocks',0)>0 for row in trials)
    return dict(repeatable_defensive_effect=deflect>=2 or guard>=2,
                deflect_trials_with_effects=deflect,guard_trials_with_blocks=guard)
