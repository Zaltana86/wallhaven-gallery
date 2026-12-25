"""生成双语使用说明（HTML → 交给 Chrome 打印成 PDF）。

    python tools/build_manual.py     # 写 _manual-{en,zh}.html 和 Manual-{EN,ZH}.md
    # 再用 Chrome 各打印一份 PDF：Manual-EN.pdf / Manual-ZH.pdf

刻意写得短：只讲「下载 / 参数 / 登录 / 常见问题」。
页面上的按钮、面板这些一看就懂的东西不写进说明书。
图片按 1000px 宽转 JPEG 再内嵌 base64，离线可渲染。

两条原则：
- 面向完全不懂代码的人：不出现命令行、不出现术语堆砌，步骤编号直接对应要双击的东西。
- 中英文是两份独立文档，不是机翻：英文版按英文读者的习惯重写，节号一致但措辞不逐句对齐。

本文件放在 tools/ 而不是 src/：src/ 下的东西会被 build_dist.py 原样复制进包，
说明书生成器不该跟着发出去。
"""
import base64
import io
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image

# 脚本在 tools/，产物写到项目根目录
WS = Path(__file__).resolve().parents[1]


def read_version() -> str:
    """版本号只在 tools/version.txt 里写一次（build_dist.py 读的是同一个文件）。"""
    f = Path(__file__).with_name("version.txt")
    try:
        v = f.read_text(encoding="utf-8-sig").strip()
    except OSError as exc:
        raise SystemExit("读不到版本号：%s\n  %s" % (f, exc))
    if not v:
        raise SystemExit("%s 是空的，里面写一行版本号，例如 0.4.8" % f)
    return v


VER = read_version()

CSS = """
  @page { size: A4; margin: 16mm 15mm; }
  body { font-family: "Segoe UI","Microsoft YaHei",sans-serif; font-size: 10.5pt;
         line-height: 1.62; color: #1c1c1c; margin: 0; }
  h1 { font-size: 20pt; margin: 0 0 2px; }
  .sub { color: #666; font-size: 9.5pt; margin-bottom: 14px; }
  h3 { font-size: 11pt; margin: 13px 0 5px; color: #1c3f66; }
  h2 { font-size: 13pt; margin: 18px 0 7px; padding: 3px 0 3px 9px;
       border-left: 4px solid #2b6cb0; background: #f4f8fd; page-break-after: avoid; }
  p { margin: 6px 0; }
  ul, ol { margin: 6px 0; padding-left: 20px; }
  li { margin: 3px 0; }
  table { width: 100%; border-collapse: collapse; margin: 7px 0 9px; font-size: 9.3pt;
          page-break-inside: avoid; }
  th, td { border: 1px solid #cfd8e3; padding: 4px 7px; vertical-align: top; text-align: left; }
  th { background: #eaf1f9; }
  td.k { white-space: nowrap; font-family: Consolas, monospace; font-size: 9pt; }
  code { font-family: Consolas, monospace; background: #f1f3f6; padding: 1px 4px;
         border-radius: 3px; font-size: 9.2pt; }
  .mono { font-family: Consolas, monospace; background: #f1f3f6; padding: 6px 9px;
          border-radius: 4px; font-size: 9pt; margin: 5px 0; }
  .lead { background: #2b6cb0; color: #fff; padding: 9px 13px; border-radius: 6px;
          margin: 8px 0 12px; font-size: 10.2pt; }
  .note { background: #f7fafc; border: 1px solid #d6e4f0; border-radius: 5px;
          padding: 7px 10px; margin: 8px 0; }
  .warn { background: #fff5f5; border: 1px solid #f3c2c2; border-radius: 5px;
          padding: 7px 10px; margin: 8px 0; }
  img { width: 100%; border: 1px solid #d5d9de; border-radius: 5px; margin: 6px 0 2px; }
  .cap { color: #777; font-size: 9pt; text-align: center; margin-bottom: 8px; }
  .small { font-size: 9pt; color: #666; }
  .pb { page-break-before: always; }
"""

HEAD = """<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<title>{title}</title>
<style>{css}</style></head>
<body>
"""

# ============================================================
#                        英文正文
# ============================================================

