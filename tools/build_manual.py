"""生成中文使用说明（HTML → 交给 Chrome 打印成 PDF）。

    python tools/build_manual.py     # 写 _manual.html 和 使用说明.md
    # 再用 Chrome 打印 _manual.html -> 使用说明.pdf

刻意写得短：只讲「下载 / 参数 / 补 cookie / 常见问题」。
页面上的按钮、面板这些一看就懂的东西不写进说明书。
图片按 1000px 宽转 JPEG 再内嵌 base64，离线可渲染。

本文件放在 tools/ 而不是 src/：src/ 下的东西会被 build_dist.py 原样复制进包，
说明书生成器不该跟着发出去。
"""
import base64
import io
from pathlib import Path

from PIL import Image

# 脚本在 tools/，产物写到项目根目录
WS = Path(__file__).resolve().parents[1]
OUT_HTML = WS / "_manual.html"
OUT_PDF = WS / "使用说明.pdf"

VER = "0.4.8"


def img_b64(path: Path, width: int = 1000) -> str:
    im = Image.open(path).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


SHOT_UI = img_b64(WS / "ui_manual.png")

HTML = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>wallhaven-dl 使用说明</title>
<style>
  @page {{ size: A4; margin: 16mm 15mm; }}
  body {{ font-family: "Microsoft YaHei","Segoe UI",sans-serif; font-size: 10.5pt;
         line-height: 1.62; color: #1c1c1c; margin: 0; }}
  h1 {{ font-size: 20pt; margin: 0 0 2px; }}
  .sub {{ color: #666; font-size: 9.5pt; margin-bottom: 14px; }}
  h3 {{ font-size: 11pt; margin: 13px 0 5px; color: #1c3f66; }}
  h2 {{ font-size: 13pt; margin: 18px 0 7px; padding: 3px 0 3px 9px;
        border-left: 4px solid #2b6cb0; background: #f4f8fd; page-break-after: avoid; }}
  p {{ margin: 6px 0; }}
  ul, ol {{ margin: 6px 0; padding-left: 20px; }}
  li {{ margin: 3px 0; }}
  table {{ width: 100%; border-collapse: collapse; margin: 7px 0 9px; font-size: 9.3pt;
           page-break-inside: avoid; }}
  th, td {{ border: 1px solid #cfd8e3; padding: 4px 7px; vertical-align: top; text-align: left; }}
  th {{ background: #eaf1f9; }}
  td.k {{ white-space: nowrap; font-family: Consolas, monospace; font-size: 9pt; }}
  code {{ font-family: Consolas, monospace; background: #f1f3f6; padding: 1px 4px;
          border-radius: 3px; font-size: 9.2pt; }}
  .lead {{ background: #2b6cb0; color: #fff; padding: 9px 13px; border-radius: 6px;
           margin: 8px 0 12px; font-size: 10.2pt; }}
  .note {{ background: #f7fafc; border: 1px solid #d6e4f0; border-radius: 5px;
           padding: 7px 10px; margin: 8px 0; }}
  .warn {{ background: #fff5f5; border: 1px solid #f3c2c2; border-radius: 5px;
           padding: 7px 10px; margin: 8px 0; }}
  img {{ width: 100%; border: 1px solid #d5d9de; border-radius: 5px; margin: 6px 0 2px; }}
  .cap {{ color: #777; font-size: 9pt; text-align: center; margin-bottom: 8px; }}
  .small {{ font-size: 9pt; color: #666; }}
  .pb {{ page-break-before: always; }}
</style></head>
<body>

<h1>wallhaven 壁纸下载器</h1>
<div class="sub">使用说明 · v{VER} · Windows 10 / 11（64 位）</div>

<div class="lead">
解压 → 双击 <b>run-login.cmd</b> 登录一次 → 双击 <b>run-wallhaven.cmd</b> 下载 → 双击 <b>run-serve.cmd</b> 看图。<br>
不用装 Python，也不用改配置；成人内容要有登录才算数（第二节）。
</div>

<h2>一、三步开始</h2>
<ol>
  <li><b>解压</b>到纯英文路径，例如 <code>D:\wallhaven</code>。
      别放桌面（路径含中文）和 <code>Program Files</code>（没有写权限）。</li>
  <li><b>双击 <code>run-login.cmd</code></b>，在弹出的浏览器里登录一次 —— 见第二节。</li>
  <li><b>先双击 <code>run-wallhaven.cmd</code> 下载一批图</b>（第一次要等几分钟，窗口别关；
      下完按任意键关掉），再双击 <code>run-serve.cmd</code> 就能看图了。</li>
</ol>

<img src="{SHOT_UI}" alt="图库">
<div class="cap">图库：最上面是筛选、层级、翻页，下面是图片墙；点图整屏看</div>

<h2>二、登录并获取 Token（最重要，一次就够）</h2>
<p>wallhaven 的成人内容只给<b>登录用户</b>。程序要一次登录，把凭证（token）存在本机，
之后看图、下载都自动用它，<b>不用再登录</b>。</p>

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
<b>token 存在哪：</b><code>wallhaven\\apikey.txt</code>（32 位字母数字）+ 登录态
<code>wallhaven\\auth.json</code>。这两个文件<b>等于你的账号</b>，别发给别人。
程序每次运行都会自动读它们，<b>不需要你手填任何东西</b>。
</div>

<table>
<tr><th>遇到的情况</th><th>怎么办</th></tr>
<tr><td>黑窗口一直显示「Cloudflare 校验中」</td>
    <td>在 Chrome 里点一下人机验证的勾选框，脚本会自己继续。</td></tr>
<tr><td>提示「现在没有登录」后停住</td>
    <td>在 Chrome 里手动登录，成功后脚本自动往下走；也可以登录完再双击一次
        <code>run-login.cmd</code>。</td></tr>
<tr><td>提示「在线校验没过 / 401」</td>
    <td>到 wallhaven.cc → Settings → Account 点 <b>Regenerate</b>，再双击一次
        <code>run-login.cmd</code>。</td></tr>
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
  <li><b>轮放：</b>顶栏 <b>「▶ 轮放收藏夹」</b> 把收藏交给 Windows 自带的幻灯片放映，按「每 __ 秒」换，
      <b>关掉程序也继续换</b>；再点一次停止。</li>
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
    <td>路径含中文或空格 —— 挪到 <code>D:\wallhaven</code> 这种纯英文路径；被杀软拦了就加白名单。</td></tr>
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

OUT_HTML.write_text(HTML.replace("0.3.0", VER), encoding="utf-8")
print("html:", OUT_HTML, len(HTML), "chars")

MD = """# wallhaven 壁纸下载器 —— 使用说明

> v{ver} · Windows 10/11 64 位 · 解压 → 登录一次 → 看图

## 一、三步开始

1. **解压**到纯英文路径（如 `D:\\wallhaven`），别放桌面 / `Program Files`。
2. 双击 **`run-login.cmd`** 登录一次（第二节）。
3. 双击 **`run-wallhaven.cmd`** 下载一批图（第一次要等几分钟），再双击 **`run-serve.cmd`** 看图。

## 二、登录并获取 Token（最重要）

wallhaven 的成人内容只给登录用户。登录一次，凭证存本机，之后不用再登。

1. 双击 **`run-login.cmd`**，会弹出 Chrome 和小黑窗口。
2. 在 Chrome 里登录（没账号点 Register）；出现「验证你是人类」就点一下勾选框。
3. 登录成功后什么都不用做：脚本自动取 token 存进 `wallhaven\\apikey.txt`，然后关浏览器。
4. 黑窗口出现下面三行 = 成功：

   ```
   API Key: xxxxxxxx...xxxx
   已保存: ...\\apikey.txt
   在线校验通过：purity=sfw,sketchy,nsfw
   ```

> token 在 `wallhaven\\apikey.txt`，登录态在 `wallhaven\\auth.json`。
> 这两个文件等于你的账号，别外传；程序每次运行自动读，不用手填。

| 遇到的情况 | 怎么办 |
|---|---|
| 一直显示「Cloudflare 校验中」 | 在 Chrome 里点一下人机验证勾选框 |
| 提示「现在没有登录」后停住 | 在 Chrome 里手动登录，脚本会自动继续；或登录完再跑一次 `run-login.cmd` |
| 提示「在线校验没过 / 401」 | Settings → Account 点 Regenerate，再跑一次 `run-login.cmd` |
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
- 轮放：顶栏 **「▶ 轮放收藏夹」** 交给 Windows 幻灯片放映，关掉程序也继续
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

OUT_MD = WS / "使用说明.md"
OUT_MD.write_text(MD.replace("{ver}", VER), encoding="utf-8")
print("md:", OUT_MD, len(MD), "chars")
