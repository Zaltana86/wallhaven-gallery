---
name: wallhaven-gallery
description: >-
  Use first when a session touches the wallhaven-gallery (spider) repository: the
  wallhaven.cc downloader, local gallery UI/JS/CSS, favorites, local libraries and Windows slideshow,
  login automation, packaging/manuals/README/GIF assets, git or release work. Gives the
  real checkout path, current architecture, hard-won UI/state/performance invariants,
  verification recipes, and release rules so a fresh session does not re-derive them.
---

# wallhaven-gallery 项目接手

## 先定位，再动手

- 仓库根是包含 `.git` 和 `src/wallhaven/` 的目录，先确认 cwd 在仓库内或切到仓库根再工作。
  开工前用 `git rev-parse --show-toplevel` 确认，不要改错目录；本 skill 和项目文档里的路径都用相对仓库根的写法。
- 用户要求仓库、文档、skill、代码示例里不出现机器绝对路径：命令和示例用相对路径（相对仓库根、当前文件或
  图库程序目录），系统位置用环境变量 / `PATH` / `<...>` 占位符推导，不写死盘符或用户主目录。
  只有用户运行后登记的本地图库路径等运行时数据可以保留本机路径，不要为了“去绝对路径”改坏它们。
- 每个新会话先执行：`git status --short --branch`、`git log -5 --oneline --decorate`、
`Get-Content tools\version.txt`。写这份 skill 时已发布到 **v0.7.0**
（本地图库、公共收藏/轮放、回收站删除、文件夹选择、并行缩略图与进度、本地库原始文件名显示、JS 瀑布流与性能优化
均已包含）；当前工作区状态以 `tools/version.txt`、git 和实际代码为准。
- 事实优先级：运行时行为 / 代码与测试 > `README.md` / `README.zh-CN.md` > 最新一版
  `docs/release-notes/` > `src/HANDOFF.md`。HANDOFF 是历史长文，细节很值钱，但有少量旧描述，
  不要把它当成唯一规范。
- 用户使用中文，要求直接执行、实际验证。界面审美是深色玻璃质感、悬停放大、炫酷但克制，
  优先保证美观与易用性；README 演示素材只用 **SFW** 图片，不能出现用户路径或账号信息。
- 除非用户明确要求，否则不 commit、不 push、不建 tag。**推送 `wallhaven-gallery-*` tag
  会自动触发 GitHub Actions 打包并发布 Release**；用户只要求提交代码时不要动版本号和 tag。

## 一分钟地图

| 位置 | 作用 / 什么时候读 |
|---|---|
| `src/wallhaven/wallpaper.py` | 下载器。`Config` 数据类在文件前部；`config.json` 覆盖默认值；搜索 → 下载 → 按比例/分辨率/可选分级归档 → 去重 → 补缩略图 → 触发索引重建。无 CLI 参数。 |
| `src/wallhaven/build_index.py` | 生成唯一的总索引页 `src/wallhaven/wallpaper/wall.html`。CSS 和整个前端 JS 都内嵌在 `PAGE = Template(...)` 里。改完模板必须重建 `wall.html`，该文件不入库。 |
| `src/wallhaven/wall_serve.py` | 本地 `ThreadingHTTPServer`（只绑 `127.0.0.1`）+ Chrome `--app` 无边框窗口。负责收藏/轮放库状态、**本地图库登记/切换/扫描**、设壁纸、轮放硬链接、**删除图片到回收站并重建索引**；POST 接口校验 `X-Token`（`/api/quit` 用 query token，只读 GET 无需 token）。 |
| `src/wallhaven/wallhaven_login.py` | Chrome DevTools 登录、抓 API Key 和登录态；产物 `apikey.txt` / `auth.json`。 |
| `src/wallhaven/reorganize.py`、`reclassify_purity.py` | 旧图按比例/分辨率重排、回查纯度。默认 dry-run，传单集合目录，别对整个 `wallpaper/` 跑。 |
| `src/wallhaven/set_slideshow.ps1` | Windows `IDesktopWallpaper` 调用；必须保持纯 ASCII（PowerShell 5.1 按 ANSI 读）；内嵌 C# 用系统 `csc.exe` 编译，不能用 `Add-Type -TypeDefinition`（非提权子进程里临时目录 ACL 会报“没有所需的特权”）。 |
| `tools/build_dist.py` | 一条命令产出说明书 + 轻量包 + 免安装包；调用 `build_manual.py`，用 .NET `csc.exe` 编译 `run_serve_launcher.cs` 成 `run-serve.exe`。 |
| `tools/build_manual.py` | 生成中英 `Manual-*`（HTML → Chrome/Edge `--print-to-pdf`）。 |
| `tools/version.txt` | 版本号唯一来源。 |
| `.github/workflows/build-release.yml` | 推 tag 后在 `windows-latest` 构建两个 zip 并用 `docs/release-notes/<tag>.md` 发 Release。 |
| `docs/`、`README*.md` | 用户文档、release notes、GIF/社交预览、维护者笔记。README 与 MANUAL 不同步更新会显得功能缺失。 |