BODY_EN = r"""<h1>wallhaven-gallery User Guide</h1>
<div class="sub">Version {VER} · Windows 10 / 11 (64-bit)</div>

<div class="lead">
After extraction, open <b>run-serve.exe</b> to configure downloads and browse your gallery.
</div>

<h2>1. Getting started</h2>
<ol>
  <li>Extract the zip to a short folder with an ASCII-only path, for example a folder named <code>wallhaven</code>.
      Avoid spaces, non-ASCII characters, the Desktop and <code>Program Files</code>;
      the app needs write access to its own folder.</li>
  <li>Open run-serve.exe. Check the proxy and download folder in Settings. Sign in through the account panel if needed.</li>
  <li>In Downloads, enter a query or choose Browse tags. Try five SFW images per group. Click Start download. To reuse these choices, click Save filters.</li>
  <li>Browse, pause or stop during a download. Stopping or closing the window keeps completed files. Return to the default library after indexing. Restart after changing folders. Existing files stay in place.</li>
</ol>
<p>Open Settings → About &amp; updates to check for releases or turn off daily startup checks. Save changes and finish downloads and scans first. In a portable release, click Update now and wait for the gallery to restart. Slim builds link to the release page. After an interruption, reopen run-serve.exe and keep the .update folder.</p>
<p class="small">The folder also contains <code>run-serve.cmd</code>. It is kept for old shortcuts
and simply forwards to <code>run-serve.exe</code>. Starting from <code>run-serve.exe</code>
directly avoids the brief console window that any <code>.cmd</code> file shows.</p>
<p class="small">Slim package only: install Python 3.10 or newer, double-click
<code>setup.cmd</code> once, then use the same steps.</p>

<img src="{SHOT_UI}" alt="Gallery window">
<div class="cap">The gallery: filter controls at the top, thumbnails below. Click any image to view it full screen.</div>

<h2>2. Getting an API key</h2>
<p>wallhaven requires a signed-in account for NSFW content. The downloader uses an API key,
which the program stores in <code>wallhaven\apikey.txt</code> so you only need to provide it
once. There are two ways to get it.</p>

<h3>Option A: copy the API key from the website</h3>
<ol>
  <li>Sign in at <b>wallhaven.cc</b> and open <b>Settings → Account</b>.</li>
  <li>Copy the <b>API Key</b> (32 letters and digits).</li>
  <li>In the extracted folder, open <code>wallhaven\</code> (the folder containing
      <code>wallpaper.py</code>). Create a plain text file named <code>apikey.txt</code>
      and paste the key as its only line. Do not add quotes or other text.</li>
  <li>Save the file. The next run of <code>run-wallhaven.cmd</code> reads it automatically.</li>
</ol>

<h3>Option B: let run-login.cmd get it</h3>
<ol>
  <li>Double-click <code>run-login.cmd</code>. A Chrome window and a Command Prompt window open.</li>
  <li>Sign in to wallhaven in Chrome. Complete the human verification if asked. Register first
      if you do not have an account.</li>
  <li>After signing in, leave the browser alone. The script saves the API key to
      <code>wallhaven\apikey.txt</code>, saves the browser session to
      <code>wallhaven\auth.json</code>, and closes Chrome.</li>
  <li>These three lines in the Command Prompt window mean it worked:</li>
</ol>
<div class="mono">API Key: xxxxxxxx...xxxx<br>已保存: ...\apikey.txt<br>在线校验通过：purity=sfw,sketchy,nsfw</div>

<p class="note"><code>apikey.txt</code> is used by the API channel. <code>auth.json</code> contains
the browser session, is created only by Option B, and is needed for the web channel
(<code>"source": "wallhaven-web"</code>). Treat both files as account credentials and do not
share them.</p>

<p>The program prints status messages in Chinese. The quoted messages above are shown as they
appear in the window.</p>

<table>
<tr><th>Problem</th><th>What to do</th></tr>
<tr><td>Stuck at <code>Cloudflare 校验中</code></td>
    <td>Complete the human verification in the Chrome window.</td></tr>
<tr><td>Stops after <code>现在没有登录。</code></td>
    <td>Sign in manually in Chrome and the script continues. If it still stops, sign in first
        and run <code>run-login.cmd</code> again.</td></tr>
<tr><td><code>在线校验没过</code> or HTTP 401</td>
    <td>Open Settings → Account, regenerate the API key, and run <code>run-login.cmd</code>
        again. Alternatively, update <code>wallhaven\apikey.txt</code> by hand.</td></tr>
<tr><td>NSFW downloads used to work but stopped</td>
    <td>The key or browser session has expired. Run <code>run-login.cmd</code> again.</td></tr>
</table>

<h2>3. Settings in config.json</h2>
<p>Download settings are stored in <code>config.json</code> in the extracted folder. Open it in
Notepad, change the values inside the quotes and save. The next run of
<code>run-wallhaven.cmd</code> uses the new values. Keep the quotes and commas intact.</p>
<p><code>config.example.json</code> is a commented reference: every field is explained there.
Both <code>config.json</code> and <code>config.jsonc</code> accept comments.</p>

<h3>Browse category tags offline</h3>
<p>Open Downloads → Browse tags. Search in English or Chinese, or choose Entertainment → Movies and Nature → Landscapes. You can browse all 9 categories and 47 subcategories offline. In the default library, the count and previews show images already in matching folders.</p>
<p>Click Apply tags. Check image categories, ratings and sizes, then click Start download. The app searches Wallhaven online for movies and landscape separately. Select Also download keywords as separate groups to include your own queries. Save filters stores the subcategory IDs in selected_categories for the app and script. Earlier exact tags still run by ID until you remove them.</p>

<h3>Query</h3>
<p>A space between words means both words must appear; it is not a fuzzy search.</p>
<table>
<tr><th>You want</th><th>Write</th></tr>
<tr><td>both words</td><td><code>"anime girl"</code></td></tr>
<tr><td>either word</td><td><code>"anime OR scenery"</code></td></tr>
<tr><td>exclude a word</td><td><code>"anime -monochrome"</code></td></tr>
<tr><td>images from one uploader</td><td><code>"@someone"</code></td></tr>
<tr><td>images similar to one wallpaper</td><td><code>"like:ogwo8l"</code></td></tr>
<tr><td>PNG only / fixed aspect ratio</td><td><code>"type:png"</code> / <code>"ratio:16x9"</code></td></tr>
</table>

<h3>Proxy</h3>
<table>
<tr><th>Value</th><th>Meaning</th></tr>
<tr><td><code>"proxy": "auto"</code></td>
    <td>Detect the Windows proxy automatically, then try ports 7890, 7897 and 10809.</td></tr>
<tr><td><code>"proxy": "http://127.0.0.1:7890"</code></td>
    <td>Use this proxy explicitly. Clash commonly uses 7890 or 7897; v2rayN commonly uses 10809.</td></tr>
<tr><td><code>"proxy": ""</code></td>
    <td>No proxy. Only works if wallhaven.cc is directly reachable.</td></tr>
</table>
<p>Your proxy application usually calls this the HTTP port or mixed port. If downloads still
time out, check the port number and make sure the proxy is running.</p>

<h3>Account (optional)</h3>
<p><code>run-login.cmd</code> also reads <code>username</code> and <code>password</code> from
<code>config.json</code>. Leaving them empty is safer: the script opens the sign-in page and
you type them there. If filled in, they are stored as plain text, so do not share
<code>config.json</code>.</p>

<h2>4. Using the gallery</h2>
<p>Double-click <code>run-serve.exe</code> to open the gallery. Click a thumbnail to view it full
screen; use <code>←</code> and <code>→</code> to move between images and <code>Esc</code> to
close the full-screen view.</p>
<p>The bottom bar shows the position (index / total), resolution, file size and filter details.
Local libraries show the original filename. Built-in Wallhaven images hide the downloader's
generated filename (Wallhaven's API has no separate title or description field); local files
still using the downloader's <code>wh_</code> / <code>wallhaven_</code> naming pattern also have
the filename hidden.</p>
<p>To save an image to your favorites, click <b>♡</b> on its thumbnail or in the full-screen
view. The <b>♥ Favorites</b> button in the top bar opens the list, and <b>×</b> removes an image
from it.</p>
<p>The slideshow uses a separate library. Click <b>▤</b> on a thumbnail, or “Add to library” in
the full-screen view, to add an image. Open <b>▤ Library</b> in the top bar to set the interval
and start or stop playback. Windows plays the images in this library, not your favorites, and
the slideshow keeps running after you close the gallery window.</p>
<p><b>Using your own image folders.</b> The top bar has a <b>▦ Local library</b> button for folders
that already exist on your computer. Paste a folder path (for example
<code>Pictures\Wallpapers</code>; relative paths start from the gallery program folder, or paste a
folder path copied from Explorer), or click the folder icon at the right of the path box to choose
a folder in a native Windows dialog — the selected path is filled in automatically. Optionally
give it a name, then choose <b>Add &amp; open</b>. The gallery scans <code>.jpg</code>,
<code>.jpeg</code>, <code>.png</code>, and <code>.bmp</code> files inside that folder and never
moves or uploads them. The first scan creates cached <code>_thumbs</code> thumbnails inside each
image folder, just like the built-in gallery. Missing thumbnails are generated in parallel (up to
12 worker threads, bounded by available memory) and the status line shows live progress such as
“Generating thumbnails… 1233 / 1854”; existing caches are reused so later scans are fast.
Unreadable source images are skipped.</p>
<p>Favorites, the slideshow library, and its interval are shared by every library: an image collected in
one folder appears in the same lists everywhere. Only the filter selection and cached index stay per folder.
Open <b>▦ Local library</b> again to switch folders, <b>Rescan</b> after adding or removing pictures, or
<b>Remove</b> a folder from the list. Removing also removes that folder's entries from the shared favorites
and slideshow library, but never deletes the folder or its images. Every library page controls the same
Windows slideshow; stop playback before removing the local library that is currently supplying it.</p>
<p>Click <b>✕</b> on a thumbnail, or “Delete” below the full-screen image, to move an image to the
Windows Recycle Bin. After you confirm, the original can still be restored from the Recycle Bin; it is
removed from the gallery, Favorites, and the slideshow library, and the index is rebuilt. If the location
does not support the Recycle Bin or the operation fails, the file is left untouched and an error is shown.</p>
<p>The button below the full-screen image sets the current image as your desktop wallpaper.
Closing the gallery window exits the viewer started by <code>run-serve.exe</code>.</p>

<h2>5. Downloading more images</h2>
<ol>
  <li>Change <code>query</code> or <code>count</code> in <code>config.json</code>, save the file,
      and double-click <code>run-wallhaven.cmd</code>. Leave its window open while it runs and
      press any key to close it when it finishes.</li>
  <li>To see a different selection, change <code>sorting</code> to <code>"random"</code> and run
      the downloader again.</li>
  <li>If it says <code>第一页就 0 张</code>, you have probably already downloaded everything for
      that query. Try different keywords, another sorting mode, or a larger count.</li>
</ol>

<h2>6. Troubleshooting</h2>
<table>
<tr><th>Problem</th><th>What to do</th></tr>
<tr><td>A .cmd window flashes and closes immediately</td>
    <td>The path may contain non-ASCII characters or spaces, or security software blocked it.
        Move the whole folder to a short ASCII path (for example a folder named <code>wallhaven</code>) and add it to
        your antivirus exclusions.</td></tr>
<tr><td>No NSFW images</td>
    <td>Check that NSFW is enabled for your account and run <code>run-login.cmd</code> again,
        or check <code>apikey.txt</code> by hand.</td></tr>
<tr><td>HTTP 429</td>
    <td>You are being rate-limited. Wait 10–30 minutes and increase <code>sleep</code> in
        <code>config.json</code>. Already-downloaded images are not fetched again.</td></tr>
<tr><td>Broken thumbnails or an empty gallery</td>
    <td>Keep the folder structure intact and double-click <code>run-serve.exe</code> again.
        It rebuilds the index and any missing thumbnails.</td></tr>
<tr><td>Adding a local library says <code>not found</code></td>
    <td>The gallery window may still be connected to an older background process. Close all
        gallery windows, reopen <code>run-serve.exe</code>, then refresh the window before adding
        the folder. Paste the path from Explorer's address bar so every character and separator
        is exact.</td></tr>
<tr><td>A local folder is listed as missing or shows no images</td>
    <td>Check the folder spelling and drive letter first. Only existing folders with
        <code>.jpg/.jpeg/.png/.bmp</code> files are shown. After adding or removing pictures
        inside a working local folder, open <b>▦ Local library</b> and choose <b>Rescan</b>.</td></tr>
<tr><td>Slideshow fails to start</td>
    <td>Make sure the slideshow library has images whose original files still exist. The desktop
        helper is compiled on demand by the .NET Framework compiler bundled with Windows
        (<code>%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe</code>). If the error names a
        missing compiler, check that this system file is present and not blocked by security
        software, then reopen the gallery.</td></tr>
<tr><td>Antivirus warning</td>
    <td>The program launches Chrome and changes the desktop wallpaper through Windows.
        Add the whole folder to your antivirus exclusions.</td></tr>
</table>

<h2>7. Uninstalling</h2>
<p>Delete the whole folder. The program does not create an uninstall entry or install a service.</p>
"""

