# -*- coding: utf-8 -*-
"""重建发布包 release/Forge41ModHub_v1.0_20261207.zip 并自检。

用法（在 d:\\tkfmodtool 下）：
    python scripts/build_release.py

自检项：
1. 条目数必须为 8，且路径与预期完全一致；
2. 包内 index.html 的 CSS/JS 版本参数必须一致且等于当前源码里的版本；
3. 每个条目与源文件 sha256 必须一致；
4. 不能包含 cache/、downloads/、oddba_cookie.txt；
5. 第 4 行失败任一项则退出码非 0。
"""
import hashlib
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIP = os.path.join(ROOT, "release", "Forge41ModHub_v1.0_20261207.zip")

# (源文件, 包内路径)
ENTRIES = [
    ("data/mods.json", "网站快照数据/网站数据/mods.json"),
    ("data/oddba_mods.json", "网站快照数据/网站数据/oddba_mods.json"),
    ("data/descriptions.json", "网站快照数据/网站数据/descriptions.json"),
    ("server.py", "网站本地服务器/server.py"),
    ("app/app.js", "网站本地服务器/app/app.js"),
    ("app/index.html", "网站本地服务器/app/index.html"),
    ("app/style.css", "网站本地服务器/app/style.css"),
    ("updater.py", "网站本地服务器/updater.py"),
    ("LICENSE", "网站本地服务器/LICENSE"),
    ("version.json", "网站本地服务器/version.json"),
    ("检查更新.bat", "网站本地服务器/检查更新.bat"),
    ("启动服务器.bat", "网站本地服务器/启动服务器.bat"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    missing = [s for s, _ in ENTRIES if not os.path.exists(os.path.join(ROOT, s.replace("/", os.sep)))]
    if missing:
        print("[FAIL] 缺少源文件: " + ", ".join(missing))
        return 1

    os.makedirs(os.path.dirname(ZIP), exist_ok=True)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in ENTRIES:
            z.write(os.path.join(ROOT, src.replace("/", os.sep)), arc)

    print("zip built: %s (%d bytes)" % (ZIP, os.path.getsize(ZIP)))

    ok = True
    with zipfile.ZipFile(ZIP) as z:
        names = z.namelist()
        if len(names) != len(ENTRIES):
            print("[FAIL] 条目数 %d != %d" % (len(names), len(ENTRIES)))
            ok = False
        for src, arc in ENTRIES:
            if arc not in names:
                print("[FAIL] 缺少条目 " + arc)
                ok = False
                continue
            a = sha(z.read(arc))
            b = sha(open(os.path.join(ROOT, src.replace("/", os.sep)), "rb").read())
            if a != b:
                print("[FAIL] 内容不一致 " + arc)
                ok = False
        bad = [n for n in names if "cookie" in n.lower() or n.startswith("cache")
               or "downloads" in n or n.endswith("/")]
        if bad:
            print("[FAIL] 包含不该打包的文件: " + ", ".join(bad))
            ok = False

        html = z.read("网站本地服务器/app/index.html").decode("utf-8")
        vers = re.findall(r"\?v=([0-9A-Za-z]+)", html)
        src_vers = re.findall(r"\?v=([0-9A-Za-z]+)",
                              open(os.path.join(ROOT, "app", "index.html"), encoding="utf-8").read())
        if len(vers) != 2 or len(set(vers)) != 1:
            print("[FAIL] index.html 版本参数异常: " + repr(vers))
            ok = False
        elif src_vers and set(vers) != set(src_vers):
            print("[FAIL] 包内版本 %r 与源码版本 %r 不一致" % (vers, src_vers))
            ok = False
        else:
            print("version : ?v=%s -> package[%s]" % (",".join(set(vers)), len(vers)))

    print("ALL CHECKS PASSED" if ok else "CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
