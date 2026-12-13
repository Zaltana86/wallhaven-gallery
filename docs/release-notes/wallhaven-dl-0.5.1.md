### Download
- **`wallhaven-dl-0.5.1-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-dl-0.5.1.zip` — slim build, requires Python 3.10+

### What changed in 0.5.1

**`toplist` no longer dies after six pages.** Wallhaven's rankings only cover
*the last month* by default, so `q=anime girl` + 1080p + 16:9 had **143 results / 6 pages**.
The same query over a year: **1783 results / 75 pages**. New `top_range` knob:

| `top_range` | results | last page |
|---|---|---|
| `""` (site default) / `"1M"` | 143 | 6 |
| `"3M"` | 458 | 20 |
| `"1y"` (new default) | 1783 | 75 |

It is optional and only sent for `toplist` / `favorites` / `views`; `""` or `null` sends
nothing and keeps the site default. Aliases `day` / `week` / `month` / `year` also work.

**Three thresholds that used to be hard-coded now live in `config.json`:**

| key | default | meaning |
|---|---|---|
| `top_range` | `"1y"` | ranking window for `toplist` / `favorites` / `views` |
| `empty_limit` | `15` | how many consecutive "this page is all already downloaded" pages before falling back |
| `random_fallback` | `true` | switch to `random` when a ranking is exhausted or hits `empty_limit`; `false` = stop with a hint instead |

**Fixes**
- Booleans written as strings (`"false"`, `"0"`, `"no"`, `"off"`) are read correctly —
  `"false"` used to be treated as `true`.
- `null` for a string option is treated as empty instead of becoming the literal `"None"`.
- An invalid `top_range` warns once and falls back to the site default instead of
  aborting the run.
- The startup line now reports what is actually sent:
  `排序 : toplist（topRange=1y）   目标: 300 张   空页阈值: 15 页`

### Notes
- Console output is in Chinese; the manual ships in English and Chinese (`Manual-EN.pdf` / `Manual-ZH.pdf`).
- NSFW requires a one-time sign-in via `run-login.cmd`.

**Full changelog**: https://github.com/Zaltana86/wallhaven-spider/commits/master

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-dl-0.5.1-portable.zip`** — Windows x64，解压双击即用，不用装 Python（16 MB）
- `wallhaven-dl-0.5.1.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**toplist 不再「六页就到底」**：Wallhaven 的榜单默认只看最近 **1 个月**，
`q=anime girl` + 1080p + 16:9 实测只有 **143 张 / 6 页**；同样的查询按 1 年算是
**1783 张 / 75 页**。新增 `top_range`：

| `top_range` | 结果数 | 最后一页 |
|---|---|---|
| `""`（站点默认）/ `"1M"` | 143 | 6 |
| `"3M"` | 458 | 20 |
| `"1y"`（新默认） | 1783 | 75 |

可选项，只对 `toplist` / `favorites` / `views` 生效；`""` 或 `null` = 不传，
按站点默认的最近一个月。也认 `day` / `week` / `month` / `year` 别名。

**三个原先写死在代码里的阈值，现在都在 `config.json`：**

| 键 | 默认 | 作用 |
|---|---|---|
| `top_range` | `"1y"` | 榜单时间范围（toplist / favorites / views） |
| `empty_limit` | `15` | 连续多少页「整页都是已下载的」才换策略 |
| `random_fallback` | `true` | 榜单翻到底 / 超过 `empty_limit` 时要不要自动切 `random`；`false` 只提示然后停 |

**修复**
- 配置里的布尔值写字符串（`"false"` / `"0"` / `"no"` / `"off"`）现在能正确读成 false
  —— 以前 `"false"` 会被当成 true。
- 字符串配置项写 `null` 不再变成字符串 `"None"`。
- `top_range` 写错只警告一次并按站点默认跑，不会直接把程序中断。
- 启动那一行会如实打出实际传参：
  `排序 : toplist（topRange=1y）   目标: 300 张   空页阈值: 15 页`

### 说明
- 控制台输出是中文，说明书有中英两份（`Manual-ZH.pdf` / `Manual-EN.pdf`）。
- 成人内容需要在 `run-login.cmd` 里登录一次。

</details>
