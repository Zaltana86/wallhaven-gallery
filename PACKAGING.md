# 分发与升级

## Signed updates

推送正式版标签之前，先完成一次签名配置。两种分发版都用固定的 GitHub Releases 地址检查更新。
只有免安装版能自动安装。没有公钥的本地构建仅提供发布页链接，源码运行不会自动联网检查。
首次使用时，从 0.8.0 或更早的版本手动迁移一次，保留原配置、图库、登录文件和 `wallhaven/app_state.json`。

### 首次配置

1. 在可信 Windows 环境中用 .NET RSA 生成独立的发布签名密钥，建议 3072 位。使用
   `ToXmlString(false)` 导出单行公钥，`ToXmlString(true)` 导出私钥。使用安全存储备份私钥，
   不要将私钥放入仓库、日志、聊天或压缩包。以后发版沿用同一把密钥，直接换公钥会导致旧版拒绝更新。
2. 在 GitHub 仓库的 **Settings → Secrets and variables → Actions** 中，把公钥设置为
   **Variables** 下的 `UPDATE_PUBLIC_KEY`，私钥设置为 **Secrets** 下的 `UPDATE_PRIVATE_KEY`。
   仅允许可信维护者修改发布工作流或运行签名步骤。配置缺失或不匹配会阻止正式发布。
3. 维护 `tools/version.txt` 和 `docs/release-notes/wallhaven-gallery-<版本>.md`。
   使用新的三段数字版本号。工作流构建两个 ZIP，签名并执行离线升级冒烟测试，再上传
   两个 ZIP、`update.json` 和二进制签名 `update.json.sig`。仅构建模式不使用私钥。

### 本机构建与验证

在构建会话设置公钥环境变量后运行 `uv run python tools/build_dist.py`。在单独的受信任签名会话
中通过安全存储加载私钥环境变量，执行 `./tools/sign_update.ps1`。退出签名会话，在只设置公钥的窗口验证：

```powershell
./tools/sign_update.ps1 -VerifyOnly
.venv/Scripts/python.exe tests/smoke_update.py dist
```

冒烟测试在临时目录模拟旧版号和 GitHub 文件传输，使用真实签名、HTTP 接口、安装器和内置 Python 重启。
本地补发 `tools/release.py` 也会校验签名，遇到线上同名附件摘要不一致或不可用会停止上传。
不能混用不同构建的附件。用户已安装同版本时，即使重传附件也不会触发升级。

### 安装与恢复

客户端从固定的 `releases/latest/download/update.json` 获取清单及签名，独立更新器用包内
`update-public.xml` 验证 RSA-SHA256 签名。稳定版号、包类型和文件名匹配后才按版本下载。
安装器再次检查签名、用户同意的版本、长度与 SHA-256。只处理 `build-info.json` 列出的程序文件，
同时限制可写路径。新增程序目录或文件类型时同步检查 `tools/updater.cs` 的路径规则。

`.update` 保存检查偏好、下载包和恢复日志。程序目录必须可写。关闭其他实例，等任务结束后安装。
新版成功返回图库页面并完成窗口启动步骤后才确认更新。启动检查失败时尝试还原上版，意外中断时
从原目录启动 `run-serve.exe` 恢复。不要移动该目录或手工删除待恢复的 `.update/pending.json`。

## 历史分发方案

先说明一件事：这个项目的「配置」原本写死在 `Config` 数据类里，`danbooru/fetch.py` 的 tag 也在源码顶部。
直接打包发出去，每个拿到的人都得改 `.py` —— 所以第一件事是**把配置搬出代码**。

当前分发包以 `run-serve.exe` 为主入口。本地服务将 `wallhaven/web/` 下的 `download.js`、
`download.css`、`tags.js`、`tags.css` 注入图库页面。构建时一并复制内置双语目录
`tag_categories.json`，供 `wallhaven/tag_browser.py` 和界面共用。目录内含二级分类对应的搜索词。
验证升级包时先打开空图库，检查下载中心和设置可用，断网后仍能搜索和选择二级标签，再确认原有配置可以回显。

早期打包改动（2026-12-12）：

- `wallhaven/wallpaper.py` 支持同目录 `config.json` 覆盖 `Config` 字段（没有该文件时行为完全不变），
  路径支持相对写法，改 `out_root` 时 `index_root` / `index_out` 自动跟随。
