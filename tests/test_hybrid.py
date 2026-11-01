import dataclasses
import unittest
from sekirogym.game import CharacterState
from sekirogym.hybrid import guard_idle_action


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.me=CharacterState(1,320,320,120,120,0,0,0)
        self.boss=CharacterState(2,1598,1598,660,660,3,0,0,3003)

    def test_only_idle_near_a_locked_attacking_boss_becomes_guard(self):
        state=(self.me,self.boss,True,[])
        self.assertEqual(guard_idle_action(0,state),3)
        for action in range(1,10):self.assertEqual(guard_idle_action(action,state),action)
        for state in ((self.me,self.boss,False,[]),(self.me,None,True,[]),
                      (self.me,dataclasses.replace(self.boss,action_id=21000),True,[]),
                      (self.me,dataclasses.replace(self.boss,x=6),True,[]),
                      (self.me,dataclasses.replace(self.boss,hp=0),True,[])):
            self.assertEqual(guard_idle_action(0,state),0)

    def test_delayed_old_button_release_cannot_clobber_new_tap(self):
        import threading
        from collections import deque
        from types import SimpleNamespace
        from unittest.mock import patch
        from sekirogym.input.gamepad import Gamepad
        events=[];timers=[]
        class Timer:
            def __init__(self,delay,callback):self.callback=callback;timers.append(self)
            def start(self):pass
            def cancel(self):pass
        pad=Gamepad.__new__(Gamepad)
        pad._lock=threading.Lock();pad._timers={};pad.trace_enabled=False;pad._events=deque()
        pad._set=lambda name,down:events.append(down)
        pad._pad=SimpleNamespace(update=lambda:None)
        with patch('sekirogym.input.gamepad.threading.Timer',Timer):
            pad.tap('guard');pad.tap('guard')
        timers[0].callback()
        self.assertEqual(events,[True,True])
        timers[1].callback()
        self.assertEqual(events,[True,True,False])

    def test_threat_mode_replaces_the_observed_risky_tap_and_approach(self):
        state=(self.me,self.boss,True,[])
        for action in range(10):
            self.assertEqual(guard_idle_action(action,state,'threat'),3 if action in (0,2,5) else action)

    def test_assistance_flags_survive_checkpoint_roundtrip(self):
        import tempfile
        from pathlib import Path
        import gymnasium as gym
        from stable_baselines3 import PPO
        env=gym.make('CartPole-v1')
        try:
            model=PPO('MlpPolicy',env,n_steps=8,batch_size=8,device='cpu')
            model.sekiro_guard_support=True;model.sekiro_deathblow_assist=True;model.sekiro_guard_mode='threat'
            with tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/'hybrid.zip';model.save(path)
                restored=PPO.load(path,device='cpu')
            self.assertTrue(restored.sekiro_guard_support)
            self.assertTrue(restored.sekiro_deathblow_assist)
            self.assertEqual(restored.sekiro_guard_mode,'threat')
        finally:env.close()

    def test_guard_event_analysis_keeps_episode_boundaries(self):
        import json,tempfile
        from pathlib import Path
        from scripts.analyze_combat_trace import analyze
        rows=[]
        for episode,n in ((1,2),(2,5)):
            for tick in range(n):
                player=dict(hp=320,posture=120 if tick==0 else 110)
                rows.append(dict(episode=episode,tick=tick,wall_time=100+tick,
                    action=3,guard_override=True,boss=dict(action_id=3003),player=player,
                    before=dict(player=player)))
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'controller_trace.jsonl').write_text('\n'.join(json.dumps(row) for row in rows))
            result=analyze(folder)
        self.assertEqual([r['verified_guard_blocks'] for r in result['episodes']],[0,1])

    def test_trace_health_aggregation_includes_damage_between_action_intervals(self):
        import json,tempfile
        from pathlib import Path
        from scripts.analyze_combat_trace import analyze
        rows=[dict(episode=1,tick=1,wall_time=100,action=3,guard_override=True,
                   boss=dict(action_id=3003),player=dict(hp=320,posture=120),
                   before=dict(player=dict(hp=320))),
              dict(episode=1,tick=2,wall_time=100.1,action=3,guard_override=True,
                   boss=dict(action_id=3003),player=dict(hp=256,posture=120),
                   before=dict(player=dict(hp=256)))]
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'controller_trace.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
            result=analyze(folder)
        self.assertEqual(result['episodes'][0]['hp_lost'],64)

    def test_trace_analysis_does_not_merge_reused_episode_numbers_after_reload(self):
        import json,tempfile
        from pathlib import Path
        from scripts.analyze_combat_trace import analyze
        rows=[]
        for key,n in ((100,2),(200,3)):
            for tick in range(n):
                player=dict(hp=320,posture=120 if tick==0 else 110)
                rows.append(dict(episode=1,episode_id=key,tick=tick,wall_time=100+tick,
                    action=3,guard_override=True,boss=dict(action_id=3003),player=player,
                    before=dict(player=player)))
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'controller_trace.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
            result=analyze(folder)
            for row in rows:row.pop('episode_id')
            (folder/'controller_trace.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
            legacy=analyze(folder)
        self.assertEqual(len(result['episodes']),2)
        self.assertEqual([r['verified_guard_blocks'] for r in result['episodes']],[0,0])
        self.assertEqual(len(legacy['episodes']),2)
        self.assertEqual([r['verified_guard_blocks'] for r in legacy['episodes']],[0,0])
