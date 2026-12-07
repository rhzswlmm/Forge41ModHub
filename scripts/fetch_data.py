#!/usr/bin/env python3
"""抓取 sp-mod.com（The Forge）公开 API 的 SPT 4.1.x mod 数据。

用法:
  python scripts/fetch_data.py            # 增量抓取（有缓存则跳过）
  python scripts/fetch_data.py --fresh    # 忽略缓存重新抓取
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

BASE = "https://sp-mod.com/api/v0"
UA = "SPT41ModHub/1.0 (local personal mod downloader)"
SPT_TARGETS = [f"4.1.{i}" for i in range(7)]
RATE = 2.0  # requests per second
WORKERS = 2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache")
DATA = os.path.join(ROOT, "data")

_last_request = 0.0
_blocked_until = 0.0
_rate_lock = threading.Lock()


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def _rate_limit() -> None:
    global _last_request
    with _rate_lock:
        now = time.time()
        start = max(now, _blocked_until, _last_request + 1.0 / RATE)
        wait = start - now
        _last_request = start
    if wait > 0:
        time.sleep(wait)


def get_json(path: str, retries: int = 4) -> dict:
    url = path if path.startswith("http") else f"{BASE}/{path.lstrip('/')}"
    for attempt in range(1, retries + 1):
        _rate_limit()
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": UA,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                retry_after = e.headers.get("Retry-After")
                secs = int(retry_after) if retry_after and retry_after.isdigit() else 15
                global _blocked_until
                with _rate_lock:
                    _blocked_until = max(_blocked_until, time.time() + secs)
                log(f"429 限流，全局暂停 {secs}s")
                time.sleep(secs)
                continue
            if e.code in (500, 502, 503, 504) and attempt < retries:
                log(f"HTTP {e.code}，重试 {attempt}/{retries}: {url}")
                time.sleep(2 * attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            if attempt < retries:
                log(f"请求失败（{type(e).__name__}），重试 {attempt}/{retries}: {url}")
                time.sleep(2 * attempt)
                continue
            raise
    raise RuntimeError(f"failed: {url}")


def read_json(path: str):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def version_tuple(text: str):
    if not text:
        return None
    m = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(text))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0))


def satisfies(constraint: str | None, target: tuple[int, int, int]):
    """返回 True/False；无法解析时返回 None。"""
    if not constraint or not str(constraint).strip():
        return None
    text = re.sub(r"[,，]", " ", str(constraint)).strip()
    text = re.sub(r"(>=|<=|>|<|=|~|\^)\s+", r"\1", text)
    text = re.sub(r"(?i)\bspt\s*", "", text)
    hyphen = re.match(r"^\s*v?(\d+(?:\.\d+){0,2})\s*-\s*v?(\d+(?:\.\d+){0,2})\s*$", text)
    if hyphen:
        a = [int(x) for x in hyphen.group(1).split(".")]
        b = [int(x) for x in hyphen.group(2).split(".")]
        low = tuple(a + [0] * (3 - len(a)))
        high = tuple(b + [0] * (3 - len(b)))
        return low <= target <= high
    tokens = [t for t in re.split(r"\s+", text) if t]
    if not tokens:
        return None
    result = True
    for token in tokens:
        m = re.match(r"^(>=|<=|>|<|=|~|\^)?\s*v?(\d+(?:\.\d+){0,2})", token)
        if not m:
            continue
        op = m.group(1) or ""
        raw = m.group(2)
        nums = [int(x) for x in raw.split(".")]
        low = tuple(nums + [0] * (3 - len(nums)))
        high = None
        if op in ("", "="):
            if len(nums) >= 3:
                ok = target == low
            else:
                high = (low[0] + 1, 0, 0) if len(nums) == 1 else (low[0], low[1] + 1, 0)
                ok = low <= target < high
        elif op == ">=":
            ok = target >= low
        elif op == ">":
            ok = target > low
        elif op == "<=":
            ok = target <= low
        elif op == "<":
            ok = target < low
        elif op == "~":
            if len(nums) == 1:
                high = (low[0] + 1, 0, 0)
            elif len(nums) == 2:
                high = (low[0], low[1] + 1, 0)
            else:
                high = (low[0], low[1] + 1, 0)
            ok = target >= low and target < high
        elif op == "^":
            if low[0] > 0:
                high = (low[0] + 1, 0, 0)
            elif low[1] > 0:
                high = (0, low[1] + 1, 0)
            else:
                high = (0, 0, low[2] + 1)
            ok = target >= low and target < high
        else:
            ok = True
        result = result and ok
    return result


def strip_html(html: str) -> str:
    if not html:
        return ""
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|li|h[1-6]|tr)>", "\n", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = (
        text.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
        .replace("&rsquo;", "'")
        .replace("&lsquo;", "'")
        .replace("&ldquo;", '"')
        .replace("&rdquo;", '"')
        .replace("&hellip;", "…")
        .replace("&mdash;", "—")
        .replace("&ndash;", "–")
    )
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def fetch_catalog(fresh: bool = False):
    ids: dict[int, dict] = {}
    os.makedirs(os.path.join(CACHE, "catalog"), exist_ok=True)
    for spt in SPT_TARGETS:
        page = 1
        last_page = 1
        while page <= last_page:
            path = os.path.join(CACHE, "catalog", f"{spt}_{page}.json")
            obj = None if fresh else read_json(path)
            if not obj:
                log(f"目录 {spt} 第 {page} 页")
                obj = get_json(
                    f"mods?per_page=50&filter%5Bspt_version%5D={spt}&page={page}&sort=-downloads"
                )
                write_json(path, obj)
            data = obj.get("data") or []
            meta = obj.get("meta") or {}
            last_page = int(meta.get("last_page") or 1)
            for m in data:
                mid = int(m["id"])
                if mid not in ids:
                    ids[mid] = {
                        "id": mid,
                        "name": m.get("name"),
                        "slug": m.get("slug"),
                        "teaser": m.get("teaser"),
                        "thumbnail": m.get("thumbnail") or "",
                        "downloads": m.get("downloads") or 0,
                        "fika": m.get("fika_compatibility"),
                        "category": (m.get("category") or {}).get("title"),
                        "downloads": m.get("downloads") or 0,
                        "owner": (m.get("owner") or {}).get("name"),
                    }
            log(f"目录 {spt} 第 {page}/{last_page} 页，累计 {len(ids)} 个 mod")
            page += 1
    write_json(os.path.join(CACHE, "ids.json"), sorted(ids.keys()))
    write_json(os.path.join(CACHE, "catalog_min.json"), ids)
    return ids


def fetch_one_mod(mid: int, fresh: bool) -> tuple[int, str | None]:
    path = os.path.join(CACHE, "mods", f"{mid}.json")
    obj = None if fresh else read_json(path)
    if obj and obj.get("mod") and obj.get("versions") is not None:
        return mid, None
    try:
        mod = get_json(f"mod/{mid}")
        versions = get_json(f"mod/{mid}/versions?per_page=50&page=1&include=dependencies")
        all_versions = list(versions.get("data") or [])
        last_page = int((versions.get("meta") or {}).get("last_page") or 1)
        for page in range(2, last_page + 1):
            more = get_json(
                f"mod/{mid}/versions?per_page=50&page={page}&include=dependencies"
            )
            all_versions.extend(more.get("data") or [])
        obj = {
            "mod": mod.get("data"),
            "versions": all_versions,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
        write_json(path, obj)
        return mid, None
    except Exception as e:
        return mid, f"{type(e).__name__}: {e}"


def fetch_details(ids: list[int], fresh: bool = False):
    os.makedirs(os.path.join(CACHE, "mods"), exist_ok=True)
    total = len(ids)
    done = 0
    errors = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(fetch_one_mod, mid, fresh) for mid in ids]
        for fut in as_completed(futures):
            done += 1
            mid, err = fut.result()
            if err:
                errors += 1
                log(f"抓取 {mid} 失败: {err}")
            if done % 25 == 0 or done == total:
                log(f"详情 {done}/{total}（失败 {errors}）")


def build_dataset(fresh: bool = False):
    catalog = read_json(os.path.join(CACHE, "catalog_min.json")) or {}
    catalog = {int(k): v for k, v in catalog.items()}
    mods_out = []
    descriptions = {}
    missing = []
    for mid in sorted(catalog.keys()):
        obj = read_json(os.path.join(CACHE, "mods", f"{mid}.json"))
        if not obj or not obj.get("mod"):
            missing.append(mid)
            continue
        mod = obj["mod"]
        versions = obj.get("versions") or []
        ves41 = []
        compat = {}
        deps_by_version = {}
        for v in versions:
            constraint = v.get("spt_version_constraint")
            ver = v.get("version") or ""
            deps = []
            for d in v.get("dependencies") or []:
                if isinstance(d, dict):
                    deps.append({"id": d.get("id"), "name": d.get("name"), "slug": d.get("slug"), "guid": d.get("guid")})
            dep_ids = [d["id"] for d in deps if d.get("id")]
            deps_by_version[ver] = {"deps": deps, "dep_ids": dep_ids, "constraint": constraint}
            if any(satisfies(constraint, version_tuple(t)) for t in SPT_TARGETS):
                ves41.append({
                    "id": v.get("id"),
                    "version": ver,
                    "constraint": constraint,
                    "link": v.get("link") or "",
                    "size": v.get("content_length"),
                    "downloads": v.get("downloads") or 0,
                    "published_at": v.get("published_at"),
                    "fika": v.get("fika_compatibility"),
                })
        if not ves41:
            continue
        best = {}
        for target in SPT_TARGETS:
            t = version_tuple(target)
            candidates = []
            for v in ves41:
                if satisfies(v["constraint"], t) is True:
                    candidates.append(v)
            if not candidates:
                continue
            candidates.sort(
                key=lambda v: (
                    version_tuple(v["version"]) or (0, 0, 0),
                    v.get("published_at") or "",
                    v.get("id") or 0,
                ),
                reverse=True,
            )
            best[target] = candidates[0]["version"]
        if not best:
            # 兜底：至少有一个 4.1 版本
            v = sorted(ves41, key=lambda x: version_tuple(x["version"]) or (0, 0, 0))[-1]
            for target in SPT_TARGETS:
                best[target] = v["version"]
        desc = strip_html(mod.get("description") or "")
        desc = re.sub(r"\n{3,}", "\n\n", desc).strip()
        if len(desc) > 12000:
            desc = desc[:12000] + "\n…"
        descriptions[str(mid)] = desc
        mods_out.append({
            "id": mid,
            "name": mod.get("name") or catalog[mid].get("name"),
            "slug": mod.get("slug") or catalog[mid].get("slug"),
            "teaser": mod.get("teaser") or catalog[mid].get("teaser") or "",
            "category": (mod.get("category") or {}).get("title") or catalog[mid].get("category") or "Other",
            "category_slug": (mod.get("category") or {}).get("slug") or "",
            "author": (mod.get("owner") or {}).get("name") or catalog[mid].get("owner") or "",
            "downloads": mod.get("downloads") or catalog[mid].get("downloads") or 0,
            "fika": mod.get("fika_compatibility"),
            "thumbnail": mod.get("thumbnail") or catalog[mid].get("thumbnail") or "",
            "detail_url": mod.get("detail_url") or f"https://sp-mod.com/mod/{mid}/{catalog[mid].get('slug','')}",
            "versions": ves41,
            "best": best,
            "deps": {k: v for k, v in deps_by_version.items() if k in {x['version'] for x in ves41}},
            "description_len": len(desc),
        })
    write_json(os.path.join(DATA, "mods_raw.json"), {"snapshot": datetime.now(timezone.utc).isoformat(), "mods": mods_out})
    write_json(os.path.join(DATA, "descriptions.json"), descriptions)
    log(f"数据集: {len(mods_out)} 个 4.1.x mod，缺少详情 {len(missing)} 个")
    if missing:
        log(f"缺少详情: {missing[:20]}{'…' if len(missing) > 20 else ''}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true")
    args = ap.parse_args()
    os.makedirs(DATA, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    ids = fetch_catalog(args.fresh)
    log(f"目录并集: {len(ids)} 个 mod")
    fetch_details(sorted(ids.keys()), args.fresh)
    build_dataset(args.fresh)


if __name__ == "__main__":
    main()
