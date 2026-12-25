# 爬虫交接摘要

三个独立爬虫，互不依赖，各自配置写在文件顶部的 `Config` / 常量区。
共同点：都是「配置写在代码里、改完直接跑」，没有命令行参数。

> 2026-12-13 结构调整：仓库根目录改名 **spider**（原 `test`），`src/test/` 这层去掉，
> 现在是 `src/wallhaven|danbooru|bilibili`；`common/` 挪到了 `src/wallhaven/common/`。
> **构建脚本移到 `tools/`**（不进包）：`build_dist.py` 打包、`build_manual.py` 出说明书，
> 项目根 = `Path(__file__).parents[1]`；便携运行时从 `.venv/pyvenv.cfg` 的 `home=` 推出来
> （不再写死某个用户目录），也可用 `WDLD_RUNTIME` 覆盖。

```
src/
├─ wallhaven/          动漫壁纸（Wallhaven）
│  ├─ wallpaper.py     主爬虫
│  ├─ wallhaven_login.py  浏览器登录 + 抓 API Key
│  ├─ wall_serve.py    本地看图服务（设壁纸 / 收藏 / 轮放 / 删图）
│  ├─ build_index.py   索引页（分类 → 分级 → 比例 → 分辨率 四级筛选）
│  ├─ reorganize.py    存量重排
│  ├─ reclassify_purity.py  老图补分级目录
│  ├─ set_slideshow.ps1  轮放用的幻灯片脚本
│  ├─ common/          公用件：jsonc（剥 JSON 注释）/ cdp / gallery
│  ├─ apikey.txt       API Key（自动生成，不入库）
│  ├─ auth.json        登录态 cookie（自动生成，不入库）
│  ├─ .downloaded.txt  去重库
│  └─ wallpaper/       输出
│     └─ wall.html     ★ 索引页
├─ danbooru/           图片（Danbooru）
│  ├─ fetch.py         主爬虫
│  ├─ fetch.ps1        PowerShell 版（旧，无过滤/无档案）
│  └─ pics/            输出
├─ bilibili/           视频评论（B站）
│  └─ bili_comments.py 主爬虫
└─ HANDOFF.md          本文件

tools/                 构建脚本，不进包（src/ 下的东西会被原样复制进 zip）
├─ build_dist.py       打包：一条命令同时出轻量版和免安装版
└─ build_manual.py     生成 使用说明.md / _manual.html
```

索引页**每个分类目录各一份，只收自己目录的图**：

| 页面 | 张数 |
|---|---|
| `wallhaven/wallpaper/wall.html` | 433（含 anime_girl / all / _unassigned / anime / anime_landscape） |
| `danbooru/pics/uncensored_score_200/wall.html` | 1500 |
| `danbooru/pics/completely_nude_orderscore/wall.html` | 300 |
| `danbooru/pics/completely_nude_uncensored/wall.html` | 98 |

刷新：

```powershell
uv run python src\wallhaven\build_index.py                              # wallhaven 那份
uv run python src\wallhaven\build_index.py "src\danbooru\pics" --each   # danbooru 三份
```

缺缩略图会自动补。

依赖：`requests`、`Pillow`、`gallery-dl`、`websocket-client`（已在 `pyproject.toml`）。

---

## 一、wallhaven/wallpaper.py

抓 Wallhaven 壁纸，按 `分类 / 比例 / 分辨率` 三层落盘。

### 跑法

```powershell
cd <项目根>
uv run python src\wallhaven\wallpaper.py
```

### 关键配置（`Config` 类，以下为文件里的当前值）

| 字段 | 当前值 | 说明 |
|---|---|---|
| `source` | `"wallhaven-web"` | 见下方「两条通道」 |
| `query` | `"anime girl"` | 关键词。**多词是 AND**，`"anime landscape"` 全站只有个位数 |
| `queries` | `[]` | 多组关键词依次跑，每组落到独立目录 |
| `exclude` | `""` | 排除词，如 `"-monochrome -text"` |
| `colors` | `""` | 颜色过滤，6 位十六进制 |
| `categories` | `"010"` | 010 动漫 / 100 通用 / 001 人物 |
| `purity` | `"100"` | 100 全年龄 / 010 擦边 / 001 NSFW / 111 全开 |
| `ratios` | `"16x9"` | 见「比例」 |
| `atleast` | `"1920x1080"` | 最低分辨率 |
| `sorting` | `"toplist"` | toplist / favorites / random / views / date_added |
| `count` | `10` | 目标张数（多组时是每组的目标） |
| `split_by_ratio` | `True` | 按实际比例分目录 |
| `split_by_resolution` | `True` | 再按分辨率分一层 |
| `split_by_purity` | `"off"` | 分级层：`off` / `search`（按本次搜索的三位码）/ `image`（按每张图自己的分级） |
| `purity_dir_names` | 见源码 | 分级目录名映射，默认 `100/010/110/001/111 → 全年龄/擦边/全年龄+擦边/NSFW/…`、`sfw/sketchy/nsfw → 全年龄/擦边/NSFW` |

### 分级（purity）这一层

- 目录形状：`<查询目录>/<分级>/ratio_16_9/4K/x.jpg`。分级的取值来源：
  - 网页通道：搜索结果页每个 `<figure class="thumb thumb-<id> thumb-sfw|sketchy|nsfw">`
    直接带分级，**不额外发请求**；
  - API 通道：JSON 的 `purity` 字段。
- `search` 模式一次下载只出一个分级目录（例如 110 → `全年龄+擦边`）；
  `image` 模式会按每张图拆到 `全年龄` / `擦边` / `NSFW`。
- **老图补分级**用 `wallhaven/reclassify_purity.py`：文件名里的 `wh_<id>` 是唯一线索，
  回头问站点拿分级（API 优先，401 时退到 `search?q=id:<id>` 网页），结果缓存在
  `wallhaven/purity_cache.json`，可重复跑（幂等，还会把重复嵌套的 `<分级>/<分级>` 压平），
  `--apply` 才真正移动文件，搬空的老目录顺带清掉。
- 索引页对应变成最多四级：分类 → 分级 → 比例 → 分辨率。value 编码靠段数区分有没有分级层：
  `C|cat`、`P|cat|分级`、`R|cat|ratio`、`R|cat|分级|ratio`、`S|cat|ratio|res`、`S|cat|分级|ratio|res`。
  同一分类里既有分级目录、又有直接平铺的老图时，平铺那批自动归到「未知」分级，否则菜单点不中。
| `ratio_merge` | `{"16x10": "16x9"}` | 相近比例合并 |
| `dedup` | `True` | 跨运行、跨目录按作品 ID 去重；**取到 0 张时先看这条** |
| `make_index` | `True` | 抓完自动重建索引页 |
| `make_wall` | `True` | 抓完给本目录补齐 `_thumbs` 缩略图缓存（不生成 html） |
| `index_root` | `wallhaven/wallpaper` | 索引只收这个目录下的图 |
| `index_out` | `wallhaven/wallpaper/wall.html` | 索引输出位置 |

