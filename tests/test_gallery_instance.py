"""Use isolated copies of the real gallery service without opening a browser."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

from tools import build_dist
import gallery_instance


@unittest.skipUnless(os.name == "nt", "Windows gallery single instance")
class GalleryInstanceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def install(self, name):
        home = self.root / name
        build_dist.copy_tree(build_dist.SRC / "wallhaven", home / "wallhaven", {".py"})
        build_dist.copy_tree(build_dist.SRC / "wallhaven/web", home / "wallhaven/web",
                             {".json", ".css", ".js"})
        (home / "config.json").write_text('{"out_root":"library"}')
        return home

    def launch(self, home, *args):
        proc = subprocess.Popen(
            [sys.executable, "-B", "wallhaven/wall_serve.py", "--no-open", *args],
            cwd=home, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace")
        self.addCleanup(self.stop, proc)
        return proc

    @staticmethod
    def stop(proc):
        if proc.poll() is None:
            proc.kill()
        if not proc.stdout.closed:
            proc.communicate(timeout=5)

    def ready(self, home, proc):
        state = home / "wallhaven/app_state.json"
        for _ in range(150):
            if proc.poll() is not None:
                self.fail(proc.communicate()[0])
            if state.exists():
                port = json.loads(state.read_bytes())["port"]
                client = HTTPConnection("127.0.0.1", port, timeout=1)
                try:
                    client.request("GET", "/api/state")
                    self.assertEqual(client.getresponse().status, 200)
                    return port
                except OSError:
                    pass
                finally:
                    client.close()
            time.sleep(.05)
        self.fail("Gallery did not start")

    def test_duplicate_preserves_state_and_crash_releases_lock(self):
        home = self.install("Gallery 图")
        first = self.launch(home)
        port = self.ready(home, first)
        state = home / "wallhaven/app_state.json"
        before = state.read_bytes()
        duplicate = self.launch(home)
        output, _ = duplicate.communicate(timeout=5)
        self.assertEqual(duplicate.returncode, 0, output)
        self.assertIn("already running", output)
        self.assertEqual(state.read_bytes(), before)
        self.assertEqual(self.ready(home, first), port)
        other = self.install("Other")
        self.assertNotEqual(self.ready(other, self.launch(other)), port)
        self.stop(first)
        self.ready(home, self.launch(home))

    def test_simultaneous_launch_has_one_winner(self):
        home = self.install("Race")
        procs = [self.launch(home) for _ in range(3)]
        for _ in range(150):
            running = [p for p in procs if p.poll() is None]
            if len(running) <= 1:
                break
            time.sleep(.05)
        self.assertEqual(len(running), 1)
        self.ready(home, running[0])
        for proc in procs:
            if proc != running[0]:
                self.assertEqual(proc.returncode, 0)
                self.assertIn("already running", proc.communicate()[0])

    def test_duplicate_uses_own_browser_pid_and_falls_back_to_prompt(self):
        with (gallery_instance.GalleryInstance(self.root) as first,
              gallery_instance.GalleryInstance(self.root) as second,
              patch.object(gallery_instance, "_activate_window", return_value=True) as activate,
              patch.object(gallery_instance.ctypes.windll.user32, "MessageBoxW") as prompt):
            self.assertTrue(first.primary)
            self.assertFalse(second.primary)
            first.register_browser(12345)
            second.notify_duplicate(headless=False)
            activate.assert_called_once_with(12345)
            prompt.assert_not_called()
            with patch.object(second, "_activate", return_value=False):
                second.notify_duplicate(headless=False)
            prompt.assert_called_once()
        with gallery_instance.GalleryInstance(self.root) as next_run:
            self.assertTrue(next_run.primary)