# ============================================================
#                        中文正文
# ============================================================

BODY_ZH = r"""<h1>wallhaven-gallery 使用说明</h1>
<div class="sub">版本 {VER} · Windows 10 / 11（64 位）</div>

<div class="lead">
解压后双击 <b>run-serve.exe</b>，即可配置、下载和浏览壁纸。
</div>

<h2>一、开始使用</h2>
<ol>
  <li>把压缩包解压到一个简短的纯英文路径，例如名为 <code>wallhaven</code> 的文件夹。路径中尽量不要有中文和空格，
      也不要放在桌面或 <code>Program Files</code> 下，程序需要写入自己所在的文件夹。</li>
  <li>双击 run-serve.exe，在「设置」中检查代理和存储目录。需要登录时，在账号页打开浏览器登录。</li>
  <li>进入「下载中心」，填写关键词或点「浏览标签」，先选全年龄、每组 5 张，点击「开始下载」。要下次沿用这些条件，可点「保存配置」。</li>
  <li>下载时可以继续看图、暂停或停止。停止或关闭窗口后已下载的文件会保留。索引生成后回到默认图库查看。更改下载目录需保存并重启，原图不会搬迁。</li>
</ol>
<p>在「设置 → 关于与更新」查看新版或关闭每日启动检查。先保存设置，等下载和扫描结束。免安装正式版点「立即更新」后等待图库重启，轻量版请前往发布页下载。安装中断时保留 .update 目录并重新打开 run-serve.exe。</p>
<p class="small">目录中的 <code>run-serve.cmd</code> 是为旧快捷方式保留的兼容入口，它只是转去调用
<code>run-serve.exe</code>。直接双击 <code>run-serve.exe</code> 不会出现 <code>.cmd</code> 文件启动时
短暂闪现的控制台窗口。</p>
<p class="small">轻量版不包含 Python 运行时：请先安装 Python 3.10 或更高版本，双击一次
<code>setup.cmd</code>，然后按上面的步骤使用。</p>

<img src="{SHOT_UI}" alt="图库窗口">
<div class="cap">图库界面：上方是筛选和翻页控件，下方是缩略图。点击缩略图可以全屏查看。</div>

<h2>二、取得 API Key</h2>
<p>wallhaven 的 NSFW 内容需要登录后才能获取。下载器使用 API Key，程序会把它保存在
<code>wallhaven\apikey.txt</code>，所以只需要提供一次。可以用下面任意一种方法。</p>

<h3>方法一：从网页复制 API Key</h3>
<ol>
  <li>用浏览器打开 <b>wallhaven.cc</b> 并登录，进入 <b>Settings → Account</b>。</li>
  <li>复制页面中的 <b>API Key</b>（32 位字母和数字）。</li>
  <li>在解压目录中打开 <code>wallhaven\</code> 文件夹（和 <code>wallpaper.py</code> 在同一层），
      新建纯文本文件 <code>apikey.txt</code>，把 Key 粘贴进去。文件里只写这一行，不要加引号或其他文字。</li>
  <li>保存文件。下次运行 <code>run-wallhaven.cmd</code> 时会自动读取。</li>
</ol>

<h3>方法二：运行 run-login.cmd 自动获取</h3>
<ol>
  <li>双击 <code>run-login.cmd</code>，会打开一个 Chrome 窗口和一个命令提示符窗口。</li>
  <li>在 Chrome 中登录 wallhaven。如果出现人机验证，按页面提示完成。没有账号时先注册。</li>
  <li>登录成功后不用操作浏览器。脚本会读取 API Key，保存到 <code>wallhaven\apikey.txt</code>，
      同时把浏览器登录状态保存到 <code>wallhaven\auth.json</code>，然后关闭 Chrome。</li>
  <li>命令提示符窗口中出现以下三行，说明操作成功：</li>
</ol>
<div class="mono">API Key: xxxxxxxx...xxxx<br>已保存: ...\apikey.txt<br>在线校验通过：purity=sfw,sketchy,nsfw</div>

<p class="note"><code>apikey.txt</code> 供 API 通道使用；<code>auth.json</code> 保存浏览器登录状态，
只有使用方法二时才会生成，网页通道（<code>"source": "wallhaven-web"</code>）需要它。
这两个文件都相当于账号凭据，请不要发给别人。</p>

<p>程序的状态信息是中文的，上面引用的是窗口中实际显示的文字。</p>

<table>
<tr><th>遇到的情况</th><th>处理方法</th></tr>
<tr><td>一直停在 <code>Cloudflare 校验中</code></td>
    <td>在 Chrome 窗口中完成人机验证。</td></tr>
<tr><td>提示 <code>现在没有登录。</code> 后停止</td>
    <td>在 Chrome 中手动登录后脚本会继续。如果仍然停止，可以先登录好，再运行一次
        <code>run-login.cmd</code>。</td></tr>
<tr><td><code>在线校验没过</code> 或 HTTP 401</td>
    <td>进入 Settings → Account，重新生成 API Key，再运行 <code>run-login.cmd</code>；
        也可以手动把新的 Key 写入 <code>wallhaven\apikey.txt</code>。</td></tr>
<tr><td>以前能下载 NSFW，现在不行</td>
    <td>Key 或浏览器登录状态已过期，重新运行 <code>run-login.cmd</code>。</td></tr>
</table>

<h2>三、config.json 设置</h2>
<p>下载相关的设置都在解压目录的 <code>config.json</code> 中。用记事本打开，修改引号内的值并保存，
下次运行 <code>run-wallhaven.cmd</code> 时就会生效。请不要删除引号和逗号。</p>
<p><code>config.example.json</code> 是带说明的参考文件，每个字段都有解释，以 <code>#</code> 开头的行是注释。
<code>config.json</code> 和 <code>config.jsonc</code> 都支持注释。</p>

<h3>离线浏览分类标签</h3>
<p>打开「下载中心 → 浏览标签」，可用中英文搜索，也可以跨分类选择「娱乐 → 电影」和「自然 → 风景」。内置 9 个一级分类和 47 个二级标签，浏览和搜索无需联网。在默认图库中，底部会显示对应目录已收录的本地图片数量和缩略图。</p>
<p>点「应用标签」，检查图片分类、分级和尺寸，再点「开始下载」。上例会用 movies 和 landscape 分别联网搜索。勾选「同时下载关键词」可追加手填关键词组。点「保存配置」后，二级编号会写入 selected_categories，脚本也能沿用。旧版精确标签仍按原 ID 查询，可点 × 移除。</p>

<h3>关键词 query</h3>
<p>两个词之间用空格分隔，表示两个词都必须出现，不是模糊搜索。</p>
<table>
<tr><th>需要的效果</th><th>写法</th></tr>
<tr><td>同时包含两个词</td><td><code>"anime girl"</code></td></tr>
<tr><td>包含任意一个词</td><td><code>"anime OR scenery"</code></td></tr>
<tr><td>排除某个词</td><td><code>"anime -monochrome"</code></td></tr>
<tr><td>只显示某位上传者的图片</td><td><code>"@someone"</code></td></tr>
<tr><td>与某张壁纸相似</td><td><code>"like:ogwo8l"</code></td></tr>
<tr><td>只要 PNG / 限定宽高比</td><td><code>"type:png"</code> / <code>"ratio:16x9"</code></td></tr>
</table>

<h3>代理 proxy</h3>
<table>
<tr><th>填写内容</th><th>含义</th></tr>
<tr><td><code>"proxy": "auto"</code></td>
    <td>自动检测 Windows 系统代理，然后依次尝试 7890、7897、10809 端口。</td></tr>
<tr><td><code>"proxy": "http://127.0.0.1:7890"</code></td>
    <td>明确使用这个代理。Clash 常用 7890 或 7897，v2rayN 常用 10809。</td></tr>
<tr><td><code>"proxy": ""</code></td>
    <td>不使用代理。只有能直接访问 wallhaven.cc 时才这样填写。</td></tr>
</table>
<p>代理软件通常把端口标为“HTTP 端口”或“混合端口”。如果填写后仍然超时，请检查端口是否正确，
以及代理软件是否已经开启。</p>

<h3>账号密码（可选）</h3>
<p><code>run-login.cmd</code> 也会读取 <code>config.json</code> 中的 <code>username</code> 和
<code>password</code>。建议留空，让脚本打开登录页后手动输入。如果填写，它们会以明文保存在本机，
请不要把 <code>config.json</code> 发给别人。</p>

<h2>四、看图、收藏与轮放</h2>
<p>双击 <code>run-serve.exe</code> 打开图库。点击缩略图可以全屏查看；全屏时按 <code>←</code>、<code>→</code> 翻页，按 <code>Esc</code> 关闭全屏。</p>
<p>底部信息栏会显示序号 / 总数、分辨率、文件大小和分级/比例/分辨率档。本地图库显示原始文件名；内置 Wallhaven 图片隐藏下载器生成的文件名（Wallhaven API 没有单独的标题或简介字段，只提供作品 ID 和标签）；本地图库中仍使用下载器 <code>wh_</code> / <code>wallhaven_</code> 命名格式的文件也会隐藏文件名。</p>
<p>在缩略图或全屏界面中点击 <b>♡</b> 可以收藏图片。顶栏的 <b>♥ 收藏夹</b> 会显示收藏列表，<b>×</b> 用来取消收藏。</p>
<p>轮放使用单独的轮放库。点击缩略图上的 <b>▤</b>，或全屏界面中的“加入轮放库”，把图片加入轮放库。打开顶栏的 <b>▤ 轮放库</b> 可以设置间隔时间，并用“开始轮放 / 停止轮放”控制。Windows 幻灯片轮放的是轮放库里的图片，不是收藏夹；关闭图库窗口后轮放仍会继续。</p>
<p><b>使用自己的图片文件夹。</b> 顶栏的 <b>▦ 本地图库</b> 可以把电脑上已有的文件夹加入图库。粘贴文件夹路径（例如 <code>Pictures\Wallpapers</code>；相对路径从图库程序所在目录算起，也可以直接粘贴从资源管理器复制的路径），或点路径输入框右侧的文件夹图标，在 Windows 文件夹选择窗口中选中目录，路径会自动填入。可以给它起个名字，然后点 <b>添加并打开</b>。程序会扫描该文件夹里的 <code>.jpg</code>、<code>.jpeg</code>、<code>.png</code>、<code>.bmp</code> 图片，不会移动或上传原文件。第一次扫描会在每个存图的子目录里生成 <code>_thumbs</code> 缩略图缓存，和内置图库一样。缺失的缩略图会多线程并行生成（最多 12 个线程，并按可用内存限流），状态栏实时显示「正在生成缩略图… 1233 / 1854」等进度；已有缓存会直接复用，所以之后的扫描很快。无法解码的损坏源图会被跳过。</p>
<p>收藏夹、轮放库和轮放间隔由所有图库共用：在一个文件夹里收藏或加入轮放库的图片，切到其它图库后仍然在同一个列表里。只有筛选状态和索引缓存按文件夹分开。再次打开 <b>▦ 本地图库</b> 可以切换文件夹；在文件夹里增删图片后点 <b>重新扫描</b>；<b>移除</b> 会把文件夹从列表里去掉，同时从公共收藏夹和轮放库清掉它的条目，但不会删除文件夹和原图片。所有图库页面控制同一个 Windows 幻灯片；要移除正在提供轮放素材的本地图库，请先停止轮放。</p>
<p>点击缩略图上的 <b>✕</b>，或全屏界面下方的“删除”，会把图片移入 Windows 回收站。确认后原图仍然可以从回收站还原；它会从图库、收藏夹和轮放库中移除，并重建图库索引。如果所在位置不支持回收站或操作失败，原文件不会改动，并会提示失败原因。</p>
<p>全屏界面下方的按钮可以把当前图片设为桌面壁纸。关闭图库窗口会结束 <code>run-serve.exe</code> 启动的看图程序。</p>

<h2>五、再下载一批图片</h2>
<ol>
  <li>在 <code>config.json</code> 中修改 <code>query</code> 或 <code>count</code>，保存后双击
      <code>run-wallhaven.cmd</code>。运行期间不要关闭窗口，结束后按任意键关闭。</li>
  <li>想换一批图片，可以把 <code>sorting</code> 改成 <code>"random"</code> 再运行一次。</li>
  <li>如果提示 <code>第一页就 0 张</code>，通常说明这个搜索条件下的图片都已经下载过了。可以换关键词、
      换排序方式，或把 <code>count</code> 调大后再试。</li>
</ol>

<h2>六、常见问题</h2>
<table>
<tr><th>现象</th><th>处理方法</th></tr>
<tr><td>双击 .cmd 后窗口一闪就消失</td>
    <td>路径中可能有中文或空格，也可能被安全软件拦截。请把整个文件夹移到简短的纯英文、无空格路径
        （例如名为 <code>wallhaven</code> 的文件夹），并把该目录加入安全软件的白名单。</td></tr>
<tr><td>下载不到 NSFW 图片</td>
    <td>确认账号已开启 NSFW，并重新运行 <code>run-login.cmd</code>；也可以手动检查
        <code>apikey.txt</code>。</td></tr>
<tr><td>提示 HTTP 429</td>
    <td>请求过于频繁，请等待 10–30 分钟，并把 <code>config.json</code> 中的 <code>sleep</code> 调大。
        已经下载过的文件不会重复下载。</td></tr>
<tr><td>缩略图无法显示或图库空白</td>
    <td>保持文件夹结构完整，重新双击 <code>run-serve.exe</code>。程序会重建索引并补齐缺失的缩略图。</td></tr>
<tr><td>添加本地图库时提示 <code>not found</code></td>
    <td>图库窗口可能还连着旧版后台进程。请关闭所有图库窗口，重新双击 <code>run-serve.exe</code>，刷新窗口后再添加文件夹。路径建议直接从资源管理器地址栏复制，确保每个字和分隔符都准确。</td></tr>
<tr><td>本地图库显示“文件夹不存在”或一张图都没有</td>
    <td>先核对文件夹名称、盘符和连字符是否与磁盘一致。只显示真实存在的文件夹及其中的 <code>.jpg/.jpeg/.png/.bmp</code> 图片。在已添加的本地文件夹里增删图片后，打开 <b>▦ 本地图库</b> 点 <b>重新扫描</b>。</td></tr>
<tr><td>轮放提示启动失败</td>
    <td>先确认轮放库里有图片，且原文件仍在原位置。桌面轮放助手由 Windows 自带的 .NET Framework C# 编译器（<code>%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe</code>）在点击时编译。如果提示找不到编译器，检查这个系统文件是否还在、是否被杀毒软件拦截，然后重新打开图库。</td></tr>
<tr><td>杀毒软件提示风险</td>
    <td>程序会启动 Chrome，并通过 Windows 设置桌面壁纸。把整个文件夹加入杀毒软件的信任列表即可。</td></tr>
</table>

<h2>七、卸载</h2>
<p>直接删除整个文件夹。程序不会写入卸载项，也不会安装服务。</p>
"""