> `count` 现在是 10，只够试跑。要成批抓就调到几百。

### 两条通道：都能拿 NSFW，前提是 key 真的有效

| source | 依赖 | NSFW | 代价 |
|---|---|---|---|
| `wallhaven-web` | `auth.json` 登录态 | 可用 | 每张图多一次请求 |
| `wallhaven` | `apikey.txt` | **可用**（要求有效 key） | 快，一次 JSON 拿一页 |

**2026-12-13 更正：之前写的「API 通道拿不到 NSFW、服务端有 bug」是错的。** 两个真 bug：

1. `wallhaven_login.py` 把页面上的 `_token`（CSRF，40 位）/ 旧 hex key 当成 API Key 存进了
   `apikey.txt` —— 那把 key 打 `/api/v1/search` 直接 401。
2. `make_session()` 用的是 `Authorization: Bearer <key>`，**Wallhaven 不认这个头**：

   ```
   Bearer 头        -> 200，data=[]（等于匿名，NSFW 被过滤）
   ?apikey=<key>    -> 200，24 条 NSFW
   两者都带          -> 200，24 条
   ```

   现在 `make_session()` 把 key 挂成 `session.params["apikey"]`，`fetch_wallhaven` 不用改。

实测（有效 key + 账号已开 NSFW）：`purity=001` → 24 条、`purity=111` → SFW/擦边/NSFW 都在。
所以那道「`source="wallhaven"` + NSFW 就启动报错」的硬拦截已经删了，见 `wallpaper.py` 里
`Config.__post_init__` 的注释。

**key 失效的典型表现**：SFW 正常、NSFW 返回 0 条或 401。先跑
`wallhaven_login.py --key-only` 重新抓，别急着换通道。

`wallpaper.py` 开跑前会先打一次 `/api/v1/settings`（`check_api_key()`）：
key 无效直接 `SystemExit` 并提示「重新抓 key 或改用 wallhaven-web」，
不会让你跑完一整轮才发现全是 0 条。

**API Key 不在 `Config` 里**（以前有过 `api_key: str` 字段，写死过一次真 key，已删）。
统一由 `load_api_key()` 每次运行时从 `wallhaven/apikey.txt` 读；`config.json` 里写
`api_key` 也只会被 `load_user_config()` 警告「没有这个配置项」。这样做的好处是
key 不会被跟着代码一起复制/分发出去。

### 比例

Wallhaven 只认这些写法，表外值会被**静默忽略**（等于没筛），所以配置类里做了校验：

```
横屏  16x9  16x10  21x9  32x9  4x3  5x4  3x2  2x1
竖屏  9x16  10x16  3x4   2x3   1x1
```

- `ratios` 是**搜索参数**，服务端筛
- 目录归属按**实际像素**算，能归并到预设的用预设名，归并不进的按 0.05 取整命名（`ratio_0_70`、`ratio_1_40`）
- `ratio_merge` 把视觉相近的并到一起，默认 16:10 → 16:9（差 11%，靠裁切能消化）

**库存现实**：16:10 全站只有几十张（动漫类约 11 张），16:9 上千张。想抓满就选 16:9。

### 输出与增量

```
wallpaper/<query>/ratio_16_9/4K/wh_xxx_3840x2160.jpg
```

- 缩略图增量：`_thumbs/` 里已存在的复用，只处理新增（`ensure_thumbs()`）
- 分辨率从**文件名**解析（`_宽x高.jpg`），不打开原图
- 分类目录下**不再生成** `wall.html`；所有图统一进 `wallhaven/wallpaper/wall.html` 那一个页面

---

## 二、danbooru/fetch.py

抓 Danbooru 图片，走 `gallery-dl` 子进程。

### 跑法

```powershell
uv run python src\danbooru\fetch.py
```

### 关键配置

| 常量 | 当前值 | 说明 |
|---|---|---|
| `TAGS` | `["uncensored", "score:>200"]` | **最多 2 个**，匿名搜索硬限制 |
| `COUNT` | `500` | 目标张数 |
| `IMAGES_ONLY` | `True` | 跳过 mp4/webm，扫描范围自动放大 3 倍 |
| `PROXY` | `"auto"` | 自动探测代理 |
| `PASSES` | `3` | 整轮重试 |

### 必须知道的限制

**匿名只能 2 个 tag。** 第 3 个开始服务端返回 422，脚本会自动截断并警告。
所以 `order:score` 这类排序标签也要占名额，不能和内容 tag + 过滤 tag 同时用。

**文件名不能含 `<>:"/\|?*`。** `score:>200` 这种 tag 会拼进目录名，脚本里
`safe_dirname()` 会把非法字符换成下划线（`order_favcount_score_200`）。

### 输出

```
pics/<tag组合>/wh或danbooru_<id>_<宽>x<高>.jpg
```

靠 `gallery-dl` 的 archive 做增量，已下过的帖子秒跳过。

---

## 三、bilibili/bili_comments.py

抓 B 站视频评论。

### 跑法

```powershell
uv run python src\bilibili\bili_comments.py
```

### 关键配置

| 字段 | 默认 | 说明 |
|---|---|---|
| `video` | `"BV1GJ411x7h7"` | BV 号 / av 号 / 完整链接 |
| `max_main_comments` | `20` | 主评论目标条数 |
| `mode` | `3` | 3=热度 2=时间 |
| `include_sub` | `False` | 是否抓楼中楼 |
| `sleep` | `1.2` | 间隔，低于 0.8 容易吃 412 |
| `cookie` | `""` | 被风控时填 SESSDATA |

### 接口现状（重要）

B 站评论接口有三代，选错就拿不到数据：

| 接口 | 状态 |
|---|---|
| `/x/v2/reply` | 老接口。匿名只给置顶 3 条，`pn=2` 直接空，`ps` 超 20 报 -400 |
| `/x/v2/reply/wbi/main` | 需要 wbi 签名，裸调 -403 |
| **`/x/v2/reply/main`** | **本脚本用的**。匿名可用，靠 `cursor.next` 翻页 |

### 反爬机制

| 错误码 | 含义 |
|---|---|
| -412 | 请求被拦截（IP 频率过高） |
| -352 | 风控校验失败（缺设备指纹） |
| -509 | 请求过于频繁 |
| -403 | 访问权限不足（需 wbi 签名） |

**关键反直觉发现：不要带 `buvid3`。**

```
无任何 cookie     第1页 20 条   翻页正常
带 buvid3 + b_nut  第1页 3 条    is_end=True，之后全空
```

B 站对「有设备指纹但无登录态」的请求走降级分支，只放置顶和热评；
对完全无状态的调用反而返回完整数据。所以脚本保持干净会话，只有填了 `cookie` 才带。