更细的模块/接口/数据流看 `references/architecture.md`。

## 不能踩回去的坑

### 1. 图库前端（`build_index.py`）

- 卡片是 `<button type="button" class="shot" data-href="...">`，里面是
  `<span class="thumb" data-src="...">`。**不要改回 `<a href>`**：Chrome 会在悬停时于左下角弹出
  目标地址预览，用户明确要求去掉。JS 里统一找 `.shot` / `.thumb`，图片地址读 `data-href` / `data-src`，
  不要读 `src`（`<img>` 占位图曾污染 `app_state.json`）。普通点击开灯箱；Ctrl/Cmd/Shift 点击与
  中键用 `window.open(..., '_blank', 'noopener')` 打开原图。
- **瀑布流是 JS 绝对定位 masonry，不再是 CSS `columns`**。`.grid{position:relative}`，`figure` 绝对定位，
  `masonryLayout()` 按最短列写 `left/top/width/height`（高度≈`(列宽-2)*h/w+58.5`，比例从 `.thumb` 的
  `aspect-ratio` 缓存到 `figure._rw/_rh`）。`.grid.masonry-init` 先隐藏所有卡片，rAF→`setTimeout` 调
  `initMasonry()`：定位全部、只放行最前 40 张，其余加 `.defer` 每帧放 40 张（`MASONRY_FIRST/STEP=40`，
  队列按 `_mTop` 排序）；`masonryAfterVisibilityChange()` 给 `apply()` 筛选/删除后重排并补齐视野附近卡片；
  `dropFigure` 置 `masonryRepack=true`；resize 120ms 后重新 `masonryLayout()`。不要退回 CSS `columns`：
  1951 张实测首帧 Layout 111ms，之后只是给卡片加按钮/同步状态都会让整面瀑布流再排 27–33ms。
- 缩略图不走每图 `IntersectionObserver`，不换 `<img src>`。`refreshThumbs(remeasure)` 用
  `figure._mTop/_mH` + 一次 grid 文档纵坐标缓存位置，跳过 `display:none`、`.defer`、`isConnected=false`；
  `entries` 只 collect 一次，`refreshThumbs(true)` 只置 `dirty` 下一帧重算可见性，不再重建数组或对
  1951 张逐个 `getBoundingClientRect()`。按视野窗口分批设置/清空 `.thumb` 的 `style.backgroundImage`；
  阈值 800px 恢复 / 2400px 卸载，每帧限 24/64 张；滚动、resize、apply/删除后触发。
