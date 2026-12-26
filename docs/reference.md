# Gallery and developer reference

[Home](../README.md) · [Sign-in, downloads and settings](guide.md) · [Packaging and signing](../PACKAGING.md)

## Lightbox shortcuts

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

## Search examples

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

## Run from source

Requirements: Python 3.10+ on Windows 10/11 x64, Chrome or Edge to open the gallery window.

```powershell
# 1. install dependencies
uv sync

# 2. Open the gallery to configure and run downloads
uv run python src\wallhaven\wall_serve.py
```

On Windows, each installation folder runs one gallery service, even with a different `--port`. A second launch tries to bring the existing window to the front. With `--no-open`, the second process prints an “already running” message and exits.

Useful `wall_serve.py` options:

| Option | Meaning |
|---|---|
| `--port PORT` | Listen on a specific local port (`0` = reuse the saved port or pick one) |
| `--no-open` | Start the HTTP server only; open the printed URL yourself |
| `--hide-console` | Legacy option for old `.cmd` launchers: hide the console when the slideshow starts. Not needed with `run-serve.exe` — it runs on `pythonw.exe`, so there is no console at all |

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

## Script settings

Use **Settings** and **Downloads** in the gallery for everyday changes. The fields below are for scripts and troubleshooting. Sign in under **Settings → Account** and keep your credentials private.

Both sign-in options share the same local API key. Manual entry updates only the official API key. It leaves browser sessions unchanged. Use **Sign in** for the `wallhaven-web` source.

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
| `retries` | Maximum attempts per image (default 3) |
| `split_by_ratio` / `split_by_resolution` | Add `ratio_<ratio>/` and `<bucket>/` folders from actual pixels (both `true` by default) |
| `make_wall` / `make_index` | Generate thumbnail cache and rebuild the gallery index after a run (both `true` by default) |
| `index_root` / `index_out` | Root scanned for the gallery and output HTML path; changing `out_root` updates these unless explicitly set |
| `dedup` / `archive_file` | Skip already-downloaded work IDs across queries/runs; archive defaults to `.downloaded.txt` |
| `log_file` / `log_level` | Log destination and verbosity (`INFO` by default) |

Supported `ratios` values: `16x9`, `16x10`, `21x9`, `32x9`, `4x3`, `5x4`, `3x2`, `2x1`, `9x16`,
`10x16`, `3x4`, `2x3`, `1x1`. Anything else is ignored by wallhaven's API.