- `danbooru/fetch.py` 支持同目录 `config.json` 覆盖 `tags / count / images_only / proxy / out_root /
  passes / retries / sleep_request`。
- 两份 JSON 都按 `utf-8-sig` 读 —— Windows 记事本和 `Set-Content` 默认带 BOM，不兼容就白给。
- 打包脚本 `<项目根>\tools\build_dist.py`，产物在 `dist/wallhaven-gallery-<ver>.zip`。
  构建脚本一律放 `tools/`：`src/` 下的东西会被原样复制进包，放里面就只能靠 `SKIP_FILES`
  手写黑名单把自己排除掉（v0.4.8 之前就是这样，现在不需要了）。
- **配置在包里是两份**（v0.4.8 起）：`config.json` 是纯合法 JSON、零注释（`build_dist.py`
  用 `common/jsonc.py` 的 `to_plain()` 从模板现生成，不用仓库根那份含账号密码的），
  `config.example.json` 是带 `#` 注释的参考版。理由见下面「配置为什么不能带注释」。

---

## 方案 A+：自带 Python 的免安装版（已实现，推荐对外分发）

产物：`dist/wallhaven-gallery-0.3.1-portable.zip`，**17.0 MB**，解压 42 MB，对方什么都不用装。

```
wallhaven-gallery-0.3.1-portable/
  python/                精简 CPython 3.10.22 + 预装好的 4 个依赖（42 MB）
  wallhaven/  danbooru/  代码
  config.json            生效配置：纯 JSON、无注释（用户改这个）
  config.example.json    带 # 注释的参考版（看懂字段用）
  run-wallhaven.cmd  run-login.cmd  run-serve.exe  run-serve.cmd
  Manual-EN.pdf / Manual-ZH.pdf   ← 英文 / 中文用户手册（带截图）
  Manual-EN.md  / Manual-ZH.md    ← 同内容纯文字版（记事本/浏览器可读）
  LICENSE.txt  THIRD_PARTY_NOTICES.md  requirements.txt
```

说明书由 `<项目根>\tools\build_manual.py` 生成**中英两份**：各一份 HTML（内嵌缩放后的截图），
再用 Chrome / Edge 的 `--print-to-pdf` 各打一份 A4 PDF，同时写出等价的 Markdown。
**`build_dist.py` 会自动调用它**，所以打包一条命令就出全套，不用先手动跑一遍；
生成完把四份文件（2 pdf + 2 md）拷进包里。版本号只有一个来源：`tools/version.txt`。

做法：拿 **python-build-standalone**（uv 管理的那种 CPython）当运行时塞进包里，不是一个 venv：

- 没有 `pyvenv.cfg`，`sys.prefix` 跟着 `python.exe` 所在位置算 —— **整个目录能随便改名、搬家**，
  路径带空格甚至中文也能跑（实测过）。
- 不写注册表、不碰系统 PATH、不依赖已装的 Python，`PATH` 只剩系统目录也能跑。
- 依赖用 `uv pip install --python python\python.exe --link-mode copy -r requirements.txt`
  直接装进运行时的 `Lib\site-packages`，对方第一次运行不用联网。

精简（59.6 MB → 42.2 MB，zip 得 17.0 MB）：删 `include/ libs/ tcl/ Scripts/ share/`、
`Lib\tkinter idlelib ensurepip venv distutils lib2to3 test turtledemo turtle.py`、
`site-packages` 里的 `pip setuptools _distutils_hack pkg_resources`、`DLLs\_tkinter.pyd tcl86t.dll tk86t.dll`，
以及所有 `__pycache__`。**别删** `pythonw.exe`（`run-serve.exe` 靠它无窗口启动图库；旧版曾删掉它，
改用 `python.exe --hide-console`，会先闪一下黑框）、`DLLs\libcrypto-1_1-x64.dll / libssl-1_1-x64.dll`
（`ssl` 靠它）和 `DLLs\sqlite3.dll`。

踩过的两个坑（脚本里已处理）：

1. **PEP 668 标记**：python-build-standalone 带 `Lib\EXTERNALLY-MANAGED`，uv/pip 会拒绝往里装东西，
   必须先删标记再装依赖 —— 顺序反了会直接报 `externally managed`。
2. **uv 硬链接**：默认 `--link-mode=hardlink`，产物会硬链到 uv 缓存；用 `copy` 更稳，
   打出来的包自己独立，不依赖缓存是否被清。

