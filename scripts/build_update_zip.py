# -*- coding: utf-8 -*-
"""打包 GitHub Release 用的更新包（只含程序文件，不含数据/缓存/下载）。

用法（在 d:\\tkfmodtool 下）：
    python scripts/build_update_zip.py

产物：
    dist/Forge41ModHub-update.zip      固定名，上传到 GitHub Release 的资产名
    dist/SHA256SUMS.txt                可一起上传（GitHub 没给 digest 时用）

包内只允许：app/**、server.py、updater.py、version.json、启动服务器.bat、检查更新.bat
"""
import hashlib
import os
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
OUT = DIST / "Forge41ModHub-update.zip"
SUMS = DIST / "SHA256SUMS.txt"

PROGRAM_FILES = ["server.py", "updater.py", "version.json", "LICENSE", "检查更新.bat"]
EXTRA = [("启动服务器.bat", "启动服务器.bat")]
APP_DIR = ROOT / "app"


def main() -> int:
    try:
        import json
        cfg = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
        version = str(cfg.get("version") or "0.0.0")
    except (OSError, ValueError):
        print("[FAIL] 读不到 version.json")
        return 1

    entries = []
    for name in PROGRAM_FILES:
        src = ROOT / name
        if not src.exists():
            print("[FAIL] 缺少源文件: " + name)
            return 1
        entries.append((src, name))
    for src_rel, arc in EXTRA:
        src = ROOT / src_rel
        if not src.exists():
            print("[FAIL] 缺少源文件: " + src_rel)
            return 1
        entries.append((src, arc))
    for p in sorted(APP_DIR.glob("*")):
        if p.is_file():
            entries.append((p, "app/" + p.name))

    DIST.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in entries:
            z.write(src, arc)

    data = OUT.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    SUMS.write_text(f"{sha}  {OUT.name}\n", encoding="utf-8")
    print(f"version : {version}")
    print(f"package : {OUT} ({len(data)} bytes)")
    print(f"sha256  : {sha}")
    print(f"files   : {len(entries)} 个（app {len(entries) - len(PROGRAM_FILES) - len(EXTRA)} 个）")
    print("\n发布步骤：")
    print(f"  1. 在 GitHub 建 Release，tag 用 v{version}（比当前 version.json 的版本大的号）")
    print(f"  2. 上传 {OUT.name}（资产名必须与 version.json 的 asset 一致）")
    print(f"  3. 可一并上传 {SUMS.name}")
    print("  4. 把 version.json 里的 repo 填成 owner/name（只需一次）")
    print("  5. 客户端点标题栏的「检查软件更新」或运行 检查更新.bat")
    return 0


if __name__ == "__main__":
    sys.exit(main())
