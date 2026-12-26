# 文档、构建与签名更新

## 先确定交付范围

- 只查版本、评估能否发布或汇报进度时只读。改文档、提交、本地打包、升版、推送和公开发布分别按授权执行。不要用发标签测试 CI。
- 常规发布对照 [PACKAGING.md](../../../../PACKAGING.md) 的「Signed updates」和「发布到 GitHub Release」，再核对[实际工作流](../../../../.github/workflows/build-release.yml)。手动运行默认发布，仅构建须关闭 `release`。指定已有标签会检出旧代码，发布流程可能覆盖同名附件。
- 重建 0.9.0 时保留原标签，按「补发已有版本」核验程序版本、签名和两个 ZIP。不要重跑旧标签上的构建。

## 根据改动核对

| 改动 | 需要核对的文件与结果 |
| --- | --- |
| 用户操作、入口或文案 | 首页为 `README.md`、`README.zh-CN.md`，在线图文指南为 `docs/guide.md`、`docs/guide.zh-CN.md` 和 `docs/images/`。检查中英文帮助入口、README 链接和截图 |
| 版本 | 构建读取 `tools/version.txt`，同步 `pyproject.toml`、`uv.lock` 中本项目版本及 `docs/release-notes/wallhaven-gallery-<版本>.md`。双语说明核对包名、下载地址、实际变化与迁移步骤 |
| 新增资源或程序文件 | `tools/build_dist.py` 显式列出 `web/` 资源，核对两个包、`build-info.json` 程序清单及 `tools/updater.cs` 允许的路径。用户配置和数据不得进入替换清单 |
| 更新、安装或补发 | 分别看 `tests/test_update.py`、`tests/test_installer.py`、`tests/test_release.py`。恢复流程要保留 `.update/pending.json`，由原目录的 `run-serve.exe` 处理 |

## 构建和验收

1. `tools/build_dist.py` 会更新两个 ZIP，保留已有的同名解压目录。重复构建时直接检查新 ZIP，试运行请解压到独立空目录。检查轻量版和免安装版都有 `run-serve.exe`、兼容入口、更新器及模板生成的配置，两个 ZIP 均不含离线手册。免安装版保留 `pythonw.exe`，轻量版核对 `setup.cmd`。排除私人配置、凭据、浏览器资料、图库、状态和缓存。
2. 源码或无公钥构建只能手动更新。有公钥的轻量版可检查，免安装版可安装。正式包依照打包文档签名，私钥仅在可信签名环境使用。用可信公钥核验同批 ZIP 和 `build/release-body.md`，执行 `tests/smoke_update.py` 离线升级测试。保留正文末尾的签名注释，正文变更后重新签名并验证。
3. 已获授权的常规发布核对目标提交、远端和版本，再推送已验证的 `master` 与指向该提交的注释标签。检查对应工作流完成、正式版页面和两个 ZIP，下载后用原始正文复验签名及摘要。同版本重传不会触发已安装用户升级。
4. `tools/release.py` 用于本地补发。即便 `--dry-run` 也会访问远端。正式执行可能创建并推送标签。已有页面先核验并补齐附件，再更新正文。同名附件摘要不符或无法核验时停止，不自动删除旧附件。
