#!/usr/bin/env python3
"""动漫壁纸爬虫。

依赖：pip install requests Pillow
用法：python wallpaper.py
配置：在图库的下载中心和设置里编辑，或直接修改 config.json。

──────────────────── 数据来源 ────────────────────
默认用 Wallhaven（wallhaven.cc），目前公开壁纸站里分辨率最高、筛选最细的一家，
有官方 JSON API，不需要 key，也不用解析 HTML。

  接口  https://wallhaven.cc/api/v1/search
  参数  q          搜索关键词
        categories 100=General 010=Anime 001=People（三位分别是三类开关）
        purity     100=SFW 010=Sketchy 001=NSFW（同上，可组合；只有 SFW 免登录）
        sorting    date_added / relevance / random / views / favorites / toplist
        atleast    >= 此分辨率，如 1920x1080
        ratios     宽高比，如 16x9
        page       页码，从 1 开始

匿名限制：只返回 SFW（purity=100）；每分钟约 45 次请求，脚本按间隔限速。

备用源（Config.source 里切换）：
  "konachan"   konachan.net 的 JSON 接口，动漫为主，需要代理
  "safebooru"  safebooru.org 的 XML 接口，直连可用，仅 SFW

──────────────────── 输出 ────────────────────
每张图按分辨率命名：<来源>_<id>_<宽>x<高>.jpg，便于按分辨率挑。
同时生成 index.csv（文件名/分辨率/体积）和 wall.html 预览墙。
"""
import csv
import ctypes
import json
import logging
import os
import random
import re
import socket
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

log = logging.getLogger("wallpaper")

# 脚本所在目录。apikey.txt、auth.json、.downloaded.txt、.screen.txt 都放这里，
# 跟着脚本走，整个目录搬走也不用改路径。
BASE_DIR = Path(__file__).resolve().parent

# common/ 和本文件同目录，但被别处 import 时 sys.path[0] 不一定是这里，先手动兜一下
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from tag_browser import category_queries  # noqa: E402
from common.jsonc import strip_json_comments as _strip_json_comments  # noqa: E402

# Wallhaven 的 ratios 参数只认这些预设写法。不在表里的比例不会报错，
# 而是被静默忽略、返回全量结果——所以要么用表里的值，要么留空。
RATIO_PRESETS = (
    "16x9", "16x10", "21x9", "32x9", "9x16", "10x16", "3x4", "2x3",
    "4x3", "5x4", "3x2", "2x1", "1x1",
)

# 非预设比例的本地分桶粒度。实测 ratio_other 里的比例集中在
# 0.70 / 0.80 / 1.40 / 0.90 / 0.60 / 1.20 这几个值上，取 0.05 一档
# 既能分开它们，又不至于碎成几百个目录。
# 想更粗就调成 0.1，想全塞一个桶就调成 1.0。
BUCKET_GRANULARITY = 0.05


# ============================================================
#                         配 置 区
# ============================================================

# Wallhaven 的榜单时间范围（topRange），页面上一共就这几个值。
# 键是能接受的写法（大小写不敏感、可带 "1"/"day" 这类别名），值是真正发出去的参数。
TOP_RANGE_ALIASES = {
    "1d": "1d", "1day": "1d", "day": "1d",
    "3d": "3d", "3day": "3d",
    "1w": "1w", "1week": "1w", "week": "1w",
    "1m": "1M", "1month": "1M", "month": "1M",
    "3m": "3M", "3month": "3M", "quarter": "3M",
    "6m": "6M", "6month": "6M", "halfyear": "6M",
    "1y": "1y", "1year": "1y", "year": "1y",
}


def normalize_top_range(value) -> str:
    """把 config 里的 top_range 收成 Wallhaven 认的写法。

    留空（"" 或 null）返回 ""，含义是**不发 topRange 参数**，交给站点默认（最近 1 个月）。
    写错的值直接抛错，不静默忽略 —— 否则会以为榜单变长了其实没有。
    """
    if value is None:
        return ""
    text = str(value).strip().replace(" ", "")
    if not text:
        return ""
    key = text.lower()
    if key in TOP_RANGE_ALIASES:
        return TOP_RANGE_ALIASES[key]
    allowed = " / ".join(dict.fromkeys(TOP_RANGE_ALIASES.values()))
    raise ValueError(
        f"top_range={value!r} 不是有效值，可选：{allowed}"
        "（也接受 day / week / month / year 这类别名；留空 = 不传，用站点默认的最近 1 个月）"
    )


