"""Bounded validation-first session; never launch PPO after a failed control gate."""
import argparse
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.supervise_tutorial import kill_tree,post,repo_relative
from sekirogym.envs.tutorial_env import restore_checkpoint


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--run',required=True)
    ap.add_argument('--deadline-epoch',type=float,required=True)
    ap.add_argument('--init-checkpoint',type=Path,required=True,
                    help='Explicit parent policy for continuation; do not silently fall back to an old seed')
    ap.add_argument('--loss-hp-fraction',type=float,default=.35)
    ap.add_argument('--max-seconds',type=float,default=60)
    args=ap.parse_args()
    if not 0<=args.loss_hp_fraction<1:ap.error('loss-hp-fraction must be in [0,1)')
    if args.max_seconds<=0:ap.error('max-seconds must be positive')
    if not args.init_checkpoint.is_file():ap.error('Initial policy checkpoint does not exist')
    folder=ROOT/'runs'/args.run;folder.mkdir(parents=True,exist_ok=True)
    stop=folder/'STOP';child=None
    state=dict(session=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%S'),
               started_utc=dt.datetime.now(dt.timezone.utc).isoformat(),deadline=args.deadline_epoch,
               phase='validating',restored=False,initial_checkpoint=str(args.init_checkpoint),
               loss_hp_fraction=args.loss_hp_fraction,max_seconds=args.max_seconds)
    def save():
        state['remaining_seconds']=max(0,args.deadline_epoch-time.time())
        (folder/'validation_session.json').write_text(json.dumps(state,indent=2))
    def run(command,label,until):
        nonlocal child
        with (folder/f'{label}.log').open('w') as out,(folder/f'{label}.err.log').open('w') as err:
            child=subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
            state['pid']=child.pid;save()
            while child.poll() is None and time.time()<until and not stop.exists():
                save();time.sleep(2)
            if child.poll() is None:kill_tree(child.pid);child.wait(timeout=10)
            state['exit_code']=child.returncode
        return child.returncode
    try:
        post('Validation-first session started. Actual menu detection and opposite movement must pass, followed by attack damage and repeated defensive effects in two trials (verified guard blocks or boss posture effects). '
             f'PPO starts only after that gate passes. Hard cutoff: {dt.datetime.fromtimestamp(args.deadline_epoch).astimezone().strftime("%H:%M %Z")}. '
             'Local commits and Discord media enabled.')
        passed=False
        for attempt in range(1,3):
            if time.time()+5*60>=args.deadline_epoch or stop.exists():break
            output=folder/f'control_validation_{state["session"]}_{attempt}'
            bound=min(time.time()+20*60,args.deadline_epoch-120)
            run([sys.executable,'-u',str(ROOT/'scripts/validate_controls.py'),'--output',str(output),
                 '--deadline-epoch',str(bound)],f'validation_{attempt}',bound+30)
            path=output/'validation.json'
            report=json.loads(path.read_text()) if path.exists() else dict(error='No validation report')
            state['validation_report']=str(path.relative_to(ROOT));state['gate_passed']=passed=bool(report.get('passed') and report.get('checkpoint_restored'))
            save()
            if passed:break
            post(f'Control validation attempt {attempt} did not pass. PPO has not started. '+str(report.get('error','Attack/defensive evidence insufficient.')))
        if not passed:
            state['phase']='validation_failed';return
        if stop.exists() or time.time()+30*60>=args.deadline_epoch:
            state['phase']='insufficient_training_time';return
        state['phase']='training';save()
        command=[sys.executable,'-u',str(ROOT/'scripts/supervise_tutorial.py'),'--run',args.run,
                 '--hours',str((args.deadline_epoch-time.time())/3600),'--deadline-epoch',str(args.deadline_epoch),
                 '--init-checkpoint',str(args.init_checkpoint),
                 '--practice-lives','1','--loss-hp-fraction',str(args.loss_hp_fraction),
                 '--max-seconds',str(args.max_seconds),
                 '--video-width','1280','--video-fps','24','--full-eval','--gamma','.995',
                 '--ent-coef','.01','--learning-rate','.0001','--n-steps','512',
                 '--recovery-cooldowns','2','--reward-mode','net-posture','--policy-gates']
        run(command,'supervisor',args.deadline_epoch-5)
        state['phase']='stopped' if stop.exists() else 'complete'
    except Exception as exc:
        state.update(phase='error',error=f'{type(exc).__name__}: {exc}')
    finally:
        if child and child.poll() is None:kill_tree(child.pid)
        try:restore_checkpoint();state['restored']=True
        except Exception as exc:state['restore_error']=str(exc)
        save()
        relative=Path('docs/training_sessions/reports')/(state['session']+'_control_validation.md')
        path=ROOT/relative;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(repo_relative('# Verified control session\n\n```json\n'+json.dumps(state,indent=2)+'\n```\n\n'
                        'No full victory is inferred from practice or menu/input validation.\n'),encoding='utf-8')
        try:
            subprocess.run(['git','add','--',str(relative)],cwd=ROOT,check=True)
            subprocess.run(['git','commit','--only','-m','Record verified control session outcome','--',str(relative)],cwd=ROOT,check=True)
        except Exception as exc:state['commit_error']=str(exc);save()
        post(f'Validation-first session ended: {state["phase"]}. Gate passed: {state.get("gate_passed",False)}. '
             f'Checkpoint restored: {state["restored"]}. No automatic victory claims.')


if __name__=='__main__':main()
