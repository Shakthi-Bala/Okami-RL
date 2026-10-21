"""Bounded unattended training, crash recovery, Discord status, and a local Git report."""
import argparse
import csv
import ctypes
import ctypes.wintypes as wt
import datetime as dt
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from sekirogym.utils import notify
from sekirogym.envs.tutorial_env import restore_checkpoint

k=ctypes.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];k.OpenProcess.restype=wt.HANDLE
k.GetExitCodeProcess.argtypes=[wt.HANDLE,ctypes.POINTER(wt.DWORD)]
k.CloseHandle.argtypes=[wt.HANDLE]
def alive(pid):
    if not pid:return False
    handle=k.OpenProcess(0x1000,False,pid)
    if not handle:return False
    code=wt.DWORD()
    try:return bool(k.GetExitCodeProcess(handle,ctypes.byref(code))) and code.value==259
    finally:k.CloseHandle(handle)
def post(message,files=None):
    try:notify(message,files=files)
    except Exception as exc:print(f'[supervisor] Discord: {type(exc).__name__}',flush=True)
def kill_tree(pid):
    if alive(pid):subprocess.run(['C:/Windows/System32/taskkill.exe','/PID',str(pid),'/T','/F'],
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def metrics(folder):
    rows=[]
    if (folder/'episodes.csv').exists():
        # Read complete records even if a worker died before flushing its header.
        with (folder/'episodes.csv').open(newline='') as f:
            rows=[r for r in csv.reader(f) if len(r)>=9 and r[0]!='time']
    steps=0
    if (folder/'latest.zip').exists():
        try:
            with zipfile.ZipFile(folder/'latest.zip') as z:steps=json.loads(z.read('data')).get('num_timesteps',0)
        except (OSError,zipfile.BadZipFile,KeyError,ValueError):pass
    return dict(episodes=len(rows),practice_wins=sum(r[2]=='win' for r in rows),
                first_life_episodes=sum(r[8] in ('1','2') for r in rows),checkpoint_steps=steps)
def write_report(folder,state):
    relative=Path('docs/training_sessions')/(state['session']+'_genichiro.md')
    report=ROOT/relative;report.parent.mkdir(parents=True,exist_ok=True)
    m=metrics(folder)
    report.write_text('# Tutorial Genichiro training session\n\n'
                      +'Status: '+state['phase']+'\n\n'
                      +f'Opening Ashina Reservoir encounter; simulated {state.get("practice_lives",1)}-life practice.\n'
                      +'No full combat victories are claimed.\n\n'
                      +'Started (UTC): '+state['started_utc']+'\n\n'
                      +'Updated (UTC): '+dt.datetime.now(dt.timezone.utc).isoformat()+'\n\n'
                      +'Episodes: '+str(m['episodes'])+'\n\n'
                      +'Episodes reaching the first simulated life: '+str(m['first_life_episodes'])+'\n\n'
                      +'Completed simulated practice wins: '+str(m['practice_wins'])+'\n\n'
                      +'Latest saved PPO timesteps: '+str(m['checkpoint_steps'])+'\n\n'
                      +'Run: runs/'+folder.name+'\n\n'
                      +'Real evaluation: '+str(state.get('evaluation_report','not requested'))+'\n\n'
                      +'Checkpoint restored and game closed: '+str(state.get('restored',False))+'\n',encoding='utf-8')
    subprocess.run(['git','add','--',str(relative)],cwd=ROOT,check=True)
    subprocess.run(['git','commit','--only','-m','Record tutorial Genichiro unattended session','--',str(relative)],cwd=ROOT,check=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--hours',type=float,default=6)
    ap.add_argument('--run',default='ppo_genichiro_tutorial_v1')
    ap.add_argument('--adopt-pid',type=int)
    ap.add_argument('--deadline-epoch',type=float)
    ap.add_argument('--practice-lives',type=int,choices=(1,2),default=1)
    ap.add_argument('--loss-hp-fraction',type=float,default=.7)
    ap.add_argument('--max-seconds',type=float,default=45)
    ap.add_argument('--video-width',type=int,default=480)
    ap.add_argument('--video-fps',type=int,default=15)
    ap.add_argument('--full-eval',action='store_true')
    ap.add_argument('--init-checkpoint',type=Path)
    ap.add_argument('--gamma',type=float,default=.98)
    ap.add_argument('--ent-coef',type=float,default=.01)
    ap.add_argument('--learning-rate',type=float,default=3e-4)
    ap.add_argument('--n-steps',type=int,default=256)
    ap.add_argument('--recovery-cooldowns',type=int,default=0)
    args=ap.parse_args()
    folder=ROOT/'runs'/args.run;folder.mkdir(parents=True,exist_ok=True)
    start=time.time();deadline=min(start+args.hours*3600,args.deadline_epoch or float('inf'))
    training_deadline=deadline-(25*60 if args.full_eval else 0)
    state=dict(session=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%S'),
               started_utc=dt.datetime.now(dt.timezone.utc).isoformat(),deadline=deadline,
               phase='supervising',pid=args.adopt_pid,attempts=0,restored=False,
               practice_lives=args.practice_lives,training_deadline=training_deadline)
    state_file=folder/'supervisor.json'
    stop=folder/'STOP';pid=args.adopt_pid;failures=0
    baseline_steps=metrics(folder)['checkpoint_steps']
    next_report=start+3600
    cooldowns=0
    ignore_previous_failure=False
    (folder/'run_config.json').write_text(json.dumps(vars(args),default=str,indent=2))
    k.SetThreadExecutionState(0x80000003)
    post(f'Overnight supervision active for at most {args.hours:g} hours. Run: {args.run}. '
         f'Simulated {args.practice_lives}-life practice; real-fight evaluation at end: {args.full_eval}. '
         f'Video width {args.video_width}, {args.video_fps} fps; optional system-loopback audio. '
         'Automatic checkpoint recovery; stop after 3 consecutive setup failures. Local Git commits only, no push.')
    try:
        while time.time()<training_deadline and not stop.exists():
            if not alive(pid):
                if (state['attempts'] or args.adopt_pid) and not ignore_previous_failure:
                    log=(folder/'train.log').read_text(errors='replace') if (folder/'train.log').exists() else ''
                    had_steps='LIVE policy steps are running' in log
                    failed='[train] crashed' in log or not had_steps
                    progressed=metrics(folder)['checkpoint_steps']-baseline_steps>=256
                    failures=failures+1 if failed and not progressed else 0
                    if failures>=3:
                        images=sorted((folder/'diagnostics').glob('*.png'))
                        if cooldowns<args.recovery_cooldowns and time.time()+300<training_deadline:
                            cooldowns+=1
                            restore_checkpoint()
                            post(f'Fight setup failed repeatedly. Checkpoint restored; cooling down five minutes before retry {cooldowns}/{args.recovery_cooldowns}. '
                                 'Latest setup diagnostic attached when available.',files=images[-1:] or None)
                            retry_after=time.time()+300
                            state.update(phase='recovery_cooldown',cooldowns=cooldowns)
                            while time.time()<retry_after and not stop.exists():
                                state_file.write_text(json.dumps(state,indent=2));time.sleep(3)
                            failures=0;pid=None;ignore_previous_failure=True;state['phase']='supervising'
                            continue
                        state['phase']='stopped_after_setup_failures'
                        post('Stopped after repeated setup failures and the configured recovery budget. No success is claimed. '
                             'Restoring the pre-fight checkpoint and leaving Sekiro closed.',files=images[-1:] or None)
                        break
                    if failed:post(f'Trainer stopped; recovery attempt {failures}/3. Saved models and pre-fight checkpoint are preserved.')
                ignore_previous_failure=False
                if (folder/'train.log').exists():
                    archive=folder/'logs';archive.mkdir(exist_ok=True)
                    (archive/f'train_{time.time_ns()}.log').write_bytes((folder/'train.log').read_bytes())
                    if (folder/'train.err.log').exists():
                        (archive/f'train_{time.time_ns()}.err.log').write_bytes((folder/'train.err.log').read_bytes())
                out=(folder/'train.log').open('w');err=(folder/'train.err.log').open('w')
                hours=min(1,(training_deadline-time.time())/3600)
                command=[sys.executable,'-u',str(ROOT/'scripts/train_ppo.py'),'--target','genichiro_tutorial',
                         '--run',args.run,'--init-from','ppo_yamauchi_2lives_v1','--hours',str(hours),
                         '--max-seconds',str(args.max_seconds),'--n-steps',str(args.n_steps),'--summary-minutes','10','--audio',
                         '--practice-lives',str(args.practice_lives),'--loss-hp-fraction',str(args.loss_hp_fraction),
                         '--video-width',str(args.video_width),'--video-fps',str(args.video_fps),
                         '--gamma',str(args.gamma),'--ent-coef',str(args.ent_coef),'--learning-rate',str(args.learning_rate)]
                if args.init_checkpoint:command.extend(['--init-checkpoint',str(args.init_checkpoint)])
                child=subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
                out.close();err.close();pid=child.pid
                (folder/'trainer.pid').write_text(str(pid))
                state['attempts']+=1
                state['last_launch']=time.time()
                baseline_steps=metrics(folder)['checkpoint_steps']
                last_activity=time.time()
            else:
                stamps=[p.stat().st_mtime for p in (folder/'train.log',folder/'episodes.csv') if p.exists()]
                last_activity=max(stamps+[state.get('last_launch',start)])
                if time.time()-last_activity>300:
                    post('Trainer watchdog: no progress for 5 minutes; restarting from saved state.')
                    kill_tree(pid);pid=None
            state.update(pid=pid,remaining_seconds=max(0,deadline-time.time()),**metrics(folder))
            temp=state_file.with_suffix('.tmp');temp.write_text(json.dumps(state,indent=2));temp.replace(state_file)
            if time.time()>=next_report:
                try:write_report(folder,state)
                except Exception as exc:print(f'[supervisor] hourly report commit failed: {exc}',flush=True)
                next_report=time.time()+3600
            time.sleep(3)
        if args.full_eval and state['phase']=='supervising' and not stop.exists() and time.time()<deadline-120:
            (folder/'PAUSE_FOR_EVAL').touch()
            until=time.monotonic()+30
            while alive(pid) and time.monotonic()<until:time.sleep(.5)
            kill_tree(pid)
            state['phase']='evaluating'
            evaluation=folder/'full_evaluation'/state['session']
            post('Training budget finished; starting up to 3 recorded real two-life attempts with the frozen policy. '
                 'Combat memory is read-only. Both deathblows require video confirmation; no simulated win claims.')
            with (folder/'eval.log').open('w') as out,(folder/'eval.err.log').open('w') as err:
                child=subprocess.Popen([sys.executable,'-u',str(ROOT/'scripts/evaluate_tutorial_fight.py'),
                    '--run',args.run,'--attempts','3','--fight-seconds','180','--output-dir',str(evaluation)],
                    cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
                pid=child.pid
                while alive(pid) and time.time()<deadline-75 and not stop.exists():
                    state.update(pid=pid,remaining_seconds=max(0,deadline-time.time()),**metrics(folder))
                    state_file.write_text(json.dumps(state,indent=2))
                    time.sleep(3)
                if alive(pid):kill_tree(pid)
            state['evaluation_report']=str((evaluation/'evaluation.json').relative_to(ROOT))
            state['phase']='budget_complete'
        if state['phase']=='supervising':state['phase']='stopped' if stop.exists() else 'budget_complete'
    except Exception as exc:
        state['phase']='supervisor_error';state['error']=f'{type(exc).__name__}: {exc}'
        post('Supervisor stopped: '+state['error'])
    finally:
        stop.touch()
        until=time.monotonic()+30
        while alive(pid) and time.monotonic()<until:time.sleep(.5)
        kill_tree(pid)
        try:restore_checkpoint();state['restored']=True
        except Exception as exc:state['restore_error']=str(exc)
        state.update(**metrics(folder))
        state_file.write_text(json.dumps(state,indent=2))
        post(f"Run ended: {state['phase']}. Episodes: {state['episodes']}; first-life episodes: {state['first_life_episodes']}; simulated practice wins: {state['practice_wins']}; "
             f"saved PPO steps: {state['checkpoint_steps']}. Full victories are not claimed. Checkpoint restored: {state['restored']}.")
        try:write_report(folder,state)
        except Exception as exc:print(f'[supervisor] report commit failed: {exc}',flush=True)
        k.SetThreadExecutionState(0x80000000)
        print(json.dumps(state,indent=2),flush=True)
if __name__=='__main__':main()