- 大图库加/重扫缩略图：`W.ensure_thumbs_many(groups, progress=...)` 把所有集合的缺失缩略图放进同一个
  `ThreadPoolExecutor`（默认 `min(12, cpu_count)`，可用环境变量 `WDL_THUMB_WORKERS` 覆盖），Pillow 的
  PNG/JPEG 解码缩放走 C 层释放 GIL；`_ThumbMemoryGate` 按文件头估算解码字节（w*h*通道）限并发，预算为可用
  物理内存 40%（768MB~3GB），大图不会同时挤爆内存。JPEG 用 `draft`，先 `thumbnail((360,360), reducing_gap=2.0)`
  再转 RGB；输出到同目录短随机名 `.thumb_<pid>_<tid>_<ns>.tmp` 后 `os.replace` 原子替换，`_thumb_usable` 检查
  JPEG `FFD9` 结尾以重画中断残留的半截缓存。`build_index.build_index` 与 `wall_serve._rebuild_local_locked`
  都调用一次批量版本，不要退回逐集合单线程 `ensure_thumbs(coll)`（1854 张 59GB 的本地库单线程要半小时以上）。
  `wall_serve.THUMB_PROGRESS` 随 `GET /api/state` 返回 `progress`；前端 add/rescan 时
  `startSrcProgress()/stopSrcProgress()` 每 400ms 轮询，状态栏显示「正在生成缩略图… done/total」/「正在生成图库索引…」
  （i18n `srcScanningProgress`、`srcIndexing`）。
- 悬停放大用 **`background-size: 100% 100% → 109% 109%`**，**瞬时切换、不要加 transition**；`figure` 的
  `box-shadow/border-color` 与 `.shot::after` 遮罩也瞬时切换。只有右上角三个按钮保留 `opacity .18s` 淡入，
  不要再给背景缩放、阴影或按钮 `transform` 做连续动画：1900+ 卡片上这些逐帧重绘实测把鼠标确认延迟拖到
  p95 47ms / 偶发 120ms+、帧 p95 36ms；去掉后 p95 约 15ms、max <20ms、LayoutCount 仍为 0。
  也不要给 `figure` 或 `.thumb` 加 `transform: translateY/scale` 或在 `:hover` 时改 `z-index`：旧版在
  CSS 多列布局下实测 290 次移动触发 30+ 次 layout / 1s+；现在绝对定位虽不整页重排，仍会带来额外合成/重绘卡顿。
  缩略图由 `ensure_thumbs()`
  按原图比例生成，`.thumb` 的宽高比也取自原图，所以 `100% 100%` 与 `cover` 视觉等价；不要改成 `cover`。
- 悬停态由 JS 管理：正常移动鼠标时按 `e.target.closest('.grid figure')` 给唯一卡片加 `.hov`；
  `window.scroll` 时立刻移除 `.hov`，停稳 140ms 后用 `elementFromPoint` 恢复指针下的卡片。
  不再使用 CSS `figure:hover` 控制放大/光晕；只保留按钮自身的 `:hover` 与键盘 `:focus-within`。
- **卡片右上角的 heart/libbtn/kill 按需创建，不能恢复开局全量生成**。`ensureCardControls(f)` 只给缩略图窗口
  加载到的卡和当前悬停/聚焦的卡建 3 个按钮，`dropCardControls(f)` 随缩略图卸载/隐藏/删除移除；`controlFigs`
  记录已挂载的卡，`renderFav()/renderLib()` 只遍历它同步状态。点击统一由 `.grid` 上的委托监听处理
  （`.shot` 开灯箱，Ctrl/Cmd/Shift 与中键新标签打开，`heart/libbtn/kill` 分别收藏/轮放/删除）。旧版开局
  `figures.forEach` 给 1951 张各建 3 个按钮 + 3900 多监听，首帧多出 220ms 长任务和连续几轮 27–33ms 整面布局。
- 状态同步函数不能漏：`showAt()` 必须同时调用 `syncFavBtn()` 和 `syncLibBtn()`；灯箱按钮文案为
  `▤ 已在轮放库中` / `▤ 加入轮放库`（英文对应 `I18N`），卡片的入库图标是已入库 `✓`、未入库 `▤`，
  `renderLib()` 同时更新 `.on`、`title`、`aria-pressed`；`renderFav()` 更新红心、`data-t`、`title`。
  单卡同步在 `syncCardFav/syncCardLib`，先比较再写 text/属性，避免无谓的样式失效。