### 输出

CSV（`utf-8-sig`，Excel 直接打开不乱码），字段：
`rpid / page / is_sub / user / mid / time / like / reply_count / content`

---

## 四、辅助脚本

### wallhaven/wallhaven_login.py

浏览器登录 Wallhaven 并抓 API Key / 登录态。

```powershell
uv run python src\wallhaven\wallhaven_login.py            # 已登录就直接抓 key；没登录就登录
uv run python src\wallhaven\wallhaven_login.py --register # 注册
uv run python src\wallhaven\wallhaven_login.py --key-only # 只抓 key，不负责登录
uv run python src\wallhaven\wallhaven_login.py --keep-open# 抓完不关浏览器
```

**主流程（2026-12-13 重排）**：不再一上来就打开 `/login`（已登录时它会被重定向，
`input[name=username]` 永远等不到，于是干等 60 秒才失败——用户看到的「卡住」）。现在是：

1. 先 `goto` **账号设置页**，能直接读出 key 就说明已经登录 → 立刻抓 key、校验、关浏览器
   （实测 4.5 秒）；
2. 被踢到 `/login` 才算没登录：Config 里有账号密码就自动填表提交，没有就打印提示 +
   打开登录页等你手动登录（每 15 秒报一次进度），登录成功后自动继续；
3. 抓不到 key 时打印页面标题 + URL + 候选值，明确告诉你卡在哪。
4. 默认抓完**立刻关浏览器**（以前固定 `sleep(8)`，看着像挂住）。

**用的是 Chrome DevTools Protocol，不是 Playwright/Selenium。**
后两者的驱动是 Node 子进程，在受限环境里会 `EPERM` 起不来。

产物：`auth.json`（cookie）、`apikey.txt`（API Key）。
`auth.json` 过期后 web 通道的 NSFW 会静默变空，重跑一次即可。

**抓 key 这段踩过两个坑（2026-12-13 修）**：

- 账号页的结构是 `<h3>API Key</h3> … <p><input readonly value="32位base62"></p>`。
  key **不是十六进制**（`Ab12Cd34Ef…`），老代码按 `[0-9a-f]{32}` 匹配永远匹配不上；
  而且这页还有一个 `<input name="_token">` 的 **40 位 CSRF token**，长度同样落在
  24~64 的候选区间里，按「谁先出现」挑就会把 CSRF 存成 key。
  现在的 `JS_FIND_KEY` 是顺着「API Key」标题去找它后面第一个 `input`，
  并把 `_token` 的值单独带回来排除；抓完还会拿 `/api/v1/settings` **在线校验**
  （200 才算成功并打印 `purity=…`，401 直接提示去 Regenerate）。
- 页面可能还在 Cloudflare 验证里，所以改成 `wait_api_key()` 轮询等 key 出现，
  而不是 `goto` 之后 `sleep(1)` 就取。

**`.wallhaven_profile/` 是什么**：这是 `wallhaven_login.py` 启动 Chrome 时给的
`--user-data-dir`（见 `Config.profile_dir`），一个独立的浏览器用户数据目录，约 **152 MB**。
里面是 Chrome 自己的东西：Cookies/Login Data（登录态）、Cache、History、
还有 Chrome 自动下载的组件（`optimization_guide_model_store` 40 MB、`Safe Browsing` 17.6 MB、
`BrowserMetrics` 12 MB…）。

- **不影响索引页，也不影响爬虫。** `build_index.py` 和 `ensure_thumbs()` 一律跳过
  以 `.` 开头的目录，所以它不会混进索引、也不会被当成壁纸。
- 爬虫实际读的是 `auth.json` 里的 cookie，不是这个目录。删掉它图片照常抓。
- 唯一代价：下次跑 `wallhaven_login.py --register` / 登录时要重新输一遍账号密码。
  想省这 152 MB 就直接删目录，已经在 `.gitignore` 里，不用担心被提交。

### wallhaven/build_index.py —— 索引页

```powershell
uv run python src\wallhaven\build_index.py                      # 默认只扫 wallpaper/，433 张
uv run python src\wallhaven\build_index.py "目录" -o 路径         # 指定范围 / 输出
uv run python src\wallhaven\build_index.py "src\danbooru\pics" --each   # 每个分类各一份
```

**一个下拉框，里面是树**，层级「分类 → 比例 → 分辨率」：

```
全部 (433)
anime_girl 288  ›
　ratio_16_9 104  ›
　　1080p 23
　　1440p 16
　　4K 57
　…
```

**子项默认收起，点父项右侧的 `›` 才往右弹出一层。** 这是自绘的按钮 + 菜单链，
不是原生 `<select>`——`<option>` 既放不下可点击的箭头，也没法向右飞出。

行的交互分两块，别改混了：

| 点哪里 | 效果 |
|---|---|
| 行右侧 `›`，或**行尾 70px 内的任意位置** | 在**右侧**弹出下一级菜单；**再点同一行就收起这一支**（toggle，箭头会转成 ▾） |
| 行里的文字（左侧部分） | 选中这一级过滤，菜单全收起，按钮文字变成选中项 |
| 按钮 / 空白处 / `Esc` | 开合整个菜单；点空白和 Esc 是收起 |

热区是刻意放大的，别再调小：箭头本身是 **46×38 的方块**（行高 44 = 38 + 上下 padding 各 3），另有
`e.clientX > rowRect.right - 70` 这条兜底——行尾整段空白都算展开。
最初版本箭头只有 12px 宽，实际点不中。

实现要点：

- 每层菜单是独立 `div.menu`，`position:absolute` 相对 `.pick` 定位，紧贴父行的右侧；
  右侧放不下时自动翻到父行左边（`openAt()` 里那段 `window.innerWidth` 判断）。
- 状态只有三个变量：`stack`（已打开的菜单元素）、`path`（每层展开了哪个父项）、`sel`（选中值）。
  改交互时先理清这三个，别直接去改 DOM。
- **点下拉只列「当前层级的子项」，一列，不铺整条链**（`openPanel()` + `openItems()`）：
  - 还没筛（`sel` 为空）→ 列根层：全部 + 各分类
  - 筛到某个分类 → 列它的比例；筛到某个比例 → 列它的分辨率
  - 筛到叶子（分辨率）→ 叶子没有子项，改列**它同层的兄弟项**，这样还能换个分辨率
  - 列出来的项**照样能往右展开**（点 `▸` 或行尾 70px），展开的是那一项的子项
  - 父级关系由内联的 `PARENT` 表（`v -> 父 v`）反推，别再靠解析 `v` 字符串
  历史轨迹：最早「点开永远回根层」→ 改过一版「一次展开整条链」→ 定稿「只列当前层 + 上一层」
  → 现在「只列当前层，退回上一级交给浏览器后退」。**别再往菜单里加「上一层」行**。
