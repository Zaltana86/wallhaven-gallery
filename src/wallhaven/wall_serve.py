#!/usr/bin/env python3
"""本机图库、下载中心和壁纸管理服务。

为什么需要它：浏览器里（包括 file:// 页面）**调不到 Windows 的设壁纸 API**，
所以起一个只监听 127.0.0.1 的本地服务，前端点「设为壁纸」时 POST 过来，
由 Python 调 SystemParametersInfoW 真正设置。

用法
----
    python wall_serve.py                # 起服务并自动开一个无边框窗口（Chrome --app）
    python wall_serve.py --no-open      # 只起服务，自己用浏览器开打印出来的地址
    python wall_serve.py --port 8765    # 指定端口
    pythonw wall_serve.py               # 用 pythonw.exe 启动：没有控制台窗口（打包的 run-serve.exe 就是这样）

Windows 同一安装目录只运行一个图库服务。重复启动尝试唤起已有窗口，--no-open 仅输出提示。

关窗口 = 关程序
---------------
窗口是 Chrome 的 `--app`，关掉它时：
  1. 页面 `pagehide` 里 `sendBeacon("/api/quit?t=...")`，取消关窗时不发送；
  2. 服务端起 Chrome 时留了进程句柄，`proc.wait()` 返回就退出 —— 兜底。
两条路都会让本进程结束；直接运行 python.exe 时控制台窗口跟着消失，用 pythonw.exe（run-serve.exe）
启动时本来就没有控制台窗口，都不留后台进程。
按 F5 刷新不会退（quit 请求后 1.5 秒内新页面完成加载并请求 /api/state，就取消退出）。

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
import hashlib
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
import uuid
import webbrowser
from http.client import HTTPConnection
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wallpaper as W          # noqa: E402
from download_api import DownloadAPI  # noqa: E402
from gallery_instance import GalleryInstance  # noqa: E402
from update_manager import UpdateManager  # noqa: E402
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
DOWNLOADS = DownloadAPI()
WEB_DIR = Path(__file__).with_name("web")

# Stop admitting work between the last idle check and process exit. Do not
# serialize long scans or downloads with status/progress requests.
SERVICE_LOCK = threading.Lock()
ACTIVE_REQUESTS = 0
UPDATES = UpdateManager(W.BASE_DIR.parent, proxy=lambda: W.resolve_proxy(W.CONFIG.proxy),
                        busy=lambda: ACTIVE_REQUESTS > 0 or THUMB_PROGRESS["active"] or DOWNLOADS.busy())

# ---------------- 持久状态：收藏夹 / 轮放库 / 间隔 / 端口 ----------------
STATE_FILE = W.BASE_DIR / "app_state.json"
STATE_LOCK = threading.Lock()
LOCAL_LIBRARY_DIR = W.BASE_DIR / ".local_libraries"
APP = {"favorites": [], "slides": [], "interval": 5, "running": False, "port": 0,
       "running_lib": "", "local_libraries": []}
THUMB_PROGRESS = {"active": False, "phase": "", "done": 0, "total": 0,
                  "made": 0, "reused": 0, "failed": 0, "library": ""}


def _item_lib(it) -> str:
    """收藏 / 轮放条目属于哪个图库；旧数据没有 lib 字段时归默认图库。"""
    if isinstance(it, dict):
        return str(it.get("lib") or "").strip() or "default"
    return "default"


def _item_href(it) -> str:
    if isinstance(it, dict):
        return str(it.get("href") or "").replace("\\", "/").strip()
    return str(it or "").replace("\\", "/").strip()


def _item_key(it) -> tuple:
    return (_item_lib(it), _item_href(it))


def load_state() -> None:
    """读 app_state.json；文件坏了就当没有，绝不因为状态文件起不来。"""
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    changed = False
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
        changed = True
    sec = data.get("interval")
    if isinstance(sec, int) and 1 <= sec <= 86400:
        APP["interval"] = sec
    APP["running"] = bool(data.get("running"))
    if isinstance(data.get("port"), int):
        APP["port"] = data["port"]
    # 本地图库：除了内置的壁纸下载目录，用户还可以登记任意本地图片文件夹。
    # 收藏夹 / 轮放库 / 周期是全局公共的；条目用 lib 字段记录自己来自哪个图库。
    APP["local_libraries"] = []
    legacy_lists = {}
    raw_libs = data.get("local_libraries")
    if isinstance(raw_libs, list):
        for raw in raw_libs:
            if not isinstance(raw, dict):
                continue
            lid = str(raw.get("id") or "").strip()
            path = str(raw.get("path") or "").strip()
            if not lid or not path:
                continue
            name = str(raw.get("name") or Path(path).name or lid).strip()[:80] or lid
            rec = {"id": lid, "name": name, "path": path}
            APP["local_libraries"].append(rec)
            if any(k in raw for k in ("favorites", "slides", "interval")):
                changed = True
                legacy_lists[lid] = {
                    "favorites": raw.get("favorites") if isinstance(raw.get("favorites"), list) else [],
                    "slides": raw.get("slides") if isinstance(raw.get("slides"), list) else [],
                }
    APP["running_lib"] = str(data.get("running_lib") or "")
    if APP["running"] and not APP["running_lib"]:
        APP["running_lib"] = "default"
    if not APP["running"]:
        APP["running_lib"] = ""
    # 统一条目结构并合并旧版按图库分开的收藏 / 轮放列表。
    for db in ("favorites", "slides"):
        normalized = []
        seen = set()
        for raw_it in APP[db]:
            if not isinstance(raw_it, dict):
                continue
            lib = _item_lib(raw_it)
            href = _item_href(raw_it)
            if not href:
                continue
            it = dict(raw_it)
            if it.get("lib") != lib or it.get("href") != href:
                changed = True
            it["lib"] = lib
            it["href"] = href
            key = (lib, href)
            if key in seen:
                changed = True
                continue
            seen.add(key)
            normalized.append(it)
        APP[db] = normalized
    for lid, lists in legacy_lists.items():
        for db in ("favorites", "slides"):
            seen = {_item_key(x) for x in APP[db]}
            for raw_it in lists.get(db) or []:
                if not isinstance(raw_it, dict):
                    continue
                href = _item_href(raw_it)
                if not href or (lid, href) in seen:
                    continue
                it = dict(raw_it)
                it["lib"] = lid
                it["href"] = href
                APP[db].append(it)
                seen.add((lid, href))

    # 旧版 watchThumbs 会把 1px data: 占位图写进 thumb；按条目所属图库修回来。
    for db in ("favorites", "slides"):
        for it in APP[db]:
            try:
                base = ctx_for(_item_lib(it))["root"]
            except ValueError:
                continue
            thumb = str(it.get("thumb") or "")
            if not thumb or thumb.startswith("data:"):
                fixed = _thumb_ref(it.get("href", ""), base)
                if fixed:
                    it["thumb"] = fixed
                    changed = True
    if changed:
        save_state()


def save_state() -> None:
    with STATE_LOCK:
        tmp = STATE_FILE.with_suffix(".json.tmp")
        try:
            tmp.write_text(json.dumps(APP, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, STATE_FILE)
        except OSError as exc:
            print("状态没存上：", exc)


def valid_href(href: str, root: Path | None = None) -> bool:
    try:
        safe_image(href, root)
        return True
    except ValueError:
        return False


def clean_favorites(items) -> list:
    """整理全局收藏 / 轮放条目：按 (lib, href) 去重、验证归属图库里的真实文件、修 thumb。"""
    out = []
    seen = set()
    for it in items or []:
        if not isinstance(it, dict):
            continue
        lib = _item_lib(it)
        href = _item_href(it)
        try:
            base = ctx_for(lib)["root"]
        except ValueError:
            continue
        if not href or (lib, href) in seen or not valid_href(href, base):
            continue
        seen.add((lib, href))
        thumb = str(it.get("thumb") or "")
        if not thumb or thumb.startswith("data:"):
            thumb = _thumb_ref(href, base) or href
        out.append({"href": href,
                    "thumb": thumb,
                    "cap": str(it.get("cap") or "")[:160],
                    "lib": lib})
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


def safe_image(rel: str, root: Path | None = None) -> Path:
    """把前端传来的相对路径解析成指定图库里的真实图片；越界/不存在/格式不对都抛 ValueError。"""
    base = Path(root).resolve() if root is not None else ROOT
    rel = urllib.parse.unquote(rel or "").replace("\\", "/").lstrip("/")
    target = (base / rel).resolve()
    if base not in target.parents and target != base:
        raise ValueError("路径不在图库目录里")
    if not target.is_file():
        raise ValueError("文件不存在")
    if target.suffix.lower() not in IMAGE_EXTS:
        raise ValueError(f"系统只支持 {'/'.join(sorted(IMAGE_EXTS))}，这张是 {target.suffix}")
    return target


def serve_bootstrap(lib_id: str = "default") -> str:
    """注入页面的启动信息：本次启动的 token 与当前图库 id（不要缓存 HTML）。"""
    return ("<script>window.__SERVE__ = " +
            json.dumps({"token": TOKEN, "library": lib_id}, ensure_ascii=False) + ";</script>")


# ---------------- 轮放：交给 Windows 自带的幻灯片放映 ----------------
# 为什么不用线程自己换：Windows 的「桌面幻灯片放映」本来就干这事，
# 而且它跑在资源管理器里，**关掉本程序也会继续轮换**。
# 做法：把轮放库里的图硬链接到一个专用目录，再让幻灯片指向这个目录。
SLIDESHOW_DIR = ROOT / "_slideshow"
PS1 = Path(__file__).with_name("set_slideshow.ps1")


def _decode_console(raw: bytes) -> str:
    """解码 Windows PowerShell 5.1 被重定向时的输出（管道里是 OEM 代码页，不是 UTF-8）。"""
    for enc in ("utf-8", "oem", "mbcs"):
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _run_ps(args: list) -> tuple:
    """跑 set_slideshow.ps1，返回 (ok, 说明)。成功行是 ASCII 的 ok=...；err=... 可能是本地化文本。"""
    if not PS1.is_file():
        return False, f"缺少脚本 {PS1.name}"
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(PS1)] + args,
            capture_output=True, timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"调用 PowerShell 失败：{exc}"
    raw = ((proc.stdout or b"") + b"\n" + (proc.stderr or b"")).strip()
    out = " ".join(_decode_console(raw).split())
    return ("ok=True" in out), out[:300]


def _link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)                 # 同一分区直接硬链接，不占额外空间
    except OSError:
        shutil.copy2(src, dst)


def recycle_file(path: Path) -> None:
    """把原图移入 Windows 回收站（可还原）。非固定磁盘或回收站不可用时抛错，绝不永久删除。"""
    path = Path(path).resolve()
    drive = os.path.splitdrive(str(path))[0]
    if not drive or ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") != 3:
        raise OSError("该位置不支持回收站，文件未删除")
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR),
            ("pTo", wintypes.LPCWSTR),
            ("fFlags", wintypes.WORD),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    op = SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = 3                                    # FO_DELETE
    op.pFrom = ctypes.c_wchar_p(str(path) + "\0")    # 双 NUL 结尾的路径列表
    op.pTo = None
    op.fFlags = 0x0004 | 0x0010 | 0x0040 | 0x0400   # SILENT | NOCONFIRMATION | ALLOWUNDO | NOERRORUI
    op.fAnyOperationsAborted = False
    try:
        func = ctypes.windll.shell32.SHFileOperationW
        func.argtypes = [ctypes.POINTER(SHFILEOPSTRUCTW)]
        func.restype = ctypes.c_int
        result = func(ctypes.byref(op))
    except Exception as exc:                           # noqa: BLE001
        raise OSError(f"移入回收站失败：{exc}")
    if result != 0 or op.fAnyOperationsAborted or path.exists():
        raise OSError(result or 1, "移入回收站失败，文件未删除")


def sync_slideshow(items: list, root: Path | None = None, dest: Path | None = None) -> int:
    """把全局轮放库同步到指定 _slideshow 目录，返回图片张数。

    先收齐可用的原图，一张都没有就直接返回、**不清空目录** ——
    否则「轮放库空着点开始」会把正在跑的幻灯片素材全删掉。
    条目可以是 {lib, href} 字典（跨图库公共列表），也可以是旧的相对路径字符串（归默认图库/显式 root）。
    """
    explicit_base = Path(root).resolve() if root is not None else None
    out_dir = Path(dest) if dest is not None else SLIDESHOW_DIR
    sources = []
    for it in items:
        if isinstance(it, dict):
            lib = _item_lib(it)
            href = _item_href(it)
            try:
                base = ctx_for(lib)["root"]
            except ValueError:
                continue
        else:
            href = _item_href(it)
            base = explicit_base if explicit_base is not None else ROOT
        if not href:
            continue
        try:
            src = safe_image(href, base)
        except ValueError:
            continue
        if out_dir in src.parents:            # 别把 _slideshow 自己的副本当素材
            continue
        if src not in sources:
            sources.append(src)
    if not sources:
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.iterdir():
        if old.is_file():
            old.unlink()
    for n, src in enumerate(sources, 1):
        _link_or_copy(src, out_dir / f"{n:03d}_{src.name}")
    return len(sources)


def slideshow_status(lib_id: str = "default") -> dict:
    """轮放状态 = 我们自己的记账 + _slideshow 里的张数。

    不再读注册表判 running：静态壁纸也会落到 TranscodedWallpaper，
    那个判据把「单张壁纸」误当成「幻灯片在跑」。现在只有 start / stop /
    手动设壁纸三处会改 state，写进 app_state.json，重开程序也认得。
    """
    ctx = ctx_for(lib_id)
    running = bool(APP["running"]) and _running_lib() == ctx["id"]
    info = {"running": running, "count": 0, "interval": int(APP.get("interval") or 5)}
    try:
        info["count"] = sum(1 for p in ctx["slideshow_dir"].iterdir() if p.is_file())
    except OSError:
        pass
    return info


INDEX_LOCK = B.INDEX_LOCK


def _running_lib() -> str:
    return APP.get("running_lib") or "default"


def ctx_for(lib_id: str | None = None) -> dict:
    """返回一个图库的上下文；lib_id 缺省/空串表示内置默认图库。"""
    lib_id = (lib_id or "default").strip() or "default"
    if lib_id == "default":
        return {"id": "default", "name": "默认图库", "path": str(ROOT), "root": ROOT,
                "index": INDEX, "state": APP, "builtin": True,
                "slideshow_dir": SLIDESHOW_DIR, "cache": None}
    for rec in APP.get("local_libraries") or []:
        if rec.get("id") == lib_id:
            root = Path(rec["path"]).expanduser().resolve()
            cache = LOCAL_LIBRARY_DIR / lib_id
            return {"id": lib_id, "name": rec.get("name") or root.name,
                    "path": str(root), "root": root, "index": cache / "wall.html",
                    "state": APP, "builtin": False,
                    "slideshow_dir": cache / "_slideshow", "cache": cache}
    raise ValueError("图库不存在")


def libraries_info() -> list:
    """给前端图库管理面板用的列表（不暴露任何 token / 凭据）。"""
    out = [{"id": "default", "name": "默认图库", "path": str(ROOT),
            "builtin": True, "available": ROOT.is_dir()}]
    for rec in APP.get("local_libraries") or []:
        p = Path(rec["path"])
        out.append({"id": rec["id"], "name": rec.get("name") or p.name,
                    "path": rec["path"], "builtin": False, "available": p.is_dir()})
    return out


def _library_images(root: Path) -> tuple[list, dict]:
    if not root.is_dir():
        raise ValueError("本地图库文件夹不存在")
    images, _ = B.collect(root)
    images = [p for p in images if p.suffix.lower() in IMAGE_EXTS]
    groups = {}
    for path in images:
        groups.setdefault(B.find_collection(path, root), []).append(path)
    return images, groups


def _local_index_stale(ctx: dict) -> bool:
    idx = ctx["index"]
    if not idx.is_file() or not _index_template_ok(idx):
        return True
    try:
        idx_t = idx.stat().st_mtime
        images, _ = _library_images(ctx["root"])
    except (OSError, ValueError):
        return True
    for path in images:
        try:
            if path.stat().st_mtime > idx_t:
                return True
        except OSError:
            pass
    return False


TEMPLATE_META_RE = re.compile(
    r'<meta\s+name=["\']wall-template["\']\s+content=["\']([0-9a-f]+)["\']', re.I)


def _index_template_ok(idx: Path) -> bool:
    """缓存页是否由当前模板生成；旧页面没有指纹或指纹不同都算过期。"""
    try:
        with idx.open("r", encoding="utf-8", errors="replace") as fh:
            head = fh.read(8192)
    except OSError:
        return False
    m = TEMPLATE_META_RE.search(head)
    return bool(m and m.group(1) == B.PAGE_TEMPLATE_ID)


def _rebuild_local_locked(ctx: dict) -> dict:
    """在已持有 INDEX_LOCK 时重建本地图库页面与缩略图。"""
    root = ctx["root"]
    cache = ctx["cache"]
    if not root.is_dir():
        raise ValueError("本地图库文件夹不存在")
    cache.mkdir(parents=True, exist_ok=True)
    images, groups = _library_images(root)
    THUMB_PROGRESS.update(active=True, phase="thumbs", done=0, total=len(images),
                          made=0, reused=0, failed=0, library=ctx["id"])

    def on_progress(done, total, made, reused, failed):
        THUMB_PROGRESS.update(phase="thumbs", done=done, total=total,
                              made=made, reused=reused, failed=failed)

    try:
        # 全部集合的缩略图交给同一个有界线程池（大图按解码内存限流，写缓存原子替换）
        stats = W.ensure_thumbs_many(groups, progress=on_progress)
        THUMB_PROGRESS.update(phase="index", done=stats.get("total", len(images)),
                              total=stats.get("total", len(images)),
                              made=stats.get("made", 0), reused=stats.get("reused", 0),
                              failed=stats.get("failed", 0))
        tree, entries = B.build_entries(images, root)
        html = B.render_page(entries, tree, ctx["name"], root, True)
        idx = ctx["index"]
        tmp = idx.with_suffix(".html.tmp")
        tmp.write_text(html, encoding="utf-8")
        os.replace(tmp, idx)
        return {"images": len(entries)}
    finally:
        THUMB_PROGRESS.update(active=False, phase="")


def ensure_local_index(ctx: dict, force: bool = False) -> None:
    if ctx["builtin"]:
        return
    if force or _local_index_stale(ctx):
        with INDEX_LOCK:
            _rebuild_local_locked(ctx)


def rebuild_ctx_index(ctx: dict) -> dict:
    """重建某个图库的索引（默认或本地）。"""
    with INDEX_LOCK:
        if ctx["builtin"]:
            return B.build_index(ROOT, INDEX)
        return _rebuild_local_locked(ctx)


def thumb_of(img: Path, root: Path | None = None):
    """图片对应的缩略图路径（与 ensure_thumbs 同一套命名）。"""
    base = Path(root).resolve() if root is not None else ROOT
    try:
        coll = B.find_collection(img, base)
        return coll / "_thumbs" / W.thumb_name_for(img.relative_to(coll).as_posix())
    except (ValueError, OSError):
        return None


def _thumb_ref(href: str, root: Path | None = None) -> str:
    """给状态里的示例补一个页面能直接用的缩略图相对地址；补不上返回空串。"""
    base = Path(root).resolve() if root is not None else ROOT
    try:
        thumb = thumb_of(safe_image(href, base), base)
        if thumb is not None and thumb.is_file():
            return thumb.relative_to(base).as_posix()
    except (ValueError, OSError):
        pass
    return ""


def _clean_library_path(raw_path: str) -> Path:
    raw = str(raw_path or "").strip().strip('"').strip("'")
    if not raw:
        raise ValueError("请填写本地文件夹路径")
    raw = os.path.expandvars(os.path.expanduser(raw))
    candidate = Path(raw)
    if not candidate.is_absolute():
        # 界面和文档里的示例都用相对路径；相对路径统一从图库程序目录算起，不依赖启动时的工作目录。
        candidate = W.BASE_DIR / candidate
    root = candidate.resolve()
    if not root.is_dir():
        raise ValueError(f"文件夹不存在：{root}")
    return root


def _folder_pick_start(raw: str) -> str:
    """文件夹选择框的起始目录：优先当前输入框里已存在的目录/父目录，其次图片/主目录。"""
    raw = str(raw or "").strip().strip('"').strip("'")
    candidates = []
    if raw:
        try:
            p = Path(os.path.expandvars(os.path.expanduser(raw)))
            if not p.is_absolute():
                p = W.BASE_DIR / p
            candidates.extend([p, p.parent])
        except (OSError, ValueError):
            pass
    try:
        home = Path.home()
        candidates.extend([home / "Pictures", home])
    except (OSError, RuntimeError):
        pass
    for c in candidates:
        try:
            if c.is_dir():
                return str(c.resolve())
        except OSError:
            continue
    return ""


def pick_folder(initial: str = "", lang: str = "zh-CN") -> str:
    """弹出 Windows 资源管理器风格的文件夹选择框（IFileOpenDialog + FOS_PICKFOLDERS）。

    只依赖系统 ole32/shell32（ctypes），不依赖会被打包脚本裁掉的 tkinter。
    返回选中的绝对路径；用户取消返回空串。
    """
    return _pick_folder_impl(initial, lang, True)


def _pick_folder_impl(initial: str, lang: str, show: bool) -> str:
    if os.name != "nt":
        raise OSError("文件夹选择框只支持 Windows")
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                    ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

    def guid(text: str):
        return GUID.from_buffer_copy(uuid.UUID(text).bytes_le)

    def com_call(ptr, index, restype, argtypes, *args):
        vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtbl[index])
        return fn(ptr, *args)

    def check(hr, what):
        if hr < 0:
            raise OSError(f"{what}失败（HRESULT 0x{hr & 0xFFFFFFFF:08X}）")

    ole32 = ctypes.WinDLL("ole32")
    shell32 = ctypes.WinDLL("shell32")
    user32 = ctypes.WinDLL("user32")
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    ole32.CoCreateInstance.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None
    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype = None
    shell32.SHCreateItemFromParsingName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p,
                                                    ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    shell32.SHCreateItemFromParsingName.restype = ctypes.c_long
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = ctypes.c_void_p

    co_init = ole32.CoInitializeEx(None, 0x2)       # COINIT_APARTMENTTHREADED
    if co_init < 0:
        raise OSError(f"初始化文件夹选择框失败（HRESULT 0x{co_init & 0xFFFFFFFF:08X}）")
    dialog = ctypes.c_void_p()
    folder_item = ctypes.c_void_p()
    try:
        clsid = guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")   # FileOpenDialog
        iid = guid("D57C7288-D4AD-4768-BE02-9D969532D960")     # IFileOpenDialog
        hr = ole32.CoCreateInstance(ctypes.cast(ctypes.byref(clsid), ctypes.c_void_p), None, 1,
                                    ctypes.cast(ctypes.byref(iid), ctypes.c_void_p),
                                    ctypes.byref(dialog))
        check(hr, "创建文件夹选择框")
        opts = wintypes.DWORD(0)
        hr = com_call(dialog, 10, ctypes.c_long, [ctypes.POINTER(wintypes.DWORD)], ctypes.byref(opts))
        check(hr, "读取文件夹选择框选项")
        # FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR | FOS_DONTADDTORECENT
        opts.value |= 0x00000020 | 0x00000040 | 0x00000800 | 0x00000008 | 0x02000000
        hr = com_call(dialog, 9, ctypes.c_long, [wintypes.DWORD], opts.value)  # SetOptions
        check(hr, "设置文件夹选择框选项")
        zh = str(lang or "").lower().startswith("zh")
        title = "选择图片文件夹" if zh else "Choose an image folder"
        ok_label = "选择此文件夹" if zh else "Select this folder"
        com_call(dialog, 17, ctypes.c_long, [wintypes.LPCWSTR], title)        # SetTitle
        com_call(dialog, 18, ctypes.c_long, [wintypes.LPCWSTR], ok_label)     # SetOkButtonLabel
        start = _folder_pick_start(initial)
        if start:
            iid_item = guid("43826D1E-E718-42EE-BC55-A1E261C37BFE")           # IShellItem
            hr = shell32.SHCreateItemFromParsingName(
                start, None, ctypes.cast(ctypes.byref(iid_item), ctypes.c_void_p),
                ctypes.byref(folder_item))
            if hr == 0 and folder_item.value:
                com_call(dialog, 12, ctypes.c_long, [ctypes.c_void_p], folder_item)  # SetFolder
        if not show:
            return ""
        parent = user32.GetForegroundWindow() or None
        hr = com_call(dialog, 3, ctypes.c_long, [ctypes.c_void_p], parent)    # Show
        if (hr & 0xFFFFFFFF) == 0x800704C7:                                   # ERROR_CANCELLED
            return ""
        check(hr, "打开文件夹选择框")
        result_item = ctypes.c_void_p()
        hr = com_call(dialog, 20, ctypes.c_long, [ctypes.POINTER(ctypes.c_void_p)],
                      ctypes.byref(result_item))
        check(hr, "读取所选文件夹")
        try:
            psz = ctypes.c_void_p()
            hr = com_call(result_item, 5, ctypes.c_long, [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)],
                          0x80058000, ctypes.byref(psz))                      # SIGDN_FILESYSPATH
            check(hr, "读取文件夹路径")
            try:
                return ctypes.wstring_at(psz.value) if psz.value else ""
            finally:
                ole32.CoTaskMemFree(psz)
        finally:
            if result_item.value:
                com_call(result_item, 2, ctypes.c_ulong, [])                  # Release
    finally:
        if folder_item.value:
            com_call(folder_item, 2, ctypes.c_ulong, [])
        if dialog.value:
            com_call(dialog, 2, ctypes.c_ulong, [])
        ole32.CoUninitialize()


def _library_record(lib_id: str) -> dict | None:
    for rec in APP.get("local_libraries") or []:
        if rec.get("id") == lib_id:
            return rec
    return None


def add_local_library(raw_path: str, raw_name: str = "") -> tuple[dict, bool]:
    """登记（或更新名称后重新扫描）一个本地图片文件夹；不移动、不复制原图。"""
    root = _clean_library_path(raw_path)
    norm = os.path.normcase(str(root))
    name = re.sub(r"\s+", " ", str(raw_name or "").strip())[:80]
    for rec in APP.get("local_libraries") or []:
        try:
            if os.path.normcase(str(Path(rec["path"]).resolve())) == norm:
                if name:
                    rec["name"] = name
                ensure_local_index(ctx_for(rec["id"]), force=False)
                save_state()
                return rec, False
        except OSError:
            continue
    lid = "lib-" + hashlib.sha1(norm.encode("utf-8")).hexdigest()[:12]
    rec = {"id": lid, "name": name or root.name or str(root),
           "path": str(root)}
    APP.setdefault("local_libraries", []).append(rec)
    try:
        ensure_local_index(ctx_for(lid), force=True)
    except Exception:
        APP["local_libraries"].remove(rec)
        shutil.rmtree(LOCAL_LIBRARY_DIR / lid, ignore_errors=True)
        raise
    save_state()
    return rec, True


def rescan_local_library(lib_id: str) -> dict:
    ctx = ctx_for(lib_id)
    if ctx["builtin"]:
        raise ValueError("内置图库不需要手动扫描，下载完成后会自动重建")
    if not ctx["root"].is_dir():
        raise ValueError(f"本地图库文件夹不存在：{ctx['root']}")
    ensure_local_index(ctx, force=True)
    return ctx


def remove_local_library(lib_id: str) -> None:
    rec = _library_record(lib_id)
    if rec is None:
        raise ValueError("图库不存在")
    if APP.get("running") and _running_lib() == lib_id:
        raise ValueError("这个图库正在轮放，请先停止轮放")
    APP["local_libraries"].remove(rec)
    # 收藏夹 / 轮放库是公共的：移除图库时清掉属于它的条目，其余图库的条目保持不动。
    APP["favorites"] = [f for f in APP.get("favorites", []) if _item_lib(f) != lib_id]
    APP["slides"] = [f for f in APP.get("slides", []) if _item_lib(f) != lib_id]
    save_state()
    shutil.rmtree(LOCAL_LIBRARY_DIR / lib_id, ignore_errors=True)
    if APP.get("running"):
        try:
            running_ctx = ctx_for(_running_lib())
            left = sync_slideshow(APP["slides"], dest=running_ctx["slideshow_dir"])
        except ValueError:
            left = 0
        if not left:
            APP["running"] = False
            APP["running_lib"] = ""
            save_state()


def drop_from_slideshow(target: Path, dest: Path | None = None) -> int:
    """删掉 _slideshow 里指向这张图的硬链接副本（文件名是 `NNN_原名`）。"""
    n = 0
    out_dir = Path(dest) if dest is not None else SLIDESHOW_DIR
    try:
        for p in out_dir.iterdir():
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
QUIT = {"requested": 0.0, "served": 0.0, "gen": 0, "lock": threading.Lock()}


def mark_page_alive() -> None:
    """记录一次页面/状态请求；用来区分 F5 刷新与真正关窗。"""
    with QUIT["lock"]:
        QUIT["served"] = time.time()


def shutdown_server() -> None:
    srv = SERVER
    if srv is None:
        return
    threading.Thread(target=srv.shutdown, daemon=True).start()


def request_quit(delay: float = 1.5) -> None:
    """页面发来的「关窗了」。延时一下再退：这期间如果新页面加载并请求状态，说明只是刷新。

    每次请求带独立代号 gen：连续 F5 时多个延时线程并存，只有最后一次 quit 请求有权决定退出；
    旧的延时线程必须直接放弃，不能拿新的 requested 去判断，否则会把刷新误判成关窗。
    """
    with QUIT["lock"]:
        QUIT["gen"] += 1
        gen = QUIT["gen"]
        QUIT["requested"] = time.time()

    def run():
        time.sleep(delay)
        with QUIT["lock"]:
            if gen != QUIT["gen"]:
                return                      # 已有更新的 quit 请求，交给那条定时器判断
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

    def _lib_id(self, parsed=None, data=None) -> str:
        if isinstance(data, dict) and str(data.get("lib") or "").strip():
            return str(data.get("lib")).strip()
        if parsed is not None:
            qs = urllib.parse.parse_qs(parsed.query)
            val = (qs.get("lib") or [""])[0].strip()
            if val:
                return val
        return "default"

    def _text(self, text: str, code: int = 200):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # ---------- 路由 ----------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in ("/", "/wall.html", "/index.html"):
            return self._page("default")
        m = re.match(r"^/local/([^/]+)/wall\.html$", path)
        if m:
            return self._page(urllib.parse.unquote(m.group(1)))
        if path == "/api/state":
            mark_page_alive()               # 新页面 loadFav() 的状态请求也算“刷新成功”
            try:
                ctx = ctx_for(self._lib_id(parsed))
            except ValueError as exc:
                return self._json({"error": str(exc)}, 404)
            try:
                ss = slideshow_status(_running_lib() if APP["running"] else ctx["id"])
            except ValueError:
                ss = slideshow_status(ctx["id"])
            return self._json({"library": ctx["id"],
                               "favorites": APP["favorites"],
                               "slides": APP["slides"],
                               "interval": APP["interval"],
                               "running": bool(APP["running"]),
                               "running_lib": _running_lib() if APP["running"] else "",
                               "libraries": libraries_info(),
                               "progress": dict(THUMB_PROGRESS),
                               "slideshow": ss})
        if path == "/api/info":
            ctx = ctx_for(self._lib_id(parsed))
            return self._json({"root": str(ctx["root"]), "library": ctx["id"],
                               "current": current_wallpaper(),
                               "styles": STYLE_NAMES})
        if path == "/api/slideshow":
            ctx = ctx_for(self._lib_id(parsed))
            return self._json(slideshow_status(ctx["id"]))
        if path == "/api/quit":
            return self._quit(parsed)
        return super().do_GET()

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/update/"):
            return self._post()
        return self._while_running(self._post)

    def _while_running(self, operation, *args):
        global ACTIVE_REQUESTS
        with SERVICE_LOCK:
            if UPDATES.snapshot()["phase"] == "installing":
                return self._json({"error": "更新安装中"}, 503)
            ACTIVE_REQUESTS += 1
        try:
            return operation(*args)
        finally:
            with SERVICE_LOCK:
                ACTIVE_REQUESTS -= 1

    def _post(self):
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

        if path.startswith("/api/update/"):
            action = path.removeprefix("/api/update/")
            try:
                with SERVICE_LOCK:
                    result = UPDATES.handle(action, data)
            except ValueError:
                return self._json({"error": "invalid"}, 400)
            try:
                return self._json(result)
            finally:
                if action == "install" and result["phase"] == "installing":
                    shutdown_server()
        if path.startswith("/api/download/"):
            return self._download(path.removeprefix("/api/download/"), data)

        try:
            lib_id = self._lib_id(parsed, data)
            if path == "/api/libraries/pick-folder":
                try:
                    chosen = pick_folder(str(data.get("initial") or ""), str(data.get("lang") or "zh-CN"))
                except (OSError, ValueError) as exc:
                    return self._json({"ok": False, "error": str(exc)}, 500)
                if not chosen:
                    return self._json({"ok": True, "cancelled": True, "path": ""})
                return self._json({"ok": True, "cancelled": False, "path": chosen})
            if path == "/api/libraries/add":
                rec, created = add_local_library(data.get("path", ""), data.get("name", ""))
                ctx = ctx_for(rec["id"])
                images = len(_library_images(ctx["root"])[0])
                print(f"[本地图库] {'添加' if created else '刷新'} {rec['name']} -> {rec['path']}（{images} 张）",
                      flush=True)
                return self._json({"ok": True, "created": created, "images": images,
                                   "library": {"id": rec["id"], "name": rec["name"],
                                               "path": rec["path"], "builtin": False},
                                   "libraries": libraries_info()})
            if path == "/api/libraries/rescan":
                lid = str(data.get("id") or "").strip()
                rescan_local_library(lid)
                ctx = ctx_for(lid)
                images = len(_library_images(ctx["root"])[0])
                print(f"[本地图库] 重新扫描 {ctx['name']}（{images} 张）", flush=True)
                return self._json({"ok": True, "id": lid, "images": images,
                                   "libraries": libraries_info()})
            if path == "/api/libraries/remove":
                lid = str(data.get("id") or "").strip()
                remove_local_library(lid)
                print(f"[本地图库] 移出列表 {lid}（文件未删除）", flush=True)
                return self._json({"ok": True, "libraries": libraries_info(),
                                   "favorites": APP["favorites"], "slides": APP["slides"],
                                   "running": bool(APP["running"]),
                                   "running_lib": _running_lib() if APP["running"] else ""})

            ctx = ctx_for(lib_id)
            ctx_root = ctx["root"]
            if path == "/api/fav":
                items = clean_favorites(data.get("favorites"))
                APP["favorites"] = items
                save_state()
                # 收藏夹只是收藏，不再喂给轮放 —— 轮放库（/api/slides）才是轮放的列表
                print(f"[收藏] {len(items)} 张", flush=True)
                return self._json({"ok": True, "favorites": items})
            if path == "/api/slides":
                old_keys = [_item_key(f) for f in APP["slides"]]
                items = clean_favorites(data.get("slides"))
                new_keys = [_item_key(f) for f in items]
                APP["slides"] = items
                save_state()
                # 轮放正在跑的时候，Windows 指向的是 _slideshow 里的硬链接副本。
                # 这里只更新目录，**不重新 SetSlideshow** —— 正在看的那一轮不会跳回第一张，
                # 新列表等下次「开始轮放」时才真正生效（前端会提示这一点）。
                synced = 0
                # 仅修复 thumb 等元数据、图片顺序没变时不要重建 _slideshow：
                # 否则启动时自动修缩略图也会动到正在播放的目录。
                if APP["running"] and old_keys != new_keys:
                    try:
                        run_ctx = ctx_for(_running_lib())
                        synced = sync_slideshow(items, dest=run_ctx["slideshow_dir"])
                        if synced:
                            print(f"[Windows 轮放] 目录已更新为 {synced} 张（下次开始时生效）", flush=True)
                    except ValueError:
                        synced = 0
                print(f"[轮放库] {len(items)} 张"
                      + ("（轮放目录已更新）" if synced else ""), flush=True)
                return self._json({"ok": True, "slides": items, "synced": bool(synced),
                                   "applied": False})
            if path == "/api/interval":
                sec = max(1, min(int(data.get("sec") or APP.get("interval") or 5), 86400))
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
                if APP["running"]:
                    try:
                        out_dir = ctx_for(_running_lib())["slideshow_dir"]
                    except ValueError:
                        out_dir = None
                    if out_dir is not None and out_dir.is_dir():
                        try:
                            has_img = any(p.is_file() for p in out_dir.iterdir())
                        except OSError:
                            has_img = False
                        if has_img:
                            applied, out = _run_ps(
                                ["-Folder", str(out_dir), "-Seconds", str(sec)])
                            print(f"[Windows 轮放] 间隔改成 {sec}s -> {out}", flush=True)
                return self._json({"ok": True, "interval": sec, "applied": applied})
            if path == "/api/wallpaper":
                img = safe_image(data.get("path", ""), ctx_root)
                style = str(data.get("style") or "fill")
                set_wallpaper(img, style)
                was_running = bool(APP["running"])
                APP["running"] = False        # 手动设壁纸会把幻灯片顶掉，账要跟着改
                APP["running_lib"] = ""
                if was_running:
                    save_state()
                print(f"[壁纸] {img.name}  样式={STYLE_NAMES.get(style, style)}"
                      f"{'（轮放已停）' if was_running else ''}", flush=True)
                return self._json({"ok": True, "applied": str(img),
                                   "style": STYLE_NAMES.get(style, style),
                                   "stopped_slideshow": was_running,
                                   "slideshow": slideshow_status(ctx["id"])})
            if path == "/api/delete":
                img = safe_image(data.get("path", ""), ctx_root)
                if ctx["slideshow_dir"] in img.parents:
                    raise ValueError("这是轮放用的副本，不是原图；请先在收藏夹 / 轮放库里移出再删除原图")
                rel = img.relative_to(ctx_root).as_posix()
                deleted_key = (ctx["id"], rel)
                was_fav = any(_item_key(f) == deleted_key for f in APP["favorites"])
                was_slide = any(_item_key(f) == deleted_key for f in APP["slides"])
                thumb = thumb_of(img, ctx_root)
                size = img.stat().st_size
                # 先真正移入回收站；这一步失败就抛错中止，不改状态、不删缩略图。
                recycle_file(img)
                if thumb and thumb.is_file():
                    try:
                        thumb.unlink()
                    except OSError as exc:
                        print("[删除] 缩略图缓存清理失败：", exc, flush=True)
                links = drop_from_slideshow(img, ctx["slideshow_dir"])
                # 收藏夹 / 轮放库是全局公共的：只摘掉“这个图库里的这个相对路径”。
                if was_fav:
                    APP["favorites"] = [f for f in APP["favorites"] if _item_key(f) != deleted_key]
                if was_slide:
                    APP["slides"] = [f for f in APP["slides"] if _item_key(f) != deleted_key]
                if was_fav or was_slide:
                    save_state()

                # 轮放正在跑：只把目录同步一下，不重新 SetSlideshow。
                # 正在看的那一轮不会被打断；已被删除的那张如果正好轮到，Windows 会跳到下一张。
                note = ""
                if APP["running"] and was_slide:
                    try:
                        run_ctx = ctx_for(_running_lib())
                        left = sync_slideshow(APP["slides"], dest=run_ctx["slideshow_dir"])
                    except ValueError:
                        left = 0
                    if left:
                        note = f"  轮放目录剩 {left} 张（下次开始时生效）"
                        print(f"[Windows 轮放] 目录更新，剩 {left} 张（下次开始时生效）", flush=True)
                    else:
                        # 轮放库被删空了：没东西可转，账上标成停止，别留一个指向空目录的幻灯片
                        APP["running"] = False
                        APP["running_lib"] = ""
                        save_state()
                        note = "  轮放库已空，轮放停止"
                        print("[Windows 轮放] 轮放库已空，轮放停止", flush=True)
                stats = {}
                try:
                    stats = rebuild_ctx_index(ctx)
                except Exception as exc:              # noqa: BLE001
                    print("索引重建失败：", exc, flush=True)
                print(f"[删除] {rel} 已移入回收站  {size / 1048576:.1f} MB  "
                      f"轮放副本 {links} 张  索引剩 {stats.get('images')} 张{note}", flush=True)
                try:
                    ss = slideshow_status(_running_lib() if APP["running"] else ctx["id"])
                except ValueError:
                    ss = slideshow_status(ctx["id"])
                return self._json({"ok": True, "recycled": True, "deleted": rel,
                                   "images": stats.get("images"),
                                   "favorites": APP["favorites"],
                                   "slides": APP["slides"],
                                   "slideshow": ss})
            if path == "/api/reveal":
                img = safe_image(data.get("path", ""), ctx_root)
                subprocess.Popen(["explorer", "/select,", str(img)])
                return self._json({"ok": True})
            if path == "/api/slideshow":
                action = str(data.get("action") or "")
                if action == "start":
                    raw_items = data.get("items")
                    if isinstance(raw_items, list) and raw_items:
                        items = clean_favorites([
                            it if isinstance(it, dict) else {"href": it} for it in raw_items])
                    else:
                        items = APP["slides"]
                    secs = max(1, min(int(data.get("interval") or APP.get("interval") or 5), 86400))
                    n = sync_slideshow(items, dest=ctx["slideshow_dir"])
                    if not n:
                        return self._json({"error": "列表里没有可用的图片"}, 400)
                    ok, out = _run_ps(["-Folder", str(ctx["slideshow_dir"]), "-Seconds", str(secs)])
                    print(f"[Windows 轮放] {n} 张 / {secs}s -> {out}", flush=True)
                    if not ok:
                        return self._json({"ok": False, "error": out}, 200)
                    APP["slides"] = items
                    APP["interval"] = secs
                    APP["running"] = True
                    APP["running_lib"] = ctx["id"]
                    save_state()
                    if HIDE_CONSOLE:
                        hide_console()
                    return self._json({"ok": True, **slideshow_status(ctx["id"])})
                if action == "stop":
                    stop_ctx = ctx
                    if APP["running"]:
                        try:
                            stop_ctx = ctx_for(_running_lib())
                        except ValueError:
                            stop_ctx = ctx
                    items = data.get("items") or APP["slides"]
                    first = None
                    for it in items:
                        try:
                            if isinstance(it, dict):
                                base = ctx_for(_item_lib(it))["root"]
                            else:
                                base = stop_ctx["root"]
                            first = safe_image(_item_href(it), base)
                            break
                        except ValueError:
                            continue
                    if first is None:
                        try:
                            first = next(p for p in stop_ctx["slideshow_dir"].iterdir() if p.is_file())
                        except (OSError, StopIteration):
                            first = None
                    if first is None:
                        return self._json({"error": "没有可恢复的图片"}, 400)
                    ok, out = _run_ps(["-Single", str(first)])
                    APP["running"] = False
                    APP["running_lib"] = ""
                    save_state()
                    print(f"[Windows 轮放] 停止 -> {out}", flush=True)
                    if HIDE_CONSOLE:
                        show_console()
                    return self._json({"ok": ok, **slideshow_status(ctx["id"])})
                return self._json({"error": "action 只能是 start / stop"}, 400)
            return self._json({"error": "not found"}, 404)
        except ValueError as exc:
            return self._json({"error": str(exc)}, 400)
        except OSError as exc:
            return self._json({"error": f"设置失败：{exc}"}, 500)

    # ---------- 工具 ----------
    def _download(self, action, data):
        try:
            if action == "pick":
                chosen = pick_folder(str(DOWNLOADS.root), str(data.get("lang") or "zh-CN"))
                return self._json({"path": chosen or ""})
            result = DOWNLOADS.handle(action, data)
        except (ValueError, RuntimeError) as exc:
            return self._json({"error": str(exc)}, 400)
        except OSError:
            return self._json({"error": "无法访问文件，请检查路径和读写权限"}, 500)
        if not isinstance(result, bytes):
            return self._json(result)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(result)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(result)

    def _quit(self, parsed):
        token = (urllib.parse.parse_qs(parsed.query).get("t") or [""])[0]
        if token != TOKEN:
            return self._json({"error": "token 不对"}, 403)
        request_quit()
        return self._json({"ok": True, "bye": True})

    def _page(self, lib_id: str = "default"):
        # A GET can rebuild an absent index or rescan an entire local library.
        return self._while_running(self._render_page, lib_id)

    def _render_page(self, lib_id: str):
        mark_page_alive()                 # 有页面请求 = 没在关窗（刷新会取消退出）
        try:
            ctx = ctx_for(lib_id)
        except ValueError:
            return self._text("图库不存在", 404)
        if not ctx["builtin"]:
            try:
                ensure_local_index(ctx)
            except Exception as exc:              # noqa: BLE001
                return self._text("本地图库无法打开：" + str(exc), 503)
        elif not ctx["index"].is_file():
            try:
                with INDEX_LOCK:
                    B.build_index(ROOT, INDEX)
            except Exception as exc:              # noqa: BLE001
                return self._text("图库索引不存在，且重建失败：" + str(exc), 503)
        try:
            with INDEX_LOCK:
                html = ctx["index"].read_text(encoding="utf-8")
            # 只在本地服务中加载下载中心，离线索引仍能单独打开。
            css = "\n".join((WEB_DIR / name).read_text(encoding="utf-8")
                            for name in ("download.css", "tags.css", "update.css"))
            js = "\n;\n".join((WEB_DIR / name).read_text(encoding="utf-8")
                              for name in ("tags.js", "download.js", "update.js"))
            html = html.removesuffix("</html>") + f"<style>{css}</style><script>{js}</script></html>"
        except OSError as exc:
            return self._text("图库页面读取失败：" + str(exc), 503)
        # 窗口标题固定成程序名：Chrome --app 的标题栏取的就是 <title>，
        # 旧 wall.html 里还是「目录名 (N)」，这里统一盖掉（新生成的页面已经是这个标题）。
        html = re.sub(r"<title>.*?</title>", "<title>wallhaven-gallery</title>",
                      html, count=1, flags=re.S)
        # 页面没有 <head>，把 token 插在 charset 后面（找不到就退回插到最前面）
        inject = serve_bootstrap(ctx["id"])
        if '<meta charset="utf-8">' in html:
            html = html.replace('<meta charset="utf-8">',
                                '<meta charset="utf-8">' + inject, 1)
        else:
            html = inject + html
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
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def translate_path(self, path):
        """默认图库从 ROOT 取静态文件；/local/<id>/... 从对应的本地图库目录取。"""
        raw = urllib.parse.urlparse(path).path
        m = re.match(r"^/local/([^/]+)/(.*)$", raw)
        if m:
            try:
                ctx = ctx_for(urllib.parse.unquote(m.group(1)))
            except ValueError:
                return str(ROOT / "__denied__")
            base = ctx["root"]
            rel = urllib.parse.unquote(m.group(2)).lstrip("/")
            target = (base / rel).resolve()
            if base not in target.parents and target != base:
                return str(base / "__denied__")
            return str(target)
        rel = raw.lstrip("/")
        target = (ROOT / urllib.parse.unquote(rel)).resolve()
        if ROOT not in target.parents and target != ROOT:
            return str(ROOT / "__denied__")
        return str(target)


def _browser_candidates() -> list:
    """按 Chrome 优先、Edge 兜底的顺序找浏览器；路径从环境变量和 PATH 推导，不写死盘符。"""
    out = []
    browsers = (
        ("chrome.exe", ("Google", "Chrome", "Application", "chrome.exe")),
        ("msedge.exe", ("Microsoft", "Edge", "Application", "msedge.exe")),
    )
    for exe_name, parts in browsers:
        found = shutil.which(exe_name)
        if found and found not in out:
            out.append(found)
        for env_name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_name)
            if not base:
                continue
            path = str(Path(base).joinpath(*parts))
            if path not in out:
                out.append(path)
    return out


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
    for exe in _browser_candidates():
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
    if not INDEX.is_file() or not _index_template_ok(INDEX):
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


def check_gallery_page(httpd):
    """Request the real HTML over loopback before committing an update."""
    # A previous window can still enqueue requests on the reused port.
    # Keep accepting until our probe has actually received its full response.
    worker = threading.Thread(target=httpd.serve_forever, args=(.05,), daemon=True)
    worker.start()
    client = HTTPConnection("127.0.0.1", httpd.server_port, timeout=15)
    try:
        client.request("GET", "/wall.html")
        response = client.getresponse()
        html = response.read()
        if response.status != 200 or TOKEN.encode() not in html or b"up-install" not in html:
            raise RuntimeError("更新后图库页面加载失败")
    finally:
        client.close()
        httpd.shutdown()
        worker.join()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0, help="端口，0 = 用上次的端口，没有就随机")
    ap.add_argument("--no-open", action="store_true", help="只起服务，不自动开窗口")
    ap.add_argument("--update-health", help=argparse.SUPPRESS)
    ap.add_argument("--style", default="fill", choices=sorted(STYLES),
                    help="设为壁纸时的填充方式，默认 fill（填充）")
    ap.add_argument("--hide-console", action="store_true",
                    help="旧版 .cmd 兼容选项：开始轮放时隐藏控制台（run-serve.exe 用 pythonw 启动，没有控制台，不需要它）")
    args = ap.parse_args()

    headless = args.no_open or os.environ.get("WALL_GALLERY_NO_OPEN") == "1"
    with GalleryInstance(W.BASE_DIR) as instance:
        if not instance.primary:
            if args.update_health:
                raise SystemExit("Another gallery instance is running during the update.")
            instance.notify_duplicate(headless)
            return
        _serve(args, instance, headless)


def _serve(args, instance: GalleryInstance, headless: bool) -> None:
    global SERVER, HIDE_CONSOLE

    # Keep a headless launch headless across the detached updater and rollback.
    if args.no_open:
        os.environ["WALL_GALLERY_NO_OPEN"] = "1"
    pending = UPDATES.work / "pending.json"
    if UPDATES.state["kind"] == "portable" and pending.exists() and not args.update_health:
        raise SystemExit("更新尚未完成，请使用 run-serve.exe 恢复")
    UPDATES.register_session()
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
    if args.update_health:
        if (not UPDATES.state["enabled"] or not pending.exists()
                or not re.fullmatch("[0-9a-f]{32}", args.update_health)):
            raise SystemExit("无效的更新启动请求")
        check_gallery_page(httpd)
    if APP.get("port") != port:
        APP["port"] = port
        save_state()

    url = f"http://127.0.0.1:{port}/wall.html"
    print(f"图库目录 : {ROOT}")
    print(f"服务地址 : {url}")
    print(f"收藏夹   : {len(APP['favorites'])} 张   轮放库: {len(APP['slides'])} 张（存在 {STATE_FILE.name}）")
    print(f"本地图库 : {len(APP.get('local_libraries') or [])} 个")
    print(f"填充方式 : {STYLE_NAMES[args.style]}（换图时生效）")
    print("关掉窗口就等于关掉本程序。", flush=True)

    proc = None
    if not headless:
        proc = open_app_window(url)
        if proc is None:
            print("没找到 Chrome，改用默认浏览器打开", flush=True)
            if not webbrowser.open(url) and args.update_health:
                raise SystemExit("浏览器启动失败")
        else:
            instance.register_browser(proc.pid)
            threading.Thread(target=watch_client, args=(proc,), daemon=True).start()
            _hook_console_close(proc)

    try:
        if args.update_health:
            marker = UPDATES.work / ("healthy-" + args.update_health)
            marker.write_text(args.update_health, encoding="ascii")
            marker.replace(UPDATES.work / "healthy")
            for _ in range(300):
                if not pending.exists():
                    break
                time.sleep(.05)
            else:
                raise SystemExit("更新确认超时")
        UPDATES.start()
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出")
    finally:
        httpd.server_close()
        DOWNLOADS.shutdown()
        # 正文：服务停了，我们自己起的那个 Chrome 窗口也别留着
        # （它有独立 user-data-dir，不会影响平时用的浏览器；关掉窗口、内存就还回去）
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass


if __name__ == "__main__":
    main()
