### Download
- **`wallhaven-gallery-0.7.1-portable.zip`** — Windows x64, unzip and double-click, no Python needed
- `wallhaven-gallery-0.7.1.zip` — slim build, requires Python 3.10+

### What's new

**The lightbox no longer shows generated Wallhaven filenames.** The bottom dock keeps the position,
resolution, file size, purity, ratio, and bucket, without the downloader's long generated filename.
- Built-in Wallhaven images now hide names such as `wh_<id>_<w>x<h>.jpg` and `wallhaven_<id>_...`.
- Local libraries still show your original filenames. Files copied from a Wallhaven download folder
  that still match the downloader naming pattern also hide the filename; files you renamed yourself
  keep their name.
- Hovering the dock still shows the remaining details as a tooltip when the line is truncated.
- The English and Chinese READMEs, the manual template, and the promotional copy now describe this
  behavior consistently.

Upgrading needs no state reset: favorites, the slideshow library, registered local folders, and
cached thumbnails are kept as they are.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-0.7.1-portable.zip`** — Windows x64，解压双击即用，不用装 Python
- `wallhaven-gallery-0.7.1.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**灯箱底部不再显示 Wallhaven 下载器生成的丑陋文件名。** 底部信息栏继续显示序号 / 总数、分辨率、
文件大小、分级、比例和分辨率档，只去掉下载器拼出来的长文件名。
- 内置 Wallhaven 图片不再显示 `wh_<id>_<w>x<h>.jpg`、`wallhaven_<id>_...` 这类生成名。
- 本地图库仍显示你自己的原始文件名。从 Wallhaven 下载目录复制过来、仍符合下载器命名格式的文件
  同样隐藏文件名；自己改过名的文件照常显示原名。
- 文字被截断时，悬停信息栏仍可通过提示查看其余完整信息。
- 中英文 README、说明书模板和推广文案已同步为这一行为。

升级不需要重置任何状态：收藏夹、轮放库、已登记的本地图库和缩略图缓存都原样保留。

</details>
