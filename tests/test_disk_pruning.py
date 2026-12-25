import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


def write_attempt(folder, boss_actions):
    folder.mkdir(parents=True)
    (folder / 'fight.mp4').write_bytes(b'video')
    rows = [dict(seconds=i, boss=dict(action_id=a, hp=100)) for i, a in enumerate(boss_actions)]
    (folder / 'states.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))


class VideoPruningTests(unittest.TestCase):
    def test_keeps_deathblow_video_and_deletes_the_rest(self):
        from scripts.evaluate_tutorial_fight import prune_video
        with tempfile.TemporaryDirectory() as tmp:
            hit, miss = Path(tmp) / 'a1', Path(tmp) / 'a2'
            write_attempt(hit, [3025, 12000, 0])
            write_attempt(miss, [3025, 3006, 0])
            self.assertTrue(prune_video(hit))
            self.assertFalse(prune_video(miss))
            self.assertTrue((hit / 'fight.mp4').exists())
            self.assertFalse((miss / 'fight.mp4').exists())

    def test_keeps_video_without_telemetry(self):
        from scripts.evaluate_tutorial_fight import prune_video
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'a'
            folder.mkdir()
            (folder / 'fight.mp4').write_bytes(b'video')
            self.assertTrue(prune_video(folder))
            self.assertTrue((folder / 'fight.mp4').exists())


class BackupPruningTests(unittest.TestCase):
    def test_keeps_newest_automatic_backups_and_named_saves(self):
        from sekirogym.envs import tutorial_env
        with tempfile.TemporaryDirectory() as tmp:
            saves = Path(tmp) / 'saves'
            for i in range(25):
                (saves / f'{1798000000000000000 + i}_before_automatic_tutorial_restore').mkdir(parents=True)
            (saves / '20261019_125351Z_genichiro_tutorial_pre_fight').mkdir()
            with patch.object(tutorial_env, 'ROOT', Path(tmp)):
                tutorial_env.prune_restore_backups(keep=20)
            names = sorted(p.name for p in saves.iterdir())
            self.assertEqual(len(names), 21)
            self.assertIn('20261019_125351Z_genichiro_tutorial_pre_fight', names)
            self.assertNotIn(f'{1798000000000000000}_before_automatic_tutorial_restore', names)


if __name__ == '__main__':
    unittest.main()


class LifeMaskTests(unittest.TestCase):
    def test_mask_life_keeps_life_feature_at_first_life(self):
        from types import SimpleNamespace
        from sekirogym.envs.soldier_env import SoldierEnv, GENICHIRO_ACTION_VOCAB, _Track
        chr_ = lambda: SimpleNamespace(hp=100, hp_max=320, posture=50, posture_max=120, x=0., y=0., z=0.,
                                       attacking=False, action_id=21000)
        env = SimpleNamespace(life=2, lives=2, t_track=_Track(), o_track=_Track(), last_action=0,
                              action_vocab=GENICHIRO_ACTION_VOCAB)
        cur = (chr_(), chr_(), True, [])
        self.assertEqual(SoldierEnv._obs(env, cur, now=0.)[8], 1.)
        env.mask_life = True
        self.assertEqual(SoldierEnv._obs(env, cur, now=0.)[8], 0.)
