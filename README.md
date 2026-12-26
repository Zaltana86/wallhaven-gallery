# wallhaven-gallery

**English** · [中文](README.zh-CN.md)　|　[Download for Windows](https://github.com/Zaltana86/wallhaven-gallery/releases/latest) · [Illustrated guide](docs/guide.md) · [Upgrade](#updating-the-gallery)

Download wallpapers in batches from [Wallhaven](https://wallhaven.cc) or browse pictures already on your PC. Choose a few for your desktop slideshow and Windows will keep rotating them after you close the gallery.

## Open your first gallery

1. On the [releases page](https://github.com/Zaltana86/wallhaven-gallery/releases/latest), choose the **`-portable.zip`** file for Windows x64. Python is included.
2. Extract the entire archive to a new folder you can write to. Double-click **`run-serve.exe`**. An empty gallery is normal on first launch.
3. Choose **Download wallpapers** to get new pictures. To use your own, select **Add local library**, pick a folder and click **Add & open**. You can try either without signing in.

The other ZIP is the slim build. It requires Python 3.10+ and a one-time run of `setup.cmd`. Already have a gallery? [Follow the upgrade steps](#updating-the-gallery).

![Browsing, filtering, favorites and desktop rotation](docs/demo.gif)

## Download five landscapes

1. In **Downloads**, enter `landscape` under **Search query**. Select **General**, check only **SFW** under **Rating** and set **Images per group** to **5**.
2. Choose **Use display** to match your screen size and aspect ratio. Click **Save filters** to reuse these choices next time.
3. Click **Start download**. Return to the gallery to browse, or pause or stop the task. Closing the whole app interrupts the task but keeps finished files.
4. After indexing, click **View updated gallery**. Open a thumbnail and choose **Set as wallpaper**.

Need ideas? Select **Browse tags**, pick some tags and choose **Apply tags**. Each tag starts a separate group. Two tags with five images per group give a target of ten. To include typed queries too, check **Also download keywords as separate groups**.

## Sign in and adjust settings

Open **Settings → Account** and choose one option.

- **Browser sign-in** — Select **Sign in** and complete sign-in on Wallhaven. When the gallery shows **API key configured**, choose **Check sign-in** and look for **Sign-in verified**.
- **Already have an API key?** Copy it from your [Wallhaven account](https://wallhaven.cc/settings/account), paste it into the manual entry field and select **Verify & save API key**. Wait for **API key verified and saved**. A failed check leaves your previous key intact.

The saved key stays on your computer and never appears in the input. Keep keys, sign-in files and your app folder private. If your build has no manual entry field, use browser sign-in.

| Task | Where to go |
| --- | --- |
| Test a connection | **Settings → Network**. Choose **Auto-detect**, **Direct** or **Manual**. Select **Test connection**. When you see **Connected**, choose **Save settings**. |
| Change the download location | **Settings → Storage → Choose folder**. Save and restart the gallery. Old pictures stay where they are. Add the previous folder as a local library to see them. |
| Organize downloads | Under **Storage**, group by rating, aspect ratio or resolution. Under **Advanced**, enable **Skip previous downloads** to reduce duplicates. |
| Adjust speed and retries | Open **Settings → Advanced**, adjust **Request interval (seconds)** and **Max attempts**, then click **Save settings**. |
| Open this page again | **Settings → About & updates → Help** opens the README on GitHub in the current interface language. |

## Browse and rotate wallpapers

- **Find a picture.** Filter by category, rating, aspect ratio and resolution. Open a picture, use the arrow keys to browse, double-click for actual size and press Esc to return.
- **Rotate backgrounds.** Use **Favorite** to save a picture for later. For desktop rotation, choose **Add to library** on several pictures, open **Library** and select **Slideshow**. Stopping keeps the current wallpaper.
- **Manage local folders.** Adding a library leaves originals in place and does not upload them. Use **Rescan** after changing files. Removing a library clears its favorites and slideshow entries but keeps its pictures.
- **Delete with care.** Confirming **Delete** moves the original file to the Windows Recycle Bin. To stop showing a picture on your desktop, remove it from the slideshow list.

## Updating the gallery

**Portable build** — Open **Settings → About & updates → Check for updates**. Save pending changes and select **Update now** when a new release is available. If you see **Ready to install**, close other gallery windows, finish sign-in and scanning, finish or stop downloads and choose **Install & restart**.

**Manual upgrade** — Follow these steps for slim builds, older versions or when in-app updates are unavailable.

1. Note the download folder, close the gallery and any download scripts, then back up the entire app folder elsewhere.
2. Extract the same build type to a separate folder. Merge new program files into the original folder. Keep your settings, sign-in files, pictures and favorites. Skip any replacement of personal settings. If unsure, cancel and keep the backup.
3. For slim builds, run `setup.cmd`. Open the original folder’s `run-serve.exe`. Check the version under **Settings → About & updates**, then confirm your favorites and download location.

## Troubleshooting

- **Sign-in fails.** Test the connection under **Network**. Once connected, sign in again and select **Check sign-in**.
- **Zero saved images or HTTP 429.** For no matches, broaden your filters or try **Random**. For 429, stop the task, increase the request interval and try again later.
- **The gallery looks empty.** Check **Storage → Download folder**. For a local library, confirm the original folder exists and choose **Rescan**.
- **An update was interrupted.** Keep the original folder and its `.update` subfolder. Reopen the original `run-serve.exe` to try recovery.

[Illustrated guide](docs/guide.md) · [Shortcuts, scripts and source setup](docs/reference.md) · [Packaging](PACKAGING.md) · [Discussions](https://github.com/Zaltana86/wallhaven-gallery/discussions)

Follow Wallhaven’s terms and respect image copyrights. The app uses the [MIT license](LICENSE.txt). See [third-party notices](THIRD_PARTY_NOTICES.md) for dependencies and bundled Python.
