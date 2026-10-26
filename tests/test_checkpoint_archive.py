import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from sekirogym.checkpoint_archive import archive_policy


class CheckpointArchiveTests(unittest.TestCase):
    def test_new_candidates_never_replace_parent_or_earlier_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/'latest.zip'
            def save(steps):
                with zipfile.ZipFile(source,'w') as model:
                    model.writestr('data',json.dumps(dict(num_timesteps=steps,_n_updates=steps//2)))
            def archive(role):
                return archive_policy(source,root/'archive',role=role,run='v9',date='2026-10-26')
            save(100)
            original=source.read_bytes()
            parent=archive('parent')
            previous=archive('latest_candidate')
            save(200)
            latest=archive('latest_candidate')
            self.assertNotEqual(previous['path'],latest['path'])
            self.assertEqual(Path(parent['path']).read_bytes(),original)
            self.assertEqual(Path(previous['path']).read_bytes(),original)
            self.assertEqual(latest['sha256'],hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(latest['collected_steps'],200)
            self.assertEqual(archive('latest_candidate')['path'],latest['path'])

    def test_partial_checkpoint_is_rejected_before_archiving(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/'latest.zip';source.write_bytes(b'partial save')
            with self.assertRaises(zipfile.BadZipFile):
                archive_policy(source,root/'archive',role='latest',run='v9',date='2026-10-26')
            self.assertFalse((root/'archive').exists())

    def test_real_evaluation_alternates_parent_and_candidate(self):
        from scripts.evaluate_tutorial_fight import evaluation_order
        self.assertEqual(evaluation_order(2,2),[0,1,0,1])
        self.assertEqual(evaluation_order(1,3),[0,0,0])


if __name__=='__main__':unittest.main()