构建命令：

```
python <项目根>\tools\build_dist.py    # 不带参数，两个包一起出：
                                        #   wallhaven-gallery-<ver>.zip           轻量版（0.7 MB，要装 Python）
                                        #   wallhaven-gallery-<ver>-portable.zip  免安装版（16 MB，内置运行时）
```

venv 激活了就直接 `python`；想用 `uv run python tools\build_dist.py` 也行 ——
`pyproject.toml` 里声明了 `[tool.uv] package = false`。**没有这一行 `uv run` 会报**
`Expected a Python module at: src\spider\__init__.py`：uv 默认把项目当包构建，而
`uv_build` 找的是 `src/<项目名>/`，这里是 `src/wallhaven|danbooru|bilibili`，对不上。

运行时来源默认是 `%APPDATA%\uv\python\cpython-3.10.22-windows-x86_64-none`，
换机器或换版本用环境变量 `WDLD_RUNTIME` 指过去；没有就 `uv python install 3.10`。

仍然需要对方机器具备的：**Chrome**（`run-login.cmd` 要真实浏览器过 Cloudflare，内置 Python 帮不了这一层）。

**看图主启动器是 `run-serve.exe`**（源码 `tools/run_serve_launcher.cs`，打包时用 .NET Framework
`csc.exe /target:winexe` 现编译的 WinExe）：它优先用内置 `python\pythonw.exe`（免安装版）
或 `.venv\Scripts\pythonw.exe`（轻量版）启动 `wallhaven\wall_serve.py`，不创建控制台窗口，
因此双击看图没有黑窗口（连一闪而过的黑框也没有），参数原样转发。
`run-serve.cmd` 保留原文件名作为兼容入口，内部只转调 `run-serve.exe`；双击 `.cmd` 时 cmd
自己的窗口仍会闪一下，所以说明书推荐用 `run-serve.exe`。
`wall_serve.py` 的 `--hide-console` 只保留给更老的 `.cmd` 兼容；精简运行时必须保留 `pythonw.exe`
（见上面的精简列表）。
只支持 **Windows x86_64**；要 macOS/Linux 就用对应平台的 python-build-standalone 重打一份。

## 方案 A：便携源码包（轻量版的形态，留着做小分发包）

产物：`dist/wallhaven-gallery-0.3.1.zip`（0.6 MB，大头是说明书 PDF），对方需要自己装 Python 3.10+。

```
wallhaven-gallery-0.3.1/
  Manual-EN.pdf / Manual-ZH.pdf  详细用户手册（带截图）
  LICENSE.txt
  THIRD_PARTY_NOTICES.md
  requirements.txt
  setup.cmd                     建 .venv + pip install -r requirements.txt
  run-wallhaven.cmd             下载
  run-login.cmd                 开真实 Chrome 登录，抓 auth.json / apikey.txt
  run-serve.exe                 无黑窗口打开本地图库（pythonw.exe + wall_serve.py）
  wallhaven/                    wallpaper.py build_index.py reorganize.py wallhaven_login.py common/
  wallhaven/config.example.json
  danbooru/fetch.py
  danbooru/config.example.json
```

- 前提：对方装 Python 3.10+（勾选 Add to PATH）。
- 打包命令：`python <项目根>\tools\build_dist.py`
- 升级：改 `build_dist.py` 里的 `VERSION`，重新打包；对方覆盖同名文件即可（配置和图片都在自己的目录里）。
- 适合：会解压、会双击 bat 的人（大多数非程序员够用）。

**不打包的东西**（脚本里已按名字/后缀排除）：`apikey.txt`、`auth.json`、`.wallhaven_profile/`
（约 152 MB Chrome profile）、`.downloaded.txt`、`*.log`、`wallpaper/`、`pics/`、`_thumbs/`，
以及**仓库根那份 `config.json`**（含本机账号密码，包里的 config.json 一律从模板现生成）。
发出去之前值得再 `Select-String -Path dist\** -Pattern "<你的用户名>|<你的邮箱>"` 扫一遍作者痕迹。

## 配置为什么不能带注释（v0.4.8 的改动）

JSON 规范（RFC 8259）没有注释语法，`json.loads` 读带 `#` 的文件直接抛：

```
JSONDecodeError: Expecting property name enclosed in double quotes: line 2 column 3 (char 4)
```

