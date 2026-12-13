"""录屏转 GIF，给 README 演示用。零依赖（只要 Pillow），不需要 ScreenToGif / ffmpeg。

    python tools/record_gif.py                          # 全屏，8 fps，倒计时 3 秒
    python tools/record_gif.py --fps 10 --width 1000    # 更顺滑、更小
    python tools/record_gif.py --crop 200,120,1520,1070 # 只录一块区域 x,y,右,下
    python tools/record_gif.py -o docs/demo.gif         # 指定输出

录制时按 Ctrl+C 停止，脚本自动缩放 → 统一调色板 → 写 GIF，并打印体积。

为什么 GIF 会小：
- 缩放（默认宽 900）比降帧率更省体积，因为 GIF 每帧都是全尺寸位图
- 所有帧共用第一帧的调色板（`quantize(palette=...)`），避免每帧各带一套调色板，
  也顺手解决了逐帧独立量化导致的颜色闪跳
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from PIL import Image, ImageGrab

WS = Path(__file__).resolve().parents[1]


def grab(bbox, width: int) -> Image.Image:
    im = ImageGrab.grab(bbox=bbox, all_screens=True).convert("RGB")
    if width and im.width > width:
        h = round(im.height * width / im.width)
        im = im.resize((width, h), Image.LANCZOS)
    return im


def record(fps: float, width: int, bbox, countdown: int) -> list:
    for i in range(countdown, 0, -1):
        print("\r  %d…" % i, end="", flush=True)
        time.sleep(1)
    print("\r  录制中，按 Ctrl+C 停止" + " " * 20)

    frames, t0, interval = [], time.time(), 1.0 / max(fps, 1)
    try:
        while True:
            start = time.time()
            frames.append(grab(bbox, width))
            n = len(frames)
            if n % int(fps) == 0:
                print("\r  已录 %d 帧 / %.1f 秒" % (n, time.time() - t0), end="", flush=True)
            rest = interval - (time.time() - start)
            if rest > 0:
                time.sleep(rest)
    except KeyboardInterrupt:
        pass
    print("\r  录了 %d 帧 / %.1f 秒%s" % (len(frames), time.time() - t0, " " * 20))
    return frames


def save_gif(frames: list, out: Path, fps: float, colors: int) -> None:
    base = frames[0].quantize(colors=colors, method=Image.MEDIANCUT)
    rest = [f.quantize(palette=base, dither=Image.FLOYDSTEINBERG) for f in frames[1:]]
    out.parent.mkdir(parents=True, exist_ok=True)
    base.save(out, save_all=True, append_images=rest, duration=int(1000 / max(fps, 1)),
              loop=0, optimize=True, disposal=2)
    print("  写出 %s  %dx%d  %d 帧  %.1f MB"
          % (out, base.width, base.height, len(frames), out.stat().st_size / 1024 / 1024))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default=str(WS / "docs" / "demo.gif"))
    ap.add_argument("--fps", type=float, default=6, help="帧率，8 够用，10 更顺滑")
    ap.add_argument("--width", type=int, default=900, help="输出宽度，900 是 GitHub 上的舒适值")
    ap.add_argument("--colors", type=int, default=128, help="调色板颜色数，128 基本看不出差别")
    ap.add_argument("--crop", default="", help="只录一块区域：x,y,右,下（不填则全屏）")
    ap.add_argument("--countdown", type=int, default=3)
    args = ap.parse_args()

    bbox = None
    if args.crop:
        try:
            bbox = tuple(int(v) for v in args.crop.split(","))
            if len(bbox) != 4:
                raise ValueError
        except ValueError:
            raise SystemExit("--crop 要四个整数：x,y,右,下，例如 200,120,1520,1070")

    frames = record(args.fps, args.width, bbox, args.countdown)
    if len(frames) < 2:
        raise SystemExit("只录到 %d 帧，没东西可存" % len(frames))
    save_gif(frames, Path(args.out), args.fps, args.colors)
    size_mb = Path(args.out).stat().st_size / 1024 / 1024
    if size_mb > 5:
        print("  体积偏大（%.1f MB），可以：--fps 6、--width 800、--colors 96，"
              "或者 --crop 只录窗口" % size_mb)


if __name__ == "__main__":
    main()
