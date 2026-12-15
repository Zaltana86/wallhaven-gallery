# wallhaven 壁纸爬虫 + 本地图库

![GitHub stars](https://img.shields.io/github/stars/Zaltana86/wallhaven-gallery?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20x64-6c757d?style=flat-square)
![Deps](https://img.shields.io/badge/runtime%20deps-4-2ea44f?style=flat-square)

[English](README.md) · 中文

**[下载最新版 →](https://github.com/Zaltana86/wallhaven-gallery/releases/latest)**
—— Windows x64，解压，双击 `run-wallhaven.cmd`。不用装 Python、不用装依赖、不用配置。

![演示](docs/demo.gif)

按你自己的关键词从 [wallhaven](https://wallhaven.cc) 批量下载壁纸，每张图自动落到自己的位置
—— `anime_girl/全年龄/ratio_16_9/4K/`，按**分级 → 比例 → 分辨率**自动分好，而不是全部堆在一个文件夹里。

下完直接打开内置图库：深色玻璃质感界面、悬停放大、筛选菜单、全屏灯箱、收藏夹、一键交给 Windows 幻灯片轮放、页面上直接删图。

| 为什么用它 | |
|---|---|
| **对方不用装 Python** | 16 MB 免安装包，里面塞了精简过的 CPython，解压双击就能跑 |
| **是真目录，不是数据库** | `<关键词>/<分级>/ratio_x/<分辨率>/`，资源管理器、Everything、任何看图软件都能直接用 |
| **只在本机跑** | 只监听 `127.0.0.1`；没有服务端、没有遥测、不经过我的任何账号 |

| 做什么 | 用哪个 |
|---|---|
| 下载 | `src/wallhaven/wallpaper.py` |
| 看图 / 设壁纸 / 收藏 / 轮放 | `src/wallhaven/wall_serve.py` |
| 登录并获取 token | `src/wallhaven/wallhaven_login.py` |
| 重建索引页 | `src/wallhaven/build_index.py`（下载完会自动跑） |
| 其它爬虫 | `src/danbooru/`（要代理）、`src/bilibili/`（评论） |

## 快速开始

需要 Python 3.10+。

```powershell
# 1. 装依赖
uv sync                              # 或： pip install -r requirements.txt

# 2. 配置：仓库里只有带注释的模板，复制一份成 config.json
copy config.example.json config.json

# 3. 登录一次，拿到 token（成人内容必须）
python src\wallhaven\wallhaven_login.py

# 4. 下载
python src\wallhaven\wallpaper.py

# 5. 看图（本地服务 + 无边框窗口）
python src\wallhaven\wall_serve.py
```

`wall_serve.py` 只监听 `127.0.0.1`，关掉窗口程序就退出。

## 配置：config.json

查找顺序：项目根 `config.json` → `src/wallhaven/config.json` → 同样两个名字的 `config.jsonc`。
相对路径按 config.json 所在目录解析。

两种文件分工：

| 文件 | 内容 | 给谁 |
|---|---|---|
| `config.json` | **纯合法 JSON，无注释** —— 改这个 | 分发包里默认就有一份，记事本直接改 |
| `config.example.json` | 带 `#` 注释的完整模板 —— 看懂字段用 | 仓库根、包里各一份 |

标准 JSON（RFC 8259）不允许注释，`json.loads` 读带 `#` 的文件会直接抛
`JSONDecodeError: Expecting property name enclosed in double quotes`，而 VS Code / IDEA /
在线校验器都按规范校验 —— 所以**发给别人的 config.json 必须是干净的**，注释版本另存一份参考。

程序自己读配置时仍然能吃注释：`src/wallhaven/common/jsonc.py` 先剥 `#` / `//` / `/* */`
再交给 `json.loads`，字符串里的 `#` 和 `https://` 不会被误伤。老用户手上那份带注释的
config.json 不用改，照样跑。

**想留注释又不想编辑器标红**：把文件命名成 `config.jsonc`（VS Code / IDEA 原生认作 JSONC）。

| 键 | 说明 |
|---|---|
| `query` | 关键词，语法见下 |
| `queries` | 多组关键词，每组各下一个目录（写了它 `query` 失效） |
| `count` | 每组抓几张 |
| `purity` | 三位：全年龄 / 擦边 / 成人，`"111"` 全要（成人需先登录） |
| `categories` | 三位：通用 / 动漫 / 人物，`"010"` 只要动漫 |
| `atleast` | 最低分辨率，`""` 不限 |
| `ratios` | `"16x9"` 等；`""` 不限 |
| `sorting` | `toplist` / `favorites` / `views` / `date_added` / `random`（想每次都有新图用 `random`） |
| `top_range` | 可选项：`toplist` / `favorites` / `views` 的榜单时间范围，`1d` / `3d` / `1w` / `1M` / `3M` / `6M` / `1y`（也认 `day` / `week` / `month` / `year`）。留空 `""` 或 `null` = 不传，按站点默认的最近一个月；这里默认 `1y` |
| `empty_limit` | 连续几页「全是下过的」就自动切 `random`，默认 `15`；库大了往上调 |
| `random_fallback` | `true`（默认）固定榜单翻到底或超 `empty_limit` 时自动切 `random`；`false` 只提示然后停 |
| `proxy` | `"auto"` / `"http://127.0.0.1:7890"` / `""` |
| `sleep` | 请求间隔秒，别低于 1.0（会被限流 429） |
| `out_root` | 图片目录，相对 config.json |
| `username` / `password` / `email` | 可选，只有登录脚本用；留空则打开网页手动登录 |

**关键词**（wallhaven 自带语法，不是模糊搜索）：

```
"anime girl"              空格 = 必须都满足（AND）
"anime OR scenery"        任一
"anime -monochrome"       排除
"@someone"                某个上传者
"id:ogwo8l"               指定作品
"like:ogwo8l"             相似作品
"type:png"                只要 png
"ratio:16x9"              比例
"resolution:>=1920x1080"  分辨率
```

**代理**：`"auto"` 会先看系统代理，再试常见端口 `7890 / 7897 / 10809`；
不知道自己端口就看代理软件的「HTTP 端口 / 混合端口」。

**token 存在哪**：`src/wallhaven/apikey.txt`（32 位字母数字，API 通道认证用）
+ `src/wallhaven/auth.json`（网页通道登录态）。这两个文件等于账号，**不要提交、不要外传**，
`.gitignore` 已排除。登录脚本抓完会自动在线校验，控制台出现
`在线校验通过：purity=sfw,sketchy,nsfw` 才算成功。

**获取 token 的两种方式**（选一种）：
- **手动**：浏览器登录 wallhaven.cc → **Settings → Account**，复制 **API Key**，粘到
  `src/wallhaven/apikey.txt`（文件不存在就新建，只写这一行）。
- **脚本**：运行 `src/wallhaven/wallhaven_login.py` 登录一次，它会写 `apikey.txt`，
  同时写 `auth.json`（只有 `"source": "wallhaven-web"` 网页通道才需要它）。

## 目录结构

```
config.example.json            配置模板（带 # 注释；分发包里另有干净的 config.json）
src/wallhaven/                 运行时代码：爬虫 / 本地服务 / 索引 / 登录
src/wallhaven/common/jsonc.py  剥 JSON 注释的小模块（读配置 + 打包出干净版都用它）
src/danbooru/                  danbooru 抓取
src/bilibili/                  B 站评论抓取
src/HANDOFF.md                 开发交接与踩坑记录
tools/                         构建脚本，不进包：build_dist.py（打 zip）、build_manual.py（出说明书）
docs/I18N.md                   国际化规则与「不可翻译」清单
dist/                          打出来的分发包（不入库）
wallpaper/                     下载结果（按 out_root，不入库）
```

## 打包分发（维护者）

```powershell
python tools\build_manual.py            # 生成 使用说明.md / _manual.html
# 用 Chrome 打印 _manual.html -> 使用说明.pdf
python tools\build_dist.py              # 一条命令：说明书 + 两个包
```

构建脚本放在 `tools/` 而不是 `src/`：`src/` 下的东西会被原样复制进发布包，
`tools/` 只用来产出发布包。判据就一条 —— **这个文件会不会被复制进包**。

便携运行时从本机 `.venv/pyvenv.cfg` 的 `home=` 自动推断，也可以用环境变量 `WDLD_RUNTIME` 指定。

## 说明

- 只做本机看图 / 收藏，不提供任何站点内容；请遵守 wallhaven 的使用条款与图片版权。
- 请求间隔默认 1 秒，被 429 了等 10~30 分钟再跑，已下载的不会重复下。

## Star

有用就 star，一句话的事。

这仓库没有服务端、不依赖我的任何东西，star 和 issue 是我判断「还值不值得继续投入」的唯一信号 ——
没人用的时候，它只会停在「我自己够用」那个状态，兼容性和文档都会跟着退化。
用着哪里别扭、哪个参数名不顺手、说明书写得不清楚，开 issue 比 star 有用。

顺手标一下能单独拿走的部分（`LICENSE.txt` 是「随便用、留个署名」那种，不是 GPL）：

| 文件 | 能抄什么 |
|---|---|
| `src/wallhaven/common/jsonc.py` | 一百来行剥 JSON 注释（`#` / `//` / `/* */`），字符串里的符号不误伤，比引 json5 轻 |
| `src/wallhaven/build_index.py` | 把目录树压成「分类 → 分级 → 比例 → 分辨率」四级菜单的建模方式；纯 CSS 多列瀑布流排版，不写 JS 算位置 |
| `tools/build_dist.py` | 免安装分发包：内置 python-build-standalone 当运行时，不走 PyInstaller，没有打包器特征，42 MB 压到 16 MB |
| `src/wallhaven/wall_serve.py` | 本地 `127.0.0.1` 服务 + Chrome `--app` 无边框窗口当客户端，窗口关掉进程就退，不用 Electron |
