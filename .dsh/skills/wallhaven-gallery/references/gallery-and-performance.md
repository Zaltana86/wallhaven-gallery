# 图库前端、性能与演示素材

## DOM 结构与选择器

每张卡片由 `render_page()` 生成：

```html
<figure data-cat="…" data-purity="…" data-ratio="…" data-res="…">
  <button type="button" class="shot" data-href="anime_girl/…/file.jpg" aria-label="查看大图 / View image">
    <span class="thumb" data-src="anime_girl/_thumbs/…jpg" style="aspect-ratio:3840/2160"></span>
  </button>
  <figcaption>
    <span class="cap-main">3840x2160 · 3.2 MB</span><br>
    <span class="cap-sub"><span class="en">sfw</span><span class="zh">全年龄</span> · 16:9 / 4K</span>
  </figcaption>
  <!-- 近视野/悬停/聚焦时由 ensureCardControls(f) 追加；卸载或删除时移除 -->
  <button type="button" class="heart"></button>
  <button type="button" class="libbtn"></button>
  <button type="button" class="kill"></button>
</figure>
```

- 卡片 `.shot` 是原生 `<button>`，不是链接；`.libbtn`/`.heart`/`.kill` 是 `figure` 的直接子元素，不在 `.shot` 内，
  且只在 `controlFigs` 里的已加载/悬停/聚焦卡片上存在。所以 `figureInfo`、`syncCardFav/syncCardLib`、`thumbOf`、
  `dropFigure` 一律用 `f.querySelector('.shot')` 并读
  `data-href`；找 `figure` 用 `closest('figure')`。
- `render_page` 里 `.cap-sub` 同时含 `.en` 与 `.zh`，由 `html[lang]` 控制显示；`figureInfo()` 必须用
  `.cap-main/.cap-sub` 的 `innerText` 或当前语言，不要读整个 `innerHTML`。
- 不要恢复 `<img>` 或 `<a href>`：前者在旧版被 `watchThumbs` 换成 1px `data:` 占位后，`thumbOf` 误读 `src` 把
  占位图写进 `app_state.json`；后者会在 Chrome 左下角显示 URL 预览。

## 主题与交互样式（`build_index.py` 的 `<style>`）

- 主题变量在 `:root`：深色底 `--bg:#070a10`、玻璃面板 `--panel`、强调蓝 `--accent:#5b9dff`、紫 `--violet`、
  粉心 `--rose`；这些是 0.6.0 重做的设计 token。改颜色尽量改变量，不要再写回旧版 `#181b21` 之类的颜色。
- 顶栏 `.bar` 是 sticky 玻璃条（`top:12px; border-radius:18px; backdrop-filter`），内含 `h1`、`#pick`、
  `#stat.hint`、`#favBtn`、`#libBtn`、`#playBtn`、`#langBtn`。`#stat.filtered` 变蓝。
- 卡片墙 `.grid` 是 **JS 绝对定位 masonry**（`position:relative`；`figure{position:absolute}` 的
  `left/top/width/height` 由 `masonryLayout()` 写，列宽/列数与旧的 `columns:252px;column-gap:16px` 等价）。
  `.grid.masonry-init>figure,.grid>figure.defer{display:none}`；`.grid.masonry-init` 另有 `min-height` 防止首帧跳动。
  不要退回 CSS `columns`：1951 张时首帧要平衡全部列（Layout ~111ms），之后卡片内部任何 DOM 变动（加按钮、
  改按钮文字）都会触发 27–33ms 整面重排。JS 摆位时高度用 `(colW-2)*rh/rw + 58.5`（边框 2 + caption 两行
  56.5），实测与真实 `getBoundingClientRect().height` 误差 <0.01px；改 caption 行数/字号/边框要同步改 58.5。
- `.thumb`：`display:block; width:100%; background-position:center; background-size:100% 100%`；
  悬停态 `.hov` / `:focus-within` 下**瞬时**切到 `background-size:109% 109%`，不加 transition。
- `.shot::after` 是底部渐变遮罩，`opacity` 瞬时切换；`figure.hov` 的边框亮色与扩散 `box-shadow` 也瞬时到位，无 transition。
  **没有** `figure:hover .thumb{transform}`，**没有** `figure:hover{z-index}`；不要加回来。
