"""Record real tutorial fights with a frozen policy; restore the save between attempts.

Preparation may refill/teleport. During combat the memory handle is READ ONLY,
the training guardian is stopped, and there are no early-loss or posture resets.
Memory-only victory candidates require review of both deathblows in the video.
Run explicitly when ready; this script does not schedule or start itself.
"""
import argparse
from dataclasses import asdict
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sekirogym.evaluation import TwoLifeEvidence


def stop_capture(process, stop):
    stop.touch()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.terminate()
        process.wait(timeout=5)


def restore_attempt_checkpoint(env, restore):
    """Invalidate preparation state after a real fight replaced its memory handle."""
    if env.guardian:
        env.guardian.close()
        env.guardian = None
    # Combat stopped the guardian and switched memory to read-only. A file
    # restore must force _new_session() on the next reset, even when an earlier
    # attempt left combat_ready=True. Otherwise reset dereferences a None guard.
    env.need_restart = True
    env.combat_ready = False
    env.menu_paused = False
    env.game.close()
    restore()


def prepare_fight_start(env):
    """All separation and stat writes finish before combat becomes read-only."""
    env.reset()
    env.guardian.protected=True
    env._prepare_terminal_pause()
    env._pause(True)
    me,boss,*_=env._read()
    if not me or me.dead or not boss or boss.dead:
        raise RuntimeError('Fight actors unavailable during protected preparation')
    if not all((env.game.set_player_position(*env.start),
                env.game.set_position(env.target_ins,*env.home),
                env.game.set_hp_posture(env.game.player_ins(),me.hp_max,me.posture_max),
                env.game.set_hp_posture(env.target_ins,boss.hp_max,boss.posture_max))):
        raise RuntimeError('Paused full-fight preparation restore failed')
    # Separating the actors at the entrance can drop R3 lock. Teleporting back
    # while paused does not re-establish it. Let the game accept a measured
    # lock recovery under preparation protection before removing the guardian.
    env._pause(False)
    cur=env._ensure_reset_lock(env._read())
    env._pause(True)
    me,boss,*_=cur
    # Lock recovery can expose the protected actors to attacks. Restore only
    # their normal stats, without another position change that could drop lock.
    if not all((env.game.set_hp_posture(env.game.player_ins(),me.hp_max,me.posture_max),
                env.game.set_hp_posture(env.target_ins,boss.hp_max,boss.posture_max))):
        raise RuntimeError('Post-lock full-fight stat restore failed')
    if env.game.target_handle()!=env.target_handle:
        raise RuntimeError('Full-fight preparation lock did not survive pause')


