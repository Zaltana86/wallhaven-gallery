# wallhaven-gallery

![GitHub stars](https://img.shields.io/github/stars/Zaltana86/wallhaven-gallery?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20x64-6c757d?style=flat-square)
![Deps](https://img.shields.io/badge/runtime%20deps-4-2ea44f?style=flat-square)

English · [中文说明](README.zh-CN.md)

**[Download the latest release →](https://github.com/Zaltana86/wallhaven-gallery/releases/latest)**
On Windows x64, choose **`-portable.zip`**, extract the entire archive and open `run-serve.exe`. Python is included.

**Already have a gallery?** [Upgrade an existing installation](#updating-the-gallery) · [0.9.1 release notes](docs/release-notes/wallhaven-gallery-0.9.1.md). The 0.9.0 release page now hosts the 0.9.1 Windows builds. GitHub’s source archives still correspond to 0.9.0.

![Gallery demo](docs/demo.gif)

*0.7.0 demo (1152×648, SFW-only sample gallery): folder picker and local-library scan progress,
masonry hover and scroll, local-library lightbox filename, shared favorites and the slideshow library.
No personal files or paths are shown.*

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
- **Local libraries** — register any folder of images from `▦ Local library`. Each folder gets the
  same gallery, filters, favorites and slideshow features while its files stay exactly where they are.
- **Built for large folders** — a JavaScript masonry grid lays out cards independently and creates
  card controls on demand, while missing thumbnails are generated in parallel under a memory cap
  with live progress in the status line. Existing thumbnails are reused on later scans.
- **Local and private** — the viewer binds `127.0.0.1` only, protects its API with a per-launch
  token, and never sends telemetry anywhere.
- **One-click updates** — Starting with 0.9.1, official portable builds can download, verify and install future releases. Slim builds link to the download page.

## Quick start — portable release

1. Download **`wallhaven-gallery-*-portable.zip`** from the
   [latest release](https://github.com/Zaltana86/wallhaven-gallery/releases/latest) and extract it to a writable folder. You only need one ZIP.
2. Double-click `run-serve.exe`. In **Settings**, review the proxy and download folder. Use the account panel to sign in through your browser if needed.
3. Open **Downloads**, type a query or choose **Browse tags**, then check categories, ratings, minimum resolution and aspect ratio. Try five SFW images per group first.
4. Start the download with the current form. Save the configuration separately to reuse it in the app and the scripts.
5. Browse the gallery while the job runs, pause, resume or stop it. Once indexing finishes, return to the default library to see the new images.

One batch runs at a time. Failed attempts count toward the target. Duplicates and aspect mismatches are counted separately.
Closing the app stops the job and keeps completed files. Use a dedicated image folder and restart after changing it. Existing images stay in place.
The `run-login.cmd` and `run-wallhaven.cmd` scripts still work. The legacy `run-serve.cmd` shortcut forwards to `run-serve.exe`.

The slim zip (`wallhaven-gallery-*.zip`) contains the same app but expects Python 3.10+ on
your machine. Run `setup.cmd` once, then use the same `run-*.cmd` files and `run-serve.exe`.

### Updating the gallery

**Upgrading from 0.9.0 or earlier?** Upgrade manually once. Follow these steps for every slim build upgrade too.

1. Note your download folder. Close all gallery windows and download scripts. Back up the old app folder, especially your settings, pictures and `wallhaven/app_state.json` (favorites, slideshow and local libraries).
2. Download the same build type from [GitHub Releases](https://github.com/Zaltana86/wallhaven-gallery/releases/latest). Extract it into a separate folder. Open the folder containing the new `run-serve.exe`. **Skip the new `config.json`** and copy the remaining files into the original app folder. Merge matching folders and keep your pictures, sign-in files and download history.
3. For slim builds, run `setup.cmd` first. Open the original folder’s `run-serve.exe` and confirm the version in **Settings → About & updates**. Check your favorites and download folder. If the gallery looks empty, check **Settings → Storage → Download folder** before downloading anything again.

**Official portable builds from 0.9.1 onward** — Open **Settings → About & updates → Check for updates**. Save pending settings and select **Update now**. You can cancel during the download. After verification and installation, the gallery restarts. If you see **Ready to install**, close other gallery windows, finish signing in and scanning, finish or stop downloads (including paused jobs), then select **Install & restart**.

By default, the app checks GitHub on startup at most once every 24 hours. Turn this off in the same panel or check manually to see a skipped version again. Offline browsing still works. Source checkouts and builds without an update key require manual updates.

**Interrupted install?** Keep the original folder and its `.update` directory intact. Reopen `run-serve.exe` to attempt recovery. If verification fails, retry later or download a fresh copy from GitHub Releases.

### Browse category tags offline

1. Open **Downloads → Browse tags**. Select **Entertainment → Movies** and **Nature → Landscapes**, or search by English name, Chinese name or keyword. All 9 categories and 47 subcategories are available offline.
2. Review your selection and the search terms at the bottom. In the default library you can also see a count and previews of images already in the matching folders. This local count does not predict the number of matches on Wallhaven.
3. Click **Apply tags**, check the image categories (General, Anime and People), ratings and size filters, then click **Start download**. Downloads require an internet connection. This example runs two separate searches using `movies` and `landscape`.

Existing keywords stay saved. Check **Also download keywords as separate groups** to include them. Click **Save filters** to reuse your selections in the download script. Exact tags saved by earlier builds still run by ID. Click × on a tag to remove it.

## Run from source

Requirements: Python 3.10+ on Windows 10/11 x64, Chrome or Edge (for printing manuals and
opening the gallery window).

```powershell
# 1. install dependencies
uv sync                              # or: pip install -r requirements.txt

# 2. Open the gallery to configure and run downloads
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

The toolbar includes **Downloads**, **Settings**, the gallery title, **Local library**, the filter dropdown, the `Showing X / Y` counter,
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
  `✕` sends the original to the Windows Recycle Bin after confirmation and removes the card; it can be restored from the Recycle Bin.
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
| Show in Explorer / delete | **Show in folder** / **Delete** (moves the image to the Windows Recycle Bin) |

Paging stays within the list you opened the lightbox from: the current filtered grid, Favorites,
or the slideshow library. Adjacent images are preloaded, and large preloads are released when the
lightbox closes. The dock shows the position (`index / total`), resolution, file size, purity,
ratio, and bucket, in the currently active language. Local libraries show the original filename;
built-in Wallhaven images omit the downloader's generated filename (Wallhaven's API has no
separate title or description field — only the work ID and tags). Files in local libraries that
still use the downloader's `wh_<id>_<w>x<h>` / `wallhaven_<id>_...` naming pattern also have the
filename hidden; files you renamed yourself keep their name.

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

### Local libraries

The built-in library scans the download root (`src/wallhaven/wallpaper`). Click **▦ Local library** to add
any existing image folder from your machine.

- Paste a folder path (for example `Pictures\Wallpapers`; relative paths start from the gallery program
  folder, or paste a path copied from Explorer), or click the folder icon to the right of the path
  box to pick a folder in a native Windows folder dialog — the chosen path is filled in
  automatically. Optionally enter a display name, then choose **Add & open**. The folder is scanned
  recursively for `.jpg/.jpeg/.png/.bmp` images; nothing is moved, copied, renamed, or uploaded.
- First scan builds the same gallery page. Every subfolder that directly contains images becomes a
  category; images placed directly in the selected folder appear under `根目录` (root). Hidden dot-folders,
  `_thumbs`, `_slideshow`, `_videos`, and build caches are skipped. Files are grouped by their real aspect
  ratio and resolution bucket, so the filter tree works on arbitrary folders too.
- Thumbnails are generated in each collection's `_thumbs/` directory, exactly like the built-in library.
  Missing thumbnails are generated in parallel by a worker pool (up to 12 threads, bounded by
  available memory so several huge PNGs cannot exhaust RAM). The status line shows live progress
  such as `Generating thumbnails… 1233 / 1854` and then `Building the gallery index…`. Thumbnails
  are written atomically; existing caches are reused, so later opens and **Rescan** are fast. Use
  **Rescan** after adding or removing files in that folder. Unreadable source images are skipped.
- **Favorites, the slideshow library, and its interval are shared by every library.** An image favorited or
  added to the slideshow library from a local folder appears in the same lists when viewing the built-in
  library and vice versa. Each item remembers which library it came from, so thumbnails, the lightbox,
  wallpaper setting, reveal, and delete still resolve to the correct source. Only the URL filter selection
  and generated index/thumbnail cache stay per library; local library pages and slideshow links live under
  `src/wallhaven/.local_libraries/<id>/` (ignored by git).
- The **▦ Local library** dialog lists every registered folder. **Open** switches to another library;
  **Rescan** rebuilds its index; **Remove** removes it from the list without touching the folder, removes
  its entries from the shared favorites/slideshow library, and resyncs a running slideshow. Missing folders
  are badged and can only be removed or restored on disk.
- Running state and interval are global too: every library page shows the same Start/Stop button and
  controls the same Windows slideshow, which can mix images from several libraries. A local library that
  is currently supplying the running slideshow's folder must be stopped before it can be removed.
- These actions require the local service (`run-serve.exe` / `wall_serve.py`). Opening the HTML via
  `file://` still works for the built-in library only, using browser-local storage.

### Deleting images

The **✕** control asks for confirmation first. Confirming sends the original file to the **Windows
Recycle Bin** through the Shell API, so it can still be restored from Windows. The gallery then removes
its cached thumbnail and `_slideshow` hard link, removes the item from the shared Favorites and
slideshow library if present, and rebuilds the gallery index. If the location does not support the
Recycle Bin or the recycle operation fails, the file and saved state are left untouched and an error is
shown.

### State files and cache

- `src/wallhaven/app_state.json` (next to `wall_serve.py`; portable: `wallhaven/app_state.json`)
  stores the global `favorites` and `slides` lists (each item carries a `lib` field naming its source
  library), global `interval`, `running`, `running_lib`, the `local_libraries` registry (id/name/path),
  and the last `port`. It is ignored by git.
- `src/wallhaven/.local_libraries/<id>/` holds the generated page, `_slideshow/` links, and other cache
  for each registered local folder. It is ignored by git and safe to delete when the app is closed; the
  next scan regenerates it. The source images and their `_thumbs/` folders are never moved there.
- Windows' slideshow folder is `_slideshow/` under the image root or the local library cache of the page
  that started playback. It contains hard links (or copies across drives) for every available item in
  the shared slideshow list, across libraries, and is excluded from the gallery index.
- Thumbnails live in each collection's `_thumbs/` cache and are generated/reused automatically.
- The gallery renders only cards near the viewport. Returning from Downloads and changing language
  update a small set of cards. Filters and lightbox navigation still cover every matching image.

## Configuration: `config.json`

Looked up in this order: `config.json` in the repo root → `src/config.json` → `src/wallhaven/config.json` → the same
paths with a `.jsonc` extension. Relative paths resolve against the config file's directory.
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
| `selected_categories` | Subcategory IDs such as `[32, 41]` for the searches `movies` and `landscape`. Defaults to `[]` |
| `selected_tags` | Exact tags from older configurations, e.g. `[{"id":2729,"name":"sky"}]`. Each tag ID runs alone without `exclude`. Defaults to `[]` |
| `include_keywords` | Also run nonempty keyword groups when tags are selected. Defaults to `false` |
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
"id:2729"                 exact tag ID for sky, used alone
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
- [Configure release signing](PACKAGING.md#signed-updates) before publishing. The workflow publishes only the two ZIPs. Keep the hidden comment containing signed update metadata when editing release notes.
- `.github/workflows/build-release.yml` builds both zips on `windows-latest` when a
  `wallhaven-gallery-<version>` tag is pushed and publishes a GitHub Release using
  the signed notes in `build/release-body.md`. The 0.9.1 replacement uses the existing 0.9.0 release.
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
src/wallhaven/.local_libraries/  generated local-library pages and slideshow links (ignored)
src/danbooru/                   Danbooru downloader
src/bilibili/                   Bilibili comment exporter
src/HANDOFF.md                  development notes and gotchas (Chinese)
tools/                          build, manual, release, and GIF recording helpers
docs/demo.gif                   README showcase animation (SFW-only demo gallery)
docs/social-preview.png         ready-to-upload 1280×640 GitHub social preview card
docs/release-notes/             release bodies used by GitHub Actions
docs/I18N.md                    i18n rules and the "never translate" list
docs/PROMO.md                   maintainer promotion notes
tools/updater.cs                Windows installer and recovery helper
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
- **A `.cmd` window flashes and closes.** Open `run-serve.exe` directly. Check that the archive is fully extracted, the folder is writable and Windows Security has no relevant alerts.
- **Broken thumbnails / blank gallery:** keep the folder intact and run `run-serve.exe` again; it
  rebuilds a stale index and regenerates missing `_thumbs/`.
- **Adding a local library says `not found`:** the window is still connected to an older background
  process. Close every gallery window, reopen `run-serve.exe`, then refresh the window before
  retrying. Copy the path from Explorer's address bar instead of retyping it; Chinese characters,
  `-` versus `_`, and the drive letter must match disk exactly.
- **A local library is marked missing or shows 0 images:** check the folder path first. Local
  libraries only show `.jpg/.jpeg/.png/.bmp` files and skip dot-folders, `_thumbs`, `_videos`, and
  `__pycache__`. After adding or removing pictures in a working folder, open **▦ Local library** and
  choose **Rescan**. The first scan of a very large folder has to decode every new image and can
  still take several minutes (watch the progress in the status line); cached rescans take seconds.
  If only a few pictures never get a thumbnail, those source files may be corrupted.
- **Slideshow fails to start:** make sure the slideshow library has images whose original files
  still exist. The desktop helper is compiled on demand by the .NET Framework compiler that ships
  with Windows (`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`). If the message names a
  missing compiler, check that this system file is present and not blocked by security software,
  then reopen the gallery. Other failures show the message returned by Windows.
- **Security warning** — Pause installation and review the download source and alert. Leave the file unopened if you cannot verify it.
- **Before uninstalling**, back up any pictures, settings and `wallhaven/app_state.json` you want to keep outside the app folder. Close the app and delete its folder.

## License

Released under the [MIT License](LICENSE.txt). You may use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, provided the copyright notice and
permission notice are retained. Third-party dependencies and the bundled Python runtime remain
under their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Star

If this saved you some time, a star is a one-click thank-you. There is no backend and nothing
depends on me, so stars and issues are the only signal that the project still gets maintained.
Bug reports and awkward-configuration notes are more useful than a star alone.

Questions, ideas, or want to show your setup? Use
[GitHub Discussions](https://github.com/Zaltana86/wallhaven-gallery/discussions).

Stand-alone pieces worth lifting (MIT — free to use, keep the attribution):

| File | What you can lift |
|---|---|
| `src/wallhaven/common/jsonc.py` | ~100 lines of JSON comment stripping (`#` / `//` / `/* */`) that leaves those characters alone inside strings |
| `src/wallhaven/build_index.py` | Directory-tree → category/purity/ratio/resolution tree modelling, JavaScript masonry layout, paint-only hover zoom, viewport thumbnail windowing |
| `tools/build_dist.py` | Shipping a portable app with python-build-standalone as the runtime — no PyInstaller, no packer signature, ~40 MB trimmed to a ~16 MB zip |
| `src/wallhaven/wall_serve.py` | Local `127.0.0.1` server + Chrome `--app` frameless window as the client; closing the window kills the process. No Electron |