- 卡片操作按钮默认 `opacity:0`，`.hov`、`:focus-within` 或自身 `.on` 时显示；触屏 `@media (hover:none)` 常显。
  按钮只保留 `transition:opacity .18s ease`；不要恢复 `transform:translateY/scale` 或 background/color/box-shadow 过渡。
- 灯箱 `#lb`：全屏、图片 `max-height:calc(100vh - 164px)`；底部 `.cap` 是悬浮 dock（68px 高，圆角玻璃条），
  含 `#lbIdx`、居中的 `.acts`、`#lbMsg`。所有按钮高度 36px，`#lbFav.on` 粉色、`#lbLib.on` 蓝色；
  `#lb .nav/.x/.zoomhint` 默认透明，鼠标进灯箱 / `.navon` 显示。`#lbIdx` 的文件名只在本地库显示原名；
  内置库（`lib` 缺省/`default`）和本地库中仍符合下载器命名 `wh_<id>_<w>x<h>` / `wallhaven_<id>_...` 的文件
  不显示文件名（`isWallhavenDownload(info)`）；`title` 仍保留尺寸/大小等 cap 信息。
- 收藏夹/轮放库 `#fav`、`#lib` 是 `position:fixed; inset:0; display:none→flex` 的整屏面板；`.item img:hover`
  有 `transform:scale(1.055)`（面板只有几十项，不受瀑布流性能约束）。`.item .del` 始终可见。
- 响应式断点：`max-width:1240px` 隐藏 `h1` 和长 tips；`max-width:940px` 顶栏换行、灯箱 dock 简化；
  `@media (hover:none)` 与 `prefers-reduced-motion` 也有处理。改布局后在 1482px 和 1024px 各看一次。

## 缩略图窗口 `refreshThumbs`

位于 IIFE 前部（`var refreshThumbs = (function watchThumbs() { ... })()`），返回值是
`refreshThumbs(remeasure)`。

- `entries` 初始为 `null`，第一次 `run()` 才 `collect()` 一次：遍历 `figure .thumb`，取 `data-src`，记录
  `{el, fig, real, top, bottom, visible}`。之后 `refreshThumbs(true)` 只把 `dirty=true`，下一帧 `run()` 调用
  `measure()` 而不重建数组：跳过 `isConnected=false`、`fig.style.display==='none'`、`fig.classList.contains('defer')`；
  可见项直接用一次 `cardsGrid.getBoundingClientRect().top + scrollY` 加上 `fig._mTop/_mH` 得到文档纵坐标
  （不再对 1951 张逐个 `getBoundingClientRect()`；实测每帧 reveal 时 ScriptDuration 从 0.22s 降到 0.069s）。
- 常量：`LOAD_AHEAD=800`、`KEEP_AHEAD=2400`、`LOAD_BUDGET=24`、`UNLOAD_BUDGET=64`（每帧/任务预算）。
- `run()`：先按预算写出视野外（或隐藏）已加载项的 `backgroundImage='none'`，再把进入 800px 范围且未加载
  的项按距视野中心/边缘从近到远排序，最多前 24 个设 `backgroundImage = 'url("' + encodeURI(real) + '")'`，
  `el._thumbOn=true`。用 `_thumbOn` 作为加载状态，不比较 `getComputedStyle`。
- `scroll`（passive）→ `requestTick()` 用 rAF 合帧；`resize` 120ms 防抖后 `masonryLayout()` + `refreshThumbs(true)`；
  筛选/删除后走 `masonryAfterVisibilityChange()` 重排并 `refreshThumbs(true)`；批量揭示 `.defer` 的
  `masonryRevealTick()` 每帧放 40 张并 `refreshThumbs(true)`。
- 边界：`real` 经 `encodeURI` 转义（模板字符串会吃反斜杠，别写 `replace(/["\\]/g...)` 的裸反斜杠）；
  相对地址按当前页面目录解析，所以测试页放在别处时要保证 `data-src` 仍指向可访问文件，或者直接用
  `build_index.py` 在正确目录生成。
- 性能目标：一次悬停/滚动过程中 `Performance.getMetrics` 的 `LayoutCount` 不应增长；若增长，先检查是不是
  改坏了上述约束或又引入了 `<img src>`/`IntersectionObserver`。

## 悬停状态机

- 变量：`hoverFig`、`lastMouseX/Y`、`scrolling`、`scrollIdle`。
- `mousemove`（document passive）：记录坐标；`scrolling` 时直接返回；否则
  `setHoverFig(e.target.closest('.grid figure'))`。`setHoverFig` 只在变化时给旧 figure 删 `.hov`、对新 figure
  先 `ensureCardControls()` 再加 `.hov`。