@dataclass
class Config:
    """下载器默认参数。图库和命令行都优先使用配置文件中的值。"""

    # ---------- 图源 ----------
    # "wallhaven"      走官方 API。**必须**有有效 api_key 才能拿 NSFW / 擦边；
    #                  key 失效时会静默降级成匿名（NSFW 返回 0 条 / 401）。
    #                  2026-12 复测：有效 key + 账号开了 NSFW，purity=001 正常返回。
    # "wallhaven-web"  直接解析搜索结果页，用 auth.json 的登录态。
    #                  NSFW 可用，代价是每张图多一次请求
    # "konachan"       需要代理
    # "safebooru"      可直连，仅 SFW
    source: str = "wallhaven"

    # ---------- 搜索条件 ----------
    #
    # query 的语法（Wallhaven 自己的一套，不是模糊匹配）：
    #   "anime"                单个词 = 要求带这个标签
    #   "anime landscape"      多个词 = AND，要同时满足，结果量断崖式下跌
    #   "anime OR scenery"     并集，任意一个命中即可
    #   "anime -monochrome"    减号 = 排除
    #   "!anime"               感叹号 = 精确标签，不展开别名
    #   "@username"            只要某个上传者的作品
    #   "id:12345"             精确搜索一个标签 ID，不能拼接其他词
    #   "type:png"             按文件类型（png / jpg）
    #   "ratio:16x9"           按宽高比，等价于 ratios 配置项
    #   "resolution:3840x2160" 按精确分辨率
    #   "wallpaper"            通用标签，量很大
    #
    # 常用题材词（挑一两个单独用，别堆在一起）：
    #   人物   anime girl / original / portrait / close-up / solo
    #   场景   scenery / landscape / city / sky / night / sunset / rain
    #   风格   digital art / illustration / vector / minimal / dark
    #   元素   樱花 sakura / kimono / school uniform / sword / wings
    #   色调   monochrome / colorful / pastel / neon
    #
    # 留空 "" = 不限关键词，只按 categories 筛，结果量最大（几十万）。
    query: str = "anime girl"

    # 多组关键词。非空时会忽略上面的 query，按顺序一组一组跑，
    # 每组下到各自的子目录。适合一次把多个题材都收一遍。
    #   queries = ["anime girl", "scenery", "city night"]
    # 注意 count 是「每组」的目标张数，不是总数。
    queries: list = field(default_factory=list)

    # 二级分类按内置关键词下载。单独保留旧版精确标签，避免与分类 ID 混淆。
    selected_categories: list = field(default_factory=list)
    selected_tags: list = field(default_factory=list)
    include_keywords: bool = False

    # 附加排除词，会拼在 query 后面。写法和 query 一样，常用来滤掉不想要的内容：
    #   exclude = "-monochrome -text"   排除黑白和带字的
    exclude: str = ""

    # 颜色过滤，十六进制不带 #。留空 = 不限。
    #   "660000" 深红   "000066" 深蓝   "000000" 黑   "ffffff" 白
    #   多个用逗号： "660000,000066"
    colors: str = ""

    # 分类开关（仅 wallhaven）：三位，分别代表 通用 / 动漫 / 人物
    #   "010" 只要动漫    "110" 通用+动漫    "001" 只要人物
    categories: str = "010"

    # 分级：三位，分别代表 SFW / 擦边(sketchy) / NSFW
    #   "100" 只要全年龄        "010" 只要擦边        "110" 全年龄+擦边
    #   "001" 只要 NSFW         "111" 全开
    #
    # 实测结论（2026-12 更正）：
    #   * 两条通道都能拿 NSFW，前提是 **API Key 真的有效**。
    #   * 上一版写过「API 通道拿不到 NSFW、服务端有 bug」——那是错的：
    #     当时 apikey.txt 里存的是一个失效的 key（login 脚本把页面上的
    #     CSRF token / 旧 key 写进去了），于是 NSFW 一律 401。
    #     换成账号页上那个 32 位 base62 key 之后：
    #         purity=001 + apikey -> 200，24 条 NSFW
    #         purity=111 + apikey -> 200，SFW/擦边/NSFW 都在
    #   * 网页通道仍然有用：不用 key、按登录态走，但每张图多一次请求。
    #
    # key 不对时的典型表现：SFW 正常、NSFW 返回 0 条或 401 —— 先跑
    # `wallhaven_login.py --key-only` 重新抓一次，别急着换通道。
    purity: str = "100"

    # API Key **不放在这里**：运行时从同目录的 apikey.txt 现读（见 load_api_key）。
    # key 是会过期的凭据，写进配置类会跟着代码一起被复制/分发出去。
    # 生成方式：跑 wallhaven_login.py（已登录过就 `wallhaven_login.py --key-only`）。

    # 找不到 apikey.txt 时是否静默回退到匿名模式。
    # False 的话，API 通道要求 NSFW 但没有 key 会直接报错退出。
    allow_anonymous_fallback: bool = True

    # 最低分辨率，格式 "1920x1080"。"" = 不限。
    # 注意这是「至少」，会放行所有更大的图。
    atleast: str = "1920x1080"

    # ---------- 宽高比（自己填，程序不猜）----------
    # 填了某个比例后：
    #   * 检索时作为 ratios 参数发给 Wallhaven
    #   * 下载前再按实际像素校一次，比例不符的直接跳过
    #   * 落到独立目录 wallpaper\ratio_<比例>\，不和混抓的图混在一起
    # 留空 "" = 不限比例，目录按关键词命名。
    #
    # Wallhaven 支持的写法（表外写法会被服务端静默忽略，等于没筛）：
    #
    #   横屏   16x9     16x10    21x9     32x9     4x3    5x4    3x2    2x1
    #   竖屏   9x16     10x16    3x4      2x3      1x1
    #
    # 你的屏幕是 2560x1600，即 16:10。选哪个：
    #
    #   "16x10"  等比铺满，不裁不拉伸，画面完整。缺点：全站存量少，
    #            动漫类实测只有十来张，抓不满很正常。
    #   "16x9"   壁纸站最常见，量最大。在 16:10 屏上按「填充」显示会
    #            左右各裁掉约 5%，不拉伸所以不变形，绝大多数构图看不出。
    #   ""       不筛比例，什么都收，量最大但这批里会混竖图和其他比例。
    ratios: str = "16x9"

    # 排序：date_added / relevance / random / views / favorites / toplist
    #   toplist   综合热榜，质量最稳（默认）
    #   favorites 收藏最多
    #   random    每次都不一样，适合囤货
    sorting: str = "toplist"

    # 榜单时间范围（Wallhaven 的 topRange 参数），只对 toplist / favorites / views 生效。
    # 站点自己的默认是 **1 个月**——所以 toplist 往往只有一百多张、六页就翻到底，
    # 不是程序算错页数，而是榜单本身就这么短。
    #   1d / 3d / 1w / 1M / 3M / 6M / 1y
    # 也可以写别名 day / week / month / year，大小写不敏感（1m 等同 1M = 一个月）。
    # **留空 "" 或 null = 不传这个参数**，用站点默认的最近一个月。
    # 默认 "1y"：同一组关键词从 143 张变成 1700+ 张，能真正翻到 empty_limit 那么多页。
    top_range: str = "1y"

    # ---------- 抓取量 ----------
    # 目标张数。脚本一直翻页直到凑够或没有下一页。
    count: int = 400

    # 连续多少页「整页都是已下载的」就换策略，默认 15。
    #   * 固定榜单（toplist / favorites / views）翻到这个页数还全是旧图，
    #     说明这条查询的前几页早就下完了，再翻也不会变 → 自动切到 random 从头再翻。
    #   * random 也连着这么多页空，才算这条查询真没新图了，收工。
    # 库越大越该调大：几百张时前 5 页基本能判完，上千张时前十几页都可能全是旧的。
    # 调小能更快切到 random，代价是多花几页请求做试探。
    empty_limit: int = 15

    # 固定榜单（toplist / favorites / views）**翻到底**或连续 empty_limit 页全是旧图时，
    # 要不要自动切到 random 继续抓。
    #   true  （默认）切过去，同样的关键词往往还能捞出几百张没下过的；
    #   false         不切，打一行提示就停 —— 想自己决定什么时候换排序就关掉它。
    # 注意：榜单页数是服务端算的（查询越窄、atleast/ratios 筛得越狠，页数越少）。
    # 例如 toplist + 窄关键词只有 6 页，翻到底时还没到 empty_limit 就该决定下一步了。
    random_fallback: bool = True

    # ---------- 网络 ----------
    #   "auto" 自动探测   "" 直连   "http://127.0.0.1:7897" 指定
    proxy: str = "auto"

    # 请求间隔基准秒数，实际 0.6~1.4 倍随机浮动。
    # wallhaven 限速约 45 次/分钟，1.0 秒间隔很安全。
    sleep: float = 1.0

    # 单张图下载失败的重试次数
    retries: int = 3

    # ---------- 输出 ----------
    out_root: Path = BASE_DIR / "wallpaper"

    # 下完给本目录补齐缩略图缓存（_thumbs/，总索引直接复用，不重复生成）。
    make_wall: bool = True

    # 按「实际比例」分文件夹。这是默认行为。
    # 每张下载前都用它的真实像素算一次比例，落到对应子目录：
    #     ratio_16_9/   ratio_16_10/   ratio_9_16/   ratio_21_9/ ...
    # 所以即使 ratios 留空、抓回来一堆混杂的图，磁盘上也是按比例分好的，
    # 不会出现「一个目录里塞着横屏竖屏超宽屏」的情况。
    split_by_ratio: bool = True

    # 按短边分辨率分档（1080p / 1440p / 4K / 4K_plus）。
    # 和 split_by_ratio 同时开时，外层是比例、内层是分辨率：
    #     ratio_16_9/4K/xxx.jpg
    # 只想按一种维度分的时候，把另一个关掉。
    split_by_resolution: bool = True

    # 在「搜索条件目录」下面再插一层：按分级（purity）分子目录。
    #   "off"     不分（老行为）
    #   "search"  按这次搜索用的三位码建目录，一次下载 = 一个目录：
    #             100 -> 全年龄    010 -> 擦边    110 -> 全年龄+擦边
    #             001 -> NSFW      111 -> 全年龄+擦边+NSFW ...
    #   "image"   按每张图自己的分级建目录（搜索页/API 都给得到）：
    #             sfw -> 全年龄    sketchy -> 擦边    nsfw -> NSFW
    # 一次 purity=110 的搜索，search 模式只出一个「全年龄+擦边」目录；
    # image 模式会拆成「全年龄」「擦边」两个，信息更细（也用于把老图重新分桶）。
    split_by_purity: str = "off"

    # 分级目录叫什么名字。search 模式的键是三位码，image 模式的键是站点分级名。
    # 想改成英文就整体替换（例如 "sfw": "sfw"）。
    purity_dir_names: dict = field(default_factory=lambda: {
        "100": "全年龄", "010": "擦边", "110": "全年龄+擦边",
        "001": "NSFW", "011": "擦边+NSFW", "101": "全年龄+NSFW",
        "111": "全年龄+擦边+NSFW",
        "sfw": "全年龄", "sketchy": "擦边", "nsfw": "NSFW", "unknown": "未知",
    })

    # ---------- 相近比例合并 ----------
    # 有些比例视觉上差不多，没必要分两个目录。默认把 16x10 并进 16x9：
    #
    #   16:9  = 1.778      16:10 = 1.600      相差 11%
    #
    # 这个差距在两种屏幕上都能靠裁切消化，而且不拉伸：
    #   16:10 屏放 16:9 图  -> 左右各裁 5%
    #   16:9  屏放 16:10 图 -> 上下各裁 5%
    # 所以合并到一个 ratio_16_9 目录里，挑起来更方便。
    #
    # 键 = 被并掉的，值 = 并进哪个。想全部分开就设成 {}。
    #   默认  {"16x10": "16x9"}
    #   全分开 {}
    #   竖屏也并 {"16x10": "16x9", "10x16": "9x16"}
    #
    # 注意：只在「实际比例归属目录」时生效，不影响 ratios 搜索参数。
    ratio_merge: dict = field(default_factory=lambda: {"16x10": "16x9"})

    # ---------- 日志 ----------
    log_file: str = "wallpaper.log"
    log_level: str = "INFO"

    # ---------- 总索引 ----------
    # 每轮抓取结束后自动重建**全库唯一的一份**索引页，固定落在
    #     wallhaven/wallpaper/wall.html
    # 各分类目录下不再生成各自的 wall.html（以前每个分类都有一份，翻起来很乱）。
    make_index: bool = True

    # 索引输出位置。想换地方只改这一行。
    index_out: Path = BASE_DIR / "wallpaper" / "wall.html"

    # 索引只收**本目录**（wallhaven/wallpaper）下的图，不跨到 danbooru 去。
    # 要汇总别的树就改这一行，或者在命令行上给 build_index.py 传目录。
    index_root: Path = BASE_DIR / "wallpaper"

    # ---------- 去重 ----------
    # 按作品 ID 记录下过什么，跨运行、跨目录、跨 query 都生效。
    # 打开后：
    #   * 同一张图无论换什么关键词都不会再下一次
    #   * sorting="random" 可以反复跑，每次都只补新的
    #   * 换目录下载也不会重复
    # 关掉的话只靠"同名文件已存在"跳过，换个目录就会重新下。
    dedup: bool = True

    # 记录文件。默认放在脚本旁边，所有 wallpaper 子目录共用一份。
    # 想给不同题材分开记，就在运行时换成别的路径。
    archive_file: Path = BASE_DIR / ".downloaded.txt"

    def __post_init__(self):
        if self.source not in ("wallhaven", "wallhaven-web", "konachan", "safebooru"):
            raise ValueError(
                f"source 只能是 wallhaven / wallhaven-web / konachan / safebooru，当前 {self.source}"
            )
        if self.count <= 0:
            raise ValueError(f"count 必须大于 0，当前 {self.count}")
        if not isinstance(self.empty_limit, int) or isinstance(self.empty_limit, bool):
            raise ValueError(f"empty_limit 必须是整数（连续几页全下过就换策略），当前 {self.empty_limit!r}")
        if self.empty_limit < 1:
            raise ValueError(f"empty_limit 至少是 1，当前 {self.empty_limit}")
        self.top_range = normalize_top_range(self.top_range)
        if self.sleep < 0.3:
            raise ValueError(f"sleep={self.sleep} 太激进，wallhaven 限速约 45 次/分钟")
        for name, value in (("categories", self.categories), ("purity", self.purity)):
            if not re.fullmatch(r"[01]{3}", value):
                raise ValueError(f"{name} 必须是三位 0/1 字符，当前 {value!r}")
        if self.atleast and not re.fullmatch(r"\d+x\d+", self.atleast):
            raise ValueError(f"atleast 格式应为 宽x高，例如 1920x1080，当前 {self.atleast!r}")
        if self.log_level.upper() not in ("DEBUG", "INFO", "WARNING", "ERROR"):
            raise ValueError(f"log_level 取值无效: {self.log_level}")

        if not isinstance(self.queries, (list, tuple)):
            raise ValueError(f"queries 必须是列表，当前是 {type(self.queries).__name__}")
        category_queries(self.selected_categories)
        validate_tags(self.selected_tags)
        if self.colors and not re.fullmatch(r"[0-9a-fA-F]{6}(,[0-9a-fA-F]{6})*", self.colors):
            raise ValueError(f"colors 必须是 6 位十六进制，多个用逗号分隔，当前 {self.colors!r}")

        # ratio_merge 的键和值都必须是 Wallhaven 认识的预设，
        # 而且值不能再是个键——否则会出现 A->B->C 的链式合并，结果取决于遍历顺序。
        if not isinstance(self.ratio_merge, dict):
            raise ValueError(f"ratio_merge 必须是字典，当前是 {type(self.ratio_merge).__name__}")
        for src, dst in self.ratio_merge.items():
            if src not in RATIO_PRESETS:
                raise ValueError(f"ratio_merge 的键 {src!r} 不是有效比例，可选：{', '.join(RATIO_PRESETS)}")
            if dst not in RATIO_PRESETS:
                raise ValueError(f"ratio_merge 的值 {dst!r} 不是有效比例，可选：{', '.join(RATIO_PRESETS)}")
            if dst in self.ratio_merge:
                raise ValueError(
                    f"ratio_merge 出现链式合并：{src}->{dst}，而 {dst} 又是另一个键。"
                    "请直接并到最终目标，例如 {\"" + src + "\": \"" + self.ratio_merge[dst] + "\"}"
                )

        # 分级子目录的三种模式，写错了直接拦下（拼错会静默退化成不分层）
        if self.split_by_purity not in ("off", "search", "image"):
            raise ValueError(
                f"split_by_purity 只能是 'off' / 'search' / 'image'，"
                f"当前 {self.split_by_purity!r}"
            )
        if not isinstance(self.purity_dir_names, dict):
            raise ValueError("purity_dir_names 必须是字典")

        # ratios 只接受 Wallhaven 认识的那几种写法。填表外的值服务端会静默忽略，
        # 等于没筛，结果混进各种比例——与其跑完才发现，不如启动就拦下。
        if self.ratios:
            if not re.fullmatch(r"\d{1,3}x\d{1,3}", self.ratios):
                raise ValueError(
                    f"ratios 格式应为 宽x高，例如 16x9，当前 {self.ratios!r}"
                )
            if self.ratios not in RATIO_PRESETS:
                raise ValueError(
                    f"ratios={self.ratios!r} 不在 Wallhaven 支持的列表里，"
                    f"会被服务端静默忽略。可用的值：{', '.join(RATIO_PRESETS)}"
                )

        # 曾经这里有一道「source='wallhaven' + NSFW 直接报错」的拦截，
        # 依据是「API 通道拿不到 NSFW」——那个结论是错的（见上面 purity 的注释，
        # 真实原因是 apikey.txt 里存了失效的 key）。现在两条通道都放行。


