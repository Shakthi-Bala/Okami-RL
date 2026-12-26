import unittest
from types import SimpleNamespace
import itertools
import tempfile
from pathlib import Path
from unittest.mock import patch
from sekirogym.evaluation import TwoLifeEvidence


def boss(hp=1598, posture=660):
    return SimpleNamespace(hp=hp, hp_max=1598, posture=posture, posture_max=660)


class EvidenceTests(unittest.TestCase):
    def test_evaluation_recovers_lock_after_preparation_teleport_before_removing_guardian(self):
        from scripts.evaluate_tutorial_fight import prepare_fight_start
        from unittest.mock import Mock
        events=[]
        actors=(SimpleNamespace(hp_max=320,posture_max=120,dead=False),
                SimpleNamespace(hp_max=1598,posture_max=660,dead=False),False,[])
        guardian=SimpleNamespace(protected=False)
        def write(*args):
            self.assertTrue(guardian.protected)
            self.assertEqual(events[-1],'pause')
            return True
        def pause(value):events.append('pause' if value else 'play')
        def recover(cur):
            self.assertTrue(guardian.protected)
            self.assertEqual(events[-1],'play')
            events.append('relock')
            return (*cur[:2],True,[])
        env=SimpleNamespace(reset=Mock(),guardian=guardian,
            _prepare_terminal_pause=Mock(),_pause=pause,_read=Mock(return_value=actors),
            _ensure_reset_lock=Mock(side_effect=recover),start=(1,2,3),home=(4,5,6),
            target_handle=123,target_ins=456,game=SimpleNamespace(
                set_player_position=write,set_position=write,set_hp_posture=write,
                player_ins=lambda:1,target_handle=lambda:123))
        prepare_fight_start(env)
        self.assertEqual(events,['pause','play','relock','pause'])
        env._ensure_reset_lock.assert_called_once_with(actors)

    def test_after_file_restore_next_attempt_rebuilds_protected_session(self):
        from scripts.evaluate_tutorial_fight import restore_attempt_checkpoint
        from sekirogym.envs.tutorial_env import TutorialGenichiroEnv
        from unittest.mock import Mock
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian=None  # fight() removes it
        env.combat_ready=True
        env.need_restart=False
        env.menu_paused=True
        env.game=SimpleNamespace(close=Mock())
        restore=Mock()
        restore_attempt_checkpoint(env,restore)
        env.game.close.assert_called_once()
        restore.assert_called_once()
        self.assertFalse(env.combat_ready)
        self.assertFalse(env.menu_paused)
        env._new_session=Mock(side_effect=RuntimeError('new session requested'))
        with self.assertRaisesRegex(RuntimeError,'new session requested'):
            env._reset_once()
        env._new_session.assert_called_once()

    def test_posture_break_and_regeneration_are_not_a_life(self):
        e=TwoLifeEvidence()
        e.observe(boss(posture=0),0)
        e.observe(boss(),4)
        self.assertEqual(e.phase,1)
        self.assertFalse(e.victory_candidate(10))

    def test_missing_target_is_not_a_win(self):
        e=TwoLifeEvidence()
        e.observe(None,0)
        self.assertFalse(e.victory_candidate(30))

    def test_missing_target_cancels_unconfirmed_final_zero(self):
        e=TwoLifeEvidence(phase=2)
        e.observe(boss(hp=0,posture=0),1)
        e.observe(None,1.2)
        self.assertFalse(e.victory_candidate(10))

    def test_first_depletion_is_not_a_win(self):
        e=TwoLifeEvidence()
        e.observe(boss(hp=0,posture=0),0)
        self.assertFalse(e.victory_candidate(10))
        e.observe(boss(),4)
        self.assertEqual(e.phase,2)
        self.assertFalse(e.victory_candidate(10))

    def test_second_depletion_is_only_a_candidate(self):
        e=TwoLifeEvidence()
        e.observe(boss(hp=1,posture=0),1)
        e.observe(boss(),5)
        e.observe(boss(hp=0,posture=0),10)
        self.assertFalse(e.victory_candidate(10.1))
        self.assertTrue(e.victory_candidate(10.6))

    def test_second_life_depletion_to_one_hp_is_flagged(self):
        e=TwoLifeEvidence()
        e.observe(boss(hp=1,posture=0),62)
        self.assertIsNone(e.final_depleted_at)
        e.observe(boss(),66)
        e.observe(boss(hp=698,posture=0),167)
        self.assertIsNone(e.final_depleted_at)
        e.observe(boss(hp=1,posture=0),168)
        self.assertEqual(e.final_depleted_at,168)
        self.assertFalse(e.victory_candidate(200))

    def test_recovered_hp_cancels_final_candidate(self):
        e=TwoLifeEvidence(phase=2)
        e.observe(boss(hp=0,posture=0),10)
        e.observe(boss(),10.2)
        self.assertFalse(e.victory_candidate(11))

    def test_real_fight_continues_below_practice_loss_threshold_without_writes(self):
        from scripts.evaluate_tutorial_fight import fight

        class Memory:
            def __init__(self,allow_writes=False):
                self.mem=SimpleNamespace(pid=123)
                self._chr_cache={}
                self.allow_writes=allow_writes
                self.write_calls=0
            def close(self): pass
            def target_handle(self):return 0x1000C032
            def set_hp_posture(self,*args):
                if not self.allow_writes:raise AssertionError('Combat must never refill stats')
                self.write_calls+=1;return True
            def set_player_position(self,*args):
                if not self.allow_writes:raise AssertionError('Combat must never teleport')
                self.write_calls+=1;return True
            set_position=set_player_position
            def player_ins(self):return 1

        class Pad:
            def release_all(self): pass

        class Environment:
            target_handle=0x1000C032
            target_ins=456
            start=(-377,0,0)
            home=(-381,0,0)
            dt=.1
            def __init__(self,stop):
                self.stop_file=stop
                self.game=Memory(allow_writes=True)
                self.preparation_memory=self.game
                self.guardian=SimpleNamespace(close=lambda:None)
                self.samples=iter([boss(),boss(),boss(hp=1,posture=0),boss()]
                                  +[boss(hp=0,posture=0)]*20)
            def _new_session(self): pass
            def reset(self):self._new_session()
            def _prepare_terminal_pause(self):pass
            def _pause(self,value): pass
            def _ensure_reset_lock(self,cur):return cur
            def assert_playing(self): pass
            def _read(self):
                from sekirogym.game import CharacterState
                # 50 HP is well below the training environment's 70% cutoff.
                sample=next(self.samples)
                target=CharacterState(self.target_handle,sample.hp,sample.hp_max,
                                      sample.posture,sample.posture_max,-381,0,0)
                return CharacterState(1,50,320,120,120,-380,0,0),target,True,[]
            def _obs(self,cur): return [0]*48
            def _apply(self,action): pass
            pad=Pad()

        class Capture:
            returncode=None
            def __init__(self,command,**kwargs):
                Path(command[-1]).touch()
            def poll(self): return self.returncode
            def wait(self,timeout): self.returncode=0

        model=SimpleNamespace(predict=lambda obs,deterministic: (3,None))
        with tempfile.TemporaryDirectory() as directory:
            env=Environment(Path(directory)/'STOP')
            readonly=Memory()
            ticks=itertools.count(100,.2)
            with patch('sekirogym.game.SekiroMemory',return_value=readonly) as attach, \
                    patch('scripts.evaluate_tutorial_fight.subprocess.Popen',Capture), \
                    patch('scripts.evaluate_tutorial_fight.time.monotonic',side_effect=lambda:next(ticks)), \
                    patch('scripts.evaluate_tutorial_fight.time.sleep'):
                row=fight(env,model,Path(directory)/'attempt',30,False)
            attach.assert_called_once_with(pid=123,writable=False)
            self.assertIsNone(env.guardian)
            self.assertEqual(row['result'],'victory_candidate_requires_review')
            self.assertFalse(row['verified_full_win'])
            self.assertEqual(row['deathblow_inputs'],0)
            self.assertEqual(env.preparation_memory.write_calls,6)
            self.assertEqual(readonly.write_calls,0)


if __name__=='__main__':
    unittest.main()
