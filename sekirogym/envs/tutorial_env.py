"""Memory-driven opening Genichiro practice with automated checkpoint recovery.

Practice wins mean the configured number of simulated posture breaks, not real deathblows.
No invulnerability or maximum-HP changes are used. Story exits restore the save.
"""
from __future__ import annotations
import hashlib
import os
import ctypes
import dataclasses
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
import numpy as np
from sekirogym.game import SekiroMemory
from sekirogym.game.memory import find_pid
from .soldier_env import SoldierEnv, _Track, _dist, _P
from .combat_reward import combat_reward,disengagement_steps
from sekirogym.capture.menu_monitor import MenuMonitor

ROOT=Path(__file__).resolve().parents[2]
BOSS_HANDLE=0x1000C032
CALIBRATION=ROOT/'runs/genichiro_setup/arena.json'
CHECKPOINT_CONFIG=ROOT/'saves/checkpoint.json'
_ORIGINAL_CHECKPOINT=(ROOT/'saves/20261019_125351Z_genichiro_tutorial_pre_fight/S0000.sl2',
                      'd6f2a39fa81972d1350551fbc7b23a8017d438b513fd5301171616086a6b3cce')


def checkpoint_settings(environ=os.environ,config=CHECKPOINT_CONFIG,root=ROOT):
    """The pre-fight save to restore and its sha256.

    Order: SEKIRO_CHECKPOINT + SEKIRO_CHECKPOINT_SHA256, then saves/checkpoint.json (written by
    scripts/pin_checkpoint.py), then the save used for the original results."""
    path=environ.get('SEKIRO_CHECKPOINT')
    if path:
        digest=environ.get('SEKIRO_CHECKPOINT_SHA256')
        if not digest:raise RuntimeError('SEKIRO_CHECKPOINT needs SEKIRO_CHECKPOINT_SHA256 (or use scripts/pin_checkpoint.py)')
        return Path(path),digest.lower()
    if Path(config).exists():
        data=json.loads(Path(config).read_text())
        saved=Path(data['path'])
        return (saved if saved.is_absolute() else Path(root)/saved),data['sha256'].lower()
    return _ORIGINAL_CHECKPOINT


CHECKPOINT,CHECKPOINT_HASH=checkpoint_settings()
def _default_game_exe():
    if os.environ.get('SEKIRO_EXE'):return Path(os.environ['SEKIRO_EXE'])
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:
            steam=Path(winreg.QueryValueEx(key,'SteamPath')[0])
    except OSError:
        steam=Path(os.environ.get('PROGRAMFILES(X86)',''))/'Steam'
    return steam/'steamapps/common/Sekiro/sekiro.exe'


GAME_EXE=_default_game_exe()
# Known ground point at the encounter entrance, used for safe repositioning.
PREPARATION_ENTRANCE=(-372.168,-46.284,184.530)

BACKUP_KEEP=20


def prune_restore_backups(keep=BACKUP_KEEP):
    """Keep only the newest automatic pre-restore backups (12 MB each; thousands filled the disk on Dec 24)."""
    import re,shutil
    backups=sorted(p for p in (ROOT/'saves').iterdir()
                   if p.is_dir() and re.fullmatch(r'\d{19}_before_automatic_tutorial_restore',p.name))
    for old in backups[:-keep]:shutil.rmtree(old,ignore_errors=True)


