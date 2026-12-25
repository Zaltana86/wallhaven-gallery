# 架构、接口与数据

## 运行时组成

```text
wallpaper.py  ──搜索/下载/归档/去重/缩略图──▶ src/wallhaven/wallpaper/*（用户图库，gitignore）
      │                                              │
      └── make_index=True ──▶ build_index.build_index ──▶ wallpaper/wall.html（生成物，gitignore）
                                                         │
wall_serve.py（127.0.0.1 + token）──读 HTML/图片/缩略图──┘
      ├─ GET  /wall.html 注入 window.__SERVE__={token}
      ├─ POST /api/update/*（X-Token）→ update_manager.py → 签名清单、下载、交接 Updater.exe
      ├─ 读写 app_state.json（默认图库状态 + local_libraries + running_lib + port）
      ├─ 本地图库：/api/libraries/* 登记任意图片目录，缓存索引到 .local_libraries/<id>/
      ├─ _slideshow/ 硬链接或副本 ──▶ set_slideshow.ps1 ──▶ Windows 桌面幻灯片
      └─ 调 SystemParametersInfoW 设壁纸 / 调 explorer 定位 / 删图并重建索引
```

仓库里可提交的只有代码、配置模板、文档和脚本；实际图片、收藏状态、凭据、venv、dist、生成的
`wall.html` 与说明书的 PDF/MD/HTML 都被 `.gitignore` 排除。

更新功能只注入本地服务页面。源码和无公钥构建只显示手动入口，轻量版可检查，免安装版可安装。
安装期间保护索引和下载任务，更新器按程序清单备份、替换，启动验证后提交。恢复入口与签名步骤见
`PACKAGING.md` 的 Signed updates 节。

## `wallpaper.py`（下载器）

- 入口 `if __name__ == "__main__":`，**没有命令行参数**；全部配置在 `Config` dataclass，运行时由
  `load_user_config()` 用 `config.json` / `config.jsonc` 覆盖。查找顺序：
  `<BASE_DIR.parent>\config.json` → `<BASE_DIR>\config.json` → 同名 `.jsonc`，后者优先级低；路径字段
  （`out_root` / `index_root` / `index_out` / `archive_file`）相对配置文件目录解析；改 `out_root` 且未
  显式写索引字段时，`index_root/out` 自动跟随。读取支持 BOM，剥 `#`、`//`、`/* */` 注释。
- `source`: `wallhaven`（官方 API，`?apikey=` 从 `apikey.txt` 读取）、`wallhaven-web`（`auth.json`
  cookie，每张图多一次请求）、`konachan`、`safebooru`。`allow_anonymous_fallback` 控制无 key 时是否
  静默匿名。
- 搜索：`query` / `queries`（多组各下一目录）、`exclude`、`colors`、`categories`、`purity`、
  `atleast`、`ratios`、`sorting`、`top_range`、`count`、`empty_limit`、`random_fallback`、`proxy`、
  `sleep`（实际约 0.6–1.4 倍抖动）、`retries`。`top_range` 仅对 `toplist/favorites/views` 发送。
- 归档：`split_by_purity`（`off` / `search` / `image`；`purity_dir_names` 可映射目录名）、
  `split_by_ratio`、`split_by_resolution`、`ratio_merge`（默认 `{"16x10": "16x9"}`）。比例/分辨率桶
  以真实像素计算（`ratio_bucket` / `resolution_bucket`），不是只信查询参数。`out_root` 下路径大致为
  `<query>/[purity/]ratio_<r>/<bucket>/<file>`。
- 去重：`dedup=True` 时按作品 ID 写入 `archive_file`（默认 `.downloaded.txt`），跨运行/关键词有效；
  固定榜单空页按 `empty_limit` 判断，并可按 `random_fallback` 自动切 `random`。