报错里不提“注释”，用户只会以为文件坏了。而 VS Code / IntelliJ / 各种在线校验器都按规范校验，
带 `#` 的 `config.json` 一打开就是满屏红波浪线。所以：

| 文件 | 内容 | 谁读 |
|---|---|---|
| `config.json` | 纯合法 JSON，零注释 | 程序读它，用户改它 |
| `config.example.json` | 带 `#` 注释，逐字段说明 | 用户看它 |
| `config.jsonc` | 可选，用户自己改名用的 | 程序也认（排在 .json 之后），编辑器当 JSONC |

读取侧仍然宽容：`common/jsonc.py` 的先剥注释再 `json.loads`，所以老用户手上那份带注释的
config.json 不用改；打包侧用同一个模块的 `to_plain()` 反向生成干净版本，两边同一套扫描逻辑
（字符串里的 `#` / `//` 都不会被误伤）。

## 方案 B：PyInstaller 单目录 exe

已经被**方案 A+**覆盖掉大半：A+ 同样「对方不用装 Python」，但体积更小（16 MB vs 40–80 MB）、
没有打包器特征、杀软误报低，而且 `python\python.exe` 还能被用户看懂/替换。
只有在你要把整个东西压成「一个图标点开就下载」的傻瓜程序时，才值得上 PyInstaller：

```
uv add --dev pyinstaller
uv run pyinstaller --noconfirm --clean --onedir --console ^
    --name wallhaven-gallery --add-data "src/wallhaven;wallhaven" ^
    --collect-all gallery_dl  src/wallhaven/wallpaper.py
```

要点：**必须 `--onedir`**（`--onefile` 每次启动解压到临时目录，大图+杀软容易出事）；
`--collect-all gallery_dl` 不能漏（它是子进程调用 `python -m gallery_dl`，漏了运行期才炸）；
仍然需要 Chrome。

## 方案 C：uv / pip 安装（给有 Python 环境的人）

现在 `pyproject.toml` 里 `[project.scripts] test = "test:main"` 是空壳，`test` 这个包名也不适合发布。
要正经发的话：

```toml
[project]
name = "wallhaven-gallery"
version = "0.3.1"
requires-python = ">=3.10"
dependencies = ["gallery-dl>=1.32.22", "pillow>=12.3.0", "requests>=2.34.2", "websocket-client>=1.9.2"]

[project.scripts]
wallhaven-gallery = "wallhaven.wallpaper:main"
wall-index = "wallhaven.build_index:main"
wall-login = "wallhaven.wallhaven_login:main"
danbooru-dl = "danbooru.fetch:main"
```

还要改的：三个脚本里 `sys.path.insert(0, ...)` + 扁平 `import wallpaper as W` 要换成相对导入
（`from . import wallpaper as W`），`__init__.py` 补 `main` 导出。之后：

```
uv build                       # 出 sdist + wheel
uv tool install dist/wallhaven_dl-0.3.1-py3-none-any.whl
# 或者直接发 git 仓库： uv tool install git+https://.../wallhaven-gallery
```

- 优点：一条命令装、好升级（`uv tool upgrade`）、没有 bat 壳子。
- 代价：要动导入结构，改完得重跑一遍索引回归（脚本里那堆 `sys.path` 是为了「直接 `python xxx.py`
  也能跑」才写的）。

## 方案 D：Docker / 服务端托管（多人共用）

```dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium \
 && apt-get clean
WORKDIR app
COPY requirements.txt . && RUN pip install --no-cache-dir -r requirements.txt
COPY wallhaven danbooru ./
ENV CHROME=chromium
CMD ["python", "-X", "utf8", "wallhaven/wallpaper.py"]
```

用 Docker 把宿主机的图片目录挂载到容器工作目录下的 `wallhaven/wallpaper`（宿主机源路径用相对路径，例如 `./pics`），配置走挂进容器的 `config.json`。

- 登录这一步麻烦：CDP 要真实浏览器过 Cloudflare，容器里得 headful + VNC（noVNC 或 x11vnc），
  或者**在宿主机登录好，把 `auth.json` 挂进容器**（推荐，省事）。
- 适合：几台机器/几个人共用一台常开机器，或者要定时跑（配 cron / 计划任务）。

---

## 横向对比

