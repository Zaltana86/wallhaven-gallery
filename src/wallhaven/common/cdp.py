"""CDP 客户端最小实现：用 Chrome 的 DevTools Protocol 控制页面。

不依赖 Playwright / Selenium，因为它们都要拉起 Node 子进程，
在受限环境里会 EPERM。这里只做三件事：
  起一个带调试端口的 Chrome -> 找到页面 target -> 通过 WebSocket 发 CDP 命令

CDP 命令参考：https://chromedevtools.github.io/devtools-protocol/
"""
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import websocket


class CDP:
    """一个最小可用的 Chrome DevTools Protocol 客户端。"""

    def __init__(self, port=9222, profile_dir=None, chrome_path=None, headless=False,
                 proxy=None):
        self.port = port
        self.process = None
        self.ws = None
        self._msg_id = 0

        chrome = chrome_path or self._find_chrome()
        if not chrome:
            raise RuntimeError("找不到 Chrome，请在 Config.chrome_path 里指定")

        profile_dir = Path(profile_dir or ".chrome-profile").resolve()
        profile_dir.mkdir(parents=True, exist_ok=True)

        args = [
            chrome,
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-blink-features=AutomationControlled",
        ]
        if proxy:
            # config.json 里写了明确代理时让 Chrome 也走它（auto 就交给系统代理）
            args.append(f"--proxy-server={proxy}")
        if headless:
            args.append("--headless=new")
        else:
            # 有头模式下固定一个窗口大小，避免页面布局差异导致选择器失效
            args.append("--window-size=1400,950")

        self.process = subprocess.Popen(
            args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

        # 等调试端口起来，最多 20 秒
        target = None
        for _ in range(40):
            time.sleep(0.5)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2) as resp:
                    targets = json.loads(resp.read().decode("utf-8", "replace"))
                pages = [t for t in targets if t.get("type") == "page"]
                if pages:
                    target = pages[0]
                    break
            except Exception:
                continue

        if not target:
            self.close()
            raise RuntimeError(f"Chrome 调试端口 {port} 没有响应")

        self.ws = websocket.create_connection(
            target["webSocketDebuggerUrl"], timeout=30, suppress_origin=True
        )

    @staticmethod
    def _find_chrome():
        candidates = []
        browsers = (
            ("chrome.exe", ("Google", "Chrome", "Application", "chrome.exe")),
            ("msedge.exe", ("Microsoft", "Edge", "Application", "msedge.exe")),
        )
        for exe_name, parts in browsers:
            found = shutil.which(exe_name)
            if found:
                candidates.append(found)
            for env_name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
                base = os.environ.get(env_name)
                if base:
                    candidates.append(str(Path(base).joinpath(*parts)))
        for path in candidates:
            if Path(path).is_file():
                return path
        return None

    def send(self, method, **params):
        """发一条 CDP 命令，返回 result 字段。"""
        self._msg_id += 1
        msg_id = self._msg_id
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))

        # 只读取本次请求的回包；事件消息（无 id）顺手跳过
        while True:
            raw = self.ws.recv()
            data = json.loads(raw)
            if data.get("id") == msg_id:
                if "error" in data:
                    raise RuntimeError(f"CDP {method} 失败: {data['error']}")
                return data.get("result", {})

    def goto(self, url, wait=1.5):
        self.send("Page.navigate", url=url)
        time.sleep(wait)

    def eval(self, expression, await_promise=False):
        """在页面里执行 JS，返回结果值。"""
        result = self.send(
            "Runtime.evaluate",
            expression=expression,
            returnByValue=True,
            awaitPromise=await_promise,
        )
        return result.get("result", {}).get("value")

    def close(self):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
