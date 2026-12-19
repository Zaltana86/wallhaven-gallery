# 推广材料（维护者用）

这个文件不是给用户看的，是给维护者自己用的：录演示、改仓库设置、发帖时的现成文案。
所有链接都指向 `https://github.com/Zaltana86/wallhaven-gallery`。

---

## 1. 先改仓库设置（30 分钟，这是最便宜的曝光）

GitHub 的搜索、Explore、相关推荐全靠这几项。现在仓库的 **Topics 是空的**，
等于在 GitHub 内部完全搜不到。

### 先说 About 齿轮在哪

**不在 Settings 里。** Settings → General 那一页只有仓库名、默认分支、Features 这些，
找不到 Description / Topics。

About 在**仓库首页**：

1. 打开 <https://github.com/Zaltana86/wallhaven-gallery>（默认的 Code 标签页）
2. 看**右侧边栏**，About 标题右边有个**齿轮图标**
3. 点它，弹出 "Edit repository details"
4. 里面有 Description / Website / Topics 三个输入框

看不到齿轮的两种情况：没登录 GitHub；或者浏览器窗口太窄，右侧栏被折到页面最底部了
（把窗口拉宽，或者滚到最下面）。

### Description

现在这句有拼写错误（`wallheavn` 少了个字母），而且只提了「爬虫」，没提真正的卖点
（自动归档 + 本地图库）。换成：

```
wallhaven 壁纸批量下载 + 本地图库：按分级/比例/分辨率自动归档，自带筛选菜单、全屏灯箱、
收藏夹和 Windows 幻灯片轮放。解压即用，不用装 Python。
```

**保留 `wallhaven` 这个英文词**——GitHub 搜索按 description 匹配，中文描述里夹着这个
关键词照样能被 `wallhaven` 搜到。

想兼顾国际用户的话，可以在末尾补一句英文（GitHub 不限制长度，但仓库名下面只显示
一行多一点）：

```
wallhaven 壁纸批量下载 + 本地图库：按分级/比例/分辨率自动归档，自带筛选菜单、全屏灯箱、
收藏夹和 Windows 幻灯片轮放。解压即用，不用装 Python。 Bilingual UI; manual in EN + 中文.
```

### Topics（同一处，空格分隔）

**GitHub 的 topics 只认小写字母、数字、连字符，不认中文**，所以这里全是英文——
不影响，中文用户搜 GitHub 也用这些词。最多 20 个，填 12 个左右最合适，太多反而像 spam。

```
wallhaven wallpaper wallpaper-downloader wallpaper-manager image-gallery
desktop-wallpaper slideshow anime-wallpaper python windows portable lightbox
```

每个词负责一种搜索意图：

| 词 | 谁会搜 |
|---|---|
| `wallhaven` | 已经知道这个站、想找工具的人（**最重要**） |
| `wallpaper` / `desktop-wallpaper` | 泛需求，量大但竞争也大，靠其它词抬高相关性 |
| `wallpaper-downloader` | 精准：想批量下的人 |
| `wallpaper-manager` | 精准：已经被乱文件夹折磨过的人 |
| `image-gallery` / `lightbox` | 想找"看图界面"的人 |
| `slideshow` | 想自动换壁纸的人 |
| `anime-wallpaper` | 二次元受众，和默认 query `anime girl` 对得上 |
| `python` | 技术栈，Python 用户逛 topic 时会看到 |
| `windows` | 平台限定，过滤掉 macOS / Linux 用户（装不了，看到也没用） |
| `portable` | 免安装，这个项目真正的差异点之一 |

**不要加 `self-hosted`。** 那个词在 GitHub 上基本等同于"能部署到服务器 / NAS"，
这个项目只跑本机、只监听 127.0.0.1，挂上去属于蹭标签，而且会招来
"docker 镜像呢" 之类的无效提问。

加的时候注意：Topics 是一个一个输入的，输完敲**回车**才加进去，填满之后点
右上角的 **Save changes**。

### Homepage

```
https://github.com/Zaltana86/wallhaven-gallery/releases/latest
```

### Social preview（在 Settings 里，不在 About 里）

docs/social-preview.png（1280×640，已更新为 0.6.0 深色玻璃界面 + 悬停放大）已经画好了，直接上传：

**Settings → General → 往下滚到 Social preview → Edit → 上传这个文件**

贴到 Reddit / Twitter / Discord / QQ 群的链接会用它做预览卡片，
比 GitHub 自动生成的那张灰底仓库名好看得多。

### Release Notes

每个版本的正文存在 `docs/release-notes/<tag>.md`，GitHub Actions 发 Release 时会自动读取。模板：

