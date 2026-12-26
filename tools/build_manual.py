"""生成双语使用说明（HTML → 交给 Chrome 打印成 PDF）。

    python tools/build_manual.py     # 写 _manual-{en,zh}.html 和 Manual-{EN,ZH}.md
    # 同时调用 Chrome 或 Edge 打印 Manual-EN.pdf / Manual-ZH.pdf

面向新用户和已有图库的用户，分别说明首次运行、手动迁移、后续更新和恢复。
双语正文维护在 docs/guide*.md，PDF 内嵌对应语言的下载和账号界面截图。

两条原则：
- 面向完全不懂代码的人：不出现命令行、不出现术语堆砌，步骤编号直接对应要双击的东西。
- 中英文是两份独立文档，不是机翻：英文版按英文读者的习惯重写，节号一致但措辞不逐句对齐。

本文件放在 tools/ 而不是 src/：src/ 下的东西会被 build_dist.py 原样复制进包，
说明书生成器不该跟着发出去。
"""
import base64
import html
import os
import re
import shutil
import subprocess
from pathlib import Path


# 脚本在 tools/，产物写到项目根目录
WS = Path(__file__).resolve().parents[1]


def read_version() -> str:
    """版本号只在 tools/version.txt 里写一次（build_dist.py 读的是同一个文件）。"""
    f = Path(__file__).with_name("version.txt")
    try:
        v = f.read_text(encoding="utf-8-sig").strip()
    except OSError as exc:
        raise SystemExit("读不到版本号：%s\n  %s" % (f, exc))
    if not v:
        raise SystemExit("%s 是空的，里面写一行版本号，例如 0.4.8" % f)
    return v


VER = read_version()

CSS = """
  @page { size: A4; margin: 15mm 17mm; }
  body { margin: 0; color: #17283e; font: 10.5pt/1.53 "Segoe UI","Microsoft YaHei",sans-serif; }
  section + section { break-before: page; }
  header { color: #486786; font-size: 9pt; border-bottom: 1px solid #c9d6e2; padding-bottom: 6px; }
  header span { float: right; }
  h1 { font-size: 21pt; margin: 10px 0 0; }
  h2 { font-size: 14pt; color: #155c95; margin: 15px 0 6px; break-after: avoid; }
  p, ol { margin: 7px 0; }
  ol { padding-left: 24px; }
  li { margin-bottom: 5px; }
  li::marker { color: #155c95; font-weight: bold; }
  p,li { break-inside: avoid; }
  code { font: 10pt Consolas, monospace; background: #edf3fa; padding: 1px 3px; }
  img { display: block; margin: 12px auto; max-width: 100%; max-height: 340px; border-radius: 6px; }
  img.account { max-height: 259px; }
  .note { background: #edf5fb; border-left: 3px solid #3072af; padding: 7px 10px; }
"""


def inline(text: str) -> str:
    """The guides use only bold UI labels and literal filenames inline."""
    text = html.escape(text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def render_guide(source: Path, lang: str) -> tuple[str, str]:
    """Use one source per language. The PDF embeds screenshots, the standalone MD needs no assets."""
    content = source.read_text(encoding="utf-8").strip()
    title = content.splitlines()[0].removeprefix("# ")
    page = [f'<!doctype html><html lang="{lang}"><meta charset="utf-8">',
            f"<title>{html.escape(title)}</title><style>{CSS}</style><body>"]
    md = []
    sections = content.split("\n---\n")
    for number, section in enumerate(sections, 1):
        page.append(f'<section><header>Wallhaven Gallery · Windows x64 · v{VER}'
                    f'<span>{number} / {len(sections)}</span></header>')
        in_list = False
        for line in section.strip().splitlines():
            item = re.fullmatch(r"\d+\. (.+)", line)
            if item:
                if not in_list:
                    page.append("<ol>")
                    if md and md[-1]:
                        md.append("")
                    in_list = True
                page.append(f"<li>{inline(item[1])}</li>")
                md.append(line)
                continue
            if in_list:
                page.append("</ol>")
                in_list = False
            if not line:
                continue
            shot = re.fullmatch(r"!\[([^]]+)\]\(images/(account|downloads)-(zh|en)\.png\)", line)
            if shot:
                asset = source.parent / "images" / f"{shot[2]}-{shot[3]}.png"
                data = base64.b64encode(asset.read_bytes()).decode("ascii")
                page.append(f'<img class="{shot[2]}" alt="{html.escape(shot[1])}" src="data:image/png;base64,{data}">')
                continue
            if line.startswith("!["):
                raise ValueError(f"Unknown guide image: {line}")
            md.extend(["", line])
            if line.startswith("# "):
                md.extend(["", f"Windows x64 · v{VER}"])
                page.append(f"<h1>{inline(line[2:])}</h1>")
            elif line.startswith("## "):
                page.append(f"<h2>{inline(line[3:])}</h2>")
            else:
                style = ' class="note"' if line.startswith(("**删除前", "**Before deleting", "**记住", "**Which Save")) else ""
                page.append(f"<p{style}>{inline(line)}</p>")
        if in_list:
            page.append("</ol>")
        page.append("</section>")
    page.append("</body></html>")
    return "\n".join(page), "\n".join(md).strip() + "\n"


# ---- PDF：直接用浏览器自带的 --print-to-pdf，不引 wkhtmltopdf 之类的依赖 ----
# 顺序按「这台机器上最可能装的」排：Chrome 优先，Edge 兜底（Win10/11 自带）。
def browser_candidates() -> list:
    """从 PATH 和系统环境变量推导浏览器位置，不硬编码安装盘符。"""
    out = []
    browsers = (
        ("chrome.exe", ("Google", "Chrome", "Application", "chrome.exe")),
        ("msedge.exe", ("Microsoft", "Edge", "Application", "msedge.exe")),
    )
    for exe_name, parts in browsers:
        found = shutil.which(exe_name)
        if found and found not in out:
            out.append(found)
        for env_name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_name)
            if not base:
                continue
            path = str(Path(base).joinpath(*parts))
            if path not in out:
                out.append(path)
    return out


def find_browser() -> str:
    for p in browser_candidates():
        if Path(p).is_file():
            return p
    return ""


def print_pdf(html: Path, pdf: Path) -> bool:
    """HTML → A4 PDF。找不到浏览器就跳过（md 还能看，不阻断打包）。"""
    exe = find_browser()
    if not exe:
        print("  跳过 %s：没找到 Chrome / Edge" % pdf.name)
        return False
    pdf.unlink(missing_ok=True)
    cmd = [exe, "--headless", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--print-to-pdf=%s" % pdf,
           html.resolve().as_uri()]
    try:
        subprocess.run(cmd, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.SubprocessError, OSError) as exc:
        print("  打 PDF 失败 %s：%s" % (pdf.name, exc))
        return False
    return pdf.is_file()


def main() -> None:
    """生成两份说明书：html + md + pdf，共 6 个文件，全写到项目根目录。"""
    for lang, name in (("en", "guide.md"), ("zh", "guide.zh-CN.md")):
        page, md = render_guide(WS / "docs" / name, "zh-CN" if lang == "zh" else lang)
        html_path = WS / f"_manual-{lang}.html"
        md_path = WS / f"Manual-{lang.upper()}.md"
        pdf_path = WS / f"Manual-{lang.upper()}.pdf"
        html_path.write_text(page, encoding="utf-8")
        md_path.write_text(md, encoding="utf-8")
        print(f"{md_path.name}: {md_path.stat().st_size} bytes")
        if print_pdf(html_path, pdf_path):
            print(f"{pdf_path.name}: {pdf_path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
