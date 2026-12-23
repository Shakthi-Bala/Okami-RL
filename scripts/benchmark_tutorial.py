"""Short matched practice benchmark. Scripted controls are explicitly labeled."""
import argparse
import json
import math
from pathlib import Path
import statistics
import sys
import time
import subprocess

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def reactive_action(cur):
    me,boss,locked,_=cur
    if not me or not boss or not locked:return 3
    distance=math.hypot(me.x-boss.x,me.z-boss.z)
    if boss.attacking and distance<5:return 2
    return 5 if distance>2 else 1


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--checkpoint',type=Path,action='append',default=[])
    ap.add_argument('--episodes',type=int,default=2)
    ap.add_argument('--seconds',type=float,default=30)
    ap.add_argument('--loss-hp-fraction',type=float,default=.35)
    ap.add_argument('--reward-mode',choices=('legacy','net-posture','engagement'),default='legacy')
    ap.add_argument('--no-media',action='store_true',help='Do not wait for optional encoding during health checks')
    ap.add_argument('--stochastic',action='store_true')
    ap.add_argument('--seed',type=int,default=20261028)
    ap.add_argument('--deadline-epoch',type=float,required=True)
    ap.add_argument('--no-scripted',action='store_true')
    ap.add_argument('--trace',action='store_true',help='Timestamped pre/post state and submitted buttons')
    ap.add_argument('--full-clips',action='store_true',help='Full silent diagnostic clips with per-frame wall timestamps')
    args=ap.parse_args()
    if not 0<=args.loss_hp_fraction<1:ap.error('loss-hp-fraction must be in [0,1)')
    from stable_baselines3 import PPO
    import numpy as np
    from sekirogym.envs.tutorial_env import TutorialGenichiroEnv,restore_checkpoint
    from sekirogym.envs.soldier_env import ACTION_VOCAB,GENICHIRO_ACTION_VOCAB
    from sekirogym.capture import RollingRecorder
    from sekirogym.utils import notify
    args.output.mkdir(parents=True,exist_ok=True)
    rows=[];env=None;rec=None;capture=None;capture_stop=None;demo_obs=[];demo_actions=[]
    report=dict(practice_only=True,full_victory_verified=False,rows=rows,
                seconds=args.seconds,loss_hp_fraction=args.loss_hp_fraction,reward_mode=args.reward_mode,
                deterministic=not args.stochastic,policy_seed=args.seed if args.stochastic else None)
    class Listener:
        dir=args.output
        def on_end(self,info):pass
    listener=Listener()
    try:
        if not args.no_media:
            rec=RollingRecorder(seconds=8,fps=24,width=1280,audio_dir=args.output/'audio')
        env=TutorialGenichiroEnv(practice_lives=1,loss_hp_fraction=args.loss_hp_fraction,
                                reward_mode=args.reward_mode,max_seconds=args.seconds,
                                on_episode_end=listener.on_end)
        controllers=[(str(p),PPO.load(p,device='cpu')) for p in args.checkpoint]
        reflexes=None
        if any(getattr(m,'sekiro_reflexes',False) for _,m in controllers):
            from sekirogym.reflexes import Reflexes
            reflexes=Reflexes(env)
        if not args.no_scripted:controllers += [('scripted_guard',None),('scripted_reactive',None)]
        for label,model in controllers:
            from sekirogym.observation_history import configure_history
            configure_history(env,int(getattr(model,'sekiro_history_length',1)),bool(getattr(model,'sekiro_grab_feature',False)))
            env.optimizer_pause='process' if getattr(model,'sekiro_grab_feature',False) else 'menu'
            env.action_vocab=tuple(getattr(model,'sekiro_action_vocab',ACTION_VOCAB)) if model else GENICHIRO_ACTION_VOCAB
            env.guard_support=bool(getattr(model,'sekiro_guard_support',False))
            env.deflect_hold=bool(getattr(model,'sekiro_deflect_hold',False))
            env.side_dodge=bool(getattr(model,'sekiro_side_dodge',False))
            env.backstep_attacks=tuple(getattr(model,'sekiro_backstep_attacks',()))
            env.guard_mode=getattr(model,'sekiro_guard_mode','idle')
            env.diagnostics_path=args.output/f'controller_{len(rows)+1}_trace.jsonl' if args.trace else None
            env.pad.trace_enabled=args.trace
            for episode in range(args.episodes):
                if model and args.stochastic:model.set_random_seed(args.seed+episode)
                if time.time()>args.deadline_epoch or env.stop_file.exists():
                    raise RuntimeError('Benchmark time limit / stop reached')
                obs,_=env.reset()
                if args.full_clips:
                    env.guardian.protected=True;env._pause(True)
                    clip_dir=args.output/f'episode_{len(rows)+1}';clip_dir.mkdir(exist_ok=True)
                    capture_stop=clip_dir/'STOP';ready=clip_dir/'READY'
                    capture_log=(clip_dir/'capture.log').open('w')
                    capture=subprocess.Popen([sys.executable,'-u',str(ROOT/'scripts/capture_video.py'),
                        str(clip_dir/'fight.mp4'),str(capture_stop),'30',str(ready)],cwd=ROOT,
                        stdout=capture_log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
                    capture_log.close();until=time.monotonic()+20
                    while not ready.exists() and time.monotonic()<until and capture.poll() is None:time.sleep(.1)
                    if not ready.exists():raise RuntimeError('Diagnostic recording failed before combat release')
                    env._pause(False)
                    env.guardian.protected=False
                    env.observation_history.clear()
                    env.prev=env._read();obs=env._obs(env.prev)
                    env.ep_start=time.time();env.t_next=time.perf_counter()+env.dt
                if rec:rec._ensure_alive()
                if reflexes and getattr(model,'sekiro_reflexes',False):reflexes.enabled.set()
                min_hp=min_post=1.
                while True:
                    if time.time()>args.deadline_epoch or env.stop_file.exists():
                        raise RuntimeError('Benchmark time limit / stop reached')
                    if model:action=int(model.predict(obs,deterministic=not args.stochastic)[0])
                    elif label=='scripted_guard':action=3
                    else:
                        action=reactive_action(env.prev)
                        demo_obs.append(obs.copy());demo_actions.append(action)
                    obs,reward,term,trunc,info=env.step(action)
                    boss=env.prev[1]
                    if boss:
                        min_hp=min(min_hp,boss.hp/boss.hp_max)
                        min_post=min(min_post,boss.posture/boss.posture_max)
                    if term or trunc:break
                if reflexes:reflexes.enabled.clear()
                if capture:
                    capture_stop.touch()
                    try:capture.wait(timeout=15)
                    except subprocess.TimeoutExpired:capture.terminate();capture.wait(timeout=5)
                    capture=None
                row=dict(info,controller=label,reflexes=bool(getattr(model,'sekiro_reflexes',False)),benchmark_episode=episode+1,
                         deterministic=not args.stochastic,policy_seed=args.seed+episode if args.stochastic else None,
                         peak_hp_damage=1-min_hp,peak_posture_pressure=1-min_post)
                rows.append(row)
                (args.output/'benchmark.json').write_text(json.dumps(report,indent=2))
                print('[benchmark] '+json.dumps({k:row[k] for k in ('controller','result','ep_seconds','lives_taken','peak_hp_damage','peak_posture_pressure')}),flush=True)
            clip=rec.save_mp4(args.output/f'controller_{len(rows)}.mp4') if rec else None
            gif=rec.save_gif(args.output/f'controller_{len(rows)}.gif',caption=label.split('\\')[-1]+' - practice benchmark') if rec else None
            last=[r for r in rows if r['controller']==label]
            try:
                notify(f'Practice benchmark: {label}; '+
                       f"mean peak HP damage {statistics.mean(r['peak_hp_damage'] for r in last):.1%}, "+
                       f"mean peak posture pressure {statistics.mean(r['peak_posture_pressure'] for r in last):.1%}. "+
                       'Scripted controls are diagnostic baselines, not learned-policy wins.',
                       files=[x for x in (clip,gif) if x])
                print(f'[benchmark] Discord update delivered ({len([x for x in (clip,gif) if x])} attachments)',flush=True)
            except Exception as exc:print(f'[benchmark] Discord failed: {type(exc).__name__}',flush=True)
        report['completed']=True
    except Exception as exc:
        report['error']=f'{type(exc).__name__}: {exc}'
        raise
    finally:
        if capture:
            capture_stop.touch()
            try:capture.wait(timeout=15)
            except subprocess.TimeoutExpired:capture.terminate();capture.wait(timeout=5)
        if env:env.close()
        if rec:rec.close()
        restore_checkpoint()
        report['checkpoint_restored']=True
        (args.output/'benchmark.json').write_text(json.dumps(report,indent=2))
        if demo_obs:np.savez_compressed(args.output/'scripted_reactive_demos.npz',obs=demo_obs,actions=demo_actions)


if __name__=='__main__':main()