| | A+ 免安装版 | A 源码包 | B PyInstaller | C uv/pip | D Docker |
|---|---|---|---|---|---|
| 对方需要有 | Chrome | Python 3.10+ | Chrome | Python 3.10+ | Docker |
| 你现在的改动量 | **已完成** | 已完成 | 加 spec + 构建 | 改导入结构 | 加 Dockerfile |
| 体积（zip） | **17.0 MB** | 0.6 MB | 40–80 MB | 0.1 MB | 镜像 ~600 MB |
| 解压后 | 42 MB | 0.2 MB | 60–120 MB | — | — |
| 升级方式 | 重发 zip | 覆盖文件 | 重发 exe | `uv tool upgrade` | 拉新镜像 |
| 杀软误报 | 低 | 低 | 高 | 低 | 无 |
| 可移植（无 pyvenv.cfg） | 是 | 是 | 是 | 是 | N/A |
| 多人共用 | 差 | 差 | 差 | 一般 | 好 |

**建议：对外一律发 A+（16 MB，双击就能跑）。** A 只在确认对方本来就有 Python 时用，省点流量。
B 用不上——A+ 已经解决「不装 Python」这个核心诉求，而且更小、更干净、不触发打包器特征。
C 等要发到 GitHub 长期维护再说；D 等要定时/多机跑再说。

## 分发前必须确认的三件事