- **层级导航与历史**：
  - 顶栏 `◀ [面包屑] ▶` + `♥ 收藏夹 N` + `▤ 轮放库 N` + `▶ 开始轮放 / ■ 停止轮放`；面包屑分隔符是 `›`（21px 亮蓝 `#a9d0f5`）。
  - **箭头要「大 + 亮」**：48×38、23px 加粗、蓝底渐变 + 外发光；灰掉时也留 `opacity:.82`
    （原来的 34×29 / `#2a2a2a` / 灰掉 `.45` 在深色背景上等于看不见，用户提过两次）。
  - **顶栏冻结**：`.bar{position:sticky;top:0;z-index:60}`。真正的坑是 `html,body{height:100%}` ——
    body 只有一屏高，sticky 元素只能在一屏内粘住，往下滚就跟着跑。必须
    `html{height:100%} body{height:auto;min-height:100%}`。
  - 顶栏顺序（2026-12-14 定稿）：`标题 → 筛选下拉框 → 统计 → 收藏夹 → 轮放库 → 开始/停止轮放 → 中/EN`。
    用户要求「轮放库按钮夹在收藏夹和开始轮放中间」，别再挪回去。
  用户先要「箭头紧挨 + 层级在筛选前」，又要「筛选最前 → 层级 → 箭头」，别再换回去。
    `◀` = `parentOf(sel)`（永远只退相邻一层），`▶` = 回到刚才被 `◀` 退出的那一层
    （自己维护的 `fwdStack`，重新选一层就清空）。到「全部」时 `◀` 灰、没退过时 `▶` 灰。
  - 面包屑 `全部 › 分类 › 分级 › 比例 › 分辨率`，由 `levelPath()` 沿 `parentOf()` 反推，`renderNav()` 渲染。
  - **浏览器前进/后退是原生行为**（`popstate` 只做 `restore`，不拦截、不改写历史）；
    想要一层一层走用 `◀ / ▶`。曾试过在 `popstate` 里把后退改写成「退一层」，用户要求复原，别再改回去。
  - 开关菜单 / 展开分支不进历史，`choose()` 才 `pushState`。
- **收藏夹 ≠ 轮放列表**（2026-12-14 按用户要求拆开；别再合并回去）：
  - 收藏夹只管收藏；**轮放库**（APP[slides]，POST /api/slides）才是 Windows 幻灯片轮放的列表。
  - 历史：早期有个「加入轮放」独立列表 → 为了简化删掉、轮放直接用收藏夹 → 用户发现「收藏的不一定是想轮的」，
    要求加回独立列表并叫「轮放库」，按钮放收藏夹与开始轮放之间。旧版本升级时（pp_state.json 里没有
    slides 字段）会**一次性把收藏夹搬进轮放库**，保证已经在跑的轮放不会变成空列表。
  - 卡片右上角 `♡`（悬停才显示，收藏过常显）/ 灯箱底部 `♡ 收藏`，点了就是收藏 / 取消收藏；
    顶栏 `♥ 收藏夹 N` 打开**整屏**收藏夹（`#fav` 铺满窗口，不再是居中弹窗）。
  - 收藏夹里点缩略图 = 整屏灯箱（`lbMode='fav'`，左右翻页只在这几张里转）；**灯箱关掉后回到收藏夹**。

  - **灯箱顶部留白 40px**：`#lb{padding:40px 0 64px}`、`#lb img{max-height:calc(100vh - 104px)}`，
    zoomhint 落在留白里，不压图片（用户要求）。
  - **灯箱底部按钮顺序（2026-12-14 定稿）**：`设为壁纸 → 收藏 → 加入轮放库 → 打开位置 → 删除`；
    按钮包在 `.cap .acts` 里绝对居中（`left:50%; transform:translateX(-50%)`），`#lbIdx` 绝对定位在左、
    `max-width:calc(50% - 290px)` 省略号 —— 编号/分辨率文字长短不再带动按钮位置。
  - **双击空白处不能选中图片**：`#lb` 加 `user-select:none`；以前双击会把 `<img>` 选中变蓝。
  - **点空白处不再关灯箱**（只认 ✕ / Esc）—— 用户误触会丢位置。
  - **缩略图内存**：`watchThumbs()` 两个 IntersectionObserver —— 离开 2400px 才换 1px 占位、
    进到 800px 内才恢复（单阈值来回切会闪，必须留缓冲带）；卡片 img 带 `aspect-ratio`，
    否则占位图会把高度压成 1px、滚动时整列重排跳动；关灯箱清 `preload`。1952 张全解码 ≈ 550 MB。
  - **关程序时把 Chrome 也关掉**：`_hook_console_close()` 注册控制台回调（关黑窗 / Ctrl+C），
    `main()` 的 `finally` 里也 `proc.terminate()` —— 只动 `open_app_window()` 起的那个独立 profile 进程。
    Esc 先关灯箱、再关收藏夹 —— 灯箱的 keydown 注册得晚，收藏夹那个监听器要先判 `lb` 是否开着。
  - 面板里 `×` = 取消收藏，立刻从列表消失（重渲染 + 服务端整份写回）。
  - **取消收藏和清空都要确认**：卡片红心 / 灯箱红心 / 面板 `×` / 「清空」都走同一个 `#cf` 确认框
    （文案写明「不会删除本地文件」）。`toggleFav()` 里点已收藏的那张会先 `ask()` 再 splice；
    空列表时「清空」直接 return，不弹框。
  - 存哪儿：`wallhaven/app_state.json`（`favorites` / `interval` / `running` / `port`）。
    **不要退回 localStorage** —— 它按 origin 分（协议+主机+**端口**），每次启动端口一换就等于换站点，
    列表看着就"被清空"了；这就是用户报的那个 bug。`file://` 下没有服务才退回 localStorage（`wall_fav_v1`）。
  - 老版本的 `wall_plan_v1` 会在首次加载时自动搬进收藏夹，搬完不再读写它。
  - 缩略图取卡片自己的 `_thumbs` 地址（`thumbOf()`），别让面板去加载原图（一张十几 MB）。
- **删图（预览图和放大图都能删）**：
  - 入口：预览卡右上角 `✕`（红心左边）+ 灯箱底部「删除」；先弹页面内确认框 `#cf`（不用原生 `confirm`；
    `#cf` 的 Esc 走捕获阶段 + `stopPropagation`，否则会连灯箱一起关掉）。
  - `POST /api/delete`（`wall_serve.py`）：校验路径 → 删原图 → 删同名缩略图 → 删 `_slideshow` 里
    `NNN_原名` 的硬链接 → 从收藏夹里剔掉 → **同步重建索引**（`B.build_index(ROOT, INDEX)`，
    1544 张约 1.3 秒，`INDEX_LOCK` 串行化）→ 返回新的 `favorites` 和剩余张数。
  - 前端收到 ok 后：把那个 `figure` 从 DOM 和 `figures` 数组里摘掉、刷新统计、同步收藏夹；
    灯箱正看着它的话自动跳到下一位，没有了就关灯箱。
  - `_slideshow` 里的副本拒绝直接删（提示先取消收藏再删原图）。