- 缩略图：每轮结束调用 `ensure_thumbs(collection)` 写 `_thumbs/<flattened-name>.jpg`（`thumbnail((360,360))`，
  保持比例）；`thumb_name_for(rel)` 是唯一命名规则，`build_index` 也用它。缺省 `make_index=True`
  会重建总索引。日志 `wallpaper.log`。`ensure_thumbs_many({folder: images}, force=False, workers=None, progress=None)`
  是批量并行入口：全局 `ThreadPoolExecutor`（默认 `min(12, cpu_count)`，`WDL_THUMB_WORKERS` 可覆盖），
  `_ThumbMemoryGate` 按文件头估算 `w*h*channels` 限制并发解码内存（可用物理内存 40%，768MB~3GB）；JPEG `draft`，
  `thumbnail(..., reducing_gap=2.0)` 后转 RGB；`_thumbs` 内短随机名临时文件 + `os.replace` 原子替换；
  `_thumb_usable` 检查已有 JPEG 末尾 `FFD9`，半截缓存会重画。`build_index.py` 也对所有 groups 一次性调用它。

## `build_index.py`（生成器）

- 入口：`build_index(root=None, out=None, per_category=False)`；默认 `root=Config.index_root`、
  `out=root/wall.html`。CLI：`build_index.py [root] [-o OUT] [--each]`。`--each` 只给每个分类单独
  生成，不用于主图库。`collect()` 跳过 `SKIP_DIRS={"_thumbs","_videos","_slideshow","node_modules","__pycache__"}`
  和以 `.` 开头的目录；`find_collection()` 向上越过 `ratio_*`、分辨率档、纯度目录，所以分类
  判定不依赖 `_thumbs` 是否存在。
- 页面是一个自包含 HTML：`PAGE = Template(...)` 里 `<style>` + HTML + 内联 `<script>`（一个 IIFE）。
  `render_page()` 把每个条目的 `<button class="shot" data-href>`、`<span class="thumb" data-src>`
  和双语说明拼进去；`window.__TREE__` 注入分类树。`render_page(..., builtin_default=True)` 用于内置图库
  （root 是 `Config.index_root` 且输出就在 root 下），`<h1>` 输出双语 `<span class="en">Default library</span><span class="zh">默认图库</span>`；
  本地图库传自己的别名（经 `html.escape`），顶部显示与图库列表一致。主网格 `<div class="grid masonry-init">`。
- 瀑布流布局（JS masonry）：`masonryLayout()` 读 `cardsGrid.clientWidth`，列数
  `floor((W+gap)/(252+gap))`、最短列堆叠，按缩略图比例 + `58.5px` caption 写入 `figure._mTop/_mH` 与
  `left/top/width/height`；`.grid` 高度设为最高列。`initMasonry()` 由 rAF→`setTimeout` 延后到首帧顶栏之后运行，
  先把其余卡片标 `.defer`（CSS `display:none`），只放行 `MASONRY_FIRST=40` 张；`masonryRevealTick` 每帧放
  `MASONRY_STEP=40` 张并 `refreshThumbs(true)`。`apply()` 只在显示状态变化或 `masonryRepack` 时调用
  `masonryAfterVisibilityChange()`（重排 + `masonryExposeNearViewport()` 立即放行视野 ±800px 内匹配卡 + 重建队列）；
  `dropFigure` 移除卡并置 `masonryRepack=true`；resize 120ms 防抖后重排。筛选隐藏用内联 `display:none`，
  延迟显示用 `.defer` 类，两者不能混用（否则 `apply()` 会把未显示的卡提前放出来）。
- 卡片操作按钮按需创建：`ensureCardControls(f)` 由 `refreshThumbs.load()`、`setHoverFig()`、`focusin` 触发，
  追加 heart/libbtn/kill 并加入 `controlFigs`；`dropCardControls(f)` 在 `unload()`/`dropFigure()` 移除。
  `renderFav()/renderLib()` 只同步 `controlFigs`；点击/中键/焦点统一委托到 `.grid`（`syncCardFav/syncCardLib`）。
