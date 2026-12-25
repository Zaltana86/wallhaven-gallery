"""图库和下载脚本共享配置。仅向界面提供可编辑字段，不回传凭据。"""
import hashlib
import json
import os
import re
import tempfile
import threading
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

import wallpaper as W


_LOCK = threading.Lock()
_MASK = "***"
_REV_KEY = os.urandom(16)
_FIELDS = (
    "query", "queries", "count", "categories", "purity", "atleast", "ratios",
    "sorting", "top_range", "empty_limit", "random_fallback", "proxy", "sleep",
    "retries", "out_root", "dedup", "split_by_ratio", "split_by_resolution",
    "split_by_purity", "log_level", "selected_categories", "selected_tags", "include_keywords",
)


def validate_proxy(proxy: str) -> str:
    """界面只接收和显示不含登录凭据的 HTTP(S) 代理。"""
    if isinstance(proxy, str) and not re.search(r"[\s\\?#@]", proxy):
        if proxy.lower() in ("auto", ""):
            return proxy.lower()
        try:
            url = urlsplit(proxy)
            if (url.scheme in ("http", "https") and url.hostname and url.path in ("", "/")
                    and not url.netloc.endswith(":") and url.port != 0):
                return proxy
        except ValueError:
            pass
    raise ValueError("代理地址格式应为 http://主机:端口 或 https://主机:端口")


def _read_file():
    paths = W.config_paths()
    try:
        for path in paths:
            try:
                return path, path.read_bytes()
            except FileNotFoundError:
                continue
        return paths[0], None
    except OSError:
        raise ValueError("无法读取配置，请检查文件权限") from None


def _public(cfg, data, path):
    values = {key: getattr(cfg, key) for key in _FIELDS}
    try:
        values["proxy"] = validate_proxy(cfg.proxy)
    except ValueError:
        values["proxy"] = _MASK
    # 相对路径按配置文件所在位置解释。首次保存也要保持便携性。
    if "out_root" in data:
        values["out_root"] = str(data["out_root"])
    elif cfg.out_root.is_relative_to(path.parent):
        values["out_root"] = cfg.out_root.relative_to(path.parent).as_posix()
    else:
        values["out_root"] = str(cfg.out_root)
    values["log_level"] = cfg.log_level.upper()
    return values


def _validate(values):
    if values.keys() - set(_FIELDS):
        raise ValueError("包含不允许修改的配置项")
    defaults = W.Config()
    for key, value in values.items():
        if key == "sleep":
            if type(value) not in (int, float) or not 0.3 <= value <= 86400:
                raise ValueError("请求间隔应为 0.3–86400 秒")
        elif key == "out_root":
            if not isinstance(value, str) or not value.strip() or re.search(r'[\x00-\x1f*?"<>|]', value):
                raise ValueError("请选择有效的下载目录")
        elif type(value) is not type(getattr(defaults, key)):
            raise ValueError(f"{key} 类型错误")
    for key in ("count", "empty_limit", "retries"):
        if values.get(key, 1) < 1:
            raise ValueError(f"{key} 必须是正整数")
    for key in ("categories", "purity"):
        if key in values and (not re.fullmatch("[01]{3}", values[key]) or values[key] == "000"):
            raise ValueError(f"{key} 至少选择一项")
    if any(not isinstance(q, str) for q in values.get("queries", [])):
        raise ValueError("每组关键词应为文本")
    W.category_queries(values.get("selected_categories", []))
    W.validate_tags(values.get("selected_tags", []))
    if values.get("atleast") and not re.fullmatch("[1-9][0-9]*x[1-9][0-9]*", values["atleast"]):
        raise ValueError("最低分辨率格式应为 1920x1080")
    if values.get("sorting", "random") not in ("toplist", "favorites", "views", "random",
                                               "date_added", "relevance"):
        raise ValueError("请选择有效的排序方式")


