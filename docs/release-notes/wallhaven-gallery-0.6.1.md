### Download
- **`wallhaven-gallery-0.6.1-portable.zip`** — Windows x64, unzip and double-click, no Python needed
- `wallhaven-gallery-0.6.1.zip` — slim build, requires Python 3.10+

### What's new

**The gallery viewer now starts from `run-serve.exe` with no console window.** The new tiny
launcher runs `wall_serve.py` through `pythonw.exe` (the bundled runtime in the portable build,
or `.venv\Scripts\pythonw.exe` in the slim build), so double-clicking it shows no black console
window at all. Extra arguments such as `--port 8765` or `--no-open` are forwarded.

`run-serve.cmd` is still included under its old name as a compatibility entry that forwards to
`run-serve.exe`. Because `.cmd` itself is a console script, double-clicking it briefly flashes a
console window — use `run-serve.exe` for the console-free launch.

The portable runtime now keeps `pythonw.exe` for the launcher. The bilingual manuals, READMEs
and in-app hints have been updated to refer to `run-serve.exe`. The launcher also has a
custom anime-style icon supplied by the project owner.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-0.6.1-portable.zip`** — Windows x64，解压双击即用，不用装 Python
- `wallhaven-gallery-0.6.1.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**看图程序改用 `run-serve.exe` 启动，不再有黑窗口。** 这个小型启动器通过 `pythonw.exe`
（免安装版用内置运行时，轻量版用 `.venv\Scripts\pythonw.exe`）运行 `wall_serve.py`，
双击后全程没有控制台窗口；`--port 8765`、`--no-open` 等参数会原样转发。

`run-serve.cmd` 保留原文件名作为兼容入口，内部转调 `run-serve.exe`。由于 `.cmd` 自身由
cmd.exe 解释执行，双击它仍会闪一下黑框；想要无黑窗口请用 `run-serve.exe`。

便携运行时为启动器保留了 `pythonw.exe`。中英文说明书、README 和程序内提示都已改为
`run-serve.exe`。启动器也换上了新的二次元风格头像图标（素材由项目所有者提供）。

</details>
