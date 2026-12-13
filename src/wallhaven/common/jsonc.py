"""JSONC：带注释的 JSON。

标准 `json` 不认注释（RFC 8259 里没有这个语法），拿 `json.loads` 直接读带 `#` 的文件会抛：

    json.decoder.JSONDecodeError: Expecting property name enclosed in double quotes:
    line 2 column 3 (char 4)

报错里连“注释”两个字都不提，用户看到只会以为文件坏了。但配置文件不写注释又没法看，
所以这里自己剥一层：**先去注释，再交给标准 json**。

支持三种写法：

    # 行注释          到行尾
    // 行注释         到行尾（老文件兼容）
    /* 块注释 */      可跨行

字符串里的这些符号原样保留 —— `"colors": "#66ccff, #ff0000"` 不会被截断，
`"url": "https://wallhaven.cc"` 里的 `//` 也不会被当成注释。做法是逐字符扫描，
遇到双引号就整体跳过（含 `\\"` 转义）。

两个用途：

1. 运行时读配置：`load(path)` —— 用户可以在 config.json 里写 `#` 注释；
2. 打包时出干净版：`to_plain(text)` —— 把带注释的模板变成**纯合法 JSON**，
   发给小白的那份 config.json 用这个，任何编辑器/校验器都不标红。
"""
from __future__ import annotations

import json
from pathlib import Path

__all__ = ["strip_json_comments", "loads", "load", "to_plain"]


def strip_json_comments(text: str) -> str:
    """去掉 # / // / /* */ 注释，字符串里的符号不碰。注释换成空格以保住行号。"""
    out = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:      # 转义：下一个字符无条件保留
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            while i < n and text[i] not in "\r\n":
                out.append(" ")
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] not in "\r\n":
                out.append(" ")
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            out.append("  ")
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def loads(text: str):
    """解析带注释的 JSON 文本。"""
    return json.loads(strip_json_comments(text))


def load(path) -> dict:
    """读带注释的 JSON 文件。utf-8-sig：记事本 / Set-Content 存的带 BOM 文件也能读。"""
    return loads(Path(path).read_text(encoding="utf-8-sig"))


def to_plain(text: str, indent: int = 2) -> str:
    """带注释的 JSON 文本 -> 纯合法 JSON 文本（注释被丢掉，键顺序保留）。

    打包时用它生成发给用户的 config.json：JSON 规范不允许注释，而用户的编辑器
    （VS Code / JetBrains / 在线校验器）都按规范校验，带 # 就满屏红波浪线。
    想要注释的参考版另存成 config.example.json，两份一起发。
    """
    data = loads(text)
    return json.dumps(data, indent=indent, ensure_ascii=False) + "\n"
