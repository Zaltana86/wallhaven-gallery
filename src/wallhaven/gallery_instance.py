"""One gallery service per Windows installation, independent of the HTTP port."""
import ctypes
from ctypes import wintypes
import hashlib
import mmap
import os
import time


def _activate_window(pid):
    """Only restore a visible top-level window of our dedicated Chrome/Edge process."""
    user = ctypes.WinDLL("user32")
    hwnd = wintypes.HWND
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, hwnd, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [hwnd, ctypes.POINTER(wintypes.DWORD)]
    user.GetClassNameW.argtypes = [hwnd, wintypes.LPWSTR, ctypes.c_int]
    user.GetWindowTextW.argtypes = [hwnd, wintypes.LPWSTR, ctypes.c_int]
    user.IsWindowVisible.argtypes = user.IsIconic.argtypes = [hwnd]
    user.ShowWindowAsync.argtypes = [hwnd, ctypes.c_int]
    user.SetForegroundWindow.argtypes = [hwnd]
    target = None

    @callback
    def find(window, _):
        nonlocal target
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(window):
            name = ctypes.create_unicode_buffer(64)
            user.GetClassNameW(window, name, len(name))
            # 帮助页也可能由同一浏览器进程打开，只唤起服务端固定标题的图库窗口。
            title = ctypes.create_unicode_buffer(256)
            user.GetWindowTextW(window, title, len(title))
            if name.value == "Chrome_WidgetWin_1" and title.value.split(" - ", 1)[0] == "wallhaven-gallery":
                target = window
                return False
        return True

    user.EnumWindows(find, 0)
    if not target:
        return False
    if user.IsIconic(target):
        user.ShowWindowAsync(target, 9)  # SW_RESTORE
    return bool(user.SetForegroundWindow(target))


class GalleryInstance:
    """The service holds the mutex. Only the browser PID is shared within the desktop session."""

    def __init__(self, directory):
        path = os.path.normcase(str(directory.resolve()))
        self.name = "WallhavenGallery-" + hashlib.sha256(path.encode("utf-8")).hexdigest()
        self.primary = True
        self._mutex = self._pid = None

    def __enter__(self):
        if os.name != "nt":
            return self
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        kernel.CreateMutexW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self._close = kernel.CloseHandle
        # 创建与检测必须原子完成。只靠句柄存活，不依赖磁盘中的端口或上次退出时清理。
        handle = kernel.CreateMutexW(None, False, "Global\\" + self.name)
        error = ctypes.get_last_error()
        if not handle:
            raise ctypes.WinError(error)
        self.primary = error != 183  # ERROR_ALREADY_EXISTS
        if self.primary:
            self._mutex = handle
        else:
            self._close(handle)
        return self

    def __exit__(self, *exc):
        if self._pid is not None:
            self._pid.close()
        if self._mutex is not None:
            self._close(self._mutex)

    def _mapping(self):
        return mmap.mmap(-1, 4, tagname="Local\\" + self.name + "-browser")

    def register_browser(self, pid):
        if self._mutex is not None:
            try:
                self._pid = self._mapping()
                self._pid[:] = pid.to_bytes(4, "little")
            except OSError:
                pass  # 无法共享窗口信息时仍可运行，重启时回退到提示。

    def _activate(self):
        # 双击过快时第一个进程可能还在建索引，窗口也可能还没显示。
        try:
            with self._mapping() as shared:
                for _ in range(20):
                    pid = int.from_bytes(shared[:], "little")
                    if pid and _activate_window(pid):
                        return True
                    time.sleep(.1)
        except OSError:
            pass
        return False

    def notify_duplicate(self, headless):
        message = "Wallhaven Gallery is already running from this folder."
        if headless:
            print(message, flush=True)
        elif not self._activate():
            if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 4:
                message = "此目录下的图库已在运行。请切换到已有窗口。"
            ctypes.windll.user32.MessageBoxW(None, message, "Wallhaven Gallery", 0x40)
