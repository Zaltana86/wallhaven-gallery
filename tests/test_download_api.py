"""Exercise the gallery HTTP routes with temporary state and loopback-only images."""
import io
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from PIL import Image
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "wallhaven"))
import download_api as api
import download_manager
import wall_serve as server
import wallpaper as W


class GalleryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        cfg_path = home / "config.json"
        cfg_path.write_text(json.dumps(dict(
            query="sky", count=2, purity="100", proxy="", sleep=0.3,
            password="secret-fixture", source="wallhaven-web", archive_file="archive.txt",
            out_root="library", make_wall=False, sorting="random")), encoding="utf-8")
        cfg = W.Config()
        W.load_user_config(cfg, cfg_path)

        def override(obj, **kwargs):
            p = patch.multiple(obj, **kwargs)
            p.start()
            self.addCleanup(p.stop)

        override(W, BASE_DIR=home, CONFIG=cfg, config_paths=lambda: [cfg_path])
        override(api, manager=download_manager.DownloadManager())
        override(server, ROOT=cfg.out_root, INDEX=cfg.index_out, DOWNLOADS=api.DownloadAPI())
        buffer = io.BytesIO()
        Image.new("RGB", (640, 360), "#5283bd").save(buffer, "JPEG")
        data = buffer.getvalue()

        class TestHandler(server.Handler):
            def do_GET(self):
                if self.path.startswith("/sample"):
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    return self.wfile.write(data)
                super().do_GET()

        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), TestHandler)
        self.url = "http://127.0.0.1:" + str(httpd.server_port)
        self.client = requests.Session()
        self.client.trust_env = False
        self.addCleanup(self.client.close)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(server.DOWNLOADS.shutdown)

        def fetch(session, cfg, page, **kwargs):
            items = [(f"abc{i:03}", f"{self.url}/sample{i}.jpg", 640, 360, "wallhaven", "sfw")
                     for i in range(24)]
            return items, False, 0

        p = patch.dict(W.FETCHERS, {"wallhaven-web": fetch})
        p.start()
        self.addCleanup(p.stop)

    def post(self, action, code=200, **data):
        response = self.client.post(self.url + "/api/download/" + action, json=data,
                                    headers={"X-Token": server.TOKEN}, timeout=8)
        self.assertEqual(response.status_code, code, response.text[:100] if code != 200 else "")
        if action == "preview" and code == 200:
            return response.content
        self.assertNotIn("secret-fixture", response.text)
        return response.json()

    def test_update_does_not_interrupt_indexing(self):
        for state in ("indexing", "paused", "stopping"):
            with patch.object(api.manager, "status", return_value={"state": state}):
                self.assertTrue(server.UPDATES.busy())
        with patch.object(server.Handler, "_render_page", return_value=None) as render:
            render.side_effect = lambda lib: self.assertTrue(server.UPDATES.busy())
            server.Handler._page(server.Handler.__new__(server.Handler))
        self.assertFalse(server.UPDATES.busy())

    def test_health_probe_rejects_broken_gallery(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
            with patch.object(server.Handler, "_render_page",
                              lambda handler, lib: handler._text("missing", 503)):
                with self.assertRaises(RuntimeError):
                    server.check_gallery_page(httpd)

    def test_health_probe_handles_queued_request_on_reused_port(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
            with socket.create_connection(httpd.server_address, timeout=3) as old:
                old.sendall(b"GET /favicon.ico HTTP/1.0\r\n\r\n")
                server.check_gallery_page(httpd)
                self.assertIn(b"404", old.recv(256))

    def test_gallery_job(self):
        url = self.url + "/api/download/read"
        self.assertEqual(self.client.post(url, json={}, timeout=5).status_code, 403)
        html = self.client.get(self.url, timeout=5).text
        self.assertIn("dl-center", html)
        self.assertIn("pagehide", html)
        cfg = self.post("read")
        saved = self.post("save", values={"count": 3}, revision=cfg["revision"])
        self.assertEqual(self.post("read")["values"]["count"], 3)
        self.post("start", 400, values={}, revision=cfg["revision"])
        self.post("start", 400, values={"out_root": "new"}, revision=saved["revision"])
        self.post("start", values={"count": 2}, revision=saved["revision"])
        for i in range(120):
            status = self.post("status")
            if status["state"] in ("failed", "completed"):
                break
            time.sleep(.05)
        self.assertEqual(status["state"], "completed", status)
        self.assertEqual(status["saved"], 2)
        self.assertTrue(status["indexed"])
        self.assertEqual(self.post("read")["values"]["count"], 3)
        preview = self.post("preview", id=status["id"], path=status["recent"][0])
        with Image.open(io.BytesIO(preview)) as img:
            self.assertLessEqual(img.width, 320)
        self.post("preview", 400, id=status["id"], path="../test.jpg")
        self.assertIn("abc000", self.client.get(self.url, timeout=5).text)

    def test_tag_selection_and_cli_config(self):
        with patch.object(W, "make_session") as make:
            cfg = self.post("read")
            self.assertEqual(len(cfg["tagCatalog"]), 9)
            self.post("tag-catalog", 400)
            self.post("tags", 400, category=41)
            make.assert_not_called()
        self.assertTrue(cfg["supportsTags"])
        tag = {"id": 2729, "name": "sky"}
        for invalid in [[tag, tag], [dict(tag, id=True)], [dict(tag, name="")], "sky"]:
            self.post("save", 400, revision=cfg["revision"], values={"selected_tags": invalid})
        for invalid in [[32, 32], [True], [5], [10000], "41"]:
            self.post("save", 400, revision=cfg["revision"], values={"selected_categories": invalid})
        saved = self.post("save", revision=cfg["revision"],
                          values={"selected_categories": [32], "selected_tags": [tag]})
        cli = W.Config()
        self.assertTrue(W.load_user_config(cli))
        self.assertEqual(cli.query, "sky")
        self.assertEqual(W.query_groups(cli), ["movies", "id:2729"])
        self.post("start", revision=saved["revision"], values={"selected_categories": [41]})
        for _ in range(150):
            status = self.post("status")
            if status["state"] in ("failed", "completed"):
                break
            time.sleep(.05)
        self.assertEqual(status["state"], "completed", status)
        self.assertEqual((status["groups"], status["total"], status["saved"]), (2, 4, 4))
        self.assertTrue(any(p.startswith("id_2729/") for p in status["recent"]))
        self.assertTrue(any(p.startswith("landscape/") for p in status["recent"]))
        self.assertEqual(self.post("read")["values"], saved["values"])

    def test_settings_checks(self):
        with patch.object(api.subprocess, "Popen") as launch:
            launch.return_value.poll.return_value = None
            self.assertEqual(self.post("login")["login"], "running")
            self.post("login")
            launch.assert_called_once()
            launch.return_value.poll.return_value = 0
            self.assertEqual(self.post("status")["login"], "completed")
        with patch.object(W, "make_session") as make:
            response = make.return_value.__enter__.return_value.get.return_value
            response.status_code = 200
            response.json.return_value = {"data": []}
            self.assertTrue(self.post("network", proxy="")["ok"])
            self.post("check", 400, proxy="")
            with patch.object(W, "load_api_key", return_value="secret-fixture"):
                response.json.return_value = {"data": {"purity": ["sfw"]}}
                self.assertTrue(self.post("check", proxy="")["ok"])
                response.status_code = 401
                self.post("check", 400, proxy="")

    def test_manual_key_verified_before_save_and_never_echoed(self):
        key = "testKey_" * 4
        original = self.post("read")
        with patch.object(W, "make_session") as make:
            for value in (None, {}, "", "x" * 23, "x" * 65, key + "!"):
                self.post("save-key", 400, key=value, proxy="")
            make.assert_not_called()
            request = make.return_value.__enter__.return_value.get
            request.return_value.status_code = 200
            request.return_value.json.return_value = {"data": {"purity": ["sfw"]}}
            result = self.post("save-key", key=f"  {key}\n", proxy="")
            self.assertEqual(result, {"ok": True, "account": True})
            self.assertEqual(make.call_args.args[1], key)
            request.assert_called_once_with("https://wallhaven.cc/api/v1/settings",
                                            timeout=(5, 10), allow_redirects=False)
            self.assertEqual(W.load_api_key(), key)
            self.assertTrue(self.post("check", proxy="")["ok"])
        self.assertEqual(self.post("read"), dict(original, account=True))
        self.assertNotIn(key, json.dumps(self.post("status")))
        self.assertNotIn(key, W.config_paths()[0].read_text())

    def test_manual_key_failure_preserves_previous_and_sanitizes_errors(self):
        old, candidate = "a" * 32, "b" * 32
        W.save_api_key(old)
        with patch.object(W, "make_session") as make:
            request = make.return_value.__enter__.return_value.get
            request.return_value.json.return_value = {"data": []}
            for code in (401, 429, 302, 500, 200):
                request.return_value.status_code = code
                result = self.post("save-key", 400, key=candidate, proxy="")
                self.assertNotIn(candidate, result["error"])
                self.assertEqual(W.load_api_key(), old)
            request.side_effect = requests.Timeout("apikey=" + candidate)
            self.assertNotIn(candidate, self.post("save-key", 400, key=candidate, proxy="")["error"])
            request.side_effect = None
            request.return_value.json.return_value = {"data": {"purity": ["sfw"]}}
            with patch.object(Path, "replace", side_effect=OSError(candidate)):
                self.assertNotIn(candidate, self.post("save-key", 500, key=candidate, proxy="")["error"])
        self.assertEqual(W.load_api_key(), old)
        self.assertFalse(server.DOWNLOADS.busy())
        self.assertEqual({p.name for p in W.BASE_DIR.iterdir() if p.is_file()}, {"config.json", "apikey.txt"})

    def test_manual_key_conflict_and_browser_login(self):
        with patch.object(api.subprocess, "Popen") as launch:
            launch.return_value.poll.return_value = None
            self.post("login")
            with patch.object(W, "make_session") as make:
                self.post("save-key", 400, key="x" * 32)
                make.assert_not_called()
            launch.return_value.poll.return_value = 1

            def conflict(*args, **kwargs):
                self.assertTrue(server.DOWNLOADS.busy())
                self.post("login", 400)
                self.post("save-key", 400, key="z" * 32)
                W.save_api_key("y" * 32)

            with patch.object(server.DOWNLOADS, "_test_connection", side_effect=conflict):
                self.post("save-key", 400, key="x" * 32)
            self.assertEqual(W.load_api_key(), "y" * 32)
            with patch.object(server.DOWNLOADS, "_test_connection"):
                self.post("save-key", key="x" * 32)
            self.assertEqual(self.post("status")["login"], "idle")
            self.assertEqual(W.load_api_key(), "x" * 32)

    def _open_gallery(self, per_category):
        from common.cdp import CDP

        root = server.ROOT
        root.mkdir()
        sample = root / "sample.jpg"
        Image.new("RGB", (640, 360), "#5283bd").save(sample)
        entries = [(sample, root, cat, "ratio_16_9", "FHD", 1920, 1080, "全年龄")
                   for cat in ("sky", "sea") for _ in range(per_category)]
        tree = {cat: {"count": per_category, "ratios": {}} for cat in ("sky", "sea")}
        server.INDEX.write_text(server.B.render_page(entries, tree, "Test", root), encoding="utf-8")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        browser = CDP(port=port, profile_dir=root.parent / "test-profile", headless=True)
        self.addCleanup(browser.close)
        browser.goto(self.url + "/wall.html")

        def wait_for(condition):
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if browser.eval(condition):
                    return
                time.sleep(.05)
            self.fail(condition)

        wait_for("document.querySelector('.grid .heart') !== null")
        return browser, wait_for

    @unittest.skipUnless(os.environ.get("GALLERY_BROWSER_TEST") == "1",
                         "Set GALLERY_BROWSER_TEST=1 to run the isolated Chrome update panel test")
    def test_localized_release_notes(self):
        # Exercise the real status route with isolated post-verification data. No external requests.
        docs = Path(__file__).resolve().parents[1] / "docs/release-notes"
        # Keep the original format covered after the same-version rebuild.
        legacy = """### Windows x64

The portable app can now install updates from the gallery.

1. Double-click `run-serve.exe`.

---

### 中文说明

修复轮放无法启动的问题。

1. 双击 `run-serve.exe`。"""
        with patch.dict(server.UPDATES.state, enabled=True, kind="portable", current="0.8.9",
                        phase="available", version="0.9.0", size=16777216, notes=legacy):
            browser, wait_for = self._open_gallery(1)
            evaluate = browser.eval
            evaluate("window.notesBox = document.querySelector('#up-notes')")
            evaluate("if (document.documentElement.lang === 'en') document.querySelector('#langBtn').click()")
            evaluate("document.querySelector('#dl-settings').click(); document.querySelector('#dl-tab-updates').click()")
            wait_for("notesBox.offsetHeight && notesBox.textContent.includes('轮放')")
            self.assertNotIn("The portable app", evaluate("notesBox.textContent"))
            self.assertNotIn("run-serve.exe", evaluate("notesBox.textContent"))
            self.assertTrue(evaluate("!!notesBox.querySelector('p')"))

            def switch_language():
                evaluate("document.querySelector('#dl-close').click(); document.querySelector('#langBtn').click()")
                text = evaluate("notesBox.textContent")  # Before reopening or polling the service.
                evaluate("document.querySelector('#dl-settings').click(); document.querySelector('#dl-tab-updates').click()")
                return text

            self.assertIn("The portable app", switch_language())
            self.assertNotIn("轮放", evaluate("notesBox.textContent"))

            def show(notes, expected):
                with server.UPDATES.lock:
                    server.UPDATES.state.update(version="0.9.1", notes=notes)
                evaluate("document.querySelector('#dl-tab-updates').click()")
                wait_for("notesBox.textContent.includes(" + json.dumps(expected) + ")" if expected else "notesBox.hidden")

            show((docs / "wallhaven-gallery-0.9.0.md").read_text(encoding="utf-8"), "Rebuilt 0.9.0")
            self.assertNotIn("run-serve.exe", evaluate("notesBox.textContent"))
            self.assertIn("同一目录", switch_language())
            self.assertNotIn("run-serve.exe", evaluate("notesBox.textContent"))
            switch_language()

            show("""## What's new

### Accounts
- **Verify** your `API key`.
- Read the [**guide**](https://github.com/Zaltana86/wallhaven-gallery).

## Download
Installation only
---
## 更新内容

### 账号管理
1. 在设置中填写 **API Key**。
2. 点击 `验证并保存`。

## 下载
安装步骤""".replace("\n", "\r\n"), "Accounts")
            self.assertEqual(evaluate("notesBox.querySelector('h4')?.textContent"), "Accounts")
            self.assertEqual(evaluate("notesBox.querySelectorAll('ul li').length"), 2)
            self.assertEqual(evaluate("notesBox.querySelector('strong')?.textContent"), "Verify")
            self.assertEqual(evaluate("notesBox.querySelector('code')?.textContent"), "API key")
            self.assertEqual(evaluate("notesBox.querySelector('a strong')?.textContent"), "guide")
            self.assertEqual(evaluate("notesBox.querySelector('a')?.rel"), "noopener noreferrer")
            self.assertNotIn("Installation only", evaluate("notesBox.textContent"))
            self.assertIn("账号管理", switch_language())
            self.assertEqual(evaluate("notesBox.querySelectorAll('ol li').length"), 2)
            self.assertNotIn("安装步骤", evaluate("notesBox.textContent"))
            self.assertNotIn("Accounts", evaluate("notesBox.textContent"))

            show((docs / "wallhaven-gallery-0.8.0.md").read_text(encoding="utf-8"), "离线浏览标签")
            self.assertNotIn("Download", evaluate("notesBox.textContent"))
            self.assertNotIn("<details>", evaluate("notesBox.textContent"))
            show("## What's new\n\nEnglish only\n\n## Download\nSetup instructions", "English only")
            self.assertEqual(evaluate("notesBox.textContent"), "English only")

            browser.send("Emulation.setDeviceMetricsOverride", width=375, height=667, deviceScaleFactor=1, mobile=False)
            show("单语说明\n\n[不安全](javascript:void) <b>文本</b>\n\n" + "x" * 800, "单语说明")
            self.assertFalse(evaluate("!!notesBox.querySelector('a, b')"))
            self.assertTrue(evaluate("notesBox.scrollWidth <= notesBox.clientWidth && "
                                     "notesBox.scrollHeight > notesBox.clientHeight"))
            self.assertTrue(evaluate("notesBox.focus(); document.activeElement === notesBox"))
            show("", "")
            self.assertEqual(evaluate("notesBox.textContent"), "")

    @unittest.skipUnless(os.environ.get("GALLERY_BROWSER_TEST") == "1",
                         "Set GALLERY_BROWSER_TEST=1 to run the isolated Chrome layout test")
    def test_large_gallery_after_download_center(self):
        """Bound the rendered card count, not the machine-dependent frame time."""
        browser, wait_for = self._open_gallery(1100)
        browser.eval("document.querySelector('#dl-settings').click(); document.querySelector('#dl-tab-updates').click()")
        wait_for("!!document.querySelector('#up-release').offsetWidth")
        self.assertTrue(browser.eval("document.querySelector('#up-install').hidden"))
        self.assertTrue(browser.eval("document.querySelector('#dl-options footer').hidden"))
        # Check both languages without opening GitHub or leaving the isolated gallery.
        browser.eval("window.open = (...args) => { window.helpRequest = args; }")
        for _ in range(2):
            english = browser.eval("document.documentElement.lang === 'en'")
            readme = "README.md" if english else "README.zh-CN.md"
            self.assertEqual(browser.eval("document.querySelector('#up-help').textContent"),
                             "Help ↗" if english else "使用帮助 ↗")
            browser.eval("document.querySelector('#up-help').click()")
            self.assertEqual(browser.eval("window.helpRequest"),
                             ["https://github.com/Zaltana86/wallhaven-gallery/blob/master/" + readme,
                              "_blank", "noopener,noreferrer"])
            browser.eval("document.querySelector('#dl-close').click(); document.querySelector('#langBtn').click()")
            browser.eval("document.querySelector('#dl-settings').click(); document.querySelector('#dl-tab-updates').click()")
        browser.eval("document.querySelector('#dl-tab-account').click()")
        self.assertFalse(browser.eval("document.querySelector('#dl-options footer').hidden"))
        wait_for("!document.querySelector('#dl-login').disabled")
        self.assertEqual(browser.eval("document.querySelector('#dl-api-key').type"), "password")
        enter_key = """(() => {
            const input = document.querySelector('#dl-api-key');
            input.value = 'x'.repeat(32);
            input.dispatchEvent(new Event('input', {bubbles:true}));
        })()"""
        # A queued close event from the previous visit must not wipe a fresh edit.
        browser.eval("""
            window.sawClose = false;
            document.querySelector('#dl-options').addEventListener('close',
                () => { window.sawClose = true; }, {once:true});
            document.querySelector('#dl-cancel').click();
            document.querySelector('#dl-settings').click();
        """ + enter_key)
        wait_for("window.sawClose")
        self.assertEqual(browser.eval("document.querySelector('#dl-api-key').value.length"), 32)
        browser.eval("document.querySelector('#dl-tab-net').click(); document.querySelector('#dl-tab-account').click()")
        self.assertEqual(browser.eval("document.querySelector('#dl-api-key').value"), "")
        self.assertTrue(browser.eval("document.querySelector('#dl-save-key').disabled"))
        with patch.object(W, "make_session") as make:
            response = make.return_value.__enter__.return_value.get.return_value
            response.status_code = 200
            response.json.return_value = {"data": {"purity": ["sfw"]}}
            browser.eval(enter_key)
            browser.eval("document.querySelector('#dl-save-key').click()")
            wait_for("!document.querySelector('#dl-check').disabled")
            self.assertEqual(W.load_api_key(), "x" * 32)
        self.assertEqual(browser.eval("document.querySelector('#dl-api-key').value"), "")
        browser.eval("document.querySelector('#dl-close').click()")
        browser.eval("document.querySelector('#dl-show').click()")
        wait_for("!!document.querySelector('#dl-firstQuery')")
        browser.eval("document.querySelector('#dl-back').click()")
        browser.eval("document.querySelector('#langBtn').click()")
        self.assertEqual(browser.eval("window.__TREE__.total"), 2200)
        self.assertLess(browser.eval("document.querySelectorAll('.grid figure').length"), 100)
        browser.eval("window.scrollTo(0, document.body.scrollHeight)")
        wait_for("Array.from(document.querySelectorAll('.grid figure')).some(f=>f._mIndex===2199)")
        self.assertLess(browser.eval("document.querySelectorAll('.grid figure').length"), 100)
        browser.eval("document.querySelector('.grid .shot').click()")
        wait_for("document.querySelector('#lbIdx').textContent.includes('/ 2200')")
        browser.eval("document.querySelector('#lbPrev').click()")
        caption = browser.eval("document.querySelector('#lbIdx').textContent")
        self.assertIn("2200 / 2200", caption)
        self.assertNotIn("sfw全年龄", caption)
        browser.eval("document.querySelector('#lbX').click(); window.scrollTo(0,0)")
        wait_for("document.querySelector('.grid figure')?._mIndex === 0")
        browser.eval("document.querySelector('#pickBtn').click()")
        browser.eval("""document.querySelector('input[data-v="C|sky"]').click()""")
        wait_for("document.querySelector('#stat').textContent.includes('1100') && "
                 "document.querySelector('.grid .thumb') && "
                 "Array.from(document.querySelectorAll('.grid figure')).every(f=>f.dataset.cat==='sky')")