- **悬停详情（title）必须中英成对**：`I18N.en` 与 `I18N.zh` 的 key 必须完全一致；曾出现 zh 缺
  `slideshowLib`/`slideshowPlay`，中文界面悬停「轮放库 / 开始轮放」却显示英文回退，且 `slideshowFav` 的中文
  误写成“轮放库”而不是“收藏夹”。静态和动态图标按钮都带 `data-t`，新建元素用 `setTip(el, key)` 立即写
  `title` 并保留 `data-t`（`ensureCardControls` 的 heart/libbtn/kill、收藏夹/轮放库条目的 img/.del 都要），
  `applyLang()` 切换语言时遍历所有 `[data-t]` 重写 `title`。新增按钮或文案后要检查两套字典 key 差集为空，
  并用无头浏览器在中/英两种语言下扫描所有 `[title]`，不能有缺失或英文回退。
- 文案数据：`figureInfo()` 用 `.cap-main` / `.cap-sub` 的 `innerText`（自动只取当前语言），不要再用
  `innerHTML` 拼双语，曾出现 `sfw全年龄` 这种重复。
- 灯箱底部 `#lbIdx` 依次显示「序号 / 总数 · [文件名] · 尺寸 · 大小 · 分级/比例/分辨率」。文件名由
  `itemName(info)` 取 `href` 最后一段，但 `isWallhavenDownload(info)` 为真时**不显示文件名**：
  内置图库（`lib` 缺省或为 `default`）都是下载器产物；本地图库若文件名仍是下载器格式
  `wh_<id>_<宽>x<高>.<后缀>` / `wallhaven_<id>_...` 也隐藏，用户自己命名的本地文件才显示原名。
  `lbIdx.title` 同步完整信息（无文件名时至少保留 cap）便于悬浮看截断文本。
  Wallhaven API 没有标题/简介字段，只有作品 id、标签 tags、uploader、source 等；下载器和 `index.csv`
  目前只存文件名/目录/分辨率/MB，没有标签元数据。若要显示简介只能后续在下载时另存 tags 再读取。
- 滚动/弹层状态：灯箱、收藏夹、轮放库、确认框、本地图库面板打开时 `syncBodyLock()` 给 `<html>` 加
  `modal-open`（CSS `overflow:hidden`）；新增/关闭弹层的路径都要调用它。
- 模板是 Python `Template("""…""")`：`$` 是占位符；正则/路径里的反斜杠在 Python 字符串里已转义一次，
  写进 JS 很容易变成非法正则。优先避免反斜杠，或写双反斜杠并在生成后立刻做 JS 语法检查。
- **任何对 `build_index.py` 的改动（包括 CSS/JS/HTML 结构）都要重新生成 `wallpaper/wall.html`**，
  否则用户按 F5 看到的还是旧页面。**只改模板时**重建后按 F5 即可（`wall_serve.py` 每次请求都读磁盘上的 HTML）；
  **改了 `wall_serve.py` 后端接口/状态时必须重启服务进程**，F5 只换前端不会加载新后端代码。生成命令见“验证命令”。
  模板头部带 `<meta name="wall-template" content="...">` 指纹（`build_index.PAGE_TEMPLATE_ID` =
  `sha256(PAGE.template)[:16]`）。`index_stale()` 启动时、`_local_index_stale(ctx)` 每次打开本地图库时都会比对指纹，
  不一致就重建默认/本地缓存页；改模板并重启后端后，旧本地图库缓存会自动更新，不再需要手动 Rescan。
  **曾出过的事故**：本地图库缓存页还是旧模板（`renderFavGrid` 直接 `img.src = item.thumb`，没有 `itemUrl/libBase`），
  从本地库打开收藏夹时内置图库的缩略图被当成 `/local/<id>/...` 相对路径全部 404，只有本库那几张能显示。
  不要删掉模板指纹，也不要退回相对地址拼 URL；收藏夹/轮放库/灯箱展示跨库条目必须走 `itemUrl(item, ...)`。

