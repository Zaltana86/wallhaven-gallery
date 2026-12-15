# wallhaven spider + local gallery

![GitHub stars](https://img.shields.io/github/stars/Zaltana86/wallhaven-gallery?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20x64-6c757d?style=flat-square)
![Deps](https://img.shields.io/badge/runtime%20deps-4-2ea44f?style=flat-square)

English · [中文说明](README.zh-CN.md)

**[Download the latest release →](https://github.com/Zaltana86/wallhaven-gallery/releases/latest)**
— Windows x64, unzip, double-click `run-wallhaven.cmd`. No Python, no dependencies, no setup.

![demo](docs/demo.gif)

Bulk-download wallpapers from [wallhaven.cc](https://wallhaven.cc) with your own query, and
every image lands in its own place — `anime_girl/全年龄/ratio_16_9/4K/` — sorted by
**purity → aspect ratio → resolution** automatically instead of piling up in one folder.

Then open the built-in gallery: dark glass UI, hover zoom, facet menu, full-screen lightbox,
favorites, one-click Windows slideshow, delete in place.

| Why this one | |
|---|---|
| **No Python needed** | 16 MB portable zip with a trimmed CPython inside. Unzip, double-click |
| **Real folders, not a database** | `<query>/<purity>/ratio_x/<resolution>/` — works with Explorer, Everything, any image viewer |
| **Local only** | binds `127.0.0.1`; no server, no telemetry, no account of mine |

| What | Where |
|---|---|
| Download | `src/wallhaven/wallpaper.py` |
| View / set as wallpaper / favorites / slideshow | `src/wallhaven/wall_serve.py` |
| Sign in and grab the API token | `src/wallhaven/wallhaven_login.py` |
| Rebuild the index page | `src/wallhaven/build_index.py` (runs automatically after a download) |
| Other scrapers | `src/danbooru/` (needs a proxy), `src/bilibili/` (comment export) |

## Quick start

Python 3.10+.

```powershell
# 1. dependencies
uv sync                              # or: pip install -r requirements.txt

# 2. config: the repo only ships the commented template
copy config.example.json config.json

# 3. sign in once to get a token (required for NSFW)
python src\wallhaven\wallhaven_login.py

# 4. download
python src\wallhaven\wallpaper.py

# 5. view (local server + frameless window)
python src\wallhaven\wall_serve.py
```

`wall_serve.py` binds to `127.0.0.1` only; close the window and the process exits.

## Configuration: `config.json`

Looked up in this order: `config.json` in the repo root → `src/wallhaven/config.json`
→ the same two names as `config.jsonc`. Relative paths resolve against the config file's
own directory.

Two files, two jobs:

| File | Content | Who reads it |
|---|---|---|
| `config.json` | **Plain valid JSON, no comments** — edit this one | Ships in the release zip, editable in Notepad |
| `config.example.json` | Full template with `#` comments — for reading | Repo root and every release zip |

JSON (RFC 8259) has no comment syntax. `json.loads` on a file with `#` throws
`JSONDecodeError: Expecting property name enclosed in double quotes`, and VS Code / IDEA /
online validators all enforce the spec — so **the config you ship must be clean**, with the
commented version kept separately for reference.

The program itself still tolerates comments: `src/wallhaven/common/jsonc.py` strips
`#` / `//` / `/* */` before handing text to `json.loads`, and does not touch `#` inside
strings or the `//` in `https://…`. Existing configs with comments keep working.

**Want comments without the editor turning red?** Name the file `config.jsonc`
(VS Code and IDEA treat it as JSONC natively).

| Key | Meaning |
|---|---|
| `query` | Search terms, syntax below |
| `queries` | Multiple queries, one output directory each (overrides `query`) |
| `count` | Images per query |
| `purity` | Three digits: SFW / sketchy / NSFW. `"111"` = all (NSFW needs a token) |
| `categories` | Three digits: general / anime / people. `"010"` = anime only |
| `atleast` | Minimum resolution, `""` = no limit |
| `ratios` | `"16x9"` etc.; `""` = no limit |
| `sorting` | `toplist` / `favorites` / `views` / `date_added` / `random` (use `random` to keep getting new images) |
| `top_range` | Optional ranking window for `toplist` / `favorites` / `views`: `1d` / `3d` / `1w` / `1M` / `3M` / `6M` / `1y` (aliases `day` / `week` / `month` / `year` accepted). Empty `""` or `null` sends nothing and leaves the site default of one month; default here is `1y` |
| `empty_limit` | How many consecutive "everything on this page is already downloaded" pages to tolerate before switching to `random`; default `15`, raise it for a big library |
| `random_fallback` | `true` (default) auto-switches to `random` when a fixed ranking is exhausted or hits `empty_limit`; `false` stops with a hint instead |
| `proxy` | `"auto"` / `"http://127.0.0.1:7890"` / `""` |
| `sleep` | Seconds between requests; keep it at 1.0 or above or you will hit 429 |
| `out_root` | Image directory, relative to the config file |
| `username` / `password` / `email` | Optional, login script only; leave empty to sign in interactively |

**Query syntax** (wallhaven's own, not fuzzy search):

```
"anime girl"              space = AND, all terms must match
"anime OR scenery"        either
"anime -monochrome"       exclude
"@someone"                uploader
"id:ogwo8l"               specific work
"like:ogwo8l"             similar to
"type:png"                png only
"ratio:16x9"              aspect ratio
"resolution:>=1920x1080"  resolution
```

**Proxy**: `"auto"` checks the system proxy, then common ports `7890 / 7897 / 10809`.
If you do not know your port, look for "HTTP port" / "mixed port" in your proxy client.

**Where the token lives**: `src/wallhaven/apikey.txt` (32 alphanumerics, API auth) and
`src/wallhaven/auth.json` (browser session). These are account credentials — **do not commit,
do not share**; `.gitignore` already excludes them. The login script validates online after
capturing, and only prints `在线校验通过：purity=sfw,sketchy,nsfw` when it actually works.
Console output across the project is in Chinese.

**Two ways to get a token** (pick one):
- **Manual**: sign in at wallhaven.cc → **Settings → Account**, copy the **API Key**, and paste it
  as the only line of `src/wallhaven/apikey.txt` (create the file if it does not exist).
- **Script**: run `src/wallhaven/wallhaven_login.py` and sign in — it writes `apikey.txt` and also
  `auth.json` (needed only for `"source": "wallhaven-web"`).

## Directory layout

```
config.example.json             config template with # comments
src/wallhaven/                  runtime code: scraper / viewer / index / login
src/wallhaven/common/jsonc.py   comment-stripping helper (config reading + packaging)
src/danbooru/                   danbooru scraper
src/bilibili/                   bilibili comment scraper
src/HANDOFF.md                  development notes and gotchas (Chinese)
tools/                          build scripts, not shipped: build_dist.py, build_manual.py
docs/I18N.md                    i18n rules and the "never translate" list
dist/                           generated release zips (not tracked)
wallpaper/                      downloaded images (not tracked)
```

## Build and distribute

```powershell
python tools\build_dist.py              # manual + both zips, one command
python tools\build_manual.py            # manual only (also prints the PDFs itself)
```

`build_dist.py` runs `build_manual.py` for you, so the manual is never stale — it writes the
HTML, the Markdown and prints both PDFs with Chrome/Edge, then bundles the four files
(`Manual-EN.pdf/.md`, `Manual-ZH.pdf/.md`) into the zip.

With an activated venv either form works; `uv run` also works because `pyproject.toml`
declares `[tool.uv] package = false` (this repo is a script collection, not a library —
without that line `uv run` tries to build `src/spider/` and fails):

```powershell
uv sync
uv run python tools\build_dist.py
```

The release zip ships the manual in **English and Chinese** (`Manual-EN.*`, `Manual-ZH.*`),
a comment-free `config.json` beside the commented `config.example.json`, and English-only
`.cmd` launchers — Chinese `echo` turns into mojibake on non-Chinese Windows. The gallery
UI itself switches between English and Chinese at runtime (button in the top bar).

Build scripts live in `tools/` rather than `src/`: everything under `src/` is copied
verbatim into the release zip, so a build script placed there would have to blacklist
itself. The rule is one line — **will this file end up inside the zip?** If yes, `src/`;
if no, `tools/`.

The portable runtime is inferred from `.venv/pyvenv.cfg`'s `home=` entry; override with the
`WDLD_RUNTIME` environment variable.

## Notes

- Things under `src/` are what ships; `docs/` and `tools/` never reach end users.
- Local viewing and favorites only — no site content is redistributed. Respect wallhaven's
  terms of service and the copyright of the images.
- The default request interval is 1 second. On 429, wait 10–30 minutes; already-downloaded
  images are never re-fetched.

## Star

If this saved you some time, a star is a one-click thank you.

There is no backend and nothing depends on me, so stars and issues are the only signal that
the project is still worth maintaining — without them it stops at "good enough for my own
use" and both compatibility and docs quietly rot. If something feels off, an issue is worth
more than a star.

A few pieces that stand alone (see `LICENSE.txt` — free to use, keep the attribution):

| File | What you can lift |
|---|---|
| `src/wallhaven/common/jsonc.py` | ~100 lines of JSON comment stripping (`#` / `//` / `/* */`) that leaves those characters alone inside strings — lighter than pulling in json5 |
| `src/wallhaven/build_index.py` | Modelling a directory tree as a category → purity → ratio → resolution menu; CSS multi-column masonry instead of JS layout math |
| `tools/build_dist.py` | Shipping a portable app with python-build-standalone as the runtime — no PyInstaller, no packer signature, 42 MB down to 16 MB |
| `src/wallhaven/wall_serve.py` | Local `127.0.0.1` server plus a Chrome `--app` frameless window as the client; closing the window kills the process. No Electron |
