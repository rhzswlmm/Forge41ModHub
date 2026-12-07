# -*- coding: utf-8 -*-
"""项目自检：语法、版本一致性、打包清单、本地包是否与源码一致。

用法：
    python scripts/check_project.py             # 基础检查（CI 用这个）
    python scripts/check_project.py --packages  # 额外核对本地 release/dist 包

任何 FAIL 退出码为 1；CI 里 push 即触发。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from project_meta import (  # noqa: E402
    APP_DIR, PROGRAM_FILES, RELEASE_ZIP, ROOT, VERSION_PATH,
    load_cfg, release_zip_entries, update_zip, update_zip_entries,
)

FAILS: list[str] = []
WARNS: list[str] = []


def ok(msg: str) -> None:
    print("  [ok]   " + msg)


def warn(msg: str) -> None:
    WARNS.append(msg)
    print("  [warn] " + msg)


def bad(msg: str) -> None:
    FAILS.append(msg)
    print("  [FAIL] " + msg)


def check_config() -> dict:
    print("\n== 配置与版本 ==")
    try:
        cfg = json.loads(VERSION_PATH.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        bad(f"version.json 读不了：{e}")
        return {}
    if not re.match(r"^\d+\.\d+\.\d+$", str(cfg.get("version", ""))):
        bad(f"version 不是 X.Y.Z：{cfg.get('version')!r}")
    else:
        ok(f"version = {cfg['version']}")
    repo = str(cfg.get("repo") or "")
    if repo and not re.match(r"^[\w.-]+/[\w.-]+$", repo):
        bad(f"repo 不是 owner/name：{repo!r}")
    elif repo:
        ok(f"repo = {repo}")
    else:
        warn("repo 为空：网页更新按钮会提示未配置")
    if not cfg.get("asset"):
        bad("asset 为空")
    else:
        ok(f"asset = {cfg['asset']}")
    return cfg


def check_frontend() -> None:
    print("\n== 前端版本号 ==")
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    tags = re.findall(r"\?v=([0-9A-Za-z]+)", html)
    if len(tags) != 2:
        bad(f"index.html 应有 2 处 ?v=，实际 {len(tags)} 处")
    elif len(set(tags)) != 1:
        bad(f"两处 ?v= 不一致：{tags}")
    else:
        ok(f"?v={tags[0]}（CSS/JS 一致）")


def check_program_files() -> None:
    print("\n== 程序文件清单（updater.PROGRAM_FILES）==")
    missing = [f for f in PROGRAM_FILES if not (ROOT / f).exists()]
    if missing:
        bad("缺少程序文件：" + ", ".join(missing))
    else:
        ok(f"{len(PROGRAM_FILES)} 个：{', '.join(PROGRAM_FILES)}")
    apps = sorted(p.name for p in APP_DIR.glob("*") if p.is_file())
    if not apps:
        bad("app/ 目录为空")
    else:
        ok("app/：" + ", ".join(apps))


def check_syntax() -> None:
    print("\n== 语法检查 ==")
    py_files = [ROOT / "server.py", ROOT / "updater.py"] + sorted((ROOT / "scripts").glob("*.py"))
    for p in py_files:
        try:
            compile(p.read_text(encoding="utf-8"), str(p), "exec")
        except SyntaxError as e:
            bad(f"{p.name}: {e}")
    ok(f"Python {len(py_files)} 个文件语法通过")

    node = shutil.which("node")
    if not node:
        warn("没装 node，跳过 app.js 语法检查")
        return
    r = subprocess.run([node, "--check", str(APP_DIR / "app.js")], capture_output=True, text=True)
    if r.returncode != 0:
        bad("app.js 语法错误：" + (r.stderr or "").strip()[:200])
    else:
        ok("app.js 语法通过（node --check）")


def check_gitignore() -> None:
    print("\n== .gitignore ==")
    try:
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    except OSError:
        warn("没有 .gitignore")
        return
    need = ["cache/", "downloads/", "release/", "dist/", "tmp/", "__pycache__/"]
    miss = [n for n in need if n not in text]
    if miss:
        warn("建议补上：" + ", ".join(miss))
    else:
        ok("运行时目录与构建产物已忽略")


def sha(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def check_zip(path: Path, entries: list[tuple[Path, str]], label: str, cfg: dict,
              version_arc: str) -> None:
    if not path.exists():
        bad(f"{label} 不存在：{path}")
        return
    z = zipfile.ZipFile(path)
    names = set(z.namelist())
    expect = {arc for _, arc in entries}
    if names != expect:
        for arc in sorted(expect - names):
            bad(f"{label} 缺条目：{arc}")
        for arc in sorted(names - expect):
            bad(f"{label} 多条目：{arc}")
    diff = [arc for src, arc in entries if arc in names and sha(z.read(arc)) != sha(src.read_bytes())]
    for arc in diff:
        bad(f"{label} 内容落后于源码：{arc}")
    try:
        pkg = json.loads(z.read(version_arc))
        if str(pkg.get("version")) != str(cfg.get("version")):
            bad(f"{label} 内版本 {pkg.get('version')} != 当前 {cfg.get('version')}（需重建）")
    except Exception as e:  # noqa: BLE001
        bad(f"{label} 内 version.json 异常：{e}")
    if not diff and names == expect:
        ok(f"{label} 与源码一致（{len(names)} 条目）")


def check_packages(cfg: dict) -> None:
    print("\n== 本地包是否与源码一致 ==")
    check_zip(RELEASE_ZIP, release_zip_entries(), "完整包", cfg, "网站本地服务器/version.json")
    check_zip(update_zip(), update_zip_entries(), "更新包", cfg, "version.json")


def main() -> int:
    ap = argparse.ArgumentParser(description="项目自检")
    ap.add_argument("--packages", action="store_true", help="同时核对本地 release/dist 包")
    args = ap.parse_args()

    print(f"项目根目录：{ROOT}")
    cfg = check_config()
    check_frontend()
    check_program_files()
    check_syntax()
    check_gitignore()
    if args.packages and cfg:
        check_packages(cfg)

    print("\n== 结果 ==")
    if WARNS and not FAILS:
        print(f"  通过，{len(WARNS)} 条提示")
    if FAILS:
        print(f"  {len(FAILS)} 项失败：")
        for m in FAILS:
            print("   - " + m)
        return 1
    if not WARNS:
        print("  全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
