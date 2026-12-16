#!/usr/bin/env python3
"""本机看图 + 一键设壁纸的小服务（客户端外壳）。

为什么需要它：浏览器里（包括 file:// 页面）**调不到 Windows 的设壁纸 API**，
所以起一个只监听 127.0.0.1 的本地服务，前端点「设为壁纸」时 POST 过来，
由 Python 调 SystemParametersInfoW 真正设置。

用法
----
    python wall_serve.py                # 起服务并自动开一个无边框窗口（Chrome --app）
    python wall_serve.py --no-open      # 只起服务，自己用浏览器开打印出来的地址
    python wall_serve.py --port 8765    # 指定端口
    pythonw wall_serve.py               # 用 pythonw.exe 启动：没有控制台窗口（打包的 run-serve.exe 就是这样）

关窗口 = 关程序
---------------
窗口是 Chrome 的 `--app`，关掉它时：
  1. 页面 `beforeunload` 里 `sendBeacon("/api/quit?t=...")` —— 快路径；
  2. 服务端起 Chrome 时留了进程句柄，`proc.wait()` 返回就退出 —— 兜底。
两条路都会让本进程结束；直接运行 python.exe 时控制台窗口跟着消失，用 pythonw.exe（run-serve.exe）
启动时本来就没有控制台窗口，都不留后台进程。
按 F5 刷新不会退（quit 请求后 0.9 秒内如果又来了页面请求，就取消退出）。

收藏夹 / 轮放列表存在哪
-----------------------
`wallhaven/app_state.json`（本文件旁边），不是 localStorage。
localStorage 是按 origin 分的（协议+主机+**端口**），端口每次随机，
换端口就等于换站点，列表自然就空了 —— 这就是「关掉程序轮换列表被清空」的原因。
端口本身也会写进 state，下次启动优先复用同一个端口。

安全
----
* 只 bind 127.0.0.1，不接受外部连接。
* 每次启动生成随机 token，页面里注入，接口必须带 `X-Token` —— 否则任何网页都能
  fetch 到 127.0.0.1 换你的壁纸。（`/api/quit` 因为要给 sendBeacon 用，token 走查询串。）
* 只能设置「图库目录内」的图片文件，路径做 resolve 后必须落在根目录下。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wallpaper as W          # noqa: E402
import build_index as B        # noqa: E402  删图之后要重建索引，直接复用它的入口

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(W.CONFIG.index_root).resolve()
INDEX = Path(W.CONFIG.index_out).resolve()
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}

SPI_SETDESKWALLPAPER = 0x0014
SPI_GETDESKWALLPAPER = 0x0073
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02

# WallpaperStyle / TileWallpaper（HKCU\Control Panel\Desktop）
STYLES = {
    "fill": ("10", "0"), "fit": ("6", "0"), "stretch": ("2", "0"),
    "tile": ("0", "1"), "center": ("0", "0"), "span": ("22", "0"),
}
STYLE_NAMES = {"fill": "填充", "fit": "适应", "stretch": "拉伸",
               "tile": "平铺", "center": "居中", "span": "跨区"}

TOKEN = secrets.token_urlsafe(18)
SERVER = None                 # main() 里赋值，/api/quit 和窗口守望都用它

# ---------------- 持久状态：收藏夹 / 轮放库 / 间隔 / 端口 ----------------
STATE_FILE = W.BASE_DIR / "app_state.json"
STATE_LOCK = threading.Lock()
APP = {"favorites": [], "slides": [], "interval": 5, "running": False, "port": 0}


def load_state() -> None:
    """读 app_state.json；文件坏了就当没有，绝不因为状态文件起不来。"""
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    favs = data.get("favorites")
    if isinstance(favs, list):
        APP["favorites"] = [f for f in favs
                            if isinstance(f, dict) and str(f.get("href") or "").strip()]
    # 轮放库：Windows 幻灯片真正轮放的列表，和收藏夹互相独立
    slides = data.get("slides")
    if isinstance(slides, list):
        APP["slides"] = [f for f in slides
                         if isinstance(f, dict) and str(f.get("href") or "").strip()]
    elif APP["favorites"]:
        # 从旧版本升级（那时轮放的就是收藏夹）：把收藏夹搬进轮放库一次，
        # 保证已经在跑的轮放不会在下次开始时突然变成空列表。
        # 之后用户清空 / 删条目都不会再触发 —— 那时文件里已经有 slides 字段了。
        APP["slides"] = [dict(f) for f in APP["favorites"]]
        save_state()
    sec = data.get("interval")
    if isinstance(sec, int) and 1 <= sec <= 86400:
        APP["interval"] = sec
    APP["running"] = bool(data.get("running"))
    if isinstance(data.get("port"), int):
        APP["port"] = data["port"]
    # 旧版 watchThumbs 会卸载远处卡片的缩略图，thumbOf() 当时误读了 src，
    # 把 1px data: 占位图写进了 favorites / slides。启动时按真实缩略图修回来。
    repaired = False
    for key in ("favorites", "slides"):
        for it in APP[key]:
            thumb = str(it.get("thumb") or "")
            if not thumb or thumb.startswith("data:"):
                fixed = _thumb_ref(it.get("href", ""))
                if fixed:
                    it["thumb"] = fixed
                    repaired = True
    if repaired:
        save_state()


def save_state() -> None:
    with STATE_LOCK:
        tmp = STATE_FILE.with_suffix(".json.tmp")
        try:
            tmp.write_text(json.dumps(APP, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, STATE_FILE)
        except OSError as exc:
            print("状态没存上：", exc)


def valid_href(href: str) -> bool:
    try:
        safe_image(href)
        return True
    except ValueError:
        return False


def clean_favorites(items) -> list:
    """去重 + 只留下真实存在的图片，顺便把 cap 截短，别让状态文件长胖。"""
    out = []
    seen = set()
    for it in items or []:
        if not isinstance(it, dict):
            continue
        href = str(it.get("href") or "").replace("\\", "/").strip()
        if not href or href in seen or not valid_href(href):
            continue
        seen.add(href)
        thumb = str(it.get("thumb") or "")
        if not thumb or thumb.startswith("data:"):
            thumb = _thumb_ref(href) or href
        out.append({"href": href,
                    "thumb": thumb,
                    "cap": str(it.get("cap") or "")[:160]})
    return out


# ---------------- 设壁纸 ----------------
def _user32():
    return ctypes.WinDLL("user32", use_last_error=True)


def current_wallpaper() -> str:
    buf = ctypes.create_unicode_buffer(512)
    if _user32().SystemParametersInfoW(SPI_GETDESKWALLPAPER, 512, buf, 0):
        return buf.value
    return ""


def _apply_style(style: str) -> None:
    ws, tile = STYLES.get(style, STYLES["fill"])
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop",
                             0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "WallpaperStyle", 0, winreg.REG_SZ, ws)
        winreg.SetValueEx(key, "TileWallpaper", 0, winreg.REG_SZ, tile)
        winreg.CloseKey(key)
    except OSError as exc:
        print("写填充方式失败（不影响换图）：", exc)


def set_wallpaper(path: Path, style: str = "fill") -> None:
    """真正设置壁纸。path 必须是 jpg/png/bmp 的绝对路径。

    设完 Windows 自己的幻灯片就停了 —— 页面那边据此把「轮放」显示回「未运行」。
    """
    _apply_style(style)
    ok = _user32().SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, str(path), SPIF_UPDATEINIFILE | SPIF_SENDCHANGE)
    if not ok:
        raise OSError(ctypes.get_last_error(), "SystemParametersInfoW 失败")


def safe_image(rel: str) -> Path:
    """把前端传来的相对路径解析成图库里的真实图片，越界/不存在/格式不对都抛 ValueError。"""
    rel = urllib.parse.unquote(rel or "").replace("\\", "/").lstrip("/")
    target = (ROOT / rel).resolve()
    if ROOT not in target.parents and target != ROOT:
        raise ValueError("路径不在图库目录里")
    if not target.is_file():
        raise ValueError("文件不存在")
    if target.suffix.lower() not in IMAGE_EXTS:
        raise ValueError(f"系统只支持 {'/'.join(sorted(IMAGE_EXTS))}，这张是 {target.suffix}")
    return target


INJECT = ("<script>window.__SERVE__ = " +
          json.dumps({"token": TOKEN}, ensure_ascii=False) + ";</script>")


# ---------------- 轮放：交给 Windows 自带的幻灯片放映 ----------------
# 为什么不用线程自己换：Windows 的「桌面幻灯片放映」本来就干这事，
# 而且它跑在资源管理器里，**关掉本程序也会继续轮换**。
# 做法：把轮放库里的图硬链接到一个专用目录，再让幻灯片指向这个目录。
SLIDESHOW_DIR = ROOT / "_slideshow"
PS1 = Path(__file__).with_name("set_slideshow.ps1")


def _run_ps(args: list) -> tuple:
    """跑 set_slideshow.ps1，返回 (ok, 说明)。脚本输出是 ASCII 的 ok=.../err=..."""
    if not PS1.is_file():
        return False, f"缺少脚本 {PS1.name}"
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(PS1)] + args,
            capture_output=True, text=True, timeout=120,
            encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"调用 PowerShell 失败：{exc}"
    out = ((proc.stdout or "") + " " + (proc.stderr or "")).strip().replace("\n", " ")
    return ("ok=True" in out), out[:300]


def _link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)                 # 同一分区直接硬链接，不占额外空间
    except OSError:
        shutil.copy2(src, dst)


def sync_slideshow(items: list) -> int:
    """把轮放列表（轮放库）同步到 _slideshow 目录，返回图片张数。

    先收齐可用的原图，一张都没有就直接返回、**不清空目录** ——
    否则「轮放库空着点开始」会把正在跑的幻灯片素材全删掉。
    """
    sources = []
    for rel in items:
        try:
            src = safe_image(rel)
        except ValueError:
            continue
        if SLIDESHOW_DIR in src.parents:      # 别把 _slideshow 自己的副本当素材
            continue
        sources.append(src)
    if not sources:
        return 0
    SLIDESHOW_DIR.mkdir(parents=True, exist_ok=True)
    for old in SLIDESHOW_DIR.iterdir():
        if old.is_file():
            old.unlink()
    for n, src in enumerate(sources, 1):
        _link_or_copy(src, SLIDESHOW_DIR / f"{n:03d}_{src.name}")
    return len(sources)


def slideshow_status() -> dict:
    """轮放状态 = 我们自己的记账 + _slideshow 里的张数。

    不再读注册表判 running：静态壁纸也会落到 TranscodedWallpaper，
    那个判据把「单张壁纸」误当成「幻灯片在跑」。现在只有 start / stop /
    手动设壁纸三处会改 state，写进 app_state.json，重开程序也认得。
    """
    info = {"running": bool(APP["running"]), "count": 0, "interval": int(APP["interval"])}
    try:
        info["count"] = sum(1 for p in SLIDESHOW_DIR.iterdir() if p.is_file())
    except OSError:
        pass
    return info


INDEX_LOCK = threading.Lock()


def thumb_of(img: Path):
    """图片对应的缩略图路径（与 ensure_thumbs 同一套命名）。"""
    try:
        coll = B.find_collection(img, ROOT)
        return coll / "_thumbs" / W.thumb_name_for(img.relative_to(coll).as_posix())
    except (ValueError, OSError):
        return None


def _thumb_ref(href: str) -> str:
    """给状态里的示例补一个页面能直接用的缩略图相对地址；补不上返回空串。"""
    try:
        thumb = thumb_of(safe_image(href))
        if thumb is not None and thumb.is_file():
            return thumb.relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        pass
    return ""


def drop_from_slideshow(target: Path) -> int:
    """删掉 _slideshow 里指向这张图的硬链接副本（文件名是 `NNN_原名`）。"""
    n = 0
    try:
        for p in SLIDESHOW_DIR.iterdir():
            if p.is_file() and len(p.name) > 4 and p.name[4:] == target.name:
                p.unlink()
                n += 1
    except OSError:
        pass
    return n


HIDE_CONSOLE = False        # 旧版 --hide-console 兼容开关；打包的 run-serve.exe 用 pythonw.exe，没有控制台，不需要它

def hide_console() -> None:
    """把黑窗口藏起来，看起来就像纯后台运行（再点一次后台轮放会重新显示）。"""
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)   # SW_HIDE
    except Exception:                                  # noqa: BLE001
        pass


def show_console() -> None:
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 5)   # SW_SHOW
    except Exception:                                  # noqa: BLE001
        pass


# ---------------- 退出：/api/quit 与「窗口关掉」两条路 ----------------
QUIT = {"requested": 0.0, "served": 0.0}


def shutdown_server() -> None:
    srv = SERVER
    if srv is None:
        return
    threading.Thread(target=srv.shutdown, daemon=True).start()


def request_quit(delay: float = 0.9) -> None:
    """页面发来的「关窗了」。延时一下再退：这期间如果又有人要页面，说明只是刷新。"""
    QUIT["requested"] = time.time()

    def run():
        time.sleep(delay)
        if QUIT["served"] > QUIT["requested"]:
            print("[窗口] 只是刷新，继续服务", flush=True)
            return
        print("[窗口] 已关闭，退出", flush=True)
        shutdown_server()

    threading.Thread(target=run, daemon=True).start()


def watch_client(proc) -> None:
    """兜底：Chrome 进程没了就退（sendBeacon 被拦时也能退干净）。"""
    launched = time.time()
    try:
        proc.wait()
    except Exception:                                  # noqa: BLE001
        return
    if time.time() - launched < 3.0:
        # 启动进程秒退 = 交给了已经开着的 Chrome 实例，别跟着退
        print("[窗口] 交给已有 Chrome 实例，服务继续", flush=True)
        return
    time.sleep(0.6)
    print("[窗口] 进程结束，退出", flush=True)
    shutdown_server()


class Handler(SimpleHTTPRequestHandler):
    server_version = "WallServe/1.1"

    def log_message(self, fmt, *args):          # 静音访问日志
        pass

    # ---------- 路由 ----------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in ("/", "/wall.html", "/index.html"):
            return self._page()
        if path == "/api/state":
            return self._json({"favorites": APP["favorites"],
                               "slides": APP["slides"],
                               "interval": APP["interval"],
                               "running": bool(APP["running"]),
                               "slideshow": slideshow_status()})
        if path == "/api/info":
            return self._json({"root": str(ROOT), "current": current_wallpaper(),
                               "styles": STYLE_NAMES})
        if path == "/api/slideshow":
            return self._json(slideshow_status())
        if path == "/api/quit":
            return self._quit(parsed)
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/"):
            return self._json({"error": "not found"}, 404)
        if path == "/api/quit":                 # sendBeacon 带不了自定义头，token 走查询串
            return self._quit(parsed)
        if self.headers.get("X-Token") != TOKEN:
            return self._json({"error": "token 不对"}, 403)
        try:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0) or 0)
            data = json.loads(body or b"{}")
        except (ValueError, OSError):
            return self._json({"error": "请求体不是 JSON"}, 400)
        if not isinstance(data, dict):
            return self._json({"error": "请求体不是 JSON 对象"}, 400)

        try:
            if path == "/api/fav":
                items = clean_favorites(data.get("favorites"))
                APP["favorites"] = items
                save_state()
                # 收藏夹只是收藏，不再喂给轮放 —— 轮放库（/api/slides）才是轮放的列表
                print(f"[收藏] {len(items)} 张", flush=True)
                return self._json({"ok": True, "favorites": items})
            if path == "/api/slides":
                old_hrefs = [f["href"] for f in APP["slides"]]
                items = clean_favorites(data.get("slides"))
                new_hrefs = [f["href"] for f in items]
                APP["slides"] = items
                save_state()
                # 轮放正在跑的时候，Windows 指向的是 _slideshow 里的硬链接副本。
                # 这里只更新目录，**不重新 SetSlideshow** —— 正在看的那一轮不会跳回第一张，
                # 新列表等下次「开始轮放」时才真正生效（前端会提示这一点）。
                synced = 0
                # 仅修复 thumb 等元数据、图片顺序没变时不要重建 _slideshow：
                # 否则启动时自动修缩略图也会动到正在播放的目录。
                if APP["running"] and old_hrefs != new_hrefs:
                    synced = sync_slideshow([f["href"] for f in items])
                    if synced:
                        print(f"[Windows 轮放] 目录已更新为 {synced} 张（下次开始时生效）", flush=True)
                print(f"[轮放库] {len(items)} 张" + ("（轮放目录已更新）" if synced else ""), flush=True)
                return self._json({"ok": True, "slides": items, "synced": bool(synced),
                                   "applied": False})
            if path == "/api/interval":
                sec = max(1, min(int(data.get("sec") or 5), 86400))
                APP["interval"] = sec
                save_state()
                # 轮放正在跑：光记数字没用，得把新间隔写进 Windows 的幻灯片设置。
                #
                # 这里复用现有 _slideshow 目录重新跑一遍 set_slideshow.ps1，而不是
                # 重建文件列表（sync_slideshow）—— 重建会先删掉所有硬链接，正在显示的
                # 那张图会瞬间消失。
                #
                # 为什么不用「只改 tick」：实测单独调 IDesktopWallpaper::SetSlideshowOptions
                # 在幻灯片运行中会被忽略（GetSlideshowOptions 读回来还是旧值），必须
                # SetSlideshow + SetSlideshowOptions 一起走一遍才生效。代价是幻灯片会从
                # 第一张重新开始，这一点写进了前端提示里。
                applied = False
                out = ""
                if APP["running"] and SLIDESHOW_DIR.is_dir():
                    try:
                        has_img = any(p.is_file() for p in SLIDESHOW_DIR.iterdir())
                    except OSError:
                        has_img = False
                    if has_img:
                        applied, out = _run_ps(
                            ["-Folder", str(SLIDESHOW_DIR), "-Seconds", str(sec)])
                        print(f"[Windows 轮放] 间隔改成 {sec}s -> {out}", flush=True)
                return self._json({"ok": True, "interval": sec, "applied": applied})
            if path == "/api/wallpaper":
                img = safe_image(data.get("path", ""))
                style = str(data.get("style") or "fill")
                set_wallpaper(img, style)
                was_running = bool(APP["running"])
                APP["running"] = False        # 手动设壁纸会把幻灯片顶掉，账要跟着改
                if was_running:
                    save_state()
                print(f"[壁纸] {img.name}  样式={STYLE_NAMES.get(style, style)}"
                      f"{'（轮放已停）' if was_running else ''}", flush=True)
                return self._json({"ok": True, "applied": str(img),
                                   "style": STYLE_NAMES.get(style, style),
                                   "stopped_slideshow": was_running,
                                   "slideshow": slideshow_status()})
            if path == "/api/delete":
                img = safe_image(data.get("path", ""))
                if SLIDESHOW_DIR in img.parents:
                    raise ValueError("这是轮放用的副本，不是原图；请先在收藏夹 / 轮放库里移出再删原图")
                rel = img.relative_to(ROOT).as_posix()
                thumb = thumb_of(img)
                size = img.stat().st_size
                img.unlink()
                if thumb and thumb.is_file():
                    thumb.unlink()
                links = drop_from_slideshow(img)
                # 删掉的图同时从收藏夹和轮放库里摘掉（两个集合各存各的）
                for key in ("favorites", "slides"):
                    before = len(APP[key])
                    APP[key] = [f for f in APP[key] if f["href"] != rel]
                    if len(APP[key]) != before:
                        save_state()

                # 轮放正在跑：只把目录同步一下，不重新 SetSlideshow。
                # 正在看的那一轮不会被打断；已经被删的那张如果正好轮到，Windows 会跳到下一张。
                note = ""
                if APP["running"]:
                    rest = [f["href"] for f in APP["slides"]]
                    left = sync_slideshow(rest)
                    if left:
                        note = f"  轮放目录剩 {left} 张（下次开始时生效）"
                        print(f"[Windows 轮放] 目录更新，剩 {left} 张（下次开始时生效）", flush=True)
                    else:
                        # 轮放库被删空了：没东西可转，账上标成停止，别留一个指向空目录的幻灯片
                        APP["running"] = False
                        save_state()
                        note = "  轮放库已空，轮放停止"
                        print("[Windows 轮放] 轮放库已空，轮放停止", flush=True)
                stats = {}
                with INDEX_LOCK:
                    try:
                        stats = B.build_index(ROOT, INDEX)
                    except Exception as exc:          # noqa: BLE001
                        print("索引重建失败：", exc, flush=True)
                print(f"[删除] {rel}  {size / 1048576:.1f} MB  "
                      f"轮放副本 {links} 张  索引剩 {stats.get('images')} 张{note}", flush=True)
                return self._json({"ok": True, "deleted": rel, "images": stats.get("images"),
                                   "favorites": APP["favorites"],
                                   "slides": APP["slides"],
                                   "slideshow": slideshow_status()})
            if path == "/api/reveal":
                img = safe_image(data.get("path", ""))
                subprocess.Popen(["explorer", "/select,", str(img)])
                return self._json({"ok": True})
            if path == "/api/slideshow":
                action = str(data.get("action") or "")
                if action == "start":
                    items = data.get("items") or [f["href"] for f in APP["slides"]]
                    secs = max(1, min(int(data.get("interval") or APP["interval"]), 86400))
                    n = sync_slideshow(items)
                    if not n:
                        return self._json({"error": "列表里没有可用的图片"}, 400)
                    APP["interval"] = secs
                    ok, out = _run_ps(["-Folder", str(SLIDESHOW_DIR), "-Seconds", str(secs)])
                    print(f"[Windows 轮放] {n} 张 / {secs}s -> {out}", flush=True)
                    if not ok:
                        return self._json({"ok": False, "error": out}, 200)
                    APP["running"] = True
                    save_state()
                    if HIDE_CONSOLE:
                        hide_console()
                    return self._json({"ok": True, **slideshow_status()})
                if action == "stop":
                    items = data.get("items") or [f["href"] for f in APP["slides"]]
                    first = None
                    for rel in items:
                        try:
                            first = safe_image(rel)
                            break
                        except ValueError:
                            continue
                    if first is None:
                        try:
                            first = next(p for p in SLIDESHOW_DIR.iterdir() if p.is_file())
                        except (OSError, StopIteration):
                            first = None
                    if first is None:
                        return self._json({"error": "没有可恢复的图片"}, 400)
                    ok, out = _run_ps(["-Single", str(first)])
                    APP["running"] = False
                    save_state()
                    print(f"[Windows 轮放] 停止 -> {out}", flush=True)
                    if HIDE_CONSOLE:
                        show_console()
                    return self._json({"ok": ok, **slideshow_status()})
                return self._json({"error": "action 只能是 start / stop"}, 400)
            return self._json({"error": "not found"}, 404)
        except ValueError as exc:
            return self._json({"error": str(exc)}, 400)
        except OSError as exc:
            return self._json({"error": f"设置失败：{exc}"}, 500)

    # ---------- 工具 ----------
    def _quit(self, parsed):
        token = (urllib.parse.parse_qs(parsed.query).get("t") or [""])[0]
        if token != TOKEN:
            return self._json({"error": "token 不对"}, 403)
        request_quit()
        return self._json({"ok": True, "bye": True})

    def _page(self):
        QUIT["served"] = time.time()      # 有页面请求 = 没在关窗（刷新会取消退出）
        html = INDEX.read_text(encoding="utf-8")
        # 窗口标题固定成程序名：Chrome --app 的标题栏取的就是 <title>，
        # 旧 wall.html 里还是「目录名 (N)」，这里统一盖掉（新生成的页面已经是这个标题）。
        html = re.sub(r"<title>.*?</title>", "<title>wallhaven-gallery</title>",
                      html, count=1, flags=re.S)
        # 页面没有 <head>，把 token 插在 charset 后面（找不到就退回插到最前面）
        if '<meta charset="utf-8">' in html:
            html = html.replace('<meta charset="utf-8">',
                                '<meta charset="utf-8">' + INJECT, 1)
        else:
            html = INJECT + html
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def translate_path(self, path):
        """图片/缩略图都从图库根目录取（html 里的相对路径正好对得上）。"""
        rel = urllib.parse.urlparse(path).path.lstrip("/")
        target = (ROOT / urllib.parse.unquote(rel)).resolve()
        if ROOT not in target.parents and target != ROOT:
            return str(ROOT / "__denied__")
        return str(target)


CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def _centered_window(width: int = 1500, height: int = 950) -> tuple:
    """算出窗口该用的宽高和左上角坐标（在主屏工作区里居中，避开任务栏）。

    返回 (w, h, x, y)，单位是 Chrome 认的逻辑像素（DIP）：这个进程是 DPI 无感知的，
    GetSystemMetrics / SystemParametersInfo 返回的正好也是逻辑值，两边一致。
    屏幕比 1500x950 小时把窗口缩到能放下的尺寸，仍然居中。
    """
    left = top = 0
    avail_w = avail_h = 0
    try:
        from ctypes import wintypes
        rect = wintypes.RECT()
        # SPI_GETWORKAREA = 0x0030：工作区 = 屏幕减去任务栏
        if ctypes.windll.user32.SystemParametersInfoW(
                0x0030, 0, ctypes.byref(rect), 0):
            left, top = rect.left, rect.top
            avail_w = rect.right - rect.left
            avail_h = rect.bottom - rect.top
    except Exception:                                     # noqa: BLE001
        pass
    if avail_w <= 0 or avail_h <= 0:
        try:
            avail_w = ctypes.windll.user32.GetSystemMetrics(0)
            avail_h = ctypes.windll.user32.GetSystemMetrics(1)
            left = top = 0
        except Exception:                                 # noqa: BLE001
            pass
    if avail_w <= 0 or avail_h <= 0:
        return width, height, 0, 0

    w = max(320, min(width, avail_w - 80))
    h = max(240, min(height, avail_h - 80))
    x = left + max(0, (avail_w - w) // 2)
    y = top + max(0, (avail_h - h) // 2)
    return w, h, x, y


def open_app_window(url: str):
    """用 Chrome 的 --app 模式开一个没有地址栏的窗口，看起来就像客户端。

    窗口默认 1500x950，位置按主屏工作区算出来居中（--window-position）。
    返回 Popen，调用方拿它守望：这个进程结束（= 窗口被关掉）就退出服务。
    `--disable-background-mode` 很关键：不加的话窗口关了 Chrome 进程还赖在后台，
    下次启动就会「交给已有实例」，守望那条路就失效。
    """
    w, h, x, y = _centered_window()
    for exe in CHROME_CANDIDATES:
        if Path(exe).exists():
            return subprocess.Popen([
                exe, f"--app={url}",
                f"--window-size={w},{h}", f"--window-position={x},{y}",
                "--disable-background-mode", "--no-first-run", "--no-default-browser-check",
                "--user-data-dir=%s" % (W.BASE_DIR / ".wall_app_profile"),
            ])
    return None


_CTRL_CB = None            # 保住引用：回调被 GC 掉后 ctypes 会崩


def _hook_console_close(proc) -> None:
    """旧版控制台启动方式：关黑窗口（点 × 或按 Ctrl+C）时，把我们自己起的 Chrome 也关掉。

    Windows 的关窗口事件不走 Python 的 finally，只能挂控制台回调；
    Ctrl+C 同样会进这个回调。返回 False = 继续走默认退出流程。
    只动 `open_app_window()` 起的那个进程（独立 user-data-dir），不影响日常浏览器。
    """
    global _CTRL_CB
    if os.name != "nt" or proc is None:
        return
    try:
        from ctypes import wintypes

        def handler(_event):
            if proc.poll() is None:
                try:
                    proc.terminate()
                except OSError:
                    pass
            return False

        _CTRL_CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)(handler)
        ctypes.windll.kernel32.SetConsoleCtrlHandler(_CTRL_CB, True)
    except Exception as exc:                          # noqa: BLE001
        print("[窗口] 关闭联动挂不上（不影响使用）：", exc, flush=True)


def index_stale() -> bool:
    """索引页是不是该重建：文件不在，或者比图库里最新的图还旧。

    典型场景：先点了 run-serve（那时没图，生成了空页面），再去 run-wallhaven
    下一批，回来点 serve —— 索引不会自己更新，用户看到的是空白图库。
    """
    if not INDEX.is_file():
        return True
    try:
        idx_t = INDEX.stat().st_mtime
    except OSError:
        return True
    newest = 0.0
    try:
        for p in ROOT.rglob("*"):
            if p.suffix.lower() not in IMAGE_EXTS:
                continue
            if "_slideshow" in p.parts:    # 轮放用的硬链接副本，mtime 跟原图一样
                continue
            try:
                newest = max(newest, p.stat().st_mtime)
            except OSError:
                continue
    except OSError:
        return True
    return newest > idx_t


def main() -> None:
    global SERVER, HIDE_CONSOLE

    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0, help="端口，0 = 用上次的端口，没有就随机")
    ap.add_argument("--no-open", action="store_true", help="只起服务，不自动开窗口")
    ap.add_argument("--style", default="fill", choices=sorted(STYLES),
                    help="设为壁纸时的填充方式，默认 fill（填充）")
    ap.add_argument("--hide-console", action="store_true",
                    help="旧版 .cmd 兼容选项：开始轮放时隐藏控制台（run-serve.exe 用 pythonw 启动，没有控制台，不需要它）")
    args = ap.parse_args()

    HIDE_CONSOLE = bool(args.hide_console)
    load_state()

    # 索引页：不存在、或者比图片旧，都重建一份。
    #
    # 以前只在「文件不存在」时建。于是有个很常见的坑：用户先双击 run-serve.exe
    # （那时还没下过图），现场生成一个空索引；接着去跑 run-wallhaven 下了一批，
    # 再回来点 serve —— 索引还是那个空页面，看起来就是「有图但看不到」。
    #
    # 缩略图有缓存，1440 张全量重建也就 0.6 秒，不值得为省这点时间让用户对着空屏。
    if index_stale():
        print("索引页缺失或比图片旧，重建中…", flush=True)
        try:
            stats = B.build_index(ROOT, INDEX)
            print(f"  索引 {stats.get('images')} 张", flush=True)
        except Exception as exc:                          # noqa: BLE001
            raise SystemExit(f"索引页生成失败：{exc}")

    # 端口优先复用上次那个：origin 不变，页面里的 hash / 缓存都更稳
    hint = args.port or APP.get("port") or 0
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", hint), Handler)
    except OSError:
        httpd = ThreadingHTTPServer(("127.0.0.1", args.port or 0), Handler)
    SERVER = httpd
    port = httpd.server_address[1]
    if APP.get("port") != port:
        APP["port"] = port
        save_state()

    url = f"http://127.0.0.1:{port}/wall.html"
    print(f"图库目录 : {ROOT}")
    print(f"服务地址 : {url}")
    print(f"收藏夹   : {len(APP['favorites'])} 张   轮放库: {len(APP['slides'])} 张（存在 {STATE_FILE.name}）")
    print(f"填充方式 : {STYLE_NAMES[args.style]}（换图时生效）")
    print("关掉窗口就等于关掉本程序。", flush=True)

    proc = None
    if not args.no_open:
        proc = open_app_window(url)
        if proc is None:
            print("没找到 Chrome，改用默认浏览器打开", flush=True)
            webbrowser.open(url)
        else:
            threading.Thread(target=watch_client, args=(proc,), daemon=True).start()
            _hook_console_close(proc)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出")
    finally:
        httpd.server_close()
        # 正文：服务停了，我们自己起的那个 Chrome 窗口也别留着
        # （它有独立 user-data-dir，不会影响平时用的浏览器；关掉窗口、内存就还回去）
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass


if __name__ == "__main__":
    main()