def validate_tags(tags):
    seen = set()
    if not isinstance(tags, list):
        raise ValueError("标签列表格式错误")
    for tag in tags:
        if (not isinstance(tag, dict) or set(tag) != {"id", "name"}
                or type(tag["id"]) is not int or not 0 < tag["id"] <= 2**53 - 1
                or tag["id"] in seen or not isinstance(tag["name"], str)
                or not tag["name"].strip() or len(tag["name"]) > 512):
            raise ValueError("标签无效或重复，请重新选择")
        seen.add(tag["id"])


CONFIG = Config()


def strip_json_comments(text: str) -> str:
    """去掉 # / // / /* */ 注释（实现在 common/jsonc.py，这里只是转出给老调用方）。

    标准 JSON 不允许注释，但给小白看的配置里不写注释根本没法用，所以读之前先剥一层。
    保留这个名字是因为 wallhaven_login.py 还在 `from wallpaper import strip_json_comments`。
    """
    return _strip_json_comments(text)


def config_paths(cfg_path: Path = None) -> list:
    """优先使用源码项目根目录或发行包根目录，兼容旧的 src/ 和 wallhaven/。

    分发包里同时放两份：
      config.json          生效文件，纯合法 JSON、没有注释（用记事本改就行）
      config.example.json  带 # 注释的参考版（想看懂每个字段就开这份）
    升级覆盖时不用动 config.json，改过的配置不会丢。

    .jsonc 后缀也认（VS Code / JetBrains 把它当 JSONC，写注释不标红），
    排在 .json 后面：两份都在时以 config.json 为准。
    """
    if cfg_path:
        return [Path(cfg_path)]
    roots = [BASE_DIR.parent, BASE_DIR]
    if BASE_DIR.parent.name == "src" and (BASE_DIR.parent.parent / "pyproject.toml").is_file():
        roots.insert(0, BASE_DIR.parent.parent)
    return [root / name for name in ("config.json", "config.jsonc") for root in roots]


def load_user_config(cfg: "Config" = CONFIG, path: Path = None) -> bool:
    """把 config.json 里的键覆盖到 cfg 上，返回是否读到文件。

    分发出去以后用户改这个 JSON 就行，不用动 .py。没有 config.json 时
    完全不改变任何默认行为。路径值支持相对写法（相对 config.json 所在目录）。
    文件里可以写 // 和 /* */ 注释（见 strip_json_comments）。

    只覆盖 JSON 里出现的键；`out_root` 改了而没写 `index_root` / `index_out`
    时，后两个自动跟着 out_root 走（否则索引会写回旧的默认目录）。
    """
    if path:
        path = Path(path)
    else:
        path = next((p for p in config_paths() if p.exists()), config_paths()[0])
    if not path.exists():
        return False
    try:
        # utf-8-sig：Windows 记事本/PowerShell 存的 JSON 常带 BOM，带 BOM 会解析失败
        raw = path.read_text(encoding="utf-8-sig")
        data = json.loads(strip_json_comments(raw))
    except (OSError, ValueError) as exc:
        log.warning("config.json 读取失败，按默认配置继续：%s", exc)
        log.warning("  常见原因：少了逗号 / 多了逗号 / 引号没配对文件：%s", path)
        return False
    if not isinstance(data, dict):
        log.warning("config.json 顶层必须是对象，按默认配置继续")
        return False

    path_fields = {"out_root", "index_out", "index_root", "archive_file"}
    # 这几个键是给 wallhaven_login.py 读的，wallpaper.py 不认但也不该报警
    login_only = {"username", "password", "email"}
    for key, raw in data.items():
        if not hasattr(cfg, key):
            if key in login_only:
                continue
            log.warning("config.json 里没有这个配置项，忽略：%s", key)
            continue
        cur = getattr(cfg, key)
        try:
            if key in path_fields:
                p = Path(str(raw)).expanduser()
                val = p if p.is_absolute() else (path.parent / p)
            elif isinstance(cur, bool):
                # JSON 里写了字符串 "false" 时 bool("false") 会是 True —— 手改配置最容易踩这个坑
                if isinstance(raw, str):
                    val = raw.strip().lower() not in ("false", "0", "no", "off", "")
                else:
                    val = bool(raw)
            elif isinstance(cur, list):
                val = list(raw)
            elif isinstance(cur, dict):
                val = dict(raw)
            elif isinstance(cur, int):
                val = int(raw)
            elif isinstance(cur, float):
                val = float(raw)
            elif isinstance(cur, str):
                # JSON 里写 null 当成空字符串：top_range 这类「留空 = 用站点默认」的字段靠它
                val = "" if raw is None else str(raw)
            else:
                val = str(raw)
        except (TypeError, ValueError):
            log.warning("config.json 里 %s 的类型不对，忽略", key)
            continue
        setattr(cfg, key, val)

        # 少数字段要从「人能写的写法」收成「接口认的写法」，config.json 里的值
        # 不走 __post_init__，得在这里单独归一。
        if key == "top_range":
            try:
                cfg.top_range = normalize_top_range(val)
            except ValueError as exc:
                log.warning("config.json 里 %s", exc)
                log.warning("  → 这次不传 topRange，按站点默认（最近 1 个月）跑")
                cfg.top_range = ""

    if "out_root" in data:
        if "index_root" not in data:
            cfg.index_root = cfg.out_root
        if "index_out" not in data:
            cfg.index_out = cfg.out_root / "wall.html"
    return True


load_user_config()


# ============================================================
#                      常 量 与 工 具
# ============================================================

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "application/json, image/*, */*",
}

WALLHAVEN_API = "https://wallhaven.cc/api/v1/search"
KONACHAN_API = "https://konachan.net/post.json"
SAFEBOORU_API = "https://safebooru.org/index.php"

COMMON_PROXY_PORTS = (7897, 7890, 10809, 10808, 1080, 2080)


def setup_logging(cfg: Config) -> None:
    """控制台按 cfg.log_level，文件记全量 DEBUG。"""
    log.setLevel(logging.DEBUG)
    log.handlers.clear()
    log.propagate = False

    fmt = logging.Formatter("%(asctime)s [%(levelname)-7s] %(message)s", datefmt="%H:%M:%S")

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(getattr(logging, cfg.log_level.upper()))
    console.setFormatter(fmt)
    log.addHandler(console)

    if cfg.log_file:
        handler = logging.FileHandler(cfg.log_file, mode="a", encoding="utf-8")
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(fmt)
        log.addHandler(handler)


def resolve_proxy(setting: str) -> str:
    """把配置里的 proxy 解析成实际地址（环境变量 -> 系统代理 -> 常见端口）。"""
    if setting.lower() != "auto":
        return setting

    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY"):
        if os.environ.get(name):
            return os.environ[name]

    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
                if winreg.QueryValueEx(key, "ProxyEnable")[0]:
                    server = winreg.QueryValueEx(key, "ProxyServer")[0]
                    if server:
                        for part in server.split(";"):
                            if part.startswith("http="):
                                server = part[5:]
                                break
                        return server if server.startswith("http") else "http://" + server
        except OSError:
            pass

    for port in COMMON_PROXY_PORTS:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.15):
                return f"http://127.0.0.1:{port}"
        except OSError:
            continue
    return ""


API_KEY_PATTERN = re.compile(r"[0-9a-zA-Z_-]{24,64}")


def save_api_key(key: str) -> None:
    """原子替换已验证的密钥，避免写入中断时丢失旧密钥。"""
    target = BASE_DIR / "apikey.txt"
    tmp = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
    path = Path(tmp.name)
    try:
        with tmp:
            tmp.write(key.encode("ascii"))
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)