- **双击放大（保留）**：灯箱里双击图片 → `#lb.zoom`（`max-width/height:none`），按住拖动 = `transform: translate()`，
  再双击复原；换图 / 关灯箱都会 `resetZoom()`。
- **灯箱底部四个按钮**：设为壁纸（需服务）/ 打开位置（需服务，`/api/reveal` 调 explorer `/select,`）
  / 删除（需服务，带确认）/ `♡ 收藏`。没有服务时前三个置灰并给 title 提示。
- **灯箱里的图铺满整屏**：`#lb img{max-width:100vw;max-height:calc(100vh - 64px)}`（早期是 94vw/88vh，
  用户要求「全屏展示而不是小窗口」）。双击放大仍是原始像素那一套。
  **底部留 64px 的实心按钮栏**（`#lb{padding-bottom:64px}` + `.cap{height:64px;background:#0a0c0f}`）——
  以前是渐变压在图片上，图片紧挨按钮很难看，用户提过。
- **打开页面即洗牌**：`shuffleOnce()` 在 IIFE 最开头打乱 `.grid` 子节点顺序，然后才 `querySelectorAll('figure')`。
  **只在加载时洗一次**，切筛选/分类不重排（探针断言：可见项顺序是原顺序的子序列）。
- **轮放只有一种实现：Windows 自带的桌面幻灯片放映**（页面里那个 setInterval 秒表已经删干净）：
  `set_slideshow.ps1`（C# interop 调 `IDesktopWallpaper`：`SetSlideshow` / `SetSlideshowOptions` /
  `SetWallpaper`）把 `_slideshow/` 目录设成幻灯片源，秒数直接传给 `SetSlideshowOptions(1, ms)`。
  服务端 `sync_slideshow()` 把收藏夹**硬链接**进 `<index_root>/_slideshow/`（跨盘自动退回复制），
  启动/停止走 `/api/slideshow`（start/stop），**关掉本程序后轮换继续**（跑在 Explorer 里）。
  - **`_slideshow` 必须进 `SKIP_DIRS`**：它以下划线开头但不在 `_thumbs/_videos` 名单里，
    漏掉就会作为第 6 个分类混进索引（轮放 5 张 → 索引多 5 张重复图，实测踩过）。
  - 轮放状态**别读注册表**：静态壁纸也会落到 `TranscodedWallpaper`，那个判据会把「单张壁纸」
    误判成「幻灯片在跑」。现在只在 start / stop / 手动设壁纸三处改 `APP["running"]`，写进 `app_state.json`，
    重开程序也认（Explorer 那边可能还在跑，账要跟得上）。
  - **手动设壁纸会顶掉幻灯片**（用户认可这个行为）：`/api/wallpaper` 成功后把 `running` 置 False，
    响应里带 `stopped_slideshow`，页面据此把顶栏按钮变回 `▶ 开始轮放` 并提示「轮放已停止」。
  - **PS 脚本必须纯 ASCII**：PowerShell 5.1 按 ANSI 读无 BOM 文件，中文会破坏引号导致整个脚本语法错误。
  - **轮放脚本不要用 `Add-Type -TypeDefinition`**：在普通非提权进程（`pythonw.exe` / `run-serve.exe`
    拉起的 `powershell` 子进程）里，CodeDom 的 `TempFileCollection` 建带 ACL 的临时目录会抛
    `Win32Exception 0x80004005`（“A required privilege is not held by the client”），界面只看到
    “启动失败”，Windows 幻灯片根本没被调用。现在用系统 `csc.exe` 把内嵌 C# 编译到
    `%TEMP%\wallhaven_slideshow_<guid>`，再按字节 `Assembly.Load`（映射盘/网络位置也能加载）并清理目录；
    `_run_ps` 读原始字节按 UTF-8 → OEM/MBCS 解码，中文错误不再乱码。
- 之前自建的 `Rotator` 线程已删除（用户明确要求用系统能力）。
- UI 换成深色渐变 + 卡片圆角/悬停微移，按钮改成胶囊形；说明书同步精简到 3 页（只讲登录取 token / 看图 / 常见问题）。
- **设为锁屏整条链路已移除**：`set_lockscreen.ps1` 删了，`wall_serve.py` 里的 `/api/lockscreen`
  与 `set_lock_screen()` 一起删了。Win11 本来就拒绝非受信任程序改锁屏，别再想着加回来。
- **轮放间隔可设置**：轮放库面板右上角「每 __ 秒」，**1～86400**（24 小时，服务端也按这个夹紧）；
  `change` / `blur` / 回车三处都调 `applyInterval()` —— 没在跑就只存起来，**正在跑就按新秒数重新下发
  `/api/slideshow start`**，改完立刻生效。输入不合法（空、0、超过 86400）退回上一次算数的值（`lastSec`），
  不会偷偷变成 5。另存一份 localStorage（`wall_fav_sec_v1`）给 `file://` 兜底。默认 5 秒。
- **点 × 要彻底关掉程序**（两条路，缺一不可）：
  1. 页面 `beforeunload` → `navigator.sendBeacon('/api/quit?t=<token>')`；服务端延时 0.9 秒再退，
     这期间又来了 `GET /`（就是按了 F5）就取消退出。
  2. 服务端起 Chrome 时留着 `Popen`，`watch_client()` 里 `proc.wait()` 返回就 `shutdown`。
     启动 3 秒内就退出的进程判定为「交给了已有 Chrome 实例」，不退服务。
  实测：`CloseMainWindow()`（等于点 ×）后 python 进程确实退出，两条路都触发一次。
- **端口复用**：上次的端口写进 `app_state.json`，下次启动先试它 —— origin 稳定，hash/缓存/收藏都更稳。
- 复制图片 / 复制路径 / 打开所在文件夹这些右键专属功能随菜单一起删了。
  **坑**：`osPath()` 里生成 Windows 反斜杠不能写 `'\\'` —— `build_index.py` 的 `Template("""…""")`
  会先吃掉一层转义，生成出来的 JS 变成 `'\'` 直接 SyntaxError（整个页面 JS 挂掉，表现为菜单/灯箱全没反应）。
  现在用 `String.fromCharCode(92)` 拼。
