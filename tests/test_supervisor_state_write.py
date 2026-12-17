"""supervisor.json swaps must survive a transient reader lock (Windows PermissionError)."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("supervise_tutorial", ROOT / "scripts" / "supervise_tutorial.py")
supervise = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervise)


class ReplaceStateTests(unittest.TestCase):
    def test_retries_through_transient_permission_error(self):
        with tempfile.TemporaryDirectory() as d:
            temp, target = Path(d) / "s.tmp", Path(d) / "s.json"
            temp.write_text("new"); target.write_text("old")
            real = Path.replace
            calls = []

            def flaky(self, dst):
                calls.append(1)
                if len(calls) < 3:
                    raise PermissionError(5, "Access is denied")
                return real(self, dst)

            with mock.patch.object(Path, "replace", flaky), mock.patch.object(supervise.time, "sleep"):
                self.assertTrue(supervise.replace_state(temp, target))
            self.assertEqual(len(calls), 3)
            self.assertEqual(target.read_text(), "new")

    def test_persistent_lock_still_raises(self):
        with tempfile.TemporaryDirectory() as d:
            temp, target = Path(d) / "s.tmp", Path(d) / "s.json"
            temp.write_text("new")

            def locked(self, dst):
                raise PermissionError(5, "Access is denied")

            with mock.patch.object(Path, "replace", locked), mock.patch.object(supervise.time, "sleep"):
                with self.assertRaises(PermissionError):
                    supervise.replace_state(temp, target, attempts=3)


class RepoRelativeTests(unittest.TestCase):
    def test_strips_checkout_location_in_all_spellings(self):
        root = supervise.ROOT
        text = "\n".join([
            str(root / "runs" / "a.zip"),                                   # plain Windows path
            str(root / "runs" / "b.zip").replace("\\", "\\\\"),        # JSON / repr escaped
            (root / "runs" / "c.zip").as_posix(),                            # forward slashes
        ])
        out = supervise.repo_relative(text)
        self.assertNotIn(str(root), out)
        self.assertNotIn(root.as_posix(), out)
        self.assertNotIn(str(root).replace("\\", "\\\\"), out)
        self.assertIn("a.zip", out)


if __name__ == "__main__":
    unittest.main()
