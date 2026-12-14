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

BODY_EN = """
<h1>wallhaven wallpaper downloader</h1>
<div class="sub">User manual · v{VER} · Windows 10 / 11 (64-bit)</div>

<div class="lead">
Extract → double-click <b>run-login.cmd</b> once → double-click <b>run-wallhaven.cmd</b> to download
→ double-click <b>run-serve.cmd</b> to browse.<br>
No Python to install, nothing to compile; NSFW content needs the one-time sign-in from section 2.
</div>

<h2>1. Three steps</h2>
<ol>
  <li><b>Extract</b> to a path with no spaces or non-ASCII characters, e.g. <code>D:\\wallhaven</code>.
      Avoid the Desktop and <code>Program Files</code> (no write permission there).</li>
  <li><b>Double-click <code>run-login.cmd</code></b> and sign in once — see section 2.</li>
  <li><b>Double-click <code>run-wallhaven.cmd</code></b> to fetch a batch (the first run takes a few
      minutes; leave the window open, press any key when it finishes), then double-click
      <code>run-serve.cmd</code> to browse.</li>
</ol>

<img src="{SHOT_UI}" alt="gallery">
<div class="cap">The gallery: facet menu, level controls and paging on top, thumbnails below.
Click any image for a full-screen view.</div>

<h2>2. Get an API token — two ways, pick one</h2>
<p>wallhaven only serves NSFW images to <b>signed-in users</b>. You need a token once; the program
stores it on your machine and every later download and gallery session reuses it.</p>

<p><b>Way A — paste the API key yourself (no browser automation):</b></p>
<ol>
  <li>Sign in at <b>wallhaven.cc</b> in your browser and open <b>Settings → Account</b>.</li>
  <li>Copy the <b>API Key</b> (32 letters and digits).</li>
  <li>In the extracted folder, create a plain text file named <b><code>apikey.txt</code></b>
      inside the <b><code>wallhaven\\</code></b> folder (next to <code>wallpaper.py</code>) and
      paste the key as the only line — no quotes, no extra text.</li>
  <li>Save. The next <code>run-wallhaven.cmd</code> reads it automatically.</li>
</ol>

<p><b>Way B — let <code>run-login.cmd</code> fetch it (also stores the browser session):</b></p>
<ol>
  <li>Double-click <b><code>run-login.cmd</code></b>. A Chrome window and a console window appear.</li>
  <li><b>Sign in</b> in Chrome (click Register if you have no account). If a "verify you are human"
      challenge appears, <b>click the checkbox</b> — the script waits for it to clear.</li>
  <li>Once you are signed in, <b>do nothing</b>: the script opens the settings page, reads the token,
      saves it to <code>wallhaven\\apikey.txt</code>, and closes the browser.</li>
  <li>These three lines in the console mean success:
      <div class="mono">API Key: xxxxxxxx...xxxx<br>已保存: ...\\apikey.txt<br>在线校验通过：purity=sfw,sketchy,nsfw</div>
      Press any key to close the window.</li>
</ol>

<div class="note">
<b>Where the token lives:</b> <code>wallhaven\\apikey.txt</code> (32 alphanumerics, used by the API
channel) and — only when you use Way B — the browser session in <code>wallhaven\\auth.json</code>
(used by the web channel). Those files <b>are your account</b> — never share them. Way A is enough
for normal use; Way B additionally gives you <code>auth.json</code>, which the
<code>"source": "wallhaven-web"</code> channel needs.
</div>

<table>
<tr><th>Symptom</th><th>What to do</th></tr>
<tr><td>Console keeps showing <code>Cloudflare 校验中</code></td>
    <td>Click the human-verification checkbox in Chrome; the script continues on its own.</td></tr>
<tr><td>It prints <code>现在没有登录。</code> and stops</td>
    <td>Sign in manually in Chrome and it will resume; or run <code>run-login.cmd</code> again
        after signing in.</td></tr>
<tr><td><code>在线校验没过</code> / 401</td>
    <td>Go to wallhaven.cc → Settings → Account, click <b>Regenerate</b>, then run
        <code>run-login.cmd</code> again — or paste the new key into
        <code>wallhaven\\apikey.txt</code> (Way A).</td></tr>
<tr><td>NSFW used to download, now it does not</td>
    <td>The token expired. Run <code>run-login.cmd</code> once more.</td></tr>
</table>
<p class="small">Console output is in Chinese; the strings above are quoted verbatim from the program
so you can match them against what you see.</p>

<h2>3. Configure config.json (query / proxy / account)</h2>
<p>Everything you may want to change lives in <b><code>config.json</code></b>, next to the
<code>run-*.cmd</code> files. <b>Open it in Notepad → edit what is inside the quotes → save</b>;
the next <code>run-wallhaven.cmd</code> picks it up. Keep the quotes and the commas.</p>
<p>To see what each field does, open <b><code>config.example.json</code></b> in the same folder —
every line is documented there (lines starting with <code>#</code> are comments; the program skips
them). Read the two side by side.</p>
<p class="small">Why <code>config.json</code> has no comments: JSON as a format does not allow them,
and editors underline any file that contains <code>#</code>. If you want comments anyway, rename the
file to <code>config.jsonc</code> — the program accepts it and VS Code / IDEA stay quiet.</p>

<h3>Query syntax</h3>
<table>
<tr><th>You want</th><th>Write</th></tr>
<tr><td>all of these words</td><td><code>"anime girl"</code> — a space means AND, this is not fuzzy search</td></tr>
<tr><td>either word</td><td><code>"anime OR scenery"</code></td></tr>
<tr><td>anything but this</td><td><code>"anime -monochrome"</code></td></tr>
<tr><td>one uploader's work</td><td><code>"@someone"</code></td></tr>
<tr><td>similar to an image</td><td><code>"like:ogwo8l"</code></td></tr>
<tr><td>png only / fixed ratio</td><td><code>"type:png"</code> / <code>"ratio:16x9"</code></td></tr>
</table>
<p class="small">Terms are ANDed: the more you add, the fewer results. A too-narrow query returns
nothing — start with a single word.</p>

<h3>Proxy</h3>
<p>Connecting to wallhaven.cc directly usually times out, so set a proxy first — otherwise every
download fails:</p>
<table>
<tr><th>Value</th><th>Meaning</th></tr>
<tr><td><code>"proxy": "auto"</code></td><td>auto-detect: system proxy → common ports 7890 / 7897 / 10809</td></tr>
<tr><td><code>"proxy": "http://127.0.0.1:7890"</code></td><td>explicit (Clash is usually 7890 or 7897, v2rayN usually 10809)</td></tr>
<tr><td><code>"proxy": ""</code></td><td>direct — only if you can already reach the site</td></tr>
</table>
<p class="small">Don't know your port? Open your proxy client and look for "HTTP port" or
"mixed port". Still timing out after setting it → wrong port, or the proxy isn't running.</p>

<h3>Account (optional)</h3>
<p><code>run-login.cmd</code> reads <code>username</code> / <code>password</code> from the same
config.json: fill them in and you won't have to type anything in the browser. <b>Leaving them empty
is safer</b> — the script opens the sign-in page and you do it yourself. Filled-in credentials are
stored in plain text on this machine, so <b>never send config.json to anyone</b>.</p>

<h2>4. Browsing / favorites / slideshow</h2>
<ul>
  <li><b>Browse:</b> double-click <code>run-serve.cmd</code>, click a thumbnail for full screen,
      <code>←</code> <code>→</code> to move, <code>Esc</code> to close.</li>
  <li><b>Favorite:</b> click the <b>♡</b> in the top-right corner of an image. The
      <b>♥ favorites</b> button in the toolbar shows them full screen; <b>×</b> removes one
      (it asks first).</li>
  <li><b>Slideshow library:</b> click the <b>▤</b> on an image (or “add to library” in the
      large view) to put it in the slideshow library; the <b>▤ Library</b> button in the toolbar
      shows that list full screen, with the interval and the <b>▶ start</b> / <b>■ stop</b> button.
      That list — not your favorites — is what the Windows slideshow plays, and it <b>keeps running
      after you close the program</b>.</li>
  <li><b>Delete:</b> <b>✕</b> on a thumbnail, or "delete" under the large image — confirm and it is
      removed from disk (not recoverable).</li>
  <li><b>Set as wallpaper:</b> the button under the large image.</li>
  <li><b>Closing the window quits the program</b> — nothing is left running in the background.</li>
</ul>

<h2>5. Fetching another batch</h2>
<ol>
  <li>Double-click <b><code>run-wallhaven.cmd</code></b>, leave the window open, press any key when done.</li>
  <li>To change the query or the count: open <code>config.json</code> in Notepad and edit
      <code>"query"</code> and <code>"count"</code>. Not sure what a field means? Open
      <code>config.example.json</code> next to it and compare.</li>
  <li>"第一页就 0 张" on the first page means you already have all of them. Change
      <code>"sorting"</code> to <code>"random"</code> and run again — you will get new images each time.</li>
</ol>

<h2>6. Troubleshooting</h2>
<table>
<tr><th>Symptom</th><th>What to do</th></tr>
<tr><td>A .cmd window flashes and disappears</td>
    <td>The path contains non-ASCII characters or spaces — move it to <code>D:\\wallhaven</code>.
        If your antivirus blocked it, add an exclusion.</td></tr>
<tr><td>No NSFW images</td><td>Run <code>run-login.cmd</code> again (section 2).</td></tr>
<tr><td>HTTP 429</td><td>Rate limited. Wait 10–30 minutes; already-downloaded images are never re-fetched.</td></tr>
<tr><td>Broken thumbnails / blank gallery</td>
    <td>Keep the folder intact — <code>wall.html</code> must sit next to the images. Run
        <code>run-serve.cmd</code> again.</td></tr>
<tr><td>Antivirus flags it</td>
    <td>It launches Chrome and writes the wallpaper registry key; add an exclusion.</td></tr>
</table>

<h2>7. Uninstall</h2>
<p>Delete the whole folder. Nothing is written to the registry (the current wallpaper is a system
setting, unrelated to this program).</p>

<p class="small">
Provided "as is". Respect wallhaven's terms of service, keep the request rate sane, and mind image
copyright. The bundled Python is CPython 3.10 (python-build-standalone); its license is in
<code>python\\LICENSE.txt</code>.
</p>

</body></html>
"""

