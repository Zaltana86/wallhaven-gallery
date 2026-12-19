# r/DataHoarder

## Title

I got tired of thousands of wallpapers in one flat folder, so the downloader now sorts them by purity, real aspect ratio and resolution — and ships a local gallery to browse them

## Body

I've been hoarding wallhaven images for years and the end state was always the same:
one folder, thousands of files, impossible to find anything or pick a wallpaper.

So I rebuilt the downloader around folder structure instead of around a database:

    anime_girl/全年龄/ratio_16_9/4K/wh_xxxx_3840x2160.jpg
    anime_girl/全年龄/ratio_0_70/1440p/wh_yyyy_2569x1500.jpg

Three levels, all real directories:
- **purity** — SFW / sketchy / NSFW, straight from the API
- **aspect ratio** — wallhaven presets (16x9, 21x9, 9x16 …) plus buckets for ratios
  wallhaven doesn't recognise, rounded to 0.05 (`ratio_0_70` for A4-ish canvases,
  `ratio_1_40`, etc.) instead of dumping everything into `ratio_other`
- **resolution** — sub_1080p / 1080p / 1440p / 4K / 4K_plus

Then there's a local gallery that reads those folders (and any other image folders you add):

- **Local libraries**: point it at an existing wallpaper folder — even 1,800 files / 59 GB — and
  it generates its own thumbnails and index. Favorites and the Windows slideshow library are
  shared across all libraries. Files stay exactly where they are.
- **Built for big folders**: thumbnails are generated in parallel (up to 12 threads, with a
  memory cap so a few 16K PNGs don't eat all RAM) and the status bar shows live progress.
  After the first scan, cached rescans take seconds.
- Facet filters (category → purity → ratio → resolution), full-screen lightbox, hover zoom,
  original filename in the lightbox dock for local libraries (generated Wallhaven filenames are hidden), and **Delete sends the image to the Windows Recycle Bin** so
  it can be restored if you misclick.
- **Slideshow library** is separate from favorites and feeds Windows' native desktop slideshow.
  It keeps rotating after you close the app.

Everything is local: the viewer binds `127.0.0.1`, uses a per-launch API token, and has no
telemetry. Windows x64 portable zip bundles a trimmed CPython (~16 MB); unzip, double-click, no
Python install. Slim zip is ~0.8 MB for people who already have Python 3.10+.

New in 0.7.0: local libraries, folder picker, parallel thumbnail scans with progress, recycle-bin
delete, smoother masonry (zero long tasks on a 1,951-image test page), and MIT license.

Repo: https://github.com/Zaltana86/wallhaven-gallery
Releases: https://github.com/Zaltana86/wallhaven-gallery/releases/latest

Happy to answer questions about the bucketing logic or the thumbnail memory cap — those were the
two decisions I went back and forth on the most.

---

Source: https://github.com/Zaltana86/wallhaven-gallery
