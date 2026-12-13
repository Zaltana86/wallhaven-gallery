#!/usr/bin/env python3
"""Build a clickable thumbnail wall for a folder of images.

Usage:
    uv run gallery.py D:\\pics\\completely_nude_uncensored
    uv run gallery.py D:\\pics\\completely_nude_uncensored -o wall.html

Opens nothing automatically; the HTML uses relative paths so it works
straight from disk (file://) without a server.
"""
import argparse
import html
from pathlib import Path

from PIL import Image

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="directory containing images")
    ap.add_argument("-o", "--out", default="wall.html", help="output html (default: wall.html)")
    ap.add_argument("-w", "--width", type=int, default=320, help="thumbnail width (default: 320)")
    args = ap.parse_args()

    src = Path(args.folder).expanduser().resolve()
    if not src.is_dir():
        raise SystemExit(f"not a directory: {src}")

    images = sorted(
        (p for p in src.iterdir() if p.is_file() and p.suffix.lower() in EXTS),
        key=lambda p: p.stat().st_size,
        reverse=True,
    )
    if not images:
        raise SystemExit(f"no images found in {src}")

    thumb_dir = src / "_thumbs"
    thumb_dir.mkdir(exist_ok=True)

    cards = []
    total_mb = 0.0
    for i, path in enumerate(images, 1):
        size_mb = path.stat().st_size / 1024 / 1024
        total_mb += size_mb
        try:
            with Image.open(path) as im:
                w, h = im.size
                thumb = thumb_dir / f"{path.stem}.jpg"
                if not thumb.exists():
                    im2 = im.convert("RGB")
                    im2.thumbnail((args.width, args.width * 4))
                    im2.save(thumb, "JPEG", quality=80)
        except Exception as exc:  # unreadable / truncated file
            print(f"[skip] {path.name}: {exc}")
            continue

        cards.append(f"""
  <figure>
    <a href="{html.escape(path.name)}" target="_blank">
      <img loading="lazy" src="{html.escape(str(thumb.relative_to(src)).replace(chr(92), '/'))}" alt="">
    </a>
    <figcaption>{i}. {html.escape(path.name)}<br><span>{w}x{h} · {size_mb:.1f} MB</span></figcaption>
  </figure>""")

    doc = f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>{html.escape(src.name)} — {len(cards)} images</title>
<style>
  body {{ background:#111; color:#ddd; font:13px/1.5 system-ui, sans-serif; margin:0; padding:24px; }}
  h1 {{ font-size:16px; font-weight:600; margin:0 0 4px; }}
  .meta {{ color:#777; margin-bottom:20px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(240px, 1fr)); gap:14px; }}
  figure {{ margin:0; background:#1b1b1b; border-radius:8px; overflow:hidden; }}
  figure img {{ width:100%; height:auto; display:block; }}
  figcaption {{ padding:8px 10px; font-size:11px; color:#aaa; word-break:break-all; }}
  figcaption span {{ color:#666; }}
</style>
<h1>{html.escape(src.name)}</h1>
<div class="meta">{len(cards)} images · {total_mb:.1f} MB · click an image to view the original</div>
<div class="grid">{''.join(cards)}
</div>
</html>
"""
    out = src / args.out
    out.write_text(doc, encoding="utf-8")
    print(f"built {out}  ({len(cards)} images, {total_mb:.1f} MB)")


if __name__ == "__main__":
    main()
