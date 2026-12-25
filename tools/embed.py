#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
embed.py —— 零依赖单源静态组装器（标准库实现，无 npm / bundler）。

将模块化源码确定性组装为单文件 course/index.html，确保：
  1. 双击 course/index.html（file:// 协议）无 CORS/fetch 断裂，离线可降级运行；
  2. python -m http.server 与 GitHub Pages 行为与本地双击完全一致；
  3. 内嵌的 harness_web.py 与 course/assets/harness_web.py 逐字节一致并通过 compile() 校验。

组装清单（全部在仓库内显式有序）：
  - 模板骨架: course/src/template.html
  - 样式模块: course/src/styles/{tokens,layout,components}.css
  - 章节片段: course/src/chapters/ch{0..5}.html
  - Python 内核: course/assets/harness_web.py
  - 前端模块: course/src/js/{config,dom,store,kernel,renderer,player,panels,export,main}.js

用法（在仓库根目录）：
  python tools/embed.py          # 重新生成 course/index.html
  python tools/embed.py --check  # 仅检查 course/index.html 是否与源码严格一致（漂移则退出码 1）
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "course" / "src"
TEMPLATE = SRC_DIR / "template.html"
PY_SRC = ROOT / "course" / "assets" / "harness_web.py"
OUT_HTML = ROOT / "course" / "index.html"

CSS_FILES = [
    SRC_DIR / "styles" / "tokens.css",
    SRC_DIR / "styles" / "layout.css",
    SRC_DIR / "styles" / "components.css",
]

CHAPTER_FILES = [
    SRC_DIR / "chapters" / f"ch{i}.html" for i in range(6)
]

JS_FILES = [
    SRC_DIR / "js" / "config.js",
    SRC_DIR / "js" / "dom.js",
    SRC_DIR / "js" / "store.js",
    SRC_DIR / "js" / "kernel.js",
    SRC_DIR / "js" / "renderer.js",
    SRC_DIR / "js" / "player.js",
    SRC_DIR / "js" / "panels.js",
    SRC_DIR / "js" / "export.js",
    SRC_DIR / "js" / "main.js",
]

PY_BEGIN = "#__BEGIN_HARNESS_WEB_PY__"
PY_END = "#__END_HARNESS_WEB_PY__"
CSS_SLOT = "/*__INLINE_CSS__*/"
CHAPTERS_SLOT = "<!--__CHAPTERS__-->"
JS_SLOT = "/*__INLINE_JS__*/"


def _read_utf8(path: Path) -> str:
    if not path.is_file():
        sys.exit(f"缺少源文件: {path}")
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _replace_once(text: str, marker: str, payload: str, label: str) -> str:
    if marker not in text:
        sys.exit(f"模板里缺少占位符 {marker}（{label}）")
    # 函数式替换，避免 re.sub 把源码里的 \\n 展开为真实换行
    return re.sub(re.escape(marker), lambda _: payload, text, count=1)


def assemble() -> tuple[str, str]:
    """按固定模块顺序生成完整 course/index.html 内容，并返回 (html, py_src)。"""
    template = _read_utf8(TEMPLATE)
    css_bundle = "\n\n".join(_read_utf8(p).rstrip("\n") for p in CSS_FILES)
    chapters_bundle = "\n\n".join(_read_utf8(p).rstrip("\n") for p in CHAPTER_FILES)
    js_bundle = "\n\n".join(_read_utf8(p).rstrip("\n") for p in JS_FILES)
    py_src = _read_utf8(PY_SRC).rstrip("\n")

    # 编译校验：确保 Python 源码零语法错误
    try:
        compile(py_src, str(PY_SRC.name), "exec")
    except SyntaxError as exc:
        sys.exit(f"harness_web.py 语法校验失败: {exc}")

    html = _replace_once(template, CSS_SLOT, css_bundle, "CSS")
    html = _replace_once(html, CHAPTERS_SLOT, chapters_bundle, "Chapters")
    html = _replace_once(html, JS_SLOT, js_bundle, "JS")

    py_pattern = re.compile(re.escape(PY_BEGIN) + r"\n[\s\S]*?" + re.escape(PY_END))
    if not py_pattern.search(html):
        sys.exit("模板里缺少 Python 嵌入标记块")
    html = py_pattern.sub(lambda _: f"{PY_BEGIN}\n{py_src}\n{PY_END}", html, count=1)

    # 校验：确保无残留占位符且内嵌 Python 与源文件逐字节一致
    for slot in (CSS_SLOT, CHAPTERS_SLOT, JS_SLOT):
        if slot in html:
            sys.exit(f"生成产物存在未替换的占位符: {slot}")
    extracted = html.split(PY_BEGIN + "\n", 1)[1].split("\n" + PY_END, 1)[0]
    if extracted != py_src:
        sys.exit("内部错误：内嵌 Python 与源文件字节不一致")

    return html, py_src


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Assemble single-file course/index.html")
    parser.add_argument(
        "--check",
        action="store_true",
        help="只校验 course/index.html 与源码是否一致，不写盘（不一致返回退出码 1）",
    )
    args = parser.parse_args()

    assembled, py_src = assemble()

    if args.check:
        if not OUT_HTML.is_file():
            sys.exit("DRIFT: course/index.html 不存在，请运行 python tools/embed.py")
        current = OUT_HTML.read_text(encoding="utf-8").replace("\r\n", "\n")
        if current != assembled:
            sys.exit("DRIFT: course/index.html 与 course/src/* 或 harness_web.py 不同步，请运行 python tools/embed.py")
        print(f"OK: course/index.html 与全部源文件及 {PY_SRC.name}（{len(py_src)} 字符）逐字节一致")
        return

    OUT_HTML.write_text(assembled, encoding="utf-8", newline="\n")
    print(
        f"OK: 已组装 {OUT_HTML.relative_to(ROOT)}（{len(assembled)} 字符："
        f"{len(CSS_FILES)} CSS + {len(CHAPTER_FILES)} 章节 + {len(JS_FILES)} JS + "
        f"{PY_SRC.name} {len(py_src)} 字符）"
    )


if __name__ == "__main__":
    main()
