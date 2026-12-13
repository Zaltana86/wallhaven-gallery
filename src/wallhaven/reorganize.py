#!/usr/bin/env python3
"""把已有图片按「比例 / 分辨率」重新归类。

用法：
    python reorganize.py <目录> --dry-run     只打印计划，不动文件
    python reorganize.py <目录>               真正移动
    python reorganize.py <目录> --rebuild     顺带重建 wall.html

规则和 wallpaper.py 完全一致：
    <目录>/ratio_16_9/4K/xxx.jpg
分类依据：
    * 比例 -> wallpaper.ratio_bucket()，默认把 16x10 并进 16x9
    * 分辨率 -> wallpaper.resolution_bucket()，按短边分 1080p/1440p/4K/4K_plus

只搬图片文件，_thumbs（缩略图缓存）和 _videos（视频）原地不动。
同盘移动是 rename，不复制数据，5GB 也是秒级。
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wallpaper as W  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
SKIP_DIRS = {"_thumbs", "_videos"}


def dims_of(path: Path):
    """先试文件名里的 _{宽}x{高}，失败再打开图片读。"""
    m = re.search(r"_(\d{3,5})x(\d{3,5})\.[a-z0-9]+$", path.name, re.I)
    if m:
        return int(m.group(1)), int(m.group(2))
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.width, im.height
    except Exception:
        return 0, 0


def unique_target(dest: Path) -> Path:
    """目标已存在时找一个不冲突的名字。"""
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    for i in range(1, 1000):
        candidate = dest.with_name(f"{stem}_{i}{suffix}")
        if not candidate.exists():
            return candidate
    return dest.with_name(f"{stem}_dup{suffix}")


def collect(root: Path):
    """递归收集图片，跳过缓存和视频目录。"""
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="要整理的目录")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不移动")
    ap.add_argument("--rebuild", action="store_true", help="移动后重建 wall.html")
    ap.add_argument("--min-group", type=int, default=0,
                    help="比例分桶少于这么多张时并入 ratio_other，默认 0 = 不合并")
    args = ap.parse_args()

    root = Path(args.folder).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"不是目录: {root}")

    merge = W.CONFIG.ratio_merge
    images = list(collect(root))
    print(f"目录: {root}")
    print(f"图片: {len(images)} 个")
    print(f"合并: {merge or '(不合并)'}")
    print()

    moved = skipped = failed = 0
    plan = {}

    for path in images:
        width, height = dims_of(path)
        if not width or not height:
            failed += 1
            print(f"  [跳过] 读不到尺寸: {path.name}")
            continue

        # 已经按分级分好目录的图，重排时把分级那一层原样保留，
        # 否则 ratio/res 两层会把「全年龄 / 擦边 / NSFW」这一层抹平。
        purity_names = set((W.CONFIG.purity_dir_names or {}).values())
        purity = next((p.name for p in path.parents
                       if p != root and root in p.parents and p.name in purity_names), "")
        base = (root / purity) if purity else root

        dest_dir = base / W.ratio_bucket(width, height, merge) / W.resolution_bucket(width, height)
        dest = dest_dir / path.name

        if path.parent == dest_dir:
            skipped += 1
            continue

        key = str(dest_dir.relative_to(root))
        plan[key] = plan.get(key, 0) + 1

        if args.dry_run:
            moved += 1
            continue

        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            target = dest if not dest.exists() else unique_target(dest)
            path.rename(target)          # 同盘 rename，不复制数据
            moved += 1
        except OSError as exc:
            failed += 1
            print(f"  [失败] {path.name}: {exc}")

    print("目标分布:")
    for key in sorted(plan):
        print(f"  {key:<26} {plan[key]:>5} 个")
    print()
    if args.dry_run:
        print(f"[预演] 将移动 {moved} 个，已在正确位置 {skipped} 个，无法处理 {failed} 个")
        print("确认无误后去掉 --dry-run 再跑一次")
        return

    print(f"完成：移动 {moved} 个，跳过 {skipped} 个，失败 {failed} 个")

    # 非预设比例按 0.05 一档命名，会切出一堆只有一两张的碎桶。
    # 数量太少的并进 ratio_other，免得目录树下全是空壳。
    if args.min_group > 0:
        merged_buckets = merged_files = 0
        for bucket in [p for p in root.iterdir() if p.is_dir() and p.name.startswith("ratio_")]:
            if bucket.name == "ratio_other":
                continue
            imgs = [p for p in bucket.rglob("*")
                    if p.is_file() and p.suffix.lower() in IMAGE_EXTS
                    and not any(part in SKIP_DIRS for part in p.parts)]
            if not imgs or len(imgs) >= args.min_group:
                continue
            for src in imgs:
                rel = src.relative_to(bucket)
                dest = root / "ratio_other" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists():
                    dest = dest.with_name(dest.stem + "_dup" + dest.suffix)
                src.rename(dest)
                merged_files += 1
            merged_buckets += 1
        if merged_buckets:
            print(f"小桶合并：{merged_buckets} 个比例目录（{merged_files} 张）并入 ratio_other")

    # 搬空的旧目录（比如原来的 1080p/、4K/）留着碍眼，删掉。
    # 从深到浅处理，避免删父目录时子目录还在。
    removed = 0
    for d in sorted([p for p in root.rglob("*") if p.is_dir()],
                    key=lambda p: len(p.parts), reverse=True):
        if d.name in SKIP_DIRS:
            continue
        try:
            if not any(d.iterdir()):
                d.rmdir()
                removed += 1
        except OSError:
            pass
    if removed:
        print(f"清理空目录：{removed} 个")

    if args.rebuild:
        # 缩略图是按相对路径打平命名的，文件搬家后旧缩略图全都对不上号，
        # 留着白占空间还会拖慢重建。直接清掉重新生成。
        thumbs = root / "_thumbs"
        if thumbs.exists():
            import shutil
            shutil.rmtree(thumbs, ignore_errors=True)
            print("已清除旧缩略图缓存")
        print("重建缩略图...")
        W.ensure_thumbs(root, force=True)

        # 顺手刷新总索引，否则索引里还是搬家前的路径
        try:
            from build_index import build_index as build
            stats = build(W.CONFIG.index_root, W.CONFIG.index_out)
            if stats.get("output"):
                print(f"总索引已更新：{stats['images']} 张 / "
                      f"{stats['categories']} 个分类 / {stats['ratios']} 种比例")
        except Exception as exc:
            print(f"总索引更新失败（不影响整理结果）: {exc}")


if __name__ == "__main__":
    main()
