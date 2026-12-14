### Download
- **`wallhaven-gallery-0.5.5-portable.zip`** — Windows x64, unzip and double-click, no Python needed (16 MB)
- `wallhaven-gallery-0.5.5.zip` — slim build, requires Python 3.10+

### What's new

**The gallery window now opens centred on the screen**, inside the primary display's work area
(so it stays clear of the taskbar). On displays smaller than 1500×950 the window shrinks to fit
and stays centred.

**The window title is now always `wallhaven-gallery`** instead of the gallery folder name plus
the image count. The large heading inside the page still shows the folder name.

**Builds and releases are now automated with GitHub Actions**: pushing a
`wallhaven-gallery-<version>` tag, or running the workflow manually, builds both zips
(including the bilingual manuals) and publishes them to the Release page.

---

<details>
<summary>中文说明</summary>

### 下载
- **`wallhaven-gallery-0.5.5-portable.zip`** — Windows x64，解压双击即用，不用装 Python（16 MB）
- `wallhaven-gallery-0.5.5.zip` — 轻量版，需要 Python 3.10+

### 这版改了什么

**看图窗口打开时居中显示在屏幕上**：位置按主屏工作区（扣掉任务栏）计算；屏幕比 1500×950 小
会自动缩小窗口并保持居中。

**窗口标题固定为 `wallhaven-gallery`**，不再显示图库目录名和图片数量；页面里的大标题仍然显示
目录名。

**打包发版改由 GitHub Actions 自动完成**：推送 `wallhaven-gallery-<版本>` tag，或手动运行
workflow，都会自动打包两个 zip（含中英文说明书）并发布到 Release。

</details>