class _Document:
    def __init__(self):
        self.path, self.raw = _read_file()
        # 版本同时标识生效路径和完整内容（含注释），不把原文交给界面。
        digest = hashlib.blake2b(os.fsencode(self.path), key=_REV_KEY, digest_size=16)
        if self.raw is not None:
            digest.update(self.raw)
        self.revision = digest.hexdigest()
        try:
            self.text = self.raw.decode("utf-8-sig") if self.raw is not None else "{}"
            self.clean = W.strip_json_comments(self.text)
            self.data = json.loads(self.clean)
        except ValueError:
            raise ValueError("配置文件格式错误，请先修复 JSON 后重试") from None
        if not isinstance(self.data, dict):
            raise ValueError("配置文件顶层必须是对象")
        # 在转换列表类型、向浏览器回传标签之前检查手工编辑的原始数据。
        W.category_queries(self.data.get("selected_categories", []))
        W.validate_tags(self.data.get("selected_tags", []))
        self.cfg = W.Config()
        try:
            if self.raw is not None and not W.load_user_config(self.cfg, self.path):
                raise ValueError()
        except (ValueError, TypeError, OSError, RuntimeError, OverflowError):
            raise ValueError("无法读取配置项，请检查配置文件") from None
        if _read_file() != (self.path, self.raw):
            raise ValueError("配置已变更，请刷新后重试")
        self.values = _public(self.cfg, self.data, self.path)

    def prepare(self, values, revision):
        if revision != self.revision:
            raise ValueError("配置已变更，请刷新后重试")
        if not isinstance(values, dict):
            raise ValueError("配置必须是对象")
        _validate({**self.values, **values})
        changes = {k: v for k, v in values.items() if v != self.values[k]}
        if "proxy" in changes:
            changes["proxy"] = validate_proxy(changes["proxy"])
        if "top_range" in changes:
            try:
                changes["top_range"] = W.normalize_top_range(changes["top_range"])
            except ValueError:
                raise ValueError("请选择有效的榜单时间范围") from None
        options = dict(changes)
        if "out_root" in changes:
            try:
                target = Path(changes["out_root"]).expanduser()
                if target.is_reserved() or (target.drive and not target.is_absolute()):
                    raise ValueError("下载目录无效")
                root = self.path.parent / target
                folder = root.resolve()
                if folder in self.path.parents or folder in W.BASE_DIR.parents or folder == W.BASE_DIR:
                    raise ValueError("请将图片保存在独立的下载目录中")
                if folder.exists() and not folder.is_dir():
                    raise ValueError("下载目录不能是文件")
            except (OSError, RuntimeError):
                raise ValueError("下载目录无效") from None
            options["out_root"] = root
            if "index_root" not in self.data:
                options["index_root"] = root
            if "index_out" not in self.data:
                options["index_out"] = root / "wall.html"
        try:
            # replace 重新运行 Config 的通用校验，避免在界面层重复维护比例等规则。
            return replace(self.cfg, **options), changes
        except (ValueError, TypeError):
            raise ValueError("请检查比例、归档方式、日志级别及配置文件中的高级选项") from None

    def render(self, changes):
        """剥离注释后字符位置不变，直接在原文替换有变动的顶层字段值。"""
        if self.raw is None:
            return (json.dumps({**self.values, **changes}, ensure_ascii=False, indent=2) + "\n").encode()
        decoder = json.JSONDecoder()
        skip = re.compile(r"\s*").match
        start = skip(self.clean).end() + 1
        pos = skip(self.clean, start).end()
        edits = []
        seen = set()
        while self.clean[pos] != "}":
            key, end = decoder.raw_decode(self.clean, pos)
            if key in seen:
                raise ValueError("配置文件有重复的键，请先修复")
            seen.add(key)
            colon = skip(self.clean, end).end()
            pos = skip(self.clean, colon + 1).end()
            _, end = decoder.raw_decode(self.clean, pos)
            if key in changes:
                edits.append((pos, end, json.dumps(changes[key], ensure_ascii=False)))
            pos = skip(self.clean, end).end()
            if self.clean[pos] == ",":
                pos = skip(self.clean, pos + 1).end()
        text = self.text
        for pos, end, fragment in reversed(edits):
            text = text[:pos] + fragment + text[end:]
        new = {k: v for k, v in changes.items() if k not in seen}
        if new:
            block = json.dumps(new, ensure_ascii=False, indent=2)[1:-1]
            if seen:
                block = block.rstrip() + ","
            if "\r\n" in self.text:
                block = block.replace("\n", "\r\n")
            text = text[:start] + block + text[start:]
        return text.encode("utf-8-sig" if self.raw.startswith(b"\xef\xbb\xbf") else "utf-8")

    def write(self, changes):
        content = self.render(changes)
        if content == self.raw:
            return
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as handle:
                tmp = Path(handle.name)
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            if _read_file() != (self.path, self.raw):
                raise ValueError("配置已变更，请刷新后重试")
            os.replace(tmp, self.path)
        except OSError:
            raise ValueError("保存配置失败，请检查目录权限和文件占用情况") from None
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)


def read() -> dict:
    """读取生效配置和版本，文件不存在时不落盘。"""
    with _LOCK:
        doc = _Document()
        return {"values": doc.values, "revision": doc.revision}


def save(values: dict, revision: str) -> dict:
    """按表单差异原子保存，保留登录凭据和界面未展示的配置。"""
    with _LOCK:
        doc = _Document()
        _, changes = doc.prepare(values, revision)
        doc.write(changes)
        updated = _Document()
        return {"values": updated.values, "revision": updated.revision}


def snapshot(values: dict, revision: str) -> W.Config:
    """用当前表单创建任务快照，不保存，也不受后续编辑影响。"""
    with _LOCK:
        return _Document().prepare(values, revision)[0]
