#!/usr/bin/env python3
"""Danbooru batch downloader (no CLI args, everything configured at the top).

Dependency:  pip install gallery-dl
Run:         python fetch.py

About the proxy: danbooru.donmai.us is not reachable from mainland China
without one. This script finds a working proxy by itself (system proxy,
env vars, common local ports) and tells you clearly if none is usable.
"""
import json
import os
import re
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path
from urllib.parse import quote


def safe_dirname(tags):
    """把 tag 列表变成一个合法的 Windows 目录名。

    Windows 文件名不允许 < > : \" / \\ | ? * 这些字符，而 tag 语法里
    score:>200 这类恰好全占了。做法：非法字符统一换成 '_'，
    再把连续的下划线压成一个，避免 order_score__200 这种丑名字。
    """
    raw = "_".join(tags)
    cleaned = re.sub(r'[<>:"/\\|?*\s]', "_", raw)
    return re.sub(r"_+", "_", cleaned).strip("_")

# ======================= CONFIG: only edit here =======================
#
# TAGS -- max 2 tags (hard limit of Danbooru anonymous search, extras dropped).
#   First slot: content.  Second slot: ordering / filter.
#
#   content
#       completely_nude    fully nude, no clothing at all
#       nude               nude, but jewelry/socks may remain
#       topless            bare upper body
#       bottomless         bare lower body
#
#   censoring (costs a slot, so it replaces one content tag)
#       uncensored         no censor bars
#       censored           censored
#       mosaic_censoring   mosaic
#       bar_censor         black bar
#
#   scene
#       bathroom, onsen, bedroom, beach, shower, poolside
#
#   pose / framing
#       from_below, cowgirl_shot, standing, lying, all_fours, spread_legs, arms_up
#
#   ordering / filtering (best in the second slot)
#       order:score        highest score first  -> punchy historical classics
#       order:favcount     most favourited first -> easier on the eyes
#       rating:explicit    explicit only
#       score:>200         score above 200 only
#       -ai-generated      exclude AI art (minus = negation, costs a slot too)
#
#   examples
#       ["completely_nude", "order:score"]
#       ["completely_nude", "uncensored"]
#       ["completely_nude", "bathroom"]
#       ["nude", "from_below"]
#
TAGS = ["uncensored", "score:>200"]

# COUNT -- how many images you want.
COUNT = 500

# IMAGES_ONLY -- True skips mp4/webm/m4v video posts.
IMAGES_ONLY = True

# PROXY --
#   "auto"              detect automatically (recommended)
#   ""                  force direct connection
#   "http://host:port"  use exactly this one
PROXY = "auto"

# OUT_ROOT -- output root, defaults to pics/ next to this script.
OUT_ROOT = Path(__file__).resolve().parent / "pics"

# Retry counts: the proxy occasionally drops long TLS transfers.
PASSES = 3  # whole-run retries
RETRIES = 10  # per-file retries

# SLEEP_REQUEST -- seconds between requests; too low gets you HTTP 429.
SLEEP_REQUEST = 1.0
# ======================================================================

# config.json（可选）—— 同目录下有这个文件时覆盖上面几项，这样拿到包的人
# 不用改 .py。键名：tags / count / images_only / proxy / out_root /
# passes / retries / sleep_request。out_root 支持相对路径（相对本文件目录）。
def _load_json_config(path):
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print("failed to read config.json, continuing with defaults:", exc)
        return
    if not isinstance(data, dict):
        print("config.json must contain a top-level object, continuing with defaults")
        return
    g = globals()
    mapping = {"tags": "TAGS", "count": "COUNT", "images_only": "IMAGES_ONLY",
               "proxy": "PROXY", "passes": "PASSES", "retries": "RETRIES",
               "sleep_request": "SLEEP_REQUEST"}
    for key, var in mapping.items():
        if key in data:
            g[var] = data[key]
    if "out_root" in data:
        p = Path(str(data["out_root"])).expanduser()
        g["OUT_ROOT"] = p if p.is_absolute() else (path.parent / p)
    unknown = set(data) - set(mapping) - {"out_root"}
    for key in sorted(unknown):
        print("unknown key in config.json, ignoring:", key)


_load_json_config(Path(__file__).resolve().parent / "config.json")

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
PROBE_URL = "https://danbooru.donmai.us/"
COMMON_PROXY_PORTS = (7897, 7890, 10809, 10808, 1080, 2080, 8889, 8081)


def port_open(port, timeout=0.15):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout):
            return True
    except OSError:
        return False


