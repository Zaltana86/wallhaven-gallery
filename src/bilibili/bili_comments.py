#!/usr/bin/env python3
"""B 站视频评论爬虫。

依赖：pip install requests
用法：python bili_comments.py
配置：改文件里的 Config 类即可，其余代码不用动。
日志：控制台实时显示进度，同时写入 bili_comments.log（含 DEBUG 细节）。

──────────────────── 接口现状 ────────────────────
B 站的评论接口有三代，选错直接影响能不能翻页：

  1. /x/v2/reply          老接口。匿名只返回置顶的 3 条，pn=2 直接空，
                          ps 超过 20 报 -400。网上多数教程还在用它，别用。
  2. /x/v2/reply/wbi/main 需要 wbi 签名（时间戳 + mixin key 混淆），
                          裸调返回 -403 访问权限不足。破解它能拿全量，
                          但 mixin key 每天变，维护成本高。
  3. /x/v2/reply/main     本脚本用的这个。匿名可用，靠 cursor.next 翻页，
                          每次返回 20 条，是当前唯一稳定的入口。

──────────────────── 反爬机制 ────────────────────
"看着裸"是因为请求量还没到阈值，不是因为 B 站没有反爬。它会这样拦：

  * -412  请求被拦截      IP 频率过高，连续快速请求几十次后出现
  * -352  风控校验失败    缺少 buvid3/buvid4 设备指纹 cookie
  * -509  请求过于频繁    时间窗口内的硬限流
  * -403  访问权限不足    该接口需要 wbi 签名
  * wbi   签名校验        目前只对 playurl 等接口强制，评论接口不强制

本脚本做了三层伪装：

  1. 完整浏览器头部   User-Agent + Referer（缺 Referer 会被直接拒）
  2. 间隔随机化       固定 sleep 的规律间隔更容易被识别，这里加 ±40% 抖动
  3. 风控降速重试     命中风控码时自动放慢并重试，连续失败才退出

注意：脚本刻意不带 buvid3/buvid4 设备指纹 cookie。实测带上反而会被降级成
只返回 3 条置顶评论，而完全无 cookie 的请求能正常翻页（详见 make_session）。

──────────────────── 输出格式 ────────────────────
CSV（utf-8-sig，Excel 直接打开不乱码），字段：

  rpid          评论 id，去重就靠它
  page          第几页抓到的
  is_sub        0 = 主评论，1 = 楼中楼
  user          用户名
  mid           用户 id
  time          发表时间
  like          点赞数
  reply_count   楼中楼总数
  content       评论正文（换行已替换成空格）
"""
import csv
import logging
import random
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import requests

# 让控制台按 UTF-8 输出，否则 Windows 默认的 GBK 代码页会把中文打成乱码
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

log = logging.getLogger("bili")


# ============================================================
#                         配 置 区
# ============================================================


@dataclass
class Config:
    """全部可调参数。改这个类就够了，下面的代码不用动。

    每个字段的用法见行尾注释；约束条件在 __post_init__ 里校验，
    填错了会直接报错，不会跑到一半才出问题。
    """

    # ---------- 目标 ----------
    # BV 号、av 号（纯数字 aid）、完整链接，三种写法都能识别
    #   "BV1GJ411x7h7"
    #   "12345678"
    #   "https://www.bilibili.com/video/BV1GJ411x7h7"
    video: str = "BV1GJ411x7h7"

    # ---------- 抓取范围 ----------
    # 主评论最多抓多少条（不含楼中楼）。每页 20 条，脚本自动换算页数。
    # 达到这个数就精确停止，不会多抓一页。
    max_main_comments: int = 20

    # 排序：3 = 按热度（热门在前）  2 = 按时间（最新在前）
    mode: int = 3

    # 是否连楼中楼一起抓。关掉能省一半以上请求量，速度快几倍。
    include_sub: bool = False

    # 每条主评论下最多翻几页楼中楼（每页 20 条）。
    # 热门视频的楼中楼能有几百条，这里限制一下避免请求爆炸。
    max_sub_pages: int = 3

    # ---------- 节奏与容错 ----------
    # 请求间隔基准秒数，实际会在 0.6~1.4 倍之间随机浮动。
    # 低于 0.8 秒很容易触发 -412，不要为了快而调狠。
    sleep: float = 1.2

    # 命中风控时的降速倍数，每次重试把间隔乘上这个数
    slowdown_factor: float = 1.8

    # 单次请求最多重试几次，超过就放弃
    max_retries: int = 3

    # ---------- 身份与输出 ----------
    # 可选 cookie。留空 = 匿名（推荐）。
    # 被反复风控时，从浏览器 F12 -> Application -> Cookies -> .bilibili.com
    # 复制 SESSDATA 的值填进来。
    cookie: str = ""

    # 输出文件。相对路径 = 相对于运行时的当前工作目录。
    out_file: str = "comments.csv"

    # ---------- 日志 ----------
    # 日志文件。脚本会把 INFO 以上写进控制台，DEBUG 以上写进这个文件。
    # 留空字符串表示不写文件。
    log_file: str = "bili_comments.log"

    # 控制台日志级别：DEBUG / INFO / WARNING / ERROR。
    # 想看每次请求的细节就调成 DEBUG。
    log_level: str = "INFO"

    def __post_init__(self):
        """参数校验。宁可启动就报错，也别跑到一半发现配置写错。"""
        if self.mode not in (2, 3):
            raise ValueError(f"mode must be 2 (by time) or 3 (by popularity), got {self.mode}")
        if self.sleep < 0.5:
            raise ValueError(f"sleep={self.sleep} is too aggressive, anything below 0.5s will almost certainly hit -412")
        if self.max_main_comments <= 0:
            raise ValueError(f"max_main_comments must be greater than 0, got {self.max_main_comments}")
        if self.max_sub_pages < 0:
            raise ValueError(f"max_sub_pages cannot be negative, got {self.max_sub_pages}")
        if self.log_level.upper() not in ("DEBUG", "INFO", "WARNING", "ERROR"):
            raise ValueError(f"invalid log_level: {self.log_level}")