### 2. 状态与轮放库（`wall_serve.py` + 前端）

- `app_state.json`（`src/wallhaven/app_state.json`，免安装包在 `wallhaven/app_state.json`）保存
  `favorites`、`slides`、`interval`、`running`、`running_lib`、`local_libraries`、`port`。
  **favorites 与 slides 完全独立**：
  收藏夹只是收藏，`slides`（轮放库）才决定 Windows 播放什么。
- `_slideshow/` 是轮放库的硬链接/跨盘副本目录，不进索引。`sync_slideshow()` 在源列表为空时必须
  直接返回、不能清空目录；`/api/slides` 仅在 href 顺序/内容变化时重建 `_slideshow`，仅修复 `thumb`
  等元数据时不要重建（否则会动到正在播放的那一张）。运行中增删轮放项下次开始生效；改间隔会重新
  下发 Windows 幻灯片（从头开始）；手动设壁纸会把 `running` 置 False；停止轮放不删文件。
- 历史版本曾把 1px `data:` 占位图写进 `thumb`：`load_state()`、`clean_favorites()`、前端
  `normalizeList()` 都会用 `_thumb_ref(href, root)` / `.thumb[data-src]` 按条目所属图库修回 `_thumbs/...`。
  轮放运行中前端只修展示，不主动整份回写 `slides`。不要再让缩略图地址从已卸载的 `img.src` 读取。
- 路径安全：`safe_image()` 要求 resolve 后仍在图库根、文件存在且后缀是 jpg/jpeg/png/bmp；新增文件
  操作沿用它的检查。**“删除/✕”移入 Windows 回收站，绝不直接 unlink 原图**：`recycle_file(path)` 用 Shell
  `SHFileOperationW(FO_DELETE, FOF_ALLOWUNDO|FOF_SILENT|FOF_NOCONFIRMATION|FOF_NOERRORUI)`，调用前检查
  `GetDriveTypeW(drive) == DRIVE_FIXED(3)`；非固定盘、返回码非 0、aborted 或路径仍存在都抛 `OSError`，不改状态。
  `/api/delete` 必须先 `recycle_file(img)` 成功，随后才删 `_thumbs` 缓存和 `_slideshow` 链接、按 `(lib,href)` 从全局
  favorites/slides 剥离、保存状态、重建所属图库索引；若 `running` 且删的是 slides 项则重同步运行目录（空了停轮放）。
  返回 `{ok, recycled:true, deleted, images, favorites, slides, slideshow}`。回收失败走 Handler 的 OSError → 500，
  前端提示“移入回收站失败”，文件/缩略图/收藏/轮放/索引全部保持原样。**不要再引入 `.wallhaven_favorites` 归档或
  取消收藏恢复逻辑**（曾按用户口误实现过，后被纠正）。
- 用户可能正在使用图库：**不要清空/覆盖真实 `app_state.json`、收藏、轮放库或删除真实图片**；“删除”测试用临时合成
  图库并把 `ws.recycle_file` 换成移动到临时 fake 回收站目录，真实回收站函数用一次性临时文件 + `SHQueryRecycleBinW`
  计数增量验证即可。
  测试要用隔离副本/临时目录和临时端口。
