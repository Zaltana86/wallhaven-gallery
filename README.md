# wallhaven-gallery

![GitHub stars](https://img.shields.io/github/stars/Zaltana86/wallhaven-gallery?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20x64-6c757d?style=flat-square)
![Deps](https://img.shields.io/badge/runtime%20deps-4-2ea44f?style=flat-square)

English · [中文说明](README.zh-CN.md)

**[Download the latest release →](https://github.com/Zaltana86/wallhaven-gallery/releases/latest)**
— Windows x64, unzip, double-click `run-wallhaven.cmd`. No Python, no dependencies, no setup.

![Gallery demo](docs/demo.gif)

*Demo recorded with a small SFW-only gallery; no personal files or paths are shown.*

**wallhaven-gallery** is a Windows desktop companion for [wallhaven.cc](https://wallhaven.cc):
bulk-download wallpapers with your own queries, file every image into a real folder tree
(optional purity layer → aspect ratio → resolution), and browse the result in a local gallery
built for large libraries. The portable release bundles a trimmed Python runtime, so it works
out of the box.

## What's inside

- **Download & sort automatically** — official API or logged-in web channel, proxy autodetect,
  rate limiting, retries, cross-query deduplication, and real folders instead of a database.
- **Glass-dark local gallery** — responsive down to 1024 px, bilingual UI (English / 中文),
  multi-level filter tree with counts, masonry wall, and smooth interaction on 1,900+ images.
- **Hover zoom & quick actions** — hovering a card enlarges the image in place (paint-only,
  pauses while scrolling) and reveals favorite, library, and delete controls.
- **Full-screen lightbox** — previous/next paging within the current view, double-click 1:1 zoom
  and drag panning, language-aware captions, and wallpaper / favorite / library / reveal / delete
  actions in a floating dock.
- **Favorites and a dedicated slideshow library** — two independent lists. The library feeds
  Windows' native desktop slideshow and keeps playing after you close the app.
- **Local and private** — the viewer binds `127.0.0.1` only, protects its API with a per-launch
  token, and never sends telemetry anywhere.

## Quick start — portable release

1. Download **`wallhaven-gallery-*-portable.zip`** from the
   [latest release](https://github.com/Zaltana86/wallhaven-gallery/releases/latest) and unzip it.
2. Open `config.json` in Notepad and set at least `query`, `count`, and `proxy`.
3. *(Optional, required for NSFW)* Double-click `run-login.cmd` once and sign in. It saves
   `apikey.txt` and the browser session in `wallhaven/`.
4. Double-click `run-wallhaven.cmd`. Images are downloaded, sorted, and indexed automatically.
5. Double-click `run-serve.exe`. This small launcher starts the viewer with `pythonw.exe`, so
   **no console window appears**. The local gallery opens in a frameless Chrome window. Close
   that window to stop the viewer; the Windows slideshow keeps running if you started it.
   (`run-serve.cmd` is still shipped as a compatibility entry that forwards to `run-serve.exe`;
   double-clicking a `.cmd` briefly flashes its own console window, so prefer the `.exe`.)

The slim zip (`wallhaven-gallery-*.zip`) contains the same app but expects Python 3.10+ on
your machine. Run `setup.cmd` once, then use the same `run-*.cmd` files and `run-serve.exe`.

## Run from source

Requirements: Python 3.10+ on Windows 10/11 x64, Chrome or Edge (for printing manuals and
opening the gallery window).

```powershell
# 1. install dependencies
uv sync                              # or: pip install -r requirements.txt

# 2. create your config from the commented template
copy config.example.json config.json

# 3. sign in once and capture the API key (needed for NSFW)
python src\wallhaven\wallhaven_login.py

# 4. download + auto-sort + rebuild the gallery index
python src\wallhaven\wallpaper.py

# 5. open the local gallery (Chrome --app window)
python src\wallhaven\wall_serve.py
```

Useful `wall_serve.py` options:

| Option | Meaning |
|---|---|
| `--port PORT` | Listen on a specific local port (`0` = reuse the saved port or pick one) |
| `--no-open` | Start the HTTP server only; open the printed URL yourself |
| `--hide-console` | Legacy option for old `.cmd` launchers: hide the console when the slideshow starts. Not needed with `run-serve.exe` — it runs on `pythonw.exe`, so there is no console at all |

## Gallery guide

### Top bar

From left to right: the gallery title, the filter dropdown, the `Showing X / Y` counter,
**Favorites**, **Slideshow library**, **Start / Stop slideshow**, and the **中 / EN** language
switch. The bar floats over the wall while scrolling.

- The counter turns blue when a filter is active.
- Favorites and library counts update immediately.
- The language switch changes static labels, captions, and tooltips without reloading.

### Cards, hover zoom, and filters

- Hovering a card zooms the thumbnail to **109%** inside its frame, adds a soft border glow and
  bottom gradient, and slides in the action buttons.
- `♡` favorites the image; `♡` becomes `♥` and stays visible. `▤` adds it to the slideshow
  library and changes to a blue `✓`; clicking it again removes the image after confirmation.
  `✕` deletes the original from disk after confirmation.
- Clicking a card opens the lightbox. `Enter` / `Space` does the same when the card has keyboard
  focus. `Ctrl` / `Cmd` / `Shift`-click or middle-click opens the original in a new browser tab.
- Cards are native buttons, so Chrome no longer shows a long URL preview bubble in the bottom-left
  corner while you hover them.
- Hover effects are driven only for the card under the pointer and pause during scrolling, keeping
  wheel scrolling responsive on very large walls.
- The filter dropdown is a multi-select tree: **category → purity → ratio → resolution**. Use the
  small arrows to expand a branch, check rows to include them, and clear everything with **All**.
  Parent selections include their children; counts are shown on the right. Selected filters are
  stored in the URL hash, so a refresh keeps the current view.

### Lightbox shortcuts

| Action | Control |
|---|---|
| Open selected card | Click, or `Enter` / `Space` |
| Previous / next image | `←` / `→`, or the side arrows |
| Close lightbox | `Esc`, or the top-right `✕` |
| Zoom to 1:1 | Double-click the image |
| Pan while zoomed | Drag the image |
| Reset zoom | Double-click again (also resets when changing image or closing) |
| Set as wallpaper | **Set as wallpaper** in the bottom dock |
| Favorite / add to library | **♡ Favorite** / **▤ Add to library** (labels reflect current state) |
| Show in Explorer / delete | **Show in folder** / **Delete** |

Paging stays within the list you opened the lightbox from: the current filtered grid, Favorites,
or the slideshow library. Adjacent images are preloaded, and large preloads are released when the
lightbox closes. The dock shows index, resolution, file size, purity, ratio, and bucket, in the
currently active language.

### Favorites vs. slideshow library

They are deliberately separate: favoriting does not change what plays on your desktop, and
removing something from the library does not un-favorite it.

- **Favorites** (`♥ Favorites`): a scratch collection for images you like. Click a tile to open
  it in the lightbox; use its `×` to un-favorite. This panel is not what Windows plays.
- **Slideshow library** (`▤ Library`): the actual playlist handed to Windows' built-in desktop
  slideshow.
  - `every [N] s` sets the interval from 1 to 86,400 seconds. Changing it while a slideshow is
    running applies immediately and restarts the slideshow from its first image.
  - **Start / Stop slideshow** hands the library to Windows. It keeps rotating after you close
    the gallery; **Stop** leaves the current image as your wallpaper.
  - **Import favorites** copies favorites into the library, skipping duplicates.
  - **Clear** empties the library only; image files and favorites stay.
  - Adding or removing images while a slideshow is running is saved immediately and appears in
    the `_slideshow` folder, but takes effect on the next start.
- Manually setting a wallpaper stops the running slideshow. Setting a single image never deletes
  your library.

### Deleting images

Every delete asks for confirmation first. Confirming removes the original file, its cached
thumbnail, its `_slideshow` hard link (if present), removes it from favorites and the library in
the saved state, and rebuilds the gallery index. This cannot be undone.

### State files and cache

- `src/wallhaven/app_state.json` (next to `wall_serve.py`; portable: `wallhaven/app_state.json`)
  stores `favorites`, `slides`, `interval`, `running`, and the last `port`. It is ignored by git.
- Windows' slideshow folder is `_slideshow/` under the image root. It contains hard links (or
  copies across drives) and is excluded from the gallery index.
- Thumbnails live in each collection's `_thumbs/` cache and are generated/reused automatically.
- Only the nearby viewport keeps decoded thumbnail backgrounds; far-off images are released and
  restored in batches as you scroll back.

## Configuration: `config.json`

Looked up in this order: `config.json` in the repo root → `src/wallhaven/config.json` → the same
two names with a `.jsonc` extension. Relative paths resolve against the config file's directory.
The repo root ships only the commented template; the release zip includes a clean, comment-free
`config.json` plus the commented `config.example.json` for reference.

The parser tolerates `#`, `//`, and `/* */` comments through
`src/wallhaven/common/jsonc.py` without touching `#` inside strings or `//` in URLs. Standard JSON
editors treat `.json` as strict JSON, so name a commented file `config.jsonc` if you want syntax
highlighting and validation to agree.

### Everyday options

| Key | Meaning |
|---|---|
| `query` | Search terms using wallhaven's query syntax; empty string = no keyword filter |
| `queries` | List of queries, each downloaded into its own directory; overrides `query` when non-empty |
| `count` | Target number of images per query |
| `purity` | Three digits for SFW / sketchy / NSFW: `"100"`, `"010"`, `"001"`, `"111"` = all |
| `categories` | Three digits for general / anime / people: `"010"` = anime only |
| `atleast` | Minimum resolution, e.g. `"1920x1080"`; `""` = no limit |
| `ratios` | Aspect-ratio filter such as `"16x9"`; `""` = any (supported list below) |
| `sorting` | `toplist`, `favorites`, `views`, `date_added`, `random`, or `relevance` |
| `top_range` | Ranking window for `toplist` / `favorites` / `views`: `1d`, `3d`, `1w`, `1M`, `3M`, `6M`, `1y`; aliases `day/week/month/year` accepted; `""` / `null` = site default (one month) |
| `empty_limit` | Consecutive "already downloaded" pages tolerated before switching to `random` (default 15) |
| `random_fallback` | `true` = switch to `random` when a ranking runs out or hits `empty_limit`; `false` = stop with a hint |
| `proxy` | `"auto"`, `""` for direct, or an explicit URL such as `"http://127.0.0.1:7890"` |
| `sleep` | Base delay between requests in seconds; keep at 1.0 or above to avoid HTTP 429 |
| `out_root` | Image output directory, relative to the config file |
| `split_by_purity` | `"off"` (default) / `"search"` (one folder per search purity) / `"image"` (one folder per image purity; set this for the `全年龄` folders shown in examples) |
| `ratio_merge` | Merge visually close ratios in directory names; default `{"16x10": "16x9"}`, `{}` keeps them separate |
| `purity_dir_names` | Folder names for each purity bucket; defaults are Chinese (`全年龄`, `擦边`, `NSFW`, `未知`) and can be mapped to English before the first download |

### Advanced options

| Key | Meaning |
|---|---|
| `source` | `"wallhaven"` (official API, API key), `"wallhaven-web"` (browser session), `"konachan"`, or `"safebooru"` (SFW only) |
| `exclude` / `colors` | Extra negative search terms; optional comma-separated hex color filters |
| `allow_anonymous_fallback` | Silently fall back to anonymous API access when no API key exists (default `true`) |
| `retries` | Retries per failed image download (default 3) |
| `split_by_ratio` / `split_by_resolution` | Add `ratio_<ratio>/` and `<bucket>/` folders from actual pixels (both `true` by default) |
| `make_wall` / `make_index` | Generate thumbnail cache and rebuild the gallery index after a run (both `true` by default) |
| `index_root` / `index_out` | Root scanned for the gallery and output HTML path; changing `out_root` updates these unless explicitly set |
| `dedup` / `archive_file` | Skip already-downloaded work IDs across queries/runs; archive defaults to `.downloaded.txt` |
| `log_file` / `log_level` | Log destination and verbosity (`INFO` by default) |
| `username` / `password` / `email` | Optional login-script credentials; stored in plain text in `config.json`, never share that file |

Supported `ratios` values: `16x9`, `16x10`, `21x9`, `32x9`, `4x3`, `5x4`, `3x2`, `2x1`, `9x16`,
`10x16`, `3x4`, `2x3`, `1x1`. Anything else is ignored by wallhaven's API.

**What a query looks like:**

```text
"anime girl"              space = AND, all terms must match
"anime OR scenery"        either term
"anime -monochrome"       exclude a term
"!anime"                  exact tag, do not expand aliases
"@someone"                uploader
"id:ogwo8l"               a specific work
"like:ogwo8l"             similar works
"type:png"                PNG only
"ratio:16x9"              aspect ratio
"resolution:>=1920x1080"  minimum resolution
```

**Proxy:** `"auto"` checks the system proxy first, then common local ports `7890 / 7897 / 10809`.
If it still times out, find the "HTTP port" or "mixed port" in your proxy client and enter it
explicitly in `proxy`.

**Output layout:** with `split_by_purity: "image"` a download lands as
`<out_root>/<query>/<purity>/ratio_<ratio>/<bucket>/<file>`. With `split_by_purity: "off"` the
purity layer is omitted. Ratios and buckets are computed from actual pixels, which keeps the
folders consistent even when the search itself did not filter them.

### Getting a token (only needed for NSFW)

- **Manual:** sign in at wallhaven.cc → **Settings → Account** → copy the **API Key** → paste it
  as the only line of `src/wallhaven/apikey.txt` (create the file if needed).
- **Script:** run `python src\wallhaven\wallhaven_login.py` and sign in once. It writes
  `apikey.txt` and `auth.json` and validates them online. Add `--register` to open the sign-up
  page, `--key-only` to refresh just the API key, or `--keep-open` to leave Chrome open.

`apikey.txt` and `auth.json` are account credentials: **do not commit or share them**. They are
ignored by git. Console output across the downloader is in Chinese.

## More tools in this repository

| Script | Purpose |
|---|---|
| `src/wallhaven/wallpaper.py` | Main downloader, sorter, thumbnail cache builder, and index trigger |
| `src/wallhaven/wall_serve.py` | Local gallery + wallpaper + slideshow service |
| `src/wallhaven/build_index.py` | Rebuild the gallery manually; supports `-o OUT` and `--each` for per-collection pages |
| `src/wallhaven/reorganize.py` | Re-bucket an existing collection by ratio/resolution; `--dry-run`, `--rebuild`, `--min-group N`; pass a single image collection, not the whole `wallpaper/` root |
| `src/wallhaven/reclassify_purity.py` | Query wallhaven and add/move images into purity folders; dry-run by default, `--apply` to move, `--limit`, `--workers`, `--refresh-unknown`, `--api-only` |
| `src/wallhaven/wallhaven_login.py` | Chrome DevTools based login and API-key capture |
| `src/danbooru/fetch.py` | Separate Danbooru batch downloader (needs `gallery-dl` and usually a proxy) |
| `src/bilibili/bili_comments.py` | Bilibili comment exporter to CSV (configure inside the script) |

## Build, test, and release

Build scripts live in `tools/` rather than `src/`: everything under `src/` is copied into the
release zip, while `tools/` and `docs/` never ship.

```powershell
uv sync
uv run python tools\build_dist.py          # manuals (EN + ZH) + slim zip + portable zip
uv run python tools\build_manual.py        # manuals only (Chrome/Edge prints the PDFs)
```

- `tools/version.txt` is the single version source for the manuals, zip names, and release tag.
- `tools/build_manual.py` generates `Manual-EN.*` / `Manual-ZH.*` (HTML → PDF via Chrome/Edge).
- `tools/build_dist.py` creates `dist/wallhaven-gallery-<ver>.zip` (slim) and
  `dist/wallhaven-gallery-<ver>-portable.zip` (bundled runtime).
- `tools/release.py` is a local fallback that uploads an existing build to GitHub Releases using
  a stored git credential.
- `.github/workflows/build-release.yml` builds both zips on `windows-latest` when a
  `wallhaven-gallery-<version>` tag is pushed and publishes a GitHub Release using
  `docs/release-notes/<tag>.md` as its body.
- `tools/record_gif.py` is a small screen-to-GIF helper for manual recordings; the committed
  README GIF shows the SFW demo flow (hover zoom, lightbox actions, favorites/library panels,
  filter tree).

The portable runtime is inferred from `.venv/pyvenv.cfg`'s `home=` entry; override it with the
`WDLD_RUNTIME` environment variable.

## Directory layout

```text
config.example.json             commented config template
src/wallhaven/                  runtime code: downloader, viewer, index, login
src/wallhaven/wallpaper/        default image output (ignored) + generated wall.html
src/wallhaven/common/jsonc.py   comment-tolerant JSON helper
src/wallhaven/app_state.json    favorites, library, interval, port (ignored)
src/danbooru/                   Danbooru downloader
src/bilibili/                   Bilibili comment exporter
src/HANDOFF.md                  development notes and gotchas (Chinese)
tools/                          build, manual, release, and GIF recording helpers
docs/demo.gif                   README showcase animation (SFW-only demo gallery)
docs/social-preview.png         ready-to-upload 1280×640 GitHub social preview card
docs/release-notes/             release bodies used by GitHub Actions
docs/I18N.md                    i18n rules and the "never translate" list
docs/PROMO.md                   maintainer promotion notes
dist/                           generated release zips (ignored)
```

## Notes and troubleshooting

- Things under `src/` are what ships; `docs/` and `tools/` never reach end users.
- Local viewing and favorites only — no site content is redistributed. Respect wallhaven's terms
  of service and the copyright of the images.
- **No NSFW images:** run the login script again; make sure your wallhaven account has NSFW
  enabled. API keys are read from `apikey.txt`, not from `config.json`.
- **HTTP 429:** wallhaven rate-limits; wait 10–30 minutes and raise `sleep`. Already-downloaded
  images are skipped by the dedup archive.
- **First page returns 0 new images:** the query may already be exhausted — use
  `sorting: "random"` or a new query.
- **A `.cmd` window flashes and disappears:** non-ASCII path or antivirus block — move the folder
  to a plain ASCII path and add an exclusion.
- **Broken thumbnails / blank gallery:** keep the folder intact and run `run-serve.exe` again; it
  rebuilds a stale index and regenerates missing `_thumbs/`.
- **Antivirus flags the app:** it launches Chrome and writes the wallpaper registry key; add an
  exclusion for the folder.
- To uninstall, delete the folder. Nothing is stored in the registry permanently.

## Star

If this saved you some time, a star is a one-click thank-you. There is no backend and nothing
depends on me, so stars and issues are the only signal that the project still gets maintained.
Bug reports and awkward-configuration notes are more useful than a star alone.

Stand-alone pieces worth lifting (see `LICENSE.txt` — free to use, keep the attribution):

| File | What you can lift |
|---|---|
| `src/wallhaven/common/jsonc.py` | ~100 lines of JSON comment stripping (`#` / `//` / `/* */`) that leaves those characters alone inside strings |
| `src/wallhaven/build_index.py` | Directory-tree → category/purity/ratio/resolution tree modelling, CSS multi-column masonry, paint-only hover zoom, viewport thumbnail windowing |
| `tools/build_dist.py` | Shipping a portable app with python-build-standalone as the runtime — no PyInstaller, no packer signature, ~40 MB trimmed to a ~16 MB zip |
| `src/wallhaven/wall_serve.py` | Local `127.0.0.1` server + Chrome `--app` frameless window as the client; closing the window kills the process. No Electron |
