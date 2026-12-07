#!/usr/bin/env python3
"""补全 ODDBA 帖子详情：判断支持的 SPT 版本、生成简介、补附件/金币信息。

结果缓存到 cache/oddba_detail/<post_id>.json（可断点续跑），不直接改 mods.json。

用法:
  python scripts/enrich_oddba.py                 # 全量补全（约 1 小时）
  python scripts/enrich_oddba.py --limit 200     # 只补前 200 条（调试）
  python scripts/enrich_oddba.py --only-missing  # 只补还没缓存的
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / "cache" / "oddba_detail"
BASE = "https://sns.oddba.cn"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
RATE = 0.7

_last = 0.0


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def sleep_rate() -> None:
    global _last
    wait = _last + RATE - time.time()
    if wait > 0:
        time.sleep(wait)
    _last = time.time()


def post_json(path: str, data: dict, cookie: str, retries: int = 4) -> dict:
    body = urllib.parse.urlencode(data).encode()
    headers = {
        "User-Agent": UA,
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": BASE + "/",
        "Cookie": cookie,
        "Accept": "application/json, text/plain, */*",
    }
    last = None
    for i in range(1, retries + 1):
        sleep_rate()
        try:
            req = urllib.request.Request(BASE + path, data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(3 * i)
                continue
            break
        except Exception as e:  # noqa: BLE001
            last = str(e)
            time.sleep(2 * i)
    raise RuntimeError(f"{path} 失败：{last}")


VER_PAT = re.compile(r"(?<![\d.])([345])\.(\d+)(?:\.(\d+))?(?:\s*BE)?", re.I)
VER_X_PAT = re.compile(r"(?<![\d.])([345])\.[xX](?![a-z0-9])")


def detect_versions(text: str) -> list[str]:
    """从文本里提取 3.x/4.0/4.1/5.0 版本标记，归一成 4.1.6 / 4.1.x / 4.1 这类。"""
    out = set()
    for m in VER_X_PAT.finditer(text or ""):
        major = m.group(1)
        if major == "4":
            out.add("4.1.x")
        elif major == "5":
            out.add("5.0")
        elif major == "3":
            out.add("3.x")
    for m in VER_PAT.finditer(text or ""):
        major, minor, patch = m.group(1), m.group(2), m.group(3)
        if major == "4" and minor == "1":
            if patch:
                out.add(f"4.1.{patch}")
            else:
                out.add("4.1.x")
        elif major == "4" and minor == "0":
            out.add("4.0")
        elif major == "5":
            out.add("5.0")
        elif major == "3":
            out.add("3.x")
    return sorted(out)


def strip_html(text: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text or "", flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>|</div>|</h\d>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = htmllib.unescape(s)
    s = re.sub(r"\[s-\d+-\d+\]", " ", s)          # emoji 占位
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)   # markdown 图片
    s = re.sub(r"https?://\S+", " ", s)           # 链接
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


NOISE = re.compile(
    r"(作者\s*[:：]|原作者|模组作者|前置|依赖|安装|解压|下载|网盘|提取码|密码|"
    r"声明|授权|转载|搬运|病毒检测|virustotal|github|sp-mod\.com|SPT链接|"
    r"更新日志|更新内容|注意事项|兼容性|qq群|交流群|discord|赞助|打赏|"
    r"汉化说明|汉化预览|原帖|来源\s*[:：]|爱发电|afdian|patreon|bilibili|"
    r"版本适用|适用版本|模组名称|模组ID|哈希|独立物品ID|温馨提示|提醒)",
    re.I,
)


def _garbage(line: str) -> bool:
    """过滤十六进制、ID 串、符号堆这类不像简介的行。"""
    if re.search(r"\b[0-9a-f]{8,}\b", line, re.I):
        return True
    digits = sum(ch.isdigit() for ch in line)
    if line and digits / len(line) > 0.35:
        return True
    if re.search(r"[~～！!]{2,}|[─═]{4,}", line):
        return True
    return False


def build_summary(content: str, title: str) -> str:
    """从正文里取一段像 Forge 简介的文字：去广告/安装/授权段，取前 1-2 句。"""
    text = strip_html(content)
    lines = []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or len(line) < 8:
            continue
        if NOISE.search(line[:40]) or _garbage(line):
            continue
        if line == (title or "").strip():
            continue
        lines.append(line)
        if sum(len(x) for x in lines) > 260:
            break
    joined = " ".join(lines)
    joined = re.sub(r"\s+", " ", joined).strip()
    if not joined:
        return ""
    parts = re.split(r"(?<=[。！？；!?;])", joined)
    out = ""
    for p in parts:
        if not p.strip():
            continue
        if len(out) + len(p) > 130:
            break
        out += p
        if len(out) >= 40:
            break
    out = out or parts[0]
    return out[:130].strip()


def load(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only-missing", action="store_true")
    ap.add_argument("--cookie-file", default=str(DATA / "oddba_cookie.txt"))
    args = ap.parse_args()

    cookie = Path(args.cookie_file).read_text(encoding="utf-8").strip()
    payload = load(DATA / "oddba_mods.json", {}) or {}
    mods = payload.get("mods") or []
    if not mods:
        print("没有 data/oddba_mods.json，先跑 fetch_oddba.py"); sys.exit(1)
    CACHE.mkdir(parents=True, exist_ok=True)

    targets = mods[: args.limit] if args.limit else mods
    todo = []
    for m in targets:
        pid = m.get("post_id")
        if not pid:
            continue
        p = CACHE / f"{pid}.json"
        if args.only_missing and p.exists():
            continue
        todo.append(m)

    log(f"待补全 {len(todo)} / {len(mods)} 条")
    done = 0
    for m in todo:
        pid = int(m["post_id"])
        out = CACHE / f"{pid}.json"
        try:
            d = post_json("/api/pc/detail/article", {"post_id": pid}, cookie).get("data") or {}
        except Exception as e:  # noqa: BLE001
            log(f"  #{pid} 失败：{e}")
            continue
        content = d.get("content") or ""
        text = strip_html(content)
        title = d.get("title_text") or m.get("title") or ""
        versions = detect_versions(" ".join([title, " ".join(m.get("tags") or []), text[:4000]]))
        rec = {
            "post_id": pid,
            "title": title,
            "versions": versions,
            "summary": build_summary(content, title),
            "content_len": len(text),
            "files": d.get("post_file") or {},
            "netdisk": d.get("netdisk_files") or [],
            "coins": float(d.get("power_price") or 0),
            "has_access": bool(d.get("has_access", True)),
            "comment_power": d.get("comment_power"),
            "comment_can_view": d.get("comment_can_view"),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
        tmp = out.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        tmp.replace(out)
        done += 1
        if done % 50 == 0:
            log(f"  已完成 {done}/{len(todo)}")
    log(f"补全结束：{done} 条，缓存目录 {CACHE}")


if __name__ == "__main__":
    main()
