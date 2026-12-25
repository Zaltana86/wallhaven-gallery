#!/usr/bin/env python3
"""把 dist/ 里的分发包传到 GitHub Release（幂等：重复跑只补缺的东西）。

典型用法：

    uv run python tools\\build_dist.py       # 先打包，产物落在 dist/
    # 按 PACKAGING.md 签名，补发时只需可信 UPDATE_PUBLIC_KEY
    uv run python tools\\release.py          # 打 tag（缺的话）→ 建 release → 传签名清单和两个 zip

    uv run python tools\\release.py --dry-run          # 只打印要做什么
    uv run python tools\\release.py --tag wallhaven-gallery-0.5.1

正文来源：docs/release-notes/<tag>.md；没有这个文件就用
「上一个 tag 到 HEAD 的提交列表」自动拼一段。

凭据：用 `git credential fill` 取（和你 git push 用的是同一份，脚本不落盘、不回显）。
classic PAT 需要 repo 权限；fine-grained token 需要 Contents 读写 + Metadata 只读。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
NOTES_DIR = ROOT / "docs" / "release-notes"
DEFAULT_REPO = "Zaltana86/wallhaven-gallery"
NAME = "wallhaven-gallery"


def load_version() -> str:
    return (Path(__file__).with_name("version.txt")).read_text(encoding="utf-8").strip()


def run_git(*args: str, check: bool = True) -> str:
    res = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if check and res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败：{res.stderr.strip()}")
    return res.stdout.strip()


def repo_slug() -> str:
    """仓库名从 origin 推导：改仓库名后只改 remote，脚本和 workflow 都不用动。"""
    url = run_git("remote", "get-url", "origin", check=False)
    m = re.search(r"github\.com[:/]+([^/]+)/([^/\s]+?)(?:\.git)?$", url.strip())
    return f"{m.group(1)}/{m.group(2)}" if m else DEFAULT_REPO


def api_base() -> str:
    return f"https://api.github.com/repos/{repo_slug()}"


def git_token() -> str:
    """从 git 的凭据助手取 github.com 的 token（Windows Credential Manager / macOS keychain / store）。"""
    payload = "protocol=https\nhost=github.com\n\n"
    res = subprocess.run(["git", "credential", "fill"], input=payload,
                         capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if res.returncode != 0:
        raise RuntimeError(f"git credential fill 失败：{res.stderr.strip()}")
    for line in res.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("git 里没有 github.com 的凭据：先 `git push` 一次让它记住，或用 HTTPS 克隆")


def api(url: str, token: str, method: str = "GET", data: bytes | None = None,
        content_type: str = "application/json", ok: tuple = (200, 201)) -> dict:
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"token {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "wallhaven-gallery-release")
    if data is not None:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"{method} {url} -> HTTP {exc.code}：{detail}") from None


def _version_key(tag: str) -> tuple:
    """wallhaven-gallery-0.4.9 → (0, 4, 9)，用来按版本号而不是字典序挑「上一个 tag」。"""
    nums = re.findall(r"\d+", tag.rsplit("-", 1)[-1])
    return tuple(int(n) for n in nums)


def previous_tag(tag: str) -> str:
    """比当前 tag 小的最近一个 tag（4.10 要排在 4.9 后面，字典序会弄错）。"""
    key = _version_key(tag)
    older = [t for t in run_git("tag", "-l").splitlines() if _version_key(t) < key]
    return max(older, key=_version_key) if older else ""


def auto_notes(tag: str) -> str:
    prev = previous_tag(tag)
    rng = f"{prev}..HEAD" if prev else "HEAD"
    log = run_git("log", "--pretty=format:- %s (%h)", rng)
    ver = tag.replace(f"{NAME}-", "")
    return (
        f"### Download\n"
        f"- **`{NAME}-{ver}-portable.zip`** — Windows x64, unzip and double-click, no Python needed\n"
        f"- `{NAME}-{ver}.zip` — slim build, requires Python 3.10+\n\n"
        f"### Changes\n{log}\n"
    )


def notes_for(tag: str) -> str:
    f = NOTES_DIR / f"{tag}.md"
    if f.exists():
        return f.read_text(encoding="utf-8").strip() + "\n"
    print(f"  没有 {f.relative_to(ROOT)}，用 git log 自动生成正文")
    return auto_notes(tag)


def ensure_tag(tag: str, dry: bool) -> None:
    if tag in run_git("tag", "-l").splitlines():
        print(f"  tag 已存在：{tag}")
    else:
        print(f"  打 tag：{tag}")
        if not dry:
            run_git("tag", "-a", tag, "-m", f"{tag}")
    remote = run_git("ls-remote", "--tags", "origin", f"refs/tags/{tag}", check=False)
    if remote:
        print("  tag 已在远端")
    else:
        print(f"  推送 tag 到 origin")
        if not dry:
            run_git("push", "origin", tag)


def find_release(tag: str, token: str) -> dict | None:
    url = f"{api_base()}/releases/tags/{urllib.parse.quote(tag)}"
    try:
        return api(url, token)
    except RuntimeError as exc:
        if "HTTP 404" in str(exc):
            return None
        raise


def is_newest(tag: str) -> bool:
    """这个 tag 是不是仓库里版本最高的。补发旧版本时不能抢 Latest 徽章。"""
    key = _version_key(tag)
    return all(_version_key(t) <= key for t in run_git("tag", "-l").splitlines())


def upsert_release(tag: str, title: str, body: str, token: str, dry: bool,
                   make_latest: bool = True) -> dict:
    rel = find_release(tag, token)
    # 补发旧版本时 make_latest 必须是 false，否则 GitHub 会把 Latest 指到旧版上去
    common = {"name": title, "body": body, "draft": False, "prerelease": False,
              "make_latest": "true" if make_latest else "false"}
    payload = json.dumps(common, ensure_ascii=False).encode("utf-8")
    if rel:
        print(f"  release 已存在（id={rel['id']}），更新标题与正文")
        if dry:
            return rel
        return api(f"{api_base()}/releases/{rel['id']}", token, "PATCH", payload)
    print("  创建 release")
    data = json.dumps(dict(common, tag_name=tag), ensure_ascii=False).encode("utf-8")
    if dry:
        return {}
    return api(f"{api_base()}/releases", token, "POST", data)


def upload(rel: dict, files: list[Path], token: str, dry: bool) -> None:
    rid = rel.get("id")
    if not rid:
        # dry-run 且 release 还不存在：没有 upload_url 可用，只报计划
        for f in files:
            print(f"  （dry-run）release 建好后会上传 {f.name}（{f.stat().st_size / 1024 / 1024:.2f} MB）")
        return
    have = {a["name"]: a for a in api(f"{api_base()}/releases/{rid}/assets", token)}
    for f in files:
        if f.name in have and have[f.name].get("digest") != "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest():
            raise RuntimeError(f"线上附件无法确认与本地一致，停止补发：{f.name}")
    base = rel["upload_url"].split("{", 1)[0]
    for f in files:
        if f.name in have:
            print(f"  跳过（线上已有）：{f.name}")
            continue
        size = f.stat().st_size / 1024 / 1024
        print(f"  上传 {f.name}（{size:.2f} MB）")
        if dry:
            continue
        url = f"{base}?name={urllib.parse.quote(f.name)}"
        mime = {".zip": "application/zip", ".json": "application/json"}.get(f.suffix, "application/octet-stream")
        res = api(url, token, "POST", f.read_bytes(), mime)
        print(f"    -> {res.get('state')} {res.get('size', 0) / 1024 / 1024:.2f} MB")


def main() -> int:
    ap = argparse.ArgumentParser(description="把 dist/ 的分发包发到 GitHub Release")
    ap.add_argument("--tag", default=f"{NAME}-{load_version()}", help="默认 wallhaven-gallery-<version.txt>")
    ap.add_argument("--notes", help="release 正文文件；默认 docs/release-notes/<tag>.md")
    ap.add_argument("--dry-run", action="store_true", help="只打印，不动远端")
    args = ap.parse_args()

    tag = args.tag
    title = f"{NAME} {tag.replace(f'{NAME}-', '')}"
    body = Path(args.notes).read_text(encoding="utf-8") if args.notes else notes_for(tag)

    manifest = DIST / "update.json"
    if not manifest.is_file() or tag != NAME + "-" + json.loads(manifest.read_bytes())["version"]:
        print("找不到此 tag 的签名清单，请按 PACKAGING.md 重新构建及签名", file=sys.stderr)
        return 2
    subprocess.run(["powershell.exe", "-NoProfile", "-File", str(ROOT / "tools/sign_update.ps1"),
                    "-Dist", str(DIST), "-VerifyOnly"], check=True)
    assets = [DIST / f"{tag}.zip", DIST / f"{tag}-portable.zip", manifest, DIST / "update.json.sig"]

    print(f"仓库 {repo_slug()}")
    print(f"tag  {tag}   正文 {len(body)} 字符   附件 {len(assets)} 个")
    ensure_tag(tag, args.dry_run)
    token = git_token()
    rel = upsert_release(tag, title, body, token, args.dry_run, is_newest(tag))
    upload(rel, assets, token, args.dry_run)
    if rel and not args.dry_run:
        print(f"\n完成：{rel.get('html_url')}")
        for a in api(f"{api_base()}/releases/{rel['id']}/assets", token):
            print(f"  {a['name']}  {a['size'] / 1024 / 1024:.2f} MB  {a['state']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
