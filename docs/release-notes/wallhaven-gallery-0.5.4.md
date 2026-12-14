### Download
- **`wallhaven-gallery-0.5.4-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-gallery-0.5.4.zip` — slim build, requires Python 3.10+

### What's new

**The Windows slideshow now plays a dedicated library, not your favorites.** Favorites are for
collecting; a separate **▤ Library** decides what actually rotates on the desktop.

- Toolbar order is now `♥ Favorites · ▤ Library · ▶ Start slideshow`, so the library button sits
  exactly between them.
- Add images with the **▤** button on a thumbnail or **Add to library** in the full-screen view.
  Remove them from the library panel (`×`), and **Import favorites** copies the whole favorites
  list in one click (duplicates skipped).
- The interval box, start/stop and clear live in the library panel now.
- On the first launch after upgrading, favorites are copied into the library once, so a slideshow
  that is already running keeps working. Nothing else is touched afterwards.

**Safety fix:** starting a slideshow with an empty library no longer wipes the `_slideshow`
folder that is currently playing — the copy step now validates the source list first and returns
early when there is nothing playable.

**Lightbox polish**

- Double-clicking the empty area no longer selects the image (it used to turn blue).
- Bottom buttons are ordered: **Set as wallpaper · Favorite · Add to library · Show in folder · Delete**,
  and the group is always centred — a long image caption on the left no longer pushes it sideways
  (the caption is ellipsised instead).
- A 40 px strip is reserved at the top of the lightbox so the “double-click to zoom to 1:1”
  hint sits in empty space instead of on top of the image; the image height accounts for it.

**Memory**

- Thumbnails far off-screen (beyond 2400 px) are replaced by a 1-pixel placeholder; they come
  back when they re-enter 800 px around the viewport. The gap between those two thresholds is a
  buffer zone, and every card reserves its aspect ratio, so scrolling no longer flickers or jumps.
  Preloaded full-size neighbours are dropped when the lightbox closes.
- Closing the program (console window / Ctrl+C) now also closes the Chrome window it opened, so
  the browser process no longer lingers and holds that memory.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-0.5.4-portable.zip`** — Windows x64，解压双击即用，不用装 Python（16 MB）
- `wallhaven-gallery-0.5.4.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**Windows 轮放改成放「轮放库」，不再直接放收藏夹。** 收藏夹负责收，轮放库决定桌面上到底轮哪几张。

- 顶栏顺序变成 `♥ 收藏夹 · ▤ 轮放库 · ▶ 开始轮放`，轮放库按钮就夹在收藏夹和开始/停止之间。
- 加图：缩略图右上角 **▤**，或大图底部「加入轮放库」；轮放库面板里 **×** 移出，
  **导入收藏夹** 可以一次把收藏全搬进来（重复的跳过）。
- 「每 __ 秒」、开始/停止、清空都移到轮放库面板里了。
- 升级后第一次启动会把收藏夹**一次性**复制进轮放库，保证正在跑的轮放不会突然变成空的；
  之后删条目、清空都不会再自动搬。

**顺手修的一个安全点：** 轮放库空着点「开始轮放」，以前会先把 `_slideshow` 目录清空再报错，
现在先校验列表，一张可用的都没有就直接返回，不动正在播放的那批文件。

**灯箱细节**

- 双击空白处不再选中图片（以前会变蓝）；`#lb` 加了 `user-select:none`。
- 大图底部按钮顺序：**设为壁纸 · 收藏 · 加入轮放库 · 打开位置 · 删除**；整组按钮固定在底栏正中，
  左边的图片信息再长也不会把它带偏（信息过长就省略号）。
- 灯箱顶部留出 40px：「双击放大到原始像素」的提示写在留白里，不再压在图片上；图片最大高度同步扣掉这段。

**内存**

- 缩略图滚出视野 2400px 才换成 1 像素占位，回到 800px 以内才恢复：两个阈值之间留出
  缓冲带，加上每张卡片都写死了宽高比，滚动时不再一闪一闪、也不会重排跳动；
  两千张缩略图全部解码要占五百多 MB，以前会一直留在浏览器里。灯箱关闭时也把预取的相邻大图丢掉。
- 关掉程序（黑窗口 / Ctrl+C）时，把程序自己开的那个 Chrome 窗口也一起关掉，
  浏览器进程不再留着吃内存。python 进程本身不存图片，占内存的是浏览器。

</details>
