# -*- coding: utf-8 -*-
"""统一改版本号，避免「version.json 改了、index.html 的 ?v= 忘了改」。

用法：
    python scripts/bump_version.py --show                 # 看当前版本
    python scripts/bump_version.py --version 1.0.2        # 自动把前端 yNN 加 1
    python scripts/bump_version.py --version 1.0.2 --build 20261208y01
    python scripts/bump_version.py --version 1.0.2 --dry-run

只改两个地方：
    version.json              的 version
    app/index.html            两处 ?v=  （CSS 与 JS 必须一致，否则浏览器缓存混用）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_PATH = ROOT / "version.json"
INDEX_PATH = ROOT / "app" / "index.html"
VER_RE = re.compile(r"^\d+\.\d+\.\d+$")
TAG_RE = re.compile(r"^(\d{8})y(\d+)$")


def current_tags(html: str) -> list[str]:
    return re.findall(r"\?v=([0-9A-Za-z]+)", html)


def next_tag(tags: list[str]) -> str:
    if not tags:
        raise SystemExit("[FAIL] index.html 里找不到 ?v=，请用 --build 指定")
    if len(set(tags)) != 1:
        raise SystemExit(f"[FAIL] index.html 两处 ?v= 不一致：{tags}，先修好再 bump")
    m = TAG_RE.match(tags[0])
    if not m:
        raise SystemExit(f"[FAIL] 现有 ?v={tags[0]} 不是「日期yNN」格式，请用 --build 指定新值")
    date, n = m.group(1), int(m.group(2))
    return f"{date}y{n + 1:0{len(m.group(2))}d}"


def main() -> int:
    ap = argparse.ArgumentParser(description="统一改版本号")
    ap.add_argument("--version", help="新版本号，例如 1.0.2")
    ap.add_argument("--build", help="指定前端 ?v= 的值；不填则把现有 yNN 加 1")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要修改的内容")
    ap.add_argument("--show", action="store_true", help="只显示当前版本")
    args = ap.parse_args()

    cfg = json.loads(VERSION_PATH.read_text(encoding="utf-8"))
    html = INDEX_PATH.read_text(encoding="utf-8")
    tags = current_tags(html)

    if args.show or not args.version:
        print("version.json : version = %s" % cfg.get("version"))
        print("frontend     : ?v= %s" % ", ".join(tags))
        if not args.version:
            print("\n要给新版本改号：--version 1.0.2")
        return 0

    if not VER_RE.match(args.version):
        raise SystemExit("[FAIL] 版本号要 X.Y.Z 三段数字，例如 1.0.2")

    old_version = str(cfg.get("version"))
    new_tag = args.build or next_tag(tags)
    if args.build and not re.match(r"^[0-9A-Za-z]+$", args.build):
        raise SystemExit("[FAIL] --build 只能包含字母数字，例如 20261208y01")

    print("version  : %s -> %s" % (old_version, args.version))
    print("frontend : ?v=%s -> ?v=%s" % (tags[0], new_tag))
    if args.dry_run:
        print("（dry-run，没有写入）")
        return 0

    cfg["version"] = args.version
    VERSION_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    html2 = re.sub(r"\?v=[0-9A-Za-z]+", f"?v={new_tag}", html)
    INDEX_PATH.write_text(html2, encoding="utf-8")
    print("已写入。接着跑：")
    print("  python scripts/check_project.py")
    print("  python scripts/build_release.py")
    print("  python scripts/build_update_zip.py")
    print("发布只在明确要求时做，见 发布与更新.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
