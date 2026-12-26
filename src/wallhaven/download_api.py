"""本地下载中心。只通过 wall_serve 已校验 X-Token 的 POST 路由调用。"""
import io
import os
from pathlib import Path
import subprocess
import sys
import threading

from PIL import Image
import requests

import config_manager as config
from download_manager import manager
from tag_browser import CATALOG
import wallpaper as W


class DownloadAPI:
    def __init__(self):
        # 与已打开的图库一致，切换根目录需要重启，正在运行的任务仍使用原目录。
        self.root = W.CONFIG.out_root.resolve()
        self._lock = threading.Lock()
        self._closing = False
        self._login = None
        self._saving_key = False

    def _login_state(self):
        if self._login is None:
            return "idle"
        code = self._login.poll()
        if code is None:
            return "running"
        return "completed" if code == 0 else "failed"

    def _status(self):
        return {**manager.status(), "login": self._login_state(),
                "account": bool(W.load_api_key())}

    def _settings(self, result):
        return {**result, "root": str(self.root), "screen": W.detect_native_resolution(),
                "tagCatalog": CATALOG,
                "supportsTags": W.CONFIG.source in ("wallhaven", "wallhaven-web"),
                "account": bool(W.load_api_key())}

    @staticmethod
    def _test_connection(proxy, check_account, candidate=None):
        if proxy == "***":
            # 配置中的代理可能包含认证信息，网页只知道占位符。
            proxy = config.snapshot({}, config.read()["revision"]).proxy
        else:
            proxy = config.validate_proxy(proxy)
        key = candidate if candidate is not None else (W.load_api_key() if check_account else "")
        if check_account and not key:
            raise ValueError("未配置 API Key，请先登录")
        # 网站连通性与账号有效性分开判断，未开启某个内容分级不等同于登录失效。
        url = "https://wallhaven.cc/api/v1/settings" if check_account else W.WALLHAVEN_API
        try:
            with W.make_session(W.resolve_proxy(proxy), key) as session:
                session.trust_env = False
                response = session.get(url, timeout=(5, 10), allow_redirects=False)
                if response.status_code == 401 and check_account:
                    raise ValueError("API Key 无效，请检查密钥或重新登录")
                if response.status_code != 200:
                    raise ValueError(f"Wallhaven 返回 HTTP {response.status_code}")
                body = response.json()
                expected = dict if check_account else list
                if not isinstance(body, dict) or not isinstance(body.get("data"), expected):
                    raise ValueError("Wallhaven 响应格式异常，请检查网络")
        except (requests.RequestException, OSError):
            # 异常可能包含带认证参数的 URL，不能原样传给前端。
            raise ValueError("无法连接 Wallhaven，请检查代理或稍后重试") from None
        return {"ok": True}

    def _save_key(self, data):
        # Never route a credential through the general settings document or status.
        key = data.get("key")
        if not isinstance(key, str) or not W.API_KEY_PATTERN.fullmatch(key.strip()):
            raise ValueError("请粘贴完整的 API Key")
        key = key.strip()
        with self._lock:
            if self._closing or self._saving_key or self._login_state() == "running":
                raise ValueError("请等待当前账号操作结束")
            previous = W.load_api_key()
            self._saving_key = True
        try:
            # Keep status, shutdown and update checks responsive during the network call.
            self._test_connection(data.get("proxy", "auto"), True, candidate=key)
            with self._lock:
                if self._closing or previous != W.load_api_key():
                    raise ValueError("账号状态已变化，请重新打开设置")
                W.save_api_key(key)
                self._login = None
            return {"ok": True, "account": True}
        finally:
            with self._lock:
                self._saving_key = False

    def _preview(self, data):
        status = manager.status()
        path = data.get("path")
        if not status["id"] or data.get("id") != status["id"] or path not in status["recent"]:
            raise ValueError("预览已过期")
        image = (self.root / path).resolve()
        if self.root not in image.parents or not image.is_file():
            raise ValueError("图片已移除")
        with Image.open(image) as source:
            source.draft("RGB", (320, 200))
            source.thumbnail((320, 200))
            buffer = io.BytesIO()
            source.convert("RGB").save(buffer, "JPEG", quality=82)
            return buffer.getvalue()

    def handle(self, action, data):
        if action == "read":
            return self._settings(config.read())
        if action == "status":
            return self._status()
        if action == "preview":
            return self._preview(data)
        if action in ("network", "check"):
            return self._test_connection(data.get("proxy", "auto"), action == "check")
        if action == "save-key":
            return self._save_key(data)
        if action == "open":
            paths = W.config_paths()
            base = next((p for p in paths if p.is_file()), paths[0]).parent
            raw = data.get("path")
            if not isinstance(raw, str) or not raw.strip():
                raise ValueError("请选择下载目录")
            folder = (base / Path(raw).expanduser()).resolve()
            if not folder.is_dir():
                raise ValueError("目录尚不存在，请先下载或选择已有目录")
            os.startfile(str(folder))
            return {"ok": True}
        if action in ("pause", "resume", "stop"):
            manager.control(action)
            return self._status()
        with self._lock:
            if self._closing:
                raise ValueError("图库正在退出")
            if action == "login":
                if self._saving_key:
                    raise ValueError("请等待当前账号操作结束")
                if self._login_state() != "running":
                    # 复用原登录入口。凭据及登录输出不经过图库页面。
                    self._login = subprocess.Popen(
                        [sys.executable, str(W.BASE_DIR / "wallhaven_login.py")],
                        cwd=W.BASE_DIR, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                return self._status()
            if action not in ("save", "start"):
                raise ValueError("未知下载操作")
            values, revision = data.get("values"), data.get("revision")
            if not isinstance(values, dict) or not isinstance(revision, str):
                raise ValueError("请重新读取配置")
            if action == "save":
                return self._settings(config.save(values, revision))
            cfg = config.snapshot(values, revision)
            if (cfg.out_root.resolve() != self.root or
                    cfg.index_root.resolve() != W.CONFIG.index_root.resolve() or
                    cfg.index_out.resolve() != W.CONFIG.index_out.resolve()):
                raise ValueError("目录已更改，请保存设置并重启图库后下载")
            if self._login_state() == "running":
                raise ValueError("请先完成浏览器登录")
            manager.start(cfg)
            return self._status()

    def busy(self):
        """Paused downloads still own an unfinished job and cannot be restarted."""
        with self._lock:
            return (self._saving_key or self._login_state() == "running" or
                    manager.status()["state"] in {"preparing", "running", "paused", "stopping", "indexing"})

    def shutdown(self):
        with self._lock:
            self._closing = True
        manager.shutdown()
