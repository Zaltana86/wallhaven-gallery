# wallhaven-gallery user guide

Download wallpapers on Windows x64, browse local folders and rotate your desktop background. You can try SFW downloads and view local pictures without signing in.

[Back to the README](../README.md) · [中文](guide.zh-CN.md)

## 1. Open the gallery
1. Extract the entire portable ZIP to a new folder you can write to. For the slim ZIP, install Python 3.10+ and run `setup.cmd` once. Double-click `run-serve.exe`.
2. If the gallery is empty, choose **Download wallpapers**. You can also open **Downloads** from the toolbar. To browse existing photos, skip to section 5.

Each installation folder runs one gallery. Double-clicking `run-serve.exe` again tries to bring its window to the front. If you see an “already running” message, switch to the original window from the taskbar. Copies in separate folders can run at the same time.

## 2. Try five landscapes
1. Enter `landscape` under **Search query**. Set **Images per group** to 5. Select **General** and keep only **SFW** checked under **Rating**.
2. Select **Use display** to match your screen size and aspect ratio. Choose **Save filters** to reuse these choices next time.
3. Select **Start download**. You can return to the gallery while it runs. **Stop** keeps finished files. Closing the whole app interrupts the task.
4. After **Indexing**, select **View updated gallery**. If **Saved** is zero, lower the minimum size or try **Random** under **Sort by**.

![Downloads with a landscape search](images/downloads-en.png)

**Prefer tags?** Select **Browse tags**, pick some tags and choose **Apply tags**. Two tags with five images per group give a target of ten. To include typed queries too, check **Also download keywords as separate groups**. Review **Total target** before starting.

---

## 3. Sign in or enter an API key
Open **Settings → Account**. If you see **API key configured**, select **Check sign-in**. **Sign-in verified** means you can use the saved key.

**Browser sign-in** — Click **Sign in** and follow the browser prompts. The gallery retrieves your key automatically. Return to the gallery and select **Check sign-in**.

**Enter an API key manually**

1. On Wallhaven, open **Settings → Account** and copy your API key.
2. Paste the key in the gallery and select **Verify & save API key** or press Enter. Wait for **API key verified and saved**.

If verification fails, your old key stays in place. Check that you copied the entire key or test your connection. Switching tabs or closing Settings clears the field. Saved keys never appear there. Keep keys, sign-in files and your app folder private.

![Account settings before sign-in](images/account-en.png)

## 4. Network, folders and speed
**Network** — In **Settings → Network**, try **Auto-detect** and select **Test connection**. Choose **Direct** if you do not use a proxy. To supply an address, choose **Manual**. When you see **Connected**, select **Save settings**.

**Storage** — Select **Choose folder** to set your download location. You can organize files by rating, aspect ratio or resolution. Save and restart the gallery before downloading. Existing pictures stay in the old folder. Add it as a local library to see them again.

**Advanced** — Keep **Skip previous downloads** on to reduce duplicates. For HTTP 429, stop the task, increase **Request interval (seconds)**, save and try again later. Adjust **Max attempts** if your connection is unreliable.

**Which Save button?** **Verify & save API key** saves only the key. Use **Save settings** for Network, Storage and Advanced. Use **Downloads → Save filters** for queries, tags and filters. **Start download** uses the current filters for one task.

---

## 5. Local libraries and wallpaper
1. Open **Local library**, click the folder icon, then choose **Add & open**. The gallery scans subfolders and caches thumbnails alongside your pictures. It leaves originals in place and does not upload them. Use **Rescan** after adding or removing files.
2. Click a thumbnail to open it. Use the arrow keys to browse, double-click for actual size, drag to pan and press Esc to return. **Show in folder** locates the original.
3. **Favorite** saves a picture for later. For desktop rotation, choose **Add to library** on several images, open **Library**, set the interval and select **Slideshow**. All folders share the same favorites and slideshow list.
4. Windows keeps rotating images after you close the gallery. Stop and restart the slideshow to apply list changes. Stopping keeps the current wallpaper. **Set as wallpaper** ends rotation and uses the selected image.

**Before deleting** — Removing a picture from the slideshow leaves the file alone. Removing a local library clears its favorites and slideshow entries but keeps its pictures. Confirming **Delete** on a picture moves the original to the Windows Recycle Bin. To undo, restore it there and rescan.

## 6. Updates and recovery
**Online help** — Select **Settings → About & updates → Help** to open the GitHub README in your interface language.

**Portable** — Open **Settings → About & updates → Check for updates**. Save pending changes and select **Update now** when a new release is available. You can cancel during download. If you see **Ready to install**, close other gallery windows, finish sign-in and scanning, finish or stop downloads (including paused jobs), then select **Install & restart**.

**Manual upgrade** — Use these steps for slim builds or if in-app updates are unavailable.

1. Note the **Download folder** under **Settings → Storage**. Close gallery windows and download scripts. Back up the entire app folder elsewhere.
2. Extract the same build type to a separate folder. Merge the new program files into the original folder. Keep your existing settings, sign-in files, pictures and favorites. Skip any replacement of personal settings. If unsure, cancel and keep the backup.
3. For slim builds, run `setup.cmd`. Open the original folder’s `run-serve.exe`. Confirm the version under **Settings → About & updates**. Check your favorites and download location.

**Interrupted update** — Keep the app folder and its `.update` subfolder. Reopen the original `run-serve.exe` to try recovery. If the gallery looks empty, check the download folder before downloading again or deleting your backup.

**Uninstalling** — Stop the slideshow and close the app. Back up pictures, settings and favorites outside the app folder before deleting it.
