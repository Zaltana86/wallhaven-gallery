# wallhaven 壁纸爬虫 + 本地图库

按条件从 [wallhaven](https://wallhaven.cc) 批量下载壁纸，自动按「分级 / 比例 / 分辨率」归档，
下完生成一个本地看图网页：筛选菜单、全屏灯箱、收藏夹、交给 Windows 幻灯片轮放、直接在页面上删图。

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

# 2. 复制配置，按注释改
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

放在**项目根目录**（也认 `src/wallhaven/config.json`），**支持 `//` 和 `/* */` 注释**，
`config.example.json` 里逐行写了说明。相对路径按 config.json 所在目录解析。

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

## 目录结构

```
config.example.json        配置模板（带注释）
src/wallhaven/             壁纸：爬虫 / 本地服务 / 索引 / 登录 / 打包脚本
src/danbooru/              danbooru 抓取
src/bilibili/              B 站评论抓取
src/HANDOFF.md             开发交接与踩坑记录
dist/                      打出来的分发包（不入库）
wallpaper/                 下载结果（按 out_root，不入库）
```

## 打包分发（维护者）

```powershell
python src\wallhaven\build_manual.py      # 生成 使用说明.md / _manual.html
# 用 Chrome 打印 _manual.html -> 使用说明.pdf
python src\wallhaven\make_dist.py --portable   # 内置 Python，解压即用
python src\wallhaven\make_dist.py              # 轻量版（对方自备 Python）
```

便携运行时从本机 `.venv/pyvenv.cfg` 的 `home=` 自动推断，也可以用环境变量 `WDLD_RUNTIME` 指定。

## 说明

- 只做本机看图 / 收藏，不提供任何站点内容；请遵守 wallhaven 的使用条款与图片版权。
- 请求间隔默认 1 秒，被 429 了等 10~30 分钟再跑，已下载的不会重复下。