- `scroll`（window passive）：`scrolling=true`，清定时器，立刻移除当前 `.hov`；140ms 无滚动后
  `scrolling=false; elementFromPoint(lastMouseX,lastMouseY)` 找回指针下的卡片。
- `mouseleave`（document）：清坐标并移除 `.hov`。
- 这样滚动时卡片从指针下滑过不会触发几十张卡片的 hover 过渡；不要用 CSS `figure:hover` 替代。

## 性能教训（本机无头 Chrome 实测）

这些数字用于回归判断，不是 benchmark 承诺：

| 变更 | 结果 |
|---|---|
| 每张图 2 个 IntersectionObserver（1952 图 = 3904 个目标）+ CSS `figure:hover{transform:translateY(-2px)}` | 在网格上连续移动 464 次：p99 鼠标事件延迟 ~92ms，长期 50–90ms 长任务，`LayoutCount` 每帧上涨 |
| 仅 `.thumb{transform:scale}` 作为悬停放大 | 290 次移动仍触发 37 次整页 layout（~1.1–1.7s） |
| 仅给 `figure:hover` 加 `z-index:2` | 290 次移动触发 38 次 layout（~1.1s） |
| 改为窗口化 + `.thumb` 背景图 + 无 hover transform/z-index + JS `.hov` | 悬停/滚动 `LayoutCount` 增量 0，长任务消失或只剩偶发 1–2 个（受机器负载影响） |
| 悬停同时过渡 `background-size .58s`、`figure box-shadow .38s`、遮罩 `opacity .35s`、三按钮 `transform/opacity/box-shadow .22s` | 130–150 次移动：ack p95 约 48ms、max 约 125ms，Task 2.9s，frame p95 36ms、11 帧 >33ms；LayoutCount 仍为 0，但鼠标明显发黏 |
| 悬停的缩放/阴影/遮罩全部瞬时，只留按钮 `opacity .18s` | 140 次移动：ack p95 14.5–15.7ms、max <20ms，Task 1.17–1.30s，frame p95 6.2–6.4ms、0 帧 >33ms，LayoutCount 0（无头 Chrome 实测） |
| 开局给 1951 张各建 3 个按钮/监听 + CSS columns + 状态更新全量遍历 | 1951 张真实页：FCP 464–448ms，长任务 3 个共 301ms，鼠标 ack p99 109ms / max 367ms，Nodes ~41k |
| 改成 JS 绝对定位 masonry + 首帧后 init、只先放 40 张其余 `.defer` 每帧 40 + `refreshThumbs` 用 `_mTop/_mH` 缓存 + heart/libbtn/kill 按需创建/委托 | 同机同页：Long Tasks 0；FCP 132ms；帧间隔 p95 17ms / max 33ms（无 >50ms 帧）；鼠标 ack p50 12.9 / p90 16.7 / p99 31.3 / max 64.2ms（仅打开后第一个事件）；Nodes ~25.7k；悬停 25 次移动 LayoutCount 增量 0 |

结论：当前 1900+ 卡片的 JS 绝对定位瀑布流里，**不要给卡片或其缩略图加任何会改几何的悬停属性**
（`transform`、`z-index`、`top/left`、height/width、`img.src` 交换、每图 IO）。`background-size`、`box-shadow`、
遮罩 `opacity` 虽然不改布局，**连续 transition 仍会逐帧重绘并阻塞输入**；大墙上悬停阶段让它们瞬时到位，
只保留按钮纯 `opacity` 淡入。另外三条开局性能红线：不要退回 CSS `columns`；不要在解析脚本里同步读
`clientWidth/innerWidth` 触发布局（`initMasonry` 必须等首帧后再跑）；不要在卡片里全量创建按钮或全量同步状态。
要加新动效必须同时测 `LayoutCount`、鼠标 ack 延迟和 rAF 帧间隔，不能只看是否重排。

踩坑提醒：只写 `figure.hov .thumb{transition:none}` 并不能关掉缩放动画——鼠标移出时 `.hov` 被移除，过渡属性
回落到基础规则 `.thumb{transition:background-size .58s}`，返回动画照样跑。要彻底关掉必须改基础 `.thumb`/`figure` 规则。

## 浏览器回归测试配方