- 悬停提示：`I18N.en` 与 `I18N.zh` 必须同 key；`setTip(el, key)` 同时写 `data-t` 和当前语言的 `title`，
  `applyLang()` 遍历所有 `[data-t]` 重写 `title`。动态创建的卡操作按钮和收藏夹/轮放库条目的 img/.del 都要
  用 `setTip`，否则异步创建后首次悬停没有详情。`slideshowLib`/`slideshowPlay` 是顶栏「轮放库」「开始轮放」
  的详情，`slideshowFav` 是收藏夹轮放（不是轮放库）。
- 菜单 value 编码：`C|cat` / `P|cat|purity` / `R|cat|[purity|]ratio` / `S|cat|[purity|]ratio|res`；
  前端靠段数和 `data-cat/purity/ratio/res` 匹配。多选并集，父节点覆盖子树，hash `#s=...`。
- 前端关键函数（都在同一个 IIFE，**不能重名**）：
  - `refreshThumbs(remeasure)` / `watchThumbs`：视野窗口缩略图，位置直接读 `figure._mTop/_mH`，`entries` 只
    collect 一次，`remeasure` 只标 `dirty` 重算可见性，详见 gallery 参考。
  - `apply()`：按 `SELECTED` 显示/隐藏 `figure`，更新 `#stat`；显示状态变化/删除后调用
    `masonryAfterVisibilityChange()`，否则只 `refreshThumbs(true)`。
  - `treeRender()` / `treeRows()` / `syncChecks()`：多选树；`treeRender` 给 `#pickBtn` 加 `.open` 与
    `aria-expanded=true`，`closeAll()` 复位。
  - `figureInfo()` / `shownFigures()` / `currentList()` / `showAt()` / `openFigureLb/openFavAt/openLibAt`：
    灯箱与三种翻页范围（当前筛选网格、收藏夹、轮放库）；`showAt()` 要同步两个按钮。
  - `renderFav()/renderFavGrid()`、`renderLib()/renderLibGrid()`、`saveFav()/saveLib()`、`toggleFav()/toggleLib()`。
  - `syncBodyLock()`、`ask()`、`toast()`、`applyLang()`；`ask()` 的 Esc 监听用捕获阶段并 `stopPropagation`。
- 改了模板必须重建 `wall.html`。`wall_serve._page()` 每次 GET 都读当前 `wall.html`，所以重建后用户 F5
  即可；但旧标签页未刷新仍是旧 JS。`render_page()` 会把 `PAGE_TEMPLATE_ID`（`PAGE.template` 的 sha256 前 16 位）
  写进 `<meta name="wall-template">`；`main()` 的 `index_stale()` 发现默认索引缺指纹或指纹过期也会重建。

## 本地图库（多图库支持）

- `APP` 结构：顶层 `favorites` / `slides` / `interval` 是**所有图库共用的公共数据**；条目
  `{lib, href, thumb, cap}`，`lib` 是来源图库 id（缺省 `"default"`）。`running` / `running_lib` / `port` 全局。
  `local_libraries` 只存注册表 `[{id:"lib-"+sha1(normcase(abspath))[:12], name, path}]`，不再有各库独立的
  favorites/slides/interval。旧版本里本地记录带这些字段时，`load_state()` 把它们合并进全局并加上 `lib` 后写回去掉旧字段。
- `ctx_for(lib_id)` 返回统一上下文：默认 `{root:ROOT,index:INDEX,state:APP,slideshow_dir:SLIDESHOW_DIR,builtin:True}`；
  本地 `{root:Path(rec.path),index:LOCAL_LIBRARY_DIR/<id>/wall.html,state:APP,slideshow_dir:LOCAL_LIBRARY_DIR/<id>/_slideshow}`。
  `LOCAL_LIBRARY_DIR = W.BASE_DIR/".local_libraries"`（已 gitignore）。