# ============================================================
#                        中文正文
# ============================================================

BODY_ZH = """
<h1>wallhaven 壁纸下载器</h1>
<div class="sub">使用说明 · v{VER} · Windows 10 / 11（64 位）</div>

<div class="lead">
解压 → 双击 <b>run-login.cmd</b> 登录一次 → 双击 <b>run-wallhaven.cmd</b> 下载 → 双击 <b>run-serve.cmd</b> 看图。<br>
不用装 Python，也不用改配置；成人内容要有登录才算数（第二节）。
</div>

<h2>一、三步开始</h2>
<ol>
  <li><b>解压</b>到纯英文路径，例如 <code>D:\\wallhaven</code>。
      别放桌面（路径含中文）和 <code>Program Files</code>（没有写权限）。</li>
  <li><b>双击 <code>run-login.cmd</code></b>，在弹出的浏览器里登录一次 —— 见第二节。</li>
  <li><b>先双击 <code>run-wallhaven.cmd</code> 下载一批图</b>（第一次要等几分钟，窗口别关；
      下完按任意键关掉），再双击 <code>run-serve.cmd</code> 就能看图了。</li>
</ol>

<img src="{SHOT_UI}" alt="图库">
<div class="cap">图库：最上面是筛选、层级、翻页，下面是图片墙；点图整屏看</div>

<h2>二、获取 Token —— 两种方式，选一种</h2>
<p>wallhaven 的成人内容只给<b>登录用户</b>。只需要一个 token，程序会把它存在本机，
之后下载、看图都自动复用。</p>

<p><b>方式 A：自己填 API Key（不打开浏览器自动化）</b></p>
<ol>
  <li>用浏览器登录 <b>wallhaven.cc</b>，打开 <b>Settings → Account</b>。</li>
  <li>复制页面上的 <b>API Key</b>（32 位字母数字）。</li>
  <li>解压目录里找到 <b><code>wallhaven\\</code></b> 文件夹（和 <code>wallpaper.py</code> 同级），
      新建一个纯文本文件 <b><code>apikey.txt</code></b>，把 key 粘进去（只写这一行，不要引号、不要多余文字）。</li>
  <li>保存即可，下次双击 <code>run-wallhaven.cmd</code> 自动读取。</li>
</ol>

<p><b>方式 B：双击 <code>run-login.cmd</code> 自动取（同时保存浏览器登录态）</b></p>
<ol>
  <li>双击 <b><code>run-login.cmd</code></b>：会弹出一个 Chrome 窗口和一个小黑窗口。</li>
  <li>在 Chrome 里<b>登录</b>（没账号就点 Register 注册）。
      出现「验证你是人类」就<b>点一下勾选框</b>，脚本会自己等它过去。</li>
  <li>登录成功后<b>什么都不用做</b>：脚本自己进设置页取 token、存成
      <code>wallhaven\\apikey.txt</code>，然后关掉浏览器。</li>
  <li>黑窗口最后出现这三行 = 成功：
      <div class="mono">API Key: xxxxxxxx...xxxx<br>已保存: ...\\apikey.txt<br>在线校验通过：purity=sfw,sketchy,nsfw</div>
      看到就按任意键关掉窗口。</li>
</ol>

<div class="note">
<b>token 存在哪：</b><code>wallhaven\\apikey.txt</code>（32 位字母数字，API 通道用）+
仅方式 B 会有的登录态 <code>wallhaven\\auth.json</code>（网页通道用）。
这两个文件<b>等于你的账号</b>，别发给别人。方式 A 对正常使用已经够用；要用
<code>"source": "wallhaven-web"</code> 网页通道，才需要方式 B 的 <code>auth.json</code>。
</div>

<table>
<tr><th>遇到的情况</th><th>怎么办</th></tr>
<tr><td>黑窗口一直显示 <code>Cloudflare 校验中</code></td>
    <td>在 Chrome 里点一下人机验证的勾选框，脚本会自己继续。</td></tr>
<tr><td>提示「现在没有登录」后停住</td>
    <td>在 Chrome 里手动登录，成功后脚本自动往下走；也可以登录完再双击一次
        <code>run-login.cmd</code>。</td></tr>
<tr><td>提示 <code>在线校验没过</code> / 401</td>
    <td>到 wallhaven.cc → Settings → Account 点 <b>Regenerate</b>，再双击一次
        <code>run-login.cmd</code>；或者把新 key 填进 <code>wallhaven\\apikey.txt</code>（方式 A）。</td></tr>
<tr><td>以前能下，现在下不到成人内容</td>
    <td>凭证过期了，双击 <code>run-login.cmd</code> 重登一次。</td></tr>
</table>

<h2>三、配置 config.json（关键词 / 代理 / 账号）</h2>
<p>要改的都在 <b><code>config.json</code></b>（和 <code>run-*.cmd</code> 放在同一个文件夹）。
<b>用记事本打开 → 改引号里的内容 → 保存</b>，下次双击 <code>run-wallhaven.cmd</code> 就生效。
改的时候<b>别删引号</b>，也别落下逗号。</p>
<p>想看每个字段是干什么的：打开同文件夹的 <b><code>config.example.json</code></b>，
里面每一行都写了说明（<code>#</code> 开头的是注释行，程序不读）。两份对照着改最省事。</p>
<p class="small">为什么 config.json 里没有注释：标准 JSON 格式本来就不允许注释，
带 <code>#</code> 的文件用编辑器或在线校验工具打开会报错标红。真想留注释也有办法 ——
把文件名改成 <code>config.jsonc</code>，程序照样读，编辑器（VS Code / IDEA）也不会标红。</p>

<h3>关键词 query 怎么写</h3>
<table>
<tr><th>你想要的</th><th>怎么写</th></tr>
<tr><td>同时包含两个词</td><td><code>"anime girl"</code> —— 空格表示必须都满足，不是模糊搜索</td></tr>
<tr><td>两个词有任一个</td><td><code>"anime OR scenery"</code></td></tr>
<tr><td>不要黑白的</td><td><code>"anime -monochrome"</code></td></tr>
<tr><td>某个上传者的</td><td><code>"@someone"</code></td></tr>
<tr><td>和某张类似的</td><td><code>"like:ogwo8l"</code></td></tr>
<tr><td>只要 png / 限定比例</td><td><code>"type:png"</code>、<code>"ratio:16x9"</code></td></tr>
</table>
<p class="small">两个词是「且」关系，词越多结果越少；写太窄会一张都搜不到，先拿一个词试。</p>

<h3>代理（大陆基本必须）</h3>
<p>直连 wallhaven.cc 通常超时，先把代理填上，否则下载会一直失败：</p>
<table>
<tr><th>填什么</th><th>含义</th></tr>
<tr><td><code>"proxy": "auto"</code></td><td>自动找：系统代理 → 常见端口 7890 / 7897 / 10809</td></tr>
<tr><td><code>"proxy": "http://127.0.0.1:7890"</code></td><td>自己指定（Clash 常见 7890 或 7897，v2rayN 常见 10809）</td></tr>
<tr><td><code>"proxy": ""</code></td><td>直连 —— 只有本来就能访问外网才这么填</td></tr>
</table>
<p class="small">不知道自己端口：打开代理软件看「HTTP 端口」或「混合端口」那一项。
填完还是超时 → 端口写错，或者代理软件根本没开。</p>

<h3>账号密码（可选）</h3>
<p><code>run-login.cmd</code> 会从同一个 config.json 读 <code>username</code> / <code>password</code>：
填了就不用在浏览器里手输；<b>留空更安全</b>，脚本会打开登录页让你自己登。
填了就是明文存在本机，<b>别把 config.json 发给别人</b>。</p>

<h2>四、看图 / 收藏 / 轮放</h2>
<ul>
  <li><b>看图：</b>双击 <code>run-serve.cmd</code>，点缩略图整屏看，<code>←</code> <code>→</code> 翻页，<code>Esc</code> 退出。</li>
  <li><b>收藏：</b>图片右上角 <b>♡</b> 点一下就收藏；顶栏 <b>「♥ 收藏夹」</b> 整屏看收藏，
      <b>×</b> 取消收藏（会先问一次）。</li>
  <li><b>轮放库：</b>图片右上角 <b>▤</b>（或大图底部「加入轮放库」）把图加进轮放库；顶栏
      <b>「▤ 轮放库」</b> 整屏看这个列表，里面有「每 __ 秒」和
      <b>「▶ 开始轮放 / ■ 停止轮放」</b>。Windows 幻灯片轮放的就是<b>这个列表</b>（不是收藏夹），
      <b>关掉程序也继续换</b>。</li>
  <li><b>删图：</b>缩略图右上角 <b>✕</b> 或大图底部「删除」，确认后从本机删掉（不可恢复）。</li>
  <li><b>设壁纸：</b>大图底部「设为壁纸」。</li>
  <li><b>关窗口 = 关程序</b>，不会留后台进程。</li>
</ul>

<h2>五、想再抓一批新图</h2>
<ol>
  <li>双击 <b><code>run-wallhaven.cmd</code></b>，窗口别关；跑完按任意键关掉。</li>
  <li>想换关键词 / 张数：记事本打开 <code>config.json</code>，改 <code>"query"</code>（关键词）
      和 <code>"count"</code>（张数）两行。不知道某个字段什么意思，就开旁边的
      <code>config.example.json</code> 对照。</li>
  <li>提示「第一页就 0 张」= 这些图已经下过了。把 <code>config.json</code> 里的
      <code>"sorting"</code> 改成 <code>"random"</code> 再跑，每次都会补新的。</li>
</ol>

<h2>六、常见问题</h2>
<table>
<tr><th>现象</th><th>处理</th></tr>
<tr><td>双击 .cmd 一闪就没</td>
    <td>路径含中文或空格 —— 挪到 <code>D:\\wallhaven</code> 这种纯英文路径；被杀软拦了就加白名单。</td></tr>
<tr><td>下不到成人内容</td><td>重跑 <code>run-login.cmd</code>（第二节）。</td></tr>
<tr><td>提示 429</td><td>被限流，等 10～30 分钟再跑；已下载的不会重复下。</td></tr>
<tr><td>图库是破图 / 空白</td>
    <td>整个文件夹别拆开，<code>wall.html</code> 要和图片放在一起；重新双击 <code>run-serve.cmd</code>。</td></tr>
<tr><td>杀毒软件报毒</td><td>程序会调用 Chrome、写注册表换壁纸，加白名单即可。</td></tr>
</table>

<h2>七、卸载</h2>
<p>删掉整个文件夹就行，不写注册表残留（壁纸是系统状态，跟程序无关）。</p>

<p class="small">
本程序按「现状」提供。请遵守 wallhaven 的使用条款、控制请求频率，注意图片版权。
内置 Python 为 CPython 3.10（python-build-standalone），许可见 <code>python\\LICENSE.txt</code>。
</p>

</body></html>
"""


