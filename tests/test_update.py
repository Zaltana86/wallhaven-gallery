"""Offline update policy and transfer tests. The installer suite uses real signed archives."""
import base64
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
        self.manifest = dict(version=self.version, release_tag="wallhaven-gallery-0.10.0", notes="test", packages={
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
        if url == "https://api.github.com/repos/Zaltana86/wallhaven-gallery/releases/latest":
            yield self.release()
        else:
            yield self.pkg

    def release(self, tag="wallhaven-gallery-0.10.0", copies=1):
        blob = base64.b64encode(json.dumps(self.manifest).encode()).decode()
        sig = base64.b64encode(b"signature").decode()
        marker = f"<!-- wallhaven-update-v1:{blob}:{sig} -->"
        return json.dumps(dict(tag_name=tag, draft=False, prerelease=False,
                               body="public notes\r\n\r\n" + marker * copies)).encode()

    def test_release_metadata_requires_single_signed_marker_and_matching_tag(self):
        for raw in (self.release(copies=0), self.release(copies=2), self.release(tag="other"),
                    self.release().replace(b"c2lnbmF0dXJl", b"!"), b"{}", b"x" * 530000):
            with self.subTest(size=len(raw)):
                self.manager._stream = lambda url: [raw]
                self.assertEqual(self.action("check")["error"], "invalid")
        self.manager._stream = self.stream
        self.assertEqual(self.action("check")["notes"], "test")
        self.assertEqual((self.root / ".update/update.json.sig").read_bytes(), b"signature")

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
        self.assertEqual(len(self.calls), 1)
        self.assertFalse(self.action("check")["skipped"])
        self.action("preferences", auto=False)
        self.new()
        self.assertFalse(self.action("status")["auto"])

    def test_manual_upgrade_ignores_only_verified_legacy_cache(self):
        self.manifest.pop("release_tag")
        self.manifest["version"] = "0.9.0"
        (self.manager.work / "update.json").write_text(json.dumps(self.manifest))
        self.manager._save(attempt=int(time.time()))
        self.manager.start()
        self.assertEqual(self.action("status")["phase"], "idle")
        self.assertFalse(self.calls)
        self.assertIsNone(self.manager.asset)
        with patch.object(self.manager, "_verify", side_effect=ValueError):
            self.manager.start()
            self.assertEqual(self.action("status")["error"], "invalid")
        self.manager._stream = lambda url: [self.release(tag="wallhaven-gallery-0.9.0")]
        self.assertEqual(self.action("check")["error"], "invalid")

    def test_release_requires_matching_version_for_download(self):
        self.info["version"] = "0.0.0"
        self.new()
        self.version = "0.9.0"
        tag = "wallhaven-gallery-0.9.0"
        self.manifest.update(version=self.version, release_tag=tag)
        name = "wallhaven-gallery-0.9.0-portable.zip"
        self.manifest["packages"]["portable"]["file"] = name
        self.manager._stream = lambda url: [self.release(tag=tag)]
        self.assertEqual(self.action("check")["url"], updates.RELEASES + "/tag/" + tag)
        self.manager._stream = self.stream
        self.assertEqual(self.action("download")["phase"], "ready")
        self.assertEqual(self.calls[-1], updates.RELEASES + "/download/" + tag + "/" + name)
        self.manifest["release_tag"] = "wallhaven-gallery-0.8.0"
        with self.assertRaises(ValueError):
            updates.release_metadata(self.release(tag=self.manifest["release_tag"]))

    def test_same_version_reinstall_cannot_offer_cached_cross_tag_package(self):
        self.manifest["release_tag"] = "wallhaven-gallery-0.9.0"
        (self.manager.work / "update.json").write_text(json.dumps(self.manifest))
        self.manager._save(attempt=int(time.time()))
        self.manager.start()
        self.assertEqual(self.action("status")["phase"], "idle")
        self.assertIsNone(self.manager.asset)
        self.manager._stream = lambda url: [self.release(tag=self.manifest["release_tag"])]
        self.assertEqual(self.action("check")["error"], "invalid")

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
        self.assertEqual(len(self.calls), 1)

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