# ============================================================
#                        Markdown 版本
# ============================================================

MD_EN = r"""# wallhaven-gallery User Guide

> Version {VER} · Windows 10 / 11 (64-bit)

Open `run-serve.exe` to configure downloads and browse your gallery.

## 1. Getting started

1. Extract the zip to a short folder with an ASCII-only path, for example a folder named `wallhaven`. Avoid spaces,
   non-ASCII characters, the Desktop and `Program Files`; the app needs write access to its
   own folder.
2. Open run-serve.exe. Check the proxy and download folder in Settings. Sign in through the account panel if needed.
3. In Downloads, enter a query or choose Browse tags. Try five SFW images per group. Click Start download. To reuse these choices, click Save filters.
4. Browse, pause or stop during a download. Stopping or closing the window keeps completed files. Return to the default library after indexing. Restart after changing folders. Existing files stay in place.

Open Settings → About & updates to check for releases or turn off daily startup checks. Save changes and finish downloads and scans first. In a portable release, click Update now and wait for the gallery to restart. Slim builds link to the release page. After an interruption, reopen run-serve.exe and keep the .update folder.

The folder also contains `run-serve.cmd`. It is kept for old shortcuts and simply forwards to
`run-serve.exe`. Starting from `run-serve.exe` directly avoids the brief console window that
any `.cmd` file shows.

Slim package only: install Python 3.10 or newer, double-click `setup.cmd` once, then use the
same steps.

## 2. Getting an API key

wallhaven requires a signed-in account for NSFW content. The downloader uses an API key, which
the program stores in `wallhaven\apikey.txt` so you only need to provide it once. There are two
ways to get it.

### Option A: copy the API key from the website

1. Sign in at **wallhaven.cc** and open **Settings → Account**.
2. Copy the **API Key** (32 letters and digits).
3. In the extracted folder, open `wallhaven\` (the folder containing `wallpaper.py`). Create a
   plain text file named `apikey.txt` and paste the key as its only line. Do not add quotes or
   other text.
4. Save the file. The next run of `run-wallhaven.cmd` reads it automatically.

### Option B: let run-login.cmd get it

1. Double-click `run-login.cmd`. A Chrome window and a Command Prompt window open.
2. Sign in to wallhaven in Chrome. Complete the human verification if asked. Register first
   if you do not have an account.
3. After signing in, leave the browser alone. The script saves the API key to
   `wallhaven\apikey.txt`, saves the browser session to `wallhaven\auth.json`, and closes
   Chrome.
4. These three lines in the Command Prompt window mean it worked:

   ```
   API Key: xxxxxxxx...xxxx
   已保存: ...\apikey.txt
   在线校验通过：purity=sfw,sketchy,nsfw
   ```

`apikey.txt` is used by the API channel. `auth.json` contains the browser session, is created
only by Option B, and is needed for the web channel (`"source": "wallhaven-web"`). Treat both
files as account credentials and do not share them.

The program prints status messages in Chinese. The quoted messages above are shown as they
appear in the window.

| Problem | What to do |
|---|---|
| Stuck at `Cloudflare 校验中` | Complete the human verification in the Chrome window. |
| Stops after `现在没有登录。` | Sign in manually in Chrome and the script continues. If it still stops, sign in first and run `run-login.cmd` again. |
| `在线校验没过` or HTTP 401 | Open Settings → Account, regenerate the API key, and run `run-login.cmd` again. Alternatively, update `wallhaven\apikey.txt` by hand. |
| NSFW downloads used to work but stopped | The key or browser session has expired. Run `run-login.cmd` again. |

## 3. Settings in config.json

Download settings are stored in `config.json` in the extracted folder. Open it in Notepad,
change the values inside the quotes and save. The next run of `run-wallhaven.cmd` uses the new
values. Keep the quotes and commas intact.

`config.example.json` is a commented reference: every field is explained there. Lines beginning
with `#` are comments. Both `config.json` and `config.jsonc` accept comments.

### Browse category tags offline

Open Downloads → Browse tags. Search in English or Chinese, or choose Entertainment → Movies and Nature → Landscapes. You can browse all 9 categories and 47 subcategories offline. In the default library, the count and previews show images already in matching folders.

Click Apply tags. Check image categories, ratings and sizes, then click Start download. The app searches Wallhaven online for movies and landscape separately. Select Also download keywords as separate groups to include your own queries. Save filters stores the subcategory IDs in selected_categories for the app and script. Earlier exact tags still run by ID until you remove them.

### Query

A space between words means both words must appear; it is not a fuzzy search.

| You want | Write |
|---|---|
| both words | `"anime girl"` |
| either word | `"anime OR scenery"` |
| exclude a word | `"anime -monochrome"` |
| images from one uploader | `"@someone"` |
| images similar to one wallpaper | `"like:ogwo8l"` |
| PNG only / fixed aspect ratio | `"type:png"` / `"ratio:16x9"` |

### Proxy

| Value | Meaning |
|---|---|
| `"proxy": "auto"` | Detect the Windows proxy automatically, then try ports 7890, 7897 and 10809. |
| `"proxy": "http://127.0.0.1:7890"` | Use this proxy explicitly. Clash commonly uses 7890 or 7897; v2rayN commonly uses 10809. |
| `"proxy": ""` | No proxy. Only works if wallhaven.cc is directly reachable. |

Your proxy application usually calls this the HTTP port or mixed port. If downloads still time
out, check the port number and make sure the proxy is running.

### Account (optional)

`run-login.cmd` also reads `username` and `password` from `config.json`. Leaving them empty is
safer: the script opens the sign-in page and you type them there. If filled in, they are stored
as plain text, so do not share `config.json`.

## 4. Using the gallery

Double-click `run-serve.exe` to open the gallery. Click a thumbnail to view it full screen; use `←` and `→` to move between images and `Esc` to close the full-screen view.

The bottom bar shows the position (index / total), resolution, file size and filter details. Local libraries show the original filename. Built-in Wallhaven images hide the downloader's generated filename (Wallhaven's API has no separate title or description field); local files still using the downloader's wh_ / wallhaven_ naming pattern also hide the filename.

To save an image to your favorites, click **♡** on its thumbnail or in the full-screen view. The **♥ Favorites** button in the top bar opens the list, and **×** removes an image from it.

The slideshow uses a separate library. Click **▤** on a thumbnail, or “Add to library” in the full-screen view, to add an image. Open **▤ Library** in the top bar to set the interval and start or stop playback. Windows plays the images in this library, not your favorites, and the slideshow keeps running after you close the gallery window.

**Using your own image folders.** The top bar has a **▦ Local library** button for folders that already exist on your computer. Paste a folder path (for example `Pictures\Wallpapers`; relative paths start from the gallery program folder, or paste a folder path copied from Explorer), or click the folder icon at the right of the path box to choose a folder in a native Windows dialog — the selected path is filled in automatically. Optionally give it a name, then choose **Add & open**. The gallery scans `.jpg`, `.jpeg`, `.png`, and `.bmp` files inside that folder and never moves or uploads them. The first scan creates cached `_thumbs` thumbnails inside each image folder, just like the built-in gallery. Missing thumbnails are generated in parallel (up to 12 worker threads, bounded by available memory) and the status line shows live progress such as “Generating thumbnails… 1233 / 1854”; existing caches are reused so later scans are fast. Unreadable source images are skipped.

**Favorites, the slideshow library, and its interval are shared by every library:** an image collected in one folder appears in the same lists everywhere. Only the filter selection and cached index stay per folder. Open **▦ Local library** again to switch folders, **Rescan** after adding or removing pictures, or **Remove** a folder from the list. Removing also removes that folder's entries from the shared favorites and slideshow library, but never deletes the folder or its images. Every library page controls the same Windows slideshow; stop playback before removing the local library that is currently supplying it.

Click **✕** on a thumbnail, or “Delete” below the full-screen image, to move an image to the Windows Recycle Bin. After you confirm, the original can still be restored from the Recycle Bin; it is removed from the gallery, Favorites, and the slideshow library, and the index is rebuilt. If the location does not support the Recycle Bin or the operation fails, the file is left untouched and an error is shown.

The button below the full-screen image sets the current image as your desktop wallpaper. Closing the gallery window exits the viewer started by `run-serve.exe`.

## 5. Downloading more images

1. Change `query` or `count` in `config.json`, save the file, and double-click
   `run-wallhaven.cmd`. Leave its window open while it runs and press any key to close it when
   it finishes.
2. To see a different selection, change `sorting` to `"random"` and run the downloader again.
3. If it says `第一页就 0 张`, you have probably already downloaded everything for that query.
   Try different keywords, another sorting mode, or a larger count.

## 6. Troubleshooting

| Problem | What to do |
|---|---|
| A .cmd window flashes and closes immediately | The path may contain non-ASCII characters or spaces, or security software blocked it. Move the whole folder to a short ASCII path (for example a folder named `wallhaven`) and add it to your antivirus exclusions. |
| No NSFW images | Check that NSFW is enabled for your account and run `run-login.cmd` again, or check `apikey.txt` by hand. |
| HTTP 429 | You are being rate-limited. Wait 10–30 minutes and increase `sleep` in `config.json`. Already-downloaded images are not fetched again. |
| Broken thumbnails or an empty gallery | Keep the folder structure intact and double-click `run-serve.exe` again. It rebuilds the index and any missing thumbnails. |
| Adding a local library says `not found` | The gallery window may still be connected to an older background process. Close all gallery windows, reopen `run-serve.exe`, then refresh the window before adding the folder. Paste the path from Explorer's address bar so every character and separator is exact. |
| A local folder is listed as missing or shows no images | Check the folder spelling and drive letter first. Only existing folders with `.jpg/.jpeg/.png/.bmp` files are shown. After adding or removing pictures inside a working local folder, open **▦ Local library** and choose **Rescan**. |
| Slideshow fails to start | Make sure the slideshow library has images whose original files still exist. The desktop helper is compiled on demand by the .NET Framework compiler bundled with Windows (`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`). If the error names a missing compiler, check that this system file is present and not blocked by security software, then reopen the gallery. |
| Antivirus warning | The program launches Chrome and changes the desktop wallpaper through Windows. Add the whole folder to your antivirus exclusions. |

## 7. Uninstalling

Delete the whole folder. The program does not create an uninstall entry or install a service.
"""