1. **不要直接在真实活服务上做会写状态的自动化**。建隔离件：把要用的安全图片和 `_thumbs` 硬链接/复制到临时
   图库根，用 `build_index.render_page(entries, tree, "wallhaven-gallery", temp_root, True)` 写临时
   `wall.html`，再起一个只读或内存状态的小 `ThreadingHTTPServer`（端口用非活服务端口，例如 18085），
   实现 `/api/state`、`/api/fav`、`/api/slides`、`/api/interval` 即可；活服务在 `app_state.json` 的 `port`。
   也可以只覆盖 `navigator.sendBeacon` 后无头打开真实页面做只读检查，但绝不能点改状态按钮。
2. Chrome 启动参数（独立 profile）：
   `--headless=new --remote-debugging-port=<free> --remote-allow-origins=* --user-data-dir=<scratch>
   --window-size=1500,950 --no-first-run --no-default-browser-check --disable-background-timer-throttling
   --disable-renderer-backgrounding --hide-scrollbars about:blank`。若遇到 crashpad `OpenProcess` 拒绝访问，
   是当前 DSH/Windows 执行沙箱限制，需在允许的权限下跑无头 Chrome；不要把失败当成代码 bug。
3. Python `requests.Session().trust_env=False` 访问 `http://127.0.0.1:<debug_port>/json/list`；
   `websocket.create_connection(ws_url, suppress_origin=True, http_no_proxy=["127.0.0.1","localhost"])`。
   发 `Page.navigate` 后轮询 `document.readyState === 'complete'` 和 `document.querySelectorAll('.grid figure').length`。
4. 关键断言：
   - `.grid figure .shot` 数量 == 图片数，`.grid a[href]` == 0，所有 `a[href]` == 0（去掉左下角链接预览）。
   - 空初始无 `.hov`；`Input.dispatchMouseEvent mouseMoved` 到卡片中心后 `figure.hov` 出现、`.thumb` 的
     `backgroundSize` 变为约 `109% 109%`，`figure`/`.thumb` 的 computed transform 保持 `none`。
   - 滚轮 `mouseWheel` 后 50ms 内 `.hov` 数量为 0；停 300ms 后指针下的卡片恢复 `.hov`（指针在网格内时）。
   - 点击 `.shot` 打开 `#lb.on`；`#lbLib` 文案与当前卡片 `.libbtn.on` 一致（`▤ 已在轮放库中` / `▤ 加入轮放库`）；
     加入/移出后卡片图标在 `✓`/`▤` 之间切换。`html.modal-open` 在灯箱/面板/确认框打开时为真，关闭后复位。
   - 顶部筛选树 `#pickBtn` 点击后 `.open`、`aria-expanded=true`；选择分类后 `#stat.filtered` 出现且计数正确；
     隐藏卡片的 `.thumb._thumbOn` 最终被释放，可见近处卡片恢复。
   - 1024px 宽下 `document.documentElement.scrollWidth <= innerWidth`，顶栏和面板按钮不溢出。
   - 英文切换后 `.cap-sub` 不出现中文与英文纯度拼接（如 `sfw全年龄`）。
5. 性能采样：`Performance.enable` → 记录 `getMetrics`；连续 `Input.dispatchMouseEvent mouseMoved` 走过视野内所有
   可见卡片（约 130–460 次），同时记录每次 CDP 鼠标 ack 延迟、页内 rAF 帧间隔和 `longtask`。`LayoutCount` 增量应为 0；
   悬停 ack p95 目标 <30ms、无 50ms+ 帧；否则即使没有 layout，也可能被过渡重绘拖慢。滚动采样：从顶部连续 35 次
   `mouseWheel deltaY=700`，再对比 `LayoutDuration`/`LayoutCount`。
6. 文字/按钮回归可用页面内 `Runtime.evaluate`：`document.getElementById(...).click()` 触发真实事件处理器，
   但物理 `Input.dispatchMouseEvent` 才能验证 CSS `:hover` / JS mousemove 路径；需要截图就 `Page.captureScreenshot`。
   页面关闭前若打开的是活服务，务必事先覆盖 `navigator.sendBeacon`（见 SKILL.md）。

### 瀑布流 / 开局性能回归

