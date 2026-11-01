import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from sekirogym.game.process_pause import ProcessPause
from sekirogym.envs.tutorial_env import TutorialGenichiroEnv


class ProcessPauseTests(unittest.TestCase):
    def test_native_pause_freezes_only_verified_child_and_resumes_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'heartbeat'
            code='import pathlib,sys,time\np=pathlib.Path(sys.argv[1])\nwhile True:\n p.write_text(str(time.monotonic_ns()));time.sleep(.02)'
            child=subprocess.Popen([sys.executable,'-u','-c',code,str(path)],
                                   creationflags=subprocess.CREATE_NO_WINDOW)
            pause=None
            try:
                deadline=time.monotonic()+5
                while not path.exists() and time.monotonic()<deadline:time.sleep(.02)
                self.assertTrue(path.exists())
                with self.assertRaisesRegex(RuntimeError,'unexpected executable'):ProcessPause(child.pid)
                # WindowsApps executable aliases can launch the image under
                # python.exe rather than sys.executable's python3.13.exe name.
                for name in ('python.exe','python3.13.exe','python3.exe'):
                    try:pause=ProcessPause(child.pid,expected_name=name);break
                    except RuntimeError as exc:
                        if 'unexpected executable' not in str(exc):raise
                self.assertIsNotNone(pause)
                pause.suspend();pause.suspend()  # idempotent, not two suspension counts
                stamp=path.stat().st_mtime_ns;time.sleep(.15)
                self.assertEqual(path.stat().st_mtime_ns,stamp)
                pause.close();pause=None
                deadline=time.monotonic()+3
                while path.stat().st_mtime_ns==stamp and time.monotonic()<deadline:time.sleep(.02)
                self.assertNotEqual(path.stat().st_mtime_ns,stamp)
            finally:
                try:
                    if pause:pause.close()
                finally:child.terminate();child.wait(timeout=5)

    def test_environment_pauses_guardian_and_adjusts_observation_clocks(self):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.optimizer_pause='process';env.menu_paused=False;env._process_pause=None
        env.guardian=SimpleNamespace(optimizer_paused=False)
        env.game=SimpleNamespace(mem=SimpleNamespace(pid=123))
        env.t_track=SimpleNamespace(since=1.);env.o_track=SimpleNamespace(since=2.)
        env.ep_start=100.;env.dt=.1
        events=[]
        class Pause:
            def __init__(self,pid):assert pid==123
            def suspend(self):
                assert env.guardian.optimizer_paused;events.append('suspend')
            def close(self):
                assert env.guardian.optimizer_paused;events.append('resume')
        with patch('sekirogym.game.process_pause.ProcessPause',Pause), \
                patch('sekirogym.envs.tutorial_env.time.perf_counter',side_effect=[10.,12.,12.]):
            env.pause();env._resume_optimizer()
        self.assertEqual(events,['suspend','resume'])
        self.assertFalse(env.guardian.optimizer_paused)
        self.assertEqual((env.t_track.since,env.o_track.since,env.ep_start),(3.,4.,102.))
        self.assertIsNone(env._process_pause)
