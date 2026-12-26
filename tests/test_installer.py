"""Windows installer integration tests. Only throwaway programs/keys/data are used."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
import zipfile


TOOLS = Path(__file__).resolve().parents[1] / "tools"
CSC = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"

# Behave like pythonw in the health handshake. The signing key never leaves
# this test process except for its public part.
FIXTURE = r"""
using System;
using System.IO;
using System.Security.Cryptography;
using System.Threading;
class Fixture {
    static void Main(string[] args) {
        if (args[0] == "sign") {
            using (var rsa = new RSACryptoServiceProvider(2048, new CspParameters(24))) {
                rsa.PersistKeyInCsp = false;
                File.WriteAllText("update-public.xml", rsa.ToXmlString(false));
                File.WriteAllBytes(".update/update.json.sig",
                    rsa.SignData(File.ReadAllBytes(".update/update.json"), "SHA256"));
            }
        } else if (args.Length == 3 && args[1] == "--update-health") {
            if (File.Exists("fail")) return;
            if (File.Exists("interrupt")) {
                File.WriteAllText("started", "");
                Thread.Sleep(1000);
                return;
            }
            File.WriteAllText(".update/healthy", args[2]);
            for (int i = 0; i < 100 && File.Exists(".update/pending.json"); i++)
                Thread.Sleep(50);
            File.WriteAllText("restarted", "");
        } else {
            File.WriteAllText("restarted", "");
        }
    }
}
"""


@unittest.skipUnless(CSC.is_file(), "needs Windows and .NET Framework")
class InstallerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.bin = Path(tmp.name)
        (cls.bin / "fixture.cs").write_text(FIXTURE)
        for exe, source, refs in [
                ("Updater", TOOLS / "updater.cs", ["System.Web.Extensions", "System.IO.Compression",
                                                  "System.IO.Compression.FileSystem"]),
                ("run-serve", TOOLS / "run_serve_launcher.cs", ["System.Windows.Forms"]),
                ("pythonw", "fixture.cs", [])]:
            subprocess.run([CSC, "/nologo", "/target:winexe", *("/r:" + r + ".dll" for r in refs),
                            "/out:" + exe + ".exe", source], cwd=cls.bin, check=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="gallery space 图 ")
        self.addCleanup(tmp.cleanup)
        # Windows releases the restarted helper's executable a little after
        # it publishes the final marker, just before process termination.
        self.addCleanup(self.wait_for_exit)
        self.home = Path(tmp.name)
        self.work = self.home / ".update"
        self.work.mkdir()
        self.helper = self.work / "Updater.exe"
        shutil.copyfile(self.bin / "Updater.exe", self.helper)
        self.archive = self.work / "package.zip"
        self.common = {"build-info.json": b"", "Updater.exe": self.helper.read_bytes(),
                       "python/pythonw.exe": (self.bin / "pythonw.exe").read_bytes(),
                       "run-serve.exe": (self.bin / "run-serve.exe").read_bytes()}
        self.before = dict(self.common, **{"wallhaven/wall_serve.py": b"old",
                                           "wallhaven/obsolete.py": b"retired"})
        # Older installations list offline guides as managed files.
        self.before.update({f"Manual-{lang}.{ext}": b"old guide"
                            for lang in ("EN", "ZH") for ext in ("pdf", "md")})
        self.after = dict(self.common, **{"wallhaven/wall_serve.py": b"new",
                                          "wallhaven/added.py": b"added"})
        self.user = {"config.json": b"custom", "wallhaven/app_state.json": b"favorites",
                     "wallhaven/wallpaper/photo.jpg": b"photo", "wallhaven/custom.py": b"local"}
        self.before["build-info.json"] = self.info("0.8.0", self.before)
        for name, data in {**self.user, **self.before}.items():
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    @staticmethod
    def info(version, files):
        return json.dumps(dict(version=version, kind="portable", files=list(files))).encode()

    def package(self, version="0.9.0"):
        stem = f"wallhaven-gallery-{version}-portable"
        self.after["build-info.json"] = self.info(version, self.after)
        with zipfile.ZipFile(self.archive, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in {**self.after, "config.json": b"default"}.items():
                z.writestr(stem + "/" + name, data)
        data = self.archive.read_bytes()
        package = dict(file=stem + ".zip", size=len(data), sha256=hashlib.sha256(data).hexdigest())
        self.command = [self.helper, "install", "2147483647", version, package["sha256"]]
        (self.work / "update.json").write_text(json.dumps(dict(version=version,
                                                               packages={"portable": package})))
        subprocess.run([self.bin / "pythonw.exe", "sign"], cwd=self.home, check=True)

    def assert_files(self, expected):
        for name, data in {**expected, **self.user}.items():
            self.assertEqual((self.home / name).read_bytes(), data, name)
        self.assertFalse((self.work / "pending.json").exists())

    def install(self, success):
        proc = subprocess.run(self.command, cwd=self.home, timeout=15)
        self.assertEqual(proc.returncode == 0, success)
        self.wait_restart()
        if success:
            self.assert_files(self.after)
            for name in self.before.keys() - self.after.keys():
                self.assertFalse((self.home / name).exists(), name)
        else:
            self.assert_files(self.before)
            self.assertTrue((self.work / "rollback").exists())
            self.assertFalse((self.home / "wallhaven/added.py").exists())

    def wait_restart(self):
        for _ in range(100):
            if (self.home / "restarted").exists():
                break
            time.sleep(.05)
        self.assertTrue((self.home / "restarted").exists())

    def wait_for_exit(self):
        executable = self.home / "python/pythonw.exe"
        for _ in range(100):
            try:
                executable.unlink()
                return
            except PermissionError:
                time.sleep(.05)
            except FileNotFoundError:
                return

    def test_signed_upgrade(self):
        self.package()
        subprocess.run([self.home / "Updater.exe", "verify"], cwd=self.home, check=True)
        self.install(True)

    def test_bad_signature(self):
        self.package()
        (self.work / "update.json.sig").write_bytes(b"bad")
        self.assertNotEqual(subprocess.run([self.home / "Updater.exe", "verify"],
                                           cwd=self.home).returncode, 0)
        self.install(False)

    def test_corrupt_package(self):
        self.package()
        self.archive.write_bytes(self.archive.read_bytes()[:-1] + b"x")
        self.install(False)

    def test_downgrade(self):
        self.package("0.7.0")
        self.install(False)

    def test_only_the_approved_version_can_install(self):
        self.package()
        self.command[3] = "0.8.1"
        self.install(False)

    def test_unhealthy_build_rolls_back(self):
        self.package()
        (self.home / "fail").touch()
        self.install(False)

    def test_interrupted_install_recovers_on_next_launch(self):
        self.package()
        (self.home / "interrupt").touch()
        with subprocess.Popen(self.command, cwd=self.home) as proc:
            try:
                for _ in range(150):
                    if (self.home / "started").exists():
                        break
                    time.sleep(.05)
                self.assertTrue((self.home / "started").exists())
            finally:
                proc.kill()
        self.assertTrue((self.work / "pending.json").exists())
        self.assertEqual((self.home / "wallhaven/wall_serve.py").read_bytes(), b"new")
        # Emulate reboot after the interrupted transaction (no child still running).
        time.sleep(1.2)
        subprocess.run([self.home / "run-serve.exe"], cwd=self.home, check=True, timeout=5)
        self.wait_restart()
        self.assert_files(self.before)

    def test_collision(self):
        self.after["wallhaven/custom.py"] = b"replace local file"
        self.package()
        self.install(False)

    def test_traversal(self):
        self.after["wallhaven/../config.json"] = b"oops"
        self.package()
        self.install(False)

    def test_protected_data(self):
        self.after["wallhaven/app_state.json"] = b"overwrite"
        self.package()
        self.install(False)
