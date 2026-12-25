"""Offline update policy and transfer tests. The installer suite uses real signed archives."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "wallhaven"))
import update_manager as updates


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("Updater.exe", "update-public.xml"):
            (self.root / name).touch()
        self.pkg = b"example portable"
        self.version = "0.10.0"
        self.info = dict(version="0.9.0", kind="portable")
        self.manifest = dict(version=self.version, notes="test", packages={
            kind: dict(file="wallhaven-gallery-0.10.0" + suffix + ".zip",
                       sha256=hashlib.sha256(self.pkg).hexdigest(), size=len(self.pkg))
            for kind, suffix in (("portable", "-portable"), ("slim", ""))})
        self.calls = []
        self.new()

    def new(self):
        (self.root / "build-info.json").write_text(json.dumps(self.info))
        self.manager = updates.UpdateManager(self.root)
        self.manager._stream = self.stream
        self.manager._verify = lambda: None

    def stream(self, url):
        self.calls.append(url)
        if url.endswith(".sig"):
            yield b"signature"
        elif url.endswith(".json"):
            yield json.dumps(self.manifest).encode()
        else:
            yield self.pkg

    def action(self, name, **kwargs):
        self.manager.handle(name, kwargs or {"version": self.version})
        for _ in range(500):
            state = self.manager.handle("status", {})
            if state["phase"] not in ("checking", "downloading"):
                return state
            time.sleep(.01)
        self.fail("worker did not finish")

    def test_skip_throttle_and_preferences(self):
        self.assertEqual(self.action("check")["phase"], "available")
        self.assertTrue(self.action("skip")["skipped"])
        self.new()
        self.manager.start()
        self.assertTrue(self.action("status")["skipped"])
        self.assertEqual(len(self.calls), 2)
        self.assertFalse(self.action("check")["skipped"])
        self.action("preferences", auto=False)
        self.new()
        self.assertFalse(self.action("status")["auto"])

    def test_installer_only_after_explicit_valid_download(self):
        self.action("check")
        with self.assertRaises(ValueError):
            self.action("install")
        with self.assertRaises(ValueError):
            self.action("download", version="9.9.9")
        self.assertEqual(self.action("download")["phase"], "ready")
        self.assertEqual((self.root / ".update/package.zip").read_bytes(), self.pkg)
        self.assertTrue(self.calls[-1].endswith("/wallhaven-gallery-0.10.0-portable.zip"))
        with patch.object(updates.subprocess, "Popen") as launch:
            self.manager.busy = lambda: True
            self.assertEqual(self.action("install")["error"], "busy")
            launch.assert_not_called()
            self.manager.busy = lambda: False
            self.assertEqual(self.action("install")["phase"], "installing")
            launch.assert_called_once()

    def test_slim_has_no_install(self):
        self.info["kind"] = "slim"
        self.new()
        self.assertEqual(self.action("check")["phase"], "available")
        with self.assertRaises(ValueError):
            self.action("download")

    def test_invalid_signature_or_asset_or_digest(self):
        with patch.object(self.manager, "_verify", side_effect=ValueError):
            self.assertEqual(self.action("check")["error"], "invalid")
        asset = self.manifest["packages"]["portable"]
        original = asset["file"]
        asset["file"] = "https://example.invalid/abc"
        self.assertEqual(self.action("check")["error"], "invalid")
        asset["file"] = original
        asset["sha256"] = "0" * 64
        self.action("check")
        self.assertEqual(self.action("download")["error"], "invalid")
        self.assertFalse((self.root / ".update/package.zip").exists())

    def test_cancel_during_download(self):
        self.action("check")
        gate = threading.Event()
        self.manager._stream = lambda url: (self.pkg for _ in range(1) if gate.wait(2))
        self.manager.handle("download", {"version": self.version})
        self.manager.handle("cancel", {})
        gate.set()
        self.assertEqual(self.action("status")["phase"], "available")
        self.assertFalse((self.root / ".update/package.zip").exists())

    def test_never_apply_old_or_unsigned_builds(self):
        self.info["version"] = "0.11.0"
        self.new()
        self.assertEqual(self.action("check")["phase"], "current")
        (self.root / "update-public.xml").unlink()
        self.new()
        self.manager.start()
        self.assertFalse(self.action("status")["enabled"])
        self.assertEqual(len(self.calls), 2)

    @unittest.skipUnless(os.name == "nt", "Windows session locks")
    def test_second_gallery_cannot_replace_or_install_shared_update(self):
        self.manager.register_session()
        self.addCleanup(self.manager.session.close)
        other = updates.UpdateManager(self.root)
        other.register_session()
        self.addCleanup(other.session.close)
        self.assertFalse(other.snapshot()["enabled"])
        self.action("check")
        self.action("download")
        with patch.object(updates.subprocess, "Popen") as launch:
            self.assertEqual(self.action("install")["error"], "busy")
            launch.assert_not_called()
            other.session.close()
            self.assertEqual(self.action("install")["phase"], "installing")
