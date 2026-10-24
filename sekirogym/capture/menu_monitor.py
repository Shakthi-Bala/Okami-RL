"""Isolated, fast game-menu detector. It never sends inputs or opens a microphone."""
from dataclasses import dataclass
import multiprocessing as mp
from pathlib import Path
import time

TEMPLATES=Path(__file__).resolve().parents[2]/'docs/calibration/pause_menu.npz'
ROIS=((30,80,30,105),(15,80,850,945),(485,525,790,940))


class StableMenuState:
    """Reject animation frames until the same state persists for 300 ms."""
    def __init__(self):
        self.candidate=-1
        self.since=0.

    def update(self,state,now):
        if state not in (0,1):
            self.candidate=-1
            return -1
        if state!=self.candidate:
            self.candidate=state;self.since=now
            return -1
        return state if now-self.since>=.3 else -1


def classify_frame(frame,templates):
    import cv2
    import numpy as np
    if abs(frame.shape[1]/frame.shape[0]-16/9)>.04:return -1,[]
    gray=cv2.cvtColor(cv2.resize(frame,(960,540)),cv2.COLOR_BGR2GRAY)
    scores=[];errors=[]
    for i,(top,bottom,left,right) in enumerate(ROIS):
        patch=gray[top:bottom,left:right]
        reference=templates[f'roi_{i}']
        scores.append(float(cv2.matchTemplate(patch,reference,cv2.TM_CCOEFF_NORMED)[0,0]))
        errors.append(float(np.abs(patch.astype(float)-reference).mean()))
    # Any visible menu blocks gameplay, including its translucent animation.
    # Brightness/opacity must not turn a visible menu into a playing state.
    if sum(s>.6 for s in scores)>=2:return 1,scores
    if scores[1]>.95 and max(scores[0],scores[2])>.25:return 1,scores
    if max(scores)>.9:return -1,scores
    if sum(s<.5 for s in scores)>=2:return 0,scores
    return -1,scores


def _monitor(shared,stop):
    import dxcam
    import numpy as np
    from .recorder import sekiro_region
    templates=np.load(TEMPLATES)
    print('[menu-monitor] capture worker started',flush=True)
    camera=None
    failures=0
    last_status=0.
    stable=StableMenuState()
    while not stop.is_set():
        started=time.monotonic()
        try:
            region=sekiro_region()
            if not region:
                time.sleep(.2);continue
            if camera is None:camera=dxcam.create(output_color='BGR')
            frame=camera.grab(region=region,new_frame_only=False)
            if frame is not None:
                raw_state,scores=classify_frame(frame,templates)
                state=stable.update(raw_state,time.monotonic())
                with shared.get_lock():shared[:]=[time.monotonic(),state,*(scores or [-1]*3)]
                if state==-1 and time.monotonic()-last_status>5:
                    import cv2
                    cv2.imwrite(str(TEMPLATES.parents[1].parent/'runs/menu_monitor_ambiguous.png'),frame)
                    print(f'[menu-monitor] ambiguous frame {frame.shape}, scores={scores}',flush=True)
                    last_status=time.monotonic()
        except Exception as exc:
            failures+=1
            if failures<=5:print(f'[menu-monitor] capture error: {type(exc).__name__}: {exc}',flush=True)
            camera=None
        stop.wait(max(.01,.05-(time.monotonic()-started)))


@dataclass
class MenuReading:
    paused:bool
    captured_at:float
    scores:list


class MenuMonitor:
    def __init__(self):
        context=mp.get_context('spawn')
        self.shared=context.Array('d',[0,-1,-1,-1,-1])
        self.stop=context.Event()
        self.restarts=[]
        self._start()

    def _start(self):
        with self.shared.get_lock():self.shared[:]=[0,-1,-1,-1,-1]
        self.process=mp.get_context('spawn').Process(target=_monitor,args=(self.shared,self.stop),daemon=True)
        self.process.start()

    def read(self,*,after=0.,timeout=2.,max_age=.4):
        until=time.monotonic()+timeout
        while time.monotonic()<until:
            with self.shared.get_lock():stamp,state,*scores=self.shared[:]
            if stamp>after and time.monotonic()-stamp<=max_age and state in (0,1):
                return MenuReading(bool(state),stamp,scores)
            if not self.process.is_alive():
                self.restarts=[t for t in self.restarts if time.monotonic()-t<60]
                if len(self.restarts)>=3:raise RuntimeError('Game-menu capture repeatedly stopped; no transitions accepted')
                self.process.join(timeout=.1);self.restarts.append(time.monotonic());self._start()
            time.sleep(.02)
        with self.shared.get_lock():stamp,state,*scores=self.shared[:]
        raise RuntimeError(f'Game-menu state unavailable/ambiguous; age={time.monotonic()-stamp:.2f}s, '
                           f'state={state}, scores={scores}; no transitions accepted')

    def close(self):
        self.stop.set();self.process.join(timeout=2)
        if self.process.is_alive():self.process.terminate();self.process.join(timeout=2)