Release 只有一个 body，所以中英放同一份：英文在上（国际用户默认看到），
中文用 `<details>` 折起来（想看的点开，不想看的也不碍事）。GitHub 的 Release
正文支持 HTML，折叠块是有效的。

````markdown
### Download
- **`wallhaven-gallery-<ver>-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-gallery-<ver>.zip` — slim build, requires Python 3.10+

### What it does
Bulk-download from wallhaven with your own query, then auto-organise into
`<query>/<purity>/ratio_x/resolution/`. A local gallery lets you filter, view
full screen, favorite, delete, and hand favorites to the Windows slideshow.

### Notes
- Console output is in Chinese; the manual ships in English and Chinese.
- NSFW requires a one-time sign-in via `run-login.cmd`.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-<ver>-portable.zip`** — Windows x64，解压双击即用，不用装 Python（16 MB）
- `wallhaven-gallery-<ver>.zip` — 轻量版，需要 Python 3.10+

### 它做什么
用你自己的关键词从 wallhaven 批量下载，下完自动按
`<关键词>/<分级>/ratio_x/<分辨率>/` 归档。自带本地图库：按分类/分级/比例/分辨率
筛选、全屏灯箱、收藏、删图，还能把收藏一键交给 Windows 幻灯片轮放。

### 说明
- 控制台输出是中文，说明书有中英两份（`Manual-ZH.pdf` / `Manual-EN.pdf`）。
- 成人内容需要在 `run-login.cmd` 里登录一次。
- 首次运行默认用 `toplist` 排序，保证能下到东西；想要新图就把 `config.json`
  里的 `sorting` 改成 `"random"`。

</details>
````

---

## 2. 录演示 GIF（1 小时，做之前别去任何社区发帖）

壁纸工具没有 GIF 基本不会被 star。仓库里的 `docs/demo.gif` 已更新为 **0.7.0 版**：
**1152×648、约 9.9 MB、21.9 秒、199 帧**，由隔离的 SFW 示例图库录制（默认库 18 张 + 本地库 35 张），
路径统一用 `D:\WallhavenDemo\...` 脱敏占位，不包含任何真实用户目录。
新 GIF 覆盖：默认图库悬停、本地图库面板、文件夹选择按钮自动填路径、并行扫描缩略图进度、
本地库瀑布流悬停与滚动、灯箱底部文件名、收藏/加入轮放库、下一张、收藏夹、轮放库和已登记图库列表。
相比 0.6.0 的 780×449 / 6 fps，新版本线性分辨率约 1.48 倍、文字更清晰；鼠标指针与点击目标使用同一套
CDP CSS 坐标（光标箭头尖端、点击波纹中心和 `Input.dispatchMouseEvent` 坐标完全一致），修复了旧 GIF
“鼠标位置和点击位置不在同一处”的问题。重录时覆盖同名文件即可，README 已经引用了它。
如果后续继续加功能，优先保持宽度 ≥1024、帧率 ≥10 fps、文件 <10 MB，并确保只用 SFW 图片、不露出本机路径或账号信息。

工具二选一：

**A. 本仓库自带（推荐，零依赖）**

```powershell
python tools\record_gif.py                  # 全屏，8 fps，倒计时 3 秒
python tools\record_gif.py --crop 200,120,1520,1070   # 只录一块区域，体积更小
```

倒计时结束后开始录，**按 Ctrl+C 停止**，脚本自动缩放 → 统一调色板 → 写出
`docs/demo.gif` 并打印体积。不需要 FFmpeg、不需要装任何东西。

**B. ScreenToGif**（要装，但能逐帧剪、能直接在编辑器里删帧）

官网 <https://www.screentogif.com/>。**别从国内下载站下**——那些页面挂的
经常是同名/近名的捆绑软件（比如 `N-Studio`，那是另一个项目，还依赖 FFmpeg，
没装 FFmpeg 打开就是全黑的窗口）。

### 分镜（15 秒足够，别更长）

| 秒 | 画面 | 要点 |
|---|---|---|
| 0–2.5 秒 | 默认图库网格悬停 → 点「本地图库」 | 瀑布流悬停放大、收藏/轮放/删除按钮淡入；标题显示「默认图库」 |
| 2.5–5 秒 | 点路径右侧文件夹图标 → 自动填路径 → 点「添加并打开」 | 原生选择框在录屏外用桩返回 `D:\WallhavenDemo\壁纸示例`，展示路径自动填入；随后状态变为「正在生成缩略图… x / 35」 |
| 5–10.7 秒 | 扫描进度 → 进入本地库「壁纸示例」→ 悬停卡片 → 上下滚动瀑布流 | 进度从 0/35 走到 23/35；卡片独立定位、不同高度紧贴，滚动后回到顶部 |
| 10.7–14.8 秒 | 点图进灯箱 → 收藏 → 加入轮放库 → 下一张 → 关闭 | 底部显示 `序号 / 总数 · 原始文件名 · 分辨率/大小/比例档`；按钮状态与文件名随翻页更新 |
| 14.8–21.9 秒 | 打开收藏夹、轮放库、本地图库面板并停留 | 公共收藏/轮放各 1 张；本地图库面板列出「默认图库」和「壁纸示例」及脱敏路径 |

当前仓库里的 `docs/demo.gif` 就是按上表录好的 0.7.0 版本。旧版 0.6.0 GIF（780×449、约 2.4 MB、6 fps）
已被替换；若需要对比可从 git 历史找回。

**别做的事**：不要把 300 张图的下载过程录进来（观众会走）；不要在 GIF 里放你的真实
文件路径和用户名。

---

## 3. 发帖文案

### 3.1 r/DataHoarder（英文，最可能火的）

这个 sub 的人在乎的是**整理**，不是下载。所以正文从"文件夹失控"讲起。

**标题**

```
I got tired of 4000 wallpapers in one flat folder, so the downloader now sorts them
by purity → aspect ratio → resolution, and ships a local gallery to browse them
```

**正文**

```markdown
I've been hoarding wallhaven images for years and the end state was always the same:
one folder, thousands of files, impossible to find anything or pick a wallpaper.