MD_ZH = r"""# wallhaven-gallery 使用说明

> 版本 {VER} · Windows 10 / 11（64 位）

解压后双击 `run-serve.exe`，即可配置、下载和浏览壁纸。

## 一、开始使用

1. 把压缩包解压到一个简短的纯英文路径，例如名为 `wallhaven` 的文件夹。路径中尽量不要有中文和空格，也不要放在桌面或 `Program Files` 下，程序需要写入自己所在的文件夹。
2. 双击 run-serve.exe，在「设置」中检查代理和存储目录。需要登录时，在账号页打开浏览器登录。
3. 进入「下载中心」，填写关键词或点「浏览标签」，先选全年龄、每组 5 张，点击「开始下载」。要下次沿用这些条件，可点「保存配置」。
4. 下载时可以继续看图、暂停或停止。停止或关闭窗口后已下载的文件会保留。索引生成后回到默认图库查看。更改下载目录需保存并重启，原图不会搬迁。

在「设置 → 关于与更新」查看新版或关闭每日启动检查。先保存设置，等下载和扫描结束。免安装正式版点「立即更新」后等待图库重启，轻量版请前往发布页下载。安装中断时保留 .update 目录并重新打开 run-serve.exe。

目录中的 `run-serve.cmd` 是为旧快捷方式保留的兼容入口，它只是转去调用 `run-serve.exe`。直接双击 `run-serve.exe` 不会出现 `.cmd` 文件启动时短暂闪现的控制台窗口。

轻量版不包含 Python 运行时：请先安装 Python 3.10 或更高版本，双击一次 `setup.cmd`，然后按上面的步骤使用。

## 二、取得 API Key

wallhaven 的 NSFW 内容需要登录后才能获取。下载器使用 API Key，程序会把它保存在 `wallhaven\apikey.txt`，所以只需要提供一次。可以用下面任意一种方法。

### 方法一：从网页复制 API Key

1. 用浏览器打开 **wallhaven.cc** 并登录，进入 **Settings → Account**。
2. 复制页面中的 **API Key**（32 位字母和数字）。
3. 在解压目录中打开 `wallhaven\` 文件夹（和 `wallpaper.py` 在同一层），新建纯文本文件 `apikey.txt`，把 Key 粘贴进去。文件里只写这一行，不要加引号或其他文字。
4. 保存文件。下次运行 `run-wallhaven.cmd` 时会自动读取。

### 方法二：运行 run-login.cmd 自动获取

1. 双击 `run-login.cmd`，会打开一个 Chrome 窗口和一个命令提示符窗口。
2. 在 Chrome 中登录 wallhaven。如果出现人机验证，按页面提示完成。没有账号时先注册。
3. 登录成功后不用操作浏览器。脚本会读取 API Key，保存到 `wallhaven\apikey.txt`，同时把浏览器登录状态保存到 `wallhaven\auth.json`，然后关闭 Chrome。
4. 命令提示符窗口中出现以下三行，说明操作成功：

   ```
   API Key: xxxxxxxx...xxxx
   已保存: ...\apikey.txt
   在线校验通过：purity=sfw,sketchy,nsfw
   ```

`apikey.txt` 供 API 通道使用；`auth.json` 保存浏览器登录状态，只有使用方法二时才会生成，网页通道（`"source": "wallhaven-web"`）需要它。这两个文件都相当于账号凭据，请不要发给别人。

程序的状态信息是中文的，上面引用的是窗口中实际显示的文字。

| 遇到的情况 | 处理方法 |
|---|---|
| 一直停在 `Cloudflare 校验中` | 在 Chrome 窗口中完成人机验证。 |
| 提示 `现在没有登录。` 后停止 | 在 Chrome 中手动登录后脚本会继续。如果仍然停止，可以先登录好，再运行一次 `run-login.cmd`。 |
| `在线校验没过` 或 HTTP 401 | 进入 Settings → Account，重新生成 API Key，再运行 `run-login.cmd`；也可以手动把新的 Key 写入 `wallhaven\apikey.txt`。 |
| 以前能下载 NSFW，现在不行 | Key 或浏览器登录状态已过期，重新运行 `run-login.cmd`。 |

## 三、config.json 设置

下载相关的设置都在解压目录的 `config.json` 中。用记事本打开，修改引号内的值并保存，下次运行 `run-wallhaven.cmd` 时就会生效。请不要删除引号和逗号。

`config.example.json` 是带说明的参考文件。`config.json` 和 `config.jsonc` 都支持注释。

### 离线浏览分类标签

打开「下载中心 → 浏览标签」，可用中英文搜索，也可以跨分类选择「娱乐 → 电影」和「自然 → 风景」。内置 9 个一级分类和 47 个二级标签，浏览和搜索无需联网。在默认图库中，底部会显示对应目录已收录的本地图片数量和缩略图。

点「应用标签」，检查图片分类、分级和尺寸，再点「开始下载」。上例会用 movies 和 landscape 分别联网搜索。勾选「同时下载关键词」可追加手填关键词组。点「保存配置」后，二级编号会写入 selected_categories，脚本也能沿用。旧版精确标签仍按原 ID 查询，可点 × 移除。

### 关键词 query

两个词之间用空格分隔，表示两个词都必须出现，不是模糊搜索。

| 需要的效果 | 写法 |
|---|---|
| 同时包含两个词 | `"anime girl"` |
| 包含任意一个词 | `"anime OR scenery"` |
| 排除某个词 | `"anime -monochrome"` |
| 只显示某位上传者的图片 | `"@someone"` |
| 与某张壁纸相似 | `"like:ogwo8l"` |
| 只要 PNG / 限定宽高比 | `"type:png"` / `"ratio:16x9"` |

### 代理 proxy

| 填写内容 | 含义 |
|---|---|
| `"proxy": "auto"` | 自动检测 Windows 系统代理，然后依次尝试 7890、7897、10809 端口。 |
| `"proxy": "http://127.0.0.1:7890"` | 明确使用这个代理。Clash 常用 7890 或 7897，v2rayN 常用 10809。 |
| `"proxy": ""` | 不使用代理。只有能直接访问 wallhaven.cc 时才这样填写。 |

代理软件通常把端口标为“HTTP 端口”或“混合端口”。如果填写后仍然超时，请检查端口是否正确，以及代理软件是否已经开启。

### 账号密码（可选）

`run-login.cmd` 也会读取 `config.json` 中的 `username` 和 `password`。建议留空，让脚本打开登录页后手动输入。如果填写，它们会以明文保存在本机，请不要把 `config.json` 发给别人。

## 四、看图、收藏与轮放

双击 `run-serve.exe` 打开图库。点击缩略图可以全屏查看；全屏时按 `←`、`→` 翻页，按 `Esc` 关闭全屏。

底部信息栏会显示序号 / 总数、分辨率、文件大小和分级/比例/分辨率档。本地图库显示原始文件名；内置 Wallhaven 图片隐藏下载器生成的文件名（Wallhaven API 没有单独的标题或简介字段，只提供作品 ID 和标签）；本地图库中仍使用下载器 wh_ / wallhaven_ 命名格式的文件也会隐藏文件名。

在缩略图或全屏界面中点击 **♡** 可以收藏图片。顶栏的 **♥ 收藏夹** 会显示收藏列表，**×** 用来取消收藏。

轮放使用单独的轮放库。点击缩略图上的 **▤**，或全屏界面中的“加入轮放库”，把图片加入轮放库。打开顶栏的 **▤ 轮放库** 可以设置间隔时间，并用“开始轮放 / 停止轮放”控制。Windows 幻灯片轮放的是轮放库里的图片，不是收藏夹；关闭图库窗口后轮放仍会继续。

**使用自己的图片文件夹。** 顶栏的 **▦ 本地图库** 可以把电脑上已有的文件夹加入图库。粘贴文件夹路径（例如 `Pictures\Wallpapers`；相对路径从图库程序所在目录算起，也可以直接粘贴从资源管理器复制的路径），或点路径输入框右侧的文件夹图标，在 Windows 文件夹选择窗口中选中目录，路径会自动填入。可以给它起个名字，然后点 **添加并打开**。程序会扫描该文件夹里的 `.jpg`、`.jpeg`、`.png`、`.bmp` 图片，不会移动或上传原文件。第一次扫描会在每个存图的子目录里生成 `_thumbs` 缩略图缓存，和内置图库一样。缺失的缩略图会多线程并行生成（最多 12 个线程，并按可用内存限流），状态栏实时显示「正在生成缩略图… 1233 / 1854」等进度；已有缓存会直接复用，所以之后的扫描很快。无法解码的损坏源图会被跳过。

**收藏夹、轮放库和轮放间隔由所有图库共用：** 在一个文件夹里收藏或加入轮放库的图片，切到其它图库后仍然在同一个列表里。只有筛选状态和索引缓存按文件夹分开。再次打开 **▦ 本地图库** 可以切换文件夹；在文件夹里增删图片后点 **重新扫描**；**移除** 会把文件夹从列表里去掉，同时从公共收藏夹和轮放库清掉它的条目，但不会删除文件夹和原图片。所有图库页面控制同一个 Windows 幻灯片；要移除正在提供轮放素材的本地图库，请先停止轮放。

点击缩略图上的 **✕**，或全屏界面下方的“删除”，会把图片移入 Windows 回收站。确认后原图仍然可以从回收站还原；它会从图库、收藏夹和轮放库中移除，并重建图库索引。如果所在位置不支持回收站或操作失败，原文件不会改动，并会提示失败原因。

全屏界面下方的按钮可以把当前图片设为桌面壁纸。关闭图库窗口会结束 `run-serve.exe` 启动的看图程序。

## 五、再下载一批图片

1. 在 `config.json` 中修改 `query` 或 `count`，保存后双击 `run-wallhaven.cmd`。运行期间不要关闭窗口，结束后按任意键关闭。
2. 想换一批图片，可以把 `sorting` 改成 `"random"` 再运行一次。
3. 如果提示 `第一页就 0 张`，通常说明这个搜索条件下的图片都已经下载过了。可以换关键词、换排序方式，或把 `count` 调大后再试。

## 六、常见问题

| 现象 | 处理方法 |
|---|---|
| 双击 .cmd 后窗口一闪就消失 | 路径中可能有中文或空格，也可能被安全软件拦截。请把整个文件夹移到简短的纯英文、无空格路径（例如名为 `wallhaven` 的文件夹），并把该目录加入安全软件的白名单。 |
| 下载不到 NSFW 图片 | 确认账号已开启 NSFW，并重新运行 `run-login.cmd`；也可以手动检查 `apikey.txt`。 |
| 提示 HTTP 429 | 请求过于频繁，请等待 10–30 分钟，并把 `config.json` 中的 `sleep` 调大。已经下载过的文件不会重复下载。 |
| 缩略图无法显示或图库空白 | 保持文件夹结构完整，重新双击 `run-serve.exe`。程序会重建索引并补齐缺失的缩略图。 |
| 添加本地图库时提示 `not found` | 图库窗口可能还连着旧版后台进程。请关闭所有图库窗口，重新双击 `run-serve.exe`，刷新窗口后再添加文件夹。路径建议直接从资源管理器地址栏复制，确保每个字和分隔符都准确。 |
| 本地图库显示“文件夹不存在”或一张图都没有 | 先核对文件夹名称、盘符和连字符是否与磁盘一致。只显示真实存在的文件夹及其中的 `.jpg/.jpeg/.png/.bmp` 图片。在已添加的本地文件夹里增删图片后，打开 **▦ 本地图库** 点 **重新扫描**。 |
| 轮放提示启动失败 | 先确认轮放库里有图片，且原文件仍在原位置。桌面轮放助手由 Windows 自带的 .NET Framework C# 编译器（`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`）在点击时编译。如果提示找不到编译器，检查这个系统文件是否还在、是否被杀毒软件拦截，然后重新打开图库。 |
| 杀毒软件提示风险 | 程序会启动 Chrome，并通过 Windows 设置桌面壁纸。把整个文件夹加入杀毒软件的信任列表即可。 |

## 七、卸载

直接删除整个文件夹。程序不会写入卸载项，也不会安装服务。
"""