# ============================================================
#                        Markdown 版本
# ============================================================

MD_EN = """# wallhaven wallpaper downloader — user manual

> v{VER} · Windows 10/11 64-bit · extract → sign in once → browse

## 1. Three steps

1. **Extract** to a path with no spaces or non-ASCII characters (e.g. `D:\\wallhaven`).
   Avoid the Desktop and `Program Files`.
2. Double-click **`run-login.cmd`** and sign in once (section 2).
3. Double-click **`run-wallhaven.cmd`** to fetch a batch (the first run takes a few minutes),
   then **`run-serve.cmd`** to browse.

## 2. Get an API token — two ways, pick one

wallhaven only serves NSFW to signed-in users. You need a token once, the program stores it
locally, and every later download and gallery session reuses it.

**Way A — paste the API key yourself (no browser automation):**

1. Sign in at **wallhaven.cc** in your browser and open **Settings → Account**.
2. Copy the **API Key** (32 letters and digits).
3. In the extracted folder, create a plain text file named **`apikey.txt`** inside the
   **`wallhaven\\`** folder (next to `wallpaper.py`) and paste the key as the only line —
   no quotes, no extra text.
4. Save. The next `run-wallhaven.cmd` reads it automatically.

**Way B — let `run-login.cmd` fetch it (also stores the browser session):**

1. Double-click **`run-login.cmd`**; a Chrome window and a console window appear.
2. Sign in in Chrome (Register if you have no account); if a "verify you are human" challenge
   appears, click the checkbox.
3. After signing in, do nothing: the script reads the token, saves it to `wallhaven\\apikey.txt`,
   and closes the browser.
4. These three lines mean success:

   ```
   API Key: xxxxxxxx...xxxx
   已保存: ...\\apikey.txt
   在线校验通过：purity=sfw,sketchy,nsfw
   ```

> The token is in `wallhaven\\apikey.txt` (API channel); the browser session in
> `wallhaven\\auth.json` exists only when you use Way B (web channel). Those files are your
> account — never share them. Way A is enough for normal use; Way B additionally gives you
> `auth.json`, which `"source": "wallhaven-web"` needs.

| Symptom | What to do |
|---|---|
| Console keeps showing `Cloudflare 校验中` | Click the human-verification checkbox in Chrome |
| Says `现在没有登录。` then stops | Sign in manually in Chrome, it resumes; or run `run-login.cmd` again |
| `在线校验没过` / 401 | Settings → Account → Regenerate, then run `run-login.cmd` again — or paste the new key into `wallhaven\\apikey.txt` (Way A) |
| NSFW worked before, not now | Token expired, run `run-login.cmd` again |

> Console output is in Chinese; the strings above are quoted verbatim from the program.

## 3. Configure config.json (query / proxy / account)

Everything is in `config.json` (same folder as `run-*.cmd`): **open in Notepad → edit inside the
quotes → save**; the next run picks it up. Keep the quotes and the commas.

To learn what each field does, open `config.example.json` next to it — every line is documented
there (`#` starts a comment, the program skips it).

> Why no comments in `config.json`: JSON does not allow them, and editors underline any file with
> `#`. Want comments anyway? Rename to `config.jsonc` — accepted, and editors stay quiet.

**Query** (a space means AND, not fuzzy search):

| You want | Write |
|---|---|
| all of these words | `"anime girl"` |
| either word | `"anime OR scenery"` |
| anything but this | `"anime -monochrome"` |
| one uploader | `"@someone"` |
| similar to an image | `"like:ogwo8l"` |
| png only / fixed ratio | `"type:png"` / `"ratio:16x9"` |

**Proxy** (usually required):

| Value | Meaning |
|---|---|
| `"proxy": "auto"` | auto-detect system proxy, then 7890 / 7897 / 10809 |
| `"proxy": "http://127.0.0.1:7890"` | explicit (Clash 7890/7897, v2rayN 10809) |
| `"proxy": ""` | direct, only if you can already reach the site |

Don't know your port? Look for "HTTP port / mixed port" in your proxy client. Still timing out means
the port is wrong or the proxy is not running.

**Account (optional)**: `run-login.cmd` reads `username` / `password` from the same config.json.
Leaving them empty is safer (the script opens the sign-in page). Credentials are stored in plain
text — do not share config.json.

## 4. Browsing / favorites / slideshow

- Browse: `run-serve.cmd` → click a thumbnail for full screen, `←` `→` to move, `Esc` to close
- Favorite: the **♡** on a thumbnail; the **♥ favorites** button shows them full screen, **×** removes
  one (it asks first)
- Slideshow library: add images with the **▤** button, then the **▤ Library** panel has the
  interval and **▶ start** / **■ stop**; that list (not favorites) is what Windows plays, and it
  keeps running after you close the program

- Delete: **✕** on a thumbnail or "delete" under the large image (not recoverable)
- Set as wallpaper: the button under the large image
- Closing the window quits the program

## 5. Fetching another batch

1. Double-click **`run-wallhaven.cmd`**, leave the window open, press any key when done.
2. To change the query or count: edit `query` and `count` in `config.json`.
3. "第一页就 0 张" means you already have them all: set `sorting` to `"random"` and run again.

## 6. Troubleshooting

| Symptom | What to do |
|---|---|
| A .cmd window flashes and disappears | Non-ASCII path or antivirus block: move to a plain ASCII path, add an exclusion |
| No NSFW images | Run `run-login.cmd` again |
| HTTP 429 | Wait 10–30 minutes; downloaded images are never re-fetched |
| Broken thumbnails / blank gallery | Keep the folder intact and run `run-serve.cmd` again |
| Antivirus flags it | It launches Chrome and writes the wallpaper registry key; add an exclusion |

## 7. Uninstall

Delete the whole folder. Nothing is written to the registry.
"""