- 所有与图库相关的 API 用 `?lib=<id>`（GET）或 body `lib`（POST），缺省 `"default"`。前端 `api()` 只在 body 没显式给
  `lib` 时补 `LIB_ID`；灯箱条目来自别的图库时，收藏/设壁纸/reveal/delete 会显式传条目的 `lib` 作为 owner；
  `window.__SERVE__` 注入 `{token, library}`，`serve_bootstrap(lib_id)` 由 `_page(lib_id)` 动态生成。
  外部图库页面 URL 是 `/local/<id>/wall.html`，HTML 里的相对 href/data-src/thumb 才能相对图库根解析；
  `Handler.translate_path()` 把 `/local/<id>/<rel>` 映射到该图库根并做 resolve 越界检查。
- 本地图库索引：`ensure_local_index(ctx, force=False)` → `_rebuild_local_locked(ctx)`（持有 INDEX_LOCK）：
  `_library_images(root)` 用 `B.collect` 后只保留 `IMAGE_EXTS={jpg,jpeg,png,bmp}`，按 `B.find_collection` 分组；
  所有集合一次性 `W.ensure_thumbs_many(groups, progress=...)`（**缩略图写在各自集合的 `_thumbs/`**）；`B.build_entries` + `B.render_page(..., root, True)`
  写到缓存 HTML（原子 replace）。`_local_index_stale` 先查索引是否存在、`_index_template_ok(idx)`（前 8KB 的
  `<meta name="wall-template">` 是否等于 `B.PAGE_TEMPLATE_ID`），再比对索引 mtime 与图片 mtime；缺指纹或旧模板一律重建。
  `_page()` 每次打开本地图库都调 `ensure_local_index`，因此模板升级并重启后端后，第一次打开该本地图库就会自动换新页。
  旧模板缓存曾导致从本地库打开收藏夹时内置图库缩略图全挂：旧 `renderFavGrid` 用相对 `item.thumb`，被浏览器解析成
  `/local/<id>/anime_girl/...` 而 404。
- 进度：`THUMB_PROGRESS = {active, phase("thumbs"/"index"), done,total,made,reused,failed,library}` 在
  `_rebuild_local_locked` 内更新，随 `GET /api/state` 的 `progress` 返回；前端 `startSrcProgress()` 每 400ms 轮询，
  在 add/rescan 期间显示 `srcScanningProgress`（正在生成缩略图… done/total）或 `srcIndexing`，请求结束
  `stopSrcProgress()`。错误也在 finally 把 `active` 复位。
  `cat_label(".")`/`cat_label("")` 显示为 `根目录`，过滤仍用 data-cat="."。
- 管理接口（均需 token）：
  - `POST /api/libraries/pick-folder {initial?,lang?}`：弹原生 Windows 文件夹选择框（`pick_folder()` / ctypes
    `IFileOpenDialog` + `FOS_PICKFOLDERS`，不依赖已被打包裁剪的 tkinter），返回 `{ok:true,cancelled:false,path}`；
    取消返回 `{ok:true,cancelled:true,path:""}`；失败 `{ok:false,error}` + 500。只负责选路径，不登记图库。
    前端 `#srcPickBtn`（`.srcfield` 内、`#srcPath` 后面的 SVG 文件夹按钮）成功后被选路径写入输入框。
  - `POST /api/libraries/add {path,name?,lib?}`：`add_local_library` 校验路径存在且是目录（相对路径按 `W.BASE_DIR` 解析）、`strip` 引号、展开 `~`/环境变量；
    同路径不重复添加（更新名称并按需刷新），新 id 见上；先建索引再 save_state，失败则回滚记录并删缓存；返回 `images` 和完整 libraries。
  - `POST /api/libraries/rescan {id}` → `rescan_local_library` 强制重建缓存，返回图片数；
  - `POST /api/libraries/remove {id}` → `remove_local_library`：正在轮放的图库拒绝（"先停止轮放"），否则摘记录、删缓存，
    并从全局 favorites/slides 清掉该 lib 的条目；若幻灯片正在另一个库运行则重新同步运行目录，**不动源文件**。响应带最新
    favorites/slides/running。
  - `GET /api/state?lib=` 返回 `{library,favorites,slides,interval,running,running_lib,libraries,slideshow}`，其中
    favorites/slides/interval 对任何 lib 都是同一份全局数据；`running` 是全局 `APP.running`，`libraries` 含
    `builtin/available`；`/api/info?lib=` 返回该根。
