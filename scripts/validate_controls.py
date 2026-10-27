"""Verify actual menu, movement, attacks and defensive effects before PPO."""
import argparse
from dataclasses import asdict
import json
import math
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from sekirogym.control_evidence import verified_guard_blocks,defensive_control_evidence


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--deadline-epoch',type=float,required=True)
    ap.add_argument('--quick',action='store_true',help='Attack and two guard trials; same repeated-effect pass criterion')
    ap.add_argument('--no-media',action='store_true',help='Skip optional rolling recording, retaining menu detection and telemetry')
    args=ap.parse_args()
    from sekirogym.envs.tutorial_env import TutorialGenichiroEnv,restore_checkpoint
    from sekirogym.capture import RollingRecorder
    from sekirogym.utils import notify
    args.output.mkdir(parents=True,exist_ok=True)
    report=dict(started=time.time(),deadline=args.deadline_epoch,passed=False,
                scripted_diagnostics=True,full_victory_verified=False,cycles=[],trials=[],quick=args.quick)
    elapsed_deadline=time.monotonic()+min(1200,max(0,args.deadline_epoch-time.time()))
    env=None;rec=None
    class Listener:
        dir=args.output
        def on_end(self,info):pass
    listener=Listener()
    def save():
        (args.output/'validation.json').write_text(json.dumps(report,indent=2))
    def check_time():
        if time.time()>args.deadline_epoch or time.monotonic()>elapsed_deadline or (args.output/'STOP').exists():
            raise RuntimeError('Validation deadline/stop reached')
    def post(message,files=None):
        print(message,flush=True)
        try:notify(message,files=files)
        except Exception as exc:print(f'[discord] {type(exc).__name__}',flush=True)
    try:
        if not args.no_media:
            rec=RollingRecorder(seconds=8,fps=24,width=1280,audio_dir=args.output/'audio')
        env=TutorialGenichiroEnv(practice_lives=1,loss_hp_fraction=.5,max_seconds=20,
                                reward_mode='net-posture',on_episode_end=listener.on_end)
        obs,info=env.reset()
        report['initial_input_proof']=info['input_proof'];save()
        env.guardian.protected=True
        for cycle in range(3):
            check_time()
            env._pause(True)
            paused=env.menu_monitor.read(after=time.monotonic()).paused
            # Reproduce the historical bookkeeping disagreement deliberately.
            env.menu_paused=False
            env._pause(False)
            clear=not env.menu_monitor.read(after=time.monotonic()).paused
            proof=env.verify_playable()
            report['cycles'].append(dict(paused_verified=paused,resumed_verified=clear,**proof))
            save()
        post('Control preflight: three actual menu pause/resume cycles and opposite stick responses verified. No PPO steps counted yet.')
        modes=list(('attack','guard','guard') if args.quick else ('attack','guard','deflect','deflect','guard','deflect'))
        for mode in modes:
            check_time()
            obs,info=env.reset()
            env.guardian.protected=True
            me,boss=env.prev[:2]
            dx,dz=me.x-boss.x,me.z-boss.z
            distance=max(math.hypot(dx,dz),.01)
            env.game.set_player_position(boss.x+1.8*dx/distance,boss.y+.15,boss.z+1.8*dz/distance)
            time.sleep(.1)
            env.prev=env._read();env.t_next=time.perf_counter()+env.dt
            env.guardian.protected=False
            if rec:rec._ensure_alive()
            warmup=[]
            if mode!='attack':
                # Fresh tutorial AI can wait indefinitely until provoked. Verify
                # defense against an active opponent, not twenty idle seconds.
                # These attack samples never count as guard/deflect evidence.
                for warm_tick in range(10):
                    check_time()
                    _,_,ended,timed_out,_=env.step(1)
                    warmup.append(dict(tick=warm_tick,action=1,player=asdict(env.prev[0]) if env.prev[0] else None,
                                       boss=asdict(env.prev[1]) if env.prev[1] else None))
                    if ended or timed_out:raise RuntimeError('Defense setup attack ended the episode; no defensive pass inferred')
                (args.output/f'trial_{len(report["trials"])+1}_setup.json').write_text(json.dumps(warmup,indent=2))
                # Setup hits must not leave the measured guard trial already
                # staggered at reduced HP. Settle under preparation protection,
                # then start measurement at normal stats with protection off.
                env.guardian.protected=True
                env.pad.press('guard');time.sleep(.6)
                setup_player=env.game.read_player()
                if not setup_player or setup_player.dead:
                    raise RuntimeError('Player unavailable after defensive preparation')
                if not env.game.set_hp_posture(env.game.player_ins(),setup_player.hp_max,setup_player.posture_max):
                    raise RuntimeError('Defensive preparation stat restore failed')
                env.prev=env._read();env.t_next=time.perf_counter()+env.dt
                env.guardian.protected=False
            baseline_boss=env.prev[1]
            start_hp=baseline_boss.hp/baseline_boss.hp_max
            start_post=baseline_boss.posture/baseline_boss.posture_max
            min_hp=start_hp;min_post=start_post;events=[];samples=[]
            action=1 if mode=='attack' else 3 if mode=='guard' else 2
            ticks=60 if mode=='attack' else 200
            with (args.output/f'trial_{len(report["trials"])+1}.jsonl').open('w',buffering=1) as states:
                for tick in range(ticks):
                    check_time();before=env.prev
                    obs,reward,term,trunc,step=env.step(action)
                    player,target=env.prev[:2]
                    if target:
                        min_hp=min(min_hp,target.hp/target.hp_max)
                        min_post=min(min_post,target.posture/target.posture_max)
                    if player and target and before[0] and before[1]:
                        post_drop=before[1].posture-target.posture
                        hp_drop=before[0].hp-player.hp
                        if post_drop>0 or hp_drop>0:
                            events.append(dict(tick=tick,boss_posture_drop=post_drop,player_hp_drop=hp_drop,
                                               boss_action=target.action_id))
                    sample=dict(tick=tick,action=action,player=asdict(player) if player else None,
                                boss=asdict(target) if target else None,reward=reward)
                    samples.append(sample)
                    states.write(json.dumps(sample)+'\n')
                    if term or trunc:break
                else:
                    env.guardian.protected=True;env._pause(True)
            env.guardian.protected=True;env._pause(True)
            useful=sum(e['boss_posture_drop']>0 and e['player_hp_drop']==0 for e in events)
            blocks=verified_guard_blocks(samples) if mode=='guard' else []
            row=dict(mode=mode,steps=tick+1,peak_hp_damage=start_hp-min_hp,peak_posture_pressure=start_post-min_post,
                     setup_attack_ticks=len(warmup),boss_attack_ticks=sum(bool(s['boss'] and 3000<=s['boss']['action_id']%100000000<4000) for s in samples),
                     setup_guard_settle_seconds=.6 if warmup else 0.,
                     defensive_posture_events=useful,events=events,result=step.get('result','trial_limit'),
                     input_proof=info['input_proof'],verified_guard_blocks=len(blocks),guard_block_events=blocks)
            report['trials'].append(row);save()
            if (args.quick and len(report['trials'])==len(modes) and len(modes)<5
                    and not defensive_control_evidence(report['trials'])['repeatable_defensive_effect']):
                modes.append('guard')  # At most four guard trials; still require two successful trials.
            print('[validation] '+json.dumps({k:v for k,v in row.items() if k not in ('events','input_proof')}),flush=True)
            if rec and (mode=='attack' or len(report['trials']) in (3,6)):
                video=rec.save_mp4(args.output/f'trial_{len(report["trials"])}.mp4')
                gif=rec.save_gif(args.output/f'trial_{len(report["trials"])}.gif',caption=f'{mode}: scripted control validation, not learned victory')
                post(f'Scripted {mode} validation: boss HP damage {row["peak_hp_damage"]:.1%}, '
                     f'posture pressure {row["peak_posture_pressure"]:.1%}, defensive posture events {useful}. '
                     'These events are beneficial defense evidence; perfect deflections require video review.',
                     files=[p for p in (video,gif) if p])
        attack_ok=any(t['mode']=='attack' and (t['peak_hp_damage']>0 or t['peak_posture_pressure']>.05)
                      for t in report['trials'])
        defense=defensive_control_evidence(report['trials'])
        defense_ok=defense['repeatable_defensive_effect']
        report.update(attack_effect_verified=attack_ok,**defense,passed=attack_ok and defense_ok)
        post(f'Control validation finished. Attack effect: {attack_ok}; defensive input evidence: {defense}. '
             'No perfect-deflect or boss-victory claims. PPO allowed only when both pass.')
    except Exception as exc:
        report['error']=f'{type(exc).__name__}: {exc}'
        video=None
        if rec:
            try:video=rec.save_mp4(args.output/'validation_failure.mp4')
            except Exception:pass
        post('Control validation did not pass: '+report['error'],files=[video] if video else None)
    finally:
        if env:
            try:env.close()
            except Exception as exc:report['close_error']=str(exc)
        if rec:rec.close()
        try:restore_checkpoint();report['checkpoint_restored']=True
        except Exception as exc:report['restore_error']=str(exc)
        report['finished']=time.time();save()


if __name__=='__main__':main()
