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


PAGE = Template("""<!doctype html><html lang="en"><meta charset="utf-8">
<title>wallhaven-gallery</title>
<style>
 :root{
   --bg:#0d0f12; --bar:rgba(15,17,21,.88); --line:#23262c; --ink:#e6e8eb;
   --muted:#8b919b; --accent:#4a86d8; --accent-2:#5c9be8; --card:#15181d;
 }
 *{box-sizing:border-box}
 /* body 不能给固定高度：它一旦是 100%（= 一屏），.bar 的 sticky 只在一屏内有效，
    往下滚就跟着跑了。height:auto + min-height:100% 才让 sticky 覆盖整页。 */
 html{height:100%}
 body{height:auto;min-height:100%}
 body{background:radial-gradient(1200px 600px at 15% -10%,#161b23 0%,var(--bg) 55%) fixed,
      var(--bg);
      color:var(--ink);margin:0;padding:0 22px 28px;
      font:13.5px/1.55 "Segoe UI","Microsoft YaHei",system-ui,sans-serif;
      -webkit-font-smoothing:antialiased}
 ::-webkit-scrollbar{width:10px;height:10px}
 ::-webkit-scrollbar-thumb{background:#2b2f37;border-radius:6px}
 ::-webkit-scrollbar-thumb:hover{background:#3a4048}
 ::-webkit-scrollbar-track{background:transparent}

 .bar{position:sticky;top:0;z-index:60;display:flex;align-items:center;gap:12px;
      padding:12px 0 13px;margin-bottom:4px;
      background:var(--bar);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
      border-bottom:1px solid var(--line);
      box-shadow:0 8px 18px -14px rgba(0,0,0,.9)}
 h1{font-size:15px;font-weight:600;letter-spacing:.02em;margin:0 10px 0 0;color:#f2f4f7}
 h1::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;
            background:var(--accent);margin-right:8px;vertical-align:1px}
 /* 张数显示：做成小胶囊，数字放大加亮 —— 筛选之后一眼能看到剩几张 */
 .hint{color:#9aa4b2;font-size:12.5px;margin-left:auto;white-space:nowrap;
   padding:5px 12px;border:1px solid #2a3038;border-radius:999px;background:#161a20;
   display:flex;align-items:center;gap:4px;transition:border-color .15s,background .15s}
 .hint b{color:#f2f5f9;font-size:15px;font-weight:700;font-variant-numeric:tabular-nums;
   line-height:1;padding:0 1px}
 /* 正在筛选（显示数 ≠ 总数）时整块变蓝，和「全部」一眼区分 */
 .hint.filtered{border-color:#3d6d9e;background:#152232;color:#a8c6e4}
 .hint.filtered b{color:#8cc0f5}

 /* ---- 向右弹出的菜单链 ---- */
 .pick{position:relative}
 .pick>button{background:#181b21;color:var(--ink);border:1px solid #2c313a;border-radius:8px;
   padding:8px 32px 8px 13px;font:inherit;cursor:pointer;min-width:210px;text-align:left;
   position:relative;max-width:min(520px,68vw);white-space:nowrap;overflow:hidden;
   text-overflow:ellipsis;transition:border-color .15s,background .15s}
 .pick>button:hover{background:#1e222a;border-color:#3b4250}
 .pick>button::after{content:"▾";position:absolute;right:11px;opacity:.65}
 .menu{position:absolute;min-width:236px;max-width:360px;max-height:64vh;overflow:auto;
   background:#12151a;border:1px solid #2b3038;border-radius:10px;padding:6px;z-index:20;
   box-shadow:0 18px 44px rgba(0,0,0,.6)}
 .row{padding:3px 3px 3px 11px;border-radius:7px;cursor:pointer;display:flex;
   align-items:center;gap:6px;white-space:nowrap;min-height:42px}
 .row:hover{background:#1c2027}
 .row.on{background:#233a55;color:#fff}
 .row .lbl{overflow:hidden;text-overflow:ellipsis}
 .row .n{color:#777;margin-left:auto;font-size:11px;padding-right:2px}
 /* 展开热区：46×38 的方块，外加行尾整段（见 JS 里的 clientX 判断），别再缩小。
    箭头也要「大 + 亮」：以前 19px / #9a9a9a，深色菜单里几乎看不见。 */
 .row .go{flex:0 0 46px;width:46px;height:38px;line-height:38px;text-align:center;
   color:#c9d6e5;font-size:22px;font-weight:700;border-radius:7px;user-select:none;
   text-shadow:0 0 7px rgba(140,190,250,.45);
   transition:background .12s ease,color .12s ease}
 .row .go:hover{background:#3a5c80;color:#fff}
 .row.expanded .go{color:#fff;background:#33506e}

  /* ---- 树形菜单：分类 → 分级 → 比例 → 分辨率，一级一级缩进展开 ----
     和原来「向右弹出多列」相比，好处是一眼能看见整条路径，不用横着扫。
     节点只有几十个，每次展开整个重渲染，比维护增量 DOM 简单也不会出错。 */
  .menu.tree{min-width:252px;max-width:336px;padding:4px 0}
  .tnode{display:flex;align-items:center;gap:4px;padding:5px 10px 5px 0;
    cursor:pointer;white-space:nowrap;user-select:none}
  .tnode:hover{background:#1c2027}
  .tnode.on{background:#233a55;color:#fff}
  .tnode.part{background:#1b2431}
  .tnode.part .tl{color:#c7d4e4}
  .tnode .tc{flex:0 0 auto;width:14px;height:14px;margin:0 2px 0 0;
    accent-color:#4a86d8;cursor:pointer}
  .tnode .tw{flex:0 0 15px;width:15px;text-align:center;color:#8b919b;font-size:10px;
    line-height:1;user-select:none;cursor:pointer;border-radius:3px}
  .tnode .tw:hover{color:#fff;background:#2c3542}
  .tnode .tw.leaf{visibility:hidden;cursor:default}
  .tnode .tl{flex:1 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}
  .tnode .tn{flex:0 0 auto;color:#6b7280;font-size:11px;padding-left:10px}
  .tnode.on .tn{color:#a9c4e0}


 /* ---- 瀑布流：卡片按自身高度堆叠，矮图下面不留空白 ---- */
 .grid{columns:250px;column-gap:14px;margin-top:18px}
 figure{break-inside:avoid;page-break-inside:avoid;display:inline-block;width:100%;
        margin:0 0 14px;background:var(--card);border:1px solid #1d2127;
        border-radius:10px;overflow:hidden;position:relative;
        transition:border-color .15s,transform .15s}
 figure:hover{border-color:#39414d;transform:translateY(-2px)}
 figure img{width:100%;display:block;background:#101317;object-fit:cover}
 figcaption{padding:7px 10px;font-size:11.5px;color:#9aa1ab;white-space:nowrap;
            overflow:hidden;text-overflow:ellipsis;border-top:1px solid #191d23}
 /* 卡片右上角的收藏心：没收藏时鼠标移上去才出现，收藏过的常显 */
 figure .heart{position:absolute;top:8px;right:8px;z-index:3;width:32px;height:32px;padding:0;
   border-radius:50%;border:1px solid rgba(255,255,255,.28);background:rgba(12,14,18,.66);
   color:#ffd9e4;font:14px/1 "Segoe UI Symbol","Segoe UI",sans-serif;cursor:pointer;
   display:flex;align-items:center;justify-content:center;opacity:0;
   transition:opacity .15s,background .15s,transform .12s,color .15s}
 figure:hover .heart,figure .heart.on{opacity:1}
 figure .heart:hover{background:rgba(60,20,34,.92);transform:scale(1.08);color:#fff}
 figure .heart.on{color:#ff6f95;background:rgba(70,14,32,.86);border-color:#e8608a;
   text-shadow:0 0 8px rgba(255,120,160,.7)}

 /* ---- 看大图：左右翻页，按钮只在鼠标放上去时出现 ---- */
 #lb{position:fixed;inset:0;z-index:100;background:rgba(6,7,9,.96);
     display:flex;align-items:center;justify-content:center;
     padding:40px 0 64px;              /* 顶部 40px 留白给「双击放大」提示，底部给按钮栏 */
     opacity:0;pointer-events:none;transition:opacity .15s ease;
     user-select:none;-webkit-user-select:none}   /* 双击空白处别把图片/文字选中变蓝 */
 #lb.on{opacity:1;pointer-events:auto}
 #lb img{max-width:100vw;max-height:calc(100vh - 104px);width:auto;height:auto;
         object-fit:contain;background:#0b0b0b;border-radius:0;box-shadow:none}
 #lb .cap{position:absolute;left:0;right:0;bottom:0;height:64px;padding:0 18px;font-size:12px;
          color:#a2a9b3;background:#0a0c0f;border-top:1px solid #20242b}
 /* 按钮组永远居中：左边那张图的编号/分辨率再长，也不带偏它 */
 #lb .cap .acts{position:absolute;left:50%;top:0;bottom:0;transform:translateX(-50%);
                display:flex;gap:10px;align-items:center}
 #lbIdx{position:absolute;left:18px;top:0;bottom:0;line-height:64px;max-width:calc(50% - 290px);
        min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 #lb .cap .act{background:var(--accent);color:#fff;border:1px solid #5c9be8;border-radius:999px;
               padding:5px 14px;font:inherit;font-size:12px;cursor:pointer;
               transition:background .15s,transform .1s}
 #lb .cap .act:hover{background:var(--accent-2)}
 #lb .cap .act:active{transform:scale(.97)}
 #lb .cap .act.ghost{background:rgba(30,34,40,.9);border-color:#3a4048;color:#cfd5dd}
 #lb .cap .act.ghost:hover{background:#2b313a;color:#fff}
 #lb .cap .act.on{background:#8a2d49;border-color:#e8608a;color:#fff}
 #lb .cap .act.on:hover{background:#a33a58}
 #lb .cap .act.danger{background:#8a2430;border-color:#c2536f;color:#fff}
 #lb .cap .act.danger:hover{background:#a83244}
 #lb .cap .act[hidden]{display:none}
 #lb .cap .msg{position:absolute;right:18px;top:0;bottom:0;line-height:64px;
              max-width:calc(50% - 290px);overflow:hidden;text-overflow:ellipsis;
              white-space:nowrap;color:#7fb0ea;font-size:12px}
 #lb .nav,#lb .x{position:absolute;opacity:0;transition:opacity .16s ease;
                 background:rgba(18,21,26,.86);border:1px solid #313742;color:#e6e8eb;
                 cursor:pointer;user-select:none;display:flex;align-items:center;
                 justify-content:center;font:inherit;z-index:2;border-radius:12px}
 #lb:hover .nav,#lb:hover .x,#lb.navon .nav,#lb.navon .x{opacity:1}
 #lb .nav{top:50%;transform:translateY(-50%);width:70px;height:140px;font-size:26px}
 #lb .nav:hover{background:rgba(60,90,130,.95);border-color:#4a86d8;color:#fff}
 #lb .prev{left:16px}
 #lb .next{right:16px}
 #lb .x{top:14px;right:14px;width:44px;height:44px;font-size:22px;border-radius:50%}
 #lb .nav:disabled{opacity:0;pointer-events:none}
 /* 双击放大到原始像素：图片不再被 max-width/height 压着，用 transform 拖动 */
 #lb img{cursor:zoom-in;transform-origin:center center;transition:transform .12s ease}
 #lb.zoom img{cursor:grab;max-width:none;max-height:none;transition:none}
 #lb.zoom img.dragging{cursor:grabbing}
 #lb .zoomhint{position:absolute;top:14px;left:14px;font-size:12px;color:#8ab4f8;
               opacity:0;transition:opacity .16s ease;pointer-events:none}
 #lb:hover .zoomhint,#lb.zoom .zoomhint{opacity:1}
 /* 右下角的小提示 */
 #toast{position:fixed;right:18px;bottom:18px;z-index:140;background:#1f3a5c;color:#fff;
        border:1px solid #2b6cb0;border-radius:6px;padding:8px 12px;font-size:12px;
        opacity:0;transform:translateY(8px);transition:opacity .16s,transform .16s;
        pointer-events:none}
 #toast.on{opacity:1;transform:none}
 /* 收藏夹：一整屏，不再是居中弹出的小窗 */
 #fav,#lib{position:fixed;inset:0;z-index:90;display:none;flex-direction:column;
      background:radial-gradient(1200px 600px at 15% -10%,#171c24 0%,#0b0d10 55%) fixed,#0b0d10}
 #fav.on,#lib.on{display:flex}
 #fav .head,#lib .head{padding:14px 22px;border-bottom:1px solid #23262c;display:flex;gap:12px;flex:0 0 auto;            align-items:center;font-size:13px;color:#ddd;background:rgba(15,17,21,.94);
            backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px)}
 #fav .head b,#lib .head b{font-size:15px;color:#fff} #fav .head .grow,#lib .head .grow{flex:1;color:#8b919b;font-size:12px} #fav .grid2,#lib .grid2{flex:1;padding:18px 22px 32px;overflow:auto;display:grid;align-content:start;             grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
 #fav .item,#lib .item{position:relative;background:#15181d;border:1px solid #232830;border-radius:10px;            overflow:hidden;transition:border-color .15s,transform .15s}
 #fav .item:hover,#lib .item:hover{border-color:#3d4552;transform:translateY(-2px)} #fav .item img,#lib .item img{width:100%;height:200px;object-fit:cover;display:block;cursor:zoom-in} #fav .item .del,#lib .item .del{position:absolute;top:6px;right:6px;width:26px;height:26px;border-radius:50%;                 background:rgba(20,20,20,.85);color:#fff;border:1px solid #444;cursor:pointer;
                 font-size:12px;line-height:1;padding:0;display:flex;align-items:center;
                 justify-content:center}
 #fav .item .del:hover,#lib .item .del:hover{background:#b03030;border-color:#d05050} #fav .item .no,#lib .item .no{position:absolute;left:6px;top:6px;background:rgba(20,20,20,.8);color:#aaa;                font-size:11px;padding:1px 6px;border-radius:4px}
 #fav .item.cur,#lib .item.cur{outline:2px solid #3b82c4;outline-offset:-2px} #fav .empty,#lib .empty{grid-column:1/-1;padding:60px 20px;color:#777;font-size:14px;text-align:center} #fav button,#lib button{background:#2a2a2a;color:#ddd;border:1px solid #444;border-radius:6px;
             padding:6px 12px;font:inherit;font-size:12px;cursor:pointer}
 #fav button:hover,#lib button:hover{background:#3a3a3a;color:#fff}
 #fav button.primary,#lib button.primary{background:#2b6cb0;border-color:#3b82c4;color:#fff}
 #fav button.primary:hover,#lib button.primary:hover{background:#3b82c4}
 /* 警告色：停止轮放（运行中）和清空收藏夹共用一个红色渐变，
    和顶栏 .tbtn.running 完全一致 —— 「这两下都会改变现状，想清楚再点」 */
 #fav button.running,#lib button.running,
 #fav button.danger,#lib button.danger{background:linear-gradient(#5f2634,#47202a);border-color:#c96a80;color:#fff}
 #fav button.running:hover,#lib button.running:hover,
 #fav button.danger:hover,#lib button.danger:hover{background:linear-gradient(#6d2c3c,#52242f)}
 /* 「每 X 秒」：胶囊里放一个大号蓝色数字，一眼看到当前周期 */
 #fav .sec,#lib .sec{display:flex;align-items:center;gap:2px;color:#8b919b;font-size:12px;   padding:3px 11px;border:1px solid #2a3038;border-radius:999px;background:#161a20}
 #fav .sec input,#lib .sec input{width:54px;background:transparent;color:#8cc0f5;border:none;   font:inherit;font-size:15px;font-weight:700;text-align:center;padding:1px 0;
   font-variant-numeric:tabular-nums;border-radius:4px}
 #fav .sec input:focus,#lib .sec input:focus{outline:none;color:#fff;background:#1d2836} /* 数字输入框的上下箭头在窄胶囊里很难看，去掉 */
 #fav .sec input::-webkit-outer-spin-button,#lib .sec input::-webkit-outer-spin-button, #fav .sec input::-webkit-inner-spin-button,#lib .sec input::-webkit-inner-spin-button{-webkit-appearance:none;margin:0} /* 顶栏按钮：收藏夹 / 轮放库 / 开始停轮放 */
 .tbtn{flex:0 0 auto;display:inline-flex;align-items:center;gap:6px;height:34px;padding:0 14px;
   background:#181b21;color:var(--ink);border:1px solid #2c313a;border-radius:8px;cursor:pointer;
   font-family:inherit;font-size:13px;font-weight:600;letter-spacing:.02em;white-space:nowrap;
   transition:background .15s,border-color .15s,color .15s}
 .tbtn:hover{background:#1e222a;border-color:#3b4250}
 .tbtn .cnt{color:#ff7fa2;font-weight:700;margin-left:1px}
 .tbtn.on{background:#3a1a26;border-color:#c2536f;color:#ffd7e2}
 .tbtn.running{background:linear-gradient(#5f2634,#47202a);border-color:#c96a80;color:#fff}
 .tbtn.running:hover{background:linear-gradient(#6d2c3c,#52242f)}
 /* 预览图右上角的「加入轮放库」按钮：摆在删除按钮左边 */
 figure .libbtn{position:absolute;top:8px;right:46px;z-index:3;width:32px;height:32px;padding:0;
   border-radius:50%;border:1px solid rgba(255,255,255,.28);background:rgba(12,14,18,.66);
   color:#cfe3ff;font:12px/1 "Segoe UI Symbol","Segoe UI",sans-serif;cursor:pointer;
   display:flex;align-items:center;justify-content:center;opacity:0;
   transition:opacity .15s,background .15s,transform .12s,color .15s}
 figure:hover .libbtn,figure .libbtn.on{opacity:1}
 figure .libbtn:hover{background:rgba(18,44,78,.92);transform:scale(1.08);color:#fff}
 figure .libbtn.on{color:#8cc0f5;background:rgba(14,34,60,.86);border-color:#3b82c4;
   text-shadow:0 0 8px rgba(120,180,255,.7)}
 /* 预览图右上角的删除按钮，摆在收藏心/轮放库按钮左边 */
 figure .kill{position:absolute;top:8px;right:84px;z-index:3;width:32px;height:32px;padding:0;
   border-radius:50%;border:1px solid rgba(255,255,255,.28);background:rgba(12,14,18,.66);
   color:#ffd9e4;font:13px/1 "Segoe UI",sans-serif;cursor:pointer;display:flex;
   align-items:center;justify-content:center;opacity:0;
   transition:opacity .15s,background .15s,transform .12s,color .15s}
 figure:hover .kill{opacity:1}
 figure .kill:hover{background:#8a2430;border-color:#e0556a;color:#fff;transform:scale(1.08)}
 /* 删除确认 */
 #cf{position:fixed;inset:0;z-index:200;display:none;align-items:center;justify-content:center;
     background:rgba(4,5,7,.72)}
 #cf.on{display:flex}
 #cf .box{width:min(470px,92vw);background:#171a1f;border:1px solid #333c48;border-radius:12px;
          padding:18px 20px 16px;box-shadow:0 24px 60px rgba(0,0,0,.65)}
 #cf .msg{font-size:13.5px;line-height:1.65;color:#e6e8eb;margin-bottom:16px;word-break:break-all}
 #cf .row{display:flex;gap:10px;justify-content:flex-end}
 #cf button{padding:7px 16px;border-radius:8px;border:1px solid #3a4048;background:#22262c;
            color:#dfe3e8;font:inherit;font-size:13px;cursor:pointer}
 #cf button:hover{background:#2c313a}
 #cf button.danger{background:#9d2f3f;border-color:#c2536f;color:#fff}
 #cf button.danger:hover{background:#b53a4c}
 /* ---- 层级导航：◀ 上一层 / 面包屑 / 下一层 ▶ ----
     早期是 34x29、#2a2a2a 底、灰掉时 opacity:.45 —— 深色背景上等于看不见。
     现在 48x38、蓝底亮字 + 发光；灰掉也留 .62，还看得出是「暂时不能用」。 */
  .lvlnav{display:flex;align-items:center;gap:5px;min-width:0;flex:0 0 auto}
  .lvlnav .lvl{background:linear-gradient(#33547a,#22334a);color:#eaf3ff;
    border:1px solid #6ea3dc;border-radius:9px;
    width:48px;height:38px;line-height:1;font-size:23px;font-weight:700;cursor:pointer;
    flex:0 0 48px;text-align:center;padding:0;
    box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 2px 10px rgba(0,0,0,.38);
    text-shadow:0 0 9px rgba(150,200,255,.75)}
  .lvlnav .lvl:hover:not(:disabled){background:linear-gradient(#4470a2,#2d5075);
    border-color:#9ccbfa;color:#fff;text-shadow:0 0 11px rgba(200,230,255,.95)}
  .lvlnav .lvl:active:not(:disabled){transform:translateY(1px)}
  .lvlnav .lvl:disabled{opacity:.82;color:#c6d4e2;background:#2a3746;border-color:#4b6076;
    text-shadow:none;box-shadow:none;cursor:default}
  /* 面包屑现在是 .bar 的直接子项（在下拉框前面），渲染宽度不够时自己缩 */
  /* 面包屑之间的 › 分隔符：放大、提亮 */

 /* ---- 语言：两套文案都写在 HTML 里，靠 html[lang] 只显示其中一套 ----
    不用 JS 替换文本，页面首帧就是对的，也不会因为脚本报错导致界面缺字。 */
 html[lang="en"] .zh, html[lang="zh-CN"] .en { display: none !important; }
 .langbtn { background:#181b21;color:var(--ink);border:1px solid #2c313a;border-radius:8px;
            padding:5px 10px;cursor:pointer;font-size:12px;font-family:inherit;white-space:nowrap }
 .langbtn:hover { border-color:var(--accent);color:#fff }
</style>
<div class="bar">
  <h1>$title</h1>
  <div class="pick" id="pick">
    <button id="pickBtn" type="button">All ($total)</button>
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
<div class="grid">$cards</div>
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
      slideNeedServe: 'The slideshow only works when the page is opened via run-serve.cmd',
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
      deleteNeedServe: 'Deleting only works when the page is opened via run-serve.cmd',
      deleteAsk: 'Delete this image from disk? This cannot be undone; the index will be rebuilt.',
      del: 'Delete',
      deleting: 'Deleting, rebuilding index…',
      deleteFail: 'Delete failed: ',
      deleted: 'Deleted, index rebuilt ({0} images)',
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
      libToggle: 'Add / remove from the slideshow library',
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
      needServe: 'Only available when the page is opened via run-serve.cmd',
      openFull: 'Open full screen (paging stays within these favorites)'
    },
    zh: {
      all: '全部',
      showing: '显示 {0} / {1} 张',
      up: '上一层 (退一格)',
      down: '下一层 (回到刚才退出的那层)',
      favorites: '打开收藏夹（整屏看收藏的图）',
      slideshowFav: '用 Windows 幻灯片放映轮放轮放库里的图',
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
      slideNeedServe: '轮放要用 run-serve.cmd 打开页面才能用',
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
      deleteNeedServe: '删除要用 run-serve.cmd 打开页面才能用',
      deleteAsk: '从本地删除这张图片？删掉之后不可恢复，索引会同时重建。',
      del: '删除',
      deleting: '正在删除，重建索引…',
      deleteFail: '删除失败：',
      deleted: '已删除，索引已重建（共 {0} 张）',
      favToggle: '收藏 / 取消收藏',
      favOn: '♥ 已收藏',
      favOff: '♡ 收藏',
      unfavTitle: '取消收藏',
      libEmpty: '轮放库是空的：鼠标放到图片上，点右上角的 ▤；或者打开大图点「加入轮放库」。',
      libAdded: '已加入轮放库（共 {0} 张）',
      libRemoved: '已从轮放库移出',
      libRemoveAsk: '把这张从轮放库移出？（本地文件和收藏都不会动）',
      libOn: '▤ 已在轮放库',
      libOff: '▤ 加入轮放库',
      libToggle: '加入 / 移出轮放库',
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
      needServe: '要用 run-serve.cmd 打开页面才能用',
      openFull: '点开整屏看大图'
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

  // 每次打开页面把图片顺序打乱一次（洗牌）；之后切分类 / 筛选都保持这个顺序，
  // 不会因为你点了下分类就重新乱一遍。
  (function shuffleOnce() {
    var grid = document.querySelector('.grid');
    if (!grid) return;
    var kids = Array.prototype.slice.call(grid.children);
    for (var i = kids.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var tmp = kids[i];
      kids[i] = kids[j];
      kids[j] = tmp;
    }
    kids.forEach(function (k) { grid.appendChild(k); });
  })();

  var figures = Array.prototype.slice.call(document.querySelectorAll('figure'));
  var ROOT_ITEMS = [{l: T('all'), v: '', n: DATA.total}].concat(DATA.nodes);

  // ---- 缩略图内存：滚出很远的卡片把位图释放掉 ----
  // 1952 张缩略图全部解码后 ≈ 500 MB（360×200×4 字节 × 1952），浏览器会一直留着，
  // 笔记本就明显卡。只保留视野附近的图，其余换成 1px 透明占位。
  // 两个观察者留出缓冲带：离视野 2400px 才卸、回到 800px 内才装 —— 同一个阈值
  // 上「载入/卸载」来回切，快速滚动时图片就会闪；中间这一大段什么都不做。
  // 卡片 img 带 aspect-ratio，换成占位图时高度不变，不会触发重排跳动。
  (function watchThumbs() {
    if (!('IntersectionObserver' in window)) return;
    var BLANK = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
    var imgs = Array.prototype.slice.call(document.querySelectorAll('figure img'));
    imgs.forEach(function (img) {
      if (!img.getAttribute('data-src')) img.setAttribute('data-src', img.getAttribute('src') || '');
    });
    function load(img) {
      var real = img.getAttribute('data-src') || '';
      if (real && img.getAttribute('src') !== real) img.setAttribute('src', real);
    }
    function unload(img) {
      if (img.getAttribute('src') !== BLANK) img.setAttribute('src', BLANK);
    }
    var near = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) load(en.target); });
    }, {rootMargin: '800px 0px'});
    var far = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (!en.isIntersecting) unload(en.target); });
    }, {rootMargin: '2400px 0px'});
    imgs.forEach(function (img) { near.observe(img); far.observe(img); });
  })();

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
    figures.forEach(function (f) {
      var ok = qs.length === 0;
      for (var i = 0; !ok && i < qs.length; i++) {
        var q = qs[i];
        ok = f.dataset.cat === q.cat;
        if (ok && q.purity) ok = f.dataset.purity === q.purity;
        if (ok && q.ratio) ok = f.dataset.ratio === q.ratio;
        if (ok && q.res) ok = f.dataset.res === q.res;
      }
      f.style.display = ok ? '' : 'none';
      if (ok) shown++;
    });
    stat.innerHTML = T('showing', ['<b>' + shown + '</b>', figures.length]);
    stat.classList.toggle('filtered', shown !== figures.length);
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
  }

  function openPanel() { treeRender(); }

  function choose(value) {
    closeAll();
    toggleSel(value);
  }

  function closeAll() {
    truncate(0);
    open = false;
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
  var preload = {};

  // 设壁纸只有被 wall_serve.py（http://127.0.0.1）打开时才可用
  var SERVE = (location.protocol === 'http:' && window.__SERVE__) || null;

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

  function figureInfo(f) {
    var a = f.querySelector('a');
    var cap = f.querySelector('figcaption');
    // figcaption 里用 <br> 分两行，转成「 · 」再取纯文本
    var capTxt = cap
      ? cap.innerHTML.replace(/<br\s*\/?>/gi, ' · ').replace(/<[^>]+>/g, '')
          .replace(/\s+/g, ' ').trim()
      : '';
    return {href: a ? a.getAttribute('href') : '', cap: capTxt};
  }

  function currentList() {
    if (lbMode === 'fav') {
      return FAV.map(function (it) { return {href: it.href, cap: it.cap || ''}; });
    }
    if (lbMode === 'lib') {
      return LIB.map(function (it) { return {href: it.href, cap: it.cap || ''}; });
    }
    return shownFigures().map(figureInfo);
  }

  function showAt(i) {
    var list = currentList();
    if (!list.length) { closeLb(); return; }
    lbAt = ((i % list.length) + list.length) % list.length;
    var info = list[lbAt];
    resetZoom();                       // 换图一定复原缩放，别带着上一张的位置
    lbImg.src = info.href;
    lbIdx.textContent = (lbAt + 1) + ' / ' + list.length + (info.cap ? ' · ' + info.cap : '');
    lb.classList.add('on');
    lb.setAttribute('aria-hidden', 'false');
    syncFavBtn();
    // 顺手预取前后各一张，翻页几乎瞬间
    [lbAt + 1, lbAt - 1].forEach(function (k) {
      var j = ((k % list.length) + list.length) % list.length;
      var src = list[j].href;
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
    for (var k = 0; k < list.length; k++) if (list[k].href === info.href) { i = k; break; }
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
    preload = {};          // 关灯箱就把预取的原图放过（4K 图解码一张几十 MB）
  }

  figures.forEach(function (f) {
    var a = f.querySelector('a');
    if (!a) return;
    a.addEventListener('click', function (e) {
      // Ctrl/Cmd/Shift/中键 仍然走浏览器默认（新标签打开原图）
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return;
      e.preventDefault();
      openFigureLb(f);
    });

    // 右上角的收藏心：不点开大图也能收藏
    var heart = document.createElement('button');
    heart.type = 'button';
    heart.className = 'heart';
    heart.textContent = '♡';
    heart.setAttribute('data-t', 'favToggle');
    heart.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var info = figureInfo(f);
      toggleFav(info.href, info.cap);
    });
    f.appendChild(heart);

    // 收藏心左边的「轮放库」：不点开大图也能加/移
    var libAdd = document.createElement('button');
    libAdd.type = 'button';
    libAdd.className = 'libbtn';
    libAdd.textContent = '▶';
    libAdd.setAttribute('data-t', 'libToggle');
    libAdd.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var info = figureInfo(f);
      toggleLib(info.href, info.cap);
    });
    f.appendChild(libAdd);

    // 红心左边的删除：确认后连本地文件一起删，服务端会重建索引
    var kill = document.createElement('button');
    kill.type = 'button';
    kill.className = 'kill';
    kill.textContent = '✕';
    kill.setAttribute('data-t', 'deleteNeedServe');
    kill.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      deleteImage(figureInfo(f));
    });
    f.appendChild(kill);
  });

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

  function api(path, body) {
    if (!SERVE) return Promise.reject(new Error('no-serve'));
    var opt = {headers: {'X-Token': SERVE.token}};
    if (body !== undefined) {
      opt.method = 'POST';
      opt.headers['Content-Type'] = 'application/json';
      opt.body = JSON.stringify(body);
    }
    return fetch(path, opt).then(function (r) { return r.json(); });
  }

  function favIndex(href) {
    for (var i = 0; i < FAV.length; i++) if (FAV[i].href === href) return i;
    return -1;
  }

  function isFav(href) { return !!href && favIndex(href) >= 0; }

  function renderFav() {
    favCount.textContent = FAV.length;
    // 卡片右上角的心
    figures.forEach(function (f) {
      var a = f.querySelector('a');
      var heart = f.querySelector('.heart');
      if (!a || !heart) return;
      var on = isFav(a.getAttribute('href'));
      heart.classList.toggle('on', on);
      heart.textContent = on ? '\u2665' : '\u2661';
    });
    syncFavBtn();
    renderFavGrid();
  }

  function syncFavBtn() {
    var cur = lbImg.getAttribute('src');
    var on = isFav(cur);
    lbFav.querySelector('.en').textContent = I18N.en[on ? 'favOn' : 'favOff'];
    lbFav.querySelector('.zh').textContent = I18N.zh[on ? 'favOn' : 'favOff'];
    lbFav.classList.toggle('on', on);
    Array.prototype.forEach.call(favGrid.children, function (el) {
      if (!el.dataset) return;
      el.classList.toggle('cur', el.dataset.href === cur);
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
  function thumbOf(href) {
    for (var i = 0; i < figures.length; i++) {
      var a = figures[i].querySelector('a');
      if (a && a.getAttribute('href') === href) {
        var im = figures[i].querySelector('img');
        return im ? im.getAttribute('src') : href;
      }
    }
    return href;
  }

  function toggleFav(href, cap, thumb) {
    if (!href) return;
    var at = favIndex(href);
    if (at >= 0) {
      // 取消收藏也要确认（用户要求）；只动收藏夹，不碰本地文件
      ask(T('favRemoveAsk'), T('favRemove')).then(function (ok) {
        if (!ok) return;
        var idx = favIndex(href);
        if (idx < 0) return;
        FAV.splice(idx, 1);
        renderFav();
        saveFav();
        toast(T('unfaved'));
      });
      return;
    }
    FAV.push({href: href, thumb: thumb || thumbOf(href), cap: cap || ''});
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
      var img = document.createElement('img');
      img.src = item.thumb || item.href;
      img.loading = 'lazy';
      img.setAttribute('data-t', 'openFull');
      img.addEventListener('click', function () {
        openFavAt(i);          // 收藏夹整屏留着，关掉灯箱就回到收藏夹
      });
      var no = document.createElement('span');
      no.className = 'no';
      no.textContent = i + 1;
      var del = document.createElement('button');
      del.className = 'del';
      del.type = 'button';
      del.setAttribute('data-t', 'unfavTitle');
      del.textContent = '\u00d7';
      del.addEventListener('click', function (e) {
        e.stopPropagation();
        toggleFav(item.href, item.cap, item.thumb);
      });
      box.appendChild(img);
      box.appendChild(no);
      box.appendChild(del);
      favGrid.appendChild(box);
    });
    syncFavBtn();
  }

  // ---- 轮放库 ----
  function libIndex(href) {
    for (var i = 0; i < LIB.length; i++) if (LIB[i].href === href) return i;
    return -1;
  }

  function isLib(href) { return !!href && libIndex(href) >= 0; }

  function renderLib() {
    libCount.textContent = LIB.length;
    // 卡片右上角的 ▤：在库里显示实心方块
    figures.forEach(function (f) {
      var a = f.querySelector('a');
      var btn = f.querySelector('.libbtn');
      if (!a || !btn) return;
      var on = isLib(a.getAttribute('href'));
      btn.classList.toggle('on', on);
      btn.textContent = on ? '\u25A0' : '\u25B6';
      btn.setAttribute('data-t', on ? 'libUnaddTitle' : 'libToggle');
    });
    syncLibBtn();
    renderLibGrid();
  }

  function syncLibBtn() {
    var cur = lbImg.getAttribute('src');
    var on = isLib(cur);
    lbLib.querySelector('.en').textContent = I18N.en[on ? 'libOn' : 'libOff'];
    lbLib.querySelector('.zh').textContent = I18N.zh[on ? 'libOn' : 'libOff'];
    lbLib.classList.toggle('on', on);
    Array.prototype.forEach.call(libGrid.children, function (el) {
      if (!el.dataset) return;
      el.classList.toggle('cur', el.dataset.href === cur);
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

  function toggleLib(href, cap, thumb) {
    if (!href) return;
    var at = libIndex(href);
    if (at >= 0) {
      // 和取消收藏一样先确认：移出轮放库不碰文件，但会改变下次轮放的内容
      ask(T('libRemoveAsk'), T('favRemove')).then(function (ok) {
        if (!ok) return;
        var idx = libIndex(href);
        if (idx < 0) return;
        LIB.splice(idx, 1);
        renderLib();
        saveLib();
        toast(T('libRemoved'));
      });
      return;
    }
    LIB.push({href: href, thumb: thumb || thumbOf(href), cap: cap || ''});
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
      var img = document.createElement('img');
      img.src = item.thumb || item.href;
      img.loading = 'lazy';
      img.setAttribute('data-t', 'openFull');
      img.addEventListener('click', function () {
        openLibAt(i);          // 轮放库整屏留着，关掉灯箱就回到轮放库
      });
      var no = document.createElement('span');
      no.className = 'no';
      no.textContent = i + 1;
      var del = document.createElement('button');
      del.className = 'del';
      del.type = 'button';
      del.setAttribute('data-t', 'libUnaddTitle');
      del.textContent = '\u00d7';
      del.addEventListener('click', function (e) {
        e.stopPropagation();
        toggleLib(item.href, item.cap, item.thumb);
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
  }

  function closeLibPanel() {
    libPanel.classList.remove('on');
    libPanel.setAttribute('aria-hidden', 'true');
  }

  // 一键把收藏夹搬进轮放库（去重），省得一张张加
  function importFavToLib() {
    if (!FAV.length) { toast(T('favEmpty')); return; }
    ask(T('libImportAsk'), T('libImport')).then(function (ok) {
      if (!ok) return;
      var have = {};
      LIB.forEach(function (it) { have[it.href] = 1; });
      FAV.forEach(function (it) {
        if (have[it.href]) return;
        have[it.href] = 1;
        LIB.push({href: it.href, thumb: it.thumb || it.href, cap: it.cap || ''});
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
  }

  function closeFavPanel() {
    favPanel.classList.remove('on');
    favPanel.setAttribute('aria-hidden', 'true');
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
      items: LIB.map(function (it) { return it.href; })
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
      var sec0 = parseInt(localStorage.getItem(SEC_KEY) || '', 10);
      lastSec = (sec0 >= 1 && sec0 <= 86400) ? sec0 : 5;
      libSec.value = lastSec;
      renderFav();
      renderLib();
      return;
    }
    api('/api/state').then(function (j) {
      FAV = (j && j.favorites) || [];
      LIB = (j && j.slides) || [];
      var sec = (j && j.interval) || 5;
      lastSec = (sec >= 1 && sec <= 86400) ? sec : 5;
      libSec.value = lastSec;
      setSlide(!!(j && j.running));
      // 老版本把轮放列表塞在 localStorage（wall_plan_v1），现在搬进轮放库（只搬一次）
      if (!LIB.length) {
        var old = [];
        try { old = JSON.parse(localStorage.getItem('wall_plan_v1') || '[]'); } catch (e) { old = []; }
        if (Array.isArray(old) && old.length) {
          LIB = old.map(function (it) {
            return {href: it.href, thumb: it.thumb || it.href, cap: it.cap || ''};
          });
          saveLib();
          toast(T('migrated'));
        }
      }
      renderFav();
      renderLib();
    }).catch(function () {
      libSec.value = 5;
      renderFav();
      renderLib();
    });
  }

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

  playBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    if (slideRunning) stopSlide();
    else startSlide();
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
    if (favPanel.classList.contains('on')) closeFavPanel();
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
      function finish(v) {
        cf.classList.remove('on');
        cf.setAttribute('aria-hidden', 'true');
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
      var a = figures[i].querySelector('a');
      if (a && a.getAttribute('href') === href) {
        figures[i].remove();
        figures.splice(i, 1);
        return true;
      }
    }
    return false;
  }

  function deleteImage(info) {
    var href = info && info.href;
    if (!href) return;
    if (!SERVE) { toast(T('deleteNeedServe')); return; }
    ask(T('deleteAsk'), T('del')).then(function (ok) {
      if (!ok) return;
      toast(T('deleting'));
      api('/api/delete', {path: href}).then(function (j) {
        if (!j || !j.ok) { toast(T('deleteFail') + ((j && j.error) || T('unknown'))); return; }
        dropFigure(href);
        if (j.favorites) FAV = j.favorites;
        if (j.slides) LIB = j.slides;
        renderFav();
        renderLib();
        apply();
        // 灯箱里正看着这张：换成当前位次上的下一张，没有了就关掉
        if (lb.classList.contains('on') && lbImg.getAttribute('src') === href) {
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
    var href = lbImg.getAttribute('src');
    if (!href) return;
    var list = currentList();
    var cap = (list[lbAt] && list[lbAt].cap) || '';
    toggleFav(href, cap);
  });

  // 灯箱里的「加入 / 移出轮放库」
  lbLib.addEventListener('click', function (e) {
    e.stopPropagation();
    var href = lbImg.getAttribute('src');
    if (!href) return;
    var list = currentList();
    var cap = (list[lbAt] && list[lbAt].cap) || '';
    toggleLib(href, cap);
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
      setWall(lbImg.getAttribute('src'));
    });
    lbReveal.addEventListener('click', function (e) {
      e.stopPropagation();
      var href = lbImg.getAttribute('src');
      if (!href) return;
      api('/api/reveal', {path: href}).then(function () { toast(T('revealed')); })
        .catch(function () { toast(T('noServer')); });
    });
    lbDel.addEventListener('click', function (e) {
      e.stopPropagation();
      var href = lbImg.getAttribute('src');
      if (!href) return;
      var list = currentList();
      deleteImage({href: href, cap: (list[lbAt] && list[lbAt].cap) || ''});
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

  function setWall(href) {
    if (!SERVE) return;
    toast(T('wallpapering'));
    api('/api/wallpaper', {path: href, style: 'fill'}).then(function (j) {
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
    if (!SERVE) return;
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


def render_page(entries, tree, title: str, base_dir: Path, keep_category: bool = True) -> str:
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
        cap = f"{dims} · {size_mb:.1f} MB<br>{head}{_ratio_label(ratio)} / {res}"
        cards.append(
            f'<figure data-cat="{cat}" data-purity="{purity}" '
            f'data-ratio="{ratio}" data-res="{res}">'
            f'<a href="{href}" target="_blank" rel="noopener">'
            f'<img loading="lazy" decoding="async" src="{thumb_ref}" alt=""'
            + (f' style="aspect-ratio:{width}/{height}"' if width and height else '')
            + f'></a>'
            f"<figcaption>{cap}</figcaption></figure>"
        )

    data = {"total": len(cards), "nodes": build_menu_nodes(tree, keep_category)}
    return PAGE.safe_substitute(
        title=title,
        total=len(cards),
        cards="".join(cards),
        data=json.dumps(data, ensure_ascii=False, separators=(",", ":")),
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

    images, groups = collect(root)

    # 一张图都没有也照样写一个空页面：新解压的包第一次打开 run-serve 时，
    # 没有 wall.html 会直接报错退出，用户就卡在第一步了。
    if not images:
        title = out_file.parent.name if out_file.parent != root else root.name
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(render_page([], {}, title, out_file.parent, keep_category),
                            encoding="utf-8")
        return {"images": 0, "categories": 0, "ratios": 0, "resolutions": 0,
                "thumbs": {}, "output": out_file}

    # 缩略图缺的当场补，否则页面里会留一堆原图直连（几十 MB 一张）。
    thumbs = {"made": 0, "reused": 0, "total": 0}
    for collection in groups:
        stats = W.ensure_thumbs(collection)
        for key in thumbs:
            thumbs[key] += stats.get(key, 0)

    tree, entries = build_entries(images, root)
    title = out_file.parent.name if out_file.parent != root else root.name
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(render_page(entries, tree, title, out_file.parent, keep_category),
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
