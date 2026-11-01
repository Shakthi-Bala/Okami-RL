"""Summarize combat events and align candidate guard events with recorded frames."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import cv2
import numpy as np
from sekirogym.control_evidence import verified_guard_blocks


def analyze(folder):
    summaries=[];events=[]
    for path in sorted(folder.glob('*_trace.jsonl')):
        rows=[json.loads(line) for line in path.read_text().splitlines()]
        groups={}
        segment=0;previous=None
        for row in rows:
            if previous is None or row['episode']!=previous['episode'] or row['tick']<=previous['tick']:
                segment+=1
            groups.setdefault(row.get('episode_id',f'legacy_{segment}'),[]).append(row)
            previous=row
        for episode_id,samples in groups.items():
            episode=samples[0]['episode']
            blocks=verified_guard_blocks(samples)
            row_by_tick={r['tick']:r for r in samples}
            for block in blocks:
                events.append(dict(block,wall_time=row_by_tick[block['tick']]['wall_time'],episode=episode,
                                   episode_id=episode_id,trace=path.name))
            health=[samples[0]['before']['player']['hp']]+[r['player']['hp'] for r in samples if r['player']]
            summaries.append(dict(trace=path.name,episode=episode,episode_id=episode_id,ticks=len(samples),
                guard_overrides=sum(r['guard_override'] for r in samples),verified_guard_blocks=len(blocks),
                hp_lost=sum(max(0,a-b) for a,b in zip(health,health[1:]))))
    review=[]
    for event in events[:6]:
        for clip in sorted(folder.glob('episode_*/fight.mp4')):
            timing=clip.with_suffix('.times.npy')
            if not timing.exists():continue
            times=np.load(timing)
            if not len(times) or not times[0]<=event['wall_time']<=times[-1]:continue
            capture=cv2.VideoCapture(str(clip))
            for offset in (-.1,0,.1):
                index=int(np.argmin(abs(times-event['wall_time']-offset)))
                capture.set(cv2.CAP_PROP_POS_FRAMES,index);ok,frame=capture.read()
                if ok:
                    frame=cv2.resize(frame,(480,270))
                    cv2.putText(frame,f"episode {event['episode']} tick {event['tick']} {offset:+.1f}s",
                                (8,22),cv2.FONT_HERSHEY_SIMPLEX,.55,(255,255,255),1)
                    review.append(frame)
            capture.release();break
    if review:
        while len(review)%3:review.append(np.zeros_like(review[0]))
        grid=np.vstack([np.hstack(review[n:n+3]) for n in range(0,len(review),3)])
        cv2.imwrite(str(folder/'guard_event_review.jpg'),grid)
    report=dict(episodes=summaries,guard_events=events,
                limitation='Telemetry guard-block candidates with nearby video frames; not automatic proof of perfect deflections')
    (folder/'diagnostic_summary.json').write_text(json.dumps(report,indent=2))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path);args=parser.parse_args()
    report=analyze(args.folder)
    print(json.dumps(dict(episodes=report['episodes'],guard_event_count=len(report['guard_events'])),indent=2))