- 无头 Chrome 1500×950 打开真实内置页，前 3 秒每 ~50ms 发一次 `Input.dispatchMouseEvent mouseMoved`，同时
  `PerformanceObserver(longtask)` + `requestAnimationFrame` 记帧间隔 + `Performance.getMetrics`。合格线（本机参考）：
  Long Tasks 0、帧 p95 17ms / max <50ms、悬停 LayoutCount 增量 0；实测优化后 FCP 132ms、ack p99 31ms /
  max 64ms（旧版 FCP 464ms、长任务 301ms、ack p99 109ms / max 367ms）。
- 揭示完后 `document.querySelectorAll('.grid figure.defer').length==0`；按 `left+scrollX` 分列，列数 5 @1500px /
  3 @1100px，同列相邻卡 `gap` 全为 16（容差 0.5px）、无重叠，`figure` 实际高度与 inline height 误差 <0.1px，
  `grid.style.height` ≈ 最高列底部。`h1.innerText` 在中文下为 `默认图库`，本地图库为各自别名（如 `纲手`）。
- 物理鼠标悬停一张卡：`figure.hov` 唯一、`background-size:109% 109%`、`heart/libbtn/kill` 已创建且 CSS opacity 过渡；
  此时 `.grid figure button` 数量远小于 1951*3（只给已加载/悬停/聚焦的卡建）。物理点击 heart/libbtn 验证委托事件：
  收藏/取消（确认框）、入库/移出（确认框）计数与 `app_state.json` 同步；点击 `.shot` 开灯箱且原图加载。
- 滚动到中部/底部后视口内卡片必须有 `.thumb` 背景图且有按钮；`apply()` 选 `anime` 后只剩 2 张且边距/列数正确，
  点「全部」恢复 1951 张。改变 viewport 宽度触发 120ms resize 重排，列数/右边距正确、无重叠、无 `window` error。

### 本地图库 UI 回归

- 入口 `#srcBtn` → `#sources`（`#srcClose`、`#srcList .srcrow[data-lib]`、`#srcForm/#srcPath/#srcName/#srcAddBtn`、
  `#srcStatus`）；动态行按钮为 Open（`.primary`）/Rescan /Remove（`.remove`），确认框复用 `#cf`。
- 本地图库面板打开时点 Remove 的确认框必须显示在面板**上面**并真实可点：`#cf z-index:400` > `#toast:320` > `#sources:210`。
  回归要检查 `document.elementFromPoint(cfOk 中心).closest('#cfOk')` 为真、确认期间 `location.pathname` 不变；
  取消后 `#sources` 仍打开、图库数不变；确认后才移除/切回默认。按钮用真实鼠标坐标点，不要只调用 JS `.click()`（会绕过遮挡）。
- 添加测试：在默认页点 `#srcBtn`，设置 `#srcPath.value=<本地文件夹>`、`#srcName.value=...` 后调用
  `srcForm.requestSubmit()`；等待 `location.pathname` 变为 `/local/lib-.../wall.html` 且 `document.readyState==='complete'`。
  验证 `window.__SERVE__.library` 是新 id、`.grid figure` 数量正确、`a[href]` 为 0、树含各子目录分类及 `根目录`。
- 文件夹图标 `#srcPickBtn`：在隔离服务器把 `ws.pick_folder` 换成可控桩，验证取消（原路径不变、状态清空、按钮恢复）、
  抛错（显示 `srcPickFail` 中文/英文且按钮恢复）、返回路径（只填入 `#srcPath`、不自动 POST add、状态 `srcPicked`），
  再点 `#srcAddBtn` 才登记并跳转。真实对话框另用独立进程调用 `wall_serve.pick_folder(initial)`，确认对话框标题/按钮
  本地化、初始目录生效、选中后拿到绝对路径；不要在真实图库上自动提交测试目录。
- 切换/重扫会触发整页跳转；`Runtime.evaluate` 可能抛 “Execution context was destroyed”，轮询要 catch 后重试。
  用 `window.__beforeReload=1` 之类标记确认页面真的重载了；切换回来后验证 `/api/state`（默认）与 `/api/state?lib=<id>`
  的 favorites/slides 互不影响，且服务仍在（说明 `leavingForLibrary` 生效，没有发 quit）。
- 删除图库前先用 `api('/api/libraries/remove')` 验证「运行中拒绝」；在页面上确认 `#cfOk` 后只有列表少一行，原文件夹与图片仍在。
  文件系统临时测试只操作 `_scratch` 中的硬链接/合成图库，绝不指向用户真实收藏或 `app_state.json`。
