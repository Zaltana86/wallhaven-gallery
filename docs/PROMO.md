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
本地库瀑布流悬停与滚动、灯箱底部原始文件名、收藏/加入轮放库、下一张、收藏夹、轮放库和已登记图库列表。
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
| 10.7–14.8 秒 | 点图进灯箱 → 收藏 → 加入轮放库 → 下一张 → 关闭 | 底部显示 `序号 / 总数 · 原始文件名 · 分辨率/大小/比例档`；按钮状态与本地库文件名随翻页更新 |
| 14.8–21.9 秒 | 打开收藏夹、轮放库、本地图库面板并停留 | 公共收藏/轮放各 1 张；本地图库面板列出「默认图库」和「壁纸示例」及脱敏路径 |

当前仓库里的 `docs/demo.gif` 就是按上表录好的 0.7.0 版本。旧版 0.6.0 GIF（780×449、约 2.4 MB、6 fps）
已被替换；若需要对比可从 git 历史找回。

**别做的事**：不要把 300 张图的下载过程录进来（观众会走）；不要在 GIF 里放你的真实
文件路径和用户名。

---

## 3. 发帖文案（0.7.0，可直接复制）

所有文案里的版本、大小与功能都按当前 0.7.0 写过；发新版本时记得同步更新版本号和「这版更新」。

### 3.1 r/DataHoarder（英文，最可能火的）

这个 sub 的人在乎的是**整理**，不是下载。从“文件夹失控”讲起，不要一上来贴功能表。

**标题**

```
I got tired of thousands of wallpapers in one flat folder, so the downloader now sorts them by purity, real aspect ratio and resolution — and ships a local gallery to browse them
```

**正文**

```markdown
I've been hoarding wallhaven images for years and the end state was always the same:
one folder, thousands of files, impossible to find anything or pick a wallpaper.

So I rebuilt the downloader around folder structure instead of around a database:

    anime_girl/全年龄/ratio_16_9/4K/wh_xxxx_3840x2160.jpg
    anime_girl/全年龄/ratio_0_70/1440p/wh_yyyy_2569x1500.jpg

Three levels, all real directories:
- **purity** — SFW / sketchy / NSFW, straight from the API
- **aspect ratio** — wallhaven presets (16x9, 21x9, 9x16 …) plus buckets for ratios
  wallhaven doesn't recognise, rounded to 0.05 (`ratio_0_70` for A4-ish canvases,
  `ratio_1_40`, etc.) instead of dumping everything into `ratio_other`
- **resolution** — sub_1080p / 1080p / 1440p / 4K / 4K_plus

Then there's a local gallery that reads those folders (and any other image folders you add):

- **Local libraries**: point it at an existing wallpaper folder — even 1,800 files / 59 GB — and
  it generates its own thumbnails and index. Favorites and the Windows slideshow library are
  shared across all libraries. Files stay exactly where they are.
- **Built for big folders**: thumbnails are generated in parallel (up to 12 threads, with a
  memory cap so a few 16K PNGs don't eat all RAM) and the status bar shows live progress.
  After the first scan, cached rescans take seconds.
- Facet filters (category → purity → ratio → resolution), full-screen lightbox, hover zoom,
  original filename in the lightbox dock for local libraries (generated Wallhaven filenames are hidden), and **Delete sends the image to the Windows Recycle Bin** so
  it can be restored if you misclick.
- **Slideshow library** is separate from favorites and feeds Windows' native desktop slideshow.
  It keeps rotating after you close the app.

Everything is local: the viewer binds `127.0.0.1`, uses a per-launch API token, and has no
telemetry. Windows x64 portable zip bundles a trimmed CPython (~16 MB); unzip, double-click, no
Python install. Slim zip is ~0.8 MB for people who already have Python 3.10+.

New in 0.7.0: local libraries, folder picker, parallel thumbnail scans with progress, recycle-bin
delete, smoother masonry (zero long tasks on a 1,951-image test page), and MIT license.

Repo: https://github.com/Zaltana86/wallhaven-gallery
Releases: https://github.com/Zaltana86/wallhaven-gallery/releases/latest

Happy to answer questions about the bucketing logic or the thumbnail memory cap — those were the
two decisions I went back and forth on the most.
```

