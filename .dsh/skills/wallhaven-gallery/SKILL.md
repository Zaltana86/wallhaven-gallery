---
name: wallhaven-gallery
description: 在 spider 仓库维护 Wallhaven Gallery 时使用，涵盖图库与设置界面、下载和标签、本地库与轮放、更新、手册及打包发布。跳过独立的 Danbooru、Bilibili 任务和通用爬虫咨询。
---

# Wallhaven Gallery

从仓库根目录定位 `src/wallhaven/`。下表中的源码路径相对该目录，工具和文档路径相对仓库根。先看命中的实现与相关测试，按需查阅参考。历史交接文档和示例版本仅供追溯。

## 按改动定位

| 需求 | 先看哪里 | 怎样生效 |
| --- | --- | --- |
| 系统设置、下载中心、标签浏览、关于与更新 | `web/download.*`、`web/tags.*`、`web/update.*` | `wall_serve.py` 的 `_render_page` 每次读取并注入 JS/CSS。只改这些样式或脚本时刷新服务页即可 |
| 图库卡片、筛选、灯箱、收藏、图库切换 | `build_index.py` 的 `PAGE`、`render_page` | 模板改动需重新生成受影响的索引，保留模板指纹和缓存失效检查 |
| 下载与配置、离线分类 | `download_api.py`、`download_manager.py`、`config_manager.py`、`tag_browser.py`、`wallpaper.py` | 按请求追到任务和持久化层，区分下载中心与独立下载脚本 |
| 多图库、文件操作、轮放、程序更新 | `wall_serve.py`、`set_slideshow.ps1`、`update_manager.py` | 后端变更要用新进程验证，刷新不会重载 Python |
| 手册、安装包、版本与发布 | `tools/`、`PACKAGING.md`、`.github/workflows/build-release.yml` | 以 `tools/version.txt` 核对构建版本，区分本地打包与公开发布 |

- 界面、瀑布流性能、浏览器验证或演示素材查[前端参考](references/gallery-and-performance.md)。
- 配置、任务、跨库状态、路径和服务生命周期查[架构参考](references/architecture.md)。
- 双语文档、签名更新、构建和发布查[发布参考](references/release.md)。

## 工作边界

- 只读请求止于查证。变更前核对分支、HEAD 和已有改动。只提交明确授权的文件，提交不含推送。推送 `wallhaven-gallery-*` 标签会发布到 GitHub，手动工作流默认也会发布。
- 用临时图库、独立端口和浏览器配置验证。打开服务页面可能重建索引，关页可能退出服务。保护真实图片、配置、收藏、轮放和账号数据。示例用相对路径或环境变量，演示只用无个人信息的全年龄素材。
- 按影响验证并说明缺口。优先使用项目 `.venv/Scripts/python.exe`，从 `tests/` 选择相关用例。界面改动实际渲染、操作并检查中英文。不要为验证无关改动启动下载、切换壁纸、打包或发布。
