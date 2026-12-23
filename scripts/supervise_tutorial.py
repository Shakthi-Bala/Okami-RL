"""Bounded unattended training, crash recovery, Discord status, and a local Git report."""
import argparse
import csv
import ctypes
import ctypes.wintypes as wt
import datetime as dt
import json
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from sekirogym.utils import notify
from sekirogym.envs.tutorial_env import restore_checkpoint
from sekirogym.policy_selection import summary,decision
from sekirogym.checkpoint_archive import archive_policy
from sekirogym.engagement_gate import assess,adaptation,performance_check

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
    if alive(pid):subprocess.run(['taskkill','/PID',str(pid),'/T','/F'],
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def metrics(folder):
    rows=[]
    if (folder/'episodes.csv').exists():
        # Tolerate a worker that died before writing its header.
        with (folder/'episodes.csv').open(newline='') as f:
            rows=[r for r in csv.reader(f) if len(r)>=9 and r[0]!='time']
    steps=0
    if (folder/'latest.zip').exists():
        try:
            with zipfile.ZipFile(folder/'latest.zip') as z:steps=json.loads(z.read('data')).get('num_timesteps',0)
        except (OSError,zipfile.BadZipFile,KeyError,ValueError):pass
    return dict(episodes=len(rows),practice_wins=sum(r[2]=='win' for r in rows),
                first_life_episodes=sum(r[8] in ('1','2') for r in rows),checkpoint_steps=steps)


def replace_state(temp,target,attempts=20,delay=.25):
    """Atomically swap in a new state file; retry while another reader holds it open.

    On Windows a rename over a file fails with PermissionError while any process has it
    open (e.g. a monitor reading supervisor.json).
    """
    for attempt in range(attempts):
        try:
            temp.replace(target);return True
        except PermissionError:
            if attempt==attempts-1:raise
            time.sleep(delay)

def evaluation_candidate(folder,state,evaluate_latest=False):
    if evaluate_latest:return str(folder/'latest.zip')
    selected=state.get('evaluation_candidate')
    # After a rollback, evaluate the last tested candidate, not the seed.
    if selected==state.get('initial_checkpoint') and state.get('last_tested_candidate'):
        return state['last_tested_candidate']
    return selected or state.get('last_tested_candidate') or str(folder/'latest.zip')
def repo_relative(text):
    """Strip this checkout's absolute location so committed reports carry repo-relative paths only."""
    for prefix in {str(ROOT)+'\\',str(ROOT).replace('\\','\\\\')+'\\\\',ROOT.as_posix()+'/'}:
        text=text.replace(prefix,'')
    return text


def write_report(folder,state):
    archives={}
    sources={'parent':state.get('initial_checkpoint'),
             'latest_candidate':folder/'latest.zip',
             'practice_candidate':folder/'best_practice.zip'}
    for role,source in sources.items():
        if not source or not Path(source).exists():continue
        try:
            archives[role]=archive_policy(source,ROOT/'runs/daily_checkpoints',role=role,
                                         run=folder.name,date=state['session_date'])
        except (OSError,ValueError,zipfile.BadZipFile,KeyError) as exc:
            archives[role]={'error':str(exc)}
    state['daily_archives']=archives
    relative=Path('docs/training_sessions/reports')/(state['session']+'_genichiro.md')
    report=ROOT/relative;report.parent.mkdir(parents=True,exist_ok=True)
    m=metrics(folder)
    report_text=('# Tutorial Genichiro training session\n\n'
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
                      +'Reward mode: '+str(state.get('reward_mode','legacy'))+'\n\n'
                      +'Observation history length: '+str(state.get('history_length',1))+' frames\n\n'
                      +'Dedicated grab feature: '+str(state.get('grab_feature',False))+'\n\n'
                      +'Soft policy-prior data: '+str(state.get('prior_data','not enabled'))+'\n\n'
                      +'Scripted guard assistance: '+str(state.get('guard_support',False))
                      +' (mode '+str(state.get('guard_mode','none'))+'). This is an explicitly assisted hybrid when enabled.\n\n'
                      +'Practice policy gate: '+str(state.get('last_policy_gate','not run'))+'\n\n'
                      +'Deterministic engagement check: '+str(state.get('last_engagement_check','not run'))+'\n\n'
                      +'Plateau tracking: '+str(state.get('performance_history','not enabled'))+'\n\n'
                      +'Successful-trajectory rehearsal data: '+str(state.get('imitation_data','not enabled'))+'\n\n'
                      +'Selected real-evaluation candidate: '+str(state.get('evaluated_candidate',state.get('evaluation_candidate','not selected')))+'\n\n'
                      +'Effective learning rate: '+str(state.get('effective_learning_rate','not recorded'))+'\n\n'
                      +'Training stopped reason: '+str(state.get('training_stopped_reason','none'))+'\n\n'
                      +'Parent policy: '+str(state.get('initial_checkpoint','not recorded'))+'\n\n'
                      +'Alternating real-fight comparison with parent: '+str(state.get('compare_parent',False))+'\n\n'
                      +'Dated checkpoint archives (hash checked; no inferred promotion):\n\n```json\n'
                      +json.dumps(archives,indent=2)+'\n```\n\n'
                      +'Real evaluation: '+str(state.get('evaluation_report','not requested'))+'\n\n'
                      +'Checkpoint restored and game closed: '+str(state.get('restored',False))+'\n')
    report.write_text(repo_relative(report_text),encoding='utf-8')
    subprocess.run(['git','add','--',str(relative)],cwd=ROOT,check=True)
    message=f"Update Genichiro results: {m['checkpoint_steps']:,} steps, {m['practice_wins']} practice wins"
    subprocess.run(['git','commit','--only','-m',message,'--',str(relative)],cwd=ROOT,check=True)
    if state.get('push_commits'):
        try:
            subprocess.run(['git','push','origin','HEAD:main'],cwd=ROOT,check=True,timeout=60)
            state['last_push']='succeeded'
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
            state['last_push']=f'failed: {type(exc).__name__}'
            post('Git push failed; local commits are preserved. '+state['last_push'])


def policy_gate(folder,state,deadline,stop):
    """Evaluate only while the worker is stopped; never overwrite a live model."""
    best=folder/'best_practice.zip';latest=folder/'latest.zip'
    if not best.exists() or not latest.exists():return 'inconclusive'
    output=folder/'policy_gates'/str(time.time_ns())
    output.mkdir(parents=True)
    trial_seconds=min(60.,state.get('max_seconds',30.))
    loss_fraction=state.get('loss_hp_fraction',.35)
    budget_minutes=20 if trial_seconds>30 or loss_fraction<.35 else 12
    command=[sys.executable,'-u',str(ROOT/'scripts/benchmark_tutorial.py'),'--output',str(output),
             '--checkpoint',str(best),'--checkpoint',str(latest),'--episodes','2','--seconds',str(trial_seconds),
             '--loss-hp-fraction',str(loss_fraction),'--reward-mode',state.get('reward_mode','legacy'),
             '--deadline-epoch',str(min(deadline-90,time.time()+budget_minutes*60)),'--no-scripted']
    with (output/'benchmark.log').open('w') as out,(output/'benchmark.err.log').open('w') as err:
        child=subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
        until=min(deadline-75,time.time()+(budget_minutes+1)*60)
        state.update(phase='benchmarking',pid=child.pid)
        while alive(child.pid) and time.time()<until and not stop.exists():
            (folder/'supervisor.json').write_text(json.dumps(state,indent=2));time.sleep(3)
        if alive(child.pid):kill_tree(child.pid)
    state.update(phase='supervising',pid=None)
    path=output/'benchmark.json'
    if not path.exists():return 'inconclusive'
    report=json.loads(path.read_text())
    if not report.get('completed') or not report.get('checkpoint_restored'):return 'inconclusive'
    champion=summary(report['rows'],str(best));candidate=summary(report['rows'],str(latest))
    result=decision(champion,candidate)
    if result=='promote':shutil.copy2(latest,best)
    elif result=='rollback':
        from stable_baselines3 import PPO
        # Restore the earlier weights and optimizer but keep the step counter.
        steps=metrics(folder)['checkpoint_steps']
        shutil.copy2(latest,output/'rejected_policy.zip')
        model=PPO.load(best,device='cpu');model.num_timesteps=steps;model.save(latest)
    result_report=dict(decision=result,champion=champion,candidate=candidate,
                       evidence=str(path.relative_to(ROOT)),provisional_practice_only=True)
    (output/'decision.json').write_text(json.dumps(result_report,indent=2))
    post(f'Hourly frozen practice comparison: {result}. Earlier policy: {champion}; current: {candidate}. '
         'Two short attempts per policy: provisional practice evidence, not proof of a real two-life win.')
    return result_report


def engagement_check(folder,state,deadline,stop):
    """A frozen-policy check between workers; no live model is overwritten."""
    latest=folder/'latest.zip'
    output=folder/'engagement_checks'/str(time.time_ns());output.mkdir(parents=True)
    seconds=state.get('engagement_check_seconds',30)
    bound=min(deadline-90,time.time()+(20 if seconds>30 else 12)*60)
    command=[sys.executable,'-u',str(ROOT/'scripts/benchmark_tutorial.py'),'--output',str(output),
             '--checkpoint',str(latest),'--episodes','2','--seconds',str(seconds),
             '--loss-hp-fraction',str(state['loss_hp_fraction']),'--reward-mode',state['reward_mode'],
             '--deadline-epoch',str(bound),'--no-scripted','--no-media']
    if state.get('performance_gate'):
        command.extend(['--checkpoint',state['initial_checkpoint']])
    if state.get('stochastic_policy'):command.extend(['--stochastic','--seed','20261028'])
    with (output/'check.log').open('w') as out,(output/'check.err.log').open('w') as err:
        child=subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
        state.update(phase='checking_engagement',pid=child.pid)
        while alive(child.pid) and time.time()<bound+15 and not stop.exists():
            (folder/'supervisor.json').write_text(json.dumps(state,indent=2));time.sleep(3)
        kill_tree(child.pid)
    state.update(phase='supervising',pid=None)
    path=output/'benchmark.json'
    report=json.loads(path.read_text()) if path.exists() else {}
    result=assess(report,str(latest));result['evidence']=str(path.relative_to(ROOT))
    if state.get('performance_gate'):
        parent=assess(report,state['initial_checkpoint'])
        result,history=performance_check(result,parent,state.get('performance_history',{}))
        state['performance_history']=history
        result['evidence']=str(path.relative_to(ROOT))
        result['matched_parent']=parent
    result['deterministic']=not state.get('stochastic_policy',False)
    # Archive every tested candidate before any rollback.
    if latest.exists():
        result['candidate_archive']=archive_policy(latest,ROOT/'runs/daily_checkpoints',
            role='tested_candidate',run=folder.name,date=state['session_date'])
        state['last_tested_candidate']=result['candidate_archive']['path']
    reference=folder/'engaging_policy.zip'
    champion=folder/'practice_champion.zip'
    if result['status']=='engaging':
        shutil.copy2(latest,reference)
        if result.get('improved'):
            # Keep the improved candidate for final evaluation even if training later rolls back.
            shutil.copy2(latest,folder/'performance_candidate.zip')
            state['evaluation_candidate']=str(folder/'performance_candidate.zip')
        if result.get('lives_taken',0)>0:
            shutil.copy2(latest,champion)
            result['practice_champion']=True
    elif result['status']=='reject':
        from stable_baselines3 import PPO
        steps=metrics(folder)['checkpoint_steps']
        protected=state.get('protected_reference')
        source=(champion if champion.exists() else Path(protected) if protected else
                reference if reference.exists() else Path(state['initial_checkpoint']))
        model=PPO.load(source,device='cpu');model.num_timesteps=steps;model.save(latest)
        count=state.get('engagement_rejections',0)+1
        adjustment=adaptation(count,state['effective_learning_rate'],state['effective_entropy'])
        state.update(engagement_rejections=count,effective_learning_rate=adjustment['learning_rate'],
                     effective_entropy=adjustment['entropy'])
        result.update(rollback_source=str(source),adjustment=adjustment)
        if state.get('performance_gate'):
            # Allow one more block after a rollback; a second plateau stops training.
            state['performance_history']['stale_checks']=0
    (output/'decision.json').write_text(json.dumps(result,indent=2))
    post(f'Frozen-policy engagement check: {result}. A passing check is not a verified boss win.')
    return result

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
    ap.add_argument('--reward-mode',choices=('legacy','net-posture','engagement'),default='legacy')
    ap.add_argument('--adaptive-engagement',action='store_true')
    ap.add_argument('--performance-gate',action='store_true',
                    help='Compare parent and stop after repeated practice plateaus')
    ap.add_argument('--push-commits',action='store_true',help='Push report commits to origin/main (explicit opt-in)')
    ap.add_argument('--imitation-data',type=Path,help='Successful-trajectory rehearsal dataset for learner workers')
    ap.add_argument('--guard-support',action='store_true',help='Hybrid idle-to-guard assistance, logged in policy metadata')
    ap.add_argument('--guard-mode',choices=('idle','threat'),default='idle')
    ap.add_argument('--history-length',type=int,choices=range(1,17),default=1)
    ap.add_argument('--optimizer-pause',choices=('menu','process'),default=None)
    ap.add_argument('--grab-feature',action='store_true')
    ap.add_argument('--deflect-hold',action='store_true')
    ap.add_argument('--prior-data',type=Path)
    ap.add_argument('--life2-start-fraction',type=float,default=0.)
    ap.add_argument('--perilous-bonus',type=float,default=0.)
    ap.add_argument('--perilous-explore',action='store_true')
    ap.add_argument('--perilous-counters',action='store_true')
    ap.add_argument('--real-life2',action='store_true')
    ap.add_argument('--lab-counters',action='store_true')
    ap.add_argument('--reflexes',action='store_true')
    ap.add_argument('--side-dodge',action='store_true')
    ap.add_argument('--eval-reserve-minutes',type=float,
                    help='Explicit final-evaluation reserve, at least 25 minutes')
    ap.add_argument('--evaluate-latest',action='store_true',help='Explicit experiment: evaluate final continuation, retaining prior candidates separately')
    ap.add_argument('--evaluation-reference',type=Path,help='Explicit original policy for final real comparison')
    ap.add_argument('--engagement-check-seconds',type=float,default=30)
    ap.add_argument('--protected-reference',type=Path,
                    help='Explicit preserved rollback reference; a non-winning health check cannot replace it')
    ap.add_argument('--stochastic-policy',action='store_true',help='Use seeded policy sampling in checks and real evaluation')
    ap.add_argument('--chunk-minutes',type=float,default=60)
    ap.add_argument('--policy-gates',action='store_true')
    ap.add_argument('--session-date',default=dt.datetime.now().astimezone().date().isoformat())
    ap.add_argument('--compare-parent',action='store_true',
                    help='Reserve 40 minutes for alternating real fights with parent and latest candidate')
    args=ap.parse_args()
    folder=ROOT/'runs'/args.run;folder.mkdir(parents=True,exist_ok=True)
    start=time.time();deadline=min(start+args.hours*3600,args.deadline_epoch or float('inf'))
    if args.compare_parent and (not args.full_eval or not args.init_checkpoint):
        ap.error('compare-parent requires full-eval and an explicit init-checkpoint')
    if not 5<=args.chunk_minutes<=60:ap.error('chunk-minutes must be between 5 and 60')
    if args.adaptive_engagement and not args.init_checkpoint:ap.error('adaptive-engagement needs an explicit parent')
    if args.performance_gate and not args.adaptive_engagement:ap.error('performance-gate requires adaptive-engagement')
    if args.eval_reserve_minutes is not None and args.eval_reserve_minutes<25:ap.error('Evaluation reserve must be at least 25 minutes')
    for path in (args.imitation_data,args.evaluation_reference,args.prior_data):
        if path is not None and not path.is_file():ap.error(f'Required input does not exist: {path}')
    if not 10<=args.engagement_check_seconds<=90:ap.error('engagement-check-seconds must be 10 to 90')
    if args.protected_reference and not args.protected_reference.is_file():ap.error('protected-reference does not exist')
    reserve=args.eval_reserve_minutes or (40 if args.compare_parent else 25)
    training_deadline=deadline-(reserve*60 if args.full_eval else 0)
    state=dict(session=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%S'),
               started_utc=dt.datetime.now(dt.timezone.utc).isoformat(),deadline=deadline,
               phase='supervising',pid=args.adopt_pid,attempts=0,restored=False,
               practice_lives=args.practice_lives,training_deadline=training_deadline,
               loss_hp_fraction=args.loss_hp_fraction,max_seconds=args.max_seconds,
               initial_checkpoint=str(args.init_checkpoint) if args.init_checkpoint else None,
               session_date=args.session_date,compare_parent=args.compare_parent)
    state.update(effective_learning_rate=args.learning_rate,effective_entropy=args.ent_coef,
                 guard_support=args.guard_support,
                 guard_mode=args.guard_mode,
                 imitation_data=str(args.imitation_data) if args.imitation_data else None,
                 evaluation_reference=str(args.evaluation_reference) if args.evaluation_reference else None,
                 performance_gate=args.performance_gate,push_commits=args.push_commits,
                 adaptive_engagement=args.adaptive_engagement,
                 engagement_check_seconds=args.engagement_check_seconds,
                 stochastic_policy=args.stochastic_policy,
                 protected_reference=str(args.protected_reference) if args.protected_reference else None)
    if args.evaluation_reference:
        # Keep the imitation seed available as a fallback if PPO regresses.
        state['evaluation_candidate']=str(args.init_checkpoint)
    state['reward_mode']=args.reward_mode
    state['history_length']=args.history_length
    state['optimizer_pause']=args.optimizer_pause
    state['grab_feature']=args.grab_feature
    state['deflect_hold']=args.deflect_hold
    state.update(life2_start_fraction=args.life2_start_fraction,perilous_bonus=args.perilous_bonus,
                 perilous_explore=args.perilous_explore,perilous_counters=args.perilous_counters,real_life2=args.real_life2,lab_counters=args.lab_counters,reflexes=args.reflexes,side_dodge=args.side_dodge)
    state['prior_data']=str(args.prior_data) if args.prior_data else None
    state_file=folder/'supervisor.json'
    stop=folder/'STOP';pid=args.adopt_pid;failures=0
    # Don't extend the session if the system clock moves backward.
    elapsed_stop=threading.Timer(max(0,deadline-start-75),stop.touch)
    elapsed_stop.daemon=True
    elapsed_stop.start()
    baseline_steps=metrics(folder)['checkpoint_steps']
    next_report=start+3600
    cooldowns=0
    ignore_previous_failure=False
    last_gate_steps=0
    if args.policy_gates and args.init_checkpoint and not (folder/'best_practice.zip').exists():
        shutil.copy2(args.init_checkpoint,folder/'best_practice.zip')
    (folder/'run_config.json').write_text(json.dumps(vars(args),default=str,indent=2))
    k.SetThreadExecutionState(0x80000003)
    post(f'Overnight supervision active for at most {args.hours:g} hours. Run: {args.run}. '
         f'Simulated {args.practice_lives}-life practice; real-fight evaluation at end: {args.full_eval}. '
         f'Video width {args.video_width}, {args.video_fps} fps; optional system-loopback audio. '
         'Automatic checkpoint recovery; stop after 3 consecutive setup failures. '
         +('Report commits pushed to origin/main.' if args.push_commits else 'Local Git commits only, no push.'))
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
                    if (args.adaptive_engagement and metrics(folder)['checkpoint_steps']-last_gate_steps>=1024
                            and time.time()+15*60<training_deadline and not stop.exists()):
                        result=engagement_check(folder,state,training_deadline,stop)
                        state['last_engagement_check']=result
                        state['inconclusive_engagement_checks']=(state.get('inconclusive_engagement_checks',0)+1
                            if result['status']=='inconclusive' else 0)
                        last_gate_steps=metrics(folder)['checkpoint_steps']
                        try:write_report(folder,state)
                        except Exception as exc:print(f'[supervisor] check report commit failed: {exc}',flush=True)
                        if result.get('adjustment',{}).get('stop') or state['inconclusive_engagement_checks']>=2:
                            state['training_stopped_reason']='Repeated deterministic check failures; no further blind training'
                            post(state['training_stopped_reason']+'. Training stopped early; preserved rollback policy will receive final evaluation.')
                            break
                    if (args.policy_gates and '[train] finished' in log and
                            metrics(folder)['checkpoint_steps']-last_gate_steps>=10000 and
                            time.time()+25*60<training_deadline and not stop.exists()):
                        try:state['last_policy_gate']=policy_gate(folder,state,training_deadline,stop)
                        except Exception as exc:
                            state['last_policy_gate']=f'inconclusive: {type(exc).__name__}: {exc}'
                            post('Practice comparison failed; no improvement is claimed. '+str(state['last_policy_gate']))
                        last_gate_steps=metrics(folder)['checkpoint_steps']
                        if stop.exists() or time.time()>=training_deadline:break
                ignore_previous_failure=False
                if (folder/'train.log').exists():
                    archive=folder/'logs';archive.mkdir(exist_ok=True)
                    (archive/f'train_{time.time_ns()}.log').write_bytes((folder/'train.log').read_bytes())
                    if (folder/'train.err.log').exists():
                        (archive/f'train_{time.time_ns()}.err.log').write_bytes((folder/'train.err.log').read_bytes())
                out=(folder/'train.log').open('w');err=(folder/'train.err.log').open('w')
                hours=min(args.chunk_minutes/60,(training_deadline-time.time())/3600)
                command=[sys.executable,'-u',str(ROOT/'scripts/train_ppo.py'),'--target','genichiro_tutorial',
                         '--run',args.run,'--init-from','ppo_yamauchi_2lives_v1','--hours',str(hours),
                         '--max-seconds',str(args.max_seconds),'--n-steps',str(args.n_steps),'--summary-minutes','10','--audio',
                         '--practice-lives',str(args.practice_lives),'--loss-hp-fraction',str(args.loss_hp_fraction),
                         '--video-width',str(args.video_width),'--video-fps',str(args.video_fps),
                         '--gamma',str(args.gamma),'--ent-coef',str(state['effective_entropy']),
                         '--learning-rate',str(state['effective_learning_rate'])]
                command.extend(['--reward-mode',args.reward_mode])
                command.extend(['--history-length',str(args.history_length)])
                if args.optimizer_pause:command.extend(['--optimizer-pause',args.optimizer_pause])
                if args.grab_feature:command.append('--grab-feature')
                if args.deflect_hold:command.append('--deflect-hold')
                if args.life2_start_fraction:command.extend(['--life2-start-fraction',str(args.life2_start_fraction)])
                if args.perilous_bonus:command.extend(['--perilous-bonus',str(args.perilous_bonus)])
                if args.perilous_explore:command.append('--perilous-explore')
                if args.perilous_counters:command.append('--perilous-counters')
                if args.real_life2:command.append('--real-life2')
                if args.lab_counters:command.append('--lab-counters')
                if args.reflexes:command.append('--reflexes')
                if args.side_dodge:command.append('--side-dodge')
                if args.prior_data:command.extend(['--prior-data',str(args.prior_data)])
                if args.guard_support:command.extend(['--guard-support','--guard-mode',args.guard_mode])
                if args.imitation_data:command.extend(['--imitation-data',str(args.imitation_data)])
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
            temp=state_file.with_suffix('.tmp');temp.write_text(json.dumps(state,indent=2));replace_state(temp,state_file)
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
            post('Training collection ended ('+str(state.get('training_stopped_reason','scheduled evaluation reserve'))+'); starting recorded real two-life attempts with frozen policies. '
                 'Combat memory is read-only. Both deathblows require video confirmation; no simulated win claims.')
            eval_command=[sys.executable,'-u',str(ROOT/'scripts/evaluate_tutorial_fight.py'),
                          '--run',args.run,'--attempts','2' if args.compare_parent else '3',
                          '--fight-seconds','180','--output-dir',str(evaluation),
                          '--deadline-epoch',str(deadline-75)]
            if args.compare_parent:
                candidate=evaluation_candidate(folder,state,args.evaluate_latest)
                eval_command.extend(['--checkpoint',str(args.evaluation_reference or args.init_checkpoint),
                                     '--checkpoint',candidate])
                state['evaluated_candidate']=candidate
            if args.stochastic_policy:eval_command.extend(['--stochastic','--seed','20261028'])
            with (folder/'eval.log').open('w') as out,(folder/'eval.err.log').open('w') as err:
                child=subprocess.Popen(eval_command,
                    cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
                pid=child.pid
                while alive(pid) and time.time()<deadline-75 and not stop.exists():
                    state.update(pid=pid,remaining_seconds=max(0,deadline-time.time()),**metrics(folder))
                    state_file.write_text(json.dumps(state,indent=2))
                    time.sleep(3)
                if alive(pid):kill_tree(pid)
            state['evaluation_report']=str((evaluation/'evaluation.json').relative_to(ROOT))
            state['phase']='early_stopped' if state.get('training_stopped_reason') else 'budget_complete'
        if state['phase']=='supervising':state['phase']='stopped' if stop.exists() else 'budget_complete'
    except Exception as exc:
        state['phase']='supervisor_error';state['error']=f'{type(exc).__name__}: {exc}'
        post('Supervisor stopped: '+state['error'])
    finally:
        elapsed_stop.cancel()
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
        state_file.write_text(json.dumps(state,indent=2))
        k.SetThreadExecutionState(0x80000000)
        print(json.dumps(state,indent=2),flush=True)
if __name__=='__main__':main()
