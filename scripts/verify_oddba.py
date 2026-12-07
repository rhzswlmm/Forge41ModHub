# -*- coding: utf-8 -*-
"""校验 ODDBA 数据：字段、重复、目标 SPT 支持、与旧数据对比。

用法：
    python scripts/verify_oddba.py --target 4.1.*
    python scripts/verify_oddba.py --target 4.1.6 --old cache/oddba_mods_prev_20261208.json

硬错误（重复 ID、条目不支持目标版本、缺标题）退出码 1；其余为提示。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import oddba_parse as op  # noqa: E402


def load(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", default=str(ROOT / "data" / "oddba_mods.json"))
    ap.add_argument("--old", default=str(ROOT / "cache" / "oddba_mods_prev_20261208.json"))
    ap.add_argument("--target", default="4.1.*", help="4.1.* 表示任意 4.1.x；或写具体版本如 4.1.6")
    args = ap.parse_args()

    payload = load(Path(args.new))
    if not payload:
        print("[FAIL] 读不到新数据:", args.new)
        return 1
    mods = payload.get("mods") or []
    old_payload = load(Path(args.old))
    old = (old_payload or {}).get("mods") or []

    fails = []
    print("== 基本 ==")
    print("条数:", len(mods), "| snapshot:", payload.get("snapshot"))
    print("stats:", {k: v for k, v in (payload.get("stats") or {}).items()
                    if k in ("target", "kept_spt", "dropped_not_spt", "kept_exact", "kept_generic")})
    ids = [m.get("post_id") for m in mods]
    dup = len(ids) - len(set(ids))
    if dup:
        fails.append(f"重复 post_id {dup} 个")

    print("\n== 字段 ==")
    missing_title = sum(1 for m in mods if not (m.get("title") or "").strip())
    missing_summary = sum(1 for m in mods if not (m.get("summary") or "").strip())
    no_download = sum(1 for m in mods
                      if not (m.get("files") or m.get("netdisk") or m.get("links") or m.get("has_download")))
    print("缺标题:", missing_title, "| 缺简介:", missing_summary, "| 无下载入口:", no_download)
    if missing_title:
        fails.append(f"{missing_title} 条缺标题")

    print("\n== 目标版本支持（%s）==" % args.target)
    unsupported = []
    for m in mods:
        versions = [str(v) for v in (m.get("versions") or [])]
        ok = (any(v.startswith("4.1") for v in versions)
              if args.target == "4.1.*" else op.supports_spt(versions, args.target))
        if not ok:
            unsupported.append(m)
    print("不支持:", len(unsupported))
    if unsupported:
        fails.append(f"{len(unsupported)} 条不支持 {args.target}")
        for m in unsupported[:5]:
            print("  -", (m.get("title") or "")[:60], m.get("versions"))

    print("\n== 分布 ==")
    print("spt_version:", Counter((m.get("spt_version") or "(空)") for m in mods).most_common(8))
    print("无模组版本:", sum(1 for m in mods if not m.get("version")))
    print("附件:", sum(1 for m in mods if m.get("files")),
          "| 网盘:", sum(1 for m in mods if m.get("netdisk")),
          "| 正文链接:", sum(1 for m in mods if m.get("links")))

    print("\n== 与旧数据对比 ==")
    old_ids = {m.get("post_id") for m in old}
    new_ids = set(ids)
    print("新增:", len(new_ids - old_ids), "| 移除:", len(old_ids - new_ids), "| 均保留:", len(old_ids & new_ids))

    print("\n== 可疑项（标题只写 5.0、靠版本缓存保留）==")
    sus = [m for m in mods if "5.0" in (m.get("spt_versions") or [])
           and not any(v.startswith("4.1") for v in (m.get("spt_versions") or []))]
    print("数量:", len(sus))
    for m in sus[:5]:
        print("  -", (m.get("title") or "")[:60], m.get("versions"))

    print("\n== 抽样 ==")
    for m in mods[:8]:
        print("-", (m.get("title") or "")[:54], "| spt", m.get("spt_version"),
              "| ver", m.get("version"), "| files", len(m.get("files") or []))

    if fails:
        print("\n结果：FAIL")
        for f in fails:
            print(" -", f)
        return 1
    print("\n结果：通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
