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
def post(message):
    try:notify(message)
    except Exception as exc:print(f'[supervisor] Discord: {type(exc).__name__}',flush=True)
def kill_tree(pid):
    if alive(pid):subprocess.run(['C:/Windows/System32/taskkill.exe','/PID',str(pid),'/T','/F'],
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def metrics(folder):
    rows=[]
    if (folder/'episodes.csv').exists():
        with (folder/'episodes.csv').open(newline='') as f:rows=list(csv.DictReader(f))
    steps=0
    if (folder/'latest.zip').exists():
        try:
            with zipfile.ZipFile(folder/'latest.zip') as z:steps=json.loads(z.read('data')).get('num_timesteps',0)
        except (OSError,zipfile.BadZipFile,KeyError,ValueError):pass
    return dict(episodes=len(rows),practice_wins=sum(r['result']=='win' for r in rows),checkpoint_steps=steps)
def write_report(folder,state):
    relative=Path('docs/training_sessions')/(state['session']+'_genichiro.md')
    report=ROOT/relative;report.parent.mkdir(parents=True,exist_ok=True)
    m=metrics(folder)
    report.write_text('# Tutorial Genichiro training session\n\n'
                      +'Status: '+state['phase']+'\n\n'
                      +'Opening Ashina Reservoir encounter; one-posture-break practice only.\n'
                      +'No full combat victories are claimed.\n\n'
                      +'Started (UTC): '+state['started_utc']+'\n\n'
                      +'Stopped (UTC): '+dt.datetime.now(dt.timezone.utc).isoformat()+'\n\n'
                      +'Episodes: '+str(m['episodes'])+'\n\n'
                      +'Practice posture breaks: '+str(m['practice_wins'])+'\n\n'
                      +'Latest saved PPO timesteps: '+str(m['checkpoint_steps'])+'\n\n'
                      +'Run: runs/'+folder.name+'\n\n'
                      +'Checkpoint restored and game closed: '+str(state.get('restored',False))+'\n',encoding='utf-8')
    subprocess.run(['git','add','--',str(relative)],cwd=ROOT,check=True)
    subprocess.run(['git','commit','--only','-m','Record tutorial Genichiro unattended session','--',str(relative)],cwd=ROOT,check=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--hours',type=float,default=6)
    ap.add_argument('--run',default='ppo_genichiro_tutorial_v1')
    ap.add_argument('--adopt-pid',type=int)
    args=ap.parse_args()
    folder=ROOT/'runs'/args.run;folder.mkdir(parents=True,exist_ok=True)
    start=time.time();deadline=start+args.hours*3600
    state=dict(session=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%S'),
               started_utc=dt.datetime.now(dt.timezone.utc).isoformat(),deadline=deadline,
               phase='supervising',pid=args.adopt_pid,attempts=0,restored=False)
    state_file=folder/'supervisor.json'
    stop=folder/'STOP';pid=args.adopt_pid;failures=0
    baseline_steps=metrics(folder)['checkpoint_steps']
    k.SetThreadExecutionState(0x80000003)
    post(f'Overnight supervision active for at most {args.hours:g} hours. Run: {args.run}. '
         'Memory-only first-posture-break practice. Discord/media run separately. '
         'Automatic checkpoint recovery; stop after 3 consecutive setup failures. Local Git commits only, no push.')
    try:
        while time.time()<deadline and not stop.exists():
            if not alive(pid):
                if state['attempts'] or args.adopt_pid:
                    log=(folder/'train.log').read_text(errors='replace') if (folder/'train.log').exists() else ''
                    had_steps='LIVE policy steps are running' in log
                    failed='[train] crashed' in log or not had_steps
                    progressed=metrics(folder)['checkpoint_steps']-baseline_steps>=256
                    failures=failures+1 if failed and not progressed else 0
                    if failures>=3:
                        state['phase']='stopped_after_setup_failures'
                        post('Stopped after 3 consecutive setup failures. No success is claimed. Restoring the pre-fight checkpoint and leaving Sekiro closed.')
                        break
                    if failed:post(f'Trainer stopped; recovery attempt {failures}/3. Saved models and pre-fight checkpoint are preserved.')
                if (folder/'train.log').exists():
                    archive=folder/'logs';archive.mkdir(exist_ok=True)
                    (archive/f'train_{time.time_ns()}.log').write_bytes((folder/'train.log').read_bytes())
                    if (folder/'train.err.log').exists():
                        (archive/f'train_{time.time_ns()}.err.log').write_bytes((folder/'train.err.log').read_bytes())
                out=(folder/'train.log').open('w');err=(folder/'train.err.log').open('w')
                hours=min(1,(deadline-time.time())/3600)
                command=[sys.executable,'-u',str(ROOT/'scripts/train_ppo.py'),'--target','genichiro_tutorial',
                         '--run',args.run,'--init-from','ppo_yamauchi_2lives_v1','--hours',str(hours),
                         '--max-seconds','45','--n-steps','256','--summary-minutes','10','--audio']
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
            time.sleep(3)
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
        post(f"Run ended: {state['phase']}. Episodes: {state['episodes']}; practice posture breaks: {state['practice_wins']}; "
             f"saved PPO steps: {state['checkpoint_steps']}. Full victories are not claimed. Checkpoint restored: {state['restored']}.")
        try:write_report(folder,state)
        except Exception as exc:print(f'[supervisor] report commit failed: {exc}',flush=True)
        k.SetThreadExecutionState(0x80000000)
        print(json.dumps(state,indent=2),flush=True)
if __name__=='__main__':main()