So I rebuilt the downloader around folder structure instead of around a database:

    anime_girl/全年龄/ratio_16_9/4K/wh_xxxx_3840x2160.jpg
    anime_girl/擦边/ratio_0_70/1440p/wh_yyyy_2569x1500.jpg

Three levels, all real directories:
- **purity** — SFW / sketchy / NSFW, straight from the API
- **aspect ratio** — the wallhaven presets (16x9, 21x9, 9x16 …) plus buckets for the
  ratios wallhaven doesn't recognise. A lot of doujin canvases are 0.70 (A4) or 1.40,
  so those get their own `ratio_0_70` / `ratio_1_40` folder, rounded to 0.05. You can
  browse them in Explorer without opening the app at all.
- **resolution** — sub_1080p / 1080p / 1440p / 4K / 4K_plus

Then there's a small local gallery (binds 127.0.0.1 only) that reads those folders and
gives you a facet menu (category → purity → ratio → resolution), full-screen lightbox,
favorites, and hands your favorites to the Windows built-in slideshow as a wallpaper
rotation.

Windows x64, and the portable zip bundles a trimmed CPython — 16 MB, unzip, double-click,
no Python install. The slim zip is 0.7 MB if you already have Python.

Repo: https://github.com/Zaltana86/wallhaven-gallery
Releases: https://github.com/Zaltana86/wallhaven-gallery/releases/latest

Happy to answer questions about the bucketing logic — the 0.05 rounding and the
16x10→16x9 merge were the two decisions I went back and forth on the most.
```

> 最后那句"愿意聊分桶逻辑"是故意的：DataHoarder 的人喜欢讨论具体取舍，一句这样的
> 提问能把评论区带起来。

### 3.2 Show HN（英文）

**标题**

```
Show HN: Wallhaven downloader with a local gallery (Windows, no Python needed)
```

**正文**（HN 讨厌营销腔，讲实现和坑）

```markdown
This started as a scraper and turned into "why is my wallpaper folder unusable".

The downloader part is unremarkable: wallhaven has a clean JSON API, you paginate until
you have enough, you skip what you already have. The part I actually spent time on:

1. **Folder layout as the index.** `query/purity/ratio_x/resolution/file.jpg`. No sqlite,
   no sidecar JSON. Ratio buckets use wallhaven's presets where they exist and round the
   rest to 0.05 (`ratio_0_70` for A4-ish canvases), because otherwise `ratio_other` swallows
   half the library.

2. **The gallery is a static HTML page.** `build_index.py` walks the tree and inlines the
   whole menu structure as JSON into the page (`window.__TREE__`); filtering is `display:none`
   on `<figure>` elements, no server round-trips. A local server only handles the three
   things a static page can't: set wallpaper, reveal in Explorer, delete + rebuild index.

3. **Shipping it to people who don't have Python.** Instead of PyInstaller I bundle
   python-build-standalone and pre-install the four deps into it — no `pyvenv.cfg`, so the
   directory can be renamed or moved anywhere. 59 MB trimmed to 42, zips to 16. The `.cmd`
   launchers are plain text, so a user can read exactly what runs.

Two bugs worth mentioning because they cost me the most time:

