### Download
- **`wallhaven-dl-0.4.9-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-dl-0.4.9.zip` — slim build, requires Python 3.10+

### What's in 0.4.9

- **Build pipeline collapsed into one command**: `tools/build_dist.py`, no flags, produces both
  zips; the manual (HTML / PDF) is generated automatically; the version number lives in exactly
  one place (`tools/version.txt`) so zip names and the manual cover can no longer disagree.
- **Fixed the three `run-*.cmd` not starting at all** — a parenthesis inside a parenthesized
  block broke cmd parsing, so `run-wallhaven.cmd`, `run-login.cmd` and `run-serve.cmd` all failed.
- **Release `config.json` now defaults to `sorting=toplist`**, so a fresh install always gets
  images on the first run.
- **i18n**: English README, bilingual manual (EN/ZH PDF), UI language switch, full localization
  of `wall.html`; console output and the shipped `.cmd` hints were turned back to Chinese, since
  the audience is Chinese-speaking users.
- **Build scripts moved out of `src/`** into `tools/`, so they can never end up inside a package.

> Backfilled release: this version was tagged at the time but never published here. The binaries
> are rebuilt from the `wallhaven-dl-0.4.9` tag, so they match the source exactly (no
> `top_range` / `empty_limit` — those arrive in 0.5.1, where `toplist` also stops ending after
> six pages).

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-dl-0.4.9-portable.zip`** — Windows x64，解压双击即用，不用装 Python（16 MB）
- `wallhaven-dl-0.4.9.zip` — 轻量版，需要 Python 3.10+

### 这版有什么

- **打包收成一条命令**：`tools/build_dist.py`，不带参数，一次出两个包；说明书（HTML / PDF）
  自动生成；版本号只有 `tools/version.txt` 一处来源，「zip 叫 0.4.9、封面写 0.4.8」这种
  不一致不会再发生。
- **修好了三个 `run-*.cmd` 一个都打不开**：cmd 在括号块里写了括号，解析直接崩，
  `run-wallhaven.cmd` / `run-login.cmd` / `run-serve.cmd` 全部失效。
- **发布版 `config.json` 默认 `sorting=toplist`**，新装第一次跑就一定能下到图。
- **国际化**：英文 README、中英双语说明书（两份 PDF）、UI 中英切换、`wall.html` 显示层
  全量本地化；控制台和随包 `.cmd` 的提示改回中文（使用者是中文用户）。
- **构建脚本搬出 `src/`** 到 `tools/`，任何情况下都不会被打进包里。

> 补档发版：这版当时只打了 tag，没有在这里建 release。两个 zip 是从
> `wallhaven-dl-0.4.9` tag 重新构建的，和源码完全对得上（没有 `top_range` /
> `empty_limit` —— 那两个是 0.5.1 才加的，0.5.1 里 `toplist` 也不会再六页就到底）。

</details>