def img_b64(path: Path, width: int = 1000) -> str:
    im = Image.open(path).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def build_html(body: str, shot: str, lang: str) -> str:
    tag, title = ("en", "wallhaven-gallery user manual") if lang == "en" else \
                 ("zh-CN", "wallhaven-gallery 使用说明")
    page = HEAD.replace("{lang}", tag).replace("{title}", title).replace("{css}", CSS)
    return (page + body).replace("{SHOT_UI}", shot).replace("{VER}", VER)


# ---- PDF：直接用浏览器自带的 --print-to-pdf，不引 wkhtmltopdf 之类的依赖 ----
# 顺序按「这台机器上最可能装的」排：Chrome 优先，Edge 兜底（Win10/11 自带）。
def browser_candidates() -> list:
    """从 PATH 和系统环境变量推导浏览器位置，不硬编码安装盘符。"""
    out = []
    browsers = (
        ("chrome.exe", ("Google", "Chrome", "Application", "chrome.exe")),
        ("msedge.exe", ("Microsoft", "Edge", "Application", "msedge.exe")),
    )
    for exe_name, parts in browsers:
        found = shutil.which(exe_name)
        if found and found not in out:
            out.append(found)
        for env_name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_name)
            if not base:
                continue
            path = str(Path(base).joinpath(*parts))
            if path not in out:
                out.append(path)
    return out


