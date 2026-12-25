"""Exercise an already signed portable build in a temporary directory, offline.

Run with the path containing update.json, its signature and the release ZIPs.
Only the GitHub transport and the initial installed version are simulated.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile

import requests

BOOT = """
import sys
from pathlib import Path
sys.path.insert(0, 'wallhaven')
import wall_serve
dist = Path(sys.argv.pop(1))
wall_serve.UPDATES._stream = lambda url: [(dist / url.split('/')[-1]).read_bytes()]
wall_serve.main()
"""


def run(dist, root):
    manifest = json.loads((dist / "update.json").read_bytes())
    version = manifest["version"]
    package = dist / manifest["packages"]["portable"]["file"]
    with zipfile.ZipFile(package) as archive:
        archive.extractall(root)
    home = root / package.stem
    build = home / "build-info.json"
    build.write_text(json.dumps({**json.loads(build.read_bytes()), "version": "0.0.0"}))
    (home / ".update").mkdir()
    (home / ".update/preferences.json").write_text('{"auto":false}')
    cfg = home / "config.json"
    cfg.write_text('{"query":"custom","proxy":""}')
    state = home / "wallhaven/app_state.json"
    client = requests.Session()
    client.trust_env = False

    def connect():
        for _ in range(300):
            if state.exists():
                url = "http://127.0.0.1:" + str(json.loads(state.read_bytes())["port"])
                try:
                    html = client.get(url, timeout=.5).text
                except requests.RequestException:
                    time.sleep(.2)
                    continue
                assert "up-install" in html
                token = json.loads(re.search(r"window.__SERVE__ = (.*?);</script>", html)[1])["token"]
                return url, token
            time.sleep(.2)
        raise TimeoutError("gallery did not start")

    def post(action, **kw):
        response = client.post(url + "/api/update/" + action, json=kw, timeout=10,
                               headers={"X-Token": token})
        response.raise_for_status()
        return response.json()

    def wait(phase):
        for _ in range(150):
            s = post("status")
            if s["phase"] == phase:
                return s
            assert not s["error"], s["error"]
            time.sleep(.1)
        raise TimeoutError(phase)

    proc = subprocess.Popen([home / "python/python.exe", "-c", BOOT, dist, "--no-open"], cwd=home)
    url = token = None
    try:
        url, token = connect()
        assert client.post(url + "/api/update/check", json={}, timeout=5).status_code == 403
        assert post("status")["current"] == "0.0.0"
        post("check")
        assert wait("available")["version"] == version
        post("download", version=version)
        assert wait("ready")["received"] == package.stat().st_size
        assert post("install", version=version)["phase"] == "installing"
        proc.wait(timeout=10)
        url, token = connect()
        status = post("status")
        assert status["current"] == version and not status["auto"], status
        assert json.loads(cfg.read_bytes())["query"] == "custom"
        assert not (home / ".update/pending.json").exists()
        print("Verified signed ZIP, portable restart, version, settings and configuration.")
    finally:
        if url:
            try:
                client.get(url + "/api/quit", params={"t": token}, timeout=3)
                time.sleep(3)
            except requests.RequestException:
                pass
        client.close()
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="gallery test ") as temp:
        run(Path(sys.argv[1]).resolve(), Path(temp))
