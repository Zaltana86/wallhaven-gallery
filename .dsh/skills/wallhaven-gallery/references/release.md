# 打包、升版与 GitHub Release

## 决策规则

- 用户只说“提交代码/更新文档/改 README”时：只改文件、commit、push `master`（若明确让提交）；
  **不要改 `tools/version.txt`，不要打 tag，不要发 Release**。
- 用户明确要求“升版/发包/发 Release/发布到 GitHub”时，才走下面的完整流程。
- 发布前先 `git status --short --branch` 和 `git fetch origin`，确认没有未提交改动或落后的远端提交。
  向 `origin` 推送 `wallhaven-gallery-<version>` tag 会自动触发
  `.github/workflows/build-release.yml`，在 `windows-latest` 上构建并直接发布 Release。

## 版本与文件

- 0.9.1 是 0.9.0 页面上的替换包，仅推送 master，不创建 0.9.1 标签或 Release，不移动旧标签。签名时按 `PACKAGING.md` 指定原页面标签。后续新版本恢复常规同名标签流程。

- 正式发布前先按 `PACKAGING.md` 的 Signed updates 节配置 Actions 公钥变量和签名私钥 Secret。
  本地无公钥打包只能手动更新。未配置签名时仅运行构建模式。

- 唯一版本来源：`tools/version.txt`（纯文本如 `0.6.1`）。`tools/build_dist.py` 和
  `tools/build_manual.py` 都读它；tag 必须是 `wallhaven-gallery-<version>`，workflow 会严格校验两者一致。
- 版本号习惯：功能/界面/启动器变更走 minor（0.5.5 → 0.6.0），修复走 patch（0.6.0 → 0.6.1）；
  历史 tag 用轻量/annotated 均可，但本仓库用的是 annotated tag。
- 正文源为 `docs/release-notes/wallhaven-gallery-<版本>.md`。正式发版需提供正文，由签名脚本生成 `build/release-body.md`。保留末尾签名注释，不单独上传清单和签名。
- 同步检查：如果新增/改变用户可见功能，要更新 `README.md`、`README.zh-CN.md`；
  手册模板在 `tools/build_manual.py`（`VER` 自动取版本号），`Manual-*` 是生成物且被 `.gitignore` 忽略，
  **不要手工提交它们**。用户要求“同步文档”时同时改 `BODY_EN/BODY_ZH` 与 `MD_EN/MD_ZH` 四处并运行
  `build_manual.py` 验证生成；本地图库、文件夹选择、并行缩略图/进度、回收站删除、本地库原始文件名显示（Wallhaven 下载名隐藏）、JS 瀑布流等
  已随 0.7.0 同步进 README、说明书模板和 troubleshooting。
- 生成的压缩包：`dist/wallhaven-gallery-<ver>.zip`（轻量，需 Python）和
  `dist/wallhaven-gallery-<ver>-portable.zip`（内置精简 CPython）；`dist/` 被忽略，不要提交。

## 发布说明正文模板

参照 `docs/release-notes/wallhaven-gallery-0.6.1.md`：英文在前（国际用户默认看到），中文放在
`<details><summary>中文说明</summary> … </details>` 里。每份正文至少包含：

```markdown
### Download
- **`wallhaven-gallery-X.Y.Z-portable.zip`** — Windows x64, unzip and double-click, no Python needed
- `wallhaven-gallery-X.Y.Z.zip` — slim build, requires Python 3.10+

### What's new
**One-line headline of the main change.** Short explanation of behavior change and why.
- concise bullet for each user-visible change / fix / migration note

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-X.Y.Z-portable.zip`** — Windows x64，解压双击即用，不用装 Python
- `wallhaven-gallery-X.Y.Z.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么
**一句话主变化。** 行为变化、兼容性/迁移说明、每条用户可见的改动与修复。

</details>
```

写实际验证过的内容，不写未测试的承诺；涉及启动方式、路径、按钮文案时保持和中英文 README 当前用词一致。
Windows 用户默认用中文文档对齐中文说明，但英文不能缺。

## 本地构建与验证

```powershell
# 以下命令都在仓库根目录执行
$py = '.venv\Scripts\python.exe'
& $py -X utf8 'tools\build_dist.py'
```

它会依次：

