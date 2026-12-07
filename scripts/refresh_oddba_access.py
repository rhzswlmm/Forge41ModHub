#!/usr/bin/env python3
"""刷新 ODDBA 保留帖的实时访问状态。

列表接口不带“需要评论 / 需要登录 / 是否已解锁”这些信息，只能逐帖查详情。
本脚本读取 data/oddba_mods.json（通常是 --filter-41 之后的结果），把详情里的：
  need_comment   帖子需要评论后才能查看（power_actions 含 comment）
  login_required 原帖明确要求登录后才能下载/查看（power_actions 含 login，或正文明确写了“登录后…”）
  has_access     当前账号是否已解锁
  coins          金币价格
  open_files     可直接下载的站内附件数
  has_netdisk    是否有网盘链接
写回每条记录，供前端“额外信息”栏展示。

用法：
  python scripts/refresh_oddba_access.py
  python scripts/refresh_oddba_access.py --rate 0.8
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "oddba_mods.json"
COOKIE = ROOT / "data" / "oddba_cookie.txt"
BASE = "https://sns.oddba.cn"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
LOGIN_HINT = re.compile(r"登录(?:后|才能|方可|下载|查看|可见)|需要登录|请先登录|登录才能下载")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def post(path: str, data: dict, cookie: str, retries: int = 3) -> dict:
    body = urllib.parse.urlencode(data).encode()
    headers = {
        "User-Agent": UA,
        "Referer": BASE + "/",
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    if cookie:
        headers["Cookie"] = cookie
    last = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(BASE + path, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(3 * attempt)
                continue
            break
        except Exception as e:  # noqa: BLE001
            last = str(e)
            time.sleep(2 * attempt)
    raise RuntimeError(f"{path} 请求失败：{last}")


def file_items(raw) -> dict:
    if isinstance(raw, list):
        return {"open": raw, "hide": []}
    if isinstance(raw, dict):
        return {"open": raw.get("open") or [], "hide": raw.get("hide") or []}
    return {"open": [], "hide": []}


def main() -> None:
    ap = argparse.ArgumentParser(description="刷新 ODDBA 帖子的评论/登录/解锁状态")
    ap.add_argument("--rate", type=float, default=0.8, help="每次请求间隔秒数")
    ap.add_argument("--files", default=str(DATA), help="要更新的 json 文件")
    args = ap.parse_args()

    path = Path(args.files)
    payload = json.loads(path.read_text(encoding="utf-8"))
    mods = payload.get("mods") or []
    cookie = COOKIE.read_text(encoding="utf-8").strip() if COOKIE.exists() else ""

    n_comment = n_login = n_access = n_netdisk = 0
    for i, m in enumerate(mods, 1):
        try:
            d = post("/api/pc/detail/article", {"post_id": int(m["post_id"])}, cookie).get("data") or {}
        except Exception as e:  # noqa: BLE001
            log(f"[{i}/{len(mods)}] {m['post_id']} 失败：{e}")
            time.sleep(args.rate)
            continue

        actions = d.get("power_actions") or []
        need_comment = any((a or {}).get("action") == "comment" for a in actions)
        need_login = any((a or {}).get("action") == "login" for a in actions)
        if not need_login:
            need_login = bool(LOGIN_HINT.search(d.get("content") or ""))
        access = bool(d.get("has_access", True))
        coins = float(d.get("power_price") or 0)
        pf = file_items(d.get("post_file"))
        open_n = len(pf["open"])
        nd = d.get("netdisk_files") or []

        m["need_comment"] = need_comment
        m["login_required"] = need_login
        m["has_access"] = access
        m["coins"] = coins
        m["open_files"] = open_n
        m["hide_files"] = pf["hide"]
        m["has_netdisk"] = bool(nd)
        m["paid"] = bool(access and coins > 0)

        n_comment += int(need_comment)
        n_login += int(need_login)
        n_access += int(access)
        n_netdisk += int(bool(nd))

        if i % 25 == 0:
            log(f"  已完成 {i}/{len(mods)}")
        time.sleep(args.rate)

    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
    log(f"完成：{len(mods)} 条；需要评论 {n_comment}，需要登录 {n_login}，已解锁 {n_access}，有网盘 {n_netdisk}")


if __name__ == "__main__":
    main()