- 公共列表回归：在默认库收藏/加入轮放的图，切到本地库应显示相同计数，反之亦然；收藏夹/轮放库面板里来自别的库的缩略图
  必须用 `/local/<id>/...` 加载成功。从默认库页面打开本地收藏的灯箱并设壁纸/删除时，请求 body 的 `lib` 必须是条目来源库，
  模拟的 `set_wallpaper` 路径应落在本地根；删本地挂载库后全局计数同步减少且源文件仍在。`/api/fav|slides` 的同一文件名
  在默认库与本地库必须按 `(lib,href)` 当成两个不同条目共存。只点一次 `#playBtn` 只能发一次 start 请求。
- 模板升级回归：把本地图库缓存 `wall.html` 换成无 `wall-template` 指纹的旧模板（例如 `img.src = item.thumb || item.href`
  的版本），`_local_index_stale(ctx)` 必须为真，首次 GET `/local/<id>/wall.html` 必须重建并带新指纹。随后无头 Chrome 打开
  本地库页面点 `#favBtn`，`#favGrid img` 里内置与本地条目全部 `complete && naturalWidth > 0`：内置条目的 `src` 以 `/anime...`
  这类根路径开头，本地条目才带 `/local/<id>/`；点第一张内置收藏，`#lbImg` 也必须加载成功。反向从默认页打开收藏夹同理。
- “✕ / 删除”回归：按钮/标题/确认框/成功 toast 都应说明移入 Windows 回收站、可从回收站还原（不能再说彻底删除/不可恢复/
  移入收藏夹）。测试服务器把 `ws.recycle_file` mock 成移动到临时 fake 回收站目录：确认后原路径与 `_thumbs` 缓存消失、
  fake 回收站里有文件、网格卡片消失、公共 FAV/slides 对应条目被摘除；mock 抛错时 UI 显示“移入回收站失败”且卡片/文件/
  收藏状态不变。真实 `recycle_file` 用一次性临时文件验证 `SHQueryRecycleBinW` 的计数/大小增加且原路径消失。
- 实机回归先核对活后端：`GET /api/state?lib=default` 必须含 `libraries`；否则浏览器虽显示新面板，添加时会收到旧后端的
  `{"error":"not found"}`。这是进程问题，不是路径校验失败，也不要改 UI 去“修”路径。前端 `srcErr()` 应显示
  `srcNeedRestart`（“请关闭并重新打开 run-serve.exe，然后刷新页面”）；处理见 SKILL.md 的旧后端排障。

## README GIF 与社交预览

- 当前素材：
  - `docs/demo.gif`：**780×449、约 2.4 MB、~15 s、6 fps、64 色**，由仅含 **28 张 SFW 图片** 的临时示例图库录制
    （20 张 `anime_girl/全年龄/...` + 8 张 `anime/全年龄/...`，全部硬链接自本机全年龄目录；不含账号、个人路径）。
    分镜：网格悬停放大 → 打开灯箱 → 收藏 + 加入轮放库 → 收藏夹 → 轮放库 → 打开筛选树选 `anime` → 筛选后悬停。
  - `docs/social-preview.png`：**1280×640**，左侧英文标题/特性列表，右侧为演示图库截图（无鼠标指针），底部仓库地址。
    GitHub 仓库的 Social preview 需在 Settings 手动上传此 PNG；没有可用的代码化设置方式。
- 重录原则：只选 SFW，不出现本机路径/用户名/收藏夹里的私人图；GIF 控制在 5MB 内（越大 GitHub 加载越慢）。
  手工可用 `tools/record_gif.py`（全屏抓帧，Ctrl+C 结束）；自动化可以用 CDP 截帧 + Pillow 绘制指针和点击波纹，
  采样帧建共享调色板、去重相同帧、`disposal=1`、Floyd 抖动，实测 780 宽 64 色约 2.4MB。避免 96+ 色和大尺寸+
  长时长导致体积暴涨（旧录制 880×507/8fps/96 色曾到 23MB）。
- 社交卡片制作：Pillow + 系统 `seguisb.ttf`/`segoeuib.ttf`/`segoeui.ttf`；左侧文字与右侧圆角截图要留足间距，
  标题宽度必须小于截图左边界（用 `textlength` 量）。字体和生成脚本是临时件，不随仓库提交；提交的只有 PNG/GIF
  与 README 引用。演示素材更新后同步更新 `README.md`、`README.zh-CN.md` 的引用说明和 `docs/PROMO.md` 的素材说明。
