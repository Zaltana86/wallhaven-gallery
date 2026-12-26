# 操作与开发参考

[返回首页](../README.zh-CN.md) · [登录、下载与设置](guide.zh-CN.md) · [打包与签名](../PACKAGING.md)

## 灯箱操作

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

## 关键词语法示例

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

## 从源码运行

需要 Windows 10/11 x64、Python 3.10+，以及 Chrome 或 Edge（用于打开图库窗口）。

```powershell
# 1. 安装依赖
uv sync

# 2. 直接打开图库，在下载中心配置并运行任务
uv run python src\wallhaven\wall_serve.py
```

Windows 下每个安装目录只运行一个图库服务，指定不同的 `--port` 也一样。重复启动时默认尝试唤起已有窗口。加上 `--no-open` 后，第二个进程只在控制台提示已运行，随后退出。

`wall_serve.py` 常用参数：

| 参数 | 作用 |
|---|---|
| `--port PORT` | 指定本地端口（`0` = 复用上次端口或随机选一个） |
| `--no-open` | 只启动 HTTP 服务，不自动开窗口；自己访问打印出来的地址 |
| `--hide-console` | 旧版 .cmd 的兼容选项：开始轮放时隐藏黑窗口。`run-serve.exe` 以 `pythonw.exe` 启动，本来就没有黑窗口，不需要它 |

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

## 脚本参数参考

日常操作请用图库的 **设置** 和 **下载中心**。以下字段供脚本和排障时查阅。请在图库的 **设置 → 账号管理** 登录，凭据只留在本机。

浏览器登录和手动填写共用本机的 API Key。手动填写只更新官方 API 使用的密钥，不会创建或更换网页登录状态。使用 `wallhaven-web` 时请选 **浏览器登录**。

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
| `retries` | 单张图片的最大尝试次数（默认 `3`） |
| `split_by_ratio` / `split_by_resolution` | 按真实像素追加 `ratio_<比例>/` 和分辨率档目录（默认都开） |
| `make_wall` / `make_index` | 下载结束后生成缩略图缓存并重建总索引（默认都开） |
| `index_root` / `index_out` | 图库扫描根目录和输出 HTML 路径；改 `out_root` 时会自动跟随，除非显式写了这两项 |
| `dedup` / `archive_file` | 跨关键词、跨运行按作品 ID 去重；记录文件默认 `.downloaded.txt` |
| `log_file` / `log_level` | 日志文件和级别（默认 `INFO`） |

`ratios` 支持的写法：`16x9`、`16x10`、`21x9`、`32x9`、`4x3`、`5x4`、`3x2`、`2x1`、`9x16`、
`10x16`、`3x4`、`2x3`、`1x1`。表外写法会被 wallhaven 服务端忽略。

**输出目录**：把 `split_by_purity` 设成 `"image"` 后，路径是
`<out_root>/<关键词>/<分级>/ratio_<比例>/<分辨率档>/<文件>`；`split_by_purity: "off"` 则没有分级这一层。
比例和分辨率档都按实际像素计算，所以即使搜索时没有筛，磁盘上也会自动分好。
