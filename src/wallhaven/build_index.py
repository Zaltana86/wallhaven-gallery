#!/usr/bin/env python3
"""生成图片索引页：一个按钮，点开是「分类 → 比例 → 分辨率」的向右弹出菜单。

默认输出：wallhaven/wallpaper/wall.html（只收该目录下的图，433 张）

用法：
    python build_index.py                     # 默认：只扫 Config.index_root
    python build_index.py "目录" -o 路径        # 指定范围 / 输出
    python build_index.py "目录" --each         # 目录下每个分类各生成一份 wall.html

交互：
    * 点行右侧的 ›   → 子项在右侧弹出（再点更深的还会继续往右弹）
    * 点行里的文字   → 选中这一级过滤
    * 每次展开 / 选中都会写一条浏览器历史，按后退就是退回上一层（不是直接回主层级）
"""
import argparse
import hashlib
import html as _html
import json
import os
import re
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wallpaper as W  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
# _slideshow 是 wall_serve.py 给 Windows 幻灯片放映准备的硬链接目录（轮放列表的副本），
# 不跳过的话它会作为第 6 个分类混进索引，轮放里有几张就多几张重复图。
SKIP_DIRS = {"_thumbs", "_videos", "_slideshow", "node_modules", "__pycache__"}
DIM_RE = re.compile(r"_(\d{3,5})x(\d{3,5})\.[a-z0-9]+$", re.I)
RES_ORDER = ("sub_1080p", "1080p", "1440p", "4K", "4K_plus", "unknown")
NOISE_PARTS = {"pics", "wallpaper"}

# 分级目录名（全年龄 / 擦边 / NSFW…）。这些也是「电脑生成的中间层」，
# 往上找分类时要越过它们；同时要在建树时单独成一层。
# 名字来自 wallpaper.py 的 Config.purity_dir_names，用户改名字这里跟着变。
PURITY_DIRS = set()
try:
    PURITY_DIRS = set((W.CONFIG.purity_dir_names or {}).values())
except Exception:                                        # noqa: BLE001
    pass
PURITY_DIRS |= {"全年龄", "擦边", "全年龄+擦边", "NSFW", "未知"}


def skipped(path: Path) -> bool:
    for part in path.parts:
        if part in SKIP_DIRS or part.startswith("."):
            return True
    return False


def find_collection(path: Path, root: Path) -> Path:
    """图片所属的「分类」目录。

    判定不看 _thumbs 存不存在——那种标记一删缓存就全塌成一个大分类。
    改成按层级名往上跳：ratio_* / 分辨率档都是电脑生成的中间层，
    越过它们之后遇到的第一层才是人分的类。
    """
    current = path.parent
    while current != root and root in current.parents:
        if (current.name.startswith("ratio_") or current.name in RES_ORDER
                or current.name in PURITY_DIRS):
            current = current.parent
            continue
        return current
    return root


def cat_label(rel: str) -> str:
    if rel in ("", "."):
        return "根目录"
    parts = [p for p in rel.split("/") if p not in NOISE_PARTS] or [rel]
    return " / ".join(parts)


def dims_of(path: Path):
    m = DIM_RE.search(path.name)
    if m:
        return int(m.group(1)), int(m.group(2))
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = 400_000_000
        with Image.open(path) as im:
            return im.width, im.height
    except Exception:
        return 0, 0


def res_sort_key(name: str) -> tuple:
    return (RES_ORDER.index(name) if name in RES_ORDER else 99, name)


def collect(root: Path):
    """扫描 root，返回 (图片列表, 分类 -> 图片列表)。"""
    images = [p for p in root.rglob("*")
              if p.is_file() and p.suffix.lower() in IMAGE_EXTS
              and not skipped(p.relative_to(root))]
    groups = {}
    for path in images:
        groups.setdefault(find_collection(path, root), []).append(path)
    return images, groups


def build_entries(images, root: Path):
    """把图片整理成 (tree, entries)。

    tree: 分类 -> [分级] -> 比例 -> 分辨率 -> 张数。
    目录里没有分级层时，tree 就是老结构（分类 -> 比例 -> 分辨率），完全兼容。
    """
    merge = W.CONFIG.ratio_merge
    tree = {}
    entries = []

    for path in sorted(images):
        collection = find_collection(path, root)
        cat = collection.relative_to(root).as_posix() if collection != root else "."

        # 分级 / 比例 / 分辨率优先从路径里读实际目录名，读不到才按像素算。
        rel_parts = path.relative_to(collection).parts
        purity = next((p for p in rel_parts if p in PURITY_DIRS), "")
        ratio = next((p for p in rel_parts if p.startswith("ratio_")), "")
        res = next((p for p in rel_parts if p in RES_ORDER), "")

        width, height = dims_of(path)
        if not ratio:
            ratio = W.ratio_bucket(width, height, merge) if width else "ratio_other"
        if not res:
            res = W.resolution_bucket(width, height) if width else "unknown"

        node = tree.setdefault(cat, {"count": 0})
        node["count"] += 1
        if purity:
            holder = node.setdefault("purities", {}).setdefault(
                purity, {"count": 0, "ratios": {}})
            holder["count"] += 1
        else:
            holder = node
        ratios = holder.setdefault("ratios", {})
        rnode = ratios.setdefault(ratio, {"count": 0, "reses": {}})
        rnode["count"] += 1
        rnode["reses"][res] = rnode["reses"].get(res, 0) + 1

        entries.append((path, collection, cat, ratio, res, width, height, purity))

    # 同一个分类里既有「分级目录」下的图、又有直接平铺的图（老图没分级）时，
    # 把平铺那批归到「未知」分级下，否则菜单里点不中它们。
    UNKNOWN = "未知"
    for cat, node in tree.items():
        if not node.get("purities") or not node.get("ratios"):
            continue
        bucket = node["purities"].setdefault(UNKNOWN, {"count": 0, "ratios": {}})
        for ratio, rnode in node["ratios"].items():
            tgt = bucket["ratios"].setdefault(ratio, {"count": 0, "reses": {}})
            tgt["count"] += rnode["count"]
            for res, num in rnode["reses"].items():
                tgt["reses"][res] = tgt["reses"].get(res, 0) + num
            bucket["count"] += rnode["count"]
        del node["ratios"]
        entries = [(*e[:7], UNKNOWN) if (e[2] == cat and not e[7]) else e for e in entries]

    return tree, entries


def build_menu_nodes(tree, keep_category: bool = True):
    """把树转成前端用的嵌套结构。

    层级：分类 -> 分级（可选）-> 比例 -> 分辨率。
    分类这一层默认**始终保留**，哪怕只有一个分类 —— 刚下完第一批图的机器上只有
    「anime_girl」一个分类，省掉它会让下拉框看起来少了第一档；等用户下第二批换了个
    关键词，菜单突然多一层，界面会跳变。只有 `--each` 生成的单分类页面才省
    （那种页面本来就是某个分类自己的 wall.html，再套一层自己没意义）。

    value 编码靠「段数」区分有没有分级层：
        C|cat                     分类
        P|cat|purity              分级
        R|cat|ratio               比例（无分级层）
        R|cat|purity|ratio        比例（有分级层）
        S|cat|ratio|res           分辨率（无分级层）
        S|cat|purity|ratio|res    分辨率（有分级层）
    """
    cats = []
    for cat, node in sorted(tree.items(), key=lambda kv: (-kv[1]["count"], kv[0])):
        purities = node.get("purities")
        if purities:
            kids = []
            for pur, pnode in sorted(purities.items(), key=lambda kv: (-kv[1]["count"], kv[0])):
                kids.append({
                    "l": pur, "v": f"P|{cat}|{pur}", "n": pnode["count"],
                    "kids": _ratio_nodes(cat, pnode["ratios"], prefix=pur),
                })
            cats.append({"l": cat_label(cat), "v": f"C|{cat}",
                         "n": node["count"], "kids": kids})
        else:
            cats.append({"l": cat_label(cat), "v": f"C|{cat}", "n": node["count"],
                         "kids": _ratio_nodes(cat, node["ratios"])})
    if not keep_category and len(cats) == 1:
        return cats[0]["kids"]
    return cats


def _ratio_nodes(cat, ratios, prefix: str = ""):
    """比例层 → 分辨率层。prefix 是分级目录名，有空则 value 多一段。"""
    head = f"{cat}|{prefix}" if prefix else cat
    out = []
    for ratio, rnode in sorted(ratios.items(), key=lambda kv: (-kv[1]["count"], kv[0])):
        reses = [{"l": res, "v": f"S|{head}|{ratio}|{res}", "n": rnode["reses"][res]}
                 for res in sorted(rnode["reses"], key=res_sort_key)]
        out.append({"l": ratio, "v": f"R|{head}|{ratio}",
                    "n": rnode["count"], "kids": reses})
    return out