- **本地图库与公共列表**：顶层 `favorites` / `slides` / `interval` 是**所有图库共用的全局数据**，条目结构
  `{lib, href, thumb, cap}`，`lib` 缺省为 `default`；`local_libraries:[{id,name,path}]` 只存注册表，不再有各库独立的
  favorites/slides/interval。`load_state()` 会把旧版本地记录里的收藏/轮放合并进全局并写回（去掉旧字段），thumb 按所属图库修。
  前端用 `(lib,href)` 复合键 `itemKey` 判断收藏/入库，展示 URL 用 `itemUrl`（默认 `/`，本地 `/local/<id>/`）；
  灯箱 `lbItem` 保存当前条目，收藏/轮放/设壁纸/reveal/delete 都按条目来源 lib 发 body，`api()` 只在 body 没显式给
  `lib` 时才补当前 LIB_ID。`/api/state` 对任何页面都返回同一份公共 favorites/slides/interval 和全局 running。
  页面路由：
  默认 `/wall.html`，外部 `/local/<id>/wall.html`（相对资源路径依赖此目录，必须保留 `/local/<id>/...` 的静态映射和
  `translate_path()` 的越界检查）。本地图库索引与 `_slideshow` 缓存在 `src/wallhaven/.local_libraries/<id>/`（已 gitignore），
  缩略图仍写入各图片集合的 `_thumbs/`（添加会写用户目录，UI 已说明）；`/api/libraries/add|rescan|remove` 是管理接口。
  `sync_slideshow(items, dest)` 接受 `{lib,href}` 并跨库解析；start 用当前 ctx 的 slideshow 目录收集公共列表里的所有库，
  interval/stop 以实际 `running_lib` 为准；delete 把原图移入回收站并按 `(lib,href)` 从公共 favorites/slides 摘除；remove 本地图库会清掉该 lib 的公共条目并同步
  正在运行的轮放，正在运行的 lib 拒绝移除。前端所有请求仍带 `lib` 作为当前页面/条目来源上下文。
  切换图库/删活动图库时前端 `goLibrary` 设置 `leavingForLibrary=true`，**beforeunload 不可再发 quit**。
  本地图库只收 jpg/jpeg/png/bmp（与 `IMAGE_EXTS`/safe_image 一致）；根目录直接放的图分类标签是 `根目录`（`data-cat="."`）。
  UI 入口是顶栏 `#srcBtn` → `#sources` 弹层（`#srcForm/#srcPath/#srcName/#srcList`）。
  `#srcPath` 右侧 `#srcPickBtn`（内联 SVG 文件夹图标）调用 `POST /api/libraries/pick-folder {initial, lang}` 打开系统
  原生文件夹选择框（`wall_serve.pick_folder()` 用 ctypes COM `IFileOpenDialog` + `FOS_PICKFOLDERS`，COM 线程
  需 `CoInitializeEx(...APARTMENTTHREADED)`，父窗口用 `GetForegroundWindow()`；**不要改用 tkinter**，打包脚本
  `build_dist.py` 明确裁掉了 Tcl/Tk 和 `_tkinter.pyd`）。选中后只填进 `#srcPath` 并提示 `srcPicked`，不自动加入图库；
  取消返回 `{ok:true,cancelled:true,path:""}` 并清状态，失败显示 `srcPickFail`；请求期间按钮禁用。起始目录
  `_folder_pick_start()` 优先输入框里已存在的目录/父目录，其次 `~/Pictures`、`~`。详情 key `srcPickFolder`。
  **弹层层级**：`#cf` 确认框 z-index 400 必须高于 `#sources`（210）和 `#toast`（320）；在本地图库面板里点“移除”复用
  `ask()` 的 `#cf`，若确认框被 `#sources` 盖住，点击会穿透到下面的行，看起来像误跳到图库。行内 Open/Rescan/Remove
  按钮点击都 `stopPropagation()`；非当前图库移除后留在面板，当前图库移除成功后才回默认图库。
  前端 `srcErr()` 检测旧后端对管理接口返回的 `{"error":"not found"}`，显示 `srcNeedRestart`（提示重启程序），不要再让用户只看到裸 not found。

### 3. 活服务与浏览器测试

- **升级后端后必须真正重启进程，警惕“新页面 + 旧后端”**：`wall.html` 是每次请求从磁盘读的，但
  `wall_serve.py` 的代码只在进程启动时加载。判断活后端版本：`GET /api/state?lib=default` 是否包含
  `libraries` / `running_lib` 字段。用 `Get-NetTCPConnection -State Listen` 按端口查真正的
  `OwningProcess`：旧 `pythonw.exe` 可能还占着端口，新启动的进程绑不上就换端口或无监听，浏览器仍连着旧服务。
  正确重启：停掉旧 server 和重复的 python 进程（可以保留用户已开的 Chrome 窗口），用
  `pythonw.exe wall_serve.py --no-open --port <原端口>` 启动新后端，再让该页面 F5 换新 token。
  只让用户 F5 或只杀 Chrome 都不够。`start.vbs`/`run-serve.exe` 正常启动时会自己开窗，自动重启时优先 `--no-open` 保留原窗口。
