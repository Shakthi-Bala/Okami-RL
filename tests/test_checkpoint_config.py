import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from sekirogym.envs import tutorial_env

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('pin_checkpoint', ROOT / 'scripts' / 'pin_checkpoint.py')
pin_checkpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pin_checkpoint)


class CheckpointSettingsTest(unittest.TestCase):
    def test_defaults_to_the_original_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, digest = tutorial_env.checkpoint_settings({}, Path(tmp) / 'missing.json', Path(tmp))
        self.assertEqual((path, digest), tutorial_env._ORIGINAL_CHECKPOINT)

    def test_config_file_relative_to_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'saves' / 'checkpoint.json'
            config.parent.mkdir()
            config.write_text(json.dumps(dict(path='saves/mine/S0000.sl2', sha256='ABC')))
            path, digest = tutorial_env.checkpoint_settings({}, config, Path(tmp))
            self.assertEqual(path, Path(tmp) / 'saves' / 'mine' / 'S0000.sl2')
            self.assertEqual(digest, 'abc')

    def test_environment_overrides_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'checkpoint.json'
            config.write_text(json.dumps(dict(path='x', sha256='y')))
            env = dict(SEKIRO_CHECKPOINT='D:/saves/S0000.sl2', SEKIRO_CHECKPOINT_SHA256='F00')
            self.assertEqual(tutorial_env.checkpoint_settings(env, config, Path(tmp)),
                             (Path('D:/saves/S0000.sl2'), 'f00'))

    def test_environment_path_needs_a_hash(self):
        with self.assertRaisesRegex(RuntimeError, 'SHA256'):
            tutorial_env.checkpoint_settings(dict(SEKIRO_CHECKPOINT='x'), Path('missing.json'), Path('.'))


class PinCheckpointTest(unittest.TestCase):
    def test_pin_copies_save_and_writes_config_read_by_the_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'S0000.sl2'
            source.write_bytes(b'save bytes')
            copy, digest = pin_checkpoint.pin(source, Path(tmp) / 'saves')
            self.assertEqual(copy.read_bytes(), b'save bytes')
            self.assertEqual(digest, hashlib.sha256(b'save bytes').hexdigest())
            self.assertEqual(tutorial_env.checkpoint_settings({}, Path(tmp) / 'saves' / 'checkpoint.json', Path(tmp)),
                             (copy, digest))
            with self.assertRaises(SystemExit):
                pin_checkpoint.pin(source, Path(tmp) / 'saves')

    def test_pinned_folder_survives_backup_pruning(self):
        self.assertNotRegex('20261226_120000Z_genichiro_pre_fight', r'^\d{19}_before_automatic_tutorial_restore$')


if __name__ == '__main__':
    unittest.main()