- 幻灯片：`sync_slideshow(items, root=None, dest=None)` 接受 `{lib,href}` 字典并跨库解析（旧字符串走显式 root/默认库），
  目标目录是对应的 `slideshow_dir`；`/api/slides` 写全局列表，running 时只要 `(lib,href)` 序列变化就同步实际
  `running_lib` 的目录（metadata-only 不动）；`/api/interval` 更新全局 interval 并对实际 `running_lib` 重新下发；
  `/api/wallpaper` 清 `running=False`/`running_lib=""`；`/api/slideshow start` 用当前 ctx 的目录、收集公共列表全部库，
  stop 用实际 `running_lib` 并跨库找第一张；`/api/delete` 不直接 unlink：先调 `recycle_file(img)` 移入 Windows 回收站
  （Shell `SHFileOperationW` FO_DELETE + FOF_ALLOWUNDO/SILENT/NOCONFIRMATION/NOERRORUI；先检查
  `GetDriveTypeW == DRIVE_FIXED(3)`，失败/非固定盘抛 OSError 且不改状态）。成功后才删缩略图缓存、`drop_from_slideshow`、
  按 `(lib,href)` 从全局 favorites/slides 摘除、save_state、重建所属图库索引；`running` 且删的是 slides 项时重同步
  运行目录（空则停轮放）。返回 `{ok, recycled:true, deleted, images, favorites, slides, slideshow}`。
  `clean_favorites(items)` 按 `(lib,href)` 去重、用条目 lib 的 root 验文件并修 thumb。**没有 `.wallhaven_favorites` 归档、
  `from` 字段或取消收藏恢复逻辑**（用户先口误说收藏夹，随后明确纠正为回收站）。
- `load_state()` 兼容旧状态：缺 `local_libraries` 归 []；`running=True` 且无 `running_lib` 归 `"default"`；旧条目补
  `lib="default"`；合并旧版本地记录里的收藏/轮放；按所属图库修空或 `data:` 的 thumb（`_thumb_ref(href, root)`）。
  `save_state()` 写整个 `APP`。
- 前端：顶栏 `#srcBtn`（"本地图库"）→ `#sources` 模态；`renderSources()` 列出图库名/路径/badge（当前/内置/文件夹不存在）/
  Open·Rescan·Remove；`#srcForm` 添加后 `goLibrary(newId, true)` 跳转；Rescan 当前图库会重新加载页面。
  `goLibrary()` 设 `leavingForLibrary=true`，`beforeunload` 见它为真不发 `/api/quit`，切换/重扫页面不会把服务关掉。
  Remove 用通用 `ask()` 的 `#cf` 确认框，**必须在 `#sources` 之上**（`#cf z-index:400`，`#sources:210`，`#toast:320`）；
  否则确认框被面板盖住时点击会穿透到下面的图库行，用户会误以为“点移除却跳到子图库”。行内三个按钮的 click 都 stopPropagation。
  Remove 非当前图库后只 `renderSources()` 留在当前窗口；Remove 当前本地图库成功后才 `goLibrary('default', true)` 回默认页。
  前端全局列表：`itemKey(item)` = `lib|href` 作为收藏/入库身份；`itemUrl(item, 'href'|'thumb')` 拼 URL（默认库在 http 用 `/`、
  file:// 用空串保持相对路径，本地 `/local/<id>/`）；灯箱变量 `lbItem` 保存当前条目，`syncFavBtn/syncLibBtn/lbFav/lbLib/lbWall/lbReveal/lbDel/deleteImage`
  都使用 `lbItem` 而不是 `lbImg.src`。`normalizeList` 保留 `lib`，其他库的 thumb 由服务端按来源图库补齐。
  `deleteImage` 用 `(owner, href)` 定位当前灯箱条目；服务端返回后移除当前网格卡片、apply 重排、刷新公共 FAV/LIB，
  并让灯箱跳到下一张或关闭。文案 `deleteAsk/del/deleting/deleteFail/deleted/deleteNeedServe` 都写“移入 Windows 回收站 / 可还原”，
  不再出现“不可恢复”或“移入收藏夹”。`saveFav()` 仅保存并重渲染收藏，不再有归档恢复/刷新页逻辑。
  顶栏 `playBtn` 只能保留一个 click 监听（曾重复注册导致一次点击发两次 start）。