> 最后一句故意留了讨论入口：DataHoarder 的人喜欢聊具体取舍，能带起评论区。不要只贴链接。

### 3.2 Show HN（英文）

**标题**

```
Show HN: Wallhaven downloader with local libraries and a fast local gallery (Windows, MIT)
```

**正文**（HN 讨厌营销腔，讲实现、取舍和踩过的坑）

```markdown
This started as a scraper and turned into "why is my wallpaper folder unusable".

The download side is not very exciting: wallhaven has a clean JSON API, you paginate, skip what
you already have, and save into a real folder tree: query / purity / ratio_x / resolution.
Ratios wallhaven doesn't recognise get rounded to 0.05 buckets (`ratio_0_70` etc.) so
`ratio_other` doesn't swallow half the library. No SQLite, no sidecar JSON; Explorer and any
image viewer can browse the result.

The part I actually spent time on is the gallery:

- It is still a static HTML page generated from the folder tree. The menu structure is inlined as
  JSON; the grid is a JavaScript masonry layout where each card is absolutely positioned in the
  shortest column. Cards are revealed in small batches after the first paint, and the
  favorite/library/delete controls are created only near the viewport or under the pointer.
  On a 1,951-card test page this removed the startup stutter completely (from three long tasks
  totaling ~300 ms to zero; Firefox/Chrome's CSS multi-column balancing was the old bottleneck).
- A tiny localhost-only Python server handles what a static page cannot: setting the Windows
  wallpaper, opening Explorer, moving a file to the Recycle Bin, and managing state/libraries.
  It uses a per-launch token and never talks to a remote server.
- I added local libraries: any existing folder of images can be registered without moving it.
  Thumbnails go into each folder's `_thumbs`. A worker pool generates them in parallel (up to 12
  threads) under a memory budget based on available RAM, because a folder of 16K lossless PNGs
  can otherwise take half an hour single-threaded or exhaust RAM if you just spawn N workers.
  Status polling shows "Generating thumbnails… x / y" while it runs; cache writes are atomic.
- Packaging: instead of PyInstaller I bundle python-build-standalone and trim it to ~40 MB.
  The portable zip is ~16 MB; no Python needed. The launcher runs through pythonw.exe so there
  is no console window.

Two Windows-specific things that cost the most time:

1. Pillow's `Image.draft` helps JPEGs, but huge PNGs still decode at full resolution. Threads
   alone weren't enough with 32 GB RAM and 4 GB free, so the memory gate ended up being more
   important than simply adding workers.
2. The folder picker uses the native `IFileOpenDialog` through ctypes/COM (`FOS_PICKFOLDERS`),
   not tkinter — the bundled runtime deliberately removes Tcl/Tk, and adding it back just for a
   dialog felt wrong.

MIT licensed, Windows x64. The README has a 1152×648 demo GIF and both English and Chinese
manuals. Feedback on the downloader/gallery split or the folder layout is welcome.

https://github.com/Zaltana86/wallhaven-gallery
```

### 3.3 V2EX `分享创造`（中文，约 400 字）

**标题**

```
[分享创造] wallhaven 壁纸工具 0.7.0：批量下载 + 自动归档 + 本地图库（Windows 免安装，MIT 开源）
```

**正文**

