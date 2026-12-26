"""Rebuilding a ZIP must never disturb a running copy in dist/."""
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools import build_dist


class BuildDistTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dist = Path(tmp.name)
        for name, value in (("DIST", self.dist), ("build_launcher", self.launcher),
                            ("build_updater", lambda out, portable: None),
                            ("bundle_runtime", self.runtime)):
            mock = patch.object(build_dist, name, value)
            mock.start()
            self.addCleanup(mock.stop)

    @staticmethod
    def launcher(out):
        (out / "run-serve.exe").write_bytes(b"launcher")

    @staticmethod
    def runtime(out):
        (out / "python/DLLs").mkdir(parents=True)
        (out / "python/pythonw.exe").write_bytes(b"pythonw")
        (out / "python/DLLs/runtime.dll").write_bytes(b"runtime")

    def test_rebuild_while_portable_dll_is_open(self):
        slim, portable = build_dist.build_all()
        home = self.dist / portable.stem
        dll = home / "python/DLLs/runtime.dll"
        (home / "config.json").write_bytes(b"local config")
        (home / "wallpaper").mkdir()
        (home / "wallpaper/index.html").write_bytes(b"local gallery")
        (self.dist / slim.stem / "run-serve.exe").write_bytes(b"old launcher")
        # A previous build may be incomplete. Both archives must actually be replaced.
        slim.write_bytes(b"old")
        portable.write_bytes(b"old")
        with dll.open("rb"):
            self.assertEqual(build_dist.build_all(), [slim, portable])
        self.assertEqual((home / "config.json").read_bytes(), b"local config")
        self.assertEqual((home / "wallpaper/index.html").read_bytes(), b"local gallery")
        self.assertEqual(dll.read_bytes(), b"runtime")
        for archive in (slim, portable):
            root = archive.stem + "/"
            with zipfile.ZipFile(archive) as zf:
                self.assertEqual(zf.read(root + "run-serve.exe"), b"launcher")
                self.assertNotEqual(zf.read(root + "config.json"), b"local config")
                self.assertNotIn(root + "wallpaper/index.html", zf.namelist())
                self.assertEqual(root + "python/pythonw.exe" in zf.namelist(), archive == portable)
        self.assertEqual(len(list(self.dist.iterdir())), 4)

    def test_zip_write_failure_keeps_previous_archive_and_directory(self):
        archive = build_dist.build()
        before = archive.read_bytes()
        config = self.dist / archive.stem / "config.json"
        config.write_bytes(b"local config")
        with patch.object(zipfile.ZipFile, "write", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                build_dist.build()
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual(config.read_bytes(), b"local config")
        self.assertEqual(len(list(self.dist.iterdir())), 2)
