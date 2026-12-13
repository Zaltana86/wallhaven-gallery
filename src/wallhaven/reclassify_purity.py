#!/usr/bin/env python3
"""给已经下载好的图补上「分级」这一层目录（把老图按 purity 重新分桶）。

背景
----
Wallhaven 的分级（sfw / sketchy / nsfw）是**站点上的元数据**，文件本身里没有，
所以只能回头问站点。两条通道：

  1. API   https://wallhaven.cc/api/v1/w/<id>   + apikey
     -> JSON 里的 purity。sfw / sketchy 都能拿到；NSFW 会返回 401（已知限制）。
  2. 网页   https://wallhaven.cc/search?q=id:<id>
     -> 结果卡的 class 带 thumb-sfw / thumb-sketchy / thumb-nsfw。
     登录态（auth.json）下 NSFW 也能判出来。API 401 时自动走这条。

查过的结果写进 purity_cache.json，重跑不再请求站点。

用法
----
    python reclassify_purity.py                 # 只看计划，不动文件
    python reclassify_purity.py --apply         # 真的移动文件
    python reclassify_purity.py --limit 20 --apply   # 先拿 20 张试水

移动规则（和 wallpaper.py 的 split_by_purity="image" 一致）：
    <查询目录>/ratio_16_9/4K/x.jpg  ->  <查询目录>/全年龄/ratio_16_9/4K/x.jpg
「查询目录」= 往上跳过 ratio_* / 分辨率档 / 已有的分级目录之后那一层。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wallpaper as W          # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ID_RE = re.compile(r"^wh_([a-z0-9]+)_\d{3,5}x\d{3,5}\.[a-z0-9]+$", re.I)
CACHE_FILE = W.BASE_DIR / "purity_cache.json"
API_URL = "https://wallhaven.cc/api/v1/w/{}"
SEARCH_URL = "https://wallhaven.cc/search?q=id:{}"
RES_ORDER = set(getattr(W, "RES_ORDER", ())) or {
    "sub_1080p", "1080p", "1440p", "4K", "4K_plus", "unknown"}


def purity_names() -> dict:
    return dict(W.CONFIG.purity_dir_names or {})


def is_middle_layer(name: str) -> bool:
    """ratio_* / 分辨率档 / 分级目录 —— 这些是机器生成的中间层。"""
    return (name.startswith("ratio_") or name in RES_ORDER
            or name in set(purity_names().values()))


def collection_of(path: Path, root: Path) -> Path:
    cur = path.parent
    while cur != root and root in cur.parents:
        if is_middle_layer(cur.name):
            cur = cur.parent
            continue
        return cur
    return root


def load_cache() -> dict:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return {}


def save_cache(cache: dict) -> None:
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True),
                          encoding="utf-8")


def load_cookies(session) -> int:
    p = W.BASE_DIR / "auth.json"
    if not p.exists():
        return 0
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return 0
    n = 0
    for c in data.get("cookies", []):
        if isinstance(c, dict) and c.get("name"):
            session.cookies.set(c["name"], c.get("value", ""))
            n += 1
    return n


def purity_via_api(session, wid: str, api_key: str):
    """返回 (分级 或 None, HTTP 状态码)。

    实测：有效 key 下 sfw / sketchy 都是 200 + purity 字段；NSFW 一律 401。
    所以「401」在确认 key 有效的前提下，本身就是「这张是 NSFW」的证据。
    """
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    r = None
    for attempt in range(4):
        try:
            r = session.get(API_URL.format(wid), headers=headers, timeout=15)
        except Exception as exc:                              # noqa: BLE001
            print(f"    API error {type(exc).__name__}: {exc}")
            return None, 0
        if r.status_code != 429:
            break
        # 被限流（每分钟约 45 次）：退避后重试，别把 429 当成「判不出来」
        time.sleep(2.0 + attempt * 2.0)
    if r is None:
        return None, 0
    if r.status_code == 200:
        try:
            return (r.json().get("data", {}).get("purity") or "").lower() or None, 200
        except ValueError:
            return None, 200
    return None, r.status_code


def purity_via_web(session, wid: str):
    try:
        html = session.get(SEARCH_URL.format(wid), timeout=25).text
    except Exception as exc:                                  # noqa: BLE001
        print(f"    web page error {type(exc).__name__}: {exc}")
        return None
    m = re.search(r'<figure[^>]*data-wallpaper-id="' + re.escape(wid) + r'"[^>]*>', html)
    tag = m.group(0) if m else ""
    if not tag:
        m2 = re.search(r'<figure[^>]*thumb-' + re.escape(wid) + r'[^>]*>', html)
        tag = m2.group(0) if m2 else ""
    hit = re.search(r"thumb-(sfw|sketchy|nsfw)\b", tag)
    return hit.group(1) if hit else None


_stats_lock = threading.Lock()
_api_ok = {"ok": 0, "http401": 0, "other": 0}


def resolve(session, wid: str, api_key: str, api_only: bool = False) -> str:
    pur, status = purity_via_api(session, wid, api_key)
    with _stats_lock:
        if status == 200:
            _api_ok["ok"] += 1
        elif status == 401:
            _api_ok["http401"] += 1
        else:
            _api_ok["other"] += 1
    if pur:
        return pur
    if status == 401:
        # 只要这次运行里 API 有过成功的 200，就说明 key 是有效的，
        # 那么 401 只能是「这张是 NSFW」（站点对 NSFW 一律拒给 API）
        if _api_ok["ok"] > 0:
            return "nsfw"
        return "unknown"
    if api_only:
        return "unknown"
    return purity_via_web(session, wid) or "unknown"


class Pacer:
    """全局限速：所有线程共用一个节奏，避免并发把站点打急（默认 ~1 个请求/秒）。"""

    def __init__(self, interval: float):
        self.interval = max(interval, 0.0)
        self.lock = threading.Lock()
        self.next_at = time.time()

    def wait(self) -> None:
        if self.interval <= 0:
            return
        with self.lock:
            now = time.time()
            when = max(now, self.next_at)
            self.next_at = when + self.interval
        delay = when - now
        if delay > 0:
            time.sleep(delay)


_local = threading.local()


def _thread_session(api_key: str):
    s = getattr(_local, "session", None)
    if s is None:
        s = W.make_session(W.resolve_proxy(W.CONFIG.proxy), api_key)
        load_cookies(s)
        _local.session = s
    return s


def resolve_many(todo_ids, api_key: str, workers: int, interval: float,
                 api_only: bool = False) -> dict:
    """并发查分级。返回 {id: purity}。"""
    pacer = Pacer(interval)
    results = {}

    def work(wid):
        pacer.wait()
        s = _thread_session(api_key)
        return wid, resolve(s, wid, api_key, api_only)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [pool.submit(work, wid) for wid in todo_ids]
        for i, fut in enumerate(futures, 1):
            try:
                wid, pur = fut.result()
            except Exception as exc:                       # noqa: BLE001
                continue
            results[wid] = pur
            if i % 25 == 0 or i == len(futures):
                print(f"  progress {i}/{len(futures)}", flush=True)
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=None, help="gallery root directory, defaults to Config.out_root")
    ap.add_argument("--apply", action="store_true", help="actually move files (without it the plan is only printed)")
    ap.add_argument("--limit", type=int, default=0, help="max images to process (for a trial run)")
    ap.add_argument("--sleep", type=float, default=1.0, help="global request interval in seconds (default 1s)")
    ap.add_argument("--workers", type=int, default=6, help="number of worker threads (default 6)")
    ap.add_argument("--refresh-unknown", action="store_true",
                    help="re-query ids cached as unknown (a 429 on the last run may have mislabelled them)")
    ap.add_argument("--api-only", action="store_true",
                    help="query the API only; a 401 means NSFW, no web fallback (much faster)")
    ap.add_argument("--no-cache", action="store_true", help="neither read nor write purity_cache.json")
    args = ap.parse_args()

    root = Path(args.root).expanduser().resolve() if args.root else W.CONFIG.out_root
    if not root.is_dir():
        raise SystemExit(f"no such directory: {root}")

    names = purity_names()
    files = [p for p in root.rglob("*")
             if p.is_file() and p.suffix.lower() in
             {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
             and not any(part.startswith((".", "_")) for part in p.relative_to(root).parts)]
    todo = []
    skipped_noid = 0
    for f in files:
        m = ID_RE.match(f.name)
        if not m:
            skipped_noid += 1
            continue
        todo.append((f, m.group(1).lower()))

    print(f"root      : {root}")
    print(f"images    : {len(files)}, of which {len(todo)} have a determinable purity"
          f" ({skipped_noid} skipped, no Wallhaven ID in the file name)")
    if args.limit:
        todo = todo[: args.limit]
        print(f"processing only the first {len(todo)} this run")

    cache = {} if args.no_cache else load_cache()
    api_key = W.load_api_key()
    session = W.make_session(W.resolve_proxy(W.CONFIG.proxy), api_key)
    cookies = load_cookies(session) or W.load_auth_cookies(session)
    print(f"login     : {'injected %d cookies' % cookies if cookies else 'no auth.json (NSFW may be undetermined)'}")
    print(f"mode      : {'moving files' if args.apply else 'plan only (add --apply to move)'}\n")

    if args.refresh_unknown:
        refreshed = [k for k, v in cache.items() if v == "unknown"]
        for k in refreshed:
            cache.pop(k, None)
        if refreshed:
            print(f"re-query  : {len(refreshed)} ids still undetermined after the last run")

    missing = sorted({wid for _, wid in todo if wid not in cache})
    print(f"cached    : {len(todo) - sum(1 for _, w in todo if w in missing)} images; "
          f"to query: {len(missing)} ids")
    if missing:
        print(f"querying  : workers {args.workers}, global rate {args.sleep}s/request", flush=True)
        t0 = time.time()
        cache.update(resolve_many(missing, api_key, args.workers, args.sleep,
                                  args.api_only))
        if not args.no_cache:
            save_cache(cache)
        print(f"        elapsed {time.time() - t0:.1f}s\n")

    stats = {}
    plan = []
    purity_set = set(names.values())

    for i, (path, wid) in enumerate(todo, 1):
        pur = cache.get(wid) or "unknown"
        label = names.get(pur) or names.get(pur.upper()) or pur
        collection = collection_of(path, root)
        rel = path.relative_to(collection)

        # 目标路径 = 分类 / 分级 / 去掉所有分级层的相对路径。
        # 这样同时修掉历史遗留的嵌套：`全年龄/未知/ratio…`、`擦边/擦边/…` 都会被压平。
        body = [p for p in rel.parts if p not in purity_set] or [rel.name]
        dest = collection / label / Path(*body)
        stats[label] = stats.get(label, 0) + 1

        if dest == path:
            plan.append((path, path, pur))
            print(f"[{i:4d}/{len(todo)}] {pur:8} {label:12} {rel.as_posix()}  (already in place)")
            continue

        note = ""
        if any(p in purity_set for p in rel.parts):
            note = "  (flattened duplicate purity layers)"
        plan.append((path, dest, pur))
        print(f"[{i:4d}/{len(todo)}] {pur:8} {label:12} {rel.as_posix()}{note}")

    if not args.no_cache:
        save_cache(cache)

    print("\npurity distribution:")
    for label, n in sorted(stats.items(), key=lambda kv: -kv[1]):
        print(f"  {label:<14} {n} images")

    movable = [(src, dst) for src, dst, _ in plan if src != dst]
    print(f"\nto move: {len(movable)}; already in place: {len(plan) - len(movable)}")
    if not args.apply:
        print("(dry run. add --apply to execute)")
        return

    moved = 0
    for src, dst in movable:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            print(f"  skipped (target exists): {dst}")
            continue
        shutil.move(str(src), str(dst))
        moved += 1
    print(f"moved {moved} images. next, rebuild the index: python build_index.py")

    # 搬空的老目录（ratio_* / 分辨率档）清掉，免得索引里留空分类
    removed = 0
    for d in sorted((p for p in root.rglob("*") if p.is_dir()),
                    key=lambda p: len(p.parts), reverse=True):
        if any(part.startswith((".", "_")) for part in d.relative_to(root).parts):
            continue
        try:
            if not any(d.iterdir()):
                d.rmdir()
                removed += 1
        except OSError:
            pass
    if removed:
        print(f"empty directories removed: {removed}")


if __name__ == "__main__":
    main()