- Putting a bare `)` inside a `if not exist (...)` block in a `.cmd` file. cmd ends the block
  at the first `)`, so all three launchers died with `. was unexpected at this time.` There's
  now a lint step in the build script that refuses to package a `.cmd` with unescaped
  parentheses inside a block.
- `os.path.relpath` raises `ValueError` across Windows drive letters, which killed the index
  builder whenever someone pointed `-o` at another drive.

Console output is in Chinese (the primary audience); the manual ships in both languages and
the gallery UI switches at runtime.

https://github.com/Zaltana86/wallhaven-gallery
```

### 3.3 V2EX `分享创造`（中文）

**标题**

```
[分享创造] wallhaven 壁纸工具：批量下载 + 按比例分辨率自动归档 + 本地图库（免安装 16MB）
```

**正文**（控制在 300 字内，V2EX 的人没耐心）

```markdown
之前一直用各种脚本爬 wallhaven，最后都变成一个塞满几千张图的文件夹，找图全靠翻。

所以这次做的时候先定死了目录结构：

    anime_girl/全年龄/ratio_16_9/4K/wh_xxxx_3840x2160.jpg

分级 → 比例 → 分辨率，三层都是真目录，资源管理器 / Everything / 任何看图软件直接能用。
wallhaven 不认的比例（比如 A4 那种 0.70、7:5 的 1.40）会按 0.05 粒度单独开一个
`ratio_0_70` 目录，而不是全塞进 ratio_other。

下完自带一个本地图库（只监听 127.0.0.1）：按分类/分级/比例/分辨率筛选、全屏灯箱、
收藏夹、一键交给 Windows 幻灯片轮放、页面上直接删图。

Windows x64，免安装包 16MB（里面带精简 Python），解压双击就行；有 Python 环境的话
用 0.7MB 的轻量版。

- 仓库：https://github.com/Zaltana86/wallhaven-gallery
- 下载：https://github.com/Zaltana86/wallhaven-gallery/releases/latest

成人内容需要在脚本里登录一次拿 token，说明书里写了步骤。
```

> ⚠️ 上面第二个链接有个笔误（`wallhaven` 少个 e），发之前记得核对成
> `wallhaven-gallery`。

### 3.4 小众软件（appinn）投稿

邮件标题：

```
投稿：wallhaven 壁纸批量下载 + 本地图库（Windows 免安装 16MB）
```

正文用 3.3 那份，加两段：

- 说明它是**开源**的（MIT 级别许可，随便用）
- 附 3 张截图：目录树、图库筛选菜单、灯箱

小众软件喜欢"解决具体痛点 + 有截图"的东西，这篇的结构正合适。

### 3.5 B站（视频）

**标题**

```
3 分钟自动攒 300 张 4K 壁纸：wallhaven 批量下载 + 本地图库
```

内容就是 GIF 的加长版，加旁白讲"为什么按比例分目录"。简介里放仓库地址。

---

## 4. 发布顺序（重要）

```
① 改 topics / description / homepage / release notes     ← 30 分钟，先做
② 录 GIF，覆盖 docs/demo.gif                             ← 1 小时
③ 发 V2EX + 小众软件投稿                                 ← 中文，反馈快，压力小
④ 一周后，有几十个 star 打底，再发 Reddit / Show HN
```

**为什么不先发 Reddit**：0 star、README 没图的仓库发出去，第一条评论通常是
"show me the code"，然后帖子沉了。等门面做扎实，同样的内容效果差好几倍。

### 每个社区的红线

| 社区 | 注意 |
|---|---|
| r/wallpapers、r/wallhaven | 多数要求 **9:1**（9 条正常互动 : 1 条自荐），新号直推会被删 |
| r/DataHoarder | 可以推，但正文必须讲**整理思路**，不能只贴链接 |
| Show HN | 标题别带 "revolutionary" 之类；正文多讲实现和坑，少讲功能 |
| V2EX | 标题必须带 `[分享创造]`；正文超 300 字没人看 |
| 小众软件 | 走邮件投稿，附截图，别在评论区硬推 |

### 别做的事

- 别去 r/wallpapers 硬推工具帖（那个 sub 主要发图，工具帖会被删）
- 别在 Release 里写长篇营销（Release 是给已经决定用的人看的）
- 别同时发三个社区（同一个账号一天内多处自荐会被判定为 spam）

---

## 5. 发出去之后

- 有人提 issue 就**当天回**，前 10 个 issue 的回复速度决定别人敢不敢提第 11 个
- 每次发版都更新 release notes（搜索引擎和 RSS 会抓）
- 收到第一条"能不能支持 macOS / Linux"时，别急着答应 —— 只有 Windows 的实现
  （`winreg` 换壁纸、`SendMessage` 关窗口）移植成本比看起来高