- 添加本地图库前，`_clean_library_path()` 会去掉首尾引号、展开环境变量/`~`、resolve 并校验 `is_dir`；
  **相对路径以 `W.BASE_DIR`（图库程序目录）为基准**，不依赖启动 cwd；错误信息带实际解析路径。
  中文文件名、连字符 `-` 与下划线 `_` 必须和磁盘一致；让用户从资源管理器地址栏复制路径。
  成功添加会在源图片集合的 `_thumbs/` 里生成缩略图；`.baiduyun.p.downloading` 等非图片扩展名会被忽略。
- 活服务窗口通常是 Chrome `--app=http://127.0.0.1:<port>/wall.html`，进程命令行含 `wall_serve.py`；
  页面关闭会 `navigator.sendBeacon('/api/quit?t=…')`，1.5 秒后服务退出。**用无头 Chrome 打开真实活页面
  前，先通过 `Page.addScriptToEvaluateOnNewDocument` 把 `navigator.sendBeacon` 覆盖成 no-op**；
  否则关页面可能把用户的图库程序关掉。更稳的做法是另起只读/内存状态的测试服务器。
- **刷新会误杀服务的竞态**：`request_quit()` 每次递增 `QUIT["gen"]`，旧定时线程发现 `gen` 已变必须直接退出，
  绝不能拿全局最新的 `requested` 去判断；`_page()` 和 `GET /api/state` 都调用 `mark_page_alive()`，quit 延时 1.5s。
  否则连续 F5 时旧定时器会把“新一次 quit 已到、但新页面还没加载完”误判成关窗；实测 21 次快速 reload、20 个
  beacon 后服务应仍存活，真正离开页面后约 1.5s 退出。测试关窗时不要用 `GET /api/state` 轮询存活（它会刷新
  `served`、取消退出），用 TCP connect 或 `/api/info` 探测。无窗口重启的 `--no-open` 服务没有 Chrome watcher，
  只能靠 beacon 退出，更不能破坏这条路径。
- 活服务每次启动生成新 `TOKEN`，`GET /api/state` 等 JSON 接口不需要 token，POST 必须带 `X-Token`；
  页面 HTML 会注入 `window.__SERVE__={token}`。不要打印或提交 token、`apikey.txt`、`auth.json`、`config.json`。
- 本地 Chrome 无头测试：用独立 `--user-data-dir`、`--headless=new --remote-debugging-port=… --remote-allow-origins=*`；
  Python 端 `requests.Session().trust_env=False`，`websocket.create_connection(..., suppress_origin=True, http_no_proxy=[...])`。
  每个新会话都要重新确认环境（路径/权限以当次系统提示为准）。
  详细 CDP/性能验证方法见 `references/gallery-and-performance.md`。

### 4. 打包与版本（除非用户要求，否则别动）

- 当前发布入口：推 `wallhaven-gallery-<version>` tag 触发 `.github/workflows/build-release.yml`；
  `tools/version.txt` 必须与 tag 完全一致；正文来自 `docs/release-notes/<tag>.md`。
  GitHub Actions 会构建 `dist/wallhaven-gallery-<ver>.zip` 和 `-portable.zip` 并 `gh release create/upload`。