- **设壁纸服务**：`wallhaven/wall_serve.py`（打包版通过 `run-serve.exe` 以 pythonw 启动，无黑窗口）—— 只监听 127.0.0.1，随机 token 注入页面，
  `/api/wallpaper` 调 `SystemParametersInfoW`，`/api/reveal` 定位文件；路径必须落在图库目录内。
  其余接口：`GET /api/state`（收藏夹 + 轮放库 + 间隔 + 轮放状态）、`POST /api/fav` / `POST /api/slides`
  （整份列表写回，服务端会去重并丢掉不存在的路径）、`POST /api/interval`、`POST /api/reveal`、`POST /api/delete`（删本地文件 + 重建索引）、
  `/api/slideshow`（start/stop）、`/api/quit`（sendBeacon 用，token 走查询串）。
  页面只有从 `http://127.0.0.1:PORT` 打开时「设为壁纸 / 打开位置 / 轮放 / 收藏持久化」才可用（`SERVE` 非空）。
- 状态同时写进 URL hash（只剩 `#s=<选中值>`，`p=` 那套已删），刷新 / 从别处回来能恢复层级；
  实测 `file://` 与 HTTP 下 `pushState` 都可用。
  **点图看大图再退回来时靠它恢复层级**；另外图片链接是 `target="_blank"`，
  默认行为是开新标签，索引页根本不卸载，层级自然还在。
  **后退停在某一级时菜单是收起的**（`restore()` 里先 `closeAll()`）——以前会把菜单状态也还原，
  看着就像「后退等于点了一下下拉框」。
- 根菜单第一项固定是「全部」，用来把筛选清回全量。
- 叶子节点（分辨率）没有 `›`，点了就是选中。

**看大图是页内灯箱（`#lb`），不再新开标签：**

- 点缩略图 → 全屏黑底看原图；左右 `‹ ›` 翻页，`← →` 键盘翻，`Esc` / `×` / 点图外空白关闭，
  首尾回环。
- **翻页范围 = 当前筛选下可见的 `figure`**（`shownFigures()` 现算），所以筛到 `ratio_16_9`
  之后翻的就是那 104 张，不会串到全量；**从收藏夹点进去时范围换成收藏夹本身**（`lbMode='fav'`）。
- 左右按钮默认 `opacity:0`，鼠标进灯箱才显形（CSS `#lb:hover` + JS 加的 `.navon` 两条都留，
  为了触屏也能触发）。用户明确要求「放上去才显示」，**别改成常显**。
- Ctrl / Cmd / Shift / 中键点缩略图仍走浏览器默认（新标签打开原图），灯箱只接管普通左键。
- 灯箱显示的是**原图**（`a[href]`），不是缩略图；会顺带预取前后各一张。
- 见 [参考图] （开发截图，未入库）（悬停态的截图）。

value 编码成 `C|分类` / `R|分类|比例` / `S|分类|比例|分辨率`，JS 按段比对
`figure` 的 `data-cat / data-ratio / data-res`。整棵树以 JSON 内联在页面里
（`window.__TREE__`），改交互不用碰 Python 那边。

几个必须知道的点：

- 扫描范围由 `Config.index_root` 决定，**默认就是 `wallhaven/wallpaper`**，不跨到 danbooru。
- 输出 `wallhaven/wallpaper/wall.html`（`Config.index_out`）。
- `--each` 会为扫描根下每个分类目录各生成一份 `wall.html`（只含本目录的图）。
  danbooru 那三份就是这么来的：`build_index.py "src\danbooru\pics" --each`。
- **分类层只有 `--each` 页面才省**（`build_index(..., per_category=True)`）：那种页面本身
  就是某个分类的 `wall.html`，再套一层自己没意义。**正常汇总页永远保留分类层，哪怕只有
  一个分类** —— v0.4.8 以前是「只有一个分类就省掉」，结果刚下完第一批图的机器上（只有
  `anime_girl` 一个分类）下拉框直接少了第一档，等用户换个关键词下第二批，菜单突然多一层，
  界面跳变。发布版和开发版表现不一致就是这么来的。
- `build_index(root)` 不传 `out` 时**写到 `root/wall.html`**（以前一律写 `Config.index_out`，
  `build_index.py 某个目录` 会把主索引覆盖掉）。不带参数时 root 就是 `index_root`，行为不变。
- 页面里的路径用 `_rel()` 算，**跨盘符退回绝对路径**：`os.path.relpath` 在 Windows 上
  遇到不同盘直接 `ValueError`，把 `-o` 指到另一个盘符的路径会崩。
- 布局用 **CSS 多列瀑布流**（`columns:240px`），不是 grid：比例差得远的图混在一起时，
  grid 会被同一行最高的卡片撑出行高、在矮图下面留一大块空白；瀑布流按卡片自身高度堆叠，
  窗口宽度变化时列数自己重排。改这段 CSS 别退回 grid。
- 页面里的相对路径是相对 **html 自身目录** 算的，不是相对扫描根。索引挪位置了就要重跑，
  手改路径必断。
- 缩略图缺的会当场补（复用 `wallpaper.ensure_thumbs`，与壁纸墙同一套命名规则），
  已存在就秒过。wallpaper 目录 433 张全量重建约 30 秒，之后增量 0.6 秒。
- 「分类」的判定**不看 `_thumbs` 是否还在**，而是往上跳过 `ratio_*` 和分辨率层，
  取再上一层目录名 —— 清缓存不会把分类塌成一个。

### wallhaven/reorganize.py

把已有图片按「比例 / 分辨率」重排。

```powershell
uv run python src\wallhaven\reorganize.py "目录" --dry-run
uv run python src\wallhaven\reorganize.py "目录" --rebuild --min-group 5
```

- `--dry-run` 只打印计划
- `--min-group N` 把少于 N 张的比例目录并入 `ratio_other`，避免碎桶
- `--rebuild` 清旧缩略图、重画缩略图、重建索引页

**注意**：传单个图片集合，别传父目录。曾经对 `wallpaper/` 整体跑过一次，
把三个 query 目录拍平了——靠各目录残留的 `_thumbs` 反查才恢复。

---

## 五、踩过的坑（改代码前先看）

1. **缩略图枚举漏过 `.gif`** —— 300 个文件只枚举到 291 个，缩略图数对不上。
2. **Pillow 的 `DecompressionBomb`** —— 7680x4800 的图被判成攻击拒绝打开，已把 `MAX_IMAGE_PIXELS` 放宽到 4 亿。
3. **缩略图名双扩展名** —— `rel.replace("/","_") + ".jpg"` 对 `xxx.jpg` 生成 `xxx.jpg.jpg`，已先剥原扩展名。
4. **浏览器 profile 混进索引** —— `.wallhaven_profile` 里 173 张扩展图标被当壁纸扫进来，现在以 `.` 开头的目录一律跳过。
5. **`<select>` 的 value 不存在时被浏览器重置** —— 父目录不在选项里，筛选看似失效。
6. **Wallhaven 的 `ratios` 参数表外值静默忽略** —— 不报错，直接返回全量。
7. **中文输出乱码** —— Windows 控制台默认 GBK，脚本里已 `sys.stdout.reconfigure(encoding="utf-8")`。
   注意 `fetch.py` 目前没有这一行，它的输出在 GBK 控制台下仍是乱码。
