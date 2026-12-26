### Download

- **[wallhaven-gallery-0.9.0-portable.zip](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.0-portable.zip)** for Windows x64. Extract the full archive and open `run-serve.exe`. Python is included.
- [wallhaven-gallery-0.9.0.zip](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.0.zip) is the slim build. Install Python 3.10+ and run `setup.cmd` once.

**Upgrading from an older version?** Close the gallery and back up your app folder. Extract the matching ZIP separately, skip the new `config.json` and merge the remaining files into your original folder. Keep your sign-in files, pictures and `wallhaven/app_state.json`.

### What's new

- **One-click updates for the portable build.** Open **Settings → About & updates** to check for future releases, read the notes, skip a version or install it. Startup checks run at most once a day and can be turned off. The slim build links to the release page.
- **Safer installs.** Downloads can be cancelled. The updater verifies the signature and package digest, keeps user data in place, and attempts to restore the previous version if startup fails. After an interruption, reopen the original `run-serve.exe`.
- **Windows slideshow fix.** The slideshow helper now uses the Windows .NET Framework compiler to avoid a temporary-folder permission error. Windows error messages are easier to read.

---

<details>
<summary>中文说明</summary>

### 下载

- **[wallhaven-gallery-0.9.0-portable.zip](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.0-portable.zip)** 适用于 Windows x64，内置 Python，完整解压后双击 `run-serve.exe`。
- [wallhaven-gallery-0.9.0.zip](https://github.com/Zaltana86/wallhaven-gallery/releases/download/wallhaven-gallery-0.9.0/wallhaven-gallery-0.9.0.zip) 为轻量版，需要 Python 3.10+，首次运行前双击 `setup.cmd`。

**从旧版升级时，请先关闭图库并备份原目录。** 将同类型的 ZIP 解压到其他目录，跳过新版 `config.json`，把其余文件合并到原目录。保留登录文件、图片和 `wallhaven/app_state.json`。

### 这版改了什么

- **免安装版支持一键更新。** 打开「设置 → 关于与更新」，可查看后续版本的更新说明、跳过某个版本或点击「立即更新」。启动时每天最多检查一次，可关闭。轻量版提供新版发布页入口。
- **升级时保护用户数据。** 下载可以取消，安装前验证签名和压缩包摘要。新版启动失败时会尝试恢复旧版。安装意外中断时，请重新打开原目录的 `run-serve.exe`。
- **修复部分 Windows 电脑上轮放启动失败。** 轮放助手改用系统自带的 .NET Framework 编译器，避开临时目录权限问题，并改善中文错误信息显示。

</details>