def restore_checkpoint():
    data=CHECKPOINT.read_bytes()
    if hashlib.sha256(data).hexdigest()!=CHECKPOINT_HASH:
        raise RuntimeError('Checkpoint verification failed; refusing to restore')
    if find_pid():
        subprocess.run(['taskkill','/IM','sekiro.exe','/F'],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
        until=time.monotonic()+10
        while find_pid() and time.monotonic()<until: time.sleep(.1)
        if find_pid(): raise RuntimeError('Sekiro did not close; save not overwritten')
    candidates=list((Path(os.environ['APPDATA'])/'Sekiro').glob('*/S0000.sl2'))
    if len(candidates)!=1: raise RuntimeError('Expected one live save profile; refusing ambiguous restore')
    live_save=candidates[0]
    current=live_save.read_bytes()
    if current!=data:
        folder=ROOT/'saves'/f'{time.time_ns()}_before_automatic_tutorial_restore'
        folder.mkdir(parents=True)
        saved=folder/'S0000.sl2'
        saved.write_bytes(current)
        if saved.read_bytes()!=current: raise RuntimeError('Current-save backup failed')
        prune_restore_backups()
    live_save.write_bytes(data)
    if hashlib.sha256(live_save.read_bytes()).hexdigest()!=CHECKPOINT_HASH:
        raise RuntimeError('Restored-save verification failed')



def opposite_pair(moves,minimum=.08):
    """Lengths of the first consecutive pair of displacements that point in opposite directions."""
    for a,b in zip(moves,moves[1:]):
        la=(a[0]**2+a[1]**2)**.5;lb=(b[0]**2+b[1]**2)**.5
        if la>minimum and lb>minimum and a[0]*b[0]+a[1]*b[1]<-.3*la*lb:return la,lb
    return None

DEATHBLOW_ACTION=12000     # Genichiro's deathblow animation; his real next life starts after it
POSTURE_BREAK_ACTION=8551


class TutorialGuard:
    """Continuous memory monitor. Death triggers recovery rather than unsafe revival."""
    def __init__(self, game, boss_address, lives=1, loss_hp_fraction=.7):
        self.game=SekiroMemory(pid=game.mem.pid,writable=True)
        if boss_address: self.game._chr_cache[BOSS_HANDLE]=boss_address
        self.protected=True
        self.outcome=None
        self.terminal_player=None
        self.grace_until=0.
        self.lives=lives
        self.life_events=0
        self.loss_hp_fraction=loss_hp_fraction
        self.break_armed=True
        self.rearm_since=None
        self.boss_hold=False      # a scripted deathblow is running: leave the boss to the game
        self.deathblows=0         # real deathblow animations seen this session
        self.stop_event=threading.Event()
        self.thread=threading.Thread(target=self._loop,daemon=True)
        self.thread.start()

    def _loop(self):
        try:
            while not self.stop_event.wait(.005):
                if getattr(self,'optimizer_paused',False):continue
                me=self.game.read_player()
                if not me:
                    if not self.protected: self.outcome='lost_player'; self.protected=True
                    continue
                if me.dead:
                    self.outcome='died'; self.protected=True
                    continue
                if self.protected:
                    self.game.set_hp_posture(self.game.player_ins(),me.hp_max,me.posture_max)
                elif me.hp<=self.loss_hp_fraction*me.hp_max:
                    self.terminal_player=me
                    self.outcome='loss'; self.protected=True
                    self.game.set_hp_posture(self.game.player_ins(),me.hp_max,me.posture_max)
                boss=self.game.read_chr_by_handle(BOSS_HANDLE)
                if not boss:
                    if not self.protected: self.outcome='lost_target'; self.protected=True
                    continue
                self._stamp_boss_action(boss.action_id)
                if self.boss_hold:continue
                now=time.monotonic()
                if not self.protected and now>=self.grace_until:
                    if not self.break_armed:
                        if boss.posture>=.9*boss.posture_max:
                            self.rearm_since=self.rearm_since or now
                            if now-self.rearm_since>=.5:self.break_armed=True
                        else:self.rearm_since=None
                    if self.break_armed and (boss.posture<=0 or boss.hp<=1):
                        self.life_events+=1
                        self.grace_until=now+4
                        self.break_armed=False
                        self.rearm_since=None
                        if self.life_events>=self.lives:
                            self.outcome='win'; self.protected=True
                        self.game.set_hp_posture(self.game.find_chr(BOSS_HANDLE),boss.hp_max,boss.posture_max)
                if self.protected or now<self.grace_until or not self.break_armed:
                    self.game.set_hp_posture(self.game.find_chr(BOSS_HANDLE),boss.hp_max,boss.posture_max)
        except Exception as exc:
            self.outcome='monitor_error'
            self.error=f'{type(exc).__name__}: {exc}'

    def _stamp_boss_action(self,action_id,now=None):
        """Record when the boss's action changed, to 5 ms (9999 flickers mid-attack and is skipped)."""
        if action_id%100_000_000==9999 or action_id==getattr(self,'_boss_action_id',None):return
        self._boss_action_id=action_id
        if action_id%100_000_000==DEATHBLOW_ACTION:self.deathblows+=1
        self.boss_action=(action_id,time.perf_counter() if now is None else now)

    def close(self):
        self.stop_event.set(); self.thread.join(timeout=3); self.game.close()


class TutorialGenichiroEnv(SoldierEnv):
    def __init__(self,target='genichiro_tutorial',practice_lives=1,reward_mode='legacy',
                 guard_support=False,guard_mode='idle',diagnostics_path=None,optimizer_pause='menu',
                 life2_start_fraction=0.,life2_hp_range=(.25,.8),perilous_bonus=0.,perilous_counters=False,real_life2=False,lab_counters=False,**kwargs):
        if reward_mode not in ('legacy','net-posture','engagement'):raise ValueError('Unknown reward mode')
        if real_life2 and not life2_start_fraction:raise ValueError('real_life2 needs second-life starts')
        self.reward_mode=reward_mode
        self.guard_support=guard_support
        self.guard_mode=guard_mode
        self.optimizer_pause=optimizer_pause
        self._process_pause=None
        self.diagnostics_path=Path(diagnostics_path) if diagnostics_path else None
        if not CHECKPOINT.exists() or hashlib.sha256(CHECKPOINT.read_bytes()).hexdigest()!=CHECKPOINT_HASH:
            raise RuntimeError('Verified pre-fight checkpoint required')
        if not find_pid(): subprocess.Popen([str(GAME_EXE)],cwd=GAME_EXE.parent)
        end=time.monotonic()+20
        while not find_pid() and time.monotonic()<end: time.sleep(.2)
        kwargs.setdefault('loss_hp_fraction',.7)
        kwargs.setdefault('win_hp_fraction',1.)
        super().__init__(target=target,**kwargs)
        self.pad.trace_enabled=bool(self.diagnostics_path)
        if practice_lives not in (1,2): raise ValueError('Practice lives must be 1 or 2')
        self.lives=practice_lives
        if not 0<=life2_start_fraction<=1:raise ValueError('life2_start_fraction must be in [0, 1]')
        if life2_start_fraction and practice_lives!=2:raise ValueError('Second-life starts need practice_lives=2')
        low,high=life2_hp_range
        if life2_start_fraction and not self.loss_hp_fraction<low<=high<=1:raise ValueError('Second-life HP range must be above the loss threshold')
        self.life2_start_fraction,self.life2_hp_range=float(life2_start_fraction),(low,high)
        self.life2_rng=np.random.default_rng()
        # Second-life starts begin with a scripted real deathblow, so Genichiro opens his real
        # second life as in real fights (a long rage combo, action 41500), not an HP refill.
        self.real_life2=bool(real_life2)
        from sekirogym.envs.perilous import COUNTER_RESPONSES,LAB_RESPONSES,PerilousTracker
        responses=LAB_RESPONSES if lab_counters else COUNTER_RESPONSES if perilous_counters else None
        self.perilous=PerilousTracker(perilous_bonus,responses=responses)
        self.guardian=None
        self.menu_paused=False
        self.combat_ready=False
        self.need_restart=True
        self.recoveries=0
        self.verified_resets=0
        self.target_handle=BOSS_HANDLE
        self.menu_monitor=None
        self.playable_checks=0
        tracker=getattr(self.on_episode_end,'__self__',None)
        self.stop_file=getattr(tracker,'dir',ROOT/'runs/genichiro_setup')/'STOP'
        self.pad.tap('guard'); time.sleep(.2)

    def _attach_current(self):
        pid=find_pid()
        if not pid: return False
        if self.game.mem.pid!=pid or not self.game.mem.is_alive():
            self.game.close(); self.game=SekiroMemory(pid=pid,writable=True)
        return True

    def _pause(self,paused):
        if not self.combat_ready:return
        if not self._focus():
            self.pad.release_all()
            raise RuntimeError('Sekiro could not obtain foreground; no menu input sent')
        reading=self._menu_read(after=time.monotonic())
        # A grab or knockdown can block the menu for a few seconds, so retry (bounded).
        for attempt in range(8 if paused else 3):
            self._sync_pause_clock(reading.paused)
            if reading.paused==paused:return
            self.pad.release_all()
            # Release Start explicitly and use a longer press; short taps were sometimes missed.
            time.sleep(.1)
            self.pad.press('start');time.sleep(.25);self.pad.release('start')
            sent=time.monotonic()
            until=sent+2.5
            last_capture=sent
            while time.monotonic()<until:
                try:
                    reading=self._menu_read(after=last_capture,timeout=min(.6,until-time.monotonic()))
                    last_capture=reading.captured_at
                    if reading.paused==paused:break
                except RuntimeError:
                    if time.monotonic()>=until:break
            if reading.paused==paused:
                self._sync_pause_clock(paused)
                return
            me=self.game.read_player()
            boss=self.game.read_chr_by_handle(BOSS_HANDLE)
            print(f'[tutorial] menu retry {attempt+1}: requested_paused={paused}, '
                  f'observed_paused={reading.paused}, player_action={me.action_id if me else None}, '
                  f'boss_action={boss.action_id if boss else None}, scores={reading.scores}',flush=True)
        self._sync_pause_clock(reading.paused)
        if reading.paused!=paused:
            self.pad.release_all()
            self._save_setup_diagnostic('pause_open_failed' if paused else 'pause_close_failed')
            raise RuntimeError(f'Verified menu transition failed: requested_paused={paused}, '
                               f'observed_paused={reading.paused}, scores={reading.scores}; menu transition not verified')

    def _sync_pause_clock(self,paused):
        if self.menu_paused!=paused:
            now=time.perf_counter()
            if paused:self._pause_clock=now
            elif getattr(self,'_pause_clock',None) is not None:
                # Don't count optimizer pause time toward the boss move age.
                duration=max(0.,now-self._pause_clock)
                for track in (getattr(self,'t_track',None),getattr(self,'o_track',None)):
                    if track is not None:track.since+=duration
                self._pause_clock=None
            self.menu_paused=paused

    def _obs(self,cur,*,now=None):
        # The 10 Hz read sees a new boss action 0-0.1 s after it starts. When it does, take the start
        # time from the 5 ms guard thread instead, so the action timer (observation 7) is exact.
        tg=cur[1] if cur else None
        guard=getattr(self,'guardian',None)
        track=getattr(self,'t_track',None)
        if tg is not None and guard is not None and track is not None and tg.action_id!=track.action_id:
            action_id,since=getattr(guard,'boss_action',(None,None))
            current=time.perf_counter() if now is None else now
            if action_id==tg.action_id and since is not None and 0<=current-since<=.15:
                track.action_id,track.since=action_id,since
        return super()._obs(cur,now=now)

    def assert_playing(self):
        if not self._focus():
            self.pad.release_all()
            raise RuntimeError('Game lost foreground; no transitions accepted')
        reading=self._menu_read(timeout=.6)
        if reading.paused:
            self.pad.release_all()
            raise RuntimeError('Unexpected pause menu; refusing to count noncombat transitions')
        return reading

    def _menu_read(self,**kwargs):
        if self.menu_monitor is None:self.menu_monitor=MenuMonitor()
        return self.menu_monitor.read(**kwargs)

    def verify_playable(self):
        # A boss hit can stagger Wolf; retry rather than accept no response.
        for attempt in range(3):
            try:
                proof=self._probe_opposite_inputs()
                proof['attempts']=attempt+1
                return proof
            except RuntimeError as exc:
                if 'No verified response to opposite stick inputs' not in str(exc) or attempt==2:raise
                self.pad.move(0,0);self.pad.press('guard');time.sleep(.4)

    def verify_interactive_session(self):
        # Wait for the intro to finish before moving Wolf.
        self._pause(True)
        self._pause(False)
        proof=self.verify_playable()
        self._pause(True)
        return proof

    def _probe_opposite_inputs(self):
        """Prove opposite stick inputs produce opposite displacement, in prep only."""
        if not self.guardian or not self.guardian.protected:
            raise RuntimeError('Playable-input check requires preparation protection')
        self._pause(False)
        self.pad.press('guard')
        points=[]
        origin=self.game.read_player()
        if not origin:raise RuntimeError('Player unavailable during input verification')
        # Keep the boss out of sword range while testing input.
        dx,dz=self.start[0]-self.home[0],self.start[2]-self.home[2]
        distance=max((dx*dx+dz*dz)**.5,.01)
        self.game.set_position(self.target_ins,*self.home)
        self.game.set_player_position(self.home[0]+6*dx/distance,self.home[1]+.15,
                                      self.home[2]+6*dz/distance)
        time.sleep(.6)  # let physics settle
        try:
            me=self.game.read_player()
            if not me:raise RuntimeError('Player unavailable during input verification')
            points.append(me)
            # The first push after teleport/unpause is often swallowed by an animation,
            # so push right, left, right and accept any consecutive opposite pair.
            for direction in (1.,-1.,1.):
                self.assert_playing()
                self.pad.move(direction,0);time.sleep(.3);self.pad.move(0,0)
                point=self.game.read_player()
                if not point:raise RuntimeError('Player disappeared during input verification')
                points.append(point)
        finally:
            self.pad.move(0,0)
            self.game.set_player_position(origin.x,origin.y,origin.z)
            self.game.set_position(self.target_ins,*self.home)
        moves=[(q.x-p.x,q.z-p.z) for p,q in zip(points,points[1:])]
        pair=opposite_pair(moves)
        if pair is None:raise RuntimeError(f'No verified response to opposite stick inputs: {moves}')
        self.playable_checks+=1
        return dict(right_displacement=pair[0],left_displacement=pair[1],opposite=True)

    def _save_setup_diagnostic(self,reason):
        folder=self.stop_file.parent/'diagnostics'
        folder.mkdir(parents=True,exist_ok=True)
        path=folder/f'{time.time_ns()}_{reason}'
        try:
            me=self.game.read_player()
            report=dict(reason=reason,pid=self.game.mem.pid,player=dataclasses.asdict(me) if me else None,
                        target=self.game.target_handle(),game_foreground=self._focus())
            try:
                api=ctypes.WinDLL('xinput1_4')
                api.XInputGetState.argtypes=[ctypes.c_uint,ctypes.c_void_p]
                report['connected_controller_slots']=[i for i in range(4) if api.XInputGetState(i,ctypes.create_string_buffer(16))==0]
            except OSError:pass
            path.with_suffix('.json').write_text(json.dumps(report,indent=2))
            subprocess.run([sys.executable,str(ROOT/'scripts/capture_still.py'),str(path.with_suffix('.png'))],
                           cwd=ROOT,timeout=10,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            print(f'[tutorial] setup diagnostic: {path.name}',flush=True)
        except Exception as exc:
            print(f'[tutorial] diagnostic unavailable: {type(exc).__name__}: {exc}',flush=True)

    def _new_session(self):
        if self.guardian: self.guardian.close(); self.guardian=None
        if self.menu_monitor:self.menu_monitor.close();self.menu_monitor=None
        self.pad.release_all()
        self.game.close()
        restore_checkpoint()
        subprocess.Popen([str(GAME_EXE)],cwd=GAME_EXE.parent)
        self.recoveries+=1
        self.combat_ready=self.menu_paused=False
        self._pause_clock=None
        deadline=time.monotonic()+240
        diagnostic_after=time.monotonic()+45
        diagnostic_saved=False
        last_menu=last_lock=last_status=0.
        teleported=False
        aligned=False
        while time.monotonic()<deadline:
            if self.stop_file.exists(): raise RuntimeError('Stop requested during setup')
            if not self._attach_current(): time.sleep(.2); continue
            focused=self._focus()
            me=self.game.read_player()
            now=time.monotonic()
            if not me:
                if now-last_status>10:
                    print(f'[tutorial] waiting for player pid={self.game.mem.pid}, foreground={focused}',flush=True)
                    last_status=now
                if not diagnostic_saved and now>diagnostic_after:
                    self._save_setup_diagnostic('waiting_for_player');diagnostic_saved=True
                if focused and now-last_menu>2:
                    # Loading screens can miss a short tap.
                    self.pad.tap('jump',hold_s=.25); last_menu=now
                time.sleep(.1); continue
            if me.dead: raise RuntimeError('Died while preparing the restored tutorial')
            self.game.set_hp_posture(self.game.player_ins(),me.hp_max,me.posture_max)
            if self.guardian is None:
                boss_ins=self.game.find_chr(BOSS_HANDLE)
                self.guardian=TutorialGuard(self.game,boss_ins,self.lives,self.loss_hp_fraction)
            if not focused:
                self.pad.release_all()
                if now-last_status>10:
                    print('[tutorial] player valid but Sekiro foreground blocked; inputs suspended',flush=True)
                    last_status=now
                if not diagnostic_saved and now>diagnostic_after:
                    self._save_setup_diagnostic('foreground_blocked');diagnostic_saved=True
                time.sleep(.25);continue
            self.pad.press('guard')
            if not teleported or (me.x>-365 and me.action_id not in (700510,700511)):
                self.game.set_player_position(-372.168,-46.284,184.530)
                teleported=True
            boss=self.game.read_chr_by_handle(BOSS_HANDLE)
            if now-last_status>5:
                print(f'[tutorial] setup x={me.x:.1f} action={me.action_id} boss={boss.action_id if boss else None} lock={self.game.target_handle()}',flush=True)
                last_status=now
            # Combat has started once Wolf can move and the boss is locked on.
            if boss and boss.hp_max==1598 and boss.posture_max==660:
                if self.game.target_handle()==BOSS_HANDLE:
                    self.target_ins=self.game.find_chr(BOSS_HANDLE)
                    self.combat_ready=True
                    self.menu_paused=False
                    # Start well inside lock-on range.
                    dx,dz=me.x-boss.x,me.z-boss.z
                    distance=max((dx*dx+dz*dz)**.5,1.)
                    self.start=(boss.x+4*dx/distance,boss.y+.15,boss.z+4*dz/distance)
                    self.home=(boss.x,boss.y,boss.z)
                    self.zone=_P(*self.home)
                    CALIBRATION.parent.mkdir(parents=True,exist_ok=True)
                    CALIBRATION.write_text(json.dumps(dict(handle=BOSS_HANDLE,hp_max=boss.hp_max,
                                                          start=self.start,home=self.home,pid=self.game.mem.pid),indent=2))
                    try:
                        self.verify_interactive_session()
                    except RuntimeError as exc:
                        self.combat_ready=False
                        print(f'[tutorial] awaiting playable input response: {exc}',flush=True)
                        time.sleep(.2);continue
                    self.need_restart=False
                    print('[tutorial] combat acquired; reset position recorded',flush=True)
                    return
                if teleported and not aligned and me.x<-365:
                    aligned=self._face(boss.x,boss.z,step_s=.6)
                    self.pad.tap('lock_on'); time.sleep(.2)
                if aligned and self.game.target_handle()!=BOSS_HANDLE:
                    self.pad.move(0,1)
                else:
                    self.pad.move(0,0)
                if now-last_lock>.7:
                    self.pad.tap('lock_on'); last_lock=now
            if me.x>0: raise RuntimeError('Tutorial story exited during preparation; checkpoint remains available')
            time.sleep(.01)
        self._save_setup_diagnostic('setup_timeout')
        raise RuntimeError('Timed out waiting for playable tutorial combat; see saved setup diagnostics')

    def reset(self,*,seed=None,options=None):
        for attempt in range(2):
            try:
                return self._reset_once(seed=seed,options=options)
            except RuntimeError as exc:
                self.need_restart=True
                self.pad.release_all()
                print(f'[tutorial] reset recovery {attempt+1}/2: {exc}',flush=True)
                if attempt or self.stop_file.exists():raise

    def _ensure_reset_lock(self,cur):
        """Recover a dropped lock after the protected teleport/probe settles."""
        if not self.guardian or not self.guardian.protected:
            raise RuntimeError('Reset lock recovery requires preparation protection')
        for attempt in range(3):
            if not cur[0] or cur[0].dead or not cur[1]:break
            if cur[2]:return cur
            if self.stop_file.exists():raise RuntimeError('Stop requested during reset lock recovery')
            self.pad.tap('lock_on',hold_s=.15)
            time.sleep(.35)
            cur=self._read()
            if cur[2]:
                print(f'[tutorial] restored lock after input probe: attempt {attempt+1}',flush=True)
                return cur
        raise RuntimeError('Lock-on lost after playable-input verification and bounded reacquisition')

    def _prepare_terminal_pause(self):
        """Separate actors after the recorded episode, never during policy combat."""
        if not self.guardian or not self.guardian.protected:
            raise RuntimeError('Terminal pause preparation requires protection')
        me,boss,*_=self._read()
        if not me or me.dead or me.x>0 or not boss:return False
        # Move Wolf to the known entrance so attacks can't reach him during the menu.
        if not all((self.game.set_position(self.target_ins,*self.home),
                    self.game.set_player_position(*PREPARATION_ENTRANCE))):
            raise RuntimeError('Terminal pause preparation position write failed')
        self.pad.press('guard');time.sleep(1.2);self.pad.release_all()
        print('[tutorial] separated actors at known entrance after completed episode for pause',flush=True)
        return True

    def _pause_preparation(self):
        if not self.guardian or not self.guardian.protected:
            raise RuntimeError('Preparation pause requires protection')
        if getattr(self,'optimizer_pause','menu')=='process':
            if getattr(self,'_process_pause',None):return
            self._pause(False)
            self.pause(reason='preparation')
        else:self._pause(True)

    def _resume_preparation(self):
        self._resume_optimizer()
        self._pause(False)

    def _pause_completed_episode(self):
        if not self.guardian or not self.guardian.protected:
            raise RuntimeError('Completed episode pause requires protection')
        # Let hit-stun finish before freezing the game.
        if self.reward_mode=='engagement':self._prepare_terminal_pause()
        if getattr(self,'optimizer_pause','menu')=='process':self.pause(reason='terminal')
        else:self._pause(True)

    def _scripted_deathblow(self,timeout=10.):
        """Break Genichiro's posture and land a real deathblow, then wait until he gets up."""
        g=self.guardian;before=g.deathblows
        g.boss_hold=True
        try:
            end=time.monotonic()+timeout
            while g.deathblows==before:
                if time.monotonic()>end:raise RuntimeError('Scripted deathblow did not land')
                boss=self.game.read_chr_by_handle(BOSS_HANDLE)
                if not boss:raise RuntimeError('Boss lost during scripted deathblow')
                if boss.action_id%100_000_000!=POSTURE_BREAK_ACTION and boss.posture>1:
                    self.game.set_hp_posture(self.target_ins,None,1)
                self.pad.move(0,1 if _dist(self.game.read_player(),boss)>1.8 else 0)
                self.pad.tap('attack',.06);time.sleep(.12)
            self.pad.move(0,0)
            end=time.monotonic()+8
            while self.guardian.boss_action[0]%100_000_000==DEATHBLOW_ACTION and time.monotonic()<end:
                self.pad.press('guard');time.sleep(.02)
            self.pad.release_all()
        finally:
            g.boss_hold=False
        print(f'[tutorial] scripted real deathblow landed; real second life starts',flush=True)

    def _reset_once(self,*,seed=None,options=None):
        # After any real deathblow the boss stays on his real last life; reload for clean starts.
        if getattr(self,'real_life2',False) and self.guardian and self.guardian.deathblows:self.need_restart=True
        if self.need_restart or not self.combat_ready:
            self._resume_optimizer()
            self._new_session()
        elif getattr(self,'optimizer_pause','menu')!='process':self._resume_optimizer()
        self.guardian.protected=True
        self._pause_preparation()
        # A dead or stale actor is recovered by restoring the save file.
        me=self.game.read_player(); boss=self.game.read_chr_by_handle(BOSS_HANDLE)
        if not me or me.dead or not boss or me.x>0:
            self.need_restart=True
            self._resume_optimizer()
            self._new_session()
            me=self.game.read_player(); boss=self.game.read_chr_by_handle(BOSS_HANDLE)
        while time.monotonic()<self.guardian.grace_until:
            self._resume_preparation(); self.pad.press('guard'); time.sleep(.05)
        self._pause_preparation()
        self.target_ins=self.game.find_chr(BOSS_HANDLE)
        if not all((self.game.set_hp_posture(self.game.player_ins(),me.hp_max,me.posture_max),
                    self.game.set_hp_posture(self.target_ins,boss.hp_max,boss.posture_max),
                    self.game.set_player_position(*self.start),self.game.set_position(self.target_ins,*self.home))):
            raise RuntimeError('Tutorial reset write failed')
        self._resume_preparation(); self.pad.press('guard'); time.sleep(.15)
        # A teleport can drop lock-on; reacquire it under protection.
        until=time.monotonic()+12
        while self.game.target_handle()!=BOSS_HANDLE and time.monotonic()<until:
            if self.stop_file.exists(): raise RuntimeError('Stop requested during reset')
            boss=self.game.read_chr_by_handle(BOSS_HANDLE)
            me=self.game.read_player()
            if not boss or not me or me.dead:
                self.need_restart=True
                break
            if self.game.target_handle() is not None:
                self.pad.tap('lock_on'); time.sleep(.2)
            # If lock-on dropped, place Wolf on the arena-centre side of the boss.
            dx,dz=self.home[0]-boss.x,self.home[2]-boss.z
            distance=(dx*dx+dz*dz)**.5
            if distance<1:
                dx,dz=self.start[0]-boss.x,self.start[2]-boss.z
                distance=max((dx*dx+dz*dz)**.5,1.)
            self.game.set_player_position(boss.x+4*dx/distance,boss.y+.15,boss.z+4*dz/distance)
            time.sleep(.15)
            self._face(boss.x,boss.z,step_s=.25)
            self.pad.press('guard')
            self.pad.tap('lock_on'); time.sleep(.35)
        cur=self._read()
        if not cur[0] or not cur[1] or not cur[2]:
            self.need_restart=True
            raise RuntimeError(f'Reset lock-on verification failed: player={cur[0]}, boss={cur[1]}, target={self.game.target_handle()}')
        input_proof=self.verify_playable()
        # Undo the input probe and take a fresh first observation.
        self.game.set_player_position(*self.start)
        self.game.set_hp_posture(self.game.player_ins(),me.hp_max,me.posture_max)
        self.game.set_hp_posture(self.target_ins,boss.hp_max,boss.posture_max)
        time.sleep(.1)
        cur=self._ensure_reset_lock(self._read())
        fraction=getattr(self,'life2_start_fraction',0.)
        start_in_life2=fraction>0 and self.life2_rng.random()<fraction
        self.real_life2_start=bool(start_in_life2 and getattr(self,'real_life2',False))
        if self.real_life2_start:
            self._scripted_deathblow()
            cur=self._ensure_reset_lock(self._read())
        self.guardian.outcome=None
        self.guardian.terminal_player=None
        self.guardian.life_events=1 if start_in_life2 else 0
        self.guardian.break_armed=True
        self.guardian.rearm_since=None
        self.guardian.protected=False
        self.episode+=1; self.verified_resets+=1
        self.episode_id=time.monotonic_ns()
        self.life,self.steps,self.last_action=1,0,0
        self.start_life=1
        if start_in_life2:
            # First life counted as taken; the Wolf enters it hurt, as in real fights.
            fraction=float(self.life2_rng.uniform(*self.life2_hp_range))
            # A guard-thread refill that began while still protected can overwrite the first write.
            for _ in range(3):
                if not self.game.set_hp_posture(self.game.player_ins(),max(2,int(fraction*cur[0].hp_max)),cur[0].posture_max):
                    raise RuntimeError('Second-life start HP write failed')
                time.sleep(.05)
                cur=self._read()
                if cur[0] and cur[0].hp<=fraction*cur[0].hp_max+2:break
            else:raise RuntimeError('Second-life start HP not applied')
            self.life=self.start_life=2
        if getattr(self,'perilous',None):self.perilous.reset()
        self.t_track,self.o_track=_Track(),_Track()
        self.ep_return,self.ep_start=0.,time.time()
        self.prev=cur; self.t_next=time.perf_counter()+self.dt
        self.evasion_run=0
        self.disengaged_steps=0
        self.action_counts=[0]*10
        self.guard_overrides=0
        self.locked_steps=self.engaged_steps=0
        self.combat_totals=dict(dealt_hp=0.,dealt_post=0.,took_hp=0.)
        self.reward_audit=dict(posture_credit=0.,hp_credit=0.,hp_loss_cost=0.,
                               recovery_cost=0.,other_cost=0.,boundary_adjustment=0.)
        self.attack_steps=self.known_attack_steps=0
        if getattr(self,'observation_history',None):self.observation_history.clear()
        return self._obs(cur),dict(target=BOSS_HANDLE,practice_only=True,input_proof=input_proof)

    def step(self,action):
        self._resume_optimizer()
        requested_action=int(action)
        if not self.guardian.thread.is_alive(): raise RuntimeError('Tutorial monitor stopped')
        if self.menu_paused:
            # Keep damage taken during the menu transition for the next reward.
            self._pause(False); self.t_next=time.perf_counter()+self.dt
        self.assert_playing()
        command_time=time.perf_counter()
        before_state=None
        if getattr(self,'guard_support',False) or getattr(self,'diagnostics_path',None):
            before_state=self._read()
        if getattr(self,'guard_support',False):
            from sekirogym.hybrid import guard_idle_action
            action=guard_idle_action(requested_action,before_state,getattr(self,'guard_mode','idle'))
        overridden=int(action)!=requested_action
        self.guard_overrides=getattr(self,'guard_overrides',0)+int(overridden)
        self.guardian.protected=False
        before=self.guardian.outcome
        if not before and self.game.target_handle()!=BOSS_HANDLE and self.steps%10==0:
            self.pad.tap('lock_on')
        if not before: self._apply(int(action))
        self.last_action=int(action)
        self.action_counts[int(action)]+=1
        self.evasion_run=self.evasion_run+1 if int(action) in (4,9) else 0
        while (remaining:=self.t_next-time.perf_counter())>0: time.sleep(min(remaining,.002))
        late=time.perf_counter()-self.t_next
        self.t_next=time.perf_counter()+self.dt; self.steps+=1
        cur=self._read(); me,tg=cur[:2]
        outcome=self.guardian.outcome
        terminal_player=getattr(self.guardian,'terminal_player',None)
        if outcome=='loss' and terminal_player is not None:
            # The guardian may already have refilled HP; use the sample that crossed the threshold.
            me=terminal_player
            cur=(me,*cur[1:])
        info=dict(target=BOSS_HANDLE,late_s=late,practice_only=True)
        info.update(requested_action=requested_action,executed_action=int(action),
                    guard_override=overridden,guard_assistance=getattr(self,'guard_support',False))
        if getattr(self,'diagnostics_path',None):
            self.diagnostics_path.parent.mkdir(parents=True,exist_ok=True)
            def snapshot(state):
                return dict(player=dataclasses.asdict(state[0]) if state[0] else None,
                            boss=dataclasses.asdict(state[1]) if state[1] else None,locked=state[2])
            trace=dict(wall_time=time.time(),command_monotonic=command_time,
                       sampled_monotonic=time.perf_counter(),episode=self.episode,tick=self.steps,
                       episode_id=getattr(self,'episode_id',self.episode),
                       requested_action=requested_action,action=int(action),guard_override=overridden,
                       before=snapshot(before_state),**snapshot(cur),
                       submitted_button_events=self.pad.drain_events())
            with self.diagnostics_path.open('a') as output:output.write(json.dumps(trace)+'\n')
        reward=-.002; combat_part=-.002; term=trunc=False
        life_before_step=self.life
        observed_life=min(self.guardian.life_events+1,self.lives)
        if observed_life>self.life:
            reward+=3.
            self.life=observed_life
            print(f'[tutorial] simulated life 1 taken in episode {self.episode}',flush=True)
        if me and tg and self.prev[0] and self.prev[1]:
            pm,pt=self.prev[:2]
            shaped,components=combat_reward(pm,pt,me,tg,int(action),self.evasion_run,
                                           mode=self.reward_mode,
                                           state_refilled=bool(outcome or observed_life>life_before_step))
            info.update(components,boss_action=tg.action_id)
            self.disengaged_steps=disengagement_steps(getattr(self,'disengaged_steps',0),
                                                     components['distance'],self.reward_mode)
            if tg.attacking:
                self.attack_steps+=1
                self.known_attack_steps+=int(tg.action_id%100000000 in self.action_vocab)
            perilous=getattr(self,'perilous',None)
            bonus=perilous.update(tg.action_id%100_000_000,components['took_hp'],int(action),components['distance']) if perilous else 0.
            shaped+=bonus;info['perilous_bonus']=bonus
            reward+=shaped+.002
            combat_part=shaped
            self.reward_audit['posture_credit']+=6*components['dealt_post']
            self.reward_audit['hp_credit']+=8*components['dealt_hp']
            self.reward_audit['hp_loss_cost']+=4*components['took_hp']
            self.reward_audit['recovery_cost']+=components['posture_recovery_cost']
            self.reward_audit['other_cost']+=(components['posture_break_cost']+
                components['disengagement_cost']+components['evasion_spam_cost'])
            self.locked_steps+=int(cur[2])
            self.engaged_steps+=int(components['distance']<=5)
            for key in self.combat_totals:self.combat_totals[key]+=components[key]
        if not me or me.dead or outcome in ('died','lost_player','lost_target') or not tg:
            outcome='died'; reward-=5; term=True; self.need_restart=True
        elif outcome=='monitor_error': raise RuntimeError(self.guardian.error)
        elif outcome=='loss' or me.hp<=self.loss_hp_fraction*me.hp_max:
            outcome='loss'; reward-=5; term=True
        elif outcome=='win':
            outcome='win'; reward+=5; term=True
        elif outcome=='hp_safety_reset': trunc=True
        elif getattr(self,'disengaged_steps',0)>=30:
            outcome='disengaged';reward-=8;term=True
        elif self.steps>=self.max_steps: outcome='timeout'; reward-=5; trunc=True
        elif me.y<min(self.start[1],self.home[1])-5 or _dist(me,self.zone)>self.leash:
            outcome='left_zone'; reward-=5; trunc=True
        self.reward_audit['other_cost']+=.002
        self.reward_audit['boundary_adjustment']+=reward-combat_part
        self.ep_return+=reward
        self.prev=cur
        if term or trunc:
            # Freeze observation clocks before repositioning or waiting on menus.
            observation=self._obs(cur)
            self.guardian.protected=True; self.pad.release_all()
            info.update(result=outcome,episode=self.episode,ep_return=self.ep_return,ep_steps=self.steps,
                        episode_id=getattr(self,'episode_id',self.episode),
                        ep_seconds=time.time()-self.ep_start,lives_taken=self.guardian.life_events,recoveries=self.recoveries,
                        start_life=getattr(self,'start_life',1),
                        perilous=dict(self.perilous.stats) if getattr(self,'perilous',None) else None)
            info.update(action_counts=self.action_counts,lock_fraction=self.locked_steps/max(1,self.steps),
                        engaged_fraction=self.engaged_steps/max(1,self.steps),combat_totals=self.combat_totals,
                        attack_id_coverage=self.known_attack_steps/max(1,self.attack_steps))
            info.update(reward_mode=self.reward_mode,reward_audit=self.reward_audit)
            info['guard_overrides']=getattr(self,'guard_overrides',0)
            if self.on_episode_end: self.on_episode_end(info)
            # Save footage before a possibly long menu wait.
            try:
                self._pause_completed_episode()
            except RuntimeError as exc:
                # Return the transition even if the menu fails; reset restores from the save.
                self.pad.release_all();self.need_restart=True
                info['control_recovery_required']=True
                print(f'[tutorial] completed episode requires checkpoint recovery: {exc}',flush=True)
        else:
            observation=self._obs(cur)
        return observation,float(reward),term,trunc,info

    def quiesce_for_recovery(self):
        """Stop simulation after failed pause, preserving the collected rollout."""
        self._resume_optimizer()
        self.pad.release_all()
        if self.guardian:self.guardian.close();self.guardian=None
        if self.menu_monitor:self.menu_monitor.close();self.menu_monitor=None
        self.game.close()
        restore_checkpoint()
        self.need_restart=True;self.combat_ready=False;self.menu_paused=False

    def pause(self,reason='optimizer'):
        # Keep damage accumulated across an optimizer pause.
        if getattr(self,'optimizer_pause','menu')=='process' and not self.menu_paused:
            if getattr(self,'_process_pause',None):return
            from sekirogym.game.process_pause import ProcessPause
            if not self.guardian:raise RuntimeError('Optimizer pause requires an active guardian')
            try:pause=ProcessPause(self.game.mem.pid)
            except OSError as exc:raise RuntimeError('Optimizer process pause unavailable') from exc
            self.guardian.optimizer_paused=True
            try:pause.suspend()
            except Exception:
                self.guardian.optimizer_paused=False;pause.close();raise
            self._process_pause=pause;self._process_pause_started=time.perf_counter()
            self._process_pause_reason=reason
            print(f'[tutorial] process suspended for {reason}; combat stats preserved',flush=True)
        else:self._pause(True)

    def _resume_optimizer(self):
        pause=getattr(self,'_process_pause',None)
        if pause is None:return
        pause.close()
        duration=max(0.,time.perf_counter()-self._process_pause_started)
        # The first pause happens before the episode clocks exist.
        for track in (getattr(self,'t_track',None),getattr(self,'o_track',None)):
            if track is not None:track.since+=duration
        if getattr(self,'ep_start',None) is not None:self.ep_start+=duration
        self.t_next=time.perf_counter()+self.dt
        self._process_pause=None
        if self.guardian:self.guardian.optimizer_paused=False
        print(f'[tutorial] process resumed after {getattr(self,"_process_pause_reason","optimizer")} ({duration:.3f}s)',flush=True)

    def close(self):
        try:self._resume_optimizer();self._pause(True)
        except RuntimeError:self.pad.release_all()
        finally:
            if self.guardian:self.guardian.close()
            if getattr(self,'menu_monitor',None):self.menu_monitor.close()
            super().close()