def fight(env, model, folder, seconds, assisted, deterministic=True):
    from sekirogym.game import SekiroMemory
    from sekirogym.envs.soldier_env import _Track
    from sekirogym.hybrid import guard_idle_action
    guard_support=bool(getattr(model,'sekiro_guard_support',False))
    env.deflect_hold=bool(getattr(model,'sekiro_deflect_hold',False))  # controller contract, not assistance
    assisted=assisted or bool(getattr(model,'sekiro_deathblow_assist',False))

    # reset() prepares protected first-life combat. Only the loop below runs
    # the fight; never call the practice step() after protection is removed.
    prepare_fight_start(env)
    env.guardian.close()
    env.guardian = None
    pid = env.game.mem.pid
    env.game.close()
    env.game = SekiroMemory(pid=pid, writable=False)
    env.game._chr_cache[env.target_handle] = env.target_ins
    env.life, env.lives, env.last_action = 1, 2, 0
    env.t_track, env.o_track = _Track(), _Track()
    folder.mkdir(parents=True)
    video, stop, ready = folder/'fight.mp4', folder/'capture.stop', folder/'capture.ready'
    evidence = TwoLifeEvidence()
    result = 'timeout'
    capture = None
    started = None
    deathblow_inputs = 0
    try:
        with (folder/'capture.log').open('w') as caplog:
            capture = subprocess.Popen(
                [sys.executable, '-u', str(ROOT/'scripts/capture_video.py'),
                 str(video), str(stop), '30', str(ready)], cwd=ROOT,
                stdout=caplog, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            until = time.monotonic()+15
            while not ready.exists():
                if capture.poll() is not None or time.monotonic()>until:
                    raise RuntimeError('Full-fight recording failed to start; combat was not released')
                if env.stop_file.exists():
                    raise RuntimeError('Evaluation stop requested before combat')
                time.sleep(.1)
            env._pause(False)
            env.pad.release_all()
            if env.game.target_handle()!=env.target_handle:
                raise RuntimeError('Evaluation setup lost boss lock-on; attempt not released to policy')
            started = time.monotonic()
            if getattr(env,'observation_history',None):env.observation_history.clear()
            missing_since = None
            assist_until = 0.
            next_tick = started
            last_lock_request=0.
            lock_lost_since=None
            with (folder/'states.jsonl').open('w', buffering=1) as states:
                while time.monotonic()-started < seconds:
                    now = time.monotonic()
                    env.assert_playing()
                    if env.stop_file.exists():
                        result = 'stopped'
                        break
                    cur = env._read()
                    me, boss, locked, _ = cur
                    evidence.observe(boss, now-started)
                    env.life = evidence.phase
                    row = dict(seconds=now-started, player=asdict(me) if me else None,
                               boss=asdict(boss) if boss else None, locked=locked,
                               observed_phase=evidence.phase, action=None)
                    if not me or me.dead:
                        result = 'player_dead' if me else 'player_unavailable_requires_review'
                    elif me.x>0:
                        result = 'story_exit_requires_review'
                    elif evidence.victory_candidate(now-started):
                        result = 'victory_candidate_requires_review'
                    elif not boss:
                        env.pad.release_all()
                        missing_since = missing_since or now
                        if now-missing_since>3:
                            result = 'target_lost_requires_review'
                    else:
                        missing_since = None
                        if not locked:
                            lock_lost_since=lock_lost_since or now
                            if now-last_lock_request>=.8:
                                env.pad.tap('lock_on')
                                last_lock_request=now
                                row['lock_reacquire_input']=True
                            if now-lock_lost_since>8:
                                result='lock_lost_requires_review'
                        else:lock_lost_since=None
                        if assisted and (boss.posture<=0 or boss.hp<=1) and now>=assist_until:
                            env.pad.release_all()
                            if locked and ((me.x-boss.x)**2+(me.z-boss.z)**2)**.5>1.8:
                                env.pad.move(0, 1)
                            env.pad.tap('attack')
                            env.last_action=1
                            row['executed_action']=1
                            assist_until = now+2.5
                            deathblow_inputs += 1
                            row['deathblow_input'] = True
                        elif now>=assist_until:
                            action, _ = model.predict(env._obs(cur), deterministic=deterministic)
                            row['requested_action']=int(action)
                            if guard_support:action=guard_idle_action(int(action),cur,getattr(model,'sekiro_guard_mode','idle'))
                            row['guard_override']=int(action)!=row['requested_action']
                            env._apply(int(action))
                            env.last_action = int(action)
                            row['action'] = int(action)
                            row['executed_action']=int(action)
                        elif assisted:
                            env.pad.move(0, 0)
                    states.write(json.dumps(row)+'\n')
                    if result!='timeout':
                        break
                    if capture.poll() is not None:
                        result = 'capture_failed_requires_review'
                        break
                    next_tick += env.dt
                    time.sleep(max(0, next_tick-time.monotonic()))
    finally:
        env.pad.release_all()
        if capture is not None:
            stop_capture(capture, stop)
    return dict(result=result, seconds=time.monotonic()-started if started else 0,
                evidence=asdict(evidence), deathblow_inputs=deathblow_inputs,
                guard_assistance=guard_support,
                deathblow_assist=assisted, verified_full_win=False,
                review_required=True, video=str(video), capture_exit_code=capture.returncode)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run', default='ppo_genichiro_tutorial_v1')
    ap.add_argument('--attempts', type=int, default=3)
    ap.add_argument('--fight-seconds', type=float, default=180)
    ap.add_argument('--output-dir',type=Path)
    ap.add_argument('--checkpoint',type=Path,action='append',
                    help='Frozen model; repeat to alternate policies under the same real-fight conditions')
    ap.add_argument('--deadline-epoch',type=float,default=float('inf'))
    ap.add_argument('--stochastic',action='store_true',help='Sample the frozen policy, matching training action selection')
    ap.add_argument('--seed',type=int,default=20261028,help='Policy sampling seed; does not make game physics deterministic')
    ap.add_argument('--deathblow-assist', action='store_true',
                    help='explicitly add a scripted attack when posture breaks; logged as assistance')
    args = ap.parse_args()
    if not 1<=args.attempts<=5 or not 10<=args.fight_seconds<=300:
        ap.error('Use 1–5 attempts and 10–300 seconds per fight')
    from stable_baselines3 import PPO
    from sekirogym.envs.tutorial_env import TutorialGenichiroEnv, restore_checkpoint
    from sekirogym.envs.soldier_env import SoldierEnv
    from sekirogym.envs.soldier_env import ACTION_VOCAB
    from sekirogym.utils import notify

    model_paths = args.checkpoint or [ROOT/'runs'/args.run/'latest.zip']
    policies=[dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
              for path in model_paths]
    models=[PPO.load(path,device='cpu') for path in model_paths]
    for metadata,model in zip(policies,models):
        metadata.update(guard_assistance=bool(getattr(model,'sekiro_guard_support',False)),
                        history_length=int(getattr(model,'sekiro_history_length',1)),
                        grab_feature=bool(getattr(model,'sekiro_grab_feature',False)),
                        deflect_hold=bool(getattr(model,'sekiro_deflect_hold',False)),
                        temperature=getattr(model.policy,'temperature',1.),
                        guard_mode=getattr(model,'sekiro_guard_mode','idle'),
                        deathblow_assist=args.deathblow_assist or bool(getattr(model,'sekiro_deathblow_assist',False)))
    folder = args.output_dir or ROOT/'recordings'/('genichiro_eval_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%S'))
    folder.mkdir(parents=True)
    report = dict(policy=policies[0]['path'], policy_sha256=policies[0]['sha256'],policies=policies,
                  deterministic=not args.stochastic, policy_seed=args.seed if args.stochastic else None,
                  training=False, deathblow_assist=args.deathblow_assist or any(bool(getattr(m,'sekiro_deathblow_assist',False)) for m in models),
                  guard_assistance=any(bool(getattr(m,'sekiro_guard_support',False)) for m in models),
                  verified_full_wins=0, victory_verification='Review both actual deathblows in footage',
                  attempts=[], checkpoint_restored=False)
    env = None
    try:
        env = TutorialGenichiroEnv()
        env.stop_file = folder/'STOP'
        for number,policy_index in enumerate(evaluation_order(len(models),args.attempts),1):
            if env.stop_file.exists():
                break
            if time.time()+300>args.deadline_epoch:
                report['incomplete_reason']='Insufficient time for another setup, fight, and restore'
                break
            model=models[policy_index]
            sampling_seed=args.seed+(number-1)//len(models)
            if args.stochastic:model.set_random_seed(sampling_seed)
            env.action_vocab=tuple(getattr(model,'sekiro_action_vocab',ACTION_VOCAB))
            from sekirogym.observation_history import configure_history
            configure_history(env,int(getattr(model,'sekiro_history_length',1)),bool(getattr(model,'sekiro_grab_feature',False)))
            report['checkpoint_restored'] = False
            try:
                row = fight(env, model, folder/f'attempt_{number:02}', args.fight_seconds, args.deathblow_assist,
                            deterministic=not args.stochastic)
            except Exception as exc:
                row = dict(result='evaluation_error', error=f'{type(exc).__name__}: {exc}', verified_full_win=False)
            finally:
                # Stop the protection thread before closing/replacing the game.
                restore_attempt_checkpoint(env, restore_checkpoint)
                report['checkpoint_restored'] = True
            row.update(policy=policies[policy_index]['path'],policy_sha256=policies[policy_index]['sha256'],
                       policy_index=policy_index,deterministic=not args.stochastic,
                       policy_seed=sampling_seed if args.stochastic else None)
            report['attempts'].append(row)
            (folder/'evaluation.json').write_text(json.dumps(report,indent=2))
            print(f'[eval] attempt {number}: {row["result"]}; {folder}',flush=True)
            if row['result'] in ('evaluation_error','stopped'):
                break  # Do not loop over a broken setup or missing recorder.
    finally:
        try:
            if env:
                if env.guardian:
                    env.guardian.close()
                SoldierEnv.close(env)
                if getattr(env,'menu_monitor',None):env.menu_monitor.close()
            try:
                restore_checkpoint()
                report['checkpoint_restored'] = True
            except Exception as exc:
                report['checkpoint_restored'] = False
                report['restore_error'] = f'{type(exc).__name__}: {exc}'
                raise
        finally:
            (folder/'evaluation.json').write_text(json.dumps(report,indent=2))
    try:
        notify(f'Full tutorial fight evaluation finished: {len(report["attempts"])} attempts. '
               f'Results: {[r["result"] for r in report["attempts"]]}. '
               'No automatic full-win claims; footage must confirm both deathblows. '
                f'Deathblow assistance in comparison: {report["deathblow_assist"]}; guard assistance: {report["guard_assistance"]}. Recordings: {folder.name}. '
               f'Checkpoint restored: {report["checkpoint_restored"]}.')
    except Exception as exc:
        print(f'[discord] {type(exc).__name__}: {exc}',flush=True)


def evaluation_order(policy_count, attempts):
    """Alternate policies instead of giving one all the earliest attempts."""
    return [policy for _ in range(attempts) for policy in range(policy_count)]


if __name__=='__main__':
    main()