1. 调 `tools/build_manual.py` 生成 `_manual-en.html` / `_manual-zh.html`、`Manual-EN.md` / `Manual-ZH.md`，
   并找系统 Chrome/Edge 用 `--print-to-pdf` 打 `Manual-EN.pdf` / `Manual-ZH.pdf`（找不到浏览器时 PDF 会缺失，
   打包脚本只告警；workflow 的 "Verify build output" 会因此失败）。
2. 打轻量包：`src/wallhaven` 的 `.py/.ps1`、`config.json`（从 `config.example.json` 去注释生成，不含仓库根的
   私人 config）、`config.example.json`、`requirements.txt`、四份说明书、`LICENSE.txt`、`setup.cmd`、
   `run-login.cmd`、`run-wallhaven.cmd`、`run-serve.exe`、兼容的 `run-serve.cmd`。
3. 打免安装包：在轻量包基础上增加 `python/` 精简运行时和依赖（用本机 uv 缓存的 python-build-standalone，
   路径由 `.venv/pyvenv.cfg` 的 `home=` 推断或环境变量 `WDLD_RUNTIME` 指定）。
4. 用 `find_csc()` 找到系统 `WINDIR` 下 `Microsoft.NET\Framework64\v4.0.30319\csc.exe`（或 Framework / PATH），
   把 `tools/run_serve_launcher.cs` 编译成包根 `run-serve.exe`，内嵌 `tools/run_serve.ico`。
   找不到 csc 会 `SystemExit`；编译参数是 `/target:winexe /optimize+ /r:System.Windows.Forms.dll /win32icon:...`。
5. 检查精简运行时仍含 `python\pythonw.exe`，再打 zip。

**0.6.1 的 launcher 语义不要改错：**

- `run-serve.exe` 是用户双击的看图主入口：找到 `wallhaven\wall_serve.py`，优先用
  `<包>\python\pythonw.exe`，否则 `<包>\.venv\Scripts\pythonw.exe`，`UseShellExecute=true` +
  `WindowStyle.Hidden` 启动，**不产生控制台窗口**，额外参数原样转发（`--port 8765`、`--no-open` 等）。
- `run-serve.cmd` 只是兼容转发器：`start "" "%~dp0run-serve.exe" %*`，双击 cmd 自身会闪黑框。
- 精简运行时的 `RUNTIME_TRIM_FILES` **绝不能删 `pythonw.exe`**；旧版曾删掉它改 `python.exe --hide-console`，
  会先闪黑框，已被 0.6.1 修复。`run-serve.vbs` 不再随包，workflow 会验证它不存在。
- `src/wallhaven/start.vbs` 是源码开发机上用 `.venv\Scripts\pythonw.exe` 的辅助入口，不是发布包主启动器；
  `wall_serve.py --hide-console` 只是旧 `.cmd` 兼容参数。

本地构建后建议检查：

```powershell
$py = '.venv\Scripts\python.exe'
@'
import zipfile
from pathlib import Path
d = Path("dist")
for name in ("wallhaven-gallery-0.6.1.zip", "wallhaven-gallery-0.6.1-portable.zip"):
    z = zipfile.ZipFile(d / name)
    names = z.namelist()
    print(name, len(names), [n for n in names if n.endswith(("run-serve.exe", "run-serve.cmd", "run-serve.vbs", "pythonw.exe"))][:8])
    bad = [n for n in names if n.endswith(("/app_state.json", "/auth.json", "/apikey.txt", "/.downloaded.txt"))
           or "/.wall_app_profile/" in n or "/.wallhaven_profile/" in n]
    assert not bad, bad
    assert any(n.endswith("/run-serve.exe") for n in names)
    assert any(n.endswith("/config.json") for n in names) and any(n.endswith("/config.example.json") for n in names)
'@ | & $py -X utf8 -
```

（注意上面预期 `config.json` 是包的根配置，不要把它当敏感文件；要防的是 `app_state.json`、`auth.json`、`apikey.txt`、
浏览器 profile、用户下载图片。`build_dist.py` 的 `scrub_credentials()` 和 `copy_tree` 已处理这些，验证即可。）

也可以直接跑一次 `dist\wallhaven-gallery-<ver>-portable\run-serve.exe --no-open --port 19090` 在隔离环境做
冒烟测试；这会使用该 dist 自己的 `wallhaven/` 文件，别让它指向用户真实图库后又随意点击删除。测试完结束该
子进程。单独检查手册 PDF 是否存在且大小非零。