```markdown
之前用各种脚本爬 wallhaven，最后都变成一个塞满几千张图的文件夹，找图全靠翻。

所以这次先把目录结构定死：

    anime_girl/全年龄/ratio_16_9/4K/wh_xxxx_3840x2160.jpg

分级 → 真实比例 → 分辨率，三层都是真目录，资源管理器 / Everything / 任何看图软件直接能用；A4 那种
0.70、1.40 的比例也会单独开 ratio_0_70 目录，而不是全塞进 ratio_other。

下载完自带本地图库（只监听 127.0.0.1，无遥测）：
- 瀑布流 + 悬停放大 + 分类/分级/比例/分辨率多选筛选 + 全屏灯箱（本地库显示原始文件名；Wallhaven 下载文件名隐藏）
- 收藏夹与轮放库分开，轮放库交给 Windows 自带桌面幻灯片，关掉窗口仍继续换
- 删除改为移入 Windows 回收站，可还原
- **0.7.0 新增本地图库**：可以添加任意已有图片文件夹，路径输入框旁的文件夹图标可以弹系统选择框；
  原图不搬家。大文件夹首次扫描用多线程并行生成缩略图（内存限流），状态栏有进度，缓存后会直接复用
- 收藏夹/轮放库/轮放间隔在默认库和所有本地库之间共用

Windows x64：免安装包约 16MB（内置精简 Python），解压双击 run-serve.exe；已有 Python 可用约 0.8MB 的轻量版。
MIT 开源，源码和下载都在这里：
https://github.com/Zaltana86/wallhaven-gallery
https://github.com/Zaltana86/wallhaven-gallery/releases/latest

欢迎提 issue 或说说你希望增加什么整理/筛选方式。
```

> 检查两个链接的拼写：仓库是 `wallhaven-gallery`，不要写成 `wallhaven` 少一个 e。

### 3.4 小众软件（appinn）发现频道

按官网「联系我们」当前说明，自己开发的软件走**发现频道自助提交**：
<https://meta.appinn.net/c/faxian/10>（`contact@appinn.com` 是网站问题/建议邮箱，不是主要投稿入口）。

**标题**

```
[开源自荐] wallhaven 壁纸批量下载 + 自动归档 + 本地图库（Windows 免安装，MIT 开源）
```

正文直接用 3.3，再补两段：

- 明确说明项目是 **MIT 开源**，源码在 GitHub，可自由使用/修改（保留版权声明），第三方组件许可见仓库 `THIRD_PARTY_NOTICES.md`。
- 写清平台（Windows x64）、收费方式（完全免费开源）、数据是否上传（无遥测，只监听 127.0.0.1），以及当前限制（Windows only、当前不支持 macOS/Linux）。
- 附 3 张截图（或 GIF）：① 资源管理器里的自动归档目录树；② 本地图库面板 + 扫描进度/瀑布流界面；③ 本地库灯箱底部显示原始文件名和收藏/轮放按钮。
- 演示素材在仓库 `docs/demo.gif`（1152×648，全年龄示例图，不含个人路径）。

小众软件喜欢“解决具体痛点 + 有截图”的东西，这篇的结构正合适；发帖前先看发现频道的提交规则，别重复刷帖。

### 3.5 B站（视频）

**标题**

```
3 分钟搭一个 4K 壁纸库：wallhaven 批量下载 + 自动归档 + 本地图库（Windows 免费开源）
```

视频内容直接用 `docs/demo.gif` 的流程扩展成 2–3 分钟：

- 0:00–0:15 痛点：几千张壁纸在一个文件夹，找图靠翻
- 0:15–0:45 自动归档目录树 + 配置文件改 query/proxy 后批量下载
- 0:45–1:15 本地图库：添加文件夹、系统文件夹选择、并行生成缩略图进度
- 1:15–1:55 瀑布流/悬停/筛选/本地库灯箱原始文件名；删除进回收站
- 1:55–2:25 收藏夹 + Windows 原生轮放；本地库与默认库共用列表
- 2:25–2:45 免安装 16MB、MIT 开源、GitHub 地址

简介放仓库和 Release 链接，示例画面只用全年龄图片，不展示本机路径、账号或 API Key。

### 3.6 通用短文案（QQ/微信群、动态、豆瓣/知乎想法）