8. **索引页的相对路径必须相对 html 自身目录算** —— 索引在 `wallpaper/wall.html`，如果按
   扫描根写相对路径，缩略图和大图全是 404。改 `index_out` 后一定要重跑，别手改路径。
9. **「分类」不能靠 `_thumbs` 是否存在来判定** —— 清一次缩略图缓存，`find_collection()`
   就会把所有图塌成一个分类（实测从 8 个变成 1 个）。现在改成往上跳过 `ratio_*` /
   分辨率层，取再上一层目录名。
10. **`build_wall` 已不存在** —— 它以前每个分类目录各写一份 `wall.html`，现在只剩
    `ensure_thumbs()`（只画缩略图）+ `build_index.py`（索引页）。别再按老名字找函数。
11. **`danbooru/pics/completely_nude_orderscore/_videos/` 有 63 个视频、1.26 GB** —— 早期没有
    `IMAGES_ONLY` 过滤时下的，`build_index` / `reorganize` 都会跳过 `_videos`，
    不进索引也不占缩略图。
12. **同一个 IIFE 里不能有同名函数** —— 灯箱的打开函数一度叫 `openAt(f)`，和菜单的
    `openAt(depth, items, anchorRow, parentValue)` 撞名；函数声明提升后**后者覆盖前者**，
    表现是「点下拉框变成显示图片」。现在灯箱那个叫 `openFigureLb()`。
    改这块之前先搜一遍 `function ` 有没有重名，别再交这个学费。
13. **`body{height:100%}` 会让 sticky 顶栏失效** —— 顶栏写 `position:sticky;top:0` 看着对，
    但 body 只有一屏高，粘一屏就跟着滚走了（实测滚到 1400 时顶栏 `top:-733`）。
    必须 `html{height:100%}` + `body{height:auto;min-height:100%}`。
14. **`_slideshow` 漏进 `SKIP_DIRS`** —— 它以下划线开头，但 `skipped()` 只认
    `_thumbs/_videos/.开头`，于是轮放目录会被当成第 6 个分类进索引（轮放几张就多几张重复图）。
    已加入 `SKIP_DIRS`，改扫描逻辑时别把它删了。
15. **给脚本批量改编码别用 PowerShell 5.1** —— `Get-Content -Raw` 按 ANSI(cp936) 读 UTF-8 文件、
    `Set-Content -Encoding utf8` 再写回，整个文件的中文会变成「鐢熸垚」这种乱码且不可逆。
    要批量替换就用 Python 以 `encoding="utf-8"` 读写。
16. **「第一页就获取不到图片」多半是去重库，不是没图** —— `.downloaded.txt` 里已经有那批 ID 时，
    fetcher 会把它们全过滤掉，`items` 为空；旧逻辑打的是「第一页就没有结果 / 筛选条件太窄」，
    完全误导。现在：
    - 两个 fetcher 都如实返回 `skipped`（API 通道以前硬编码返回 0，去重数永远显示 0）；
    - `items` 空但 `skipped>0` → 打「第 N 页: M 张都下过了（去重库），翻下一页」并**继续翻页**；
    - 翻到头会直接说「没有新图了」，并给三条出路：`sorting="random"`（每次结果不同）、
      换关键词 / 放宽筛选、或 `dedup=False`（重新下已有）。
    `sorting="toplist"` + 固定关键词时第一页永远是同一批，第二次跑必然 0 张 —— 这是预期行为。
    容忍度和应对策略由 `config.json` 的 `empty_limit` 控制（默认 15 页）：连续这么多页全是
    已下载 → 自动切 `random` 从头再翻；`random` 也连着这么多页空才收工。库大了往上调。
    另有一条**独立**分支：榜单页数是服务端算的，`has_next=False`（翻到底）时**不经过**
    `empty_limit` 就直接决定切不切 —— 关键词窄 + atleast/ratios 严时 toplist 可能只有
    五六页，翻完立刻切 `random` 是正常现象，别误判成阈值没生效。嫌切得早就把
    `random_fallback` 设成 `false`（只提示然后停），或放宽筛选让榜单变长。
    **根因**：Wallhaven 的榜单默认只看最近 **1 个月**（`topRange=1M`），`q=anime girl` +
    1080p + 16:9 实测只有 143 张 / 6 页；同一个查询 `topRange=1y` 是 1783 张 / 75 页。
    现在 `Config.top_range`（默认 `1y`）会作为 `topRange` 传过去，只对
    `toplist` / `favorites` / `views` 生效，`random` 等排序不传。可选项是
    `1d / 3d / 1w / 1M / 3M / 6M / 1y`，也认 `day / week / month / year` 别名；
    **留空 `""` 或 `null` = 不传参数**，回到站点默认的最近一个月（见 `normalize_top_range`）。
17. **429 是限流** —— 报 `wallhaven web HTTP 429` 时等 10~30 分钟，或把 `sleep` 调大；
    这条提示已经加到抓取失败的 except 里。

---

## 六、分发（打包给别人用）

方案与取舍见 **[PACKAGING.md](../../../PACKAGING.md)**（项目根目录）。已经落地的部分：

- **配置能外置，而且读的时候能吃注释**：`config.json` 四处都认，**包根目录（和 run-*.cmd 同层）优先**，
  其次 `wallhaven/config.json`，再其次 `config.jsonc`（同名不同后缀，见 `config_paths()`）。
  文件按 `utf-8-sig` 读，先过 `strip_json_comments()` 再 `json.loads` —— 所以能写 `#` 行注释
  （`//` 和 `/* */` 也还认，老配置不用改），字符串里的 `//`（比如 `"http://127.0.0.1:7890"`）
  和 `#`（比如 `"#66ccff"`）不会被误删。剥离实现在 **`wallhaven/common/jsonc.py`**
  （`wallpaper.py` 只留一个转出的同名函数给登录脚本用）。
