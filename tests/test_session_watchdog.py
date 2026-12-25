import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.session_watchdog import Watchdog, fill, parse_time

PY = sys.executable


def plan(steps, seconds=30, **extra):
    return dict(deadline=time.time() + seconds, steps=steps, **extra)


class WatchdogTests(unittest.TestCase):
    def make(self, p, tmp, **kwargs):
        alerts, restores = [], []
        dog = Watchdog(p, tmp, notify=alerts.append, restore=lambda: restores.append(1),
                       sleep=lambda s: time.sleep(min(s, .05)), poll=.05, **kwargs)
        return dog, alerts, restores

    def test_repeat_step_runs_until_its_end_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            step = dict(name='fights', repeat=True, until=time.time() + 1.5,
                        cmd=[PY, '-c', 'import time; print("fight {n} seed {seed}"); time.sleep(.3)'])
            dog, alerts, restores = self.make(plan([step]), tmp)
            dog.run()
            self.assertGreaterEqual(dog.runs, 2)
            self.assertEqual(dog.failures, 0)
            self.assertIn('fight 1 seed 1', (Path(tmp) / 'fights_1.log').read_text())
            self.assertEqual(len(restores), 1)            # only the end-of-session restore

    def test_stalled_step_is_killed_restored_and_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            step = dict(name='hang', retries=1, cmd=[PY, '-c', 'import time; print("x", flush=True); time.sleep(60)'])
            dog, alerts, restores = self.make(plan([step], stall_minutes=.5 / 60), tmp)
            t0 = time.time()
            dog.run()
            self.assertLess(time.time() - t0, 20)
            self.assertEqual(dog.failures, 2)              # first try + one retry
            self.assertTrue(any('stalled' in a for a in alerts))
            self.assertTrue(any('giving up' in a for a in alerts))
            self.assertEqual(len(restores), 3)             # after each stall, and at the end

    def test_crash_then_next_step_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            crash = dict(name='crash', retries=0, cmd=[PY, '-c', 'raise SystemExit(3)'])
            ok = dict(name='ok', cmd=[PY, '-c', 'print("done")'])
            dog, alerts, _ = self.make(plan([crash, ok]), tmp)
            dog.run()
            self.assertTrue(any('exit code 3' in a for a in alerts))
            self.assertIn('done', (Path(tmp) / 'ok_1.log').read_text())

    def test_stop_file_and_low_disk_end_the_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            step = dict(name='s', repeat=True, cmd=[PY, '-c', 'print(1)'])
            dog, _, _ = self.make(plan([step]), tmp)
            (Path(tmp) / 'STOP').touch()
            self.assertEqual(dog.run(), 'STOP file')
            self.assertEqual(dog.runs, 0)
        with tempfile.TemporaryDirectory() as tmp:
            dog, _, _ = self.make(plan([step], min_free_gb=10), tmp)
            with patch('scripts.session_watchdog.free_gb', return_value=3.):
                self.assertIn('disk free', dog.run())

    def test_placeholders_and_times(self):
        self.assertEqual(fill(['--out', '{dir}/f_{n}', '{seed}'], dir='d', n=2, seed=1002, until_epoch=5),
                         ['--out', 'd/f_2', '1002'])
        self.assertEqual(parse_time(123.0), 123.0)
        self.assertGreater(parse_time('23:59'), parse_time('00:01'))


if __name__ == '__main__':
    unittest.main()