PAGE = Template("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="wall-template" content="$template_id">
<title>wallhaven-gallery</title>
<style>
 :root{
   --bg:#070a10; --bg-soft:#0b1018; --panel:rgba(15,21,32,.82); --panel-strong:rgba(12,18,28,.95);
   --card:#0f141e; --card-2:#141b27; --line:rgba(148,163,184,.13); --line-strong:rgba(148,163,184,.24);
   --ink:#eef3fa; --ink-2:#cbd6e5; --muted:#8996a9; --muted-2:#aab7ca;
   --accent:#5b9dff; --accent-2:#7cc8ff; --accent-deep:#2f6fe8; --violet:#8b7cf6; --cyan:#55d6e8;
   --rose:#ff6f9c; --danger:#e34a62; --radius:16px;
   --ease:cubic-bezier(.22,.61,.36,1); --ease-out:cubic-bezier(.16,1,.3,1);
 }
 *{box-sizing:border-box}
 /* body 不能给固定高度：它一旦是 100%（= 一屏），.bar 的 sticky 只在一屏内有效，
    往下滚就跟着跑了。height:auto + min-height:100% 才让 sticky 覆盖整页。 */
 html{height:100%;color-scheme:dark;scrollbar-gutter:stable}
 html.modal-open{overflow:hidden}
 body{height:auto;min-height:100%;margin:0;padding:0 20px 38px;color:var(--ink);
       font:14px/1.55 "Segoe UI Variable Text","Segoe UI","Microsoft YaHei",system-ui,sans-serif;
       -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;
       background:
         radial-gradient(1100px 600px at 9% -12%,rgba(74,134,216,.23) 0%,rgba(74,134,216,0) 62%),
         radial-gradient(900px 560px at 98% 2%,rgba(130,94,246,.16) 0%,rgba(130,94,246,0) 64%),
         radial-gradient(1050px 720px at 50% 116%,rgba(44,176,194,.10) 0%,rgba(44,176,194,0) 68%),
         linear-gradient(180deg,#080c14 0%,#070a10 54%,#06090e 100%);
       background-attachment:fixed}
 ::selection{background:rgba(91,157,255,.36);color:#fff}
 button{font-family:inherit}
 button,a,input{-webkit-tap-highlight-color:transparent}
 button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid var(--accent-2);outline-offset:2px}
 ::-webkit-scrollbar{width:12px;height:12px}
 ::-webkit-scrollbar-track{background:transparent}
 ::-webkit-scrollbar-thumb{background:linear-gradient(180deg,#2d394d,#202a3a);border:3px solid transparent;
   background-clip:content-box;border-radius:999px}
 ::-webkit-scrollbar-thumb:hover{background:linear-gradient(180deg,#476488,#31486a);border:3px solid transparent;
   background-clip:content-box}

 /* ---- 顶栏：悬浮玻璃条 ---- */
 .bar{position:sticky;top:12px;z-index:60;display:flex;align-items:center;gap:10px;
       padding:10px 12px;margin:12px 0 6px;
       background:linear-gradient(180deg,rgba(18,25,38,.88),rgba(11,16,25,.84));
       backdrop-filter:blur(22px) saturate(1.35);-webkit-backdrop-filter:blur(22px) saturate(1.35);
       border:1px solid rgba(148,163,184,.16);border-radius:18px;
       box-shadow:0 18px 48px -22px rgba(0,0,0,.95),inset 0 1px 0 rgba(255,255,255,.055)}
 h1{display:flex;align-items:center;gap:9px;margin:0 8px 0 3px;color:#f6f9fd;
    font-size:15px;font-weight:700;letter-spacing:.012em;white-space:nowrap}
 h1::before{content:"";flex:0 0 auto;width:10px;height:10px;border-radius:50%;
    background:linear-gradient(135deg,var(--accent-2),var(--violet));
    box-shadow:0 0 0 4px rgba(91,157,255,.11),0 0 18px rgba(91,157,255,.85)}
 .hint{color:var(--muted-2);font-size:12px;margin-left:auto;white-space:nowrap;
    padding:6px 12px;border:1px solid var(--line);border-radius:999px;background:rgba(255,255,255,.035);
    display:flex;align-items:center;gap:4px;transition:border-color .2s,background .2s,color .2s,box-shadow .2s}
 .hint b{color:#f5f9ff;font-size:14px;font-weight:700;font-variant-numeric:tabular-nums;
    line-height:1;padding:0 1px}
 .hint.filtered{border-color:rgba(91,157,255,.45);background:rgba(91,157,255,.12);color:#b9d6ff;
    box-shadow:0 0 20px -10px rgba(91,157,255,.65)}
 .hint.filtered b{color:#d9ebff}

 /* ---- 筛选下拉 + 树形面板 ---- */
 .pick{position:relative;min-width:0}
 .pick>button{height:38px;background:rgba(255,255,255,.045);color:var(--ink);
    border:1px solid var(--line);border-radius:12px;padding:0 34px 0 14px;
    font-family:inherit;font-size:13px;font-weight:600;line-height:1;cursor:pointer;
    min-width:220px;text-align:left;position:relative;max-width:min(520px,60vw);
    white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
    transition:border-color .2s,background .2s,box-shadow .2s,color .2s}
 .pick>button:hover{background:rgba(91,157,255,.10);border-color:rgba(124,196,255,.38);
    box-shadow:0 0 0 3px rgba(91,157,255,.06)}
 .pick>button.open{background:rgba(91,157,255,.13);border-color:rgba(124,196,255,.55);
    box-shadow:0 0 0 3px rgba(91,157,255,.10),0 10px 24px -16px rgba(91,157,255,.7);color:#fff}
 .pick>button::after{content:"▾";position:absolute;right:13px;top:50%;opacity:.62;
    font-size:11px;transform:translateY(-50%);transition:transform .22s var(--ease),opacity .2s}
 .pick>button:hover::after,.pick>button.open::after{opacity:1}
 .pick>button.open::after{transform:translateY(-50%) rotate(180deg)}
 .menu{position:absolute;min-width:236px;max-width:360px;max-height:64vh;overflow:auto;
    background:rgba(13,19,30,.965);backdrop-filter:blur(22px) saturate(1.3);
    -webkit-backdrop-filter:blur(22px) saturate(1.3);
    border:1px solid rgba(148,163,184,.19);border-radius:14px;padding:6px;z-index:20;
    box-shadow:0 26px 70px -16px rgba(0,0,0,.78),0 0 0 1px rgba(0,0,0,.22),
               inset 0 1px 0 rgba(255,255,255,.045)}
 .menu.tree{min-width:288px;max-width:344px;padding:6px}
 .tnode{display:flex;align-items:center;gap:5px;min-height:36px;padding:5px 9px 5px 0;
    border-radius:9px;cursor:pointer;white-space:nowrap;user-select:none;
    transition:background .14s,color .14s}
 .tnode:hover{background:rgba(255,255,255,.055)}
 .tnode.on{background:linear-gradient(90deg,rgba(91,157,255,.23),rgba(91,157,255,.085));color:#fff;
    box-shadow:inset 0 0 0 1px rgba(124,196,255,.15)}
 .tnode.part{background:rgba(91,157,255,.065)}
 .tnode.part .tl{color:#cbdcef}
 .tnode .tc{flex:0 0 auto;width:15px;height:15px;margin:0 3px 0 0;
    accent-color:var(--accent);cursor:pointer}
 .tnode .tw{flex:0 0 18px;width:18px;text-align:center;color:#7f8da3;font-size:10px;
    line-height:1;user-select:none;cursor:pointer;border-radius:5px;padding:4px 0;
    transition:background .14s,color .14s}
 .tnode .tw:hover{color:#fff;background:rgba(255,255,255,.1)}
 .tnode .tw.leaf{visibility:hidden;cursor:default}
 .tnode .tl{flex:1 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;font-size:12.5px}
 .tnode .tn{flex:0 0 auto;color:#7a879a;font-size:11px;padding:1px 7px;border-radius:999px;
    background:rgba(255,255,255,.04);font-variant-numeric:tabular-nums}
 .tnode.on .tn{color:#cfe4ff;background:rgba(91,157,255,.17)}

  /* ---- 卡片墙：悬停时阴影浮起 + 缩略图在原框内放大 ----
     1900+ 卡片的瀑布流里，悬停的 box-shadow / background-size / 按钮 transform 动画
     会逐帧重绘卡片，实测把鼠标确认延迟拖到 p95 47ms、偶发 120ms+。所以这里的
     几何放大、阴影和遮罩都瞬时到位，只保留右上角按钮的纯 opacity 淡入。 */
  /* 瀑布流由 JS 绝对定位（每张卡独立一列堆叠），不再用 CSS multi-column：
     columns 每次增删/改卡片都要重新平衡全部 1951 张卡，实测首帧 Layout ~110ms、
     之后每批加按钮再卡 30ms。绝对定位后单张卡变化只影响自己，配合分批显示，
     刚进软件/切回内置图库时鼠标不再被长任务卡住。 */
  .grid{position:relative;margin-top:18px}
  .grid.masonry-init{min-height:calc(100vh - 130px)}
  .grid.masonry-init>figure,.grid>figure.defer{display:none}
  figure{position:absolute;top:0;left:0;display:block;width:auto;margin:0;
        background:linear-gradient(180deg,var(--card-2),var(--card));
        border:1px solid rgba(255,255,255,.075);border-radius:var(--radius);
        overflow:hidden;box-shadow:0 10px 28px -22px rgba(0,0,0,.95)}
  /* 不用 translateY：多列瀑布流里移动卡片本身仍会让整页重排；用扩散的阴影和
     亮度变化做出“浮起来”的层次，缩略图用 background-size 瞬时放大。 */
 figure.hov,figure:focus-within{border-color:rgba(124,196,255,.34);
        box-shadow:0 24px 48px -22px rgba(0,0,0,.95),0 0 36px -22px rgba(91,157,255,.65)}
 /* 卡片用 <button class="shot"> 而不是 <a href>：鼠标悬停时 Chrome 左下角
    不再弹出又长又多余的目标地址预览。按钮本身也是原生可聚焦、可回车打开的。 */
 figure .shot{display:block;position:relative;width:100%;margin:0;padding:0;border:0;
        background:transparent;color:inherit;font:inherit;line-height:1;text-align:left;
        cursor:pointer;overflow:hidden;appearance:none;-webkit-appearance:none}
 figure .shot:focus-visible{outline:2px solid var(--accent-2);outline-offset:-3px}
  figure .shot::after{content:"";position:absolute;inset:0;pointer-events:none;z-index:1;opacity:0;
        background:linear-gradient(180deg,rgba(5,9,15,.32) 0%,rgba(5,9,15,0) 27%,
                   rgba(5,9,15,0) 70%,rgba(5,9,15,.32) 100%)}
 figure.hov .shot::after,figure:focus-within .shot::after{opacity:1}
 /* 缩略图是固定比例的 .thumb 块，真实图片放 background-image，由 JS 按视野
    设置/清空。直接改 <img src> 会让浏览器把整张多列瀑布流重新布局一次
    （实测 30~40ms），滚动加载时就会表现为鼠标偶尔发顿。 */
  figure .thumb{width:100%;display:block;background-color:#0a0e15;
        background-position:center;background-size:100% 100%;background-repeat:no-repeat}
 figure.hov .thumb,figure:focus-within .thumb{background-size:109% 109%}
 figcaption{padding:10px 12px 11px;font-size:11.5px;line-height:1.5;color:var(--muted);
        white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
        border-top:1px solid rgba(255,255,255,.055);background:rgba(8,12,19,.35)}
 figcaption .cap-main{color:#e2ebf6;font-weight:600;letter-spacing:.01em}
 figcaption .cap-sub{color:#8290a4}

 /* 卡片右上角操作：玻璃质感圆角按钮，悬停统一淡入；已收藏/已入库常显 */
  figure .heart,figure .libbtn,figure .kill{position:absolute;top:10px;z-index:4;width:36px;height:36px;
    padding:0;border-radius:12px;border:1px solid rgba(255,255,255,.16);
    background:rgba(9,13,21,.76);color:#f4f7fb;cursor:pointer;
    display:flex;align-items:center;justify-content:center;opacity:0;
    box-shadow:0 6px 16px -8px rgba(0,0,0,.75);
    transition:opacity .18s ease}
 figure .heart{right:10px;font:17px/1 "Segoe UI Symbol","Segoe UI",sans-serif}
 figure .libbtn{right:52px;font:15px/1 "Segoe UI Symbol","Segoe UI",sans-serif;color:#cfe3ff}
 figure .kill{right:94px;font:14px/1 "Segoe UI",sans-serif;color:#ffd9e4}
  figure.hov .heart,figure.hov .libbtn,figure.hov .kill,
  figure:focus-within .heart,figure:focus-within .libbtn,figure:focus-within .kill,
  figure .heart.on,figure .libbtn.on{opacity:1}
  figure .heart:hover{background:rgba(83,25,49,.96);border-color:rgba(255,130,170,.66);color:#fff}
  figure .heart.on{color:#ff9dbb;background:rgba(70,17,39,.92);border-color:rgba(255,111,156,.55);
    box-shadow:0 7px 20px -8px rgba(255,111,156,.8)}
  figure .heart.on:hover{background:rgba(96,27,54,.96);color:#fff}
  figure .libbtn:hover{background:rgba(25,62,114,.96);border-color:rgba(124,196,255,.6);color:#fff}
  figure .libbtn.on{color:#e3f2ff;background:linear-gradient(135deg,rgba(47,111,232,.96),rgba(65,153,255,.94));
    border-color:rgba(160,215,255,.72);box-shadow:0 7px 20px -7px rgba(65,153,255,.9)}
  figure .libbtn.on:hover{filter:brightness(1.08);color:#fff}
  figure .kill:hover{background:rgba(142,34,51,.96);border-color:rgba(255,110,125,.65);color:#fff}

 /* ---- 灯箱：全屏看图 + 底部悬浮控制条 ---- */
 #lb{position:fixed;inset:0;z-index:100;display:flex;align-items:center;justify-content:center;
     padding:48px 0 112px;opacity:0;pointer-events:none;transition:opacity .2s ease;
     user-select:none;-webkit-user-select:none;
     background:radial-gradient(1000px 620px at 50% 38%,#172337 0%,#070b12 58%,#04060a 100%)}
 #lb.on{opacity:1;pointer-events:auto}
 #lb img{max-width:100vw;max-height:calc(100vh - 164px);width:auto;height:auto;
         object-fit:contain;background:#0b0b0b;border-radius:0;box-shadow:none;
         cursor:zoom-in;transform-origin:center center;transition:transform .12s ease}
 #lb .cap{position:absolute;left:18px;right:18px;bottom:16px;height:68px;padding:0 18px;
          font-size:12px;color:#b6c4d6;border-radius:18px;
          background:linear-gradient(180deg,rgba(16,23,35,.9),rgba(10,15,24,.9));
          backdrop-filter:blur(20px) saturate(1.3);-webkit-backdrop-filter:blur(20px) saturate(1.3);
          border:1px solid rgba(148,163,184,.18);
          box-shadow:0 22px 54px -16px rgba(0,0,0,.78),inset 0 1px 0 rgba(255,255,255,.055)}
 /* 按钮组永远居中：左边那张图的编号/分辨率再长，也不带偏它 */
 #lb .cap .acts{position:absolute;left:50%;top:0;bottom:0;transform:translateX(-50%);
                display:flex;gap:8px;align-items:center}
 #lbIdx{position:absolute;left:20px;top:0;bottom:0;line-height:68px;max-width:calc(50% - 330px);
        min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#b9c7d8}
 #lb .cap .act{height:36px;padding:0 15px;border-radius:11px;cursor:pointer;white-space:nowrap;
                background:linear-gradient(135deg,var(--accent-deep),var(--accent));color:#fff;
                border:1px solid rgba(124,196,255,.55);
                font-family:inherit;font-size:12px;font-weight:600;line-height:1;
                box-shadow:0 9px 22px -11px rgba(47,111,232,.9);
                transition:background .18s,border-color .18s,color .18s,filter .18s,transform .15s,box-shadow .18s}
 #lb .cap .act:hover{filter:brightness(1.08)}
 #lb .cap .act:active{transform:scale(.97)}
 #lb .cap .act.ghost{background:rgba(255,255,255,.055);border-color:rgba(148,163,184,.17);
                color:#cfd9e6;box-shadow:none}
 #lb .cap .act.ghost:hover{background:rgba(255,255,255,.11);border-color:rgba(148,163,184,.3);color:#fff}
 #lb .cap #lbFav.on{background:linear-gradient(135deg,#e84d7a,#c93668);border-color:rgba(255,155,185,.7);
                color:#fff;box-shadow:0 9px 22px -10px rgba(232,77,122,.75)}
 #lb .cap #lbLib.on{background:linear-gradient(135deg,#2f86f5,#43a8ff);border-color:rgba(160,220,255,.75);
                color:#fff;box-shadow:0 9px 22px -10px rgba(47,134,245,.8)}
 #lb .cap #lbFav.on:hover,#lb .cap #lbLib.on:hover{filter:brightness(1.08)}
 #lb .cap .act.danger{background:linear-gradient(135deg,#c73b55,#9d2c43);border-color:rgba(255,130,150,.48);color:#fff;
                box-shadow:0 9px 22px -12px rgba(199,59,85,.7)}
 #lb .cap .act.danger:hover{filter:brightness(1.08)}
 #lb .cap .act[hidden]{display:none}
 #lb .cap .msg{position:absolute;right:20px;top:0;bottom:0;line-height:68px;
                max-width:calc(50% - 330px);overflow:hidden;text-overflow:ellipsis;
                white-space:nowrap;color:#8cc4ff;font-size:12px}
 #lb .nav,#lb .x{position:absolute;opacity:0;z-index:2;color:#eef4fb;cursor:pointer;
                background:rgba(14,20,31,.74);border:1px solid rgba(148,163,184,.2);
                backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
                box-shadow:0 14px 34px -14px rgba(0,0,0,.8);
                display:flex;align-items:center;justify-content:center;font-family:inherit;line-height:1;
                transition:opacity .2s ease,background .2s,border-color .2s,color .2s,box-shadow .2s}
 #lb:hover .nav,#lb:hover .x,#lb.navon .nav,#lb.navon .x{opacity:1}
 #lb .nav{top:50%;transform:translateY(-50%);width:52px;height:92px;font-size:28px;border-radius:16px}
 #lb .nav:hover{background:rgba(47,84,140,.94);border-color:rgba(124,196,255,.6);color:#fff;
                box-shadow:0 14px 36px -12px rgba(47,111,232,.7)}
 #lb .prev{left:20px}
 #lb .next{right:20px}
 #lb .x{top:18px;right:18px;width:42px;height:42px;font-size:22px;border-radius:14px}
 #lb .x:hover{background:rgba(132,34,52,.92);border-color:rgba(255,110,130,.58);color:#fff}
 #lb .nav:disabled{opacity:0;pointer-events:none}
 /* 双击放大到原始像素：图片不再被 max-width/height 压着，用 transform 拖动 */
 #lb.zoom img{cursor:grab;max-width:none;max-height:none;transition:none}
 #lb.zoom img.dragging{cursor:grabbing}
 #lb .zoomhint{position:absolute;top:18px;left:18px;z-index:2;padding:7px 12px;border-radius:999px;
                font-size:11.5px;color:#a9ccff;background:rgba(13,20,32,.7);
                border:1px solid rgba(148,163,184,.14);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
                opacity:0;transition:opacity .2s ease;pointer-events:none}
 #lb:hover .zoomhint,#lb.zoom .zoomhint{opacity:1}

 /* toast / 确认框 */
 #toast{position:fixed;right:22px;bottom:22px;z-index:320;max-width:min(420px,calc(100vw - 44px));
        background:linear-gradient(180deg,rgba(23,38,62,.97),rgba(14,25,42,.97));color:#f2f7ff;
        border:1px solid rgba(124,196,255,.34);border-radius:12px;padding:10px 15px;
        font-size:12.5px;font-weight:500;line-height:1.5;
        box-shadow:0 18px 44px -14px rgba(0,0,0,.8),0 0 26px -13px rgba(91,157,255,.55);
        opacity:0;transform:translateY(10px) scale(.98);transition:opacity .2s,transform .2s;
        pointer-events:none}
 #toast.on{opacity:1;transform:none}
 /* 确认框必须压在本地图库面板（#sources z-index:210）之上，否则点“移除”时确认框会被挡住，
    点击会穿透到面板下面的行/按钮。 */
 #cf{position:fixed;inset:0;z-index:400;display:none;align-items:center;justify-content:center;
     padding:20px;background:rgba(3,6,10,.74);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
 #cf.on{display:flex}
 #cf .box{width:min(460px,92vw);padding:22px 22px 18px;border-radius:18px;
          background:linear-gradient(180deg,rgba(22,30,44,.985),rgba(13,19,29,.985));
          border:1px solid rgba(148,163,184,.2);
          box-shadow:0 32px 84px rgba(0,0,0,.72),inset 0 1px 0 rgba(255,255,255,.055)}
 #cf .msg{font-size:14px;line-height:1.7;color:#e7eef7;margin-bottom:20px;word-break:break-word}
 #cf .row{display:flex;gap:10px;justify-content:flex-end}
 #cf button{height:36px;padding:0 18px;border-radius:10px;border:1px solid var(--line);
            background:rgba(255,255,255,.055);color:#dce6f3;font-family:inherit;font-size:13px;
            font-weight:600;cursor:pointer;transition:background .18s,border-color .18s,color .18s,filter .18s}
 #cf button:hover{background:rgba(255,255,255,.1);color:#fff}
 #cf button.danger{background:linear-gradient(135deg,#d9435d,#b42f49);border-color:rgba(255,130,150,.5);
            color:#fff;box-shadow:0 10px 24px -12px rgba(217,67,93,.75)}
 #cf button.danger:hover{filter:brightness(1.08)}

 /* ---- 收藏夹 / 轮放库：整屏浮层 ---- */
 #fav,#lib{position:fixed;inset:0;z-index:90;display:none;flex-direction:column;padding:14px 18px 0;
       background:
         radial-gradient(1000px 600px at 12% -8%,rgba(74,134,216,.20) 0%,rgba(74,134,216,0) 62%),
         radial-gradient(900px 560px at 96% 4%,rgba(130,94,246,.14) 0%,rgba(130,94,246,0) 64%),
         linear-gradient(180deg,#0a0f18,#070a10)}
 #fav.on,#lib.on{display:flex}
 #fav .head,#lib .head{flex:0 0 auto;display:flex;align-items:center;gap:10px;padding:12px 16px;
       font-size:13px;color:var(--ink-2);border:1px solid rgba(148,163,184,.16);border-radius:18px;
       background:linear-gradient(180deg,rgba(18,25,38,.88),rgba(11,16,25,.84));
       backdrop-filter:blur(22px) saturate(1.35);-webkit-backdrop-filter:blur(22px) saturate(1.35);
       box-shadow:0 18px 48px -24px rgba(0,0,0,.95),inset 0 1px 0 rgba(255,255,255,.05)}
 #fav .head b,#lib .head b{display:flex;align-items:center;gap:8px;font-size:15px;font-weight:700;
       color:#f6f9fd;white-space:nowrap}
 #fav .head b::before,#lib .head b::before{content:"";width:9px;height:9px;border-radius:50%;flex:0 0 auto;
       background:linear-gradient(135deg,var(--accent-2),var(--violet));box-shadow:0 0 16px rgba(91,157,255,.8)}
 #fav .head b::before{background:linear-gradient(135deg,#ffa0bd,#ff5c8a);box-shadow:0 0 16px rgba(255,111,156,.75)}
 #fav .head .grow,#lib .head .grow{flex:1 1 auto;min-width:0;color:#8796ab;font-size:11.5px;line-height:1.45;
       overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 #fav .grid2,#lib .grid2{flex:1;min-height:0;padding:18px 2px 34px;overflow:auto;overscroll-behavior:contain;display:grid;align-content:start;
       grid-template-columns:repeat(auto-fill,minmax(214px,1fr));gap:16px}
 #fav .item,#lib .item{position:relative;background:linear-gradient(180deg,var(--card-2),var(--card));
       border:1px solid rgba(255,255,255,.075);border-radius:14px;overflow:hidden;
       box-shadow:0 10px 28px -22px rgba(0,0,0,.95);
       transition:transform .35s var(--ease),border-color .28s,box-shadow .35s var(--ease)}
 #fav .item:hover,#lib .item:hover{transform:translateY(-3px);border-color:rgba(124,196,255,.32);
       box-shadow:0 22px 46px -22px rgba(0,0,0,.95),0 0 32px -20px rgba(91,157,255,.6)}
 #fav .item img,#lib .item img{width:100%;height:196px;object-fit:cover;display:block;cursor:zoom-in;
       transition:transform .55s var(--ease-out)}
 #fav .item:hover img,#lib .item:hover img{transform:scale(1.055)}
 #fav .item .del,#lib .item .del{position:absolute;top:8px;right:8px;width:28px;height:28px;padding:0;
       border-radius:10px;background:rgba(9,13,21,.76);color:#fff;border:1px solid rgba(255,255,255,.16);
       cursor:pointer;font-size:12px;line-height:1;display:flex;align-items:center;justify-content:center;
       box-shadow:0 6px 16px -8px rgba(0,0,0,.75);transition:background .18s,border-color .18s,transform .18s}
 #fav .item .del:hover,#lib .item .del:hover{background:rgba(142,34,51,.96);border-color:rgba(255,110,125,.65);transform:scale(1.06)}
 #fav .item .no,#lib .item .no{position:absolute;left:8px;top:8px;min-width:24px;text-align:center;
       background:rgba(9,13,21,.76);color:#d3dfee;font-size:11px;font-weight:600;padding:3px 8px;border-radius:8px;
       border:1px solid rgba(255,255,255,.12)}
 #fav .item.cur,#lib .item.cur{outline:2px solid rgba(124,196,255,.85);outline-offset:-2px}
 #fav .empty,#lib .empty{grid-column:1/-1;padding:72px 20px;color:#8d9bb0;font-size:14px;line-height:1.8;text-align:center;
       border:1px dashed rgba(148,163,184,.2);border-radius:16px;background:rgba(255,255,255,.025)}
 #fav button,#lib button{height:34px;display:inline-flex;align-items:center;justify-content:center;gap:5px;
       background:rgba(255,255,255,.055);color:#dce6f3;border:1px solid var(--line);border-radius:10px;
       padding:0 13px;font-family:inherit;font-size:12px;font-weight:600;line-height:1;white-space:nowrap;cursor:pointer;
       transition:background .18s,border-color .18s,color .18s,filter .18s}
 #fav button:hover,#lib button:hover{background:rgba(255,255,255,.1);border-color:var(--line-strong);color:#fff}
 #fav button.primary,#lib button.primary{background:linear-gradient(135deg,var(--accent-deep),var(--accent));
       border-color:rgba(124,196,255,.55);color:#fff;box-shadow:0 9px 22px -12px rgba(47,111,232,.9)}
 #fav button.primary:hover,#lib button.primary:hover{filter:brightness(1.08)}
 #fav button.running,#lib button.running,
 #fav button.danger,#lib button.danger{background:linear-gradient(135deg,#c73b55,#9d2c43);
       border-color:rgba(255,130,150,.48);color:#fff;box-shadow:0 9px 22px -12px rgba(199,59,85,.7)}
 #fav button.running:hover,#lib button.running:hover,
 #fav button.danger:hover,#lib button.danger:hover{filter:brightness(1.08)}
 /* 「每 X 秒」胶囊 */
 #fav .sec,#lib .sec{display:flex;align-items:center;gap:3px;height:34px;color:#93a1b6;font-size:12px;
       padding:0 10px;border:1px solid var(--line);border-radius:10px;background:rgba(255,255,255,.035);white-space:nowrap}
 #fav .sec input,#lib .sec input{width:48px;height:26px;background:transparent;color:#9fd0ff;border:none;
       font-family:inherit;font-size:14px;font-weight:700;text-align:center;padding:1px 0;
       font-variant-numeric:tabular-nums;border-radius:6px}
 #fav .sec input:focus,#lib .sec input:focus{outline:none;color:#fff;background:rgba(91,157,255,.14)}
 #fav .sec input::-webkit-outer-spin-button,#lib .sec input::-webkit-outer-spin-button,
 #fav .sec input::-webkit-inner-spin-button,#lib .sec input::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}

 /* 顶栏功能按钮 */
 .tbtn{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;gap:6px;height:36px;padding:0 12px;
    background:rgba(255,255,255,.045);color:var(--ink);border:1px solid var(--line);border-radius:11px;cursor:pointer;
    font-family:inherit;font-size:12.5px;font-weight:600;letter-spacing:.01em;white-space:nowrap;
    transition:background .18s,border-color .18s,color .18s,box-shadow .18s,transform .18s,filter .18s}
 .tbtn:hover{background:rgba(91,157,255,.12);border-color:rgba(124,196,255,.38);color:#fff;
    transform:translateY(-1px);box-shadow:0 8px 20px -14px rgba(91,157,255,.65)}
 .tbtn:active{transform:translateY(0)}
 .tbtn .cnt{min-width:22px;text-align:center;color:#ff9fbe;font-weight:700;font-size:11px;line-height:1.45;
    margin-left:1px;padding:1px 7px;border-radius:999px;background:rgba(255,111,156,.13);border:1px solid rgba(255,111,156,.18)}
 #libBtn .cnt{color:#9ecbff;background:rgba(91,157,255,.13);border-color:rgba(91,157,255,.2)}
 #playBtn{background:linear-gradient(135deg,rgba(47,111,232,.94),rgba(70,153,255,.94));
    border-color:rgba(124,196,255,.45);color:#fff;box-shadow:0 10px 24px -15px rgba(47,111,232,.9)}
 #playBtn:hover{background:linear-gradient(135deg,rgba(57,125,247,.98),rgba(87,168,255,.98));
    border-color:rgba(160,215,255,.65);filter:brightness(1.03)}
 #playBtn.running{background:linear-gradient(135deg,#c73b55,#9d2c43);border-color:rgba(255,130,150,.5);
    box-shadow:0 10px 24px -15px rgba(199,59,85,.8);filter:none}
 #playBtn.running:hover{filter:brightness(1.08)}

 /* ---- 语言：两套文案都写在 HTML 里，靠 html[lang] 只显示其中一套 ----
    不用 JS 替换文本，页面首帧就是对的，也不会因为脚本报错导致界面缺字。 */
 html[lang="en"] .zh,html[lang="zh-CN"] .en{display:none!important}
 .langbtn{flex:0 0 auto;height:34px;padding:0 10px;background:transparent;color:var(--muted-2);
    border:1px solid var(--line);border-radius:10px;cursor:pointer;font-family:inherit;font-size:11.5px;
    font-weight:600;white-space:nowrap;transition:background .18s,border-color .18s,color .18s}
 .langbtn:hover{border-color:rgba(124,196,255,.42);background:rgba(91,157,255,.1);color:#fff}

 /* ---- 本地图库管理 ---- */
 #srcBtn{background:rgba(91,157,255,.08);border-color:rgba(91,157,255,.24);color:#cfe5ff}
 #srcBtn:hover{background:rgba(91,157,255,.16);border-color:rgba(124,196,255,.45)}
 #sources{position:fixed;inset:0;z-index:210;display:none;align-items:center;justify-content:center;
       padding:22px;background:rgba(3,6,10,.76);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
 #sources.on{display:flex}
 #sources .box{width:min(780px,95vw);max-height:min(88vh,780px);display:flex;flex-direction:column;overflow:hidden;
       border-radius:20px;background:linear-gradient(180deg,rgba(22,30,44,.985),rgba(13,19,29,.985));
       border:1px solid rgba(148,163,184,.2);
       box-shadow:0 34px 90px rgba(0,0,0,.76),inset 0 1px 0 rgba(255,255,255,.055)}
 #sources .head{flex:0 0 auto;display:flex;align-items:flex-start;gap:12px;padding:20px 22px 15px;
       border-bottom:1px solid var(--line)}
 #sources .head .ttl{flex:1;min-width:0}
 #sources .head h2{margin:0 0 5px;display:flex;align-items:center;gap:8px;font-size:16px;font-weight:700;color:#f6f9fd}
 #sources .head h2::before{content:"";flex:0 0 auto;width:9px;height:9px;border-radius:50%;
       background:linear-gradient(135deg,var(--accent-2),var(--violet));box-shadow:0 0 16px rgba(91,157,255,.82)}
 #sources .head p{margin:0;color:#8d9bb0;font-size:12px;line-height:1.65}
 #sources .head .x{flex:0 0 auto;width:34px;height:34px;padding:0;border-radius:11px;cursor:pointer;
       background:rgba(255,255,255,.055);border:1px solid var(--line);color:#dce6f3;
       font-family:inherit;font-size:18px;line-height:1;transition:background .18s,border-color .18s,color .18s}
 #sources .head .x:hover{background:rgba(142,34,51,.9);border-color:rgba(255,110,125,.55);color:#fff}
 #srcList{flex:1;min-height:90px;overflow:auto;padding:14px 18px;display:flex;flex-direction:column;gap:9px}
 .srcrow{display:flex;align-items:center;gap:12px;padding:11px 13px;border-radius:13px;
       border:1px solid var(--line);background:rgba(255,255,255,.03);transition:border-color .2s,background .2s}
 .srcrow.active{border-color:rgba(124,196,255,.42);background:rgba(91,157,255,.09);
       box-shadow:0 0 28px -18px rgba(91,157,255,.65)}
 .srcrow .meta{flex:1;min-width:0}
 .srcrow .name{display:flex;align-items:center;gap:7px;min-width:0;color:#f0f5fc;font-size:13.5px;font-weight:650}
 .srcrow .name .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .srcrow .badge{flex:0 0 auto;font-size:10.5px;font-weight:600;line-height:1.4;padding:2px 7px;border-radius:999px;
       border:1px solid transparent;white-space:nowrap}
 .srcrow .badge.cur{color:#cfe6ff;background:rgba(91,157,255,.16);border-color:rgba(91,157,255,.28)}
 .srcrow .badge.builtin{color:#aebbd0;background:rgba(255,255,255,.055);border-color:rgba(255,255,255,.08)}
 .srcrow .badge.missing{color:#ffb2c1;background:rgba(199,59,85,.16);border-color:rgba(255,130,150,.28)}
 .srcrow .path{margin-top:2px;color:#7f8ea3;font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
       font-family:"Cascadia Mono",Consolas,monospace}
 .srcrow .acts{flex:0 0 auto;display:flex;align-items:center;justify-content:flex-end;gap:6px;flex-wrap:wrap}
 .srcrow button{height:32px;padding:0 11px;border-radius:9px;border:1px solid var(--line);
       background:rgba(255,255,255,.055);color:#dce6f3;font-family:inherit;font-size:11.5px;font-weight:600;
       line-height:1;white-space:nowrap;cursor:pointer;transition:background .18s,border-color .18s,color .18s,filter .18s}
 .srcrow button:hover{background:rgba(255,255,255,.1);border-color:var(--line-strong);color:#fff}
 .srcrow button.primary{background:linear-gradient(135deg,var(--accent-deep),var(--accent));
       border-color:rgba(124,196,255,.55);color:#fff;box-shadow:0 8px 18px -11px rgba(47,111,232,.9)}
 .srcrow button.primary:hover{filter:brightness(1.08)}
 .srcrow button.remove{color:#ffb3c1;border-color:rgba(255,111,156,.24);background:rgba(199,59,85,.08)}
 .srcrow button.remove:hover{color:#fff;background:rgba(173,47,70,.72);border-color:rgba(255,130,150,.5)}
 .srcrow button:disabled{opacity:.42;cursor:default;pointer-events:none}
 #srcAdd{flex:0 0 auto;padding:14px 18px 17px;border-top:1px solid var(--line);background:rgba(5,9,15,.24)}
 #srcAdd .lbl{display:flex;align-items:baseline;justify-content:space-between;gap:10px;flex-wrap:wrap;
       margin-bottom:8px;color:#dbe6f4;font-size:12px;font-weight:650}
  #srcAdd .lbl small{color:#7f8ea3;font-size:11px;font-weight:400}
  #srcForm{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,.8fr) auto;gap:8px;align-items:center}
  .srcfield{display:flex;align-items:center;gap:6px;min-width:0}
  .srcfield input{flex:1 1 0%;width:auto;min-width:0}
  #srcPickBtn{flex:0 0 auto;width:36px;height:36px;padding:0;display:inline-flex;align-items:center;justify-content:center;
        border-radius:10px;border:1px solid rgba(124,196,255,.3);background:rgba(91,157,255,.1);color:#b9d8ff;
        cursor:pointer;transition:background .18s,border-color .18s,color .18s}
  #srcPickBtn:hover{background:rgba(91,157,255,.22);border-color:rgba(124,196,255,.62);color:#fff}
  #srcPickBtn:active{background:rgba(91,157,255,.3)}
  #srcPickBtn:disabled{opacity:.5;cursor:default;filter:none}
  #srcPickBtn svg{display:block;width:18px;height:18px;pointer-events:none}
  #sources input{width:100%;min-width:0;height:36px;padding:0 12px;border-radius:10px;outline:none;
       border:1px solid var(--line);background:rgba(255,255,255,.045);color:#eef3fa;
       font-family:inherit;font-size:12.5px;transition:border-color .2s,background .2s,box-shadow .2s}
 #sources input:focus{border-color:rgba(124,196,255,.55);background:rgba(91,157,255,.08);
       box-shadow:0 0 0 3px rgba(91,157,255,.1)}
 #sources input::placeholder{color:#6f7e92}
 #srcAddBtn{height:36px;padding:0 15px;border-radius:10px;border:1px solid rgba(124,196,255,.55);
       background:linear-gradient(135deg,var(--accent-deep),var(--accent));color:#fff;
       font-family:inherit;font-size:12.5px;font-weight:650;line-height:1;white-space:nowrap;cursor:pointer;
       box-shadow:0 9px 22px -12px rgba(47,111,232,.9);transition:filter .18s}
 #srcAddBtn:hover{filter:brightness(1.08)}
 #srcAddBtn:disabled{opacity:.58;cursor:default;filter:none}
 #srcStatus{min-height:17px;margin-top:7px;color:#8fa0b6;font-size:11.5px;line-height:1.5}
 #srcStatus.err{color:#ff9bb0}

 /* 窄窗口：收起提示文案，保持顶栏一条；再窄就换行 */
 @media (max-width:1240px){
   h1{display:none}
   .bar{gap:8px}
   .pick>button{min-width:180px}
   #favTip,#libTip{display:none}
 }
 @media (max-width:940px){
   body{padding:0 12px 28px}
   .bar{top:8px;flex-wrap:wrap;padding:9px 10px;gap:8px;border-radius:15px}
   .pick{flex:1 1 190px}
   .pick>button{width:100%;max-width:none}
   .hint{margin-left:0}
   #lb{padding:42px 0 96px}
   #lb img{max-height:calc(100vh - 140px)}
   #lb .cap{left:8px;right:8px;bottom:8px;height:62px;padding:0 12px;border-radius:15px}
   #lbIdx,#lb .cap .msg{display:none}
   #lb .cap .acts{left:0;right:0;transform:none;justify-content:center;gap:6px;overflow:auto;padding:0 6px}
   #lb .cap .act{padding:0 11px}
   #lb .zoomhint{display:none}
   #fav,#lib{padding:10px 10px 0}
   #fav .head,#lib .head{flex-wrap:wrap;padding:11px 13px;gap:8px}
   #fav .grid2,#lib .grid2{padding:14px 2px 28px;gap:12px}
   #sources{padding:10px}
   #sources .head{padding:16px 16px 12px}
   #srcList{padding:12px 12px}
   #srcAdd{padding:12px 12px 14px}
   #srcForm{grid-template-columns:1fr}
   .srcrow{flex-wrap:wrap;align-items:flex-start}
   .srcrow .acts{width:100%;justify-content:flex-start;padding-left:1px}
 }
 @media (hover:none){
   figure .heart,figure .libbtn,figure .kill{opacity:1;transform:none}
 }
 @media (prefers-reduced-motion:reduce){
   *,*::before,*::after{transition-duration:.01ms!important;animation-duration:.01ms!important;scroll-behavior:auto!important}
 }
</style>
<div class="bar">
  <h1>$title</h1>
  <button class="tbtn" id="srcBtn" type="button" data-t="localLibraries"><span class="en">▦ Local library</span><span class="zh">▦ 本地图库</span></button>
  <div class="pick" id="pick">
    <button id="pickBtn" type="button" aria-haspopup="tree" aria-expanded="false">All ($total)</button>
    <div id="menus"></div>
  </div>
  <span class="hint" id="stat"></span>
  <button class="tbtn" id="favBtn" type="button" data-t="favorites"><span class="en">♥ Favorites</span><span class="zh">♥ 收藏夹</span>
    <span class="cnt" id="favCount">0</span></button>
  <button class="tbtn" id="libBtn" type="button" data-t="slideshowLib"><span class="en">▤ Library</span><span class="zh">▤ 轮放库</span>
    <span class="cnt" id="libCount">0</span></button>
  <button class="tbtn" id="playBtn" type="button" data-t="slideshowPlay"><span class="en">▶ Slideshow</span><span class="zh">▶ 开始轮放</span></button>
  <button class="langbtn" id="langBtn" type="button">中 / EN</button>
</div>
<div class="grid masonry-init">$cards</div>
<div id="lb" aria-hidden="true">
  <button class="nav prev" id="lbPrev" type="button" data-t="prev">‹</button>
  <img id="lbImg" alt="">
  <button class="nav next" id="lbNext" type="button" data-t="next">›</button>
  <button class="x" id="lbX" type="button" data-t="close">×</button>
  <div class="zoomhint" id="lbHint"><span class="en">Double-click to zoom to 1:1 · drag to pan · double-click again to reset</span><span class="zh">双击放大到原始像素 · 拖动移动 · 再双击复原</span></div>
  <div class="cap"><span id="lbIdx"></span>
    <span class="acts">
    <button class="act" id="lbWall" type="button"><span class="en">Set as wallpaper</span><span class="zh">设为壁纸</span></button>
    <button class="act ghost" id="lbFav" type="button"><span class="en">♡ Favorite</span><span class="zh">♡ 收藏</span></button>
    <button class="act ghost" id="lbLib" type="button"><span class="en">▤ Add to library</span><span class="zh">▤ 加入轮放库</span></button>
    <button class="act ghost" id="lbReveal" type="button"><span class="en">Show in folder</span><span class="zh">打开位置</span></button>
    <button class="act ghost danger" id="lbDel" type="button"><span class="en">Delete</span><span class="zh">删除</span></button>
    </span>
    <span class="msg" id="lbMsg"></span>
  </div>
</div>
<div id="toast"></div>
<div id="cf" aria-hidden="true">
  <div class="box">
    <div class="msg" id="cfMsg"></div>
    <div class="row">
      <button id="cfNo" type="button"><span class="en">Cancel</span><span class="zh">取消</span></button>
      <button class="danger" id="cfOk" type="button"><span class="en">OK</span><span class="zh">确定</span></button>
    </div>
  </div>
</div>
<div id="sources" aria-hidden="true" role="dialog" aria-modal="true" aria-labelledby="srcTitle">
  <div class="box">
    <div class="head">
      <div class="ttl">
        <h2 id="srcTitle"><span class="en">Local libraries</span><span class="zh">本地图库</span></h2>
        <p><span class="en">Browse any folder of images with the same gallery. Adding or removing a library here never moves or deletes your files; thumbnails are cached in each folder's _thumbs directory.</span><span class="zh">把任意本地图片文件夹加入图库，使用同一套筛选、灯箱、收藏和轮放。在这里添加或移出图库不会移动、删除原文件；缩略图会缓存在各子目录的 _thumbs 里。</span></p>
      </div>
      <button class="x" id="srcClose" type="button" data-t="close" aria-label="关闭 / Close">×</button>
    </div>
    <div id="srcList"></div>
    <div id="srcAdd">
      <div class="lbl"><span><span class="en">Add a local folder</span><span class="zh">添加本地文件夹</span></span><small><span class="en">Paste a folder path, e.g. Pictures\Wallpapers (relative to the gallery folder), or copy one from Explorer</span><span class="zh">粘贴文件夹路径，例如 Pictures\Wallpapers（相对图库程序目录），也可从资源管理器复制</span></small></div>
      <form id="srcForm" autocomplete="off">
        <div class="srcfield">
          <input id="srcPath" type="text" placeholder="Pictures\Wallpapers" spellcheck="false" aria-label="文件夹路径 / Folder path">
          <button id="srcPickBtn" type="button" data-t="srcPickFolder" aria-label="选择文件夹 / Choose folder"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7.5A2.5 2.5 0 0 1 5.5 5h3.8l2 2h7.2A2.5 2.5 0 0 1 21 9.5v8A2.5 2.5 0 0 1 18.5 20h-13A2.5 2.5 0 0 1 3 17.5z"/></svg></button>
        </div>
        <input id="srcName" type="text" maxlength="80" placeholder="名称可选 / Name (optional)" spellcheck="false" aria-label="图库名称 / Library name">
        <button id="srcAddBtn" type="submit"><span class="en">Add &amp; open</span><span class="zh">添加并打开</span></button>
      </form>
      <div id="srcStatus"></div>
    </div>
  </div>
</div>
<div id="fav" aria-hidden="true">
  <div class="head">
    <b><span class="en">Favorites</span><span class="zh">收藏夹</span></b><span id="favTip" class="grow"><span class="en">（Click ♡ on a thumbnail to favorite it. Click an image to view it full screen; the × in its corner un-favorites it）</span><span class="zh">（图片右上角点 ♡ 收藏；点图 = 整屏看大图，右上角 × = 取消收藏）</span></span>
    <button class="danger" id="favClear" type="button"><span class="en">Clear</span><span class="zh">清空</span></button>
    <button id="favClose" type="button"><span class="en">Close</span><span class="zh">关闭</span></button>
  </div>
  <div class="grid2" id="favGrid"></div>
</div>
<div id="lib" aria-hidden="true">
  <div class="head">
    <b><span class="en">Slideshow library</span><span class="zh">轮放库</span></b><span id="libTip" class="grow"><span class="en">（Add images with the ▤ button on a thumbnail or “Add to library” in the full-screen view. These are the images the Windows slideshow plays; changes made while it is running take effect the next time you start it）</span><span class="zh">（缩略图右上角点 ▤，或在大图下面点「加入轮放库」；这几张就是 Windows 轮放的图。轮放运行中做的增删，下次开始时生效）</span></span>
    <label class="sec"><span class="en">every</span><span class="zh">每</span> <input id="libSec" type="number" min="1" max="86400" step="1" value="5"> <span class="en">s</span><span class="zh">秒</span></label>
    <button id="libImport" type="button"><span class="en">Import favorites</span><span class="zh">导入收藏夹</span></button>
    <button class="primary" id="libPlay" type="button"><span class="en">▶ Slideshow</span><span class="zh">▶ 开始轮放</span></button>
    <button class="danger" id="libClear" type="button"><span class="en">Clear</span><span class="zh">清空</span></button>
    <button id="libClose" type="button"><span class="en">Close</span><span class="zh">关闭</span></button>
  </div>
  <div class="grid2" id="libGrid"></div>
</div>
<script>window.__TREE__ = $data;</script>
<script>
(function () {
  var DATA = window.__TREE__;

  // ---- 国际化 ----
  // 静态文案（按钮、面板、提示）在 HTML 里同时写了 .en / .zh 两份，靠 CSS 的
  // html[lang] 只显示其中一套 —— 不依赖 JS，脚本出错也不会缺字。
  // 动态文案（toast / 确认框 / title）走下面这张表。
  // 选语言的顺序：localStorage → 浏览器语言 → 英文。
  var I18N = {
    en: {
      all: 'All',
      showing: 'Showing {0} / {1}',
      up: 'Level up (one step)',
      down: 'Level down (back to the level you just left)',
      favorites: 'Open favorites (full screen)',
      slideshowLib: 'Open the slideshow library (full screen)',
      slideshowPlay: 'Play the slideshow library on the Windows desktop',
      slideshowFav: 'Play favorites as a Windows slideshow',
      prev: 'Previous (←)',
      next: 'Next (→)',
      close: 'Close (Esc)',
      confirm: 'OK',
      unknown: 'unknown',
      noServer: 'Cannot reach the local service',
      selN: 'Selected {0}',
      expand: 'Expand',
      collapse: 'Collapse',
      secApplied: 'Interval set to {0}s — Windows slideshow updated',
      secRecorded: 'Saved {0}s — applies the next time the slideshow starts',
      secFail: 'Could not change the interval: ',
      favSaved: 'Favorite not saved: cannot reach the local service',
      unfaved: 'Removed from favorites',
      faved: 'Favorited ({0} total)',
      favEmpty: 'Favorites are empty: hover an image and click the ♡ in its top-right corner.',
      favRemoveAsk: 'Remove this image from favorites? (the file on disk is kept)',
      favRemove: 'Remove',
      slideStop: '■ Stop',
      slideStart: '▶ Slideshow',
      slideNeedServe: 'The slideshow only works when the page is opened via run-serve.exe',
      slideNeedFav: 'Favorites are empty — favorite a few images first',
      slideNeedLib: 'The slideshow library is empty — add a few images to it first',
      slideStarted: 'Handed to the Windows slideshow (every {0}s). It keeps running after you close this program.',
      slideStopped: 'Slideshow stopped; the wallpaper stays on the current image',
      startFail: 'Could not start: ',
      stopFail: 'Could not stop: ',
      migrated: 'Imported your old slideshow list into the slideshow library',
      clearAsk: 'Clear all favorites? This only un-favorites them; the image files are kept.',
      clear: 'Clear',
      cleared: 'Favorites cleared',
      deleteNeedServe: 'Delete (moves the original to the Windows Recycle Bin)',
      deleteAsk: 'Move this image to the Recycle Bin? It will be removed from the gallery, favorites and slideshow library; you can restore it from the Windows Recycle Bin.',
      del: 'Delete',
      deleting: 'Moving to the Recycle Bin…',
      deleteFail: 'Could not move to the Recycle Bin: ',
      deleted: 'Moved to the Recycle Bin ({0} images remain)',
      favToggle: 'Favorite / un-favorite',
      favOn: '♥ Favorited',
      favOff: '♡ Favorite',
      unfavTitle: 'Remove from favorites',
      libEmpty: 'The slideshow library is empty: hover an image and click the ▤ in its top-right corner, '
              + 'or open an image and click “Add to library”.',
      libAdded: 'Added to the slideshow library ({0} total)',
      libRemoved: 'Removed from the slideshow library',
      libRemoveAsk: 'Remove this image from the slideshow library? (the file and the favorite stay)',
      libOn: '▤ In library',
      libOff: '▤ Add to library',
      libToggle: 'Add to the slideshow library',
      libUnaddTitle: 'Remove from the slideshow library',
      libCleared: 'Slideshow library cleared',
      libClearAsk: 'Clear the slideshow library? The image files and your favorites are kept.',
      libImported: 'Imported {0} images from favorites',
      libImportAsk: 'Copy all favorites into the slideshow library? Duplicates are skipped.',
      libImport: 'Import favorites',
      revealed: 'Revealed in Explorer',
      wallpapering: 'Setting wallpaper…',
      wallpaperFail: 'Failed: ',
      wallpaperOk: 'Wallpaper updated ✔',
      wallpaperOkStop: 'Wallpaper updated ✔ (slideshow stopped)',
      needServe: 'Only available when the page is opened via run-serve.exe',
      openFull: 'Open full screen (paging stays within this list)',
      localLibraries: 'Open local libraries and add local folders',
      srcBuiltinName: 'Default library',
      srcCurrent: 'Current',
      srcBuiltin: 'Built-in',
      srcMissing: 'Folder missing',
      srcOpen: 'Open',
      srcRescan: 'Rescan',
      srcRemove: 'Remove',
      srcOpening: 'Opening library…',
      srcScanning: 'Scanning folder and generating thumbnails…',
      srcScanningProgress: 'Generating thumbnails… {0} / {1}',
      srcIndexing: 'Building the gallery index…',
      srcNeedPath: 'Enter a local folder path first',
      srcPickFolder: 'Choose a local folder (opens Explorer)',
      srcPicking: 'Choose an image folder in the folder window…',
      srcPicked: 'Folder path filled in — click "Add & open" to add it to the library',
      srcPickFail: 'Could not choose a folder: ',
      srcSaveFail: 'Could not add library: ',
      srcAdded: 'Added "{0}" — {1} image(s)',
      srcExists: 'Folder already in the list — refreshed "{0}" ({1} image(s))',
      srcRescanned: 'Rescanned "{0}" — {1} image(s)',
      srcRemoved: 'Removed "{0}" from the list; files are untouched',
      srcRemoveAsk: 'Remove "{0}" from the library list? The folder and its images are kept untouched.',
      srcNeedRestart: 'The local gallery service is still an old version. Close and reopen run-serve.exe, then refresh this page.'
    },
    zh: {
      all: '全部',
      showing: '显示 {0} / {1} 张',
      up: '上一层 (退一格)',
      down: '下一层 (回到刚才退出的那层)',
      favorites: '打开收藏夹（整屏看收藏的图）',
      slideshowLib: '打开轮放库（整屏看轮放库里的图）',
      slideshowPlay: '在 Windows 桌面上轮放轮放库里的图片',
      slideshowFav: '用 Windows 幻灯片放映收藏夹里的图片',
      prev: '上一张 (←)',
      next: '下一张 (→)',
      close: '关闭 (Esc)',
      confirm: '确定',
      unknown: '未知',
      noServer: '连不上本地服务',
      selN: '已选 {0} 项',
      expand: '展开',
      collapse: '收起',
      secApplied: '轮放周期已改成 {0} 秒，Windows 已同步',
      secRecorded: '已记下 {0} 秒，下次开始轮放时生效',
      secFail: '改周期失败：',
      favSaved: '收藏没存上：连不上本地服务',
      unfaved: '已取消收藏',
      faved: '已收藏（共 {0} 张）',
      favEmpty: '收藏夹是空的：鼠标放到图片上，点右上角的 ♡ 就收藏了。',
      favRemoveAsk: '把这张从收藏夹移除？（不会删除本地文件）',
      favRemove: '移除',
      slideStop: '■ 停止轮放',
      slideStart: '▶ 开始轮放',
      slideNeedServe: '轮放要用 run-serve.exe 打开页面才能用',
      slideNeedFav: '收藏夹是空的，先收藏几张',
      slideNeedLib: '轮放库是空的，先往里加几张图',
      slideStarted: '已交给 Windows 幻灯片放映（每 {0} 秒）：关掉本程序也会继续换',
      slideStopped: '轮放已停止，壁纸停在当前这张',
      startFail: '启动失败：',
      stopFail: '停止失败：',
      migrated: '已把原来的轮放列表搬进轮放库',
      clearAsk: '清空收藏夹？只是取消收藏，图片不会被删除。',
      clear: '清空',
      cleared: '收藏夹已清空',
      deleteNeedServe: '删除（移入 Windows 回收站，可从回收站还原）',
      deleteAsk: '把这张图片移入回收站？它会从图库、收藏夹和轮放库中移除，之后可以从 Windows 回收站还原。',
      del: '删除',
      deleting: '正在移入回收站…',
      deleteFail: '移入回收站失败：',
      deleted: '已移入回收站（图库剩 {0} 张）',
      favToggle: '收藏 / 取消收藏',
      favOn: '♥ 已收藏',
      favOff: '♡ 收藏',
      unfavTitle: '取消收藏',
      libEmpty: '轮放库是空的：鼠标放到图片上，点右上角的 ▤；或者打开大图点「加入轮放库」。',
      libAdded: '已加入轮放库（共 {0} 张）',
      libRemoved: '已从轮放库移出',
      libRemoveAsk: '把这张从轮放库移出？（本地文件和收藏都不会动）',
      libOn: '▤ 已在轮放库中',
      libOff: '▤ 加入轮放库',
      libToggle: '加入轮放库',
      libUnaddTitle: '从轮放库移出',
      libCleared: '轮放库已清空',
      libClearAsk: '清空轮放库？图片文件和收藏都不会动。',
      libImported: '已从收藏夹导入 {0} 张',
      libImportAsk: '把收藏夹里的图全部加进轮放库？重复的会跳过。',
      libImport: '导入收藏夹',
      revealed: '已在资源管理器里定位',
      wallpapering: '正在设置壁纸…',
      wallpaperFail: '失败：',
      wallpaperOk: '壁纸已更新 ✔',
      wallpaperOkStop: '壁纸已更新 ✔（轮放已停止）',
      needServe: '要用 run-serve.exe 打开页面才能用',
      openFull: '点开整屏看大图（翻页只在这个列表里）',
      localLibraries: '打开本地图库，添加本地图片文件夹',
      srcBuiltinName: '默认图库',
      srcCurrent: '当前',
      srcBuiltin: '内置',
      srcMissing: '文件夹不存在',
      srcOpen: '打开',
      srcRescan: '重新扫描',
      srcRemove: '移除',
      srcOpening: '正在打开图库…',
      srcScanning: '正在扫描文件夹并生成缩略图…',
      srcScanningProgress: '正在生成缩略图… {0} / {1}',
      srcIndexing: '正在生成图库索引…',
      srcNeedPath: '请先填写本地文件夹路径',
      srcPickFolder: '选择本地文件夹（打开资源管理器）',
      srcPicking: '请在文件夹选择窗口中选择图片文件夹…',
      srcPicked: '已填入文件夹路径，点击「添加并打开」即可加入图库',
      srcPickFail: '选择文件夹失败：',
      srcSaveFail: '添加图库失败：',
      srcAdded: '已添加「{0}」—— {1} 张图',
      srcExists: '该文件夹已在列表里，已刷新「{0}」（{1} 张图）',
      srcRescanned: '已重新扫描「{0}」—— {1} 张图',
      srcRemoved: '已从列表移除「{0}」，原文件未删除',
      srcRemoveAsk: '把「{0}」从图库列表移除？（不会删除文件夹和图片）',
      srcNeedRestart: '本地图库服务还是旧版本：请关闭并重新打开 run-serve.exe，然后刷新页面'
    }
  };
  var LANG = (function () {
    try {
      var saved = localStorage.getItem('wdl_lang');
      if (saved === 'en' || saved === 'zh-CN') return saved;
    } catch (e) { /* 隐私模式下 localStorage 会抛，忽略 */ }
    return String(navigator.language || 'en').toLowerCase().indexOf('zh') === 0 ? 'zh-CN' : 'en';
  })();

  function T(key, args) {
    var pack = I18N[LANG === 'en' ? 'en' : 'zh'] || I18N.en;
    var s = pack[key];
    if (s == null) s = I18N.en[key];
    if (s == null) return key;
    if (args) {
      for (var i = 0; i < args.length; i++) s = s.split('{' + i + '}').join(args[i]);
    }
    return s;
  }

  var pick = document.getElementById('pick');
  var menus = document.getElementById('menus');
  var btn = document.getElementById('pickBtn');
  var stat = document.getElementById('stat');

  // 每次打开页面把图片顺序打乱一次（洗牌）；之后切分类 / 筛选都保持这个顺序。
  // 绝对定位后视觉顺序由 figures 数组的摆位决定，不再搬动 1951 个 DOM 节点。
  var cardsGrid = document.querySelector('.grid');
  var figures = cardsGrid ? Array.prototype.slice.call(cardsGrid.querySelectorAll('figure')) : [];
  (function shuffleOnce() {
    for (var i = figures.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var tmp = figures[i];
      figures[i] = figures[j];
      figures[j] = tmp;
    }
  })();
  var ROOT_ITEMS = [{l: T('all'), v: '', n: DATA.total}].concat(DATA.nodes);

  // ---- 瀑布流布局：按最短列绝对定位 + 首屏后分批显示 ----
  // 页面初版 HTML 里 1951 个 figure 都先被 .masonry-init 隐藏；脚本按估算高度
  // （缩略图比例 * 列宽 + 固定 caption 高度）算好每张卡的 left/top/width/height，
  // 只先放行最上面的 40 张，其余每帧放 40 张。每张卡都是绝对定位，新增/显示
  // 一张只排自己；缩略图加载、悬停按钮创建也都不再触发整面瀑布流重排。
  var MASONRY_GAP = 16, MASONRY_MIN = 252, MASONRY_FIRST = 40, MASONRY_STEP = 40;
  var masonryQueue = [], masonryFrame = 0, masonryReady = false;

  function masonryLayout() {
    if (!cardsGrid) return;
    var W = cardsGrid.clientWidth;
    if (!W) return;
    var cols = Math.max(1, Math.floor((W + MASONRY_GAP) / (MASONRY_MIN + MASONRY_GAP)));
    var colW = (W - MASONRY_GAP * (cols - 1)) / cols;
    var heights = [];
    for (var c = 0; c < cols; c++) heights.push(0);
    for (var i = 0; i < figures.length; i++) {
      var f = figures[i];
      if (f.style.display === 'none') continue;       // 被筛选隐藏的卡不占位
      var rw = f._rw, rh = f._rh;
      if (!rw || !rh) {
        var t = f.querySelector('.thumb');
        var m = /aspect-ratio:\s*([0-9.]+)\s*\/\s*([0-9.]+)/.exec(t ? (t.getAttribute('style') || '') : '');
        rw = m ? parseFloat(m[1]) : 16;
        rh = m ? parseFloat(m[2]) : 9;
        if (!(rw > 0) || !(rh > 0)) { rw = 16; rh = 9; }
        f._rw = rw; f._rh = rh;
      }
      // 列宽 - 左右边框 = 缩略图宽；caption 两行 + padding + 边框 ≈ 58.5px
      var est = (colW - 2) * rh / rw + 58.5;
      var best = 0;
      for (var j = 1; j < cols; j++) if (heights[j] < heights[best]) best = j;
      var y = heights[best];
      f.style.width = colW + 'px';
      f.style.height = est + 'px';
      f.style.left = (best * (colW + MASONRY_GAP)) + 'px';
      f.style.top = y + 'px';
      f._mTop = y;
      f._mH = est;
      heights[best] = y + est + MASONRY_GAP;
    }
    cardsGrid.style.height = Math.max(0, Math.max.apply(null, heights) - MASONRY_GAP) + 'px';
  }

  function masonryByTop(a, b) {
    return (a._mTop - b._mTop) || ((parseFloat(a.style.left) || 0) - (parseFloat(b.style.left) || 0));
  }

  function masonryCollectQueue() {
    masonryQueue = [];
    for (var i = 0; i < figures.length; i++) {
      var f = figures[i];
      if (f.classList.contains('defer') && f.style.display !== 'none') masonryQueue.push(f);
    }
    masonryQueue.sort(masonryByTop);
  }

  function masonryExposeNearViewport() {
    if (!masonryReady) return false;
    var sy = window.pageYOffset || document.documentElement.scrollTop || 0;
    var vh = window.innerHeight || document.documentElement.clientHeight || 0;
    var limit = sy + vh + 800;
    var changed = false;
    for (var i = 0; i < figures.length; i++) {
      var f = figures[i];
      if (f.classList.contains('defer') && f.style.display !== 'none' && f._mTop < limit) {
        f.classList.remove('defer');
        changed = true;
      }
    }
    return changed;
  }

  function masonryRevealTick() {
    masonryFrame = 0;
    var n = 0;
    while (masonryQueue.length && n < MASONRY_STEP) {
      var f = masonryQueue.shift();
      if (f.isConnected !== false && f.classList.contains('defer') && f.style.display !== 'none') {
        f.classList.remove('defer');
        n++;
      }
    }
    if (n && typeof refreshThumbs === 'function') refreshThumbs(true);
    if (masonryQueue.length) masonryFrame = window.requestAnimationFrame(masonryRevealTick);
  }

  function masonryScheduleReveal() {
    if (!masonryFrame && masonryQueue.length && window.requestAnimationFrame) {
      masonryFrame = window.requestAnimationFrame(masonryRevealTick);
    }
  }

  var masonryRepack = false;

  function masonryAfterVisibilityChange() {
    if (!masonryReady) return;
    masonryRepack = false;
    masonryLayout();
    masonryExposeNearViewport();
    masonryCollectQueue();
    masonryScheduleReveal();
    if (typeof refreshThumbs === 'function') refreshThumbs(true);
  }

  function initMasonry() {
    if (!cardsGrid) return;
    // 此刻 .masonry-init 让所有 figure display:none；先让首帧把顶栏画出来，
    // 再在下一轮任务里定位卡片，避免解析/布局全挤在打开窗口后的第一个长任务里。
    masonryLayout();
    for (var i = 0; i < figures.length; i++) {
      if (i < MASONRY_FIRST) figures[i].classList.remove('defer');
      else figures[i].classList.add('defer');
    }
    cardsGrid.classList.remove('masonry-init');
    masonryReady = true;
    masonryCollectQueue();
    masonryScheduleReveal();
    if (typeof refreshThumbs === 'function') refreshThumbs(true);
    var timer = 0;
    window.addEventListener('resize', function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        masonryLayout();
        if (typeof refreshThumbs === 'function') refreshThumbs(true);
      }, 120);
    }, {passive: true});
  }
  if (cardsGrid) {
    if (window.requestAnimationFrame) {
      window.requestAnimationFrame(function () { setTimeout(initMasonry, 0); });
    } else {
      setTimeout(initMasonry, 0);
    }
  }

  // ---- 缩略图内存：只保留视野附近的卡片，滚出很远的释放位图 ----
  // 以前给每张图挂两个 IntersectionObserver（1952 张 = 3904 个观察目标）。
  // 鼠标划过卡片触发样式/布局更新时，浏览器每帧都要重新求交这几千个目标，
  // 实测一次移动会卡 60~90ms。这里改成缓存每张图的文档位置，滚动时只做
  // 一次线性比较，并把加载/卸载分成小批写回 DOM，避免长任务阻塞鼠标事件。
  // 真实缩略图放 .thumb 的 background-image 而不是 <img src>：后者每次改
  // src 都会让整张多列瀑布流重新布局（~30ms），滚动时怎么分批都还是会顿。
  // 两个缓冲阈值保留：离视野 2400px 才卸、回到 800px 内才装，中间什么都不做。
  // 卡片 .thumb 带 aspect-ratio，换背景图时高度不变，不会触发重排跳动。
  var refreshThumbs = (function watchThumbs() {
    var LOAD_AHEAD = 800;      // 距视野 800px 内恢复缩略图
    var KEEP_AHEAD = 2400;     // 离视野超过 2400px 才卸载（中间是缓冲带）
    var LOAD_BUDGET = 24;      // 每帧最多恢复 24 张（只改背景，不触发布局）
    var UNLOAD_BUDGET = 64;    // 每帧最多卸载 64 张
    var entries = null;
    var dirty = true;
    var frame = 0;
    var resizeTimer = 0;

    function collect() {
      entries = [];
      var els = document.querySelectorAll('figure .thumb');
      Array.prototype.forEach.call(els, function (el) {
        var real = el.getAttribute('data-src') || '';
        var fig = el.closest ? el.closest('figure') : el.parentNode.parentNode;
        entries.push({el: el, fig: fig, real: real, top: 0, bottom: -1, visible: false});
      });
      measure();
    }

    function measure() {
      var sy = window.pageYOffset || document.documentElement.scrollTop || 0;
      var gridTop = cardsGrid ? (cardsGrid.getBoundingClientRect().top + sy) : 0;
      entries.forEach(function (e) {
        // 筛选隐藏的卡片不参与加载；之前已解码的位图交给 run() 分批释放。
        if (!e.el.isConnected || !e.fig || e.fig.style.display === 'none' ||
            e.fig.classList.contains('defer')) {
          e.visible = false; e.top = 0; e.bottom = -1;
          return;
        }
        // 绝对定位瀑布流的位置已经缓存在 figure 上，直接算文档坐标，
        // 不再对 1951 张卡逐个 getBoundingClientRect（那会反复触发布局）。
        if (e.fig._mTop != null && e.fig._mH > 0) {
          e.visible = true;
          e.top = gridTop + e.fig._mTop;
          e.bottom = e.top + e.fig._mH;
          return;
        }
        var r = e.el.getBoundingClientRect();
        if (!r.width && !r.height) {
          e.visible = false; e.top = 0; e.bottom = -1;
          return;
        }
        e.visible = true;
        e.top = r.top + sy;
        e.bottom = r.bottom + sy;
      });
      dirty = false;
    }

    function load(el, real) {
      if (!real) return;
      var url = encodeURI(real);     // 中文/空格转义成合法 CSS url，避免模板吃反斜杠
      el.style.backgroundImage = 'url("' + url + '")';
      el._thumbOn = true;
      var fig = el.closest ? el.closest('figure') : null;
      if (fig) ensureCardControls(fig);
    }
    function unload(el) {
      if (el._thumbOn) {
        el.style.backgroundImage = 'none';
        el._thumbOn = false;
      }
      var fig = el.closest ? el.closest('figure') : null;
      if (fig) dropCardControls(fig);
    }

    function requestTick() {
      if (frame) return;
      frame = window.requestAnimationFrame
        ? window.requestAnimationFrame(run)
        : setTimeout(run, 60);
    }

    function run() {
      frame = 0;
      if (!entries) collect();
      else if (dirty) measure();
      var sy = window.pageYOffset || document.documentElement.scrollTop || 0;
      var vh = window.innerHeight || document.documentElement.clientHeight || 0;
      var loadTop = sy - LOAD_AHEAD, loadBottom = sy + vh + LOAD_AHEAD;
      var keepTop = sy - KEEP_AHEAD, keepBottom = sy + vh + KEEP_AHEAD;
      var loads = [];
      var unloaded = 0;
      var more = false;

      for (var i = 0; i < entries.length; i++) {
        var e = entries[i];
        if (!e.el.isConnected) continue;
        var loaded = !!e.real && !!e.el._thumbOn;
        // 隐藏（被筛选掉）或离视野超过 2400px：有成批预算就释放位图。
        if (!e.visible || e.bottom < keepTop || e.top > keepBottom) {
          if (loaded) {
            if (unloaded < UNLOAD_BUDGET) { unload(e.el); unloaded++; }
            else more = true;
          }
          continue;
        }
        if (loaded) continue;
        if (e.bottom >= loadTop && e.top <= loadBottom) {
          // 恢复顺序：先补离视野最近的，滚动途中也不会先解码远处图片。
          var dist = 0;
          if (e.top > sy + vh) dist = e.top - (sy + vh);
          else if (e.bottom < sy) dist = sy - e.bottom;
          loads.push({e: e, dist: dist});
        }
      }

      if (loads.length) {
        loads.sort(function (a, b) { return a.dist - b.dist; });
        var n = Math.min(loads.length, LOAD_BUDGET);
        for (var k = 0; k < n; k++) load(loads[k].e.el, loads[k].e.real);
        if (loads.length > n) more = true;
      }
      if (more) requestTick();
    }

    window.addEventListener('scroll', requestTick, {passive: true});
    window.addEventListener('resize', function () {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(function () { dirty = true; requestTick(); }, 120);
    }, {passive: true});

    requestTick();

    // apply()（筛选）/ 删除图片后布局变了，位置缓存要重新量；平时滚动只读缓存。
    return function (remeasure) {
      if (remeasure) dirty = true;
      requestTick();
    };
  })();

  // 悬停放大用 JS 给「当前指针下的那一张」加 .hov，而不是 CSS :hover：
  // 滚轮滚动时卡片会从静止的指针下面快速划过，CSS :hover 会连续给几十张卡片
  // 启动放大/阴影过渡，主线程和绘制层都吃不消。滚动时先摘掉 .hov，停稳后再
  // 用一次 elementFromPoint 找回指针下的卡片；鼠标正常移动时实时跟随指针。
  var scrollIdle = 0;
  var scrolling = false;
  var hoverFig = null;
  var lastMouseX = -1, lastMouseY = -1;
  function setHoverFig(f) {
    if (hoverFig === f) return;
    if (hoverFig) hoverFig.classList.remove('hov');
    hoverFig = f;
    if (hoverFig) {
      ensureCardControls(hoverFig);
      hoverFig.classList.add('hov');
    }
  }
  function hoverUnderPointer() {
    if (lastMouseX < 0 || lastMouseY < 0 || !document.elementFromPoint) {
      setHoverFig(null);
      return;
    }
    var el = document.elementFromPoint(lastMouseX, lastMouseY);
    setHoverFig(el && el.closest ? el.closest('.grid figure') : null);
  }
  window.addEventListener('scroll', function () {
    scrolling = true;
    clearTimeout(scrollIdle);
    if (hoverFig) { hoverFig.classList.remove('hov'); hoverFig = null; }
    scrollIdle = setTimeout(function () {
      scrolling = false;
      hoverUnderPointer();
    }, 140);
  }, {passive: true});
  document.addEventListener('mousemove', function (e) {
    lastMouseX = e.clientX;
    lastMouseY = e.clientY;
    if (scrolling) return;
    var f = e.target && e.target.closest ? e.target.closest('.grid figure') : null;
    setHoverFig(f);
  }, {passive: true});
  document.addEventListener('mouseleave', function () {
    lastMouseX = lastMouseY = -1;
    if (!scrolling) setHoverFig(null);
  });

  var stack = [];   // 已打开的菜单元素（树形面板只有一层）
  var path = [];
  var SELECTED = [];  // 勾选的层级 v 值；空数组 = 全部
  var open = false;

  function isSel(v) { return SELECTED.indexOf(v) >= 0; }

  // 勾/取消一个节点。勾「全部」（v 为空串）等于清空所有勾选。
  //
  // 父子联动：勾父节点时把整棵子树一起勾上，取消时一起取消。
  // 反过来，子节点被单独取消时父节点要退成「半选」—— 这靠 syncChecks 里的
  // indeterminate 表现，SELECTED 本身不强制同步父节点，省得来回推数组。
  function toggleSel(v) {
    if (!v) {
      SELECTED = [];
      syncSel();
      return;
    }
    var it = findNode(v);
    var kids = it ? childValues(it) : [];
    var allSel = isSel(v) && kids.every(function (k) { return isSel(k); });

    if (allSel) {
      // 取消：自己 + 所有子孙 + **所有祖先**一起拿掉。
      // 祖先必须去掉 —— 父节点还留在集合里的话，它匹配的是整棵子树的图，
      // 取消一个子节点等于什么都没取消。
      var drop = {};
      drop[v] = true;
      kids.forEach(function (k) { drop[k] = true; });
      var up = parentOf(v);
      while (up) { drop[up] = true; up = parentOf(up); }
      SELECTED = SELECTED.filter(function (x) { return !drop[x]; });
    } else {
      // 勾上：自己 + 所有子孙
      if (!isSel(v)) SELECTED.push(v);
      kids.forEach(function (k) { if (!isSel(k)) SELECTED.push(k); });
    }
    syncSel();
  }

  // 只保留「最上层」的勾选：父已经在 SELECTED 里时，它的子孙是冗余的。
  // 用于写 hash —— 否则勾一个分类会把上百个 v 都塞进 URL。
  function compactSel() {
    return SELECTED.filter(function (v) {
      var p = parentOf(v);
      while (p) {
        if (SELECTED.indexOf(p) >= 0) return false;
        p = parentOf(p);
      }
      return true;
    });
  }

  function syncSel() {
    apply();
    renderNav();
    syncChecks();
    push();
  }

  // 只改勾选框状态和行高亮，不重渲染整棵树 —— 否则滚动位置和 checkbox 动画都会断。
  // 三种状态：
  //   全勾  -> checked
  //   部分  -> indeterminate（横杠），父节点靠这个表现「下面只选了一部分」
  //   全不勾 -> 空白
  function syncChecks() {
    Array.prototype.forEach.call(document.querySelectorAll('.tnode'), function (row) {
      var cb = row.querySelector('.tc');
      if (!cb) return;
      var v = cb.dataset.v;
      var it = v ? NODE_MAP[v] : NODE_MAP[''];
      var kids = it ? (it.kids || []) : [];
      var self = !!v && isSel(v);
      var kidSel = 0;
      kids.forEach(function (k) {
        if (isSel(k) || (k.kids && childValues(k).every(isSel))) kidSel++;
      });

      var checked = self || (kids.length > 0 && kidSel === kids.length);
      cb.checked = checked;
      cb.indeterminate = !checked && kidSel > 0;
      row.classList.toggle('on', checked);
      row.classList.toggle('part', cb.indeterminate);
    });
  }

  // v -> 节点。父子联动要频繁查父链和子树，每次深搜 134 个节点太浪费，直接建表。
  var NODE_MAP = {};
  (function index(items) {
    items.forEach(function (it) {
      NODE_MAP[it.v] = it;
      if (it.kids) index(it.kids);
    });
  })(DATA.nodes);
  NODE_MAP[''] = { v: '', l: '', n: DATA.total, kids: DATA.nodes };

  function findNode(value) { return NODE_MAP[value] || null; }

  // 相邻上一层：C→根，P→C，R→P（有分级层时）或 C，S→R
  function parentOf(value) {
    if (!value) return null;
    var p = value.split('|');
    var up = '';
    if (p[0] === 'P') {
      up = 'C|' + p[1];
    } else if (p[0] === 'R') {
      up = (p.length === 4) ? ('P|' + p[1] + '|' + p[2]) : ('C|' + p[1]);
    } else if (p[0] === 'S') {
      up = (p.length === 5)
        ? ('R|' + p[1] + '|' + p[2] + '|' + p[3])
        : ('R|' + p[1] + '|' + p[2]);
    }
    if (up && !NODE_MAP[up]) return '';
    return up;
  }

  // 某个节点的所有子孙 v（不含自身）
  function childValues(it) {
    var out = [];
    (function walk(node) {
      (node.kids || []).forEach(function (k) {
        out.push(k.v);
        walk(k);
      });
    })(it);
    return out;
  }

  function labelFor(value) {
    var it = findNode(value);
    return it ? dispLabel(it.l) + ' ' + it.n : value;
  }

  // 菜单/面包屑里的标签名是目录名（数据），直接显示会把 ratio_16_9、「全年龄」
  // 这种露给用户。这里只改**显示**：v 值、data-* 属性、筛选全部走原字符串。
  var PURITY_EN = {
    '全年龄': 'sfw', '擦边': 'sketchy', '全年龄+擦边': 'sfw+sketchy',
    '擦边+NSFW': 'sketchy+NSFW', '全年龄+NSFW': 'sfw+NSFW',
    '全年龄+擦边+NSFW': 'sfw+sketchy+NSFW', '未知': 'unknown'
  };

  function dispLabel(l) {
    if (typeof l !== 'string') return l;
    if (l.indexOf('ratio_') === 0) {
      // 和 Python 侧 _ratio_label 同一套规则：预设 ratio_16_9 → 16:9，
      // 算出来的 ratio_0_70 → 0.70（第二段两位数字即小数）
      var body = l.slice(6);
      if (body === 'other') return 'other';
      var parts = body.split('_');
      if (parts.length === 2) {
        var a = parts[0], b = parts[1];
        if ((a === '0' && b.length === 2) || (a === '1' && b.length === 2 && +b >= 10)) {
          return a + '.' + b;
        }
        return a + ':' + b;
      }
      return body;
    }
    if (LANG === 'en' && PURITY_EN[l]) return PURITY_EN[l];
    return l;
  }

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
    });
  }

  // 图标按钮 / 动态生成元素的悬停详情：data-t 用于切换语言时由 applyLang() 再同步，
  // title 保证元素一创建就有提示，不用等下一次切语言。
  function setTip(el, key) {
    el.setAttribute('data-t', key);
    el.title = T(key);
  }

  // 一个勾选项拆成路径段：分类 › 分级 › 比例。
  // **分辨率不进路径** —— 1080p / 4K 是叶子，写进去会把按钮撑得很长，
  // 筛的时候看比例就够了。
  function pathSegs(v) {
    var q = parseSel(v);
    if (!q) return null;
    var out = [];
    if (q.cat) out.push(dispLabel(q.cat));
    if (q.purity) out.push(dispLabel(q.purity));
    if (q.ratio) out.push(dispLabel(q.ratio));
    return out.length ? out : null;
  }

  // 多条路径合并公共前缀：
  //   [a,b] [a,c]      -> a › (b · c)
  //   [a,b,x] [a,b,y]  -> a › b › (x · y)
  //   [a,b] [c,d]      -> a › b · c › d      （没公共前缀就并排放）
  //   [a] [a,b]        -> a › b              （有条正好是另一条的前缀）
  function joinPaths(list) {
    if (!list.length) return '';
    if (list.length === 1) return list[0].join(' \u203a ');

    var common = [];
    for (var i = 0; ; i++) {
      var seg = list[0][i];
      if (seg === undefined) break;
      var same = true;
      for (var k = 1; k < list.length; k++) {
        if (list[k][i] !== seg) { same = false; break; }
      }
      if (!same) break;
      common.push(seg);
    }

    var branches = [];
    list.forEach(function (p) {
      var rest = p.slice(common.length);
      if (rest.length) branches.push(rest.join(' \u203a '));
    });
    if (!branches.length) return common.join(' \u203a ');

    // 没有公共前缀时直接并排（跨分类的情况），有公共前缀才用括号包住分支
    if (!common.length) return branches.join(' \u00b7 ');
    var head = common.join(' \u203a ') + ' \u203a ';
    var body = branches.length > 1
      ? '(' + branches.join(' \u00b7 ') + ')'
      : branches[0];
    return head + body;
  }

  // 顶栏只有这一个按钮：文字 = 勾选的路径（合并公共前缀）+（已选 N 项）
  function renderNav() {
    var picked = compactSel();
    if (!picked.length) {
      btn.textContent = T('all') + ' (' + DATA.total + ')';
      return;
    }
    var segs = [];
    var seen = {};
    picked.forEach(function (v) {
      var s = pathSegs(v);
      if (!s) return;
      var key = s.join('|');
      if (seen[key]) return;
      seen[key] = 1;
      segs.push(s);
    });
    btn.textContent = joinPaths(segs) + '  (' + T('selN', [picked.length]) + ')';
  }

  function setBtn() { renderNav(); }

  // ---- 语言：切换 <html lang> ----
  // 静态文案是 HTML 里并排的两份 .en / .zh，靠 CSS 的 html[lang] 决定显示哪一份；
  // 这里只负责三件事：改 <html lang>、给 data-t 的元素补 title、重渲染 JS 拼出来的文案
  // （下拉按钮 / 面包屑 / 语言按钮自己的字样）。
  // 注意 ROOT_ITEMS 的第一项是 JS 拼的「全部」，切语言时必须一起改，否则菜单第一项永远是旧语言。
  var langBtn = document.getElementById('langBtn');

  function applyLang() {
    document.documentElement.lang = LANG;
    Array.prototype.forEach.call(document.querySelectorAll('[data-t]'), function (el) {
      var k = el.getAttribute('data-t');
      if (k) el.title = T(k);
    });
    ROOT_ITEMS[0].l = T('all');
    if (langBtn) langBtn.textContent = LANG === 'en' ? '中文' : 'EN';
    setBtn();
    closeAll();      // 菜单里的标签是 JS 渲染的，切语言后收起来重开就是新语言
  }

  if (langBtn) {
    langBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      LANG = LANG === 'en' ? 'zh-CN' : 'en';
      try { localStorage.setItem('wdl_lang', LANG); } catch (err) { /* 隐私模式忽略 */ }
      applyLang();
    });
  }

  // 每个节点的父节点 v：面板只显示「当前层级的子项」，上一层那一行靠它算出来
  var PARENT = {};
  (function walkParents(items, parent) {
    items.forEach(function (it) {
      PARENT[it.v] = parent || '';
      if (it.kids) walkParents(it.kids, it.v);
    });
  })(DATA.nodes, '');

  // 点下拉时该列哪些项：
  //   选中项有子项  → 列它的子项（当前层级的下层）
  //   选中项是叶子  → 列它同层的兄弟项（这样还能换个分辨率）
  //   什么都没选    → 列根层（分类）
  // 退回上一层不再放菜单里——那是浏览器「后退」的活（见下面的 push / popstate）。
  function openItems() {
    if (!sel) return ROOT_ITEMS;
    var node = findNode(sel);
    if (!node) return ROOT_ITEMS;
    if (node.kids && node.kids.length) return node.kids;
    var up = PARENT[sel] || '';
    var upNode = up ? findNode(up) : null;
    return (upNode && upNode.kids) || ROOT_ITEMS;
  }

  // 把 sel 拆成 {cat, purity, ratio, res}。
  // 有没有「分级」这一层，靠段数判断（目录里没分级层时 value 少一段），
  // 所以同一个页面里带分级、不带分级的图混着也能筛对。
  function parseSel(value) {
    var p = value ? value.split('|') : null;
    if (!p) return null;
    var out = {kind: p[0], cat: p[1], purity: '', ratio: '', res: ''};
    if (p[0] === 'P') {
      out.purity = p[2];
    } else if (p[0] === 'R') {
      if (p.length === 4) { out.purity = p[2]; out.ratio = p[3]; }
      else { out.ratio = p[2]; }
    } else if (p[0] === 'S') {
      if (p.length === 5) { out.purity = p[2]; out.ratio = p[3]; out.res = p[4]; }
      else { out.ratio = p[2]; out.res = p[3]; }
    }
    return out;
  }

  // 多选过滤：每张图只要**命中任意一个**勾选项就显示（并集）。
  // 勾父节点天然包含它的所有子图 —— 因为 C|cat 只比 cat，不看下面的层级。
  function apply() {
    var qs = [];
    SELECTED.forEach(function (v) { var q = parseSel(v); if (q) qs.push(q); });
    var shown = 0;
    var displayChanged = false;
    figures.forEach(function (f) {
      var ok = qs.length === 0;
      for (var i = 0; !ok && i < qs.length; i++) {
        var q = qs[i];
        ok = f.dataset.cat === q.cat;
        if (ok && q.purity) ok = f.dataset.purity === q.purity;
        if (ok && q.ratio) ok = f.dataset.ratio === q.ratio;
        if (ok && q.res) ok = f.dataset.res === q.res;
      }
      var want = ok ? '' : 'none';
      if (f.style.display !== want) { f.style.display = want; displayChanged = true; }
      if (ok) shown++;
    });
    stat.innerHTML = T('showing', ['<b>' + shown + '</b>', figures.length]);
    stat.classList.toggle('filtered', shown !== figures.length);
    // 筛选后重新按最短列排位；被筛掉的卡不占位
    if (masonryReady && (displayChanged || masonryRepack)) masonryAfterVisibilityChange();
    else refreshThumbs(true);
  }

  // ---- 菜单：stack / path 等长，truncate 只保留前 depth 层 ----
  function truncate(depth) {
    while (stack.length > depth) { stack.pop().remove(); }
    path.length = depth;
  }

  // ---- 树形菜单（多选，默认折叠到分类层）----
  // closedSet 记「哪一支是收起的」。初始把所有分类及以下都塞进去，
  // 所以第一次打开只看到「全部 → 分类」两三层，想看细节点箭头展开。
  // 只有根节点（全部）不进去，它一打开就是展开的。
  var closedSet = {};
  (function initClosed(items) {
    items.forEach(function (it) {
      if (it.kids && it.kids.length) {
        closedSet[it.v] = true;
        initClosed(it.kids);
      }
    });
  })(DATA.nodes);

  // 把某个节点沿途的祖先都打开 —— 恢复 hash 时用，否则选中的项藏在收起的分支里看不见
  function expandPath(value) {
    var p = parentOf(value);
    while (p) {
      delete closedSet[p];
      p = parentOf(p);
    }
  }

  function rerenderTree() {
    var keep = stack.length ? stack[0].scrollTop : 0;
    treeRender();
    if (stack.length) stack[0].scrollTop = keep;
  }

  // 树形渲染：每一行 = 复选框 + 名字 + 张数，**所有层级一次展开**，没有折叠交互。
  // 层级只有四级、节点几十个，全渲染出来反而比一层层点更快找到目标。
  function treeRows(box, nodes, depth) {
    nodes.forEach(function (it) {
      var hasKids = !!(it.kids && it.kids.length);
      var closed = hasKids && !!closedSet[it.v];

      var row = document.createElement('div');
      row.className = 'tnode' + (it.v && isSel(it.v) ? ' on' : '');
      row.style.paddingLeft = (depth * 14 + 4) + 'px';

      // 行首箭头：只负责折叠，和勾选互不干扰
      var tw = document.createElement('span');
      tw.className = 'tw' + (hasKids ? '' : ' leaf');
      tw.textContent = hasKids ? (closed ? '\u25b8' : '\u25be') : '';
      if (hasKids) {
        tw.title = closed ? T('expand') : T('collapse');
        tw.addEventListener('click', function (e) {
          e.stopPropagation();
          closedSet[it.v] = !closedSet[it.v];
          rerenderTree();
        });
      }

      var cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'tc';
      cb.dataset.v = it.v;
      cb.checked = !!it.v && isSel(it.v);

      var tl = document.createElement('span');
      tl.className = 'tl';
      tl.textContent = it.v ? dispLabel(it.l) : T('all');

      var tn = document.createElement('span');
      tn.className = 'tn';
      tn.textContent = it.n;

      row.appendChild(tw);
      row.appendChild(cb);
      row.appendChild(tl);
      row.appendChild(tn);

      // 点行 = 勾选；点复选框和箭头各自处理，别再触发一次
      row.addEventListener('click', function (e) {
        e.stopPropagation();
        if (e.target === cb || e.target === tw) return;
        cb.checked = !cb.checked;
        toggleSel(it.v);
      });
      cb.addEventListener('click', function (e) { e.stopPropagation(); });
      cb.addEventListener('change', function () { toggleSel(it.v); });

      box.appendChild(row);
      if (hasKids && !closed) treeRows(box, it.kids, depth + 1);
    });
  }

  function treeRender() {
    truncate(0);
    var el = document.createElement('div');
    el.className = 'menu tree';
    treeRows(el, [{ v: '', l: '', n: DATA.total, kids: DATA.nodes }], 0);
    menus.appendChild(el);
    stack.push(el);
    path.push('');
    el.style.left = '0px';
    el.style.top = (btn.offsetHeight + 6) + 'px';
    el.style.visibility = 'visible';
    open = true;
    btn.classList.add('open');
    btn.setAttribute('aria-expanded', 'true');
  }

  function openPanel() { treeRender(); }

  function choose(value) {
    closeAll();
    toggleSel(value);
  }

  function closeAll() {
    truncate(0);
    open = false;
    btn.classList.remove('open');
    btn.setAttribute('aria-expanded', 'false');
  }

  // ---- 历史 ----

  function stateHash() {
    var c = compactSel();
    return c.length ? '#s=' + encodeURIComponent(c.join(',')) : '#';
  }

  function decodeHash() {
    var h = (location.hash || '').replace(/^#/, '');
    if (!h) return { sel: [] };
    var m = /(?:^|&)s=([^&]*)/.exec(h);
    if (!m) return { sel: [] };
    // 老链接是单个值（#s=C|anime_girl），新的是逗号分隔，两种都吃
    return { sel: decodeURIComponent(m[1]).split(',').filter(Boolean) };
  }

  // 改 hash 但不新增历史记录 —— 勾选是「筛选」，不是「跳页」，
  // 让浏览器的后退键继续负责「回到上一页」，而不是回退勾选状态。
  function push() {
    var h = stateHash();
    if (location.hash === h) return;
    try {
      history.replaceState({ sel: SELECTED.slice() }, '', h);
    } catch (e) { /* file:// 下个别版本会拒，忽略 */ }
  }

  function restore(st) {
    var v = (st && st.sel) || [];
    if (typeof v === 'string') v = v ? [v] : [];      // 兼容老的单选 state
    // hash 里存的是压缩过的（可能只有父节点），恢复时要把子树展开，
    // 否则界面只勾了父节点、子节点全空，看着和过滤结果对不上
    SELECTED = [];
    v.forEach(function (x) {
      var it = NODE_MAP[x];
      if (!it) return;
      if (SELECTED.indexOf(x) < 0) SELECTED.push(x);
      childValues(it).forEach(function (k) { if (SELECTED.indexOf(k) < 0) SELECTED.push(k); });
      expandPath(x);          // 选中项所在的支要自动打开，不然界面看着像没选
    });
    closeAll();
    setBtn();
    apply();
    syncChecks();
    push();
  }


  // ---- 看大图：点缩略图开灯箱，←/→ 翻页，按钮只在悬停时出现 ----
  var lb = document.getElementById('lb');
  var lbImg = document.getElementById('lbImg');
  var lbIdx = document.getElementById('lbIdx');
  var lbPrev = document.getElementById('lbPrev');
  var lbNext = document.getElementById('lbNext');
  var lbWall = document.getElementById('lbWall');
  var lbFav = document.getElementById('lbFav');
  var lbLib = document.getElementById('lbLib');
  var lbMsg = document.getElementById('lbMsg');
  var lbAt = 0;
  var lbItem = null;          // 当前灯箱条目的 {lib, href, thumb, cap}，跨图库操作按它定位
  var preload = {};

  // 设壁纸只有被 wall_serve.py（http://127.0.0.1）打开时才可用
  var SERVE = (location.protocol === 'http:' && window.__SERVE__) || null;
  var LIB_ID = (SERVE && SERVE.library) || 'default';
  var leavingForLibrary = false;

  // ---- 双击放大到原始像素 + 拖动 ----
  var zoomed = false;
  var dragging = false;
  var dragFrom = null;
  var offset = {x: 0, y: 0};

  function applyZoom() {
    lbImg.style.transform = 'translate(' + offset.x + 'px,' + offset.y + 'px)';
  }

  function resetZoom() {
    zoomed = false;
    dragging = false;
    offset = {x: 0, y: 0};
    lb.classList.remove('zoom');
    lbImg.classList.remove('dragging');
    lbImg.style.transform = '';
  }

  function toggleZoom() {
    if (!lbImg.getAttribute('src')) return;
    if (zoomed) { resetZoom(); return; }
    zoomed = true;
    offset = {x: 0, y: 0};
    lb.classList.add('zoom');
    applyZoom();
  }

  lbImg.addEventListener('dblclick', function (e) {
    e.stopPropagation();
    toggleZoom();
  });

  lbImg.addEventListener('mousedown', function (e) {
    if (!zoomed) return;
    e.preventDefault();
    e.stopPropagation();
    dragging = true;
    dragFrom = {x: e.clientX - offset.x, y: e.clientY - offset.y};
    lbImg.classList.add('dragging');
  });

  document.addEventListener('mousemove', function (e) {
    if (!dragging) return;
    offset = {x: e.clientX - dragFrom.x, y: e.clientY - dragFrom.y};
    applyZoom();
  });

  document.addEventListener('mouseup', function () {
    if (!dragging) return;
    dragging = false;
    lbImg.classList.remove('dragging');
  });

  // 灯箱翻页的范围有两种：
  //   grid = 当前筛选下看得见的图（默认）
  //   fav  = 收藏夹本身（从收藏夹点进来的，左右翻只在这几张里转）
  var lbMode = 'grid';

  function shownFigures() {
    return figures.filter(function (f) { return f.style.display !== 'none'; });
  }

  // 收藏夹 / 轮放库是全局公共的；每个条目带 lib 字段标记来源图库。
  // href/thumb 仍存“相对所属图库根目录”的路径，展示时再拼成当前页面可访问的 URL。
  function itemKey(it) {
    return (it && (it.lib || 'default')) + '|' + ((it && it.href) || '');
  }
  function libBase(libId) {
    if (!libId || libId === 'default') {
      return (location.protocol === 'http:' || location.protocol === 'https:') ? '/' : '';
    }
    return '/local/' + encodeURIComponent(libId) + '/';
  }
  function itemUrl(it, field) {
    var v = it && it[field];
    return v ? libBase(it.lib) + v : '';
  }
  // 灯箱底部的图片名：本地图库默认显示用户自己的原始文件名；
  // Wallhaven 下载器生成的文件名只是 wh_<id>_<宽>x<高>.<后缀> /
  // wallhaven_<id>_...，对用户没有意义，一律不展示。
  function itemName(it) {
    var href = (it && it.href) || '';
    var parts = String(href).split('/');
    return parts[parts.length - 1] || '';
  }
  function isWallhavenDownload(it) {
    if (!it) return false;
    // 内置图库就是下载器的输出目录，全部按下载产物处理。
    if ((it.lib || 'default') === 'default') return true;
    // 本地图库可能是从别处复制来的 Wallhaven 下载目录：按下载器命名再识别一次，
    // 避免把复制过来的 wh_/wallhaven_ 文件名又显示出来；用户自己改过名的文件仍显示原名。
    var href = (it && it.href) || '';
    var base = String(href).split('/').pop();
    return /^(?:wh|wallhaven)_[a-z0-9]+_[0-9]+x[0-9]+\.(?:jpe?g|png|bmp)$/i.test(base);
  }

  function figureInfo(f) {
    var a = f.querySelector('.shot');
    var thumbEl = f.querySelector('.thumb');
    var main = f.querySelector('.cap-main');
    var sub = f.querySelector('.cap-sub');
    // innerText 会按当前语言跳过 hidden 的 .en / .zh，不再把两种语言拼在一起
    var mainTxt = main ? (main.innerText || main.textContent || '').replace(/\s+/g, ' ').trim() : '';
    var subTxt = sub ? (sub.innerText || sub.textContent || '').replace(/\s+/g, ' ').trim() : '';
    var capTxt = mainTxt ? mainTxt + (subTxt ? ' · ' + subTxt : '') : subTxt;
    return {lib: LIB_ID, href: a ? (a.getAttribute('data-href') || '') : '', cap: capTxt,
            thumb: thumbEl ? (thumbEl.getAttribute('data-src') || '') : ''};
  }

  function currentList() {
    if (lbMode === 'fav') {
      return FAV.map(function (it) {
        return {lib: it.lib || 'default', href: it.href, thumb: it.thumb || '', cap: it.cap || ''};
      });
    }
    if (lbMode === 'lib') {
      return LIB.map(function (it) {
        return {lib: it.lib || 'default', href: it.href, thumb: it.thumb || '', cap: it.cap || ''};
      });
    }
    return shownFigures().map(figureInfo);
  }

  function showAt(i) {
    var list = currentList();
    if (!list.length) { closeLb(); return; }
    lbAt = ((i % list.length) + list.length) % list.length;
    var info = list[lbAt];
    lbItem = info;
    resetZoom();                       // 换图一定复原缩放，别带着上一张的位置
    lbImg.src = itemUrl(info, 'href');
    var name = isWallhavenDownload(info) ? '' : itemName(info);
    lbIdx.textContent = (lbAt + 1) + ' / ' + list.length
      + (name ? ' · ' + name : '')
      + (info.cap ? ' · ' + info.cap : '');
    lbIdx.title = [name, info.cap].filter(Boolean).join(' · ');
    lb.classList.add('on');
    lb.setAttribute('aria-hidden', 'false');
    syncBodyLock();
    syncFavBtn();
    syncLibBtn();
    // 顺手预取前后各一张，翻页几乎瞬间
    [lbAt + 1, lbAt - 1].forEach(function (k) {
      var j = ((k % list.length) + list.length) % list.length;
      var src = itemUrl(list[j], 'href');
      if (src && !preload[src]) { preload[src] = new Image(); preload[src].src = src; }
    });
  }

  // 注意：名字不能叫 openAt —— 菜单那边已经有一个 openAt(depth, items, …)，
  // 同名函数声明在同一个 IIFE 里后者会覆盖前者，表现就是「点下拉直接开图」。
  function openFigureLb(f) {
    lbMode = 'grid';
    var info = figureInfo(f);
    var list = currentList();
    var i = -1;
    for (var k = 0; k < list.length; k++) if (itemKey(list[k]) === itemKey(info)) { i = k; break; }
    showAt(i < 0 ? 0 : i);
  }

  // 从收藏夹点进来：左右翻页只在这几张收藏里转
  function openFavAt(i) {
    lbMode = 'fav';
    showAt(i);
  }

  // 从轮放库点进来：左右翻页只在这几张轮放图里转
  function openLibAt(i) {
    lbMode = 'lib';
    showAt(i);
  }

  function closeLb() {
    resetZoom();
    lb.classList.remove('on');
    lb.setAttribute('aria-hidden', 'true');
    lbImg.removeAttribute('src');
    lbItem = null;
    preload = {};          // 关灯箱就把预取的原图放过（4K 图解码一张几十 MB）
    syncFavBtn();
    syncLibBtn();
    syncBodyLock();
  }

  // 卡片右上角的收藏/轮放/删除按钮按需创建：以前开局就给 1951 张卡片各塞 3 个按钮
  // （5853 个节点 + 3900 多个监听器），首帧前后要多做两轮全量样式/布局，刚进软件
  // 或切回内置图库时鼠标会被卡住几百毫秒。现在只给缩略图窗口里的卡片和当前悬停的
  // 卡片建按钮，滚远/被筛掉就移除；点击统一委托到 .grid。
  var controlFigs = [];

  function syncCardFav(f) {
    var a = f && f.querySelector('.shot');
    var heart = f && f.querySelector('.heart');
    if (!a || !heart) return;
    var on = isFav({lib: LIB_ID, href: a.getAttribute('data-href') || ''});
    if (heart.classList.contains('on') !== on) heart.classList.toggle('on', on);
    var glyph = on ? '\u2665' : '\u2661';
    if (heart.textContent !== glyph) heart.textContent = glyph;
    var key = on ? 'unfavTitle' : 'favToggle';
    if (heart.getAttribute('data-t') !== key) heart.setAttribute('data-t', key);
    var title = T(key);
    if (heart.title !== title) heart.title = title;
    var pressed = on ? 'true' : 'false';
    if (heart.getAttribute('aria-pressed') !== pressed) heart.setAttribute('aria-pressed', pressed);
  }

  function syncCardLib(f) {
    var a = f && f.querySelector('.shot');
    var btn = f && f.querySelector('.libbtn');
    if (!a || !btn) return;
    var on = isLib({lib: LIB_ID, href: a.getAttribute('data-href') || ''});
    if (btn.classList.contains('on') !== on) btn.classList.toggle('on', on);
    var glyph = on ? '\u2713' : '\u25A4';
    if (btn.textContent !== glyph) btn.textContent = glyph;
    var key = on ? 'libUnaddTitle' : 'libToggle';
    if (btn.getAttribute('data-t') !== key) btn.setAttribute('data-t', key);
    var title = T(key);
    if (btn.title !== title) btn.title = title;
    var pressed = on ? 'true' : 'false';
    if (btn.getAttribute('aria-pressed') !== pressed) btn.setAttribute('aria-pressed', pressed);
  }

  function ensureCardControls(f) {
    if (!f || f.querySelector('.heart')) return;
    var heart = document.createElement('button');
    heart.type = 'button';
    heart.className = 'heart';
    heart.textContent = '\u2661';
    setTip(heart, 'favToggle');
    f.appendChild(heart);
    var libAdd = document.createElement('button');
    libAdd.type = 'button';
    libAdd.className = 'libbtn';
    libAdd.textContent = '\u25A4';
    setTip(libAdd, 'libToggle');
    f.appendChild(libAdd);
    var kill = document.createElement('button');
    kill.type = 'button';
    kill.className = 'kill';
    kill.textContent = '\u2715';
    setTip(kill, 'deleteNeedServe');
    f.appendChild(kill);
    controlFigs.push(f);
    syncCardFav(f);
    syncCardLib(f);
  }

  function dropCardControls(f) {
    if (!f) return;
    var i = controlFigs.indexOf(f);
    if (i < 0) return;
    controlFigs.splice(i, 1);
    Array.prototype.forEach.call(f.querySelectorAll('.heart,.libbtn,.kill'), function (b) {
      if (b.parentNode) b.parentNode.removeChild(b);
    });
    if (hoverFig === f) {
      f.classList.remove('hov');
      hoverFig = null;
    }
  }

  if (cardsGrid) {
    // 一个委托监听器处理所有卡片点击：普通点击开灯箱，Ctrl/Cmd/Shift 与中键
    // 在新标签打开原图，右上角三个按钮分别收藏 / 轮放 / 删除。
    cardsGrid.addEventListener('click', function (e) {
      var t = e.target;
      if (!t || !t.closest) return;
      var f = t.closest('.grid figure');
      if (!f) return;
      var b = t.closest('button');
      if (b && b.classList.contains('heart')) {
        e.preventDefault();
        e.stopPropagation();
        toggleFav(figureInfo(f));
        return;
      }
      if (b && b.classList.contains('libbtn')) {
        e.preventDefault();
        e.stopPropagation();
        toggleLib(figureInfo(f));
        return;
      }
      if (b && b.classList.contains('kill')) {
        e.preventDefault();
        e.stopPropagation();
        deleteImage(figureInfo(f));
        return;
      }
      if (!b || !b.classList.contains('shot')) return;
      if (e.ctrlKey || e.metaKey || e.shiftKey) {
        e.preventDefault();
        window.open(itemUrl(figureInfo(f), 'href'), '_blank', 'noopener');
        return;
      }
      e.preventDefault();
      openFigureLb(f);
    });
    cardsGrid.addEventListener('auxclick', function (e) {
      if (e.button !== 1) return;             // 鼠标中键：在新标签打开原图
      var t = e.target;
      if (!t || !t.closest) return;
      var shot = t.closest('.shot');
      if (!shot) return;
      var f = shot.closest('figure');
      if (!f) return;
      e.preventDefault();
      window.open(itemUrl(figureInfo(f), 'href'), '_blank', 'noopener');
    });
    cardsGrid.addEventListener('focusin', function (e) {
      var t = e.target;
      if (!t || !t.closest) return;
      var f = t.closest('.grid figure');
      if (f) ensureCardControls(f);
    });
  }

  // 鼠标一动才把左右按钮显出来，移出灯箱就收回去（触屏点一下也算）
  lb.addEventListener('mousemove', function () { lb.classList.add('navon'); });
  lb.addEventListener('mouseleave', function () { lb.classList.remove('navon'); });

  lbPrev.addEventListener('click', function (e) { e.stopPropagation(); showAt(lbAt - 1); });
  lbNext.addEventListener('click', function (e) { e.stopPropagation(); showAt(lbAt + 1); });
  document.getElementById('lbX').addEventListener('click', function (e) {
    e.stopPropagation();
    closeLb();
  });
  // 不再「点空白处关闭」：只认右上角的 ✕（和 Esc）—— 点图旁边的手滑一下就退出，
  // 回来还得重新找刚才看到哪张。灯箱开着时空白处什么都不做。
  lbImg.addEventListener('click', function (e) { e.stopPropagation(); });

  // ---- 收藏夹（收藏的这几张 = Windows 轮放列表）----
  //
  // 以前列表存在 localStorage：每次启动端口都变（origin = 协议+主机+端口），
  // 等于换了一个站点，列表当然就「被清空」了。现在存在本地服务里
  // （wallhaven/app_state.json），关程序、换端口、重开都还在。
  // file:// 下没有服务，退回 localStorage（同一路径的 origin 稳定，够用）。
  var FAV_KEY = 'wall_fav_v1';
  var LIB_KEY = 'wall_lib_v1';
  var SEC_KEY = 'wall_fav_sec_v1';
  var FAV = [];
  var LIB = [];
  var favPanel = document.getElementById('fav');
  var favGrid = document.getElementById('favGrid');
  var favBtn = document.getElementById('favBtn');
  var favCount = document.getElementById('favCount');
  var libPanel = document.getElementById('lib');
  var libGrid = document.getElementById('libGrid');
  var libBtn = document.getElementById('libBtn');
  var libCount = document.getElementById('libCount');
  var libPlay = document.getElementById('libPlay');
  var libSec = document.getElementById('libSec');
  var playBtn = document.getElementById('playBtn');
  var slideRunning = false;
  var LIBRARIES = [{id: 'default', name: '默认图库', path: '', builtin: true, available: true}];
  var srcPanel = document.getElementById('sources');
  var srcList = document.getElementById('srcList');
  var srcForm = document.getElementById('srcForm');
  var srcPath = document.getElementById('srcPath');
  var srcName = document.getElementById('srcName');
  var srcAddBtn = document.getElementById('srcAddBtn');
  var srcPickBtn = document.getElementById('srcPickBtn');
  var srcStatus = document.getElementById('srcStatus');

  // 灯箱 / 收藏夹 / 轮放库 / 确认框打开时锁住底层页面滚动，
  // 避免滚轮滑到边界后把背后的卡片墙带着一起滚。
  function syncBodyLock() {
    var locked = lb.classList.contains('on') || favPanel.classList.contains('on') ||
                 libPanel.classList.contains('on') || srcPanel.classList.contains('on') ||
                 document.getElementById('cf').classList.contains('on');
    document.documentElement.classList.toggle('modal-open', locked);
  }

  function api(path, body) {
    if (!SERVE) return Promise.reject(new Error('no-serve'));
    var target = path + (path.indexOf('?') >= 0 ? '&' : '?') + 'lib=' + encodeURIComponent(LIB_ID);
    var opt = {headers: {'X-Token': SERVE.token}};
    if (body !== undefined) {
      var payload = {};
      for (var k in body) if (Object.prototype.hasOwnProperty.call(body, k)) payload[k] = body[k];
      if (!payload.lib) payload.lib = LIB_ID;
      opt.method = 'POST';
      opt.headers['Content-Type'] = 'application/json';
      opt.body = JSON.stringify(payload);
    }
    return fetch(target, opt).then(function (r) { return r.json(); });
  }

  function favIndex(item) {
    var key = itemKey(item);
    for (var i = 0; i < FAV.length; i++) if (itemKey(FAV[i]) === key) return i;
    return -1;
  }

  function isFav(item) { return !!(item && item.href) && favIndex(item) >= 0; }

  function renderFav() {
    favCount.textContent = FAV.length;
    // 只同步当前挂载了操作按钮的卡片（视野附近 + 悬停/聚焦的），不再遍历 1951 张
    controlFigs.forEach(syncCardFav);
    syncFavBtn();
    renderFavGrid();
  }

  function syncFavBtn() {
    var cur = lbItem ? itemKey(lbItem) : '';
    var on = isFav(lbItem);
    lbFav.querySelector('.en').textContent = I18N.en[on ? 'favOn' : 'favOff'];
    lbFav.querySelector('.zh').textContent = I18N.zh[on ? 'favOn' : 'favOff'];
    lbFav.classList.toggle('on', on);
    Array.prototype.forEach.call(favGrid.children, function (el) {
      if (!el.dataset) return;
      el.classList.toggle('cur', el.dataset.key === cur);
    });
  }

  function persistSec(v) {
    try { localStorage.setItem(SEC_KEY, String(v)); } catch (e) { /* 忽略 */ }
  }

  var lastSec = 5;          // 输入框里「上一次算数的值」，输入不合法时退回它
  var appliedSec = 0;
  var secPending = false;   // change 和 blur 会连着触发，防一下重复请求

  function readSec() {
    var v = parseInt(libSec.value, 10);
    if (!(v >= 1 && v <= 86400)) v = lastSec;     // 别偷偷改成 5，退回上次的值
    libSec.value = v;
    lastSec = v;
    persistSec(v);
    return v;
  }

  // 失焦 / 回车 / 开始轮放都按输入框里的秒数来。
  // 这里只发一个请求：PUT /api/interval。后端在轮放运行时会用 -TickOnly
  // 把新间隔写进 Windows 的幻灯片设置；没在跑就只是记下来。
  // 以前这里是「存一次 + 重发 /api/slideshow start」—— 改个秒数等于把整个
  // 轮放重启一遍，_slideshow 目录重建、正在显示的那张图被删掉。
  function applyInterval() {
    var sec = readSec();
    if (!SERVE || secPending) return;
    if (slideRunning && sec === appliedSec) return;
    secPending = true;
    api('/api/interval', {sec: sec}).then(function (j) {
      secPending = false;
      if (!j || !j.ok) { toast(T('secFail') + ((j && j.error) || T('unknown'))); return; }
      if (slideRunning) appliedSec = sec;
      toast(j.applied ? T('secApplied', [sec]) : T('secRecorded', [sec]));
    }).catch(function () { secPending = false; toast(T('noServer')); });
  }

  function saveFav() {
    if (!SERVE) {
      try { localStorage.setItem(FAV_KEY, JSON.stringify(FAV)); } catch (e) { /* 忽略 */ }
      return;
    }
    api('/api/fav', {favorites: FAV}).then(function (j) {
      if (j && j.favorites) FAV = j.favorites;
      renderFav();
    }).catch(function () { toast(T('favSaved')); });
  }

  // 收藏夹面板用的缩略图：拿卡片里那张 _thumbs 的地址，别让面板去加载几张 10 MB 的原图
  function thumbOf(href, lib) {
    if ((lib || LIB_ID) !== LIB_ID) return '';
    for (var i = 0; i < figures.length; i++) {
      var a = figures[i].querySelector('.shot');
      if (a && a.getAttribute('data-href') === href) {
        var im = figures[i].querySelector('.thumb');
        var ref = im ? (im.getAttribute('data-src') || '') : '';
        if (ref) return ref;
        return href;
      }
    }
    return href;
  }

  // 老版本存下来的缩略图地址可能是 1px 占位图（data:...）。读状态时顺手修好，
  // 需要时再整份写回服务端，避免收藏夹 / 轮放库面板里出现透明空白缩略图。
  function normalizeList(list) {
    var changed = false;
    var out = [];
    (Array.isArray(list) ? list : []).forEach(function (it) {
      if (!it || typeof it !== 'object') return;
      var lib = String(it.lib || 'default');
      var href = String(it.href || '');
      if (!href) return;
      var thumb = String(it.thumb || '');
      var entry = {lib: lib, href: href, thumb: thumb, cap: String(it.cap || '')};
      if (!thumb || thumb.indexOf('data:') === 0) {
        var real = thumbOf(href, lib);
        if (real && real !== href && real.indexOf('data:') !== 0) {
          entry.thumb = real;
          changed = true;
        }
      }
      out.push(entry);
    });
    return {items: out, changed: changed};
  }

  function toggleFav(item) {
    if (!item || !item.href) return;
    var lib = item.lib || LIB_ID;
    var href = item.href;
    var at = favIndex(item);
    if (at >= 0) {
      // 取消收藏也要确认（用户要求）；只动收藏夹，不碰本地文件
      ask(T('favRemoveAsk'), T('favRemove')).then(function (ok) {
        if (!ok) return;
        var idx = favIndex(item);
        if (idx < 0) return;
        FAV.splice(idx, 1);
        renderFav();
        saveFav();
        toast(T('unfaved'));
      });
      return;
    }
    FAV.push({lib: lib, href: href,
              thumb: item.thumb || thumbOf(href, lib) || href,
              cap: item.cap || ''});
    renderFav();
    saveFav();
    toast(T('faved', [FAV.length]));
  }

  function renderFavGrid() {
    favGrid.innerHTML = '';
    if (!FAV.length) {
      favGrid.innerHTML = '<div class="empty">' + esc(T('favEmpty')) + '</div>';
      return;
    }
    FAV.forEach(function (item, i) {
      var box = document.createElement('div');
      box.className = 'item';
      box.dataset.href = item.href;
      box.dataset.key = itemKey(item);
      var img = document.createElement('img');
      img.src = itemUrl(item, 'thumb') || itemUrl(item, 'href');
      img.loading = 'lazy';
      setTip(img, 'openFull');
      img.addEventListener('click', function () {
        openFavAt(i);          // 收藏夹整屏留着，关掉灯箱就回到收藏夹
      });
      var no = document.createElement('span');
      no.className = 'no';
      no.textContent = i + 1;
      var del = document.createElement('button');
      del.className = 'del';
      del.type = 'button';
      setTip(del, 'unfavTitle');
      del.textContent = '\u00d7';
      del.addEventListener('click', function (e) {
        e.stopPropagation();
        toggleFav(item);
      });
      box.appendChild(img);
      box.appendChild(no);
      box.appendChild(del);
      favGrid.appendChild(box);
    });
    syncFavBtn();
  }

  // ---- 轮放库 ----
  function libIndex(item) {
    var key = itemKey(item);
    for (var i = 0; i < LIB.length; i++) if (itemKey(LIB[i]) === key) return i;
    return -1;
  }

  function isLib(item) { return !!(item && item.href) && libIndex(item) >= 0; }

  function renderLib() {
    libCount.textContent = LIB.length;
      // 卡片右上角的 ▤：已在库里换成对勾，和「开始轮放」的 ▶ 区分开
    controlFigs.forEach(syncCardLib);
    syncLibBtn();
    renderLibGrid();
  }

  function syncLibBtn() {
    var cur = lbItem ? itemKey(lbItem) : '';
    var on = isLib(lbItem);
    lbLib.querySelector('.en').textContent = I18N.en[on ? 'libOn' : 'libOff'];
    lbLib.querySelector('.zh').textContent = I18N.zh[on ? 'libOn' : 'libOff'];
    lbLib.classList.toggle('on', on);
    Array.prototype.forEach.call(libGrid.children, function (el) {
      if (!el.dataset) return;
      el.classList.toggle('cur', el.dataset.key === cur);
    });
  }

  function saveLib() {
    if (!SERVE) {
      try { localStorage.setItem(LIB_KEY, JSON.stringify(LIB)); } catch (e) { /* 忽略 */ }
      return;
    }
    api('/api/slides', {slides: LIB}).then(function (j) {
      if (j && j.slides) LIB = j.slides;
      renderLib();
    }).catch(function () { toast(T('noServer')); });
  }

  function toggleLib(item) {
    if (!item || !item.href) return;
    var lib = item.lib || LIB_ID;
    var href = item.href;
    var at = libIndex(item);
    if (at >= 0) {
      // 和取消收藏一样先确认：移出轮放库不碰文件，但会改变下次轮放的内容
      ask(T('libRemoveAsk'), T('favRemove')).then(function (ok) {
        if (!ok) return;
        var idx = libIndex(item);
        if (idx < 0) return;
        LIB.splice(idx, 1);
        renderLib();
        saveLib();
        toast(T('libRemoved'));
      });
      return;
    }
    LIB.push({lib: lib, href: href,
              thumb: item.thumb || thumbOf(href, lib) || href,
              cap: item.cap || ''});
    renderLib();
    saveLib();
    toast(T('libAdded', [LIB.length]));
  }

  function renderLibGrid() {
    libGrid.innerHTML = '';
    if (!LIB.length) {
      libGrid.innerHTML = '<div class="empty">' + esc(T('libEmpty')) + '</div>';
      return;
    }
    LIB.forEach(function (item, i) {
      var box = document.createElement('div');
      box.className = 'item';
      box.dataset.href = item.href;
      box.dataset.key = itemKey(item);
      var img = document.createElement('img');
      img.src = itemUrl(item, 'thumb') || itemUrl(item, 'href');
      img.loading = 'lazy';
      setTip(img, 'openFull');
      img.addEventListener('click', function () {
        openLibAt(i);          // 轮放库整屏留着，关掉灯箱就回到轮放库
      });
      var no = document.createElement('span');
      no.className = 'no';
      no.textContent = i + 1;
      var del = document.createElement('button');
      del.className = 'del';
      del.type = 'button';
      setTip(del, 'libUnaddTitle');
      del.textContent = '\u00d7';
      del.addEventListener('click', function (e) {
        e.stopPropagation();
        toggleLib(item);
      });
      box.appendChild(img);
      box.appendChild(no);
      box.appendChild(del);
      libGrid.appendChild(box);
    });
    syncLibBtn();
  }

  function openLibPanel() {
    renderLibGrid();
    libPanel.classList.add('on');
    libPanel.setAttribute('aria-hidden', 'false');
    syncBodyLock();
  }

  function closeLibPanel() {
    libPanel.classList.remove('on');
    libPanel.setAttribute('aria-hidden', 'true');
    syncBodyLock();
  }

  // 一键把收藏夹搬进轮放库（去重），省得一张张加
  function importFavToLib() {
    if (!FAV.length) { toast(T('favEmpty')); return; }
    ask(T('libImportAsk'), T('libImport')).then(function (ok) {
      if (!ok) return;
      var have = {};
      LIB.forEach(function (it) { have[itemKey(it)] = 1; });
      FAV.forEach(function (it) {
        var key = itemKey(it);
        if (have[key]) return;
        have[key] = 1;
        LIB.push({lib: it.lib || 'default', href: it.href, thumb: it.thumb || it.href, cap: it.cap || ''});
      });
      renderLib();
      saveLib();
      toast(T('libImported', [LIB.length]));
    });
  }

  function openFavPanel() {
    renderFavGrid();
    favPanel.classList.add('on');
    favPanel.setAttribute('aria-hidden', 'false');
    syncBodyLock();
  }

  function closeFavPanel() {
    favPanel.classList.remove('on');
    favPanel.setAttribute('aria-hidden', 'true');
    syncBodyLock();
  }

  // 轮放状态：现在只有一种实现 —— Windows 自带的桌面幻灯片放映
  // 注意：.en / .zh 两个 span **各写各的语言**，不要都塞 T() 的返回值。
  // 都塞同一个语言的话，切换语言时这两处不会重渲染，按钮就停在旧语言上
  // （之前「轮放」按钮点了没反应就是这个原因）。各写各的之后，切语言交给
  // CSS 的 html[lang] 自动处理，不需要任何重渲染。
  function setSlide(on) {
    slideRunning = !!on;
    var key = slideRunning ? 'slideStop' : 'slideStart';
    playBtn.querySelector('.en').textContent = I18N.en[key];
    playBtn.querySelector('.zh').textContent = I18N.zh[key];
    playBtn.classList.toggle('running', slideRunning);
    libPlay.querySelector('.en').textContent = I18N.en[key];
    libPlay.querySelector('.zh').textContent = I18N.zh[key];
    libPlay.classList.toggle('primary', !slideRunning);
    libPlay.classList.toggle('running', slideRunning);
  }

  function startSlide() {
    if (!SERVE) { toast(T('slideNeedServe')); return; }
    if (!LIB.length) { toast(T('slideNeedLib')); return; }
    var sec = readSec();
    api('/api/slideshow', {
      action: 'start', interval: sec,
      items: LIB.map(function (it) {
        return {lib: it.lib || 'default', href: it.href, thumb: it.thumb || '', cap: it.cap || ''};
      })
    }).then(function (j) {
      if (j && j.ok) {
        appliedSec = sec;
        setSlide(true);
        toast(T('slideStarted', [sec]));
      } else {
        toast(T('startFail') + ((j && j.error) || T('unknown')));
      }
    }).catch(function () { toast(T('noServer')); });
  }

  function stopSlide() {
    if (!SERVE) return;
    api('/api/slideshow', {action: 'stop'}).then(function (j) {
      setSlide(false);
      toast(j && j.ok ? T('slideStopped') : (T('stopFail') + ((j && j.error) || T('unknown'))));
    }).catch(function () { toast(T('noServer')); });
  }

  // 开页面先拉一次服务端状态：收藏夹 / 间隔 / 轮放是否还在跑
  function loadFav() {
    if (!SERVE) {
      try { FAV = JSON.parse(localStorage.getItem(FAV_KEY) || '[]'); } catch (e) { FAV = []; }
      if (!Array.isArray(FAV)) FAV = [];
      try { LIB = JSON.parse(localStorage.getItem(LIB_KEY) || '[]'); } catch (e) { LIB = []; }
      if (!Array.isArray(LIB)) LIB = [];
      FAV = normalizeList(FAV).items;
      LIB = normalizeList(LIB).items;
      var sec0 = parseInt(localStorage.getItem(SEC_KEY) || '', 10);
      lastSec = (sec0 >= 1 && sec0 <= 86400) ? sec0 : 5;
      libSec.value = lastSec;
      renderFav();
      renderLib();
      LIBRARIES = [{id: 'default', name: '默认图库', path: '', builtin: true, available: true}];
      renderSources();
      return;
    }
    api('/api/state').then(function (j) {
      var nf = normalizeList((j && j.favorites) || []);
      var nl = normalizeList((j && j.slides) || []);
      FAV = nf.items;
      LIB = nl.items;
      var sec = (j && j.interval) || 5;
      lastSec = (sec >= 1 && sec <= 86400) ? sec : 5;
      libSec.value = lastSec;
      setSlide(!!(j && j.running));
      // 老版本把轮放列表塞在 localStorage（wall_plan_v1），现在搬进轮放库（只搬一次）
      if (!LIB.length && LIB_ID === 'default') {
        var old = [];
        try { old = JSON.parse(localStorage.getItem('wall_plan_v1') || '[]'); } catch (e) { old = []; }
        if (Array.isArray(old) && old.length) {
          LIB = normalizeList(old.map(function (it) {
            return {lib: it.lib || 'default', href: it.href, thumb: it.thumb || it.href, cap: it.cap || ''};
          })).items;
          saveLib();
          nl.changed = false;      // saveLib 会把修好的整份列表写回
          toast(T('migrated'));
        }
      }
      renderFav();
      renderLib();
      if (j && Array.isArray(j.libraries) && j.libraries.length) LIBRARIES = j.libraries;
      renderSources();
      if (nf.changed) saveFav();
      // 轮放运行中只在前端修好缩略图展示，不主动整份回写 slides：
      // 老服务端收到 /api/slides 会重建 _slideshow 目录，可能打断正在播放那一张。
      if (nl.changed && !slideRunning) saveLib();
    }).catch(function () {
      libSec.value = 5;
      renderFav();
      renderLib();
      renderSources();
    });
  }

  // ---- 本地图库管理 ----
  // 内置图库是下载目录；本地图库是用户添加的任意本地文件夹。每个图库在
  // app_state.json 里有独立的 favorites/slides/interval，切换时整页打开对应地址。
  function sourceName(lib) {
    return lib && lib.builtin ? T('srcBuiltinName') : ((lib && lib.name) || '');
  }

  function libById(id) {
    for (var i = 0; i < LIBRARIES.length; i++) if (LIBRARIES[i].id === id) return LIBRARIES[i];
    return null;
  }

  function setSrcStatus(msg, isErr) {
    srcStatus.textContent = msg || '';
    srcStatus.classList.toggle('err', !!isErr);
  }

  // 大图库首次加/重扫可能要几十秒：每 400ms 拉一次服务端进度，状态栏显示
  // 「正在生成缩略图… done/total」或「正在生成图库索引…」，避免看起来卡死。
  var srcPollTimer = 0;
  function stopSrcProgress() {
    if (srcPollTimer) { clearInterval(srcPollTimer); srcPollTimer = 0; }
  }
  function startSrcProgress() {
    stopSrcProgress();
    srcPollTimer = setInterval(function () {
      api('/api/state').then(function (j) {
        var p = j && j.progress;
        if (!p || !p.active) return;
        if (p.phase === 'index') setSrcStatus(T('srcIndexing'));
        else if (p.total) setSrcStatus(T('srcScanningProgress', [p.done, p.total]));
      }).catch(function () { /* 下一次再试 */ });
    }, 400);
  }

  function renderSources() {
    srcList.innerHTML = '';
    LIBRARIES.forEach(function (lib) {
      var row = document.createElement('div');
      row.className = 'srcrow' + (lib.id === LIB_ID ? ' active' : '');
      row.dataset.lib = lib.id;
      var meta = document.createElement('div');
      meta.className = 'meta';
      var name = document.createElement('div');
      name.className = 'name';
      var nm = document.createElement('span');
      nm.className = 'nm';
      nm.textContent = sourceName(lib);
      name.appendChild(nm);
      function badge(cls, text) {
        var b = document.createElement('span');
        b.className = 'badge ' + cls;
        b.textContent = text;
        name.appendChild(b);
      }
      if (lib.id === LIB_ID) badge('cur', T('srcCurrent'));
      if (lib.builtin) badge('builtin', T('srcBuiltin'));
      if (!lib.available) badge('missing', T('srcMissing'));
      var p = document.createElement('div');
      p.className = 'path';
      p.textContent = lib.path || '';
      p.title = lib.path || '';
      meta.appendChild(name);
      meta.appendChild(p);

      var acts = document.createElement('div');
      acts.className = 'acts';
      if (lib.id !== LIB_ID) {
        var openBtn = document.createElement('button');
        openBtn.type = 'button';
        openBtn.className = 'primary';
        openBtn.textContent = T('srcOpen');
        openBtn.disabled = !lib.available;
        openBtn.addEventListener('click', function (e) { e.stopPropagation(); goLibrary(lib.id, false); });
        acts.appendChild(openBtn);
      }
      if (!lib.builtin) {
        var rs = document.createElement('button');
        rs.type = 'button';
        rs.textContent = T('srcRescan');
        rs.disabled = !lib.available;
        rs.addEventListener('click', function (e) { e.stopPropagation(); rescanLibrary(lib, rs); });
        acts.appendChild(rs);
        var rm = document.createElement('button');
        rm.type = 'button';
        rm.className = 'remove';
        rm.textContent = T('srcRemove');
        rm.addEventListener('click', function (e) { e.stopPropagation(); removeLibrary(lib); });
        acts.appendChild(rm);
      }
      row.appendChild(meta);
      row.appendChild(acts);
      srcList.appendChild(row);
    });
  }

  function openSources() {
    renderSources();
    setSrcStatus('');
    srcPanel.classList.add('on');
    srcPanel.setAttribute('aria-hidden', 'false');
    syncBodyLock();
  }

  function closeSources() {
    srcPanel.classList.remove('on');
    srcPanel.setAttribute('aria-hidden', 'true');
    syncBodyLock();
  }

  function goLibrary(id, force) {
    if (!force && id === LIB_ID) { closeSources(); return; }
    leavingForLibrary = true;
    setSrcStatus(T('srcOpening'));
    location.href = id === 'default'
      ? '/wall.html'
      : '/local/' + encodeURIComponent(id) + '/wall.html';
  }

  function srcErr(j, prefix) {
    if (j && j.error === 'not found') return T('srcNeedRestart');
    return prefix + ((j && j.error) || T('unknown'));
  }

  function rescanLibrary(lib, btn) {
    if (!SERVE) { setSrcStatus(T('noServer'), true); return; }
    btn.disabled = true;
    setSrcStatus(T('srcScanning'));
    startSrcProgress();
    api('/api/libraries/rescan', {id: lib.id}).then(function (j) {
      stopSrcProgress();
      btn.disabled = false;
      if (!j || !j.ok) {
        var msg = srcErr(j, T('srcSaveFail'));
        setSrcStatus(msg, true);
        toast(msg);
        return;
      }
      LIBRARIES = j.libraries || LIBRARIES;
      var cur = libById(lib.id) || lib;
      var text = T('srcRescanned', [sourceName(cur), j.images]);
      toast(text);
      if (lib.id === LIB_ID) { goLibrary(lib.id, true); return; }
      renderSources();
      setSrcStatus(text);
    }).catch(function () {
      stopSrcProgress();
      btn.disabled = false;
      setSrcStatus(T('noServer'), true);
      toast(T('noServer'));
    });
  }

  function removeLibrary(lib) {
    if (!SERVE) { setSrcStatus(T('noServer'), true); return; }
    var nm = sourceName(lib);
    ask(T('srcRemoveAsk', [nm]), T('srcRemove')).then(function (ok) {
      if (!ok) return;
      api('/api/libraries/remove', {id: lib.id}).then(function (j) {
        if (!j || !j.ok) {
          var msg = srcErr(j, '');
          setSrcStatus(msg, true);
          toast(msg);
          return;
        }
        LIBRARIES = j.libraries || LIBRARIES;
        if (j.favorites) FAV = normalizeList(j.favorites).items;
        if (j.slides) LIB = normalizeList(j.slides).items;
        if (j.running !== undefined) setSlide(!!j.running);
        renderFav();
        renderLib();
        toast(T('srcRemoved', [nm]));
        if (lib.id === LIB_ID) { goLibrary('default', true); return; }
        renderSources();
        setSrcStatus(T('srcRemoved', [nm]));
      }).catch(function () {
        setSrcStatus(T('noServer'), true);
        toast(T('noServer'));
      });
    });
  }

  function addLocalLibrary(e) {
    if (e && e.preventDefault) e.preventDefault();
    var rawPath = srcPath.value.trim();
    if (!rawPath) {
      setSrcStatus(T('srcNeedPath'), true);
      srcPath.focus();
      return;
    }
    if (!SERVE) { setSrcStatus(T('noServer'), true); return; }
    srcAddBtn.disabled = true;
    setSrcStatus(T('srcScanning'));
    startSrcProgress();
    api('/api/libraries/add', {path: rawPath, name: srcName.value.trim()}).then(function (j) {
      stopSrcProgress();
      srcAddBtn.disabled = false;
      if (!j || !j.ok) {
        var msg = srcErr(j, T('srcSaveFail'));
        setSrcStatus(msg, true);
        toast(msg);
        return;
      }
      LIBRARIES = j.libraries || LIBRARIES;
      srcPath.value = '';
      srcName.value = '';
      toast(T(j.created ? 'srcAdded' : 'srcExists', [j.library.name, j.images]));
      goLibrary(j.library.id, true);
    }).catch(function () {
      stopSrcProgress();
      srcAddBtn.disabled = false;
      setSrcStatus(T('noServer'), true);
      toast(T('noServer'));
    });
  }

  // 系统文件夹选择框：由本地服务弹原生 IFileOpenDialog，选中后只把路径填进输入框，
  // 是否加入图库仍由用户点「添加并打开」确认。
  var srcPickBusy = false;
  function pickLocalFolder() {
    if (!SERVE) { setSrcStatus(T('noServer'), true); return; }
    if (srcPickBusy) return;
    srcPickBusy = true;
    srcPickBtn.disabled = true;
    setSrcStatus(T('srcPicking'));
    api('/api/libraries/pick-folder', {initial: srcPath.value.trim(), lang: LANG}).then(function (j) {
      srcPickBusy = false;
      srcPickBtn.disabled = false;
      if (j && j.cancelled) { setSrcStatus(''); return; }
      if (!j || !j.ok) {
        setSrcStatus(srcErr(j, T('srcPickFail')), true);
        return;
      }
      if (j.path) {
        srcPath.value = j.path;
        try {
          srcPath.focus();
          srcPath.setSelectionRange(j.path.length, j.path.length);
        } catch (err) { /* 忽略 */ }
        setSrcStatus(T('srcPicked'));
      }
    }).catch(function () {
      srcPickBusy = false;
      srcPickBtn.disabled = false;
      setSrcStatus(T('noServer'), true);
    });
  }
  if (srcPickBtn) srcPickBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    pickLocalFolder();
  });

  document.getElementById('srcBtn').addEventListener('click', function (e) {
    e.stopPropagation();
    if (srcPanel.classList.contains('on')) closeSources();
    else openSources();
  });
  document.getElementById('srcClose').addEventListener('click', function (e) {
    e.stopPropagation();
    closeSources();
  });
  srcPanel.addEventListener('click', function (e) {
    if (e.target === srcPanel) closeSources();
  });
  srcForm.addEventListener('submit', addLocalLibrary);

  favBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    if (favPanel.classList.contains('on')) closeFavPanel();
    else openFavPanel();
  });

  playBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    if (slideRunning) stopSlide();
    else startSlide();
  });

  libBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    if (libPanel.classList.contains('on')) closeLibPanel();
    else openLibPanel();
  });

  libPlay.addEventListener('click', function (e) {
    e.stopPropagation();
    if (slideRunning) stopSlide();
    else startSlide();
  });

  document.getElementById('libClose').addEventListener('click', function (e) {
    e.stopPropagation();
    closeLibPanel();
  });

  document.getElementById('libClear').addEventListener('click', function (e) {
    e.stopPropagation();
    if (!LIB.length) return;
    ask(T('libClearAsk'), T('clear')).then(function (ok) {
      if (!ok) return;
      LIB = [];
      renderLib();
      saveLib();
      toast(T('libCleared'));
    });
  });

  document.getElementById('libImport').addEventListener('click', function (e) {
    e.stopPropagation();
    importFavToLib();
  });

  document.getElementById('favClose').addEventListener('click', function (e) {
    e.stopPropagation();
    closeFavPanel();
  });

  document.getElementById('favClear').addEventListener('click', function (e) {
    e.stopPropagation();
    if (!FAV.length) return;
    ask(T('clearAsk'), T('clear')).then(function (ok) {
      if (!ok) return;
      FAV = [];
      renderFav();
      saveFav();
      toast(T('cleared'));
    });
  });

  libSec.addEventListener('change', applyInterval);
  libSec.addEventListener('blur', applyInterval);
  libSec.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); libSec.blur(); }
  });

  document.addEventListener('keydown', function (e) {
    // 灯箱开着时 Esc 只关灯箱（那个监听器注册得晚，先在这里让开）
    if (e.key !== 'Escape' || lb.classList.contains('on')) return;
    if (srcPanel.classList.contains('on')) closeSources();
    else if (favPanel.classList.contains('on')) closeFavPanel();
    else if (libPanel.classList.contains('on')) closeLibPanel();
  });

  // ---- 删除图片：确认 → 服务端删文件 + 重建索引 → 页面上把这张抹掉 ----
  var cf = document.getElementById('cf');
  var cfMsg = document.getElementById('cfMsg');
  var cfOk = document.getElementById('cfOk');
  var cfNo = document.getElementById('cfNo');

  function ask(msg, okLabel) {
    return new Promise(function (resolve) {
      cfMsg.textContent = msg;
      cfOk.innerHTML = '<span class="en"></span><span class="zh"></span>';
  var okText = okLabel || T('confirm');
  cfOk.querySelector('.en').textContent = okText;
  cfOk.querySelector('.zh').textContent = okText;
      cf.classList.add('on');
      cf.setAttribute('aria-hidden', 'false');
      syncBodyLock();
      function finish(v) {
        cf.classList.remove('on');
        cf.setAttribute('aria-hidden', 'true');
        syncBodyLock();
        cfOk.removeEventListener('click', yes);
        cfNo.removeEventListener('click', no);
        document.removeEventListener('keydown', onKey, true);
        resolve(v);
      }
      function yes(e) { e.stopPropagation(); finish(true); }
      function no(e) { e.stopPropagation(); finish(false); }
      function onKey(e) {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(false); }
      }
      cfOk.addEventListener('click', yes);
      cfNo.addEventListener('click', no);
      document.addEventListener('keydown', onKey, true);
    });
  }

  // 从 figures / DOM 里摘掉一张（不碰服务端）
  function dropFigure(href) {
    for (var i = 0; i < figures.length; i++) {
      var a = figures[i].querySelector('.shot');
      if (a && a.getAttribute('data-href') === href) {
        var f = figures[i];
        dropCardControls(f);
        var q = masonryQueue.indexOf(f);
        if (q >= 0) masonryQueue.splice(q, 1);
        f.remove();
        figures.splice(i, 1);
        masonryRepack = true;
        return true;
      }
    }
    return false;
  }

  function deleteImage(info) {
    var href = info && info.href;
    if (!href) return;
    var owner = (info && info.lib) || LIB_ID;
    var deletedKey = owner + '|' + href;
    if (!SERVE) { toast(T('deleteNeedServe')); return; }
    ask(T('deleteAsk'), T('del')).then(function (ok) {
      if (!ok) return;
      toast(T('deleting'));
      api('/api/delete', {path: href, lib: owner}).then(function (j) {
        if (!j || !j.ok) { toast(T('deleteFail') + ((j && j.error) || T('unknown'))); return; }
        if (owner === LIB_ID) { dropFigure(href); apply(); }
        if (j.favorites) FAV = j.favorites;
        if (j.slides) LIB = j.slides;
        renderFav();
        renderLib();
        // 灯箱里正看着这张：换成当前位次上的下一张，没有了就关掉
        if (lb.classList.contains('on') && lbItem && itemKey(lbItem) === deletedKey) {
          var list = currentList();
          if (list.length) showAt(lbAt); else closeLb();
        }
        toast(T('deleted', [j.images == null ? '?' : j.images]));
      }).catch(function () { toast(T('noServer')); });
    });
  }

  // 灯箱里的「收藏 / 已收藏」
  lbFav.addEventListener('click', function (e) {
    e.stopPropagation();
    if (!lbItem) return;
    toggleFav(lbItem);
  });

  // 灯箱里的「加入 / 移出轮放库」
  lbLib.addEventListener('click', function (e) {
    e.stopPropagation();
    if (!lbItem) return;
    toggleLib(lbItem);
  });

  // 灯箱底部：设为壁纸 / 打开位置 / 删除 都要有本地服务
  var lbReveal = document.getElementById('lbReveal');
  var lbDel = document.getElementById('lbDel');
  if (!SERVE) {
    [lbWall, lbReveal, lbDel].forEach(function (b) {
      b.disabled = true;
      b.style.opacity = '.45';
      b.style.cursor = 'default';
      b.setAttribute('data-t', 'needServe');
    });
  } else {
    lbWall.addEventListener('click', function (e) {
      e.stopPropagation();
      setWall(lbItem);
    });
    lbReveal.addEventListener('click', function (e) {
      e.stopPropagation();
      if (!lbItem || !lbItem.href) return;
      api('/api/reveal', {path: lbItem.href, lib: lbItem.lib || 'default'}).then(function () { toast(T('revealed')); })
        .catch(function () { toast(T('noServer')); });
    });
    lbDel.addEventListener('click', function (e) {
      e.stopPropagation();
      if (!lbItem) return;
      deleteImage(lbItem);
    });
  }

  loadFav();

  // ---- 缩略图右键菜单 ----
  var toastEl = document.getElementById('toast');
  var toastTimer = null;

  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('on'); }, 2200);
  }

  function setWall(item) {
    if (!SERVE || !item || !item.href) return;
    toast(T('wallpapering'));
    api('/api/wallpaper', {path: item.href, lib: item.lib || 'default', style: 'fill'}).then(function (j) {
      if (!j || !j.ok) { toast(T('wallpaperFail') + ((j && j.error) || T('unknown'))); return; }
      var was = slideRunning;
      if (j.slideshow) setSlide(!!j.slideshow.running);
      else setSlide(false);
      toast(was && !slideRunning ? T('wallpaperOkStop') : T('wallpaperOk'));
    }).catch(function () { toast(T('noServer')); });
  }

  document.addEventListener('keydown', function (e) {
    if (!lb.classList.contains('on')) return;
    if (e.key === 'ArrowLeft') { e.preventDefault(); showAt(lbAt - 1); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); showAt(lbAt + 1); }
    else if (e.key === 'Escape') { e.preventDefault(); closeLb(); }
  });

  // 开关菜单不进历史：后退只用来「退回上一级筛选」
  btn.addEventListener('click', function (e) {
    e.stopPropagation();
    if (open) { closeAll(); return; }
    openPanel();
  });

  document.addEventListener('click', function () {
    if (open) closeAll();
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && open) closeAll();
  });

  // 浏览器的前进/后退：原生行为，按历史记录走。
  // 勾选本身走 replaceState，不进历史，所以后退永远是「回上一页」，不会一步步回退勾选。
  window.addEventListener('popstate', function (e) {
    restore(e.state || { sel: [] });
  });

  // 点窗口右上角的 × 要「彻底关掉程序」：窗口消失时给本地服务发一个下班信号。
  // 服务端会等 0.9 秒，这期间有新页面请求（就是按了 F5）就不退。
  window.addEventListener('beforeunload', function () {
    if (!SERVE || leavingForLibrary) return;
    try {
      navigator.sendBeacon('/api/quit?t=' + encodeURIComponent(SERVE.token));
    } catch (e) { /* 没有 sendBeacon 时靠服务端的进程守望兜底 */ }
  });

  // 初始状态：URL 带 #s= 就按它恢复，否则从「全部」开始
  var boot = decodeHash();
  try { history.replaceState(boot, '', stateHash(boot.sel)); } catch (err) { /* ignore */ }
  restore(boot);
  applyLang();      // 定下 <html lang>、补 title、按语言重写按钮文案
})();
</script></html>""")


# 分级目录名 → 英文显示名。**只用于显示**：data-purity 属性、磁盘路径、筛选匹配
# 一律用原名，否则前端按 data 属性筛就匹配不上了。
PURITY_EN = {
    "全年龄": "sfw", "擦边": "sketchy", "全年龄+擦边": "sfw+sketchy",
    "NSFW": "NSFW", "擦边+NSFW": "sketchy+NSFW",
    "全年龄+NSFW": "sfw+NSFW", "全年龄+擦边+NSFW": "sfw+sketchy+NSFW",
    "未知": "unknown",
}


def _purity_span(purity: str) -> str:
    """分级名做成中英两份，由 CSS 的 html[lang] 决定显示哪个。

    用户改过 purity_dir_names（比如自己起名 sfw/sketchy）时映射表命中不了，
    原样输出 —— 那种情况下本来也不该翻。
    """
    en = PURITY_EN.get(purity)
    if not en or en == purity:
        return purity
    return f'<span class="en">{en}</span><span class="zh">{purity}</span>'


def _ratio_label(ratio: str) -> str:
    """ratio_16_9 → 16:9、ratio_0_70 → 0.70、ratio_other → other。

    纯格式化，中英共用。目录名里下划线兼作「预设比例」和「小数」两种含义：
    预设是 ratio_16_9（16:9），算出来的是 ratio_0_70（0.70）。判据是第二段长度 ——
    两位数字的是小数，一位的是比例。
    """
    if not ratio.startswith("ratio_"):
        return ratio
    body = ratio[len("ratio_"):]
    if body == "other":
        return "other"
    a, _, b = body.partition("_")
    if not b:
        return body
    if (a == "0" and len(b) == 2) or (a == "1" and len(b) == 2 and int(b) >= 10):
        return f"{a}.{b}"
    return f"{a}:{b}"


def _rel(target: Path, base: Path) -> str:
    """相对 base 的路径（正斜杠）。跨盘符时退回绝对路径。

    os.path.relpath 在 Windows 上遇到不同盘会直接 ValueError，`-o` 指到别的盘就崩；
    绝对路径在 file:// 页面和 wall_serve 里都能正常加载。
    """
    try:
        return os.path.relpath(target, base).replace("\\", "/")
    except ValueError:
        return Path(target).resolve().as_posix()


# 页面模板指纹：CSS/JS/HTML 结构任意一处改动都会改变它，render_page 把它写进
# <meta name="wall-template">。wall_serve 用这个值判断默认/本地图库的缓存页是不是
# 旧模板生成的——本地图库的 wall.html 只在图片变化时才重建，旧模板会把跨图库的
# 收藏缩略图拼成相对地址，切到本地图库后内置图库的图片就全部加载失败。
PAGE_TEMPLATE_ID = hashlib.sha256(PAGE.template.encode("utf-8")).hexdigest()[:16]


def render_page(entries, tree, title: str, base_dir: Path, keep_category: bool = True,
                builtin_default: bool = False) -> str:
    if builtin_default:
        # 内置图库和本地图库一样显示别名；这是内置图库的固定显示名（随语言切换）
        title_html = '<span class="en">Default library</span><span class="zh">默认图库</span>'
    else:
        title_html = _html.escape(str(title))
    cards = []
    for path, collection, cat, ratio, res, width, height, purity in entries:
        rel_from_coll = path.relative_to(collection).as_posix()
        thumb = collection / "_thumbs" / W.thumb_name_for(rel_from_coll)
        target = thumb if thumb.exists() else path
        thumb_ref = _rel(target, base_dir)
        href = _rel(path, base_dir)
        size_mb = path.stat().st_size / 1024 / 1024
        dims = f"{width}x{height}" if width else "?"
        head = f"{_purity_span(purity)} · " if purity else ""
        cap = (f'<span class="cap-main">{dims} · {size_mb:.1f} MB</span>'
               f'<br><span class="cap-sub">{head}{_ratio_label(ratio)} / {res}</span>')
        cards.append(
            f'<figure data-cat="{cat}" data-purity="{purity}" '
            f'data-ratio="{ratio}" data-res="{res}">'
            f'<button type="button" class="shot" data-href="{href}" '
            f'aria-label="查看大图 / View image">'
            f'<span class="thumb" data-src="{thumb_ref}"'
            + (f' style="aspect-ratio:{width}/{height}"' if width and height
               else ' style="aspect-ratio:16/9"')
            + f'</span></button>'
            f"<figcaption>{cap}</figcaption></figure>"
        )

    data = {"total": len(cards), "nodes": build_menu_nodes(tree, keep_category)}
    return PAGE.safe_substitute(
        title=title_html,
        total=len(cards),
        cards="".join(cards),
        data=json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        template_id=PAGE_TEMPLATE_ID,
    )


def build_index(root: Path, out: Path = None, per_category: bool = False) -> dict:
    """生成索引页。

    per_category=True 是 `--each` 用的：root 本身就是某个分类目录，页面里只有它自己，
    菜单省掉「分类」这一层；正常汇总页永远保留分类层（哪怕只有一个分类）。
    """
    root = Path(root).expanduser().resolve()
    # 不传 out 时写到 root 自己目录下 —— 命令行 `build_index.py 某个目录` 只影响那个目录，
    # 不会把主索引（Config.index_out）覆盖掉。不带参数时 root 就是 index_root，
    # 结果仍是 index_root/wall.html，和原来完全一致。
    out_file = Path(out) if out else (root / "wall.html")
    keep_category = not per_category
    builtin_default = (root == Path(W.CONFIG.index_root).expanduser().resolve()
                       and out_file.parent.resolve() == root)

    images, groups = collect(root)

    # 一张图都没有也照样写一个空页面：新解压的包第一次打开 run-serve 时，
    # 没有 wall.html 会直接报错退出，用户就卡在第一步了。
    if not images:
        title = out_file.parent.name if out_file.parent != root else root.name
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(render_page([], {}, title, out_file.parent, keep_category,
                                        builtin_default=builtin_default),
                            encoding="utf-8")
        return {"images": 0, "categories": 0, "ratios": 0, "resolutions": 0,
                "thumbs": {}, "output": out_file}

    # 缩略图缺的当场补，否则页面里会留一堆原图直连（几十 MB 一张）。
    # 所有分类放进同一个线程池生成缺失缩略图，集合之间不再互相等最慢的大图
    tstats = W.ensure_thumbs_many(groups) if groups else {}
    thumbs = {key: tstats.get(key, 0) for key in ("made", "reused", "total")}

    tree, entries = build_entries(images, root)
    title = out_file.parent.name if out_file.parent != root else root.name
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(render_page(entries, tree, title, out_file.parent, keep_category,
                                    builtin_default=builtin_default),
                        encoding="utf-8")

    # 统计：树可能是「分类→分级→比例→分辨率」，也可能是老结构，两种都走一遍
    def ratio_tables():
        for node in tree.values():
            if node.get("purities"):
                for pnode in node["purities"].values():
                    yield pnode.get("ratios", {})
            yield node.get("ratios", {})

    tables = list(ratio_tables())
    all_ratios = {r for t in tables for r in t}
    all_res = {res for t in tables for r in t.values() for res in r["reses"]}
    return {
        "images": len(entries),
        "categories": len(tree),
        "ratios": len(all_ratios),
        "resolutions": len(all_res),
        "thumbs": thumbs,
        "output": out_file,
    }


def build_each(root: Path) -> list:
    """root 下每个分类目录各生成一份 wall.html（只含本目录的图）。

    per_category=True：页面里就它一个分类，菜单省掉「分类」这一层。
    """
    root = Path(root).expanduser().resolve()
    _, groups = collect(root)
    results = []
    for collection in sorted(groups):
        stats = build_index(collection, collection / "wall.html", per_category=True)
        if stats["output"]:
            results.append(stats)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=None,
                    help="要汇总的根目录，默认 Config.index_root")
    ap.add_argument("-o", "--out", default=None,
                    help="输出的 html 路径，默认 <root>/wall.html")
    ap.add_argument("--each", action="store_true",
                    help="root 下每个分类目录各生成一份 wall.html")
    args = ap.parse_args()

    root = Path(args.root) if args.root else W.CONFIG.index_root

    if args.each:
        results = build_each(root)
        if not results:
            raise SystemExit(f"{root} 下没有图片")
        for stats in results:
            print(f"{stats['output']}  {stats['images']} 张 / "
                  f"{stats['ratios']} 比例 / {stats['resolutions']} 分辨率档")
        print(f"共 {len(results)} 个分类，缩略图新建 {sum(s['thumbs']['made'] for s in results)}")
        return

    stats = build_index(root, Path(args.out) if args.out else None)
    if not stats["output"]:
        raise SystemExit(f"{root} 下没有图片")
    print(f"输出      : {stats['output']}")
    print(f"图片      : {stats['images']} 张")
    print(f"分类      : {stats['categories']} 个")
    print(f"比例      : {stats['ratios']} 个")
    print(f"分辨率档  : {stats['resolutions']} 个")
    print(f"缩略图    : 新建 {stats['thumbs']['made']}，复用 {stats['thumbs']['reused']}")


if __name__ == "__main__":
    main()
