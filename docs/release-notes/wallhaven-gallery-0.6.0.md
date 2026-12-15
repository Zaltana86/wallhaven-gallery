### Download
- **`wallhaven-gallery-0.6.0-portable.zip`** — Windows x64, unzip and double-click, no Python needed
- `wallhaven-gallery-0.6.0.zip` — slim build, requires Python 3.10+

### What's new

**A full visual refresh, tuned for everyday browsing.** The gallery now uses a dark glass theme
with restrained blue/violet ambient light: a floating top bar, reworked filter tree, brighter
two-line card captions, a floating lightbox control dock, and consistent panels for favorites
and the slideshow library. Buttons and inputs are larger, focus outlines are visible, and the
layout adapts down to 1024 px wide windows without horizontal scrolling.

**Hover zoom on thumbnails.** Moving the pointer over a card enlarges the image in place to
109%, adds a soft border glow and bottom gradient, and slides in the favorite / library / delete
actions. The effect is paint-only and only follows the card under the pointer; it pauses while
scrolling and resumes when scrolling stops, so it stays smooth on a 1,952-image wall. Keyboard
focus on a card reveals the same actions.

**Library status is always accurate.** The lightbox button now refreshes whenever you open or
page through an image, showing `▤ In library` / `▤ 已在轮放库中` for images in the slideshow
library and `▤ Add to library` / `▤ 加入轮放库` otherwise. Thumbnail markers now use `▤` for
not added and `✓` for added, with matching tooltips and accessible states. Existing state files
with a saved 1-pixel placeholder thumbnail are repaired automatically.

**Faster, lighter scrolling.** Per-thumbnail IntersectionObservers were replaced with a cached
viewport window that batches thumbnail loads and releases far-off thumbnails. Thumbnails now
render through CSS background images, so swapping them no longer forces the full multi-column
masonry layout to recalculate. Scrolling the gallery and moving the mouse during normal browsing
stay responsive.

**Less clutter.** The browser's bottom-left link-preview bubble no longer appears when hovering
thumbnails. Cards are native buttons instead of links: click or press Enter/Space to open the
lightbox, and Ctrl/Cmd/Shift-click or middle-click to open the original image in a new tab.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-0.6.0-portable.zip`** — Windows x64，解压双击即用，不用装 Python
- `wallhaven-gallery-0.6.0.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**整套界面重新设计，更漂亮也更好用。** 图库换成深色玻璃质感搭配克制的蓝紫环境光：
悬浮顶栏、重新设计的筛选树、层次更清晰的两行卡片说明、灯箱底部悬浮控制条，以及风格统一的
收藏夹和轮放库面板。按钮和输入框更大、键盘焦点更明显，窗口缩到 1024px 宽也不会横向溢出。

**鼠标悬停图片放大。** 指针移到卡片上时，缩略图在原框内平滑放大到 109%，同时出现柔和边框光晕、
底部渐变遮罩，以及滑入的收藏 / 轮放入库 / 删除按钮。动效只作用在当前指针下的卡片，并且不触发
整页重排；滚动时会自动暂停，停稳后恢复，1952 张图的瀑布流上也保持跟手。键盘聚焦卡片同样会显示操作按钮。

**轮放库状态始终准确。** 大图打开、左右翻页或加入/移出后，按钮都会按真实状态刷新：已在轮放库显示
「▤ 已在轮放库中」，不在则显示「▤ 加入轮放库」。缩略图标记改用 `▤`（未加入）和 `✓`（已加入），
提示文字与无障碍状态同步更新。旧状态文件里误存的 1 像素占位缩略图会自动修复。

**滚动更轻快。** 去掉了每张缩略图两个 IntersectionObserver 的监听方式，改为缓存位置的视野窗口，
分批加载缩略图并释放远处图片；缩略图改为固定比例背景图，切换时不再让整张多列瀑布流重新布局。
平时滚动和移动鼠标都更稳定。

**去掉多余信息。** 鼠标悬停缩略图时，浏览器左下角不再弹出又长又多余的目标地址预览。卡片改用原生按钮：
单击或按 Enter / 空格打开灯箱；Ctrl / Cmd / Shift 点击或鼠标中键仍可在新标签打开原图。

</details>
