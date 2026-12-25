"""Offline tests for the shared downloader and its gallery worker."""
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "wallhaven"))
import download_manager as D
import wallpaper as W


def item(pid, height=1080):
    return pid, "https://example.invalid/" + pid + ".jpg", 1920, height, "wh", "sfw"


class DownloadTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.cfg = W.Config(source="konachan", query="trees", count=2, proxy="", sleep=1,
                            archive_file=root / "archive", out_root=root, index_root=root,
                            index_out=root / "wall.html", make_wall=False)
        self.manager = D.DownloadManager()
        self.patch(W, "rebuild_index", return_value=True)
        self.patch(W, "make_session")
        self.patch(W, "log")
        self.addCleanup(self.manager.shutdown)

    def patch(self, obj, attr, **kwargs):
        p = patch.object(obj, attr, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def fetch(self, callback):
        p = patch.dict(W.FETCHERS, {"konachan": callback})
        self.addCleanup(p.stop)
        p.start()

    def wait(self, *states):
        until = time.monotonic() + 5
        while time.monotonic() < until:
            data = self.manager.status()
            if data["state"] in states:
                return data
            time.sleep(.01)
        self.fail(self.manager.status())

    @staticmethod
    def write(session, url, dest, cfg, **kwargs):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fixture")
        return True

    def test_batch_and_previews(self):
        self.cfg.queries = ["sky", "sea"]
        self.fetch(lambda s, cfg, *a, **k: ([item("bad", 200), item(cfg.query), item("fail")], False, 3))
        self.patch(W, "download", side_effect=lambda *a, **k: "fail" not in a[1] and self.write(*a, **k))
        self.manager.start(self.cfg)
        result = self.wait("completed")
        self.assertEqual([result[k] for k in ("group", "total", "saved", "failed", "duplicates", "mismatched")],
                         [2, 4, 2, 2, 6, 2])
        self.assertTrue(result["indexed"])
        self.assertEqual(self.cfg.archive_file.read_text().splitlines(), ["sky", "sea"])
        self.assertIn("sea", result["recent"][0])
        self.assertTrue(all((self.cfg.out_root / path).is_file() for path in result["recent"]))
        W.rebuild_index.assert_called_once()

    def test_pause_resume_stop_snapshot(self):
        entered, release, second = threading.Event(), threading.Event(), threading.Event()
        self.cfg.queries = ["trees", "birds"]
        self.cfg.count = 3
        self.fetch(lambda *a, **k: ([item("a"), item("b"), item("c")], False, 0))

        def delayed(*a, **k):
            (entered if "a.jpg" in a[1] else second).set()
            release.wait(3)
            release.clear()
            return self.write(*a, **k)

        self.patch(W, "download", side_effect=delayed)
        self.manager.start(self.cfg)
        self.assertTrue(entered.wait(2))
        self.cfg.queries.clear()
        self.cfg.count = 1
        with self.assertRaises(RuntimeError):
            self.manager.start(self.cfg)
        self.manager.control("pause")
        release.set()
        self.wait("paused")
        self.assertFalse(second.wait(.1))
        self.manager.control("resume")
        self.assertTrue(second.wait(2))
        self.manager.control("stop")
        release.set()
        result = self.wait("stopped")
        self.assertEqual((result["saved"], result["total"]), (2, 6))
        self.assertTrue(result["indexed"])
        self.assertEqual(self.cfg.archive_file.read_text().splitlines(), ["a", "b"])
        self.assertTrue((self.cfg.out_root / "trees" / "index.csv").exists())

    def test_errors_are_sanitized_and_index_is_independent(self):
        def failure(*a, **k):
            raise RuntimeError("https://user:password@example.invalid/?apikey=fake_secret")

        self.fetch(failure)
        self.manager.start(self.cfg)
        result = self.wait("failed")
        self.assertTrue(result["error"])
        self.assertNotIn("fake_secret", str(result))
        self.assertNotIn("password", str(result))
        self.fetch(lambda *a, **k: ([], False, 0))
        W.rebuild_index.return_value = False
        self.manager.start(self.cfg)
        result = self.wait("completed")
        self.assertFalse(result["indexed"])
        self.assertTrue(result["error"])

    def test_shutdown_while_paused(self):
        self.cfg.sleep = 60
        self.fetch(lambda *a, **k: ([item("a")], True, 0))
        self.patch(W, "download", side_effect=self.write)
        self.manager.start(self.cfg)
        self.wait("running")
        self.manager.control("pause")
        self.wait("paused")
        self.manager.shutdown()
        self.assertEqual(self.manager.status()["state"], "stopped")

    def test_web_fallback_streams_to_disk_and_skips_duplicate(self):
        self.cfg.source = "wallhaven"
        self.cfg.count = 1
        self.patch(W, "load_api_key", return_value="")
        self.patch(W, "load_auth_cookies", return_value=0)
        self.patch(W, "sleep_random")
        session = W.make_session.return_value
        search, details, image = MagicMock(), MagicMock(), MagicMock()
        search.status_code = 200
        search.text = '<figure data-wallpaper-id="abc123" class="thumb-sfw">'
        details.text = '<img src="https://w.wallhaven.cc/full/ab/abc123.jpg"> 1920x1080'
        image.__enter__.return_value.iter_content.return_value = [b"abc", b"xyz"]
        session.get.side_effect = [search, details, image, search]
        self.manager.start(self.cfg)
        result = self.wait("completed")
        path = self.cfg.out_root / result["recent"][0]
        self.assertEqual(path.read_bytes(), b"abcxyz")
        self.assertIn("topRange=1y", session.get.call_args_list[0].args[0])
        self.assertFalse(list(self.cfg.out_root.rglob("*.part")))
        self.cfg.random_fallback = False
        self.manager.start(self.cfg)
        again = self.wait("completed")
        self.assertEqual((again["duplicates"], again["saved"], again["recent"]), (1, 0, []))
        self.assertEqual(session.get.call_count, 4)

    def test_command_line_still_runs_without_manager(self):
        self.patch(W, "setup_logging")
        self.patch(W, "detect_native_resolution", return_value="")
        self.fetch(lambda *a, **k: ([item("a"), item("b")], False, 0))
        self.patch(W, "download", side_effect=self.write)
        W.main(self.cfg)
        self.assertEqual(self.cfg.archive_file.read_text().splitlines(), ["a", "b"])
        self.assertEqual(self.manager.status()["state"], "idle")
        W.rebuild_index.assert_called_once()


if __name__ == "__main__":
    unittest.main()