## 升版提交、打 tag、触发 GitHub Actions

```powershell
git status --short --branch
git fetch origin
# 先改好 tools/version.txt、docs/release-notes/<tag>.md、README*/必要源码，完成本地验证
git add <files...>
git commit -m "release 0.6.1: ..."
git tag -a wallhaven-gallery-0.6.1 -m "wallhaven-gallery 0.6.1"
git push origin master
git push origin wallhaven-gallery-0.6.1
```

PowerShell 对原生命令的 stderr（git 进度）可能当成错误并中断脚本；不要把 `$ErrorActionPreference='Stop'` 用在
`git push` 外面，逐条检查 `$LASTEXITCODE` 即可。先 push master 再 push tag；tag 最终必须指向已验证的提交。

## 监控与验证发布

仓库 `gh` CLI 在本机不一定安装，但 `tools/release.py` 里有读取 git credential token 的辅助函数，可通过 GitHub
REST API 检查（**不要把 token 打印到输出或写进文件**）：

```python
import sys, json, time
sys.path.insert(0, "tools")
import release
tok = release.git_token()
base = release.api_base()
sha = release.run_git("rev-parse", "HEAD")
runs = release.api(f"{base}/actions/runs?head_sha={sha}&per_page=10", tok)
run = runs["workflow_runs"][0]          # Build & Release
rid = run["id"]
# 轮询 /actions/runs/{rid} 和 /actions/runs/{rid}/jobs，通常几十秒完成
rel = release.api(f"{base}/releases/tags/wallhaven-gallery-0.6.1", tok)
assets = release.api(f"{base}/releases/{rel['id']}/assets", tok)
latest = release.api(f"{base}/releases/latest", tok)
```

验收条件：

- 工作流 `status=completed, conclusion=success`，所有步骤（特别是 Build both zips、Verify build output、
  Sign update metadata in release notes、Verify signed portable upgrade offline、Upload build artifacts、Publish GitHub Release）都是 success；
- release `draft=False`, `prerelease=False`, tag 正确，`html_url` 可访问；
- 只有两个 ZIP 附件，均 `state=uploaded`；
- API 返回的 `body` 可见部分与对应版本的源说明一致，末尾有且仅有一个签名注释，用下载的两个 ZIP 和可信公钥核验；
- 最新版本的 `tag_name` 与签名中的发布标签一致。0.9.1 替换包沿用 0.9.0 标签。

本地兜底上传：`tools/release.py` 用可信公钥核验 `build/release-body.md` 内的签名和 `dist/` 内的两个 ZIP，用 `git credential fill` 拿 token，
已有页面先补齐并核验两个 ZIP，再更新签名正文。旧附件须在验证下载后按授权单独移除。支持 `--tag`、`--notes`、`--dry-run`。
CI 正常时不需要本地再跑它。重跑 CI 可手动触发 workflow 的 `workflow_dispatch`（`release=true`、可选 `tag`），
或推送新的修复 tag；不要移动已发布 tag 来掩盖失败。

## 常见失败定位

- workflow 在 Validate release tag 失败：`tools/version.txt` 和 tag 不一致；改版本或 tag 后重推新提交/新 tag。
- 缺 `Manual-*.pdf`：runner/browser 打印 PDF 失败；本地先跑 `tools/build_manual.py` 看错误，CI 用 Chrome/Edge。
- 缺 `run-serve.exe` / 编译失败：检查 `tools/run_serve_launcher.cs`、`run_serve.ico` 和 runner 的 .NET Framework 4.x csc；
  本地 `tools/build_dist.py` 会直接暴露编译错误。
- 缺 `pythonw.exe`：检查 `RUNTIME_TRIM_FILES` 是否误删；portable 包必须同时有 `python.exe` 与 `pythonw.exe`。
- Release 已存在时 workflow 会走 `gh release upload --clobber` 与 `gh release edit --notes-file`，更新正文与附件；
  所以修正 release notes 后需重新触发发布（手动 workflow 或新 patch 版本），不要只改本地文件就宣布线上已更新。
- 只改 README/GIF/社交图而用户说“不用发包”：不要为了测试 workflow 去推 tag；本地验证文件提交即可。
