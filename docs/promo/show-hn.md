# Show HN

## Title

Show HN: Wallhaven downloader with local libraries and a fast local gallery (Windows, MIT)

## Body

This started as a scraper and turned into "why is my wallpaper folder unusable".

The download side is not very exciting: wallhaven has a clean JSON API, you paginate, skip what
you already have, and save into a real folder tree: query / purity / ratio_x / resolution.
Ratios wallhaven doesn't recognise get rounded to 0.05 buckets (`ratio_0_70` etc.) so
`ratio_other` doesn't swallow half the library. No SQLite, no sidecar JSON; Explorer and any
image viewer can browse the result.

The part I actually spent time on is the gallery:

- It is still a static HTML page generated from the folder tree. The menu structure is inlined as
  JSON; the grid is a JavaScript masonry layout where each card is absolutely positioned in the
  shortest column. Cards are revealed in small batches after the first paint, and the
  favorite/library/delete controls are created only near the viewport or under the pointer.
  On a 1,951-card test page this removed the startup stutter completely (from three long tasks
  totaling ~300 ms to zero; Firefox/Chrome's CSS multi-column balancing was the old bottleneck).
- A tiny localhost-only Python server handles what a static page cannot: setting the Windows
  wallpaper, opening Explorer, moving a file to the Recycle Bin, and managing state/libraries.
  It uses a per-launch token and never talks to a remote server.
- I added local libraries: any existing folder of images can be registered without moving it.
  Thumbnails go into each folder's `_thumbs`. A worker pool generates them in parallel (up to 12
  threads) under a memory budget based on available RAM, because a folder of 16K lossless PNGs
  can otherwise take half an hour single-threaded or exhaust RAM if you just spawn N workers.
  Status polling shows "Generating thumbnails… x / y" while it runs; cache writes are atomic.
- Packaging: instead of PyInstaller I bundle python-build-standalone and trim it to ~40 MB.
  The portable zip is ~16 MB; no Python needed. The launcher runs through pythonw.exe so there
  is no console window.

Two Windows-specific things that cost the most time:

1. Pillow's `Image.draft` helps JPEGs, but huge PNGs still decode at full resolution. Threads
   alone weren't enough with 32 GB RAM and 4 GB free, so the memory gate ended up being more
   important than simply adding workers.
2. The folder picker uses the native `IFileOpenDialog` through ctypes/COM (`FOS_PICKFOLDERS`),
   not tkinter — the bundled runtime deliberately removes Tcl/Tk, and adding it back just for a
   dialog felt wrong.

MIT licensed, Windows x64. The README has a 1152×648 demo GIF and both English and Chinese
manuals. Feedback on the downloader/gallery split or the folder layout is welcome.

https://github.com/Zaltana86/wallhaven-gallery
