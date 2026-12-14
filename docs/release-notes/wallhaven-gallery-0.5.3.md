### Download
- **`wallhaven-gallery-0.5.3-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-gallery-0.5.3.zip` — slim build, requires Python 3.10+

### What's new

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

**只改说明书** —— 第二节把获取 token 的两种方式都写清楚了：

- **方式 A（手动）**：浏览器登录 wallhaven.cc → **Settings → Account** → 复制 **API Key** →
  粘到 `wallhaven\apikey.txt`（和 `wallpaper.py` 同目录，文件不存在就新建，只写这一行）。
  不涉及浏览器自动化，日常使用已经够用。
- **方式 B（脚本）**：双击 `run-login.cmd` 登录一次，脚本自动写 `apikey.txt`，同时写
  `auth.json`（只有 `"source": "wallhaven-web"` 网页通道才需要它）。

「在线校验没过 / 401」那一行也补了手动填 key 的处理办法；两份 README 同样加了这两种方式。

</details>