def load_api_key() -> str:
    """从同目录的 apikey.txt 读 API Key —— 配置类里不放这个字段。

    key 是会过期的凭据，写进 Config / 代码里容易跟着分发出去；
    浏览器登录和账号管理中的手动保存共用 apikey.txt，每次运行现读。
    文件里可能是纯 key，也可能被人加了注释，取第一段像 key 的内容。
    """
    key_file = BASE_DIR / "apikey.txt"
    if not key_file.exists():
        log.debug("没有 %s（API 通道会按匿名身份跑）", key_file.name)
        return ""
    text = key_file.read_text(encoding="utf-8", errors="ignore").strip()
    match = API_KEY_PATTERN.search(text)
    if match:
        log.debug("从 %s 读取 API Key", key_file.name)
        return match.group(0)
    log.warning("%s 里没找到像 API Key 的内容（应为 32 位字母数字）", key_file.name)
    return ""


def check_api_key(session) -> tuple:
    """用 /api/v1/settings 确认 key 能用、账号是否开了 NSFW。

    返回 (True/False/None, 说明)。None = 没法判断（网络/代理问题）。
    """
    try:
        resp = session.get("https://wallhaven.cc/api/v1/settings", timeout=20)
    except Exception as exc:                              # noqa: BLE001
        return None, f"校验请求失败：{type(exc).__name__}"
    if resp.status_code == 401:
        return False, "HTTP 401，key 无效"
    if resp.status_code != 200:
        return None, f"HTTP {resp.status_code}"
    data = (resp.json() or {}).get("data") or {}
    purity = data.get("purity") or []
    return ("nsfw" in purity), f"purity={','.join(purity) or '?'}"


def make_session(proxy: str, api_key: str = "") -> requests.Session:
    """建会话。带 api_key 时把它挂成 session 级查询参数，用来解锁 NSFW 分级。

    **认证只认查询参数 `?apikey=`**。2026-12 实测（同一把有效 key）：

        Authorization: Bearer <key>    -> 200，data=[]（NSFW 位被忽略，等于匿名）
        ?apikey=<key>                  -> 200，24 条 NSFW
        两个都带                        -> 200，24 条

    上一版按 Bearer 写的，于是 NSFW 永远是 0 条 / 401，被误判成
    「API 通道不支持 NSFW」——真实原因是认证方式不对（外加 apikey.txt 里那把
    失效的 key）。现在用 session.params，fetch_wallhaven 不用改。
    """
    session = requests.Session()
    # resolve_proxy 已处理 auto 的环境代理。直连和指定代理都不再被环境变量覆盖。
    session.trust_env = False
    session.headers.update(HEADERS)
    if api_key:
        session.params["apikey"] = api_key
        log.debug("已附加 apikey 查询参数")
    if proxy:
        session.proxies.update({"http": proxy, "https": proxy})
    return session


def sleep_random(base: float, progress=None) -> None:
    delay = base * random.uniform(0.6, 1.4)
    log.debug("等待 %.2fs", delay)
    if progress is None:
        time.sleep(delay)
    else:
        progress.checkpoint(delay)


# ============================================================
#                        图 源 适 配
# ============================================================


def parse_resolution(text: str):
    """'1920x1080' -> (1920, 1080)，解析失败返回 (0, 0)。"""
    m = re.match(r"(\d+)x(\d+)", str(text))
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def ratio_bucket(width: int, height: int, merge=None) -> str:
    """按实际像素算出比例分桶名，如 ratio_16_9。

    两种情形：

    1. 能归并到 Wallhaven 预设的，用预设名：
           1920x1080 -> ratio_16_9      2560x1600 -> ratio_16_10
           1080x1920 -> ratio_9_16      3440x1440 -> ratio_21_9

       merge 是「相近比例合并表」，默认把 16x10 并进 16x9，
       这样两者躺在一个目录里，挑的时候不用来回切。它们差 11%，
       在任一种屏幕上靠裁切都能铺满且不变形。

    2. 归并不进预设的，按实际比值取整命名，而不是全塞进 ratio_other。
       实测同人图里大量画布是 0.70（A4/1:√2）、0.80（4:5）、1.40（7:5）
       这类比例，Wallhaven 的搜索预设不认，但本地归类完全能分开：
           1080x1543 -> 0.700 -> ratio_0_70
           1080x1350 -> 0.800 -> ratio_0_80

       取整到 0.05 一档，既不会碎成几百个目录，也不会把差异明显的混为一谈。
       想全部平铺进一个桶就把 bucket_granularity 调粗。
    """
    if not width or not height:
        return "ratio_other"

    key = aspect_ratio_key(int(width), int(height))
    if merge:
        key = merge.get(key, key)

    if key in RATIO_PRESETS:
        return f"ratio_{key.replace('x', '_')}"

    # 非预设：按实际比值取整到 bucket_granularity 的整数倍
    target = int(width) / int(height)
    step = BUCKET_GRANULARITY
    rounded = round(target / step) * step
    return f"ratio_{rounded:.2f}".replace(".", "_")


def purity_bucket(purity: str, cfg: "Config" = None) -> str:
    """「分级」这一层该用哪个目录名，返回 "" 表示不分这一层。

    cfg.split_by_purity:
        "off"     不分层
        "search"  用本次搜索的三位码（一次下载一个目录）
        "image"   用这张图自己的分级名（sfw / sketchy / nsfw）
    purity 参数只有 image 模式才用到，来自搜索页的 thumb-<purity> class 或 API 的 purity 字段。
    """
    cfg = cfg or CONFIG
    mode = getattr(cfg, "split_by_purity", "off")
    if mode == "off":
        return ""
    key = str(cfg.purity) if mode == "search" else (str(purity or "unknown").lower())
    names = getattr(cfg, "purity_dir_names", {}) or {}
    return names.get(key) or names.get(key.upper()) or key


def resolution_bucket(width: int, height: int) -> str:
    """按短边把图分档，返回目录名。

    用短边而不是宽，因为竖构图壁纸（2682x4096）的短边才是它的"清晰度级别"，
    按宽度分会把它误判成 2K。

    分档用 90% 容差而不是硬边界：2160p 的图在实际文件里常见 2121、2133、
    2144 这些略小的尺寸（渲染时裁过几个像素）。如果卡死 2160，这些图会
    全部掉进 1440p，档位就失去意义了。所以判 4K 的条件是 >= 2160*0.9。

        <1080             sub_1080p
        1080 ~ 1295       1080p
        1296 ~ 1943       1440p
        1944 ~ 3455       4K          （2160 的 90% 起）
        >= 3456           4K_plus     （3840 的 90% 起）
    """
    short = min(width, height) if width and height else 0
    if short <= 0:
        return "unknown"
    if short < 1080:
        return "sub_1080p"
    if short < 1440 * 0.9:
        return "1080p"
    if short < 2160 * 0.9:
        return "1440p"
    if short < 3840 * 0.9:
        return "4K"
    return "4K_plus"


def aspect_ratio_key(width: int, height: int) -> str:
    """把分辨率化成 Wallhaven 认识的 ratios 写法。

    先算真实比值，再找最近的预设（3% 容差内）。这样：
        2560x1600 (1.600)  -> 16x10  （精确命中）
        3440x1440 (2.389)  -> 21x9   （差 2.4%，归并到超宽屏预设）
        1920x1080 (1.778)  -> 16x9
    容差外的情况才退回约分形式，虽然 Wallhaven 多半不认，至少信息没丢。
    """
    from math import gcd
    if not width or not height:
        return ""

    target = width / height
    best, best_diff = "", 1e9
    for preset in RATIO_PRESETS:
        pw, _, ph = preset.partition("x")
        value = int(pw) / int(ph)
        diff = abs(target - value) / value
        if diff < best_diff:
            best, best_diff = preset, diff

    if best_diff <= 0.03:
        return best

    divisor = gcd(width, height)
    return f"{width // divisor}x{height // divisor}"


def ratio_target(cfg: Config):
    """把 cfg.ratios（如 "16x9"）解析成比例元组 (16, 9)，失败返回 None。"""
    if not cfg.ratios or "x" not in cfg.ratios:
        return None
    w, _, h = cfg.ratios.partition("x")
    try:
        return int(w), int(h)
    except ValueError:
        return None


def ratio_close(width: int, height: int, target, tolerance: float = 0.012) -> bool:
    """判断图片宽高比是否接近目标比例。

    留 1.2% 容差：有些图的真实尺寸是 2558x1599、3839x2399 这种，
    比例算下来和 16:10 差千分之几，卡死会误杀。
    """
    if not target or not width or not height:
        return False
    tw, th = target
    want = tw / th
    got = width / height
    return abs(got - want) / want <= tolerance



def detect_native_resolution() -> str:
    """检测本机主显示器的物理分辨率，返回 "2560x1600" 这种形式。

    关键是先声明 DPI 感知。不声明的话，在 125% 缩放的系统上
    GetSystemMetrics 返回的是缩放后的逻辑值（2560x1600 的屏幕会变成 2048x1280），
    拿它去搜壁纸会一张都不匹配。
    """
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        try:
            # 2 = PER_MONITOR_AWARE_V2，Win8.1+
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        width = ctypes.windll.user32.GetSystemMetrics(0)
        height = ctypes.windll.user32.GetSystemMetrics(1)
        if width and height:
            return f"{width}x{height}"
    except Exception:
        pass
    return ""


def effective_query(cfg: Config) -> str:
    """把 query 和 exclude 拼成最终检索串。

    Wallhaven 的排除是在 q 里写 -tag，所以两者本来就该合成一个字符串，
    分成两个配置项只是为了改起来清楚。
    """
    # Wallhaven 的精确标签查询必须独立，不能追加全局排除词。
    if cfg.source in ("wallhaven", "wallhaven-web") and re.fullmatch(r"id:[0-9]+", cfg.query.strip()):
        return cfg.query.strip()
    parts = []
    if cfg.query.strip():
        parts.append(cfg.query.strip())
    if cfg.exclude.strip():
        parts.append(cfg.exclude.strip())
    return " ".join(parts).strip()


