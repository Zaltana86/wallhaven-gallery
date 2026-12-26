**The Windows packages on this page are version 0.9.1.** They replace the original 0.9.0 downloads. The Git tag and GitHub’s source archives still point to 0.9.0.

**此页的 Windows 安装包已更新为 0.9.1。** 原标签和 GitHub 自动生成的源码压缩包仍对应 0.9.0。中文说明见下方。

### Download

- **[Portable ZIP](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.1-portable.zip)** — Recommended for Windows x64. Extract the full archive and open `run-serve.exe`. Python is included.
- [Slim ZIP](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.1.zip) — Requires Python 3.10+. Run `setup.cmd` first.

**Already using 0.9.0 or earlier?** This upgrade is manual because the update format changed. Close the app and back up your old folder. Extract the matching ZIP separately, skip the new `config.json` and merge the remaining files into your original app folder. Reopen the gallery and check **Settings → About & updates** for 0.9.1.

### Changes

- The portable build verifies and installs future updates from the gallery. The slim build checks for updates and links to the download page. Only the two ZIPs are needed on the release page.
- The bilingual guides cover migration, preserving favorites and settings, and recovering an interrupted update.
- Includes the Windows slideshow startup fix and clearer error messages from 0.9.0.

---

### 中文说明

- **[免安装版](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.1-portable.zip)** 适用于 Windows x64，内置 Python，完整解压后双击 `run-serve.exe`。
- [轻量版](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.1.zip) 需要 Python 3.10+，先运行 `setup.cmd`。

**0.9.0 及更早版本需要手动升级一次。** 更新方式已调整。请关闭图库并备份原目录，把同类型的新包解压到其他目录。跳过新版 `config.json`，将其余程序文件合并到原目录，保留图片、登录文件和收藏。重新打开图库，在「设置 → 关于与更新」确认显示 0.9.1。

### 本次变化

- 发布页仅提供两种 ZIP。免安装版可在图库内验证并安装后续更新，轻量版提供版本检查和下载入口。
- 中英文手册补充了旧版迁移、保留收藏与配置、安装中断恢复的步骤。
- 包含 0.9.0 的 Windows 轮放启动修复和错误信息显示改进。