# 全局配置实例。想临时改配置可以在运行时替换：
#   main(replace(CONFIG, max_main_comments=50))
CONFIG = Config()


# ============================================================
#                      常 量 与 接 口
# ============================================================

# 请求头。User-Agent 伪装成桌面 Chrome；Referer 告诉 B 站请求来自站内，
# 缺少 Referer 时接口会直接拒绝或返回空数据。
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Referer": "https://www.bilibili.com/",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

VIEW_API = "https://api.bilibili.com/x/web-interface/view"   # bvid -> aid + 标题
MAIN_API = "https://api.bilibili.com/x/v2/reply/main"        # 主评论（cursor 翻页）
SUB_API = "https://api.bilibili.com/x/v2/reply/reply"        # 楼中楼

# 需要降速重试的错误码 -> 人话说明。
# 不在这里的 code 一律视为不可恢复，直接退出。
RISK_CODES = {
    -412: "request blocked (IP rate too high)",
    -352: "risk-control check failed (missing device fingerprint)",
    -509: "too many requests",
    -403: "permission denied (this endpoint requires a wbi signature)",
}


# ============================================================
#                        异 常 类
# ============================================================


class RiskControl(Exception):
    """命中风控，可降速后重试。"""


class FatalAPIError(Exception):
    """接口返回了无法重试的错误，直接退出。"""


# ============================================================
#                          日 志
# ============================================================


