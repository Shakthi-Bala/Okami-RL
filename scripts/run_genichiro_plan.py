"""Run two explicit bounded experiments sequentially under one hard cutoff."""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.supervise_tutorial import kill_tree,post
from sekirogym.envs.tutorial_env import restore_checkpoint
from sekirogym.checkpoint_archive import archive_policy


def schedule(now,deadline):
    if deadline-now<2*3600:raise ValueError('Plan requires at least two hours')
    return [dict(run='ppo_genichiro_threat_v17',temperature='15',
                 deadline=min(now+3*3600,deadline-90*60)),
            dict(run='ppo_genichiro_threat_v18',temperature='20',deadline=deadline)]


def assert_no_controller():
    command="Get-CimInstance Win32_Process -Filter \"Name = 'python3.13.exe'\" -ErrorAction Stop | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    result=subprocess.run(['C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe',
                           '-NoProfile','-Command',command],capture_output=True,text=True,check=True)
    rows=json.loads(result.stdout) if result.stdout.strip() else []
    if isinstance(rows,dict):rows=[rows]
    names=('train_ppo.py','supervise_tutorial.py','benchmark_tutorial.py','evaluate_tutorial_fight.py')
    active=[row['ProcessId'] for row in rows if any(name in (row.get('CommandLine') or '') for name in names)]
    if active:raise RuntimeError(f'Existing controller processes: {active}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deadline-epoch',type=float,required=True)
    parser.add_argument('--folder',type=Path,required=True)
    args=parser.parse_args()
    folder=args.folder;folder.mkdir(parents=True,exist_ok=True)
    stages=schedule(time.time(),args.deadline_epoch)
    stop=folder/'STOP_PLAN';state=dict(deadline=args.deadline_epoch,phase='starting',stages=[],restored=False)
    started=time.monotonic();duration=args.deadline_epoch-time.time();child=None
    def bounded():return time.time()<args.deadline_epoch-75 and time.monotonic()-started<duration-75 and not stop.exists()
    try:
        for number,stage in enumerate(stages,1):
            if not bounded() or time.time()+45*60>=stage['deadline']:break
            assert_no_controller();restore_checkpoint()
            run=ROOT/'runs'/stage['run'];run.mkdir(exist_ok=False)
            source=folder/f"temperature_{stage['temperature']}"/'seed.zip'
            # Retain demonstrated practice progress if stage one found a life;
            # otherwise the fallback explores from its independently preserved seed.
            champion=ROOT/'runs'/stages[0]['run']/'practice_champion.zip'
            if number==2 and champion.exists():source=champion
            initial=run/'initial_policy.zip';shutil.copy2(source,initial)
            if initial.read_bytes()!=source.read_bytes():raise RuntimeError('Initial checkpoint copy mismatch')
            prior=folder/f"temperature_{stage['temperature']}"/'prior.npz'
            # A resumed champion retains its temperature; match the corresponding
            # fixed teacher probabilities rather than changing controller semantics.
            if number==2 and source==champion:prior=folder/'temperature_15'/'prior.npz'
            lineage=archive_policy(initial,ROOT/'runs/daily_checkpoints',role='parent',run=run.name,date='2026-11-04')
            (run/'plan_lineage.json').write_text(json.dumps(dict(source=str(source),archive=lineage,prior=str(prior)),indent=2))
            command=[sys.executable,'-u',str(ROOT/'scripts/supervise_tutorial.py'),'--run',run.name,
                     '--hours','10','--deadline-epoch',str(stage['deadline']),'--practice-lives','1',
                     '--loss-hp-fraction','.35','--max-seconds','90','--video-width','1280','--video-fps','24',
                     '--full-eval','--init-checkpoint',str(initial),'--gamma','.995','--ent-coef','.01',
                     '--learning-rate','.0000125','--n-steps','256','--reward-mode','engagement',
                     '--adaptive-engagement','--performance-gate','--push-commits','--history-length','1',
                     '--optimizer-pause','process','--grab-feature','--prior-data',str(prior),
                     '--eval-reserve-minutes','45' if number==2 else '30',
                     '--evaluation-reference',str(ROOT/'runs/ppo_genichiro_verified_v7/latest.zip'),
                     '--engagement-check-seconds','60','--protected-reference',str(initial),
                     '--chunk-minutes','25','--session-date','2026-11-04','--compare-parent']
            post(f'Experiment {number}/2 starting: {run.name}. Grab feature + softened exploration + soft policy prior. '
                 'No scripted combat assistance. A rejected first experiment advances to the preconfigured fallback; '
                 'both may end early if they fail. Global hard stop: November 4, 8 AM Eastern.')
            with (run/'supervisor.log').open('w') as out,(run/'supervisor.err.log').open('w') as err:
                child=subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
                state.update(phase='running',stage=number,run=run.name,supervisor_pid=child.pid)
                while child.poll() is None and bounded() and time.time()<stage['deadline']-60:
                    (folder/'plan.json').write_text(json.dumps(state,indent=2));time.sleep(3)
                if child.poll() is None:
                    (run/'STOP').touch()
                    try:child.wait(timeout=20)
                    except subprocess.TimeoutExpired:kill_tree(child.pid)
            restore_checkpoint();assert_no_controller()
            child_state=json.loads((run/'supervisor.json').read_text()) if (run/'supervisor.json').exists() else {}
            state['stages'].append(dict(run=run.name,phase=child_state.get('phase','unknown'),
                reason=child_state.get('training_stopped_reason'),steps=child_state.get('checkpoint_steps',0),
                first_lives=child_state.get('first_life_episodes',0),evaluation=child_state.get('evaluation_report')))
            if child.returncode not in (0,None):raise RuntimeError('Supervisor failed; no automatic second controller')
        state['phase']='stopped' if stop.exists() else 'deadline_reached' if not bounded() else 'stages_exhausted'
    except Exception as exc:
        state.update(phase='plan_error',error=f'{type(exc).__name__}: {exc}')
        post('Experiment plan stopped: '+state['error'])
    finally:
        if child and child.poll() is None:kill_tree(child.pid)
        try:restore_checkpoint();state['restored']=True
        except Exception as exc:state['restore_error']=str(exc)
        state['finished_epoch']=time.time()
        (folder/'plan.json').write_text(json.dumps(state,indent=2))
        post('Genichiro experiment plan ended: '+state['phase']+'. '+json.dumps(state['stages'])+
             f". Save restored: {state['restored']}. No automatic full-win claim.")


if __name__=='__main__':main()
