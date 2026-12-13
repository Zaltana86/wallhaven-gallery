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
    ap.add_argument("folder", help="directory to reorganize")
    ap.add_argument("--dry-run", action="store_true", help="print the plan only, do not move files")
    ap.add_argument("--rebuild", action="store_true", help="rebuild wall.html after moving")
    ap.add_argument("--min-group", type=int, default=0,
                    help="merge ratio buckets with fewer images than this into ratio_other, 0 = no merging (default)")
    args = ap.parse_args()

    root = Path(args.folder).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"not a directory: {root}")

    merge = W.CONFIG.ratio_merge
    images = list(collect(root))
    print(f"directory: {root}")
    print(f"images: {len(images)}")
    print(f"merge: {merge or '(none)'}")
    print()

    moved = skipped = failed = 0
    plan = {}

    for path in images:
        width, height = dims_of(path)
        if not width or not height:
            failed += 1
            print(f"  [skip] cannot read dimensions: {path.name}")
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
            print(f"  [failed] {path.name}: {exc}")

    print("target distribution:")
    for key in sorted(plan):
        print(f"  {key:<26} {plan[key]:>5} images")
    print()
    if args.dry_run:
        print(f"[dry-run] to move: {moved}, already in place: {skipped}, unprocessable: {failed}")
        print("remove --dry-run and run again to apply")
        return

    print(f"done: moved {moved}, skipped {skipped}, failed {failed}")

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
            print(f"small buckets merged: {merged_buckets} ratio directories ({merged_files} images) into ratio_other")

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
        print(f"empty directories removed: {removed}")

    if args.rebuild:
        # 缩略图是按相对路径打平命名的，文件搬家后旧缩略图全都对不上号，
        # 留着白占空间还会拖慢重建。直接清掉重新生成。
        thumbs = root / "_thumbs"
        if thumbs.exists():
            import shutil
            shutil.rmtree(thumbs, ignore_errors=True)
            print("cleared the old thumbnail cache")
        print("rebuilding thumbnails...")
        W.ensure_thumbs(root, force=True)

        # 顺手刷新总索引，否则索引里还是搬家前的路径
        try:
            from build_index import build_index as build
            stats = build(W.CONFIG.index_root, W.CONFIG.index_out)
            if stats.get("output"):
                print(f"index updated: {stats['images']} images / "
                      f"{stats['categories']} categories / {stats['ratios']} ratios")
        except Exception as exc:
            print(f"index update failed (reorganize result unaffected): {exc}")


if __name__ == "__main__":
    main()