## `wall_serve.py`（本地服务）

- 常量：`ROOT = Config.index_root`、`INDEX = Config.index_out`、`STATE_FILE = BASE_DIR/"app_state.json"`、
  `SLIDESHOW_DIR = ROOT/"_slideshow"`。`load_state()` 读状态；缺 `slides` 字段且存在 favorites 时一次性迁移
  旧收藏到轮放库；启动时修复 `thumb` 为空或 `data:` 的条目。`save_state()` 写临时文件后 `os.replace`。
- `safe_image(rel, root=None)`：解码 URL、反斜杠转正斜杠、resolve 后限制在指定图库根（缺省 `ROOT`）内，
  文件存在且后缀 `.jpg/.jpeg/.png/.bmp`。不要绕过它接受外部路径。
- `sync_slideshow(items, root=None, dest=None)`：item 可为 `{lib,href}` 或字符串；先收集可用原图并去重；**空列表直接 return 0、绝不清目录**；
  删除 `_slideshow` 旧文件后按 `001_原名` 建硬链接（`os.link` 失败则 `shutil.copy2`）；排除源位于目标目录自身的项。
  `slideshow_status(lib_id="default")` 返回 `{running, count, interval}`，count 数该图库 `slideshow_dir` 文件；
  running 只认 `APP["running"] and running_lib==lib_id`（不读注册表，因为静态壁纸也会落到 TranscodedWallpaper）。
- `_run_ps(args)` 调 `set_slideshow.ps1`，超时 120s，成功看输出 `ok=True`；脚本必须 ASCII。
  PowerShell 5.1 被重定向时 stdout/stderr 是 OEM 代码页的原始字节，`_run_ps` 按 UTF-8 → `oem` → `mbcs`
  严格解码后合并成单行，不能直接 `text=True, encoding="utf-8"`（中文错误会变成乱码）。
- **`set_slideshow.ps1` 的互操作类型不要用 `Add-Type -TypeDefinition`**：PowerShell 5.1 的 CodeDom
  `TempFileCollection.CreateTempDirectoryWithAce` 在非提权父进程（`pythonw.exe` / `run-serve.exe`
  启动的 `powershell` 子进程）里会抛 `Win32Exception 0x80004005`：“A required privilege is not held by
  the client”，实测 `_run_ps(["-Status"])` 也失败，前端显示“启动失败”，`IDesktopWallpaper` 根本没被调用。
  脚本现在用 `%WINDIR%` 下 `Microsoft.NET\Framework64\v4.0.30319\csc.exe`（回退 `Framework\...\csc.exe`）
  把内嵌 C# 编译到 `%TEMP%\wallhaven_slideshow_<guid>`，再 `[Reflection.Assembly]::Load(ReadAllBytes(...))`
  加载（按字节加载也避开映射盘/网络位置的 CAS 限制），`finally` 删除临时目录。改脚本后保持纯 ASCII，
  并同时从 Python 子进程验证 `-Status` 与经 HTTP `/api/slideshow` 的 `start`。
- 设壁纸：`set_wallpaper()` 写 `WallpaperStyle/TileWallpaper` 后 `SystemParametersInfoW(...SENDCHANGE)`；
  `/api/wallpaper` 成功后把 `APP["running"]=False`（手动壁纸顶掉幻灯片）。