- 0.6.1 的看图主入口是 **`run-serve.exe`**（`tools/run_serve_launcher.cs` 由 `build_dist.py` 用
  系统 `WINDIR` 下 `Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe` 编译，图标 `tools/run_serve.ico`）。
  它用包内 `python\pythonw.exe` 或轻量版 `.venv\Scripts\pythonw.exe` 启动 `wallhaven\wall_serve.py`，
  **没有控制台窗口**；`run-serve.cmd` 只是兼容入口，双击时 cmd 仍会闪黑框。`run-serve.vbs` 不再随包，
  `pythonw.exe` 不能被 runtime 精简列表删掉。`src/wallhaven/start.vbs` 是开发机上用 `.venv\pythonw.exe`
  启动的无窗口辅助脚本，不是发布包主入口。
- `README.md` / `README.zh-CN.md` 都要改；改版本还要写双语 release notes、更新 `tools/version.txt`；
  不要手动改 `Manual-*`（由 `build_manual.py` 现生成，且被 `.gitignore` 忽略）。
- 完整步骤、正文模板、构建验证与 GitHub API 检查命令见 `references/release.md`。

## 验证命令（先跑这些，再交付）

```powershell
# 以下命令都在仓库根目录执行（先用 git rev-parse --show-toplevel 确认）
$py = '.venv\Scripts\python.exe'

# Python 语法
& $py -X utf8 -m py_compile 'src\wallhaven\build_index.py' 'src\wallhaven\wall_serve.py' 'tools\build_dist.py' 'tools\build_manual.py'

# 改了说明书模板后重新生成 Manual-*.md/.html/.pdf（产物在仓库根，被 gitignore）
& $py -X utf8 'tools\build_manual.py'

# 重建图库索引（原子替换，避免用户正好刷到半成品）
& $py -X utf8 'src\wallhaven\build_index.py' -o 'src\wallhaven\wallpaper\wall.html.new'
Move-Item -LiteralPath 'src\wallhaven\wallpaper\wall.html.new' -Destination 'src\wallhaven\wallpaper\wall.html' -Force

# 内联 JS 语法检查
@'
import re
from pathlib import Path
s = Path("src/wallhaven/wallpaper/wall.html").read_text(encoding="utf-8")
Path("_check.js").write_text(re.findall(r"<script>(.*?)</script>", s, re.S)[-1], encoding="utf-8")
'@ | & $py -X utf8 -
node --check "_check.js"

# 打包（会重新生成 Manual-*、编译 run-serve.exe、写 dist/；dist 与 Manual 均被 gitignore）
& $py -X utf8 'tools\build_dist.py'
```

- `.venv` 用 uv 管理，**没有 pip，也没有 numpy**。纯图像处理用 Pillow 即可；需要 numpy 时用 DSH 的
  `load_workspace_dependencies` 返回的 bundled Python。
- `wall.html`、`dist/`、`_manual*`、`Manual-*`、`src/wallhaven/config.json`、`app_state.json`、
  图片目录都在 `.gitignore` 里。`git status` 干净不代表用户数据没变；不要用 `git clean -fdx`。

## 按任务读参考

| 要做的事 | 先读 |
|---|---|
| 改服务器/状态/轮放/下载器/接口，先理解模块关系 | `references/architecture.md` |
| 改图库 UI、性能、筛选、灯箱、演示 GIF 或社交预览图 | `references/gallery-and-performance.md` |
| 改版本、README/release notes、打包或 GitHub Release | `references/release.md` |

历史背景可读仓库里的 `src/HANDOFF.md`（按主题搜索，不要从头读）；当前用户向的事实以 `README.md` /
`README.zh-CN.md` 和 `docs/release-notes/` 最新版为准。

## 维护这个 skill

- 版本化源：仓库内 `.dsh/skills/wallhaven-gallery/`（`SKILL.md` + `references/`）。
- 用户级安装副本：与 `.dsh/skills/wallhaven-gallery/` 对应的用户级 skill 目录（DSH 自动发现的位置）。
  当新会话 cwd 不在仓库里时靠这份副本发现；改了源文件后同步复制整个 skill 目录，并调用一次
  `skill("wallhaven-gallery")` 验证 frontmatter 与正文可加载。
- 项目新增重要功能、改发布流程或再遇到“看起来该做但做错”的性能/状态坑时，更新对应参考文档，而不是只写进
  当次聊天记录。
