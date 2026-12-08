# -*- coding: utf-8 -*-
"""构建 Windows 安装包（Inno Setup 6）。

用法（在仓库根目录）：
    python scripts/build_installer.py

产物：dist/installer/Forge41ModHub-Setup-<version>.exe
安装包不进 git、也不上传 GitHub Release（更新通道只发更新包 zip）。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_meta import RELEASE_DIR, ROOT, load_cfg  # noqa: E402

DIST = ROOT / "dist" / "installer"
LANG_NAME = "ChineseSimplified.isl"
LANG_URL = "https://raw.githubusercontent.com/jrsoftware/issrc/main/Files/Languages/ChineseSimplified.isl"


def find_iscc() -> Path:
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ]
    for p in candidates:
        if p.is_file():
            return p
    found = shutil.which("iscc")
    if found:
        return Path(found)
    raise SystemExit("[FAIL] 找不到 ISCC.exe，请先安装 Inno Setup 6：winget install JRSoftware.InnoSetup")


def ensure_language() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    path = DIST / LANG_NAME
    if path.exists() and path.stat().st_size > 1000:
        return
    req = urllib.request.Request(LANG_URL, headers={"User-Agent": "Forge41ModHub-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        path.write_bytes(r.read())
    print("已下载语言文件:", path)


def main() -> int:
    cfg = load_cfg()
    version = str(cfg["version"])
    if not RELEASE_DIR.exists():
        raise SystemExit(f"[FAIL] 发布解压目录不存在：{RELEASE_DIR}；先跑 scripts/build_release.py")
    ensure_language()
    iscc = find_iscc()
    iss = ROOT / "installer" / "Forge41ModHub.iss"
    # Inno 6 读取含中文的 .iss/.ps1 需要 UTF-8 BOM
    for f in (iss, ROOT / "installer" / "bootstrap.ps1"):
        raw = f.read_bytes()
        if not raw.startswith(b"\xef\xbb\xbf"):
            f.write_bytes(b"\xef\xbb\xbf" + raw)
    cmd = [str(iscc), f"/DAppVersion={version}", str(iss)]
    print("ISCC:", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    tail = "\n".join((proc.stdout or "").splitlines()[-8:])
    print(tail)
    if proc.returncode != 0:
        print((proc.stderr or "")[:1000])
        return 1
    exe = DIST / f"Forge41ModHub-Setup-{version}.exe"
    if not exe.exists():
        print("[FAIL] 没找到生成的安装包:", exe)
        return 1
    data = exe.read_bytes()
    print(f"\ninstaller: {exe}")
    print(f"size     : {len(data)} bytes")
    print(f"sha256   : {hashlib.sha256(data).hexdigest()}")
    print("注意：安装包不进 git、不上传 GitHub Release。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