def fetch_wallhaven_web(session, cfg, page, skip=None, progress=None):
    """网页模式：直接解析搜索结果页，绕开 API 对 NSFW 的过滤。

    为什么需要这个：实测同一个账号，
      * 网站上 purity=001 搜索能正常看到 thumb-nsfw 的作品
      * 但 API 用有效 key 请求 purity=001 却返回 total=0
    也就是说 NSFW 权限在网页端已生效，API 端没跟上——重新生成 key 也没用
    （那个重新生成链接只支持 GET，且返回的 key 不变）。

    代价是每张图多一次请求：搜索结果页只给 ID，原图地址要打开作品页才有。
    所以 skip 集合在这里判断最划算——已下过的 ID 直接跳过，省掉整次作品页请求。
    """
    from urllib.parse import urlencode

    skip = skip or set()

    # 搜索页用的就是三位数字码（和 API 一致），不是 sfw/nsfw 这种名字。
    # 这一点很容易搞错：设置页的复选框 value 是名字，但 URL 参数是数字码。
    query = {
        "q": effective_query(cfg),
        "purity": cfg.purity,
        "categories": cfg.categories,
        "sorting": cfg.sorting,
        "page": page,
    }
    if cfg.atleast:
        w, _, h = cfg.atleast.partition("x")
        if w and h:
            query["atleast"] = f"{w}x{h}"
    if cfg.ratios:
        query["ratios"] = cfg.ratios
    if cfg.colors:
        query["colors"] = cfg.colors
    if cfg.top_range and cfg.sorting in ("toplist", "favorites", "views"):
        query["topRange"] = cfg.top_range

    url = "https://wallhaven.cc/search?" + urlencode(query)
    resp = session.get(url, timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"wallhaven web HTTP {resp.status_code}")

    html = resp.text
    ids = list(dict.fromkeys(re.findall(r'data-wallpaper-id="([a-z0-9]+)"', html)))
    # 搜索结果页每个 <figure class="thumb thumb-<id> thumb-sfw|thumb-sketchy|thumb-nsfw ...">
    # 直接带分级，顺手收下：这样「按图分级分层」不用多花一次请求。
    id2purity = {}
    for tag in re.findall(r"<figure[^>]*>", html):
        pid = re.search(r'data-wallpaper-id="([a-z0-9]+)"', tag)
        pur = re.search(r"thumb-(sfw|sketchy|nsfw)\b", tag)
        if pid:
            id2purity[pid.group(1)] = pur.group(1) if pur else ""
    page_ids = len(ids)
    if skip:
        ids = [i for i in ids if i not in skip]
    skipped = page_ids - len(ids)
    if page_ids and not ids:
        log.debug("第 %d 页 %d 个 ID 全部已下载过", page, page_ids)

    items = []
    for wid in ids:
        if progress:
            progress.checkpoint()
        try:
            page_html = session.get(f"https://wallhaven.cc/w/{wid}", timeout=30).text
        except Exception:
            continue
        m = re.search(r'(https://w\.wallhaven\.cc/full/[^"\']+\.(?:jpg|jpeg|png))', page_html)
        if not m:
            continue
        full_url = m.group(1)
        res = re.search(r"(\d{3,5})\s*[x×]\s*(\d{3,5})", page_html)
        width = int(res.group(1)) if res else 0
        height = int(res.group(2)) if res else 0
        items.append((wid, full_url, width, height, "wh", id2purity.get(wid, "")))
        sleep_random(cfg.sleep * 0.5, progress)

    # 页面还有下一页时，链接里会带 page=N+1
    has_next = f"page={page + 1}" in html
    return items, has_next, skipped


def fetch_wallhaven(session, cfg, page, skip=None):
    """wallhaven JSON API。返回 (items, 是否还有下一页)。"""
    skip = skip or set()
    params = {"sorting": cfg.sorting, "page": page,
              "categories": cfg.categories, "purity": cfg.purity}
    # 榜单类排序才认 topRange；不传（留空）就是站点默认的最近 1 个月（toplist 常常只有六页）
    if cfg.top_range and cfg.sorting in ("toplist", "favorites", "views"):
        params["topRange"] = cfg.top_range
    q = effective_query(cfg)
    if q:
        params["q"] = q
    if cfg.atleast:
        params["atleast"] = cfg.atleast
    if cfg.ratios:
        params["ratios"] = cfg.ratios
    if cfg.colors:
        params["colors"] = cfg.colors

    resp = session.get(WALLHAVEN_API, params=params, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"wallhaven HTTP {resp.status_code}")

    payload = resp.json()
    items = []
    skipped = 0
    for item in payload.get("data", []):
        if item["id"] in skip:
            skipped += 1
            continue
        w, h = parse_resolution(item.get("resolution", ""))
        items.append((item["id"], item["path"], w, h, "wallhaven",
                      (item.get("purity") or "").lower()))
    last_page = (payload.get("meta") or {}).get("last_page", page)
    return items, page < last_page, skipped


def fetch_konachan(session, cfg, page, skip=None):
    """konachan JSON 数组，字段 file_url / sample_url。"""
    tags = effective_query(cfg).replace(" ", "_").strip()
    params = {"page": page, "limit": 100, "filter": 1}
    if tags:
        params["tags"] = tags

    resp = session.get(KONACHAN_API, params=params, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"konachan HTTP {resp.status_code}")

    items = []
    for post in resp.json():
        url = post.get("file_url") or post.get("sample_url")
        if not url:
            continue
        items.append((str(post["id"]), url, post.get("width", 0),
                      post.get("height", 0), "konachan",
                      "nsfw" if str(post.get("rating", "")).lower() in ("e", "q") else "sfw"))
    return items, len(items) > 0, 0


def fetch_safebooru(session, cfg, page, skip=None):
    """safebooru 是 XML，用正则抽字段，避免引入额外依赖。"""
    tags = effective_query(cfg).replace(" ", "_").strip()
    params = {"page": "dapi", "s": "post", "q": "index", "limit": 100, "pid": page - 1}
    if tags:
        params["tags"] = tags

    resp = session.get(SAFEBOORU_API, params=params, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"safebooru HTTP {resp.status_code}")

    items = []
    for chunk in re.findall(r"<post [^>]*>", resp.text):
        pid = re.search(r'id="(\d+)"', chunk)
        url = re.search(r'file_url="([^"]+)"', chunk)
        w = re.search(r'width="(\d+)"', chunk)
        h = re.search(r'height="(\d+)"', chunk)
        if pid and url:
            items.append((pid.group(1), url.group(1),
                          int(w.group(1)) if w else 0,
                          int(h.group(1)) if h else 0, "safebooru",
                          "sfw"))  # safebooru 本身只有 SFW
    return items, len(items) > 0, 0


FETCHERS = {
    "wallhaven": fetch_wallhaven,
    "wallhaven-web": fetch_wallhaven_web,
    "konachan": fetch_konachan,
    "safebooru": fetch_safebooru,
}


# ============================================================
#                        下 载
# ============================================================


def download(session, url, dest: Path, cfg: Config, *, progress=None) -> bool:
    """下载单张图。已存在且非空则跳过，返回是否成功。"""
    if dest.exists() and dest.stat().st_size > 0:
        log.debug("已存在，跳过 %s", dest.name)
        return True

    for attempt in range(1, cfg.retries + 1):
        try:
            with session.get(url, timeout=60, stream=True) as resp:
                resp.raise_for_status()
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp = dest.with_suffix(dest.suffix + ".part")
                size = 0
                with open(tmp, "wb") as handle:
                    for block in resp.iter_content(65536):
                        handle.write(block)
                        size += len(block)
                tmp.replace(dest)          # 写完再改名，中断不会留半张图
                log.debug("已下载 %s（%.1f KB）", dest.name, size / 1024)
                return True
        except Exception as exc:
            if attempt == cfg.retries:
                log.warning("下载失败 %s: %s", dest.name, type(exc).__name__)
                return False
            wait = cfg.sleep * attempt
            log.debug("第 %d 次失败（%s），%.1fs 后重试", attempt, type(exc).__name__, wait)
            if progress is None:
                time.sleep(wait)
            else:
                progress.checkpoint(wait)
    return False


def thumb_name_for(rel: str) -> str:
    """缩略图文件名：按相对路径打平，避免不同子目录里的同名文件相撞。

    原扩展名要先剥掉再接 .jpg，否则 xxx.jpg 会得到 xxx.jpg.jpg。
    build_index.py 用的是同一条规则——两处不一致，索引就找不到缩略图。
    """
    return rel.replace("/", "_").rsplit(".", 1)[0] + ".jpg"


class _ThumbMemoryGate:
    """限制同时在解码的图片总估算内存：大图单独占额度，小图可多张并行。"""

    def __init__(self, budget: int):
        self.budget = max(1, int(budget))
        self.used = 0
        self.cond = threading.Condition()

    def acquire(self, amount: int) -> int:
        amount = max(1, int(amount))
        with self.cond:
            while self.used > 0 and self.used + amount > self.budget:
                self.cond.wait()
            self.used += amount
            return amount

    def release(self, amount: int) -> None:
        with self.cond:
            self.used -= amount
            self.cond.notify_all()


def _thumb_memory_budget() -> int:
    """给缩略图线程池留的内存上限（按解码像素估算）：可用物理内存的 40%，768MB~3GB。"""
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return int(max(768 * 1024 * 1024,
                               min(3 * 1024 * 1024 * 1024, st.ullAvailPhys * 0.4)))
    except Exception:                                        # noqa: BLE001
        pass
    return 1024 * 1024 * 1024


def _thumb_workers(workers: int | None = None) -> int:
    if workers:
        return max(1, min(32, int(workers)))
    env = os.environ.get("WDL_THUMB_WORKERS", "").strip()
    if env:
        try:
            return max(1, min(32, int(env)))
        except ValueError:
            pass
    # 内存门限会挡住超大图并发；线程数可略高于同时解码数，避免等待额度时空转
    return max(1, min(12, os.cpu_count() or 4))


def _thumb_usable(thumb: Path) -> bool:
    """已有缓存是否可复用：非空且以 JPEG 结束标记结尾（防止中断留下半截文件）。"""
    try:
        if thumb.stat().st_size < 128:
            return False
        with thumb.open("rb") as fh:
            fh.seek(-2, os.SEEK_END)
            return fh.read(2) == b"\xff\xd9"
    except OSError:
        return False


