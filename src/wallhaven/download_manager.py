"""One gallery download at a time. Only structured, credential-free events reach the UI."""
from copy import deepcopy
from dataclasses import replace
import logging
import threading
import time
from uuid import uuid4

import wallpaper as W


def _initial():
    return dict(id="", state="idle", group=0, groups=0, query="", page=0, saved=0,
                failed=0, duplicates=0, mismatched=0, total=0, logs=[], recent=[],
                indexed=False, error="")


class DownloadManager:
    def __init__(self):
        self._changed = threading.Condition()
        self._status = _initial()
        self._thread = None
        self._closed = False
        self._level = logging.INFO

    def status(self):
        with self._changed:
            return deepcopy(self._status)

    def start(self, cfg):
        with self._changed:
            if self._closed or (self._thread and self._thread.is_alive()):
                raise RuntimeError("已有任务运行中，或图库正在关闭")
            cfg = deepcopy(cfg)
            groups = W.query_groups(cfg)
            self._level = getattr(logging, cfg.log_level.upper(), logging.INFO)
            self._status = _initial()
            self._labels = {f"id:{tag['id']}": tag["name"] for tag in cfg.selected_tags}
            self._status.update(id=uuid4().hex, state="preparing", group=1, groups=len(groups),
                                query=groups[0], tag=self._labels.get(groups[0]), total=len(groups) * cfg.count)
            self._thread = threading.Thread(target=self._run, args=(cfg, groups),
                                            name="gallery-download", daemon=False)
            try:
                self._thread.start()
            except RuntimeError:
                self._status.update(state="failed", error="无法启动下载线程")
                raise
            return self.status()

    def control(self, action):
        with self._changed:
            state = self._status["state"]
            if action == "pause" and state in ("preparing", "running"):
                self._status["state"] = "paused"
                self.message("已请求暂停，等待当前请求结束")
            elif action == "resume" and state == "paused":
                self._status["state"] = "running"
                self.message("继续下载")
            elif action == "stop" and state in ("preparing", "running", "paused"):
                self._status["state"] = "stopping"
                self.message("正在停止，保留已下载的图片")
            else:
                raise ValueError("当前任务状态不支持该操作")
            self._changed.notify_all()
            return self.status()

    def shutdown(self):
        """Close admission before joining, including when shutdown races a start request."""
        with self._changed:
            self._closed = True
            if self._status["state"] in ("preparing", "running", "paused"):
                self.control("stop")
            thread = self._thread
        if thread and thread.ident is not None:
            thread.join()

    def checkpoint(self, delay=0):
        """Cooperative boundary between requests, including backoff and page delays."""
        with self._changed:
            until = time.monotonic() + delay
            while True:
                state = self._status["state"]
                if state == "stopping":
                    raise W.DownloadStopped()
                if state == "paused":
                    self._changed.wait()
                elif time.monotonic() < until:
                    self._changed.wait(max(0, until - time.monotonic()))
                else:
                    return

    def message(self, text, level=logging.INFO):
        with self._changed:
            if level >= self._level:
                logs = self._status["logs"]
                logs.append(time.strftime("%H:%M:%S ") + text)
                del logs[:-150]

    def page(self, number, sorting):
        with self._changed:
            self._status["page"] = number
            self.message(f"正在获取第 {number} 页 · {sorting}")

    def count(self, key, amount=1, path=None):
        with self._changed:
            self._status[key] += amount
            if path:
                recent = self._status["recent"]
                recent.insert(0, path)
                del recent[6:]
                self.message(f"已下载 {self._status['saved']} 张")
            elif key == "failed":
                self.message("图片下载失败，已跳过", logging.WARNING)
            else:
                self.message(f"跳过{amount}张" + ("重复图片" if key == "duplicates" else "比例不符的图片"),
                             logging.DEBUG)

    def fail(self, text):
        with self._changed:
            self._status["error"] = text
            self.message(text, logging.ERROR)

    def _run(self, cfg, groups):
        try:
            for i, query in enumerate(groups, 1):
                self.checkpoint()
                with self._changed:
                    if self._status["state"] == "preparing":
                        self._status["state"] = "running"
                    self._status.update(group=i, query=query, tag=self._labels.get(query), page=0)
                    self.message(f"开始第 {i}/{len(groups)} 组")
                W._run_one(replace(cfg, query=query), progress=self)
                self.checkpoint()
        except W.DownloadStopped:
            pass
        except SystemExit:
            self.fail("登录状态或分级权限不可用，请检查账号")
        except OSError:
            self.fail("无法读写下载目录，请检查权限及磁盘空间")
        except Exception:
            self.fail("下载异常，请检查配置、登录状态和网络")

        with self._changed:
            stopped = self._status["state"] == "stopping"
            if self._status["failed"] and not self._status["saved"] and not self._status["error"]:
                self.fail("图片下载全部失败，请检查网络和代理")
            terminal = "stopped" if stopped else ("failed" if self._status["error"] else "completed")
            if not cfg.make_index:
                self._status["state"] = terminal
                return
            self._status["state"] = "indexing"
            self.message("正在更新图库索引")
        try:
            # build_index serializes gallery rescans. Do not hold _changed while waiting.
            indexed = W.rebuild_index(cfg)
        except Exception:
            indexed = False
        with self._changed:
            if not indexed:
                self.fail((self._status["error"] + " " if self._status["error"] else "")
                          + "图库索引更新失败，已下载文件仍保留")
            else:
                self.message("图库索引已更新")
            self._status.update(state=terminal, indexed=indexed)


manager = DownloadManager()