def find_browser() -> str:
    for p in browser_candidates():
        if Path(p).is_file():
            return p
    return ""


def print_pdf(html: Path, pdf: Path) -> bool:
    """HTML → A4 PDF。找不到浏览器就跳过（md 还能看，不阻断打包）。"""
    exe = find_browser()
    if not exe:
        print("  跳过 %s：没找到 Chrome / Edge" % pdf.name)
        return False
    pdf.unlink(missing_ok=True)
    cmd = [exe, "--headless", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--print-to-pdf=%s" % pdf,
           html.resolve().as_uri()]
    try:
        subprocess.run(cmd, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.SubprocessError, OSError) as exc:
        print("  打 PDF 失败 %s：%s" % (pdf.name, exc))
        return False
    return pdf.is_file()


def main() -> None:
    """生成两份说明书：html + md + pdf，共 6 个文件，全写到项目根目录。"""
    shot = img_b64(WS / "ui_manual.png")
    for lang, body, md, html_name, md_name, pdf_name in (
        ("en", BODY_EN, MD_EN, "_manual-en.html", "Manual-EN.md", "Manual-EN.pdf"),
        ("zh", BODY_ZH, MD_ZH, "_manual-zh.html", "Manual-ZH.md", "Manual-ZH.pdf"),
    ):
        html_path = WS / html_name
        md_path = WS / md_name
        pdf_path = WS / pdf_name
        html_path.write_text(build_html(body, shot, lang), encoding="utf-8")
        md_path.write_text(md.replace("{VER}", VER), encoding="utf-8")
        print("%-20s %d chars" % (html_name, html_path.stat().st_size))
        print("%-20s %d chars" % (md_name, md_path.stat().st_size))
        if print_pdf(html_path, pdf_path):
            print("%-20s %d bytes" % (pdf_name, pdf_path.stat().st_size))


if __name__ == "__main__":
    main()