def setup_logging(cfg: Config) -> None:
    """配置日志：控制台按 cfg.log_level，文件记全量 DEBUG。

    两路分开是为了平时别刷屏、出问题时又能翻到细节：
      * 控制台  只显示你关心的级别，默认 INFO（每页一行进度）
      * 文件    总是记 DEBUG，包括每次请求的 URL、耗时、重试
    文件是追加模式（a），多次运行的历史都留着，方便对比。
    """
    log.setLevel(logging.DEBUG)
    log.handlers.clear()
    log.propagate = False

    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)-7s] %(message)s",
        datefmt="%H:%M:%S",
    )

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(getattr(logging, cfg.log_level.upper()))
    console.setFormatter(fmt)
    log.addHandler(console)

    if cfg.log_file:
        # 文件用 UTF-8，避免中文在日志里变乱码
        file_handler = logging.FileHandler(cfg.log_file, mode="a", encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(fmt)
        log.addHandler(file_handler)


# ============================================================
#                        工 具 函 数
# ============================================================


def make_session(cfg: Config) -> requests.Session:
    """建会话。

    这里刻意不预取 buvid3/buvid4 设备指纹 cookie —— 实测那是负优化：

        会话状态                第一页    翻页
        无任何 cookie           20 条     正常（next 逐页前进）
        带 buvid3 + b_nut        3 条     立刻 is_end=True，之后全空
        只带 buvid3              3 条     同上

    B 站对"有设备指纹但没有登录态"的请求走降级分支，只放置顶和少量热评；
    对完全无状态的调用反而返回完整数据。所以保持干净会话，
    只有你自己填了 cookie（登录态）时才带。
    """
    session = requests.Session()
    session.headers.update(HEADERS)
    if cfg.cookie:
        session.headers["Cookie"] = cfg.cookie
        log.debug("cookie login state enabled")
    return session


def parse_target(video: str) -> dict:
    """把用户填的 video 解析成接口需要的参数。

    返回 {"bvid": "BV..."} 或 {"aid": 12345678}。
    """
    match = re.search(r"(BV[0-9A-Za-z]{10})", video)
    if match:
        return {"bvid": match.group(1)}
    if video.isdigit():
        return {"aid": int(video)}
    raise SystemExit(f"unrecognized video identifier: {video}")


def call_api(session: requests.Session, url: str, params: dict) -> dict:
    """发一次请求并解析 code，把不同错误码翻译成具体动作。

    - 命中风控码（-412/-352/-509/-403） -> 抛 RiskControl，让上层降速重试
    - 其他非 0 码                        -> 抛 FatalAPIError，直接退出
    - code == 0                          -> 返回 data 字段

    每次请求的耗时都会写进 DEBUG 日志，可以用来判断是不是被限速了。
    """
    started = time.perf_counter()
    try:
        resp = session.get(url, params=params, timeout=15)
    except requests.RequestException as exc:
        log.debug("request failed %s %s -> %s", url.rsplit("/", 1)[-1], params,
                  type(exc).__name__)
        raise RiskControl(f"network error: {type(exc).__name__}") from exc

    elapsed = (time.perf_counter() - started) * 1000
    payload = resp.json()
    code = payload.get("code")

    log.debug("GET %s %s -> code=%s %.0fms",
              url.rsplit("/", 1)[-1], params, code, elapsed)

    if code == 0:
        return payload["data"]

    if code in RISK_CODES:
        raise RiskControl(f"{RISK_CODES[code]} (code={code})")
    raise FatalAPIError(f"API error code={code} msg={payload.get('message')}")


def sleep_random(base: float) -> None:
    """随机化间隔。

    固定节奏的请求是最容易被风控识别的特征之一 —— 人不会精确每 1.2 秒
    点一次刷新。这里在基准值上做 ±40% 抖动。
    """
    delay = base * random.uniform(0.6, 1.4)
    log.debug("sleeping %.2fs", delay)
    time.sleep(delay)


# ============================================================
#                        抓 取 函 数
# ============================================================


def fetch_main(session: requests.Session, oid: int, cursor: int, cfg: Config) -> dict:
    """取一页主评论。

    cursor=0 表示第一页，之后用上一页返回的 cursor.next。
    每页固定 20 条（ps 传别的值会 -400，B 站已锁死）。
    命中风控时按 slowdown_factor 逐次放慢重试。
    """
    params = {"type": 1, "oid": oid, "mode": cfg.mode,
              "next": cursor, "ps": 20, "plat": 1}

    for attempt in range(1, cfg.max_retries + 1):
        try:
            return call_api(session, MAIN_API, params)
        except RiskControl as exc:
            if attempt == cfg.max_retries:
                raise
            wait = cfg.sleep * (cfg.slowdown_factor ** attempt)
            log.warning("rate limited: %s, retrying in %.1fs (%d/%d)", exc, wait, attempt, cfg.max_retries)
            time.sleep(wait)

    raise RiskControl("retries exhausted")


def fetch_sub(session: requests.Session, oid: int, root: int, cfg: Config) -> list:
    """取某条主评论下的楼中楼，最多 cfg.max_sub_pages 页。

    楼中楼抓失败不致命（比如某条评论被删除），打日志跳过就好，
    不能因为一条评论影响整体。
    """
    replies, page = [], 1
    while page <= cfg.max_sub_pages:
        params = {"type": 1, "oid": oid, "root": root, "pn": page, "ps": 20}
        try:
            data = call_api(session, SUB_API, params)
        except RiskControl as exc:
            log.warning("failed to fetch replies rpid=%s: %s, skipped", root, exc)
            break

        batch = data.get("replies") or []
        replies.extend(batch)
        if not batch:
            break
        page += 1
        sleep_random(cfg.sleep)

    return replies


def to_row(reply: dict, page: int, is_sub: int = 0) -> dict:
    """把接口返回的一条评论摊平成 CSV 的一行。"""
    member = reply.get("member") or {}
    content = reply.get("content") or {}
    return {
        "rpid": reply.get("rpid"),
        "page": page,
        "is_sub": is_sub,
        "user": member.get("uname", ""),
        "mid": member.get("mid", ""),
        "time": datetime.fromtimestamp(reply.get("ctime", 0)).strftime("%Y-%m-%d %H:%M:%S"),
        "like": reply.get("like", 0),
        "reply_count": reply.get("rcount", 0),
        # 正文里的换行会破坏 CSV 可读性，统一压成空格
        "content": (content.get("message") or "").replace("\n", " "),
    }


# ============================================================
#                          主 流 程
# ============================================================


def main(cfg: Config = CONFIG) -> None:
    """按 cfg 配置抓取评论并写 CSV。"""
    setup_logging(cfg)

    log.info("=" * 62)
    log.info("scraping started")
    log.info("  video  : %s", cfg.video)
    log.info("  target : main comments %d, sort %s, replies %s (max %d pages each)",
             cfg.max_main_comments,
             "popularity" if cfg.mode == 3 else "time",
             "on" if cfg.include_sub else "off",
             cfg.max_sub_pages)
    log.info("  pacing : interval %.1fs, risk-control slowdown x%.1f, retries %d",
             cfg.sleep, cfg.slowdown_factor, cfg.max_retries)

    session = make_session(cfg)
    target = parse_target(cfg.video)

    started = time.perf_counter()
    meta = call_api(session, VIEW_API, target)
    oid = meta["aid"]

    log.info("  title  : %s", meta["title"])
    log.info("  aid    : %s   total comments: %s", oid, meta["stat"]["reply"])
    log.info("-" * 62)

    rows, seen = [], set()
    main_count = 0      # 已抓到的主评论条数（不含楼中楼）
    cursor = 0          # 翻页游标，第一页固定传 0
    page = 0            # 页计数，仅用于日志
    stop_reason = "target count reached"

    try:
        while main_count < cfg.max_main_comments:
            page += 1
            data = fetch_main(session, oid, cursor, cfg)
            replies = data.get("replies") or []

            if not replies:
                stop_reason = "API returned an empty page"
                log.info("page %d returned no data, stopping", page)
                break

            new = 0
            subs_this_page = 0
            for reply in replies:
                # 一页 20 条，最后可能只需要其中一部分，够了就停
                if main_count >= cfg.max_main_comments:
                    break

                rpid = reply.get("rpid")
                if rpid in seen:      # 置顶评论可能在翻页时重复出现
                    continue
                seen.add(rpid)

                rows.append(to_row(reply, page))
                main_count += 1
                new += 1

                # 只有确实有楼中楼才发请求，否则白烧配额
                if cfg.include_sub and reply.get("rcount", 0) > 0:
                    subs = fetch_sub(session, oid, rpid, cfg)
                    for sub in subs:
                        sid = sub.get("rpid")
                        if sid in seen:
                            continue
                        seen.add(sid)
                        rows.append(to_row(sub, page, is_sub=1))
                    subs_this_page += len(subs)

            cursor_info = data.get("cursor") or {}
            log.info("page %3d: main +%2d  total %d/%d  replies +%d  records %d  next cursor=%s",
                     page, new, main_count, cfg.max_main_comments,
                     subs_this_page, len(rows), cursor_info.get("next"))

            # is_end 只代表"当前排序分区结束"，不代表评论到底。
            # 实测第一页就可能带着 is_end=True 但 next 仍然有效，
            # 所以只有 next 也失效时才真正结束。
            if cursor_info.get("is_end") and not cursor_info.get("next"):
                stop_reason = "cursor marked as end"
                log.info("cursor is marked as the end")
                break

            next_cursor = cursor_info.get("next")
            if not next_cursor or next_cursor == cursor:
                stop_reason = "cursor stopped advancing"
                log.info("cursor stopped advancing, stopping")
                break
            cursor = next_cursor

            sleep_random(cfg.sleep)

    except RiskControl as exc:
        stop_reason = f"interrupted by rate limiting: {exc}"
        log.error("rate limiting did not recover: %s", exc)
        log.error("  -> raise sleep, or put the browser SESSDATA into Config.cookie")
    except FatalAPIError as exc:
        stop_reason = f"API error: {exc}"
        log.error("%s", exc)
    except KeyboardInterrupt:
        stop_reason = "interrupted manually"
        log.warning("stopped by user")

    if not rows:
        log.error("nothing scraped, exiting")
        raise SystemExit("nothing scraped")

    # utf-8-sig 会写 BOM，Excel 打开中文才不会乱码
    with open(cfg.out_file, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    subs_total = sum(r["is_sub"] for r in rows)
    elapsed = time.perf_counter() - started

    log.info("-" * 62)
    log.info("done (%s)", stop_reason)
    log.info("  main comments %d + replies %d = %d records", main_count, subs_total, len(rows))
    log.info("  total likes %d", sum(r["like"] for r in rows))
    log.info("  elapsed %.1fs (avg %.2f records/s)", elapsed, len(rows) / elapsed if elapsed else 0)
    log.info("  CSV    : %s", Path(cfg.out_file).resolve())
    if cfg.log_file:
        log.info("  log    : %s", Path(cfg.log_file).resolve())
    log.info("=" * 62)


if __name__ == "__main__":
    main()