- Chrome 窗口：`open_app_window()` 用独立 profile `BASE_DIR/.wall_app_profile`，居中尺寸
  `_centered_window()`，flags 含 `--disable-background-mode`；`watch_client()` 在进程退出后关服务
  （启动 3 秒内退出视为“交给已有实例”不关）；`_hook_console_close()` 只对用 `--app` 起的那个进程挂
console ctrl handler。`beforeunload` 发 `/api/quit`，`request_quit(1.5)` 延时退出；每次 quit 递增 `QUIT["gen"]`，
旧定时线程见 gen 变化直接返回，只有最新定时器检查 `served > requested`。`_page()` 和 `GET /api/state` 都调用
`mark_page_alive()` 更新 `served`（锁保护）。连续 F5 的旧定时器不能拿新 `requested` 判断，否则旧线程会杀服务。
- `index_stale()`：索引不存在、模板指纹不是当前 `B.PAGE_TEMPLATE_ID`、或比图库最新图旧时 `main()` 重建；
  改了模板仍需重启后端才会执行新的 Python（或手动跑 `build_index.py`），只刷新页面不够。
- 路由表：

| 方法 | 路径 | 要点 |
|---|---|---|
| GET | `/`, `/wall.html`, `/index.html` | 注入 token 的 HTML；`Cache-Control: no-store` |
| GET | `/api/state` | `{favorites, slides, interval, running, slideshow}` |
| GET | `/api/state?lib=<id>` | 全局 favorites/slides/interval + 当前 library + 全局 running/running_lib + libraries + `progress`；同时 `mark_page_alive()` |
| GET | `/api/info` | root / current wallpaper / style names |
| GET | `/api/slideshow` | `slideshow_status()` |
| GET/POST | `/api/quit?t=<token>` | `sendBeacon` 用 query token；1.5s 延时、gen 取代旧定时器，页面/状态请求会取消退出 |
| POST | `/api/fav` | body `{favorites:[{lib,href,thumb,cap}]}`；全局写回；只改收藏，不动原文件或 slides |
| POST | `/api/slides` | body `{slides:[{lib,href,...}]}`；全局写回；running 且 `(lib,href)` 序列变化才同步实际 running 目录；元数据-only 不重建；不重新 SetSlideshow |
| POST | `/api/interval` | `{sec}` 夹在 1..86400；运行中且有图时重新跑 `set_slideshow.ps1 -Folder ... -Seconds ...` 立即生效 |
| POST | `/api/wallpaper` | `{path,style}`；style 支持 fill/fit/stretch/tile/center/span，前端目前固定发 `fill` |
| POST | `/api/delete` | `{lib,path}`；先移入 Windows 回收站（失败 500 且不改状态），成功才清理缓存/链接/公共 FAV+slides 并重建索引；返回 `recycled/deleted/images` |
| POST | `/api/reveal` | `explorer /select,<path>` |
| POST | `/api/slideshow` | `{action:"start", items?, interval?}`（当前 lib 仅决定临时 slideshow 目录）或 `{action:"stop"}`；公共列表可跨库；stop 用 running_lib 并跨库找第一张 |
| POST | `/api/libraries/add` | `{path, name?}` 登记本地图片文件夹，首次扫描并生成缓存页；返回 `library/images/libraries` |
| POST | `/api/libraries/rescan` | `{id}` 强制重建该本地图库索引；返回 `images/libraries` |
| POST | `/api/libraries/remove` | `{id}` 移出列表、删缓存、从公共 lists 清掉该 lib 条目并同步运行中轮放（文件不动）；运行中图库拒绝 |

- 所有 POST（除 `/api/quit`）要求 `X-Token == TOKEN`（每次启动 `secrets.token_urlsafe(18)`）；JSON 响应含
  `Content-Type: application/json; charset=utf-8`。
- 状态里的收藏/轮放是完整写回（`saveFav`/`saveLib` 发送当前数组），服务端返回清理后的数组并重渲染前端。
  并发修改不做 CRDT，不要同时开两个页面各自改列表。

### 旧后端 / 新页面排障（实测）

