# -*- coding: utf-8 -*-
"""重建完整发布包（数据快照 + 程序文件）并自检。

用法（在仓库根目录）：
    python scripts/build_release.py

输出：
    release/Forge41ModHub_v1.0_20261207.zip

文件清单来自 scripts/project_meta.py（程序文件以 updater.PROGRAM_FILES 为准），
不要在这里另加一份清单。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile

from project_meta import RELEASE_ZIP, load_cfg, release_zip_entries, write_zip


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    cfg = load_cfg()
    version = str(cfg["version"])
    entries = release_zip_entries()

    missing = [str(src) for src, _ in entries if not src.exists()]
    if missing:
        print("[FAIL] 缺少源文件: " + ", ".join(missing))
        return 1

    write_zip(RELEASE_ZIP, entries)
    print("zip built: %s (%d bytes)" % (RELEASE_ZIP, RELEASE_ZIP.stat().st_size))

    ok = True
    with zipfile.ZipFile(RELEASE_ZIP) as z:
        names = z.namelist()
        if len(names) != len(entries):
            print("[FAIL] 条目数 %d != %d" % (len(names), len(entries)))
            ok = False
        for src, arc in entries:
            if arc not in names:
                print("[FAIL] 缺少条目 " + arc)
                ok = False
                continue
            if sha(z.read(arc)) != sha(src.read_bytes()):
                print("[FAIL] 内容不一致 " + arc)
                ok = False

        html = z.read("网站本地服务器/app/index.html").decode("utf-8")
        vers = sorted(set(re.findall(r"\?v=([0-9A-Za-z]+)", html)))
        if len(vers) != 1:
            print("[FAIL] index.html 的 ?v= 不一致: " + repr(vers))
            ok = False
        else:
            print("frontend : ?v=%s" % vers[0])

        try:
            pkg_cfg = json.loads(z.read("网站本地服务器/version.json").decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            print("[FAIL] 包内 version.json 无法解析: %s" % e)
            ok = False
        else:
            if str(pkg_cfg.get("version")) != version:
                print("[FAIL] 包内版本 %r != version.json %r" % (pkg_cfg.get("version"), version))
                ok = False
            print("version  : %s -> package[%s]" % (version, pkg_cfg.get("version")))

    print("ALL CHECKS PASSED" if ok else "CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