def ensure_thumbs_many(folders, force: bool = False, workers: int | None = None,
                       progress=None) -> dict:
    """给多个图片集合并行补齐各自 _thumbs/ 缩略图。

    folders: {集合目录: [该集合的图片 Path, ...]}；所有缺失任务放进同一个线程池，
    避免每个集合单独起池在集合边界等待最慢的大图。Pillow 的 PNG/JPEG 解码、缩放、
    保存大多在 C 层执行会释放 GIL，所以线程池就能吃到多核；再按解码像素估算内存
    限制并发，32GB 机器上多张 16K PNG 同时解码也不会把内存打满。
    force=True 无视已有缓存全部重画；写文件用同目录临时文件 + os.replace 原子替换。
    """
    groups = {Path(folder): list(imgs or []) for folder, imgs in dict(folders).items()}
    if not groups:
        return {"made": 0, "reused": 0, "failed": 0, "total": 0, "workers": 0}
    try:
        from PIL import Image
        # 壁纸站本来就有一堆 7680x4800、12096x10080、16384x12288 这种超大图，
        # 放宽 Pillow 默认的 DecompressionBomb 阈值，否则这些图没有缩略图。
        Image.MAX_IMAGE_PIXELS = 400_000_000
    except ImportError:
        log.warning("没装 Pillow，缩略图无法生成（pip install Pillow）")
        Image = None

    total = reused = made = failed = 0
    pending = []
    for folder, images in groups.items():
        thumb_dir = folder / "_thumbs"
        for path in images:
            total += 1
            thumb = thumb_dir / thumb_name_for(path.relative_to(folder).as_posix())
            if not force and _thumb_usable(thumb):
                reused += 1
                continue
            pending.append((path, thumb))
    if Image is None:
        failed = len(pending)
        return {"made": 0, "reused": reused, "failed": failed, "total": total, "workers": 0}
    if not pending:
        log.info("缩略图: 新建 0，复用 %d，共 %d 张", reused, total)
        return {"made": 0, "reused": reused, "failed": 0, "total": total, "workers": 0}

    # 先读文件头估算解码后占用的字节数，大图先排（避免大图拖尾），同时给内存门限用
    bpp = {"1": 1, "L": 1, "P": 1, "RGB": 3, "RGBA": 4, "LA": 2, "CMYK": 4,
           "I;16": 2, "I": 4, "F": 4}
    jobs = []
    for path, thumb in pending:
        est = 64 * 1024 * 1024
        try:
            with Image.open(path) as im:
                est = max(1, im.width * im.height * bpp.get(im.mode, 3))
        except Exception:                                    # noqa: BLE001
            pass
        jobs.append((est, path, thumb))
    jobs.sort(key=lambda x: -x[0])

    n_workers = min(_thumb_workers(workers), len(jobs))
    gate = _ThumbMemoryGate(_thumb_memory_budget())
    state_lock = threading.Lock()
    done = 0

    def make_one(est: int, path: Path, thumb: Path) -> bool:
        permit = gate.acquire(est)
        tmp = None
        try:
            thumb.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(path) as im:
                # JPEG 用 draft 让解码器按 1/8 比例出图，省掉解码几千万像素再缩小；
                # PNG 会忽略 draft，无害。
                try:
                    im.draft("RGB", (360, 360))
                except Exception:                            # noqa: BLE001
                    pass
                if im.mode in ("P", "PA"):
                    im = im.convert("RGBA")
                # 先缩到 360 以内再转 RGB；超大 RGBA/P 图省掉整张原尺寸转换的内存和时间
                im.thumbnail((360, 360), reducing_gap=2.0)
                if im.mode != "RGB":
                    im = im.convert("RGB")
                # 临时名只带进程/线程/时间戳，不拼接原长文件名，避免接近 Windows 260 字符上限
                tmp = thumb.parent / f".thumb_{os.getpid()}_{threading.get_ident()}_{time.time_ns()}.tmp"
                im.save(tmp, "JPEG", quality=78)
            os.replace(tmp, thumb)
            return True
        except Exception as exc:                             # noqa: BLE001
            log.debug("缩略图失败 %s: %s", path.name, exc)
            if tmp is not None:
                try:
                    tmp.unlink()
                except OSError:
                    pass
            return False
        finally:
            gate.release(permit)

    with ThreadPoolExecutor(max_workers=n_workers, thread_name_prefix="thumb") as ex:
        futures = [ex.submit(make_one, est, path, thumb) for est, path, thumb in jobs]
        for fut in as_completed(futures):
            ok = fut.result()
            with state_lock:
                if ok:
                    made += 1
                else:
                    failed += 1
                done += 1
                if progress is not None and (done == len(jobs) or done % max(1, len(jobs) // 100) == 0):
                    try:
                        progress(reused + made + failed, total, made, reused, failed)
                    except Exception:                        # noqa: BLE001
                        pass

    log.info("缩略图: 新建 %d，复用 %d，失败 %d，共 %d 张（%d 线程）",
             made, reused, failed, total, n_workers)
    return {"made": made, "reused": reused, "failed": failed, "total": total, "workers": n_workers}


def ensure_thumbs(folder: Path, force: bool = False, workers: int | None = None) -> dict:
    """给单个 folder 下所有图片补齐 _thumbs/ 缓存，已有的直接复用。

    这里**只写缩略图，不生成任何 html**。多集合并行请用 ensure_thumbs_many()。
    force=True 时无视已有缓存全部重画（换了缩略图尺寸、或者文件被搬过之后用）。
    """
    folder = Path(folder)
    exts = (".jpg", ".jpeg", ".png", ".webp", ".gif")
    images = sorted(
        [p for p in folder.rglob("*") if p.is_file()
         and p.suffix.lower() in exts
         and "_thumbs" not in p.parts
         # 以 . 开头的目录一律跳过：.wallhaven_profile 里全是 Chrome 扩展图标，
         # 混进来会白生成一百多张缩略图（曾经真的混进 173 张）。
         and not any(part.startswith(".") for part in p.relative_to(folder).parts)],
        key=lambda p: p.stat().st_size, reverse=True,
    )
    if not images:
        return {"made": 0, "reused": 0, "failed": 0, "total": 0, "workers": 0}
    return ensure_thumbs_many({folder: images}, force=force, workers=workers)


# ============================================================
#                          主 流 程
# ============================================================


def load_archive(cfg: Config) -> set:
    """读取已下载的作品 ID 集合。

    文件格式每行一个 ID，纯文本，出问题可以直接改动或删掉。
    不存在的文件当作空集合，不算错误。
    """
    if not cfg.dedup:
        return set()

    path = Path(cfg.archive_file)
    if not path.exists():
        return set()

    try:
        ids = {line.strip() for line in path.read_text(encoding="utf-8").splitlines()
               if line.strip()}
    except OSError as exc:
        log.warning("读取 archive 失败（%s），本次不做跨目录去重", exc)
        return set()

    log.info("去重库 : 已有 %d 条记录", len(ids))
    return ids


def record_download(cfg: Config, wid: str) -> None:
    """把一条下载成功的记录追加进 archive。

    立刻落盘而不是攒到最后统一写：中途 Ctrl+C 或断网时，
    已经下好的那些不会在下次运行时被重下。
    """
    if not cfg.dedup:
        return
    try:
        with open(cfg.archive_file, "a", encoding="utf-8") as handle:
            handle.write(f"{wid}\n")
    except OSError as exc:
        log.warning("写入 archive 失败: %s", exc)


def load_auth_cookies(session) -> int:
    """把 auth.json 里的登录态注入会话，网页模式需要它才能看到 NSFW。

    auth.json 由 wallhaven_login.py 生成，包含 wallhaven_session、
    remember_web_*、cf_clearance 等。缺了它们，搜索结果只会是 SFW。
    返回注入的 cookie 个数。
    """
    auth_file = BASE_DIR / "auth.json"
    if not auth_file.exists():
        log.warning("找不到 auth.json，网页模式会拿不到 NSFW（先跑 wallhaven_login.py）")
        return 0

    try:
        data = json.loads(auth_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        log.warning("auth.json 解析失败，忽略登录态")
        return 0

    count = 0
    for c in data.get("cookies", []):
        if "wallhaven" in c.get("domain", ""):
            session.cookies.set(c["name"], c["value"], domain=c.get("domain", "wallhaven.cc"))
            count += 1
    log.debug("注入 %d 个登录态 cookie", count)
    return count


class DownloadStopped(Exception):
    """下载中心在请求边界发出停止信号，仍须整理已下载的图片。"""


def _run_one(cfg: Config, progress=None) -> None:
    """执行一次完整检索：解析代理 → 翻页下载 → 生成预览墙。"""
    proxy = resolve_proxy(cfg.proxy)
    api_key = load_api_key() if cfg.source == "wallhaven" else ""

    # 顶层目录固定按关键词命名，比例分层交给下面的子目录。
    # 这样 ratios 留空（抓各种比例）和 ratios 指定（只抓一种）的目录结构一致，
    # 都是在同一个 query 目录下看到 ratio_16_9 / ratio_9_16 这些子目录。
    folder = cfg.out_root / (re.sub(r"[^0-9A-Za-z_-]+", "_", cfg.query or "all").strip("_") or "all")

    # API 通道：先验 key。key 无效时 NSFW 会被服务端静默过滤（返回 0 条），
    # 直接开跑只会白跑一趟，所以这里先打一次 /api/v1/settings。
    # 网页通道：确认有没有登录态——没有的话 NSFW 同样会静默变空。
    wants_nsfw = cfg.purity[2] == "1"
    if wants_nsfw and cfg.source == "wallhaven-web":
        auth_path = BASE_DIR / "auth.json"
        if not auth_path.exists():
            if not cfg.allow_anonymous_fallback:
                log.error("purity=%s 要 NSFW，但网页模式找不到 auth.json", cfg.purity)
                log.error("  先跑 wallhaven_login.py 生成登录态")
                raise SystemExit("缺少登录态")
            log.warning("purity=%s 要 NSFW，但找不到 auth.json —— 结果大概率为空", cfg.purity)
            log.warning("  先跑 wallhaven_login.py 生成登录态")

    # 连续「全是已下载」的页数阈值，来自 config.json 的 empty_limit（默认 15）。
    # 这里兜一道底：写成 0 / 负数 / 字符串都不该让程序死循环翻页或者一页就放弃。
    try:
        EMPTY_LIMIT = int(cfg.empty_limit)
    except (TypeError, ValueError):
        log.warning("empty_limit=%r 不是整数，按默认 15 跑", cfg.empty_limit)
        EMPTY_LIMIT = 15
    if EMPTY_LIMIT < 1:
        log.warning("empty_limit=%r 太小，按 1 跑", cfg.empty_limit)
        EMPTY_LIMIT = 1

    log.info("=" * 60)
    log.info("图源   : %s", cfg.source)
    log.info("关键词 : %s", effective_query(cfg) or "(不限)")
    log.info("分级   : %s%s", cfg.purity, "  (已带 API Key)" if api_key else "  (匿名)")
    log.info("分辨率 : %s 起   比例: %s   颜色: %s",
             cfg.atleast or "不限", cfg.ratios or "不限", cfg.colors or "不限")
    log.info("排序   : %s%s   目标: %d 张   空页阈值: %d 页%s", cfg.sorting,
             f"（topRange={cfg.top_range or '站点默认 1M'}）"
             if cfg.sorting in ("toplist", "favorites", "views") else "",
             cfg.count, EMPTY_LIMIT,
             "" if cfg.random_fallback else "（不自动切 random）")
    log.info("代理   : %s", "(已配置)" if proxy else "(直连)")
    log.info("输出   : %s", folder)
    log.info("-" * 60)

    fetch_page = FETCHERS[cfg.source]

    # 刚 clone 下来没有 apikey.txt：API 通道一定拿不到 NSFW（还会 401），
    # 直接降级到网页通道 —— 它靠 auth.json 的登录态，SFW 匿名也能下。
    if cfg.source == "wallhaven" and not api_key:
        log.warning("没有 apikey.txt（还没登录过），这次先用网页通道 wallhaven-web 跑")
        log.warning("  想要更快 / 能拿 NSFW：跑一次 wallhaven_login.py 生成 key")
        cfg.source = "wallhaven-web"
        fetch_page = FETCHERS[cfg.source]

    session = make_session(proxy, api_key)
    if cfg.source == "wallhaven":
        key_ok, key_info = check_api_key(session)
        if key_ok is True:
            log.info("Key 校验: 通过（%s）", key_info)
        elif key_ok is False:
            log.error("Key 校验没过：%s", key_info)
            log.error("  → 先跑 wallhaven_login.py --key-only 重新抓；"
                      "或者把 source 改成 \"wallhaven-web\"（网页通道，靠 auth.json）")
            if wants_nsfw:
                session.close()
                raise SystemExit("API Key 不可用，NSFW 抓不到")
        else:
            log.warning("Key 校验跳过：%s", key_info)

    # 网页模式靠 cookie 而不是 API key 认证
    if cfg.source == "wallhaven-web":
        injected = load_auth_cookies(session)
        if injected:
            log.info("登录态 : 已注入 %d 个 cookie（网页模式）", injected)
        else:
            log.warning("登录态 : 未找到 auth.json，NSFW 大概率拿不到")

    archive = load_archive(cfg)
    seen, saved, failed, dup, mismatched = set(), 0, 0, 0, 0
    page = 1
    # 连续「全是已下载」的页数。到 EMPTY_LIMIT（来自 config.json 的 empty_limit）就换策略：
    #   toplist / favorites / views 这类固定榜单，翻到这个页数还全是旧图，说明这条查询的
    #   前几页已经被下完了，再翻也不会变 → 自动切到 random 从头再来。
    #   random 也连着这么多页空，才是真的没图可下了。
    empty_pages = 0
    switched_random = False
    started = time.perf_counter()

    try:
        while saved + failed < cfg.count:
            if progress:
                progress.checkpoint()
                progress.page(page, cfg.sorting)
            try:
                opts = {"progress": progress} if progress and cfg.source == "wallhaven-web" else {}
                items, has_next, skipped = fetch_page(session, cfg, page, skip=archive | seen, **opts)
                dup += skipped
                if progress and skipped:
                    progress.count("duplicates", skipped)
            except DownloadStopped:
                raise
            except Exception as exc:
                if progress:
                    # 异常可能含有请求地址或代理凭据，只传递受控错误分类。
                    reason = ("HTTP 401，请重新登录" if "401" in str(exc) else
                              "HTTP 429，请稍后重试" if "429" in str(exc) else "请检查网络或代理")
                    progress.fail(f"第 {page} 页获取失败，{reason}")
                log.error("第 %d 页获取失败: %s", page, type(exc).__name__)
                if not proxy and cfg.source in ("wallhaven", "konachan"):
                    log.error("  这个源在大陆需要代理，试试 Config.proxy = \"http://127.0.0.1:7897\"")
                if "401" in str(exc):
                    log.error("  401 说明 API Key 无效或已过期，重新跑 wallhaven_login.py 取一个。")
                if "429" in str(exc):
                    log.error("  429 是被限流了：等 10~30 分钟再跑，或把 sleep 调大（现在 %s 秒）",
                              cfg.sleep)
                break

            if not items and skipped:
                # 这页有图，只是全在去重库里 —— 不是"没结果"，别报成筛选太窄
                log.info("第 %2d 页: %d 张都下过了（去重库），翻下一页", page, skipped)
                empty_pages += 1
                if empty_pages >= EMPTY_LIMIT:
                    if cfg.sorting != "random" and not switched_random:
                        if not cfg.random_fallback:
                            log.warning("%s 排序连着 %d 页全是下过的，"
                                        "random_fallback=false 所以不自动换排序",
                                        cfg.sorting, empty_pages)
                            log.warning("  想继续抓新的：把 config.json 的 random_fallback 改回 true，"
                                        "或者直接把 sorting 设成 \"random\"")
                            break
                        # 固定榜单翻不出新东西了 —— 切随机排序，同样的关键词还能捞出别的图
                        log.warning("%s 排序连着 %d 页全是下过的，自动切到 random 再翻",
                                    cfg.sorting, empty_pages)
                        log.warning("  （固定榜单前几页永远是那几张，下完就不会再变）")
                        cfg.sorting = "random"
                        if progress:
                            progress.message("重复图片过多，切换为随机排序")
                        switched_random = True
                        page = 1
                        empty_pages = 0
                        continue
                    log.warning("连 random 都连着 %d 页是下过的，先停 —— 这条查询真没新图了",
                                empty_pages)
                    log.warning("  换个 query / 放宽 atleast、ratios、purity；"
                                "或把 dedup 设成 False（会重新下已有的）")
                    break
                if not has_next:
                    # 翻到底了 —— 固定榜单到底就是到底了，但 random 还能捞出别的
                    if cfg.sorting != "random" and not switched_random:
                        if not cfg.random_fallback:
                            log.warning("%s 排序翻到底了（这条查询只有 %d 页，全是下过的），"
                                        "random_fallback=false 所以不自动换排序",
                                        cfg.sorting, page)
                            log.warning("  想继续抓新的：把 config.json 的 random_fallback 改回 true，"
                                        "或者直接把 sorting 设成 \"random\"")
                            break
                        log.warning("%s 排序翻到底了（这条查询只有 %d 页，全是下过的），切到 random 再试",
                                    cfg.sorting, page)
                        log.warning("  （页数是服务端算的：榜单默认只看最近 1 个月，关键词越窄、"
                                    "atleast/ratios 筛得越狠，页数越少）")
                        log.warning("  想让榜单变长：把 config.json 的 top_range 设成 \"1y\"（含 3M / 6M），"
                                    "或放宽 atleast / ratios")
                        cfg.sorting = "random"
                        if progress:
                            progress.message("已到榜单末尾，切换为随机排序")
                        switched_random = True
                        page = 1
                        empty_pages = 0
                        continue
                    log.warning("没有新图了：这条查询前 %d 页都在去重库里", page)
                    log.warning("  想继续抓新的：")
                    log.warning("  * sorting 改成 \"random\"（每次结果都不一样）或 \"date_added\"")
                    log.warning("  * 换 query / 放宽 purity、atleast、ratios")
                    log.warning("  * 或者把 dedup 设成 False（会重新下已经有的）")
                    break
                page += 1
                continue

            if not items:
                if progress:
                    progress.message("没有更多结果，请检查筛选条件或登录状态")
                # 第一页就空，通常是筛选条件把结果筛没了，而不是真的没图
                if page == 1:
                    log.warning("第一页就没有结果，按可能性排查：")
                    if wants_nsfw and cfg.source == "wallhaven-web":
                        log.warning("  1. purity=%s 要 NSFW，但登录态可能失效了 —— "
                                    "重跑 wallhaven_login.py", cfg.purity)
                    log.warning("  2. atleast=%s 要求太高，试试降到 1920x1080 或留空", cfg.atleast or "(不限)")
                    log.warning("  3. query=%r 多个词是 AND，太窄；换个单词或留空", cfg.query)
                    log.warning("  4. purity=%s 与 categories=%s 组合把结果排除了", cfg.purity, cfg.categories)
                else:
                    log.info("第 %d 页没有结果，结束", page)
                break

            new_this_page = 0
            empty_pages = 0
            for pid, url, w, h, src, purity in items:
                if saved + failed >= cfg.count:
                    break
                if progress:
                    progress.checkpoint()
                if pid in seen:
                    if progress:
                        progress.count("duplicates")
                    continue
                # archive 里已有 = 以前下过，直接跳过，不下载也不计数
                if pid in archive:
                    dup += 1
                    if progress:
                        progress.count("duplicates")
                    continue

                # 指定比例时，尺寸不对就不下，省掉一次大文件传输。
                # 查询里虽然带了 ratios 参数，但服务端偶尔仍会混进不合的，
                # 这里再按实际像素卡一道。
                if cfg.ratios:
                    if not ratio_close(int(w or 0), int(h or 0), ratio_target(cfg)):
                        mismatched += 1
                        if progress:
                            progress.count("mismatched")
                        continue

                seen.add(pid)

                ext = Path(url.split("?")[0]).suffix or ".jpg"
                name = f"{src}_{pid}_{w}x{h}{ext}"

                # 目录分层：外层按实际比例，内层可选再按分辨率分档。
                #   split_by_ratio + split_by_resolution  -> ratio_16_9/4K/xxx.jpg
                #   只开 split_by_ratio                   -> ratio_16_9/xxx.jpg
                #   只开 split_by_resolution              -> 4K/xxx.jpg
                #   都关                                  -> 平铺
                dest_dir = folder
                pur = purity_bucket(purity, cfg)
                if pur:
                    dest_dir = dest_dir / pur
                if cfg.split_by_ratio:
                    dest_dir = dest_dir / ratio_bucket(int(w or 0), int(h or 0), cfg.ratio_merge)
                if cfg.split_by_resolution:
                    dest_dir = dest_dir / resolution_bucket(int(w or 0), int(h or 0))

                dest = dest_dir / name
                if progress and dest.is_file() and dest.stat().st_size:
                    # 归档可能被清空。磁盘已有的文件不能计入本次新增或最近下载。
                    dup += 1
                    progress.count("duplicates")
                    archive.add(pid)
                    record_download(cfg, pid)
                    continue
                if download(session, url, dest, cfg, progress=progress):
                    saved += 1
                    new_this_page += 1
                    archive.add(pid)
                    record_download(cfg, pid)
                    if progress:
                        progress.count("saved", path=dest.relative_to(cfg.out_root).as_posix())
                    log.info("  [%3d/%d] %s/%s (%dx%d)", saved, cfg.count,
                             dest_dir.name if cfg.split_by_resolution else "",
                             name, w, h)
                else:
                    failed += 1
                    if progress:
                        progress.count("failed")

            log.info("第 %2d 页: 新增 %2d   累计 %d/%d   失败 %d   重复 %d   尺寸不符 %d",
                     page, new_this_page, saved, cfg.count, failed, dup, mismatched)

            if not has_next:
                # 这里是最容易被误会的地方：不是脚本停了，是搜索结果用完了
                if saved < cfg.count and saved == 0 and dup:
                    log.warning("一张没下：%d 张都在去重库里（%s）",
                                dup, cfg.archive_file.name)
                    log.warning("  → 抓新的：sorting 换 random / 换关键词 / 放宽筛选")
                    log.warning("  → 重新下同样的：把 dedup 设成 False")
                elif saved < cfg.count:
                    log.warning("搜索结果已用完：找到 %d 张，你要 %d 张", saved, cfg.count)
                    log.warning("  筛选条件太窄了。常见的收敛来源：")
                    log.warning("  * query 多个词是 AND：'anime landscape' 全站只有个位数，"
                                "单词 'anime' 有几百张")
                    log.warning("  * purity=%s 只覆盖部分分级，放宽到 111 量大很多", cfg.purity)
                    log.warning("  * atleast=%s 会砍掉大量图，竖构图尤其明显", cfg.atleast or "(不限)")
                    log.warning("  * ratios=%s 收窄了构图比例", cfg.ratios or "(不限)")
                else:
                    log.info("没有下一页了")
                break
            page += 1
            if saved + failed < cfg.count:
                sleep_random(cfg.sleep, progress)

    except DownloadStopped:
        log.info("下载中心停止任务，保留已下载的图片")
    except KeyboardInterrupt:
        log.warning("手动中断，已下载的保留")
    finally:
        session.close()

    elapsed = time.perf_counter() - started
    exts = (".jpg", ".jpeg", ".png", ".webp", ".gif")
    # 开了分档时图片在子目录里，必须递归找
    files = [p for p in folder.rglob("*")
             if p.is_file() and p.suffix.lower() in exts and "_thumbs" not in p.parts] \
        if folder.exists() else []
    total_mb = sum(p.stat().st_size for p in files) / 1024 / 1024

    if files:
        # index.csv 方便按分辨率筛选；目录列标出它落在哪一档
        with open(folder / "index.csv", "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["文件名", "目录", "分辨率", "MB"])
            for p in sorted(files, key=lambda x: x.stat().st_size, reverse=True):
                bucket = p.parent.name if p.parent != folder else ""
                writer.writerow([p.name, bucket, p.stem.split("_")[-1],
                                 round(p.stat().st_size / 1024 / 1024, 2)])

    # 下载中心的总索引会统一补齐缩略图，避免与图库重新扫描并发操作。
    if cfg.make_wall and files and not (progress and cfg.make_index):
        ensure_thumbs(folder)

    # 分桶统计：先按比例汇总，开了分辨率分档再补一层
    if files and (cfg.split_by_ratio or cfg.split_by_resolution):
        ratio_counts, res_counts = {}, {}
        for p in files:
            parts = p.relative_to(folder).parts[:-1]
            if cfg.split_by_ratio and parts:
                ratio_counts[parts[0]] = ratio_counts.get(parts[0], 0) + 1
            if cfg.split_by_resolution and parts:
                res_counts[parts[-1]] = res_counts.get(parts[-1], 0) + 1

        log.info("-" * 60)
        if ratio_counts:
            log.info("按比例:")
            for name in sorted(ratio_counts, key=lambda k: -ratio_counts[k]):
                log.info("  %-14s %4d 张", name, ratio_counts[name])
        if res_counts:
            log.info("按分辨率:")
            for name in ("sub_1080p", "1080p", "1440p", "4K", "4K_plus", "unknown"):
                if name in res_counts:
                    log.info("  %-14s %4d 张", name, res_counts[name])

    log.info("-" * 60)
    if saved:
        log.info("本次新增 %d 张", saved)
    else:
        log.info("本次没有新增（可能都已存在，或筛选条件没结果）")
    if dup:
        log.info("跳过重复 %d 张（archive 里已有）", dup)
    if mismatched:
        log.info("跳过比例不符 %d 张（目标 %s）", mismatched, cfg.ratios)
    if cfg.dedup:
        log.info("去重库累计 %d 条 -> %s", len(archive), Path(cfg.archive_file).name)
    log.info("目录合计: %d 张，%.1f MB，耗时 %.0fs", len(files), total_mb, elapsed)
    log.info("目录: %s", folder.resolve())
    log.info("=" * 60)


def query_groups(cfg: Config) -> list:
    """一个标签一组。保留手填关键词，仅在用户选择合并时加入标签批次。"""
    keywords = [q for q in (cfg.queries or []) if str(q).strip()] or [cfg.query]
    if cfg.source not in ("wallhaven", "wallhaven-web") or not (cfg.selected_categories or cfg.selected_tags):
        return keywords
    validate_tags(cfg.selected_tags)
    groups = category_queries(cfg.selected_categories)
    groups.extend(f"id:{tag['id']}" for tag in cfg.selected_tags)
    if cfg.include_keywords:
        groups.extend(q.strip() for q in keywords if q.strip() and q.strip() not in groups)
    return groups


def main(cfg: Config = CONFIG) -> None:
    """入口：初始化日志，按标签、关键词批次依次抓取。

    比例由 Config.ratios 直接指定，程序不猜。这里只顺手打印一行
    「检测到的屏幕分辨率」作为参考，方便判断该填哪个比例。
    """
    setup_logging(cfg)

    if cfg.ratios:
        log.info("比例   : %s（不符的下载前就跳过）", cfg.ratios)
    if cfg.split_by_purity != "off":
        mode = {"search": "按本次搜索的分级", "image": "按每张图自己的分级"}[cfg.split_by_purity]
        keys = (["100", "010", "110", "001"] if cfg.split_by_purity == "search"
                else ["sfw", "sketchy", "nsfw"])
        log.info("分级目录: %s（%s）", mode,
                 " / ".join(cfg.purity_dir_names.get(k, k) for k in keys))
    if cfg.split_by_ratio:
        log.info("目录   : 按实际比例分子目录 ratio_16_9 / ratio_16_10 / ratio_9_16 ...")
    if cfg.split_by_resolution:
        log.info("         %s", "再按分辨率细分一层" if cfg.split_by_ratio else "按分辨率分子目录")

    # 只作参考提示，不参与筛选
    detected = detect_native_resolution()
    if detected:
        try:
            width, _, height = detected.partition("x")
            guess = aspect_ratio_key(int(width), int(height))
        except ValueError:
            guess = "?"
        log.info("提示   : 检测到本机屏幕 %s，对应比例 %s", detected, guess)
        if cfg.ratios and guess != cfg.ratios:
            log.info("         你填的是 %s，两者不同——按你填的来，裁切会小一点或多一点而已",
                     cfg.ratios)

    query_list = query_groups(cfg)

    if len(query_list) > 1:
        log.info("批次   : %d 组，每组 %d 张", len(query_list), cfg.count)
        for i, q in enumerate(query_list, 1):
            log.info("  %d. %s", i, q or "(不限)")

    for i, q in enumerate(query_list, 1):
        if len(query_list) > 1:
            log.info("")
            log.info(">>> 第 %d/%d 组: %s", i, len(query_list), q or "(不限)")
        _run_one(replace(cfg, query=q))

    # 所有组跑完后重建一次总索引。放最后而不是每组跑完都建，
    # 免得抓三组就建三次、白白多花几秒。
    if cfg.make_index:
        rebuild_index(cfg)


def rebuild_index(cfg: Config) -> bool:
    """重建汇总索引，失败时返回 False，不影响已经下好的图。"""
    # 延迟导入：build_index 在模块顶层 import wallpaper，
    # 直接互相导入会成环。放到运行时就没问题。
    try:
        from build_index import build_index as build
    except ImportError as exc:
        log.warning("无法加载 build_index（%s），跳过总索引", exc)
        return False

    log.info("")
    log.info("重建总索引...")
    try:
        stats = build(cfg.index_root, cfg.index_out)
    except Exception as exc:
        log.warning("总索引生成失败: %s: %s", type(exc).__name__, exc)
        return False

    if not stats.get("output"):
        log.warning("索引目录下没有图片，跳过")
        return False
    log.info("  %s 张 / %d 个分类 / %d 种比例 / %d 档分辨率",
             stats["images"], stats["categories"], stats["ratios"], stats["resolutions"])
    log.info("  %s", stats["output"])
    return True


if __name__ == "__main__":
    main()
