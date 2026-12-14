### Download
- **`wallhaven-gallery-0.5.2-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-gallery-0.5.2.zip` — slim build, requires Python 3.10+

### What's new

**Renamed.** The package / tag / release prefix is now `wallhaven-gallery` instead of
`wallhaven-dl`, and the repository moved to `Zaltana86/wallhaven-gallery`. Code is identical to
0.5.1 — only the names changed:

- zip names, the folder inside the zip, the manual title and the release tag all follow the new name;
- `run-wallhaven.cmd` / `run-login.cmd` / `run-serve.cmd` keep their names (they refer to the site, not the app);
- already-published `wallhaven-dl-*` releases stay as they are; old links keep working through
  GitHub's redirect.

Everything from 0.5.1 ships here too: `top_range` (rankings are no longer limited to one month,
so `toplist` stops ending after six pages), `empty_limit`, `random_fallback`, and the fixes for
string booleans / `null` options / invalid `top_range`.

`tools/release.py` now reads the repo slug from `git remote origin`, so a future rename needs no
code change.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-0.5.2-portable.zip`** — Windows x64，解压双击即用，不用装 Python（16 MB）
- `wallhaven-gallery-0.5.2.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**改名。** 包名 / tag / release 前缀从 `wallhaven-dl` 改成 `wallhaven-gallery`，仓库也搬到了
`Zaltana86/wallhaven-gallery`。代码和 0.5.1 完全一样，只改了名字：

- zip 名、zip 里的目录名、说明书标题、release tag 全部跟着新名字；
- `run-wallhaven.cmd` / `run-login.cmd` / `run-serve.cmd` 保持原样（它们指的是站点，不是程序名）；
- 已经发出去的 `wallhaven-dl-*` 老 release 不动，旧链接靠 GitHub 的重定向继续可用。

0.5.1 的内容也都在这一版里：`top_range`（榜单不再只看一个月，`toplist` 不会再六页就到底）、
`empty_limit`、`random_fallback`，以及字符串布尔值 / `null` 配置项 / 非法 `top_range` 的修复。

`tools/release.py` 现在从 `git remote origin` 取仓库名，以后再改仓库名不用动代码。

</details>