1. **凭据**：`apikey.txt`、`auth.json`、`.wallhaven_profile/` 一律不在包里（脚本已排除）。
2. **许可**：项目采用 MIT License，唯一来源是仓库根的 `LICENSE.txt`；`build_dist.py` 会把它和
   `THIRD_PARTY_NOTICES.md` 一起复制进两个发布包，不在打包脚本里另存一份。A+ 里各依赖的完整许可文本
   保留在其 `python\Lib\site-packages\*.dist-info\licenses\` 中，Python 运行时自带 `python\LICENSE.txt`；
   `gallery-dl`（GPL-2.0）只被仓库里可选的 Danbooru 脚本作为外部命令调用，不随图库发布包分发。
3. **礼貌参数**：默认 `sleep=1.0` 秒/请求、`count=300~500`，别让新用户上来就高频扫站——
   被限流（HTTP 429）的锅最后还是会找到你这里。

## 说明书（中英双语 PDF）

`<项目根>\tools\build_manual.py` 生成 `_manual-en.html` / `_manual-zh.html`（含缩放后的截图），用
Chrome / Edge `--print-to-pdf` 各出一份 A4 PDF，同时写等价的 `Manual-EN.md` / `Manual-ZH.md`。
`build_dist.py` 会在打包前自动跑这个脚本（`ensure_manuals()`），四份都拷进包根目录：
`Manual-EN.pdf` / `Manual-EN.md` / `Manual-ZH.pdf` / `Manual-ZH.md`。
找不到浏览器时只跳过 PDF、不中断打包，md 照常可用。

- **版本号只在 `tools/version.txt` 里写一次**：`build_dist.py` 的 `VERSION` 和
  `build_manual.py` 的 `VER` 都读它，改完重新打包，zip 名字和说明书封面自动同步。
  以前是两处硬编码，漏一处就出「zip 叫 0.4.9、封面写 0.4.8」。
- 截图来自工作目录的 `menu_ok.png`（筛选菜单）与 `lightbox.png`（看大图），按 1000px 宽转 JPEG
  再 base64 内嵌，所以 PDF 离线可看，约 700 KB。
- **中文文件名的坑**：zip 里是 UTF-8 名字，Win10 自带解压 / 7-Zip / Bandizip / WinRAR 都正常；
  很老的解压工具会显示乱码，必要时提醒用户用 7-Zip。

## 发布到 GitHub Release（自动化）

```powershell
uv run python tools\build_dist.py      # 打包，产物在 dist/wallhaven-gallery-<ver>*.zip
uv run python tools\release.py         # 打 tag（缺就补）→ 建/更新 release → 传附件
uv run python tools\release.py --dry-run   # 只看它要做什么，不动远端
```

- **版本号仍然只改一处**：`tools/version.txt`。`release.py` 用 `wallhaven-gallery-<ver>` 当 tag，
  附件从 `dist/` 里按前缀自动找，不用手填文件名。
- **仓库名从 `git remote get-url origin` 推导**：以后改仓库名只改 remote，`release.py` 里不写死
  owner/repo（`DEFAULT_REPO` 只是拿不到 remote 时的兜底）。
- **正文**：放 `docs/release-notes/<tag>.md`（英文在上、中文 `<details>` 折叠，见模板
  `docs/release-notes/wallhaven-gallery-0.5.1.md`）；没有这个文件时用
  「上一个 tag 到 HEAD 的提交列表」自动拼一段。
- **凭据**：脚本用 `git credential fill` 取 github.com 的 token——就是 `git push` 用的那一份，
  不读环境变量、不写盘、不回显。classic PAT 需要 `repo`；fine-grained 需要
  Contents 读写 + Metadata 只读。
- **幂等**：tag 已存在就跳过、release 已存在就 PATCH 正文、附件同名就跳过，
  所以发版到一半失败，重跑一遍即可。

### GitHub Actions 自动打包 / 发版

工作流：`.github/workflows/build-release.yml`，跑在 `windows-latest` 上。

**两种用法**

1. **打 tag = 自动发版**（主用法）：改 `tools/version.txt` → 提交推送 → 打 tag 并推送：

   ```powershell
   git add tools/version.txt docs/release-notes/wallhaven-gallery-<ver>.md
   git commit -m "release <ver>"
   git push
   git tag -a wallhaven-gallery-<ver> -m "wallhaven-gallery <ver>"
   git push origin wallhaven-gallery-<ver>
   ```

   Actions 自动：装 uv + Python 3.10 → `uv venv` + 装依赖 → `tools/build_dist.py`
   （会现生成中英说明书 PDF）→ 校验 `tools/version.txt` 与 tag 一致 → `gh release create`
   建 Release 并上传两个 zip（Release 已存在时改为 `gh release upload --clobber` + 更新标题/正文）。
   正文仍取 `docs/release-notes/<tag>.md`，没有这个文件就 `--generate-notes`。
   用的 `GITHUB_TOKEN`（workflow 里 `permissions: contents: write`），**不用配任何 secret**。

2. **手动运行（也能直接发版）**：Actions → Build & Release → Run workflow，有两个输入：

   - `release`：勾选（默认）= 打包完自动发 Release；取消 = 只打包，zip 在运行页面下方
     Artifacts 里下载（保留 7 天）。
   - `tag`：留空 = 用当前分支的代码，tag 自动取 `wallhaven-gallery-<tools/version.txt>`；
     远端没有这个 tag 时自动在当前提交上创建并推送，已有就校验它必须指向同一提交。
     填已有 tag（如 `wallhaven-gallery-0.5.4`）= 检出那个 tag 的代码重新打包，并更新它的 Release。

   「Use workflow from」选的是跑哪个分支上的 workflow 文件；要发布哪份代码看 `tag`
   （留空 = 当前分支）。

**注意**

- tag 推送、手动 Run workflow 都会触发；发布时 tag 必须和这次检出的 `version.txt` 一致。
- 手动触发会自己创建 tag（用 GITHUB_TOKEN，不会再触发本 workflow，不会循环）。
- 想重新发同一个版本：不要删/重打 tag，直接 Actions 里重跑（或本地 `tools/release.py`），
  已有 Release 会被更新而不是新建。
- `tools/build_dist.py` 自动调用 `tools/build_manual.py` 生成 PDF，CI 上依赖 Edge headless；
  工作流里有一步校验四个说明书文件，缺 PDF 会失败，避免发出缺说明书的包。
- Release 用 `gh` CLI（runner 自带），和本地 `tools/release.py` 的 tag 命名、正文、标题一致。


## 分级（purity）目录层与老图重分桶

- 目录变成 `<查询目录>/<分级>/ratio_x/res/`，`Config.split_by_purity` 控制
  （`off` / `search` / `image`），目录名由 `Config.purity_dir_names` 决定。
- 老图靠 `wallhaven/reclassify_purity.py` 补分级：API 拿 purity（200），
  **401 判 NSFW**（有效 key 下 sfw/sketchy 一定 200，这条实测过），结果写
  `purity_cache.json`。
- **跑了才知道的坑**：这台机器上 6 线程并发会让代理把每条请求拖到 10s 以上
  （单线程 0.3s/条）。所以默认 `--workers 1 --sleep 0.15` 反而最快，
  近千张约 8 分钟；别急着加并发。
- 索引页对应最多四级菜单（分类 → 分级 → 比例 → 分辨率），value 用段数区分有无分级层；
  同分类里混着「有分级目录」和「直接平铺」的老图时，平铺那批自动归「未知」。