MD_ZH = """# wallhaven 壁纸下载器 —— 使用说明

> v{VER} · Windows 10/11 64 位 · 解压 → 登录一次 → 看图

## 一、三步开始

1. **解压**到纯英文路径（如 `D:\\wallhaven`），别放桌面 / `Program Files`。
2. 双击 **`run-login.cmd`** 登录一次（第二节）。
3. 双击 **`run-wallhaven.cmd`** 下载一批图（第一次要等几分钟），再双击 **`run-serve.cmd`** 看图。

## 二、获取 Token —— 两种方式，选一种

wallhaven 的成人内容只给登录用户。只要一个 token，程序存在本机，之后下载、看图自动复用。
下面引用的是控制台里实际会出现的原文。

**方式 A：自己填 API Key（不打开浏览器自动化）**

1. 用浏览器登录 **wallhaven.cc**，打开 **Settings → Account**。
2. 复制页面上的 **API Key**（32 位字母数字）。
3. 解压目录里找到 **`wallhaven\\`** 文件夹（和 `wallpaper.py` 同级），新建纯文本文件
   **`apikey.txt`**，把 key 粘进去（只写这一行，不要引号、不要多余文字）。
4. 保存即可，下次双击 `run-wallhaven.cmd` 自动读取。

**方式 B：双击 `run-login.cmd` 自动取（同时保存浏览器登录态）**

1. 双击 **`run-login.cmd`**，会弹出 Chrome 和小黑窗口。
2. 在 Chrome 里登录（没账号点 Register）；出现「验证你是人类」就点一下勾选框。
3. 登录成功后什么都不用做：脚本自动取 token 存进 `wallhaven\\apikey.txt`，然后关浏览器。
4. 黑窗口出现下面三行 = 成功：

   ```
   API Key: xxxxxxxx...xxxx
   已保存: ...\\apikey.txt
   在线校验通过：purity=sfw,sketchy,nsfw
   ```

> token 在 `wallhaven\\apikey.txt`（API 通道）；登录态 `wallhaven\\auth.json` 只有方式 B 才有
> （网页通道）。这两个文件等于你的账号，别外传。方式 A 对正常使用已经够用；要用
> `"source": "wallhaven-web"` 网页通道，才需要方式 B 的 `auth.json`。

| 遇到的情况 | 怎么办 |
|---|---|
| 一直显示 `Cloudflare 校验中` | 在 Chrome 里点一下人机验证勾选框 |
| 提示「现在没有登录」后停住 | 在 Chrome 里手动登录，脚本会自动继续；或登录完再跑一次 `run-login.cmd` |
| 提示 `在线校验没过` / 401 | Settings → Account 点 Regenerate，再跑一次 `run-login.cmd`；或者把新 key 填进 `wallhaven\\apikey.txt`（方式 A） |
| 以前能下、现在下不到 | 凭证过期，重跑 `run-login.cmd` |

## 三、配置 config.json（关键词 / 代理 / 账号）

要改的都在 `config.json`（和 `run-*.cmd` 同一个文件夹）：**记事本打开 → 改引号里的内容 → 保存**，
下次跑就生效。别删引号，也别落下逗号。

想看每个字段什么意思：打开同文件夹的 `config.example.json`，里面每行都写了说明
（`#` 开头是注释行，程序不读），两份对照着改。

> 为什么 config.json 里没有注释：标准 JSON 不允许注释，带 `#` 的文件用编辑器或在线校验
> 会报错标红。真想留注释：把文件名改成 `config.jsonc`，程序照样读，编辑器也不标红。

**关键词 query**（空格 = 必须都满足，不是模糊搜索）：

| 想要 | 写法 |
|---|---|
| 同时含两个词 | `"anime girl"` |
| 任一即可 | `"anime OR scenery"` |
| 排除某词 | `"anime -monochrome"` |
| 某上传者 | `"@someone"` |
| 和某张类似 | `"like:ogwo8l"` |
| 只要 png / 限定比例 | `"type:png"` / `"ratio:16x9"` |

**代理（大陆基本必须）**：

| 填什么 | 含义 |
|---|---|
| `"proxy": "auto"` | 自动找系统代理，再试 7890 / 7897 / 10809 |
| `"proxy": "http://127.0.0.1:7890"` | 自己指定（Clash 7890/7897，v2rayN 10809） |
| `"proxy": ""` | 直连，只有本来能上外网才这么填 |

不知道自己端口：看代理软件的「HTTP 端口 / 混合端口」。填了还超时 = 端口错或代理没开。

**账号密码（可选）**：`run-login.cmd` 会读同一个 config.json 的 `username` / `password`；
留空更安全（脚本会打开登录页让你自己登）。填了就是明文存本机，别把 config.json 外传。

## 四、看图 / 收藏 / 轮放

- 看图：`run-serve.cmd` → 点缩略图整屏看，`←` `→` 翻页，`Esc` 退出
- 收藏：图片右上角 **♡**；顶栏 **「♥ 收藏夹」** 整屏看，**×** 取消（会先确认）
- 轮放库：图片右上角 **▤** 加图，顶栏 **「▤ 轮放库」** 里有「每 __ 秒」和「▶ 开始轮放 / ■ 停止轮放」；
  轮放的是这个列表（不是收藏夹），关掉程序也继续
- 删图：缩略图右上角 **✕** 或大图底部「删除」（不可恢复）
- 设壁纸：大图底部「设为壁纸」
- 关窗口就是关程序

## 五、再抓一批新图

1. 双击 **`run-wallhaven.cmd`**，窗口别关；跑完按任意键关掉。
2. 换关键词 / 张数：记事本打开 `config.json`，改 `query` 和 `count`。
3. 提示「第一页就 0 张」= 已经下过：把 `sorting` 改成 `"random"` 再跑。

## 六、常见问题

| 现象 | 处理 |
|---|---|
| .cmd 一闪就没 | 路径含中文/被杀软拦：挪到纯英文路径 + 加白名单 |
| 下不到成人内容 | 重跑 `run-login.cmd` |
| 提示 429 | 等 10～30 分钟；已下的不会重复下 |
| 图库破图 / 空白 | 文件夹别拆开，重新双击 `run-serve.cmd` |
| 杀软报毒 | 会调 Chrome、写注册表，加白名单 |

## 七、卸载

删掉整个文件夹即可，不写注册表残留。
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
BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_browser() -> str:
    for p in BROWSERS:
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