- 现象：新页面已经显示 **▦ 本地图库** 面板，填入真实存在的目录却提示“添加图库失败：not found”。
  原因是 `wall.html` 每次请求都从磁盘读（所以新前端立刻可见），而 `wall_serve.py` 的代码只在进程启动时加载；
  旧 `Handler` 对未知 `/api/libraries/add` 落入默认 `{"error":"not found"}` 404。旧前端随后用新文案直接显示了这个 error。
- 诊断：`GET /api/state?lib=default` 若响应只有 `favorites/slides/interval/running/slideshow`、没有
  `libraries` 和 `running_lib`，就是旧后端。不要只看“有新 `pythonw.exe` 进程”：旧进程仍占用端口时，新进程会回退到
  随机端口或没有监听。用 `Get-NetTCPConnection -State Listen | Where-Object OwningProcess -in <pids>` 查端口真正归谁。
- 修复：停掉占端口的旧 server 进程和重复的 python 进程（已开的 Chrome 窗口可以保留），用
  `pythonw.exe wall_serve.py --no-open --port <原端口>` 起新后端；验证 `/api/state?lib=default` 已带 `libraries`；
  再让那个 Chrome 窗口 F5 获取新页面与新 token。启动日志 `本地图库 : N 个` 只在有控制台时可见，不能替代 API 检查。
- 前端 `srcErr(j, prefix)` 把 `j.error === "not found"` 映射为 `I18N.srcNeedRestart`，中文提示
  “本地图库服务还是旧版本：请关闭并重新打开 run-serve.exe，然后刷新页面”。README 与 `tools/build_manual.py`
  的中英文常见问题都要保留同类说明。
- 路径：`_clean_library_path()` 去首尾引号、展开环境变量/`~`；相对路径以 `W.BASE_DIR`（图库程序目录）为基准，
  不依赖启动 cwd；resolve 后必须 `is_dir`，不存在时错误信息带完整解析路径。
  中文、连字符 `-` / 下划线 `_`、盘符必须与磁盘完全一致，建议从资源管理器地址栏复制。非图片扩展名（如
  `.baiduyun.p.downloading`、`.downloading`）会被 `_library_images()` 的 `IMAGE_EXTS` 过滤掉，不算失败。

## 登录与辅助脚本

- `wallhaven_login.py`：PyPI `websocket-client` + 系统 Chrome CDP，**不用 Playwright/Selenium**；
  `--register` 注册、`--key-only` 只抓 key、`--keep-open` 保持 Chrome 打开。Chrome 有头（Cloudflare
  Turnstile 拦无头）。有效 key 是账号页上 32 位 base62，不是 `_token` CSRF（40 位 hex）。key 挂在
  `session.params["apikey"]`，不要发 `Authorization: Bearer`。写 `apikey.txt`、`auth.json`，打印在线校验结果。
- `reorganize.py`：`folder` 参数必须是单个图片集合（例如 `wallpaper/anime_girl`），不是包含多查询目录的
  `wallpaper/` 根；`--dry-run`、`--rebuild`、`--min-group N`。只移动原图，`_thumbs`/`_videos` 原地不动。
- `reclassify_purity.py`：默认 dry-run；`--apply`、`--limit`、`--sleep`、`--workers`、`--refresh-unknown`、
  `--api-only`、`--no-cache`；查询结果缓存 `purity_cache.json`；API 优先，401 退网页搜索。
- `src/danbooru/fetch.py` 需要 `gallery-dl`、常需代理；`src/bilibili/bili_comments.py` 导出 CSV。它们与
  wallhaven 主流程相互独立。
- 忽略文件清单：`.venv/`、`__pycache__/`、`src/wallhaven/apikey.txt`、`auth.json`、`app_state.json`、
  `purity_cache.json`、`.downloaded.txt`、`config.json`、`*.log`、图片/`wallpaper/`、`dist/`、`Manual-*`、
  `_manual*`、`*.cmd` 产物等。不要把这些带进提交。
