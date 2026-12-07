# -*- coding: utf-8 -*-
"""打包 GitHub Release 用的更新包（只含程序文件，不含数据/缓存/下载）。

用法（在仓库根目录）：
    python scripts/build_update_zip.py

输出：
    dist/<version.json 里的 asset>      固定资产名，上传到 GitHub Release
    dist/SHA256SUMS.txt                 可一起上传（GitHub 没给 digest 时用）

程序文件清单来自 scripts/project_meta.py（以 updater.PROGRAM_FILES 为准），
加文件只改 updater.py 一处。
"""
from __future__ import annotations

import hashlib
import sys
import zipfile

from project_meta import DIST, load_cfg, update_zip, update_zip_entries, write_zip


def main() -> int:
    cfg = load_cfg()
    version = str(cfg["version"])
    entries = update_zip_entries()
    missing = [str(src) for src, _ in entries if not src.exists()]
    if missing:
        print("[FAIL] 缺少源文件: " + ", ".join(missing))
        return 1

    DIST.mkdir(exist_ok=True)
    out = update_zip()
    write_zip(out, entries)

    data = out.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    sums = DIST / "SHA256SUMS.txt"
    sums.write_text(f"{digest}  {out.name}\n", encoding="utf-8")

    app_count = sum(1 for _, arc in entries if arc.startswith("app/"))
    print(f"version : {version}")
    print(f"package : {out} ({len(data)} bytes)")
    print(f"sha256  : {digest}")
    print(f"files   : {len(entries)} 个（app {app_count} 个）")
    print("\n发布步骤：")
    print(f"  1. python scripts/bump_version.py --version <新版本号>   # 别手改两处版本")
    print(f"  2. 在 GitHub 建 Release，tag 用 v{version} 之后的版本号")
    print(f"  3. 上传 {out.name}（资产名必须与 version.json 的 asset 一致）")
    print(f"  4. 可一并上传 {sums.name}")
    print("  5. 客户端点标题栏的「检查软件更新」或运行 检查更新.bat")
    return 0


if __name__ == "__main__":
    sys.exit(main())
