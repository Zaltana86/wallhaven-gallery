"""Signed, stable-channel gallery updates. No account session or client-supplied URLs."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import time

import requests

RELEASES = "https://github.com/Zaltana86/wallhaven-gallery/releases"
LATEST = RELEASES + "/latest"
LATEST_API = "https://api.github.com/repos/Zaltana86/wallhaven-gallery/releases/latest"
MARKER = "<!-- wallhaven-update-v1:"
DAY = 86400
MAX_MANIFEST = 128 * 1024
MAX_PACKAGE = 256 * 1024 * 1024


def release_tag(manifest):
    """0.9.1 replaces just the binaries of the existing 0.9.0 release."""
    version = manifest["version"]
    version_tuple(version)
    expected = "wallhaven-gallery-" + version
    tag = manifest["release_tag"]
    if tag != expected and (version, tag) != ("0.9.1", "wallhaven-gallery-0.9.0"):
        raise ValueError("unexpected release tag")
    return tag


def release_metadata(response):
    """Unpack the opaque signed bytes. Only the installed verifier establishes trust."""
    data = json.loads(response)
    if data["draft"] is not False or data["prerelease"] is not False:
        raise ValueError("not a stable release")
    body = data["body"]
    if not isinstance(body, str) or body.count(MARKER) != 1:
        raise ValueError("expected a single signed update")
    encoded = body.split(MARKER)[1].strip()
    if not encoded.endswith(" -->"):
        raise ValueError("incomplete update")
    payload, signature = encoded[:-4].split(":")
    raw = base64.b64decode(payload, validate=True)
    sig = base64.b64decode(signature, validate=True)
    if len(raw) > MAX_MANIFEST or not 0 < len(sig) <= 1024:
        raise ValueError("invalid update size")
    # Reject tag mismatches before caching, including on the next offline startup.
    if data["tag_name"] != release_tag(json.loads(raw)):
        raise ValueError("release tag mismatch")
    return raw, sig


def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", value):
        raise ValueError("invalid version")
    return tuple(map(int, value.split(".")))


def _write(path, content):
    f = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(content)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class UpdateManager:
    """One writer for the check/download state. All operations return a flat UI snapshot."""

    def __init__(self, root, proxy=lambda: "", busy=lambda: False):
        self.root = Path(root).resolve()
        self.work = self.root / ".update"
        self.exe = self.root / "Updater.exe"
        self.proxy, self.busy = proxy, busy
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.prefs = dict(auto=True, attempt=0, last_check=0, skip="")
        self.state = dict(current="", kind="source", phase="idle", enabled=False,
                          version="", notes="", size=0, received=0, error="", url=LATEST)
        self.asset = None
        self.session = None
        try:
            build = self.root / "build-info.json"
            if not build.exists():
                source = self.root.parent / "tools/version.txt"
                if self.root.name == "src" and source.is_file():
                    self.state["current"] = source.read_text(encoding="utf-8-sig").strip()
                return
            info = json.loads(build.read_bytes())
            version_tuple(info["version"])
            if info["kind"] not in ("portable", "slim"):
                return
            self.state.update(current=info["version"], kind=info["kind"])
            if not (self.root / "update-public.xml").is_file() or not self.exe.is_file():
                return
            self.work.mkdir(exist_ok=True)
            if getattr(self.work.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return
            pref = self.work / "preferences.json"
            if pref.is_file():
                data = json.loads(pref.read_bytes())
                for key, default in self.prefs.items():
                    if type(data.get(key)) is type(default):
                        self.prefs[key] = data[key]
            self.state["enabled"] = True
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            # A damaged or read-only installation must still open the gallery.
            return

    def register_session(self):
        """One lock byte per gallery. Only the first instance may write shared downloads."""
        if not self.state["enabled"] or os.name != "nt":
            return
        import msvcrt
        try:
            self.session = (self.work / "sessions").open("a+b")
        except PermissionError:
            # The installer holds the session file exclusively even while
            # staging, before the recovery journal exists.
            if (self.work / "pending.json").exists():
                raise SystemExit("正在安装更新")
            try:
                (self.work / "sessions").open("rb").close()
            except PermissionError:
                raise SystemExit("正在安装更新")
            except OSError:
                pass
            self.state.update(enabled=False, error="disk")
            return
        except OSError:
            self.state.update(enabled=False, error="disk")
            return
        for slot in range(128):
            self.session.seek(slot)
            try:
                msvcrt.locking(self.session.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                continue
            if slot:
                self.state.update(enabled=False, error="busy")
            return
        raise SystemExit("正在安装更新，或图库实例过多")

    def _save(self, **changes):
        settings = {**self.prefs, **changes}
        _write(self.work / "preferences.json", json.dumps(settings).encode())
        self.prefs = settings

    def start(self):
        with self.lock:
            if not self.state["enabled"]:
                return
            try:
                rollback = self.work / "rollback"
                if rollback.exists():
                    self.state.update(phase="error", error="rollback")
                    rollback.unlink()
                elif self.prefs["auto"]:
                    if not 0 <= time.time() - self.prefs["attempt"] < DAY:
                        self._check(False)
                    elif (self.work / "update.json").is_file():
                        self._launch("checking", self._cached)
            except OSError:
                self.state.update(phase="error", error="disk")

    def snapshot(self):
        with self.lock:
            return dict(self.state, auto=self.prefs["auto"], last_check=self.prefs["last_check"],
                        skipped=bool(self.state["version"] and self.prefs["skip"] == self.state["version"]))

    def handle(self, action, data):
        with self.lock:
            phase = self.state["phase"]
            if action == "status":
                return self.snapshot()
            if not self.state["enabled"] or phase == "installing":
                raise ValueError("disabled")
            version = self.state["version"]
            matches = version and data.get("version") == version
            try:
                if action == "preferences" and type(data.get("auto")) is bool:
                    self._save(auto=data["auto"])
                elif action == "check" and phase not in ("checking", "downloading"):
                    self._check(True)
                elif action == "skip" and matches and phase == "available":
                    self._save(skip=version)
                elif action == "cancel" and phase == "downloading":
                    self.cancel.set()
                elif (action == "download" and matches and self.asset and
                      phase in ("available", "error") and self.state["kind"] == "portable"):
                    self.cancel.clear()
                    self.state["received"] = 0
                    self._launch("downloading", self._download)
                elif action == "install" and matches and phase == "ready" and self.state["kind"] == "portable":
                    if self.busy():
                        self.state["error"] = "busy"
                    else:
                        self._install()
                else:
                    raise ValueError("invalid")
            except OSError:
                self.state["error"] = "disk"
            return self.snapshot()

    def _launch(self, phase, job):
        def run():
            try:
                job()
                return
            except requests.RequestException:
                error = "network"
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                error = "invalid"
            except OSError:
                error = "disk"
            except Exception:
                error = "failed"
            with self.lock:
                self.state.update(phase="error", error=error)

        self.state.update(phase=phase, error="")
        threading.Thread(target=run, daemon=True, name="gallery-update").start()

    def _stream(self, url):
        # Never reuse the Wallhaven session, API key, browser cookies or .netrc.
        with requests.Session() as session:
            session.trust_env = False
            proxy = self.proxy()
            if proxy:
                session.proxies["https"] = proxy
            with session.get(url, stream=True, timeout=(5, 15)) as response:
                response.raise_for_status()
                yield from response.iter_content(64 * 1024)

    def _check(self, manual):
        self._save(attempt=int(time.time()), **({"skip": ""} if manual else {}))
        self.state.update(version="", notes="", size=0, received=0, url=LATEST)
        self.asset = None

        def fetch():
            content = bytearray()
            for block in self._stream(LATEST_API):
                content.extend(block)
                if len(content) > 512 * 1024:
                    raise ValueError("oversized release")
            raw, signature = release_metadata(content)
            # Private installer cache only. No manifest or signature assets on GitHub.
            _write(self.work / "update.json", raw)
            _write(self.work / "update.json.sig", signature)
            self._cached(fresh=True)

        self._launch("checking", fetch)

    def _verify(self):
        result = subprocess.run([str(self.exe), "verify"], cwd=self.root, timeout=15)
        if result.returncode:
            raise ValueError("invalid signature")

    def _cached(self, fresh=False):
        self._verify()
        raw = (self.work / "update.json").read_bytes()
        if len(raw) > MAX_MANIFEST:
            raise ValueError("oversized update metadata")
        manifest = json.loads(raw)
        version = manifest["version"]
        # A manual upgrade can leave the verified 0.9.0 cache in place for one day.
        # Never use that legacy format as an update source or accept it over the network.
        if (not fresh and version == "0.9.0" and "release_tag" not in manifest
                and version_tuple(version) < version_tuple(self.state["current"])):
            with self.lock:
                self.state.update(phase="idle")
            return
        newer = version_tuple(version) > version_tuple(self.state["current"])
        kind = self.state["kind"]
        asset = manifest["packages"][kind]
        tag = release_tag(manifest)
        expected = "wallhaven-gallery-" + version + ("-portable" if kind == "portable" else "") + ".zip"
        if (asset["file"] != expected or type(asset["size"]) is not int or
                not 0 < asset["size"] <= MAX_PACKAGE or
                not re.fullmatch("[0-9a-f]{64}", asset["sha256"]) or
                not isinstance(manifest.get("notes", ""), str)):
            raise ValueError("invalid package metadata")
        with self.lock:
            if fresh:
                self._save(last_check=int(time.time()))
            if newer:
                self.asset = asset
                self.tag = tag
                self.state.update(phase="available", version=version, notes=manifest.get("notes", ""),
                                  size=asset["size"], url=f"{RELEASES}/tag/{tag}")
            else:
                self.state.update(phase="current")

    def _download(self):
        asset = self.asset
        size = asset["size"]
        if shutil.disk_usage(self.work).free < size * 8:
            raise OSError("insufficient free space")
        url = f"{RELEASES}/download/{self.tag}/{asset['file']}"
        digest = hashlib.sha256()
        with tempfile.NamedTemporaryFile(dir=self.work, delete=False) as f:
            part = Path(f.name)
        try:
            with part.open("wb") as target:
                for block in self._stream(url):
                    if self.cancel.is_set():
                        break
                    if target.tell() + len(block) > size:
                        raise ValueError("oversized package")
                    target.write(block)
                    digest.update(block)
                    with self.lock:
                        self.state["received"] = target.tell()
            with self.lock:
                if self.cancel.is_set():
                    self.state.update(phase="available", received=0)
                elif part.stat().st_size != size or digest.hexdigest() != asset["sha256"]:
                    raise ValueError("corrupt package")
                else:
                    part.replace(self.work / "package.zip")
                    self.state.update(phase="ready")
        finally:
            part.unlink(missing_ok=True)

    def _install(self):
        # From a separate directory so even the bundled Python and updater can be replaced.
        helper = self.work / "Updater.exe"
        if self.session:
            import msvcrt
            self.session.seek(1)
            try:
                msvcrt.locking(self.session.fileno(), msvcrt.LK_NBLCK, 127)
            except OSError:
                self.state["error"] = "busy"
                return
        try:
            _write(helper, self.exe.read_bytes())
            subprocess.Popen([str(helper), "install", str(os.getpid()), self.state["version"],
                              self.asset["sha256"]], cwd=self.work)
        except OSError:
            if self.session:
                msvcrt.locking(self.session.fileno(), msvcrt.LK_UNLCK, 127)
            raise
        self.state.update(phase="installing", error="")
