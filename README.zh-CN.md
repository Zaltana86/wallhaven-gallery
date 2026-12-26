# wallhaven-gallery

![GitHub stars](https://img.shields.io/github/stars/Zaltana86/wallhaven-gallery?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20x64-6c757d?style=flat-square)
![Deps](https://img.shields.io/badge/runtime%20deps-4-2ea44f?style=flat-square)

[English](README.md) · 中文

**[下载最新版 →](https://github.com/Zaltana86/wallhaven-gallery/releases/latest)**
Windows x64 首次使用请选 **`-portable.zip`**，完整解压后双击 `run-serve.exe`，无需安装 Python。

**已有图库？** [从旧版升级](#更新图库) · [0.9.1 更新说明](docs/release-notes/wallhaven-gallery-0.9.1.md)。本次沿用 0.9.0 发布页，Windows 包为 0.9.1，GitHub 自动生成的源码仍是 0.9.0。

![图库演示](docs/demo.gif)

*0.7.0 演示（1152×648，仅含全年龄示例图库）：文件夹选择与本地图库扫描进度、瀑布流悬停和滚动、
本地库灯箱原始文件名、公共收藏夹与轮放库。不包含个人文件和本机路径。*

**wallhaven-gallery** 是一个面向 [wallhaven.cc](https://wallhaven.cc) 的 Windows 本地壁纸工具：
按自己的关键词批量下载壁纸，每张图按**（可选分级）→ 真实比例 → 分辨率**自动归档到真实目录里，
再用内置图库来浏览。图库支持大量图片、悬停放大、多级筛选、全屏灯箱、收藏夹和独立的 Windows
幻灯片轮放库。免安装版内置精简过的 Python 运行时，解压双击就能用。

## 功能一览

- **下载与自动归档**：支持官方 API 和已登录的网页通道、代理自动探测、限速、重试、跨关键词去重；
  图片落在真实目录里，不用数据库也能被资源管理器或任何看图软件直接打开。
- **深色玻璃质感图库**：最多支持 1024px 宽窗口；中 / 英双语界面；分类 → 分级 → 比例 → 分辨率
  多选筛选树；自适应瀑布流；近两千张图也能流畅浏览。
- **悬停放大与快捷操作**：鼠标移到卡片上，缩略图在原框内放大到 109%，出现柔和光晕和遮罩，并滑入
  收藏、轮放入库、删除按钮；滚动时会自动暂停悬停动效，停稳后恢复。
- **全屏灯箱**：在当前筛选结果 / 收藏夹 / 轮放库内左右翻页；双击 1:1 放大、拖动平移；底部悬浮
  控制条提供设为壁纸、收藏、加入轮放库、打开位置、删除（移入 Windows 回收站）。
- **收藏夹和独立轮放库**：收藏和桌面轮放彻底分开。轮放库交给 Windows 自带的桌面幻灯片播放，
  关掉图库程序后仍会继续轮放。
- **本地图库**：点 `▦ 本地图库` 可以登记任意本地图片文件夹，直接使用同一套筛选、灯箱、收藏和轮放，
  原文件留在原地，不会移动或上传。
- **大图库也快**：瀑布流卡片独立定位、操作按钮按需创建；缺失缩略图在内存上限保护下多线程并行生成，
  状态栏实时显示进度；已有缩略图缓存会在下次扫描时直接复用。
- **本机运行**：看图服务只监听 `127.0.0.1`，每次启动生成随机 token 保护接口，没有遥测，也不经过
  任何第三方账号。
- **一键更新** — 从 0.9.1 起，免安装正式版可以在图库内下载、验证和安装后续版本。轻量版提供新版下载入口。

## 快速开始 —— 直接用免安装版

1. 到 [最新 Release](https://github.com/Zaltana86/wallhaven-gallery/releases/latest) 下载
   `wallhaven-gallery-*-portable.zip`，完整解压到自己可以写入的文件夹。只需下载一个 ZIP。
2. 双击 `run-serve.exe`。在 **设置** 里检查代理和下载目录。需要登录时，在账号页打开浏览器登录。
3. 打开 **下载中心**，输入关键词或点 **浏览标签**。检查图片分类、分级、分辨率和比例。初次可选全年龄，每组先试 5 张。
4. 点 **开始下载** 用当前条件运行一次。希望下次沿用时再点 **保存配置**。脚本与界面共用同一份配置。
5. 下载时可切回图库、暂停、继续或停止。停止会保留已完成的图片。等索引生成后，回到默认图库查看。

每次只运行一批任务。每组目标包括失败的尝试，重复和比例不符单独统计。关闭整个窗口会停止下载。
切换下载目录需保存后重启，原图不会搬迁。请使用独立图片目录。
仍可用 `run-login.cmd` 登录、`run-wallhaven.cmd` 下载，`run-serve.cmd` 会转到 `run-serve.exe`。

轻量版 `wallhaven-gallery-*.zip` 代码相同，但需要本机有 Python 3.10+：先运行一次 `setup.cmd`，
之后同样使用 `run-*.cmd` 与 `run-serve.exe`。

### 更新图库

**从 0.9.0 或更早的分发版升级，先手动操作一次。** 轻量版每次升级也按下面的步骤操作。

1. 在旧版记下下载目录，关闭所有图库窗口和下载脚本。备份原程序目录，尤其是配置、图片和 `wallhaven/app_state.json`（收藏、轮放库和本地图库列表）。
2. 从[官方发布页](https://github.com/Zaltana86/wallhaven-gallery/releases/latest)下载同类型的新包，先解压到另一个文件夹。找到新版 `run-serve.exe` 所在目录，**跳过新版 `config.json`**，将其余程序文件复制到旧版同一层，合并同名文件夹。保留原有图片、登录文件和下载记录。
3. 轻量版先运行 `setup.cmd`。双击原目录的 `run-serve.exe`，在「设置 → 关于与更新」核对版本，再检查收藏和下载目录。若图库为空，先核对「设置 → 存储设置 → 下载目录」，无需重新下载图片。

**0.9.1 起的免安装正式版**在「设置 → 关于与更新」点「检查更新」。有新版时，先保存设置，再点「立即更新」。下载可取消，验证通过后图库会自动重启。若显示「更新已就绪」，关闭其他图库窗口，等登录和扫描结束，完成或停止下载（包括已暂停任务），再点「安装并重启」。

启动检查默认开启，每 24 小时最多访问一次 GitHub，可在同一页关闭。点「跳过此版本」后仍可手动检查。断网不影响看图。源码版和不带更新公钥的构建只提供手动更新入口。

**安装中断时**保留原目录及 `.update`，重新双击 `run-serve.exe` 尝试恢复。验证失败时请稍后重试，或从官方发布页重新下载。

### 离线浏览分类标签

1. 在 **下载中心 → 浏览标签** 中选 **娱乐 → 电影** 和 **自然 → 风景**，也可以直接搜索中文、英文或关键词。内置 9 个一级分类和 47 个二级标签，浏览和搜索都可离线使用。
2. 底部显示已选项和对应的搜索词。在默认图库中，还能看到对应目录已收录的图片数量和缩略图。这里统计的是本地图片，无法预估网站上的匹配数量。
3. 点 **应用标签**，检查图片分类（通用、动漫、人物）、分级和尺寸，再点 **开始下载**。下载需要联网。上例会用 `movies` 和 `landscape` 各搜索一组，结果取决于关键词和筛选条件。

选了标签后，原来的手填关键词会保留。勾选 **同时下载关键词** 可追加独立的关键词组。点 **保存配置** 后，下载脚本也会沿用这些选择。旧配置中的精确标签仍按原 ID 查询，可点标签旁的 × 移除。

## 从源码运行

需要 Windows 10/11 x64、Python 3.10+，以及 Chrome 或 Edge（用于打印说明书、打开图库窗口）。

```powershell
# 1. 安装依赖
uv sync                              # 或： pip install -r requirements.txt

# 2. 直接打开图库，在下载中心配置并运行任务
python src\wallhaven\wall_serve.py
```

`wall_serve.py` 常用参数：

| 参数 | 作用 |
|---|---|
| `--port PORT` | 指定本地端口（`0` = 复用上次端口或随机选一个） |
| `--no-open` | 只启动 HTTP 服务，不自动开窗口；自己访问打印出来的地址 |
| `--hide-console` | 旧版 .cmd 的兼容选项：开始轮放时隐藏黑窗口。`run-serve.exe` 以 `pythonw.exe` 启动，本来就没有黑窗口，不需要它 |

## 图库使用指南

### 顶栏

顶栏提供**下载中心**、**设置**、图库名称、**本地图库**、筛选下拉框、`显示 X / Y 张`、**收藏夹**、**轮放库**、**开始 / 停止轮放**、
**中 / EN** 语言切换。滚动页面时顶栏会以玻璃条形式吸顶悬浮。

- 筛选生效时，张数胶囊会变成蓝色。
- 收藏夹和轮放库的数字实时更新。
- 中英文切换会同时更新静态文字、图片说明和悬停提示，不需要刷新页面。

### 卡片、悬停放大与筛选

- 鼠标移到卡片上，缩略图在原框内平滑放大到 **109%**，卡片边缘出现光晕、底部出现渐变遮罩，
  右上角滑入三个操作按钮。
- `♡` 收藏：已收藏时变成 `♥` 并常显。`▤` 加入轮放库：已入库时变成蓝色 `✓`，再点会先确认再移出。
  `✕` 会先确认，然后把原图移入 Windows 回收站并从图库移除；之后可以从回收站还原。
- 点击卡片打开灯箱；键盘聚焦卡片时按 `Enter` / `Space` 也能打开。`Ctrl` / `Cmd` / `Shift` 点击
  或鼠标中键会在新标签页打开原图。
- 卡片使用原生 `<button>` 而不是 `<a href>`，所以鼠标悬停时 Chrome 左下角不会再弹出又长又多余的
  链接地址预览。
- 悬停动效只作用于当前指针下的那一张卡片，滚动期间自动暂停，避免在几千张图的墙上连续触发动画。
- 筛选下拉框是**多选树**：**分类 → 分级 → 比例 → 分辨率**。点箭头展开分支，勾选行即生效；
  **全部**清空筛选。勾父节点会包含整棵子树，右侧显示数量。筛选条件会写入 URL hash，刷新后仍保留。

### 灯箱操作

| 操作 | 方式 |
|---|---|
| 打开选中卡片 | 单击，或 `Enter` / `Space` |
| 上一张 / 下一张 | `←` / `→`，或左右两侧箭头 |
| 关闭灯箱 | `Esc`，或右上角 `✕` |
| 放大到 1:1 | 双击图片 |
| 放大后平移 | 按住拖动图片 |
| 复原缩放 | 再双击一次（切换图片、关闭灯箱也会自动复原） |
| 设为桌面壁纸 | 底部控制条 **设为壁纸** |
| 收藏 / 加入轮放库 | **♡ 收藏** / **▤ 加入轮放库**（文字会按当前真实状态切换） |
| 打开所在位置 / 删除 | **打开位置** / **删除**（移入 Windows 回收站） |

灯箱翻页只在你打开它的那个列表里循环：当前筛选后的网格、收藏夹或轮放库。它会预取前后各一张原图，
关闭灯箱时释放预加载的大图。底部左侧显示序号 / 总数、分辨率、文件大小、分级、比例和分辨率档，
文字语言跟随当前界面语言。本地图库显示原始文件名；内置 Wallhaven 图片不显示下载器生成的
`wh_<id>_...` / `wallhaven_<id>_...` 文件名（Wallhaven API 没有单独的标题或简介字段，只提供作品 ID
和标签）。本地图库中仍使用下载器命名格式的文件也会隐藏文件名，你自己改过名的文件仍显示原名。

### 收藏夹 ≠ 轮放库

两者故意分开：收藏只负责“喜欢”，不会改变桌面播放内容；移出轮放库也不会取消收藏。

- **收藏夹**（`♥ 收藏夹`）：收藏喜欢的图片。点缩略图进入灯箱；右上角 `×` 取消收藏。
  收藏夹里的图**不会**直接参与 Windows 轮放。
- **轮放库**（`▤ 轮放库`）：真正交给 Windows 桌面幻灯片播放的列表。
  - `每 [N] 秒`：轮放周期，可填 1–86400 秒。运行中修改会立刻重新下发给 Windows 并从头开始播放。
  - **开始 / 停止轮放**：把列表交给 Windows 原生桌面幻灯片。关掉图库程序后仍会继续轮换；
    点 **停止轮放** 会把当前这张留作静态壁纸。
  - **导入收藏夹**：把收藏夹里的图复制进轮放库，自动跳过重复项。
  - **清空**：只清空轮放库，不动图片文件，也不动收藏。
  - 轮放运行中对列表的增删会立即保存并同步到 `_slideshow/`，但按界面提示，新增/移出的生效时机是
    **下一次开始轮放**。
- 在大图里点「设为壁纸」会用手动壁纸顶掉当前幻灯片，因此轮放会被停止；这不会删除轮放库。

### 本地图库

内置图库只扫描下载目录（`src/wallhaven/wallpaper`）。点顶栏的 **▦ 本地图库**，可以把电脑上已有的图片文件夹
也接进来。

- 粘贴文件夹路径（例如 `Pictures\Wallpapers`；相对路径从图库程序所在目录算起，也可以粘贴从资源管理器复制的路径），
  或点路径输入框右侧的文件夹图标，在 Windows 文件夹选择窗口中选中目录，路径会自动填入。可选填一个显示名称，
  点 **添加并打开**。程序会递归扫描 `.jpg/.jpeg/.png/.bmp` 图片；不会移动、复制、重命名或上传任何原文件。
- 首次扫描会生成同样的图库页面。每个**直接包含图片**的子文件夹会成为分类；直接放在所选文件夹里的图片归入
  「根目录」。隐藏点目录、`_thumbs`、`_slideshow`、`_videos` 和缓存目录会跳过。图片按实际比例和分辨率归档，
  所以任意本地文件夹也能使用多级筛选树。
- 缩略图会生成在各图片集合的 `_thumbs/` 目录里，规则和内置图库一致。缺失的缩略图由线程池并行生成
  （最多 12 个线程，并按可用内存限流，避免多张超大 PNG 同时解码把内存打满）；状态栏会实时显示
  「正在生成缩略图… 1233 / 1854」「正在生成图库索引…」这样的进度。缩略图以原子方式写入，已有缓存会
  被复用，所以再次打开和 **重新扫描** 都很快；在文件夹里增删图片后点 **重新扫描** 即可更新。无法解码的
  损坏源图会被跳过。
- **收藏夹、轮放库和轮放间隔由所有图库共用。** 在本地图库收藏或加入轮放库的图片，切回内置图库后仍然在同一个
  收藏夹/轮放库里，反之亦然。每个条目会记住自己来自哪个图库，所以缩略图、灯箱、设为壁纸、打开位置和删除都会
  定位到正确的来源。只有 URL 里的筛选状态、生成的索引和缩略图缓存按图库分开；本地图库页面和轮放硬链接目录缓存在
  `src/wallhaven/.local_libraries/<id>/`（不入库）。
- **▦ 本地图库** 面板会列出已登记的文件夹：**打开** 切换图库，**重新扫描** 重建索引，**移除** 只从列表里
  移除，不删除文件夹；同时会从公共收藏夹/轮放库清掉属于它的条目，并同步正在运行的幻灯片。文件夹丢失时会显示
  「文件夹不存在」标记，只能移除或把目录恢复后再用。
- 轮放运行状态和间隔也是全局的：任意图库页面都显示同一组开始/停止按钮，控制同一个 Windows 幻灯片；轮放列表
  可以混合来自多个图库的图片。正在作为轮放素材目录的本地图库需要先停止轮放才能移除。
- 这些操作需要本地服务（`run-serve.exe` / `wall_serve.py`）。直接以 `file://` 打开 HTML 时仍只能用内置图库，
  收藏/轮放退回浏览器 localStorage。

### 删除图片

缩略图或灯箱里的 **✕ / 删除** 会先弹出确认框。确认后通过 Windows Shell API 把原图移入**系统回收站**，之后仍然
可以从回收站还原；同时清理对应缩略图缓存和 `_slideshow/` 硬链接副本，把这张图从公共收藏夹和轮放库里移除，并重建
图库索引。如果所在位置不支持回收站或回收操作失败，原文件和保存的状态都不会改动，界面会提示失败原因。

### 状态文件与缓存

- `src/wallhaven/app_state.json`（和 `wall_serve.py` 同目录；免安装包里是 `wallhaven/app_state.json`）
  保存全局公共的 `favorites`、`slides`（每个条目带 `lib` 字段记录来源图库）、全局 `interval`、`running`、
  `running_lib`、`local_libraries` 注册表（id/名称/路径）和上次使用的 `port`，已被 `.gitignore` 排除。
- `src/wallhaven/.local_libraries/<id>/` 缓存每个本地图库生成的页面和 `_slideshow/` 硬链接目录，不入库；
  关掉程序后删掉它也没关系，下次扫描会重建。原图片和它们的 `_thumbs/` 不会被搬进这里。
- Windows 幻灯片素材目录是启动轮放的那个图库页面所用的 `_slideshow/`（默认图库在图片根目录下，本地图库在其缓存目录下），
  里面是公共轮放列表中各图库可用原图的硬链接（跨盘时退化为复制），不会进入图库索引。
- 缩略图缓存在各分类的 `_thumbs/` 目录里，按需生成、自动复用。
- 页面只渲染视野附近的卡片，滚动时分批加载。返回图库和切换语言时无需重排整面图片墙，筛选和灯箱翻页仍覆盖全部匹配图片。

## 配置：`config.json`

查找顺序：项目根 `config.json` → `src/config.json` → `src/wallhaven/config.json` → 同名的 `.jsonc` 文件。
相对路径按配置文件所在目录解析。仓库根只提供带注释的模板；发布包里会另带一份干净的
`config.json` 和供参考的 `config.example.json`。

程序读配置时会通过 `src/wallhaven/common/jsonc.py` 剥掉 `#`、`//`、`/* */` 注释，字符串里的 `#`
和 `https://` 不会被误伤。但标准 JSON 编辑器不认注释，所以想保留注释又不想满屏标红，可以把文件命名成
`config.jsonc`。

### 常用配置

| 键 | 说明 |
|---|---|
| `query` | 搜索关键词，使用 wallhaven 自己的语法；`""` = 不限关键词 |
| `queries` | 多组关键词，每组各下一个目录；非空时覆盖 `query` |
| `selected_categories` | 二级分类编号列表，例如 `[32, 41]`，分别按 `movies` 和 `landscape` 搜索。默认 `[]` |
| `selected_tags` | 兼容旧配置中的精确标签，例如 `[{"id":2729,"name":"sky"}]`。按标签 ID 搜索，不追加 `exclude`。默认 `[]` |
| `include_keywords` | 选了标签时，是否追加非空关键词组。默认 `false` |
| `count` | 每组的目标下载张数 |
| `purity` | 三位：全年龄 / 擦边 / NSFW，`"100"`、`"010"`、`"001"`、`"111"` 全要 |
| `categories` | 三位：通用 / 动漫 / 人物，`"010"` 只要动漫 |
| `atleast` | 最低分辨率，例如 `"1920x1080"`；`""` = 不限 |
| `ratios` | 比例筛选，例如 `"16x9"`；`""` = 不限（支持的写法见下） |
| `sorting` | `toplist`、`favorites`、`views`、`date_added`、`random`、`relevance` |
| `top_range` | 榜单时间范围：`1d`、`3d`、`1w`、`1M`、`3M`、`6M`、`1y`，也认 `day/week/month/year`；`""` 或 `null` = 用站点默认的最近一个月 |
| `empty_limit` | 连续多少页「全是已下载的」后自动切换策略，默认 `15` |
| `random_fallback` | `true` = 固定榜单翻到底或连续空页后自动切 `random`；`false` = 提示后停止 |
| `proxy` | `"auto"`、`""`（直连）或显式地址，如 `"http://127.0.0.1:7890"` |
| `sleep` | 请求间隔基准秒数，建议不低于 1.0，避免 HTTP 429 |
| `out_root` | 图片输出根目录，相对配置文件所在目录 |
| `split_by_purity` | `"off"`（默认）不分级 / `"search"` 按搜索分级建目录 / `"image"` 按每张图自己的分级建目录；想要 `全年龄` 这一层就设成 `"image"` |
| `ratio_merge` | 归档时合并视觉接近的比例；默认 `{"16x10": "16x9"}`，`{}` 表示全部分开 |
| `purity_dir_names` | 各分级对应的目录名；默认中文（`全年龄`、`擦边`、`NSFW`、`未知`），可以在首次下载前映射成英文 |

### 进阶配置

| 键 | 说明 |
|---|---|
| `source` | `"wallhaven"`（官方 API，用 API Key）、`"wallhaven-web"`（网页登录态）、`"konachan"`、`"safebooru"`（仅 SFW） |
| `exclude` / `colors` | 额外排除关键词；可选的十六进制颜色过滤，多个用逗号分隔 |
| `allow_anonymous_fallback` | 找不到 API Key 时是否静默退回匿名访问（默认 `true`） |
| `retries` | 单张图片下载失败的重试次数（默认 `3`） |
| `split_by_ratio` / `split_by_resolution` | 按真实像素追加 `ratio_<比例>/` 和分辨率档目录（默认都开） |
| `make_wall` / `make_index` | 下载结束后生成缩略图缓存并重建总索引（默认都开） |
| `index_root` / `index_out` | 图库扫描根目录和输出 HTML 路径；改 `out_root` 时会自动跟随，除非显式写了这两项 |
| `dedup` / `archive_file` | 跨关键词、跨运行按作品 ID 去重；记录文件默认 `.downloaded.txt` |
| `log_file` / `log_level` | 日志文件和级别（默认 `INFO`） |
| `username` / `password` / `email` | 可选，只给登录脚本用；明文保存在 `config.json`，不要把这份文件发给别人 |

`ratios` 支持的写法：`16x9`、`16x10`、`21x9`、`32x9`、`4x3`、`5x4`、`3x2`、`2x1`、`9x16`、
`10x16`、`3x4`、`2x3`、`1x1`。表外写法会被 wallhaven 服务端忽略。

**关键词语法示例：**

```text
"anime girl"              空格 = AND，所有词都要满足
"anime OR scenery"        任一命中
"anime -monochrome"       排除某个词
"!anime"                  精确标签，不展开别名
"@someone"                指定上传者
"id:2729"                 按标签 ID 精确搜索 sky，单独使用
"like:ogwo8l"             相似作品
"type:png"                只要 PNG
"ratio:16x9"              限定比例
"resolution:>=1920x1080"  限定最低分辨率
```

**代理**：`"auto"` 会先检查系统代理，再试常见本地端口 `7890 / 7897 / 10809`。仍然超时的话，
打开代理软件看「HTTP 端口 / 混合端口」，把地址明确填进 `proxy`。

**输出目录**：把 `split_by_purity` 设成 `"image"` 后，路径是
`<out_root>/<关键词>/<分级>/ratio_<比例>/<分辨率档>/<文件>`；`split_by_purity: "off"` 则没有分级这一层。
比例和分辨率档都按实际像素计算，所以即使搜索时没有筛，磁盘上也会自动分好。

### 获取 Token（只有 NSFW 需要）

- **手动**：浏览器登录 wallhaven.cc → **Settings → Account**，复制 **API Key**，粘到
  `src/wallhaven/apikey.txt`（不存在就新建，只写这一行）。
- **脚本**：运行 `python src\wallhaven\wallhaven_login.py` 并登录一次，它会写入 `apikey.txt` 和
  `auth.json` 并在线校验。也可以加 `--register` 打开注册页、`--key-only` 只刷新 API Key，
  或 `--keep-open` 让 Chrome 保持打开。

`apikey.txt` 和 `auth.json` 等于你的账号凭据，**不要提交、不要外传**（`.gitignore` 已排除）。
下载脚本的控制台输出是中文。

## 仓库里的其它工具

| 脚本 | 用途 |
|---|---|
| `src/wallhaven/wallpaper.py` | 主下载器：搜索、下载、自动归档、补缩略图并触发索引重建 |
| `src/wallhaven/wall_serve.py` | 本地图库、设壁纸、收藏 / 轮放 / 删除的本地服务 |
| `src/wallhaven/build_index.py` | 手动重建图库页面；支持 `-o OUT` 和 `--each`（每个分类各生成一份） |
| `src/wallhaven/reorganize.py` | 把已有图片按比例 / 分辨率重新归类：`--dry-run`、`--rebuild`、`--min-group N`；请传单个图片集合，别对整个 `wallpaper/` 根目录跑 |
| `src/wallhaven/reclassify_purity.py` | 回查 wallhaven，把旧图移进分级目录；默认只打印计划，`--apply` 才真的移动，支持 `--limit`、`--workers`、`--refresh-unknown`、`--api-only` |
| `src/wallhaven/wallhaven_login.py` | 基于 Chrome DevTools 的登录和 API Key 抓取脚本 |
| `src/danbooru/fetch.py` | 独立的 Danbooru 批量下载器（需要 `gallery-dl`，国内通常还要代理） |
| `src/bilibili/bili_comments.py` | B 站评论导出 CSV（在脚本顶部配置视频和参数） |

## 打包、测试与发布（维护者）

构建脚本放在 `tools/` 而不是 `src/`：`src/` 下的文件会被原样复制进发布包，`tools/` 和 `docs/`
不会被打进最终用户的压缩包。

```powershell
uv sync
uv run python tools\build_dist.py          # 说明书（中英）+ 轻量版 + 免安装版
uv run python tools\build_manual.py        # 只生成中英文说明书（Chrome / Edge 打印 PDF）
```

- `tools/version.txt` 是版本号唯一来源，说明书、zip 文件名和 tag 都读它。
- `tools/build_manual.py` 生成 `Manual-EN.*` / `Manual-ZH.*`（HTML → Chrome/Edge 打印 PDF）。
- `tools/build_dist.py` 产出 `dist/wallhaven-gallery-<版本>.zip`（轻量版）和
  `dist/wallhaven-gallery-<版本>-portable.zip`（内置运行时的免安装版）。
- 发布前按[更新签名说明](PACKAGING.md#signed-updates)配置密钥。发布附件只有两个 ZIP。签名信息存放在发布说明的隐藏注释中，编辑正文时请保留该注释。
- `.github/workflows/build-release.yml` 在推送 `wallhaven-gallery-<版本>` tag（或手动触发）时，
  自动在 `windows-latest` 上打两个包，并将双语说明与签名合并为 `build/release-body.md` 后发布。0.9.1 仅替换已有附件，不单独发版。
- `tools/record_gif.py` 是手动录屏转 GIF 的小工具；仓库里的 README 演示 GIF 展示全年龄示例图库的
  悬停放大、灯箱收藏/入库、收藏夹、轮放库和筛选树流程。

便携运行时默认从 `.venv/pyvenv.cfg` 的 `home=` 推断，也可以用环境变量 `WDLD_RUNTIME` 指定。

## 目录结构

```text
config.example.json             带注释的配置模板
src/wallhaven/                  运行时代码：下载、看图、索引、登录
src/wallhaven/wallpaper/        默认图片输出目录（不入库）以及生成的 wall.html
src/wallhaven/common/jsonc.py   容忍注释的 JSON 读取小模块
src/wallhaven/app_state.json    收藏夹 / 轮放库 / 周期 / 端口（不入库）
src/wallhaven/.local_libraries/  本地图库生成的页面与轮放链接缓存（不入库）
src/danbooru/                   Danbooru 下载器
src/bilibili/                   B 站评论导出脚本
src/HANDOFF.md                  开发交接与踩坑记录（中文）
tools/                          打包、说明书、发布、录 GIF 脚本
docs/demo.gif                   README 演示 GIF（仅全年龄示例图库）
docs/social-preview.png         可直接上传的 1280×640 GitHub 社交预览图
docs/release-notes/             GitHub Actions 发布用的各版本正文
docs/I18N.md                    国际化规则与「不可翻译」清单
docs/PROMO.md                   维护者推广文案
tools/updater.cs                Windows 更新安装与恢复助手
dist/                           打出来的分发包（不入库）
```

## 说明与常见问题

- `src/` 下的内容才是会发给用户的；`docs/` 和 `tools/` 不进发布包。
- 只做本机看图 / 收藏，不提供或分发站点内容；请遵守 wallhaven 的使用条款与图片版权。
- **抓不到 NSFW：** 重新跑一次登录脚本；确认 wallhaven 账号已开启 NSFW。API Key 从 `apikey.txt`
  读取，不写在 `config.json` 里。
- **HTTP 429：** 触发限流了，等 10–30 分钟，并把 `sleep` 调大；已经下过的图会由去重档案跳过。
- **第一页就 0 张新图：** 这个查询可能已经被翻完，试试 `sorting: "random"` 或换关键词。
- **`.cmd` 一闪就消失：** 看图请直接双击 `run-serve.exe`。确认已完整解压、目录可写，并查看 Windows 安全中心的保护历史记录。
- **缩略图破图 / 图库空白：** 保持目录结构完整，重新双击 `run-serve.exe`；它会重建过期索引并补缺失的 `_thumbs/`。
- **添加本地图库提示 `not found`：** 窗口还连着旧版后台进程。关闭所有图库窗口，重新双击 `run-serve.exe`，刷新窗口后再重试。路径从资源管理器地址栏复制，不要手打；中文字、连字符 `-` 与下划线 `_`、盘符都要和磁盘完全一致。
- **本地图库显示“文件夹不存在”或 0 张图：** 先核对路径是否仍然存在。本地图库只显示 `.jpg/.jpeg/.png/.bmp` 图片，会跳过隐藏点目录、`_thumbs`、`_videos` 和 `__pycache__`。在已添加且可用的文件夹里增删图片后，打开 **▦ 本地图库** 点 **重新扫描**。
- **本地图库首次扫描很慢：** 超大文件夹第一次扫描要为每张新图解码并生成缩略图，仍可能需要几分钟，可以在状态栏看实时进度；有缓存后再次扫描只需几秒。若只有个别图片一直没有缩略图，通常是那些源文件本身已损坏。
- **轮放提示启动失败：** 先确认轮放库里有图片，且原文件仍在原位置。桌面轮放助手由 Windows 自带的 .NET Framework C# 编译器（`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`）在点击时编译；如果提示找不到编译器，检查这个系统文件是否还在、是否被杀软拦截，然后重新打开图库。其他失败原因会直接显示 Windows 返回的文字。
- **安全软件提示风险：** 暂停安装，核对下载来源和告警详情。无法确认文件安全时请勿运行。
- **卸载前**先把程序目录中要保留的图片、配置和 `wallhaven/app_state.json` 备份到其他位置，再关闭程序并删除程序目录。

## 许可证

本项目采用 [MIT License](LICENSE.txt)。可以自由使用、复制、修改、合并、发布、分发、再许可和/或销售本软件副本，前提是保留版权声明和许可声明。第三方依赖以及免安装包内置的 Python 运行时仍遵循各自许可证，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## Star

有用就 star，一句话的事。这仓库没有服务端、不依赖我的任何东西；star 和 issue 是我判断它是否还值得
继续维护的唯一信号。哪里用着别扭、哪个参数不顺手、说明书写得不清楚，开 issue 比 star 更有用。

有问题、想法或者想晒自己的壁纸库，可以到
[GitHub Discussions](https://github.com/Zaltana86/wallhaven-gallery/discussions) 交流。

有些部分可以单独拿走复用（MIT 许可，保留署名即可）：

| 文件 | 能抄什么 |
|---|---|
| `src/wallhaven/common/jsonc.py` | 一百来行剥 JSON 注释（`#` / `//` / `/* */`），字符串里的符号不误伤，比引 json5 轻 |
| `src/wallhaven/build_index.py` | 把目录树压成「分类 → 分级 → 比例 → 分辨率」四级菜单的建模；JavaScript 瀑布流布局；不触发重排的纯绘制悬停放大；按视野窗口加载缩略图 |
| `tools/build_dist.py` | 免安装分发包：内置 python-build-standalone 当运行时，不走 PyInstaller，没有打包器特征，约 40 MB 压到约 16 MB |
| `src/wallhaven/wall_serve.py` | 本地 `127.0.0.1` 服务 + Chrome `--app` 无边框窗口当客户端；窗口关掉进程就退，不用 Electron |
