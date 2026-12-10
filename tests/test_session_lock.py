from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import patch

from game import app
from game.session_lock import ProfileInUse, lock_profile


class SessionLockTests(unittest.TestCase):
    def test_second_launch_cannot_load_or_replace_progress(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "preferences.json"
            save = path.with_name("cafe-save.json")
            save.write_bytes(b"existing progress")
            with (
                lock_profile(path),
                patch.object(app, "preferences_path", return_value=path),
                patch.object(app, "Application") as application,
                patch.object(app, "show_launch_error") as notice,
            ):
                app.main()
                application.assert_not_called()
                self.assertIn("already open", notice.call_args.args[1])
                self.assertEqual(save.read_bytes(), b"existing progress")
            with lock_profile(path):
                self.assertEqual(save.read_bytes(), b"existing progress")

    def test_process_exit_and_forced_termination_release_lock(self):
        worker = """
from pathlib import Path
import sys
from game.session_lock import lock_profile
path = Path(sys.argv[1])
with lock_profile(path):
    path.with_suffix('.ready').touch()
    sys.stdin.read()
"""
        for forced in (False, True):
            with self.subTest(forced=forced), TemporaryDirectory() as folder:
                path = Path(folder) / "preferences.json"
                with subprocess.Popen([sys.executable, "-c", worker, str(path)], stdin=subprocess.PIPE) as child:
                    try:
                        deadline = monotonic() + 8
                        while not path.with_suffix(".ready").exists() and child.poll() is None and monotonic() < deadline:
                            sleep(.025)
                        self.assertTrue(path.with_suffix(".ready").exists())
                        with self.assertRaises(ProfileInUse), lock_profile(path):
                            self.fail("Second process acquired the same profile lock")
                        if forced:
                            child.kill()
                        else:
                            child.stdin.close()
                        child.wait(timeout=8)
                        with lock_profile(path):
                            self.assertTrue(path.with_name("cafe-session.lock").exists())
                    finally:
                        if child.poll() is None:
                            child.kill()