- **包里发的是两份配置（v0.4.8 起）**：
  - `config.json` —— **纯合法 JSON、零注释**，用户拿记事本直接改。标准 JSON（RFC 8259）不允许注释，
    带 `#` 的文件丢给 VS Code / IDEA / 在线校验器会满屏红，报错还是
    `JSONDecodeError: Expecting property name enclosed in double quotes`（不提“注释”两个字，
    用户只会以为文件坏了）。所以**发给别人的那份必须是干净的**：`build_dist.py` 用
    `common.jsonc.to_plain()` 从模板现生成，**绝不用仓库根那份 config.json**（含账号密码）。
  - `config.example.json` —— 带 `#` 注释的参考版，看懂字段用。**注释是中文的**（54 行），
    query 语法、purity/categories 编码、proxy 三种填法、`sorting` 各档取舍、账号字段都写清了。
    v0.4.8 一度翻成英文，0.5.0 改回中文 —— 使用者是中文用户。
  - 想留注释又不想编辑器标红：命名成 `config.jsonc`，`config_paths()` 认，VS Code / IDEA 当 JSONC。
  - 升级覆盖时用户只要不动 `config.json`，自己的配置就不会丢（说明书里写了）。
  `wallpaper.py` 里是 `load_user_config()`，改 `out_root` 时 `index_root` / `index_out`
  自动跟随（相对路径按 config.json 所在目录解析，所以包根的 `"out_root": "wallpaper"`
  会落到 `<包>/wallpaper`）。
  `username` / `password` / `email` 是给 `wallhaven_login.py` 用的：`load_credentials()`
  读同一个文件，填了就不用在浏览器里手输；`load_user_config()` 对这三个键不报警。
  登录脚本还会读 `proxy`，显式地址会通过 `CDP(proxy=...)` 传给 Chrome（`--proxy-server`）。
- **打包脚本**：`<项目根>\tools\build_dist.py`
  - 不带参数，两个包一起出（说明书只在开头生成一次，两个包共用）：
    - `dist/wallhaven-gallery-<ver>.zip`：0.7 MB，对方要自己装 Python
    - `dist/wallhaven-gallery-<ver>-portable.zip`：16 MB，**内置精简 CPython 3.10**，对方不用装 Python
  - **包里的启动脚本**：`run-login.cmd`（登录取 token）、`run-wallhaven.cmd`（下载），
    看图/设壁纸/收藏用 `run-serve.exe`（WinExe 启动器，内部用 pythonw.exe 跑 wall_serve.py，无黑窗口）。
    旧文件名 `run-serve.cmd` 仍保留，只是转调 `run-serve.exe`（双击它时 cmd 会闪一下）。
    轻量版另加 `setup.cmd` 装依赖；便携运行时必须保留 `pythonw.exe`。
    `run-index.cmd` 已删（下载结尾会自动重建索引，用户不用点）、`run-purity.cmd` 删、
    `run-danbooru.cmd` 连同 danbooru 代码一起删（要代理、要另配 tag，小白用不上）。
  - 依赖也砍到 `pillow / requests / websocket-client`（gallery-dl 只为 danbooru 存在，已移出）。
  刻意排除 `apikey.txt` / `auth.json` / `.*_profile/`（浏览器 profile，几十~上百 MB，还带本机登录态）
  / `.downloaded.txt` / `*.log` / 图片。**构建脚本不用再手写了**：它们已经在 `tools/`，
  `copy_tree(SRC/"wallhaven")` 天然复制不到，`SKIP_FILES` 里原来那两行黑名单已删。
- **说明书**：`<项目根>\tools\build_manual.py` 生成 `使用说明.pdf`（A4 **3 页**）
  与 `Manual-ZH.md`，`build_dist.py` 会在打包前自动调用它（`ensure_manuals()`），
  把四份拷进包根目录。**版本号只在 `tools/version.txt` 里写一次** ——
  `build_dist.py:VERSION` 和 `build_manual.py:VER` 都读它，改包版本时只动这一个文件。
  结构（面向完全不懂代码的人）：三步开始 → **登录并获取 Token（重点，含 4 条排错）** →
  **配置 config.json（关键词语法 / 代理 / 账号）** → 看图/收藏/轮放 → 再抓新图 → 常见问题 → 卸载。
  参数表和目录树删了；代理那段给了 auto / 显式地址 / 直连三种写法和常见端口（7890 / 7897 / 10809）。
  PDF 是 HTML → Chrome `--print-to-pdf` 出的；截图 base64 内嵌，离线可看。
- **便携运行时**：不再写死路径 —— `_default_runtime()` 读项目 `.venv\pyvenv.cfg` 里的 `home=`，
  那就是 uv 装的 python-build-standalone（python-build-standalone 没有 `pyvenv.cfg`，可整体搬家，
  路径带空格/中文实测可跑）；环境变量 `WDLD_RUNTIME` 可覆盖。换机器只要 `.venv` 在，打包就能跑。
  装依赖前必须先删 `Lib\EXTERNALLY-MANAGED`（PEP 668），否则 uv/pip 拒绝写入；
  装完再删 Tcl/Tk、测试套件、pip/setuptools、`__pycache__`，59.6 MB → 42.2 MB。
  **别删** `DLLs\libcrypto-1_1-x64.dll`、`libssl-1_1-x64.dll`（`ssl` 用）、`sqlite3.dll`。
- **`.cmd` 编码**：UTF-8 无 BOM + 首行 `chcp 65001`。实测这台机器上 GBK 编码的批处理中文反而乱码，
  别再改回 GBK；Python 侧统一 `-X utf8`，两边编码一致。

还没做的：`pyproject.toml` 里 `test = "test:main"` 仍是空壳，要做 `uv tool install` 得把
`sys.path.insert` + 扁平 `import wallpaper as W` 换成相对导入（见 PACKAGING.md 方案 C）。

## 七、当前存量

| 分类 | 张数 |
|---|---|
| danbooru/pics/uncensored_score_200 | 1500 |
| wallhaven/wallpaper/anime_girl | 1399 |
| wallhaven/wallpaper/all | 100 |
| danbooru/pics/completely_nude_orderscore | 300 |
| danbooru/pics/completely_nude_uncensored | 98 |
| wallhaven/wallpaper/_unassigned | 41 |
| wallhaven/wallpaper/anime | 2 |
| wallhaven/wallpaper/anime_landscape | 2 |

> 数字会随抓取变化，2026-12-13 13:0x 实测：wallhaven 索引 **1544** 张（5 个分类），
> danbooru 1500 / 300 / 98。`_slideshow/` 不进索引也不再算分类。

索引：四份，各自只收本目录的图
| 页面 | 张数 |
|---|---|
| `wallhaven/wallpaper/wall.html` | 1544 |
| `danbooru/pics/uncensored_score_200/wall.html` | 1500 |
| `danbooru/pics/completely_nude_orderscore/wall.html` | 300 |
| `danbooru/pics/completely_nude_uncensored/wall.html` | 98 |

每份都是单个向右弹出的菜单链（点下拉只列当前层级的子项，点 `▸` 往右展开，
退回上一级用浏览器后退）+ 瀑布流缩略图墙 + 页内灯箱（`‹ ›` 翻页，按钮悬停才显示）
+ 卡片右上角收藏心 / 轮放库 ▤ / 删除 ✕ + 整屏收藏夹 + 整屏轮放库 + 顶栏 `♥ 收藏夹 N` / `▤ 轮放库 N` / `▶ 开始轮放`。
缩略图：每个分类目录一个 `_thumbs/`，与图片一一对应