def windows_system_proxy():
    """Read the WinINET proxy setting; empty string when disabled or unavailable."""
    if os.name != "nt":
        return ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
            if not winreg.QueryValueEx(key, "ProxyEnable")[0]:
                return ""
            server = winreg.QueryValueEx(key, "ProxyServer")[0]
    except OSError:
        return ""
    if not server:
        return ""
    # might be "http=127.0.0.1:7890;https=127.0.0.1:7890"
    for part in server.split(";"):
        if part.startswith("http="):
            server = part[5:]
            break
    else:
        server = server.split(";")[0]
    if not server.startswith(("http://", "https://", "socks")):
        server = "http://" + server
    return server


def resolve_proxy():
    """Return (proxy_url, where_it_came_from)."""
    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        value = os.environ.get(name)
        if value:
            return value, f"env {name}"
    system = windows_system_proxy()
    if system:
        return system, "windows system proxy"
    for port in COMMON_PROXY_PORTS:
        if port_open(port):
            return f"http://127.0.0.1:{port}", f"local port {port}"
    return "", "direct"


def open_url(url, proxy, timeout=10):
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy
                                            else {})]  # empty dict = ignore system proxy
    opener = urllib.request.build_opener(*handlers)
    return opener.open(url, timeout=timeout)


def check_reachable(proxy):
    try:
        with open_url(PROBE_URL, proxy, timeout=12) as response:
            response.read(1)
        return True
    except Exception as exc:
        return str(exc)


def count_images(directory):
    if not directory.exists():
        return 0
    return sum(1 for p in directory.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)


def main():
    try:
        import gallery_dl  # noqa: F401
    except ImportError:
        sys.exit("gallery-dl not installed. run: pip install gallery-dl")

    if PROXY.lower() == "auto":
        proxy, source = resolve_proxy()
    else:
        proxy, source = PROXY, "configured"

    open_ports = [p for p in COMMON_PROXY_PORTS if port_open(p)]

    print(f"proxy  : {proxy or '(direct)'}  <- {source}")
    print("checking network...")
    reachable = check_reachable(proxy)
    if reachable is not True:
        print()
        print("=" * 68)
        print("CANNOT REACH danbooru.donmai.us")
        print(f"  reason : {reachable}")
        print(f"  proxy  : {proxy or '(none)'}")
        print(f"  local proxy ports open: {open_ports or 'none'}")
        print()
        print("Danbooru is not reachable from mainland China without a proxy.")
        print("Pick one of these:")
        print("  1. Start your proxy client (Clash / v2rayN / v2rayA ...) and turn")
        print("     on 'System Proxy', then run this script again.")
        print("  2. Set an environment variable and rerun:")
        print("       set HTTPS_PROXY=http://127.0.0.1:7890")
        print("  3. Put the address into PROXY at the top of this file.")
        print("=" * 68)
        sys.exit(1)

    tags = [t.strip() for t in TAGS if t.strip()]
    if len(tags) > 2:
        print(f"[warn] anonymous allows max 2 tags, dropping: {', '.join(tags[2:])}")
        tags = tags[:2]
    if not tags:
        sys.exit("TAGS is empty")

    tag_query = "+".join(quote(t, safe="") for t in tags)
    out_dir = OUT_ROOT / safe_dirname(tags)
    url = f"https://danbooru.donmai.us/posts?tags={tag_query}&limit=200"
    scan = COUNT * 3 if IMAGES_ONLY else COUNT

    print(f"tags   : {tag_query}")
    print(f"output : {out_dir}")
    print(f"count  : {COUNT}")
    print()

    cmd = [sys.executable, "-m", "gallery_dl",
           "-d", str(out_dir),
           "-o", 'directory=""',
           "--range", f"1-{scan}",
           "--retries", str(RETRIES),
           "--sleep-request", str(SLEEP_REQUEST)]
    if proxy:
        cmd[3:3] = ["--proxy", proxy]
    if IMAGES_ONLY:
        cmd += ["--filter", "extension.lower() not in ('mp4', 'webm', 'm4v', 'mkv')"]
    cmd.append(url)

    try:
        for n in range(1, PASSES + 1):
            if n > 1:
                have = count_images(out_dir)
                if have >= COUNT:
                    break
                print(f"[pass {n}] have {have}/{COUNT}, retrying...")
            subprocess.run(cmd, check=False)
    except KeyboardInterrupt:
        print("\n[abort]")

    files = [p for p in out_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS] \
        if out_dir.exists() else []
    total_mb = sum(f.stat().st_size for f in files) / 1024 / 1024
    print()
    print(f"done: {len(files)} files, {total_mb:.1f} MB -> {out_dir}")


if __name__ == "__main__":
    main()
