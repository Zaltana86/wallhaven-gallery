### Download
- **`wallhaven-gallery-0.5.3-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-gallery-0.5.3.zip` — slim build, requires Python 3.10+

### What's new

**Lightbox: clicking the empty area no longer closes it.** Only the **✕** button (or `Esc`) does —
a stray click next to the image used to drop you back to the grid and lose your place. The same
behaviour applies to the lightbox opened from the favorites panel.

**Documentation only** — the manual now lists both ways to get an API token in section 2:

- **Way A (manual)** — sign in at wallhaven.cc → **Settings → Account** → copy the **API Key** →
  paste it as the only line of `wallhaven\apikey.txt` (create the file next to `wallpaper.py`).
  No browser automation involved; enough for normal use.
- **Way B (script)** — double-click `run-login.cmd` and sign in once; the script writes
  `apikey.txt` and also `auth.json` (which is only needed for `"source": "wallhaven-web"`).

The 401 / regenerate troubleshooting row now mentions the manual way too, and the same two options
are documented in both READMEs.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-0.5.3-portable.zip`** — Windows x64，解压双击即用，不用装 Python（16 MB）
- `wallhaven-gallery-0.5.3.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**灯箱：点空白处不再关闭。** 只有右上角的 **✕**（或 `Esc`）能关 —— 以前在图片旁边手滑一下就
退回网格，还得重新找刚才看到哪张。从收藏夹点开的灯箱也是同样的行为。

**只改说明书** —— 第二节把获取 token 的两种方式都写清楚了：

- **方式 A（手动）**：浏览器登录 wallhaven.cc → **Settings → Account** → 复制 **API Key** →
  粘到 `wallhaven\apikey.txt`（和 `wallpaper.py` 同目录，文件不存在就新建，只写这一行）。
  不涉及浏览器自动化，日常使用已经够用。
- **方式 B（脚本）**：双击 `run-login.cmd` 登录一次，脚本自动写 `apikey.txt`，同时写
  `auth.json`（只有 `"source": "wallhaven-web"` 网页通道才需要它）。

「在线校验没过 / 401」那一行也补了手动填 key 的处理办法；两份 README 同样加了这两种方式。

</details>