```
自荐一个 Windows 壁纸工具 wallhaven-gallery 0.7.0（MIT 开源）：
- 按分级/比例/分辨率自动归档，目录在资源管理器里直接能看
- 自带本地图库：瀑布流、多级筛选、全屏灯箱、收藏夹、Windows 原生轮放、删图进回收站
- 可以添加任意本地壁纸文件夹；大文件夹多线程生成缩略图，状态栏看进度
- 免安装包 16MB 解压即用，不需要 Python；无遥测，只监听 127.0.0.1
仓库：https://github.com/Zaltana86/wallhaven-gallery
下载：https://github.com/Zaltana86/wallhaven-gallery/releases/latest
```

---

## 4. 发布顺序（重要）

```
① 改 topics / description / homepage / release notes   ✅ 已完成（12 个 topics + 中英描述 + Homepage）
② 更新 README 演示 GIF（1152×648）+ SOCIAL PREVIEW        ✅ 已完成（GIF 已提交，Social preview 已由维护者上传）
③ 许可证整理为 MIT                                         ✅ 已完成（LICENSE.txt + THIRD_PARTY_NOTICES.md + 打包脚本同步）
④ 发 V2EX「分享创造」+ 小众软件发现频道自助提交            ← 现在做：中文，反馈快，压力小
⑤ 隔一两天再发 Reddit r/DataHoarder（英文）                ← 发之前确认有演示 GIF 和可下载 Release
⑥ 下一步发 Show HN（英文）                                 ← 美东工作日早上，正文用 3.2，少讲功能多讲实现
⑦ 有反馈后更新 README 常见问题/Release，再考虑 B站视频      ← 录屏保持 SFW，不放个人路径
```

**为什么按这个顺序**：先在中文社区拿真实反馈和几十个 star 打底，再发 Reddit / HN；0 star、README 没图的仓库发到 HN 很容易第一条评论就沉。一个账号一天内不要同时发三四个社区，会被判定为 spam。

### 每个社区的红线

| 社区 | 注意 |
|---|---|
| r/wallpapers、r/wallhaven | 多数要求 **9:1**（9 条正常互动 : 1 条自荐），新号直推会被删 |
| r/DataHoarder | 可以推，但正文必须讲**整理思路**，不能只贴链接；先用 3.1 |
| Show HN | 标题别带 "revolutionary" 之类；正文多讲实现和坑，少讲功能 |
| V2EX | 标题必须带 `[分享创造]`；正文超 400 字没人看 |
| 小众软件 | 官网当前要求去发现频道 `meta.appinn.net/c/faxian/10` 自助提交；标题带「开源自荐」，附截图，别群发邮件 |
| B站 | 封面和演示只用全年龄图片，不放本机路径/账号；简介放 GitHub 链接 |

### 别做的事

- 别去 r/wallpapers / r/wallhaven 硬推工具帖（那里主要发图，工具帖会被删）。
- 别买 star、互 star 或刷下载量：转化不会跟着涨，还可能被平台判定滥用。
- 别在 Release 正文写长篇营销（Release 给已经决定用的人看）。
- 别宣传成人内容：工具默认配置和演示保持全年龄；NSFW 需要用户自己的 wallhaven 账号，不随包分发任何图片或凭据。
- 别把带壁纸图片、API Key、auth.json、app_state.json 的测试目录打进发布包；打包前检查 zip 清单。

---

## 5. 发出去之后

- **当天回帖**：V2EX/Reddit/HN 的每条评论尽量当天回，前 10 个 issue 的回复速度决定别人敢不敢提第 11 个。
- **看 GitHub Insights → Traffic**：记录每个渠道带来的 Views / Clones / Referrers / 下载量；两周后只保留有转化的渠道继续发。
- **每次发版更新 release notes 和 GIF**（搜索引擎和 RSS 会抓）。
- **收到功能请求先记 issue**：尤其“支持 macOS/Linux”——当前实现依赖 Windows 注册表/资源管理器/回收站，移植成本高，先确认需求规模再承诺。
- **收费服务思路**：开源仓库是免费的信任入口；如果以后在闲鱼接单，卖“远程安装/整理现有壁纸库/定制规则”的服务，而不是卖这份可自由下载的源码或安装包。
