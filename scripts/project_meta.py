# -*- coding: utf-8 -*-
"""项目打包元数据：路径与文件清单的唯一来源。

三个地方原本各自维护一份「程序文件清单」，加一个文件要改三处，很容易漏：
- updater.py 的 PROGRAM_FILES（运行时解压白名单）
- scripts/build_update_zip.py 的 PROGRAM_FILES（更新包）
- scripts/build_release.py 的条目表（完整包）

现在统一以 updater.PROGRAM_FILES 为准，构建脚本只从这里取。
新增程序文件时：把文件放到仓库根目录 → 在 updater.PROGRAM_FILES 里加名字 → 完事。

注意：RELEASE_NAME 是完整包的顶层目录/zip 名，带历史日期，桌面快捷方式可能引用，别随手改。
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import updater  # noqa: E402  程序文件清单的唯一来源

PROGRAM_FILES: tuple[str, ...] = tuple(sorted(updater.PROGRAM_FILES))
APP_DIR = ROOT / "app"

RELEASE_NAME = "Forge41ModHub_v1.0_20261207"
RELEASE_DIR_NAME = "网站本地服务器"
RELEASE_DIR = ROOT / "release" / RELEASE_NAME
RELEASE_ZIP = ROOT / "release" / f"{RELEASE_NAME}.zip"
DIST = ROOT / "dist"

VERSION_PATH = ROOT / "version.json"

# 完整包里的数据快照（更新包不带数据）
DATA_ENTRIES = [
    ("data/mods.json", "网站快照数据/网站数据/mods.json"),
    ("data/oddba_mods.json", "网站快照数据/网站数据/oddba_mods.json"),
    ("data/descriptions.json", "网站快照数据/网站数据/descriptions.json"),
]


FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)  # 固定时间戳，保证同样的源码总是打出同样的 zip


def write_zip(path: Path, entries: list[tuple[Path, str]]) -> None:
    """按固定时间戳写 zip：同样的输入 → 同样的字节（可复现构建）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in entries:
            info = zipfile.ZipInfo(arc, FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, src.read_bytes())


def load_cfg() -> dict:
    """读 version.json；坏文件直接抛错，避免带着坏配置去打包。"""
    data = json.loads(VERSION_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data.get("version"):
        raise ValueError("version.json 缺少 version 字段")
    return data


def asset_name() -> str:
    return str(load_cfg().get("asset") or "Forge41ModHub-update.zip")


def update_zip() -> Path:
    return DIST / asset_name()


def program_sources() -> list[tuple[Path, str]]:
    """程序文件的 (源文件, 包内相对路径)；完整包和更新包共用。"""
    out: list[tuple[Path, str]] = []
    for rel in PROGRAM_FILES:
        out.append((ROOT / rel, rel))
    for p in sorted(APP_DIR.glob("*")):
        if p.is_file():
            out.append((p, f"app/{p.name}"))
    return out


def release_zip_entries() -> list[tuple[Path, str]]:
    """完整包的 (源文件, zip 内路径)。"""
    out: list[tuple[Path, str]] = [
        (ROOT / src, arc) for src, arc in DATA_ENTRIES
    ]
    prefix = RELEASE_DIR_NAME + "/"
    for src, rel in program_sources():
        out.append((src, prefix + rel))
    return out


def update_zip_entries() -> list[tuple[Path, str]]:
    """更新包的 (源文件, zip 内路径)：程序文件平铺在包根。"""
    return program_sources()
