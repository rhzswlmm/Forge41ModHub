#!/usr/bin/env python3
"""Forge 4.1 Mod Hub 本地服务。

启动后打开 http://127.0.0.1:8770
只监听本机，不对外网开放。
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
from collections import deque
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

import updater
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"


def _resolve_data_dir(root: Path) -> Path:
    """开发目录用 root/data；发布包用与服务器同级的“网站快照数据/网站数据”。"""
    for p in (
        root / "data",
        root.parent / "网站快照数据" / "网站数据",
        root.parent / "网站快照数据",
        root / "网站快照数据" / "网站数据",
        root / "网站快照数据",
    ):
        if p.is_dir():
            return p
    return root / "data"


DATA = _resolve_data_dir(ROOT)
CACHE = ROOT / "cache"
THUMBS = CACHE / "thumbs"
CONFIG_PATH = DATA / "config.json"
QUEUE_STATE_PATH = CACHE / "queue.json"
LIST_EXT = ".sptmodlist"
MOD_LIST_PATH = DATA / ("mod_list" + LIST_EXT)
LEGACY_LIST_PATH = DATA / "mod_list.json"
DEFAULT_FOLDER = ROOT / "downloads"
LIST_NAME = "我的 mod 清单"
PORT = 8899

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Forge41ModHub/1.0"
SEG_MIN_SIZE = 1024 * 1024      # 小于 1MB 不拆段
SEG_MAX_THREADS = 8             # 普通模式单文件连接数
SEG_BOOST_THREADS = 32          # 极速模式单文件连接数（实测 32 连接可达 20+MB/s）
SEG_CHUNK = 512 * 1024
BASE_CONNS = 64                 # 全局同时连接上限
MIN_CONNS = 2
REQ_BURST = 4                   # 每秒最多新建 4 条请求，避免触发 429
REQ_WINDOW = 1.0
RATE_COOLDOWN = 10.0            # 命中 429 后的全局冷却秒数
DEFAULT_SPEED_CAP = 100 * 1024 * 1024  # 实测 16 连接可持续 ~110MB/s，留余量取 100MB/s
MIN_SPEED_CAP = 2 * 1024 * 1024

# 各托管商的下载策略：连接数上限按“最终 URL 的域名”匹配（不是 sp-mod.com）。
# pixeldrain 官方按 IP 限制并发连接与流量，超限要人工验证，所以压到 2 条；
# Cloudflare Workers 在本机网络常不可达，探测失败时直接给明确原因，不要无谓重试。
HOST_POLICIES = (
    ("pixeldrain.com", {"conns": 2}),
    ("githubusercontent.com", {"conns": 16}),
    ("github.com", {"conns": 16}),
    ("welcometotarkov.com", {"conns": 32}),
    ("dropbox.com", {"conns": 8}),
    ("dropboxusercontent.com", {"conns": 8}),
    ("workers.dev", {"conns": 2, "blocked": True}),
)
HOST_POLICY_DEFAULT = {"conns": None}
PROBE_TIMEOUT = 15


class _PauseRequested(Exception):
    """用户暂停下载。"""


class _Cancelled(Exception):
    """用户取消下载。"""


class _RangeUnsupported(Exception):
    """服务器未按 Range 返回分段内容。"""


class _LinkDead(Exception):
    """下载链接已失效（404/410）或被源站拒绝（403）。"""


class _LinkUnreachable(Exception):
    """托管站点连不上（DNS/连接超时/被墙）。"""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 不自动跟随，交给 HTTPError 处理


def trace_redirects(url: str, headers: dict, timeout: int = 8) -> tuple[str, list[tuple[str, object]]]:
    """只跟随重定向、不读正文：返回 (最终 URL, [(URL, 状态码/异常名)…])，用来定位是哪个托管站出问题。"""
    chain: list[tuple[str, object]] = []
    current = url
    opener = urllib.request.build_opener(_NoRedirect)
    for _ in range(8):
        policy = host_policy(current)
        if policy.get("blocked"):
            chain.append((current, "blocked"))
            return current, chain
        try:
            req = urllib.request.Request(current, headers=headers, method="GET")
            with opener.open(req, timeout=timeout) as resp:
                chain.append((current, resp.status))
                return current, chain
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.headers else None
            chain.append((current, e.code))
            if e.code in (301, 302, 303, 307, 308) and loc:
                current = urllib.parse.urljoin(current, loc)
                continue
            return current, chain
        except Exception as e:  # noqa: BLE001
            chain.append((current, type(e).__name__))
            return current, chain
    return current, chain


def host_policy(url: str) -> dict:
    """按最终 URL 的域名取下载策略；没匹配到就用默认（沿用全局连接数）。"""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    policy = dict(HOST_POLICY_DEFAULT, host=host, matched="")
    for suffix, item in HOST_POLICIES:
        if host == suffix or host.endswith("." + suffix):
            policy.update(item)
            policy["matched"] = suffix
            break
    return policy


def describe_failure(url: str, headers: dict, err: Exception) -> str:
    """把连接类失败翻成人话，并带上出问题的托管站。"""
    final, chain = trace_redirects(url, headers)
    policy = host_policy(final)
    host = policy["host"] or final
    hops = " → ".join((urllib.parse.urlparse(u).hostname or u) for u, _ in chain[-4:])
    if policy["matched"] == "workers.dev":
        return f"该 mod 托管在 Cloudflare Workers（{host}），本机网络连不上；建议换版本或走代理。跳转链：{hops}"
    return f"连不上托管站点 {host}：{err}；跳转链：{hops}"
DATA_LOCK = threading.RLock()
LIST_LOCK = threading.RLock()
MODS: list[dict] = []
BY_ID: dict[int, dict] = {}
DESCRIPTIONS: dict[str, str] = {}
SNAPSHOT = ""
DATA_MTIME = 0.0
PAGE_LOCK = threading.RLock()
PAGE_CACHE: dict[int, tuple[float, bytes]] = {}
ODDBA_LOCK = threading.RLock()
ODDBA_MTIME = 0.0
ODDBA_PAYLOAD: dict = {}
ODDBA_UNLOCK_PATH = CACHE / "oddba_unlocked.json"
ODDBA_UNLOCK_LOCK = threading.RLock()
ODDBA_UNLOCKED: set[int] | None = None
ODDBA_LOGIN_LOCK = threading.RLock()
ODDBA_LOGIN: dict = {"ts": 0.0, "value": None}
APP_CHECK_LOCK = threading.RLock()
APP_CHECK_CACHE: dict = {"ts": 0.0, "version": "", "data": None}
APP_CHECK_TTL = 300

SEG_LAYOUT_MIN = 4 * 1024 * 1024
SEG_LAYOUT_MAX = 256 * 1024 * 1024
LEGACY_SEG_COUNT = 256


def _layout_path(part: Path) -> Path:
    return part.with_name(part.name + ".layout.json")


def _write_layout(path: Path, meta: dict) -> None:
    try:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(meta), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def _load_layout(part: Path, total: int, conns: int) -> tuple[int, int, bool]:
    """确定分片布局，返回 (seg_size, count, legacy)。

    旧版本固定 256 片，已下载一半的文件不能换布局，否则分片编号对不上会写坏文件；
    有残留 .seg 且没有 .layout.json 时沿用旧公式，并把布局落盘，后续重启用同一套。
    新下载按“每个连接 4 片”取分片大小，连接可以长时间保持，避免每片重连。
    """
    path = _layout_path(part)
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
        seg_size = int(meta["seg_size"])
        count = int(meta["count"])
        if seg_size > 0 and count > 0 and seg_size * (count - 1) < total <= seg_size * count:
            return seg_size, count, bool(meta.get("legacy"))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if any(part.parent.glob(part.name + ".seg*")):
        seg_size = max(2 * 1024 * 1024, (total + LEGACY_SEG_COUNT - 1) // LEGACY_SEG_COUNT)
        count = max(1, (total + seg_size - 1) // seg_size)
        _write_layout(path, {"seg_size": seg_size, "count": count, "legacy": True, "total": total})
        return seg_size, count, True
    per = max(1, conns) * 4
    seg_size = (total + per - 1) // per
    seg_size = max(SEG_LAYOUT_MIN, min(SEG_LAYOUT_MAX, seg_size))
    count = max(1, (total + seg_size - 1) // seg_size)
    _write_layout(path, {"seg_size": seg_size, "count": count, "legacy": False, "total": total})
    return seg_size, count, False



def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def read_json(path: Path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path: Path, obj, indent: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)


def load_config() -> dict:
    cfg = read_json(CONFIG_PATH, {}) or {}
    folder = str(cfg.get("download_folder") or DEFAULT_FOLDER)
    cfg["download_folder"] = folder
    cfg.setdefault("auto_list", True)
    cfg.setdefault("boost_download", False)
    cfg.setdefault("concurrency", 3)
    cfg.setdefault("max_total_speed", DEFAULT_SPEED_CAP)
    return cfg


CONFIG = load_config()


def dataset_mtime() -> float:
    path = DATA / "mods.json"
    if not path.exists():
        path = DATA / "mods_raw.json"
    desc_path = DATA / "descriptions.json"
    times = []
    for p in (path, desc_path):
        try:
            times.append(p.stat().st_mtime)
        except OSError:
            pass
    return max(times) if times else 0.0


def maybe_reload() -> None:
    global DATA_MTIME
    mt = dataset_mtime()
    if mt > DATA_MTIME:
        load_dataset()


def load_dataset() -> None:
    global MODS, BY_ID, DESCRIPTIONS, SNAPSHOT, DATA_MTIME
    path = DATA / "mods.json"
    if not path.exists():
        path = DATA / "mods_raw.json"
    payload = read_json(path, {}) or {}
    mods = payload.get("mods") or []
    for m in mods:
        m.setdefault("name_cn", m.get("name") or "")
        m.setdefault("summary_cn", m.get("teaser") or "作者未提供说明。")
        m.setdefault("conflicts", [])
        m.setdefault("notes", [])
        m.setdefault("deps", {})
        m.setdefault("best", {})
        m.setdefault("versions", [])
    with DATA_LOCK:
        MODS = mods
        BY_ID = {int(m["id"]): m for m in mods if m.get("id") is not None}
        SNAPSHOT = payload.get("snapshot") or ""
        desc_path = DATA / "descriptions.json"
        DESCRIPTIONS = read_json(desc_path, {}) or {}
        DATA_MTIME = dataset_mtime()
    log(f"已加载 {len(MODS)} 个 mod（{path.name}）")


def oddba_payload() -> dict:
    """按 mtime 缓存 ODDBA 站内抓取结果（data/oddba_mods.json）。"""
    global ODDBA_MTIME, ODDBA_PAYLOAD
    path = DATA / "oddba_mods.json"
    try:
        mt = path.stat().st_mtime
    except OSError:
        return {"snapshot": "", "count": 0, "mods": [], "boards": []}
    unlocked = oddba_unlocked_set()
    with ODDBA_LOCK:
        if mt > ODDBA_MTIME:
            payload = read_json(path, {}) or {}
            for m in payload.get("mods") or []:
                if m.get("post_id") in unlocked:
                    m["paid"] = True
                    m["has_access"] = True
            ODDBA_PAYLOAD = payload
            ODDBA_MTIME = mt
            log(f"已加载 {len(payload.get('mods') or [])} 条 ODDBA 站内 mod")
        return ODDBA_PAYLOAD


def app_version_check(force: bool = False) -> dict:
    """查询 GitHub Release 最新版本；按 version.json 的版本号缓存 5 分钟，force 时强制刷新。"""
    cur = str(updater.load_cfg(ROOT).get("version") or "")
    now = time.time()
    with APP_CHECK_LOCK:
        c = APP_CHECK_CACHE
        if (not force and c["data"] is not None and c["version"] == cur
                and now - c["ts"] < APP_CHECK_TTL):
            return c["data"]
    data = updater.check_latest(ROOT)
    with APP_CHECK_LOCK:
        APP_CHECK_CACHE.update({"ts": now, "version": cur, "data": data})
    return data


def safe_name(text: str) -> str:
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(text or "")).strip()
    text = text.rstrip(". ")
    return text[:120] or "mod"


def fmt_size(b: int) -> str:
    if b >= 1073741824:
        return f"{b/1073741824:.2f} GB"
    if b >= 1048576:
        return f"{b/1048576:.1f} MB"
    return f"{max(1, b//1024)} KB"


# ---------- ODDBA 站内接口（下载 / 解锁 / 评论） ----------
ODDBA_BASE = "https://sns.oddba.cn"
ODDBA_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
ODDBA_COOKIE_LOCK = threading.RLock()
ODDBA_COOKIE: dict = {"mtime": 0.0, "value": ""}


def oddba_cookie() -> str:
    path = DATA / "oddba_cookie.txt"
    try:
        mt = path.stat().st_mtime
    except OSError:
        return ""
    with ODDBA_COOKIE_LOCK:
        if mt > ODDBA_COOKIE["mtime"]:
            try:
                ODDBA_COOKIE["value"] = path.read_text(encoding="utf-8").strip()
            except OSError:
                ODDBA_COOKIE["value"] = ""
            ODDBA_COOKIE["mtime"] = mt
        return ODDBA_COOKIE["value"]


def oddba_unlocked_set() -> set[int]:
    """已解锁（金币已支付 / 有访问权限）的帖子 id，持久化到 cache。"""
    global ODDBA_UNLOCKED
    with ODDBA_UNLOCK_LOCK:
        if ODDBA_UNLOCKED is None:
            raw = read_json(ODDBA_UNLOCK_PATH, []) or []
            ids = set()
            for x in raw:
                try:
                    ids.add(int(x))
                except (TypeError, ValueError):
                    pass
            ODDBA_UNLOCKED = ids
        return ODDBA_UNLOCKED


def oddba_mark_unlocked(pid: int) -> None:
    s = oddba_unlocked_set()
    with ODDBA_UNLOCK_LOCK:
        if pid in s:
            return
        s.add(pid)
        try:
            ODDBA_UNLOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
            tmp = ODDBA_UNLOCK_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(s)), encoding="utf-8")
            tmp.replace(ODDBA_UNLOCK_PATH)
        except OSError:
            pass
    with ODDBA_LOCK:
        for m in ODDBA_PAYLOAD.get("mods") or []:
            if m.get("post_id") == pid:
                m["paid"] = True
                break


def oddba_logged_in() -> bool:
    """当前 ODDBA Cookie 是否仍在线（缓存 10 分钟）。"""
    cookie = oddba_cookie()
    if not cookie:
        return False
    now = time.time()
    with ODDBA_LOGIN_LOCK:
        if ODDBA_LOGIN["value"] is not None and now - ODDBA_LOGIN["ts"] < 600:
            return bool(ODDBA_LOGIN["value"])
    value = True
    for pid in (202950, 196595):
        try:
            info = oddba_api("/api/pay/get-pay-info", {"post_id": pid})
            data = (info or {}).get("data") or {}
            if data:
                value = bool(data.get("is_login"))
                break
        except Exception:  # noqa: BLE001
            continue
    with ODDBA_LOGIN_LOCK:
        ODDBA_LOGIN["ts"] = now
        ODDBA_LOGIN["value"] = value
    return value


def oddba_request(path: str, data: dict | None = None, timeout: int = 40):
    cookie = oddba_cookie()
    if not cookie:
        raise RuntimeError("没有 ODDBA Cookie，请先运行 python scripts\\oddba_login.py")
    headers = {
        "User-Agent": ODDBA_UA,
        "Referer": ODDBA_BASE + "/",
        "Cookie": cookie,
        "Accept": "application/json, text/plain, */*",
    }
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urllib.parse.urlencode(data).encode()
        req = urllib.request.Request(ODDBA_BASE + path, data=body, headers=headers)
    else:
        req = urllib.request.Request(ODDBA_BASE + path, headers=headers)
    return urllib.request.urlopen(req, timeout=timeout)


def oddba_api(path: str, data: dict) -> dict:
    with oddba_request(path, data) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def html_to_text(text: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text or "", flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>|</div>|</h\d>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


ODDBA_ATTR_EVT = re.compile(r"\son[a-z]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
ODDBA_BAD_TAG = re.compile(r"<(script|style|iframe|object|embed|form|input|button)[^>]*>.*?</\1>", re.S | re.I)


def oddba_rich_html(text: str) -> str:
    """把原帖正文清洗成可安全内嵌的 HTML：保留图片/段落，去掉脚本和内联事件。"""
    s = text or ""
    s = ODDBA_BAD_TAG.sub(" ", s)
    s = ODDBA_ATTR_EVT.sub("", s)
    s = re.sub(r"(href|src)\s*=\s*([\"'])javascript:[^\"']*\2", r"\1=\"#\"", s, flags=re.I)
    # 相对地址补全
    s = re.sub(r'(src|href)=(["\'])(/(?!/)[^"\']*)\2', lambda m: f'{m.group(1)}={m.group(2)}{ODDBA_BASE}{m.group(3)}{m.group(2)}', s, flags=re.I)
    return s.strip()


PAN_HOST = re.compile(
    r"https?://(?:pan\.quark\.cn|pan\.baidu\.com|(?:www\.)?(?:lan[a-z]*zou[a-z]*|lanzou[a-z]?|lanzt[a-z]*)\.com|"
    r"ww[a-z]\.lanzou[a-z]?\.com|(?:www\.)?123pan\.com|(?:www\.)?aliyundrive\.com|(?:www\.)?alipan\.com|"
    r"cloud\.189\.cn|pan\.xunlei\.com)/[^\s\"'<>)）\]】]+",
    re.I,
)
PAN_CODE = re.compile(r"(?:提取码|访问码|密码|密码[:：]?)\s*[:：]?\s*([A-Za-z0-9]{4})", re.I)


def extract_pan_links(html: str) -> list[dict]:
    """从正文 HTML 里兜底提取网盘链接（站点未返回 netdisk_files 时用）。"""
    text = html or ""
    links = []
    seen = set()
    for m in PAN_HOST.finditer(text):
        url = m.group(0).rstrip(".,;，。；")
        if url in seen:
            continue
        seen.add(url)
        tail = text[m.end():m.end() + 80]
        code = PAN_CODE.search(tail)
        links.append({
            "name": "网盘链接",
            "platform": "",
            "platform_name": "网盘",
            "url": url,
            "password": code.group(1) if code else "",
            "locked": False,
        })
    return links


def conflicts_in_set(ids: set[int]) -> list[list[int]]:
    out = set()
    with DATA_LOCK:
        for mid in ids:
            m = BY_ID.get(mid)
            if not m:
                continue
            for c in m.get("conflicts") or []:
                cid = c.get("id") if isinstance(c, dict) else c
                if not cid or cid not in ids:
                    continue
                out.add(tuple(sorted((int(mid), int(cid)))))
    return [list(x) for x in sorted(out)]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def patch_rank(version: str) -> int:
    m = re.match(r"^4\.1\.(\d+)", str(version or ""))
    return int(m.group(1)) if m else -1


def resolve_for_target(mod: dict, target: str) -> tuple[str | None, bool, str]:
    best = mod.get("best") or {}
    if best.get(target):
        return str(best[target]), True, target
    keys = [k for k in best.keys() if patch_rank(k) >= 0]
    if not keys:
        return None, False, ""
    fallback = max(keys, key=patch_rank)
    value = best.get(fallback)
    return (str(value), False, fallback) if value else (None, False, "")


def build_list_entry(mod: dict, version: str, spt: str, source: str, file_name: str = "") -> dict:
    version = str(version or "")
    v = next((x for x in (mod.get("versions") or []) if str(x.get("version")) == version), None)
    dep = (mod.get("deps") or {}).get(version) or {}
    dep_ids: list[int] = []
    dep_names: list[str] = []
    for d in dep.get("deps") or []:
        try:
            did = int(d.get("id"))
        except (TypeError, ValueError, AttributeError):
            continue
        if did in dep_ids:
            continue
        dep_ids.append(did)
        dep_names.append(str(d.get("name") or (BY_ID.get(did) or {}).get("name") or f"#{did}"))
    conflict_ids: list[int] = []
    conflict_names: list[str] = []
    for c in mod.get("conflicts") or []:
        if isinstance(c, dict):
            try:
                cid = int(c.get("id"))
            except (TypeError, ValueError):
                continue
            name = str(c.get("name") or "")
        else:
            try:
                cid = int(c)
            except (TypeError, ValueError):
                continue
            name = ""
        if not cid or cid in conflict_ids:
            continue
        conflict_ids.append(cid)
        conflict_names.append(name or str((BY_ID.get(cid) or {}).get("name") or f"#{cid}"))
    return {
        "id": int(mod["id"]),
        "name": mod.get("name") or "",
        "name_cn": mod.get("name_cn") or mod.get("name") or "",
        "version": version,
        "spt": str(spt or ""),
        "category": mod.get("category") or "",
        "size": int(v.get("size") or 0) if v else 0,
        "dep_ids": dep_ids,
        "deps": dep_names,
        "conflict_ids": conflict_ids,
        "conflicts": conflict_names,
        "source": source,
        "added_at": now_iso(),
        "file": file_name or "",
    }


def normalize_list_item(it: dict, default_source: str = "manual") -> dict | None:
    if not isinstance(it, dict):
        return None
    try:
        mid = int(it.get("id"))
    except (TypeError, ValueError):
        return None
    dep_ids = []
    for x in it.get("dep_ids") or []:
        try:
            dep_ids.append(int(x))
        except (TypeError, ValueError):
            pass
    conflict_ids = []
    for x in it.get("conflict_ids") or []:
        try:
            conflict_ids.append(int(x))
        except (TypeError, ValueError):
            pass
    try:
        size = int(it.get("size") or 0)
    except (TypeError, ValueError):
        size = 0
    return {
        "id": mid,
        "name": str(it.get("name") or ""),
        "name_cn": str(it.get("name_cn") or ""),
        "version": str(it.get("version") or ""),
        "spt": str(it.get("spt") or ""),
        "category": str(it.get("category") or ""),
        "size": size,
        "dep_ids": dep_ids,
        "deps": [str(x) for x in (it.get("deps") or []) if str(x).strip()],
        "conflict_ids": conflict_ids,
        "conflicts": [str(x) for x in (it.get("conflicts") or []) if str(x).strip()],
        "source": str(it.get("source") or default_source),
        "added_at": str(it.get("added_at") or ""),
        "file": str(it.get("file") or ""),
    }


def extract_list_items(raw) -> list:
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        items = raw.get("items")
        if isinstance(items, list):
            return items
    raise ValueError("不是有效的清单文件")


def read_mod_list() -> dict:
    exists = MOD_LIST_PATH.exists()
    raw = read_json(MOD_LIST_PATH, None)
    if isinstance(raw, list):
        meta = {"items": raw}
    elif isinstance(raw, dict):
        meta = raw
    else:
        meta = {"items": []}
    items: list[dict] = []
    for it in meta.get("items") or []:
        entry = normalize_list_item(it)
        if entry:
            items.append(entry)
    return {
        "exists": exists,
        "path": str(MOD_LIST_PATH),
        "ext": LIST_EXT,
        "name": str(meta.get("name") or LIST_NAME),
        "created_at": str(meta.get("created_at") or ""),
        "updated_at": str(meta.get("updated_at") or ""),
        "items": items,
    }


def list_payload() -> dict:
    data = read_mod_list()
    data["auto"] = bool(CONFIG.get("auto_list", True))
    return data


def save_mod_list(items: list[dict], name: str | None = None, created_at: str | None = None) -> dict:
    current = read_mod_list()
    data = {
        "name": name or current.get("name") or LIST_NAME,
        "created_at": created_at or current.get("created_at") or now_iso(),
        "updated_at": now_iso(),
        "items": items,
    }
    write_json(MOD_LIST_PATH, data, indent=2)
    return list_payload()


def add_list_entries(entries: list[dict]) -> dict:
    if not entries:
        return list_payload()
    with LIST_LOCK:
        current = read_mod_list()
        merged = list(current["items"])
        pos = {int(x["id"]): i for i, x in enumerate(merged)}
        for entry in entries:
            mid = int(entry["id"])
            if mid in pos:
                merged[pos[mid]] = entry
            else:
                pos[mid] = len(merged)
                merged.append(entry)
        return save_mod_list(merged, created_at=current.get("created_at"))


def auto_add_download(mod: dict, version: str, file_name: str, spt: str = "") -> None:
    if not CONFIG.get("auto_list", True):
        return
    if not spt:
        pairs = [(k, v) for k, v in (mod.get("best") or {}).items() if str(v) == str(version)]
        spt = max(pairs, key=lambda kv: patch_rank(kv[0]))[0] if pairs else ""
    entry = build_list_entry(mod, version, spt, "download", file_name)
    add_list_entries([entry])
    log(f"已自动加入清单：{mod.get('name')} {version}")


def migrate_list_file() -> None:
    if LEGACY_LIST_PATH.exists() and not MOD_LIST_PATH.exists():
        try:
            os.replace(LEGACY_LIST_PATH, MOD_LIST_PATH)
            log(f"清单文件已迁移：{LEGACY_LIST_PATH.name} -> {MOD_LIST_PATH.name}")
        except OSError as e:
            log(f"清单文件迁移失败：{e}")


def import_list_payload(body: dict) -> dict:
    raw_path = str(body.get("path") or "").strip()
    content = body.get("content")
    source_name = ""
    if raw_path:
        p = Path(raw_path).expanduser()
        if not p.is_absolute() or not p.is_file():
            raise ValueError("清单文件不存在")
        if p.suffix.lower() != LIST_EXT:
            raise ValueError(f"只支持 {LIST_EXT} 清单文件")
        if p.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("清单文件过大")
        data = p.read_bytes()
        text = ""
        for enc in ("utf-8-sig", "utf-16", "gb18030"):
            try:
                text = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if not text:
            text = data.decode("utf-8", errors="replace")
        source_name = p.name
    elif content:
        text = str(content)
        if len(text) > 4 * 1024 * 1024:
            raise ValueError("清单内容过大")
        source_name = str(body.get("filename") or "")
    else:
        raise ValueError("没有提供清单文件")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 解析失败：{e}")
    raw_items = extract_list_items(raw)
    entries = []
    with DATA_LOCK:
        by_id = dict(BY_ID)
    for it in raw_items:
        entry = normalize_list_item(it, "import")
        if not entry:
            continue
        m = by_id.get(entry["id"])
        if m:
            if not entry["name"]:
                entry["name"] = m.get("name") or ""
            if not entry["name_cn"]:
                entry["name_cn"] = m.get("name_cn") or entry["name"]
            if not entry["category"]:
                entry["category"] = m.get("category") or ""
            if not entry["size"]:
                v = next((x for x in (m.get("versions") or []) if str(x.get("version")) == entry["version"]), None)
                if v:
                    entry["size"] = int(v.get("size") or 0)
        entries.append(entry)
    with LIST_LOCK:
        current = read_mod_list()
        merged = list(current["items"])
        pos = {int(x["id"]): i for i, x in enumerate(merged)}
        added = updated = 0
        for entry in entries:
            mid = int(entry["id"])
            if mid in pos:
                merged[pos[mid]] = entry
                updated += 1
            else:
                pos[mid] = len(merged)
                merged.append(entry)
                added += 1
        payload = save_mod_list(merged, created_at=current.get("created_at"))
    return {"ok": True, "added": added, "updated": updated, "source": source_name, "list": payload}


SCAN_SKIP = {
    "windows", "program files", "program files (x86)", "programdata", "appdata",
    "$recycle.bin", "system volume information", "node_modules", ".git", ".venv",
    "venv", "__pycache__", "site-packages", "temp", "tmp",
}


def scan_mod_lists(seconds: float = 8.0, max_results: int = 100) -> dict:
    start = time.time()
    roots = [ROOT]
    home = Path.home()
    for name in ("Downloads", "Desktop", "Documents"):
        p = home / name
        if p.exists():
            roots.append(p)
    if ROOT.parent != ROOT:
        roots.append(ROOT.parent)
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        p = Path(f"{letter}:\\")
        try:
            if p.exists():
                roots.append(p)
        except OSError:
            pass
    seen: set[str] = set()
    found: list[dict] = []
    truncated = False
    current = str(MOD_LIST_PATH.resolve()).lower()
    unique_roots: list[Path] = []
    root_keys: set[str] = set()
    for root in roots:
        try:
            key = str(root.resolve()).lower()
        except OSError:
            key = str(root).lower()
        if key in root_keys:
            continue
        root_keys.add(key)
        unique_roots.append(root)
    for root in unique_roots:
        if time.time() - start >= seconds or len(found) >= max_results:
            truncated = True
            break
        is_drive = root.parent == root
        max_depth = 6 if is_drive else 12
        for dirpath, dirnames, filenames in os.walk(root, onerror=lambda _e: None):
            if time.time() - start >= seconds or len(found) >= max_results:
                truncated = True
                break
            dirnames[:] = [d for d in dirnames if d.lower() not in SCAN_SKIP]
            try:
                depth = len(Path(dirpath).relative_to(root).parts)
            except ValueError:
                depth = 0
            if depth >= max_depth:
                dirnames[:] = []
            for filename in filenames:
                if not filename.lower().endswith(LIST_EXT):
                    continue
                path = Path(dirpath) / filename
                try:
                    resolved = str(path.resolve())
                except OSError:
                    resolved = str(path)
                key = resolved.lower()
                if key == current or key in seen:
                    continue
                seen.add(key)
                try:
                    st = path.stat()
                except OSError:
                    continue
                if st.st_size > 4 * 1024 * 1024:
                    continue
                item_count = 0
                list_name = ""
                try:
                    raw = read_json(path, None)
                    item_count = len(extract_list_items(raw))
                    if isinstance(raw, dict):
                        list_name = str(raw.get("name") or "")
                except (ValueError, OSError):
                    pass
                found.append({
                    "path": resolved,
                    "name": list_name,
                    "items": item_count,
                    "size": st.st_size,
                    "updated_at": datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                })
                if len(found) >= max_results:
                    truncated = True
                    break
        if truncated:
            break
    found.sort(key=lambda x: x["updated_at"], reverse=True)
    return {
        "files": found,
        "truncated": truncated,
        "seconds": round(time.time() - start, 1),
        "ext": LIST_EXT,
    }


class Downloader:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.queue: list[dict] = []
        self.running = False
        self.cancel_flag = False
        self.pause_flag = False
        self.boost = bool(CONFIG.get("boost_download"))
        self.concurrency = max(1, int(CONFIG.get("concurrency") or 3))
        self.eff_limit = self.concurrency
        self.net_speed = 0
        self.speed_cap = max(MIN_SPEED_CAP, int(CONFIG.get("max_total_speed") or DEFAULT_SPEED_CAP))
        self._bw_lock = threading.Lock()
        self._bw_tokens = float(self.speed_cap)
        self._bw_cap = float(max(256 * 1024, self.speed_cap // 8))
        self._bw_ts = time.time()
        self.active_keys: set[tuple[int, str]] = set()
        self.pause_keys: set[tuple[int, str]] = set()
        self.attempted: set[tuple[int, str]] = set()
        self.thread: threading.Thread | None = None
        # 全局连接/请求限速，防止站点 429
        self.conn_cond = threading.Condition()
        self.max_conns = BASE_CONNS
        self.conn_now = 0
        self.req_times: deque[float] = deque()
        self.cooldown_until = 0.0
        self.last_429_at = 0.0
        self.last_conn_recover = 0.0
        self.update_running = False
        self.update_log = ""
        self._load()

    def _load(self) -> None:
        state = read_json(QUEUE_STATE_PATH, {}) or {}
        q = state.get("queue") or []
        if isinstance(q, list):
            self.queue = [x for x in q if isinstance(x, dict) and x.get("id")]
            for item in self.queue:
                item.setdefault("status", "pending")
                item.setdefault("progress", 0)
                # 服务重启后，上次残留的“下载中/连接中”恢复为等待，否则界面会一直显示连接中
                if item.get("status") in ("downloading", "starting"):
                    item["status"] = "pending"
                    item["speed"] = ""
                    item["bps"] = 0

    def _save(self) -> None:
        write_json(QUEUE_STATE_PATH, {"queue": self.queue})

    def snapshot(self) -> dict:
        with self.lock:
            queue = []
            for item in self.queue:
                copy = dict(item)
                queue.append(copy)
            return {
                "running": self.running,
                "paused": bool(self.running and self.pause_flag),
                "boost": self.boost,
                "concurrency": self.concurrency,
                "activeLimit": self.eff_limit,
                "speedCap": self.speed_cap,
                "netSpeed": int(self.net_speed),
                "queue": queue,
                "folder": CONFIG.get("download_folder") or str(DEFAULT_FOLDER),
                "snapshot": SNAPSHOT,
                "update": {"running": self.update_running, "log": self.update_log[-6000:]},
            }

    def set_queue(self, items: list[dict]) -> list[dict]:
        """把新条目并入队列；下载进行中也可追加，已有条目保持不变。"""
        with self.lock:
            existing = {(int(x["id"]), str(x.get("version"))): x for x in self.queue}
            for raw in items:
                try:
                    mid = int(raw.get("id"))
                    version = str(raw.get("version") or "")
                except (TypeError, ValueError):
                    continue
                key = (mid, version)
                if key in existing:
                    item = existing[key]
                    # 已完成的条目重新加入时恢复为待下载
                    if item.get("status") == "done":
                        item["status"] = "pending"
                        item["progress"] = 0
                        item["received"] = 0
                        item["error"] = ""
                        item["file"] = ""
                    continue
                m = BY_ID.get(mid)
                if not m:
                    continue
                v = next((x for x in m.get("versions", []) if x.get("version") == version), None)
                if not v:
                    continue
                item = {
                    "id": mid,
                    "version": version,
                    "spt": str(raw.get("spt") or ""),
                    "dep": bool(raw.get("dep")),
                    "fallback": bool(raw.get("fallback")),
                    "status": "pending",
                    "progress": 0,
                    "size": int(v.get("size") or 0),
                    "received": 0,
                    "total": int(v.get("size") or 0),
                    "speed": "",
                    "error": "",
                    "file": "",
                }
                self.queue.append(item)
                existing[key] = item
            self._save()
            return self.snapshot()["queue"]

    def remove(self, mid: int, version: str) -> list[dict]:
        with self.lock:
            key = (mid, version)
            if key in self.active_keys:
                raise RuntimeError("该项目正在下载，请先暂停或取消")
            self.queue = [x for x in self.queue if (int(x["id"]), str(x.get("version"))) != key]
            self._save()
            return self.snapshot()["queue"]

    def reorder(self, order: list[dict]) -> list[dict]:
        with self.lock:
            index = {(int(x["id"]), str(x.get("version") or "")): x for x in self.queue}
            new: list[dict] = []
            used: set[int] = set()
            for raw in order:
                try:
                    key = (int(raw.get("id")), str(raw.get("version") or ""))
                except (TypeError, ValueError):
                    continue
                item = index.get(key)
                if item is not None and id(item) not in used:
                    new.append(item)
                    used.add(id(item))
            for item in self.queue:
                if id(item) not in used:
                    new.append(item)
            self.queue = new
            self._save()
            return self.snapshot()["queue"]

    def set_boost(self, enabled: bool) -> None:
        with self.lock:
            self.boost = bool(enabled)
            CONFIG["boost_download"] = self.boost
        write_json(CONFIG_PATH, CONFIG)

    def set_concurrency(self, value: int) -> int:
        with self.lock:
            n = int(value)
            if n < 1:
                raise RuntimeError("并行数至少为 1")
            self.concurrency = n
            CONFIG["concurrency"] = n
        write_json(CONFIG_PATH, CONFIG)
        return n

    def swap(self, a: dict, b: dict) -> list[dict]:
        """交换两个条目的位置；其中正在下载的一方会中止并按新位置重新排队。"""
        with self.lock:
            try:
                ka = (int(a.get("id")), str(a.get("version") or ""))
                kb = (int(b.get("id")), str(b.get("version") or ""))
            except (TypeError, ValueError):
                raise RuntimeError("条目参数错误")
            keys = [(int(x["id"]), str(x.get("version") or "")) for x in self.queue]
            if ka == kb or ka not in keys or kb not in keys:
                raise RuntimeError("条目不存在")
            ia, ib = keys.index(ka), keys.index(kb)
            self.queue[ia], self.queue[ib] = self.queue[ib], self.queue[ia]
            a_active = ka in self.active_keys
            b_active = kb in self.active_keys
            if a_active != b_active:
                self.pause_keys.add(ka if a_active else kb)
            self._save()
            return self.snapshot()["queue"]

    def clear(self) -> list[dict]:
        with self.lock:
            if self.running:
                raise RuntimeError("下载进行中")
            self.queue = []
            self._save()
            return []

    def start(self, ack_conflicts: bool) -> tuple[bool, list[list[int]]]:
        with self.lock:
            if self.running:
                return True, []
            pairs = conflicts_in_set({int(x["id"]) for x in self.queue})
            if pairs and not ack_conflicts:
                return False, pairs
            pending = [x for x in self.queue if x.get("status") != "done"]
            if not pending:
                raise RuntimeError("没有待下载项")
            self.running = True
            self.cancel_flag = False
            self.pause_flag = False
            self.pause_keys.clear()
            self.attempted.clear()
            self.eff_limit = 1
            self.net_speed = 0
            self.thread = threading.Thread(target=self._run, name="downloads", daemon=True)
            self.thread.start()
            return True, pairs

    def pause(self) -> None:
        with self.lock:
            if self.running and not self.cancel_flag:
                self.pause_flag = True
                for item in self.queue:
                    if item.get("status") in ("downloading", "starting"):
                        item["status"] = "paused"
                self._save()

    def resume(self) -> None:
        with self.lock:
            self.pause_flag = False
            for item in self.queue:
                if item.get("status") == "paused":
                    item["status"] = "pending"
            if self.running and self.thread and self.thread.is_alive():
                self._save()
                return
            pending = [x for x in self.queue if x.get("status") != "done"]
            if not pending:
                raise RuntimeError("没有待下载项")
            self.cancel_flag = False
            self.running = True
            self.pause_keys.clear()
            self.thread = threading.Thread(target=self._run, name="downloads", daemon=True)
            self.thread.start()

    def cancel(self) -> None:
        with self.lock:
            self.cancel_flag = True
            self.pause_flag = False
            self.pause_keys.clear()
            for item in self.queue:
                if item.get("status") in ("downloading", "starting", "paused"):
                    item["status"] = "pending"

    def _pace_request(self) -> None:
        """全局限制新建请求速率，避免短时间大量请求触发站点限流。"""
        while True:
            if self.cancel_flag:
                raise _Cancelled()
            now = time.time()
            with self.conn_cond:
                if now < self.cooldown_until:
                    wait = self.cooldown_until - now
                else:
                    while self.req_times and now - self.req_times[0] > REQ_WINDOW:
                        self.req_times.popleft()
                    if len(self.req_times) < REQ_BURST:
                        self.req_times.append(now)
                        return
                    wait = REQ_WINDOW - (now - self.req_times[0]) + 0.01
            time.sleep(max(0.02, min(wait, 0.5)))

    def _acquire_conn(self) -> None:
        with self.conn_cond:
            while True:
                if self.cancel_flag:
                    raise _Cancelled()
                now = time.time()
                if now < self.cooldown_until:
                    self.conn_cond.wait(timeout=min(0.5, self.cooldown_until - now))
                    continue
                if self.conn_now < self.max_conns:
                    self.conn_now += 1
                    return
                self.conn_cond.wait(timeout=0.5)

    def _release_conn(self) -> None:
        with self.conn_cond:
            self.conn_now = max(0, self.conn_now - 1)
            self.conn_cond.notify()

    def _on_rate_limited(self) -> None:
        """429 退避：降低全局连接数与总速度上限，并持久化。"""
        with self.conn_cond:
            now = time.time()
            self.last_429_at = now
            self.cooldown_until = max(self.cooldown_until, now + RATE_COOLDOWN)
            self.max_conns = max(MIN_CONNS, self.max_conns - 2)
            self.conn_cond.notify_all()

    def _consume_bandwidth(self, size: int) -> None:
        """全局限速：所有连接合计不超过 speed_cap。"""
        if self.speed_cap <= 0 or size <= 0:
            return
        while True:
            with self._bw_lock:
                now = time.time()
                self._bw_tokens = min(
                    self._bw_cap,
                    self._bw_tokens + (now - self._bw_ts) * self.speed_cap,
                )
                self._bw_ts = now
                if self._bw_tokens >= size:
                    self._bw_tokens -= size
                    return
                wait = (size - self._bw_tokens) / max(1, self.speed_cap)
            if self.cancel_flag:
                raise _Cancelled()
            time.sleep(min(0.25, max(0.02, wait)))

    def _recover_conns(self) -> None:
        now = time.time()
        if self.max_conns >= BASE_CONNS:
            return
        if now - self.last_429_at < 25 or now - self.last_conn_recover < 5:
            return
        with self.conn_cond:
            self.max_conns = min(BASE_CONNS, self.max_conns + 1)
            self.last_conn_recover = now
            self.conn_cond.notify_all()

    def retry(self, mid: int | None = None, version: str | None = None) -> list[dict]:
        """把失败的条目标记为等待，可立即重新下载。"""
        with self.lock:
            for item in self.queue:
                if item.get("status") != "error":
                    continue
                key = (int(item["id"]), str(item.get("version") or ""))
                if mid is not None and key != (int(mid), str(version or "")):
                    continue
                item["status"] = "pending"
                item["error"] = ""
                item["speed"] = ""
                item["bps"] = 0
                self.attempted.discard(key)
            self._save()
            return self.snapshot()["queue"]

    def _is_pause_requested(self, item: dict) -> bool:
        if self.pause_flag:
            return True
        return (int(item["id"]), str(item.get("version") or "")) in self.pause_keys

    def _mark_downloading(self, item: dict) -> None:
        if item.get("status") != "downloading":
            item["status"] = "downloading"

    def _download_one(self, item: dict, key: tuple[int, str],
                      attempted: set[tuple[int, str]]) -> None:
        try:
            self._download_item(item)
            with self.lock:
                item["bps"] = 0
                self._save()
        except _PauseRequested:
            with self.lock:
                attempted.discard(key)
                self.pause_keys.discard(key)
                item["status"] = "paused" if self.pause_flag else "pending"
                item["speed"] = ""
                item["bps"] = 0
                self._save()
        except _Cancelled:
            with self.lock:
                attempted.discard(key)
                item["status"] = "pending"
                item["speed"] = ""
                item["bps"] = 0
                self._save()
        except Exception as e:  # noqa: BLE001
            with self.lock:
                item["status"] = "error"
                item["error"] = str(e)[:300]
                item["speed"] = ""
                item["bps"] = 0
                self._save()
        finally:
            with self.lock:
                self.active_keys.discard(key)
                self.pause_keys.discard(key)

    def _run(self) -> None:
        """并行调度：实际并行数受实测网速与站点限流反馈约束。"""
        attempted = self.attempted
        active: dict[tuple[int, str], threading.Thread] = {}
        try:
            while True:
                for key, th in list(active.items()):
                    if not th.is_alive():
                        del active[key]
                if self.cancel_flag:
                    break
                if self.pause_flag:
                    time.sleep(0.12)
                    continue
                self._recover_conns()
                with self.lock:
                    self.net_speed = sum(
                        int(x.get("bps") or 0)
                        for x in self.queue
                        if x.get("status") == "downloading"
                    )
                limit = max(1, int(self.concurrency))
                self.eff_limit = limit
                launched = 0
                with self.lock:
                    while len(active) < limit:
                        item = None
                        key = None
                        for x in self.queue:
                            k = (int(x["id"]), str(x.get("version") or ""))
                            if x.get("status") == "done" or k in attempted or k in active:
                                continue
                            item, key = x, k
                            break
                        if item is None:
                            break
                        attempted.add(key)
                        th = threading.Thread(
                            target=self._download_one,
                            args=(item, key, attempted),
                            daemon=True,
                        )
                        active[key] = th
                        self.active_keys.add(key)
                        launched += 1
                        th.start()
                    remaining = any(
                        x.get("status") != "done"
                        and (int(x["id"]), str(x.get("version") or "")) not in attempted
                        and (int(x["id"]), str(x.get("version") or "")) not in active
                        for x in self.queue
                    )
                if not active and not remaining:
                    break
                if not launched:
                    time.sleep(0.12)
        finally:
            self.active_keys.clear()
            self.pause_keys.clear()
            with self.lock:
                self.running = False
                self.pause_flag = False
                self._save()

    def _find_version(self, item: dict) -> dict | None:
        m = BY_ID.get(int(item["id"]))
        if not m:
            return None
        return next((v for v in m.get("versions", []) if v.get("version") == item.get("version")), None)

    def _download_item(self, item: dict) -> None:
        m = BY_ID.get(int(item["id"]))
        v = self._find_version(item)
        if not m or not v:
            with self.lock:
                item["status"] = "error"
                item["error"] = "缺少版本数据"
            return
        url = v.get("link") or f"https://sp-mod.com/mod/download/{m['id']}/{m.get('slug','')}/{v.get('version','')}"
        folder = Path(CONFIG.get("download_folder") or DEFAULT_FOLDER)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            expected = int(v.get("size") or 0)
            if expected > 0:
                free = shutil.disk_usage(folder).free
                if free < expected + 100 * 1024 * 1024:
                    with self.lock:
                        item["status"] = "error"
                        item["error"] = f"磁盘空间不足：需要 {fmt_size(expected)}，剩余 {fmt_size(free)}"
                    return
        except OSError as e:
            with self.lock:
                item["status"] = "error"
                item["error"] = f"无法创建目录：{e}"
            return
        with self.lock:
            # 先标记为连接中；真正收到数据后才显示为下载中
            item["status"] = "starting"
            item.setdefault("progress", 0)
            item.setdefault("received", 0)
            item["error"] = ""
        part = folder / f".part-{m['id']}-{v.get('version','')}"
        try:
            final = self._fetch(url, part, item, int(v.get("size") or 0), m)
            item["file"] = str(final)
            item["status"] = "done"
            item["progress"] = 100
            item["speed"] = ""
            item["bps"] = 0
            log(f"下载完成 {m.get('name')} {v.get('version')} -> {final.name}")
            try:
                auto_add_download(m, str(v.get("version") or item.get("version") or ""), final.name, str(item.get("spt") or ""))
            except Exception as e:
                log(f"自动加入清单失败：{e}")
        except (_PauseRequested, _Cancelled):
            raise
        except Exception as e:
            with self.lock:
                item["status"] = "error"
                item["error"] = str(e)[:300]
                item["speed"] = ""
                item["bps"] = 0
            log(f"下载失败 {m.get('name')} {v.get('version')}: {e}")

    def _fetch(self, url: str, part: Path, item: dict, expected: int, mod: dict) -> Path:
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": "https://sp-mod.com/",
            "Accept": "*/*",
        }
        # 预检：死链/被拒/连不上一律当场报错，别浪费重试次数，也给出可读原因
        self._fast_link_check(url, headers)
        total, ranged, resp_headers, final_url = self._probe(url, headers, expected)
        policy = host_policy(final_url)
        if ranged and total >= SEG_MIN_SIZE:
            final = self._fetch_segmented(url, part, item, total, headers, mod, final_url, resp_headers, policy)
            if final is not None:
                return final
        return self._fetch_single(url, part, item, expected, mod)

    def _fast_link_check(self, url: str, headers: dict) -> str:
        """只跟首跳，先查托管是否已知不可达（如 Cloudflare Workers），避免探测挂着等 30 秒。"""
        current = url
        chain: list[tuple[str, object]] = []
        opener = urllib.request.build_opener(_NoRedirect)
        for _ in range(8):
            policy = host_policy(current)
            if policy.get("blocked"):
                hops = " → ".join(
                    (urllib.parse.urlparse(u).hostname or u) for u, _ in chain + [(current, "blocked")]
                )
                raise _LinkUnreachable(
                    f"该 mod 托管在 {policy['host']}（Cloudflare Workers），本机网络连不上；"
                    f"建议换版本或走代理。跳转链：{hops}"
                )
            try:
                req = urllib.request.Request(current, headers=headers, method="HEAD")
                with opener.open(req, timeout=PROBE_TIMEOUT) as resp:
                    chain.append((current, resp.status))
                    return current
            except urllib.error.HTTPError as e:
                loc = e.headers.get("Location") if e.headers else None
                chain.append((current, e.code))
                if e.code in (301, 302, 303, 307, 308) and loc:
                    current = urllib.parse.urljoin(current, loc)
                    continue
                return current
            except Exception:  # noqa: BLE001
                # 首跳都连不上：交给正常探测生成准确原因
                return current
        return current

    def _probe(self, url: str, headers: dict, expected: int) -> tuple[int, bool, dict, str]:
        """探测文件总大小与是否支持 Range。

        返回 (总大小, 支持分段, 响应头, 最终 URL)；链接已死抛 _LinkDead，托管连不上抛 _LinkUnreachable。
        """
        base_headers = dict(headers)
        last_error: Exception | None = None
        for attempt in range(1, 3):
            probe_headers = dict(base_headers)
            probe_headers["Range"] = "bytes=0-0"
            try:
                self._pace_request()
                self._acquire_conn()
                try:
                    req = urllib.request.Request(url, headers=probe_headers)
                    with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT) as resp:
                        ctype = (resp.headers.get("Content-Type") or "").lower()
                        if "text/html" in ctype:
                            raise _LinkDead("下载地址返回的是网页（可能被站点拦截、需要验证或链接已被替换），换版本重试")
                        total = expected
                        ranged = False
                        content_range = resp.headers.get("Content-Range") or ""
                        m = re.search(r"/(\d+)$", content_range)
                        if resp.status == 206 and m:
                            total = int(m.group(1))
                            ranged = True
                        else:
                            length = resp.headers.get("Content-Length")
                            if length and length.isdigit():
                                total = int(length)
                        return total, ranged, {k.lower(): v for k, v in resp.headers.items()}, resp.geturl()
                finally:
                    self._release_conn()
            except (_Cancelled, _LinkDead):
                raise
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    self._on_rate_limited()
                    return expected, False, {}, url
                if e.code in (404, 410):
                    raise _LinkDead(f"原链接已失效（HTTP {e.code}），源站已删除该文件；换一个版本重试")
                if e.code == 403:
                    raise _LinkDead("源站拒绝下载（HTTP 403，常见于临时直链过期或需要登录）；换版本或稍后重试")
                if e.code == 416:
                    return self._probe_plain(url, base_headers, expected)
                last_error = e
            except Exception as e:  # noqa: BLE001
                last_error = e
            if attempt < 2:
                time.sleep(1.5)
        raise _LinkUnreachable(describe_failure(url, base_headers, last_error or RuntimeError("未知错误")))

    def _probe_plain(self, url: str, headers: dict, expected: int) -> tuple[int, bool, dict, str]:
        """Range 探测被 416 拒绝时退回普通 GET，只拿 Content-Length。"""
        try:
            self._pace_request()
            self._acquire_conn()
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT) as resp:
                    length = resp.headers.get("Content-Length")
                    total = int(length) if length and length.isdigit() else expected
                    return total, False, {k.lower(): v for k, v in resp.headers.items()}, resp.geturl()
            finally:
                self._release_conn()
        except (_Cancelled, _LinkDead):
            raise
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                raise _LinkDead(f"原链接已失效（HTTP {e.code}），源站已删除该文件；换一个版本重试")
            return expected, False, {}, url
        except Exception:  # noqa: BLE001
            return expected, False, {}, url

    def _fetch_single(self, url: str, part: Path, item: dict, expected: int, mod: dict) -> Path:
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": "https://sp-mod.com/",
            "Accept": "*/*",
        }
        last_error: Exception | None = None
        for attempt in range(1, 7):
            if self.cancel_flag:
                raise _Cancelled()
            if self._is_pause_requested(item):
                raise _PauseRequested()
            have = part.stat().st_size if part.exists() else 0
            if have > 0:
                headers["Range"] = f"bytes={have}-"
            else:
                headers.pop("Range", None)
            req = urllib.request.Request(url, headers=headers)
            try:
                self._pace_request()
                self._acquire_conn()
                try:
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        final_url = resp.geturl()
                        status = resp.status
                        total = expected
                        if status == 206:
                            content_range = resp.headers.get("Content-Range") or ""
                            m = re.search(r"/(\d+)$", content_range)
                            if m:
                                total = int(m.group(1))
                        else:
                            length = resp.headers.get("Content-Length")
                            if length and length.isdigit():
                                total = int(length)
                        if status == 200 and have:
                            have = 0
                        mode = "ab" if have and status == 206 else "wb"
                        if mode == "wb":
                            have = 0
                        item["total"] = total
                        received = have
                        start = time.time()
                        last_tick = start
                        with open(part, mode) as f:
                            while True:
                                if self.cancel_flag:
                                    raise _Cancelled()
                                if self._is_pause_requested(item):
                                    raise _PauseRequested()
                                chunk = resp.read(SEG_CHUNK)
                                if not chunk:
                                    break
                                self._mark_downloading(item)
                                f.write(chunk)
                                received += len(chunk)
                                self._consume_bandwidth(len(chunk))
                                now = time.time()
                                if now - last_tick >= 0.2:
                                    speed = (received - have) / max(0.01, now - start)
                                    item["received"] = received
                                    item["bps"] = int(speed)
                                    item["progress"] = int(min(99, received * 100 / total)) if total else 0
                                    item["speed"] = f"{fmt_size(int(speed))}/s"
                                    last_tick = now
                        return self._finish(part, mod, item, total, {k.lower(): v for k, v in resp.headers.items()}, final_url)
                finally:
                    self._release_conn()
            except (_PauseRequested, _Cancelled):
                raise
            except urllib.error.HTTPError as e:
                last_error = e
                if e.code == 429:
                    self._on_rate_limited()
                    time.sleep(min(8, attempt * 2))
                    continue
                if e.code in (404, 410):
                    raise _LinkDead(f"原链接已失效（HTTP {e.code}），源站已删除该文件；换一个版本重试")
                if e.code == 403 and attempt >= 2:
                    raise _LinkDead("源站拒绝下载（HTTP 403，常见于临时直链过期或需要登录）")
                if attempt < 3:
                    time.sleep(attempt * 1.5)
                    continue
            except Exception as e:
                last_error = e
                if attempt < 3:
                    time.sleep(attempt * 1.5)
                    continue
        if isinstance(last_error, urllib.error.URLError) and not isinstance(last_error, urllib.error.HTTPError):
            raise RuntimeError(f"连不上托管站点：{getattr(last_error, 'reason', last_error)}")
        raise last_error or RuntimeError("下载失败")

    def _fetch_segmented(self, url: str, part: Path, item: dict, total: int,
                         headers: dict, mod: dict, final_url: str, resp_headers: dict,
                         policy: dict | None = None) -> Path | None:
        """按 Range 固定分片多线程下载；加速开关可在线增加连接数。

        policy 决定单文件连接数上限：GitHub 放开到 12，pixeldrain 压到 2（官方按 IP 限并发）。
        """
        if total < SEG_MIN_SIZE:
            return None
        policy = policy or HOST_POLICY_DEFAULT
        conn_cap = policy.get("conns")

        def conn_target() -> int:
            base = SEG_BOOST_THREADS if self.boost else SEG_MAX_THREADS
            return min(base, conn_cap) if conn_cap else base

        conns = conn_target()
        seg_size, count, legacy = _load_layout(part, total, conns)
        log(f"托管 {policy.get('host') or final_url}：连接 {conns}，"
            f"分片 {count} × {seg_size / 1048576:.0f}MB"
            + ("（沿用旧布局）" if legacy else ""))
        spans: list[tuple[int, int]] = []
        for i in range(count):
            start = i * seg_size
            spans.append((start, min(total - 1, start + seg_size - 1)))
        seg_paths = [part.with_name(part.name + f".seg{i}") for i in range(count)]
        idx_lock = threading.Lock()
        received = {"n": 0}
        clock = {"t": time.time(), "done": 0}
        stop = threading.Event()
        errors: list[BaseException] = []
        for i, (start, end) in enumerate(spans):
            p = seg_paths[i]
            if p.exists():
                size = p.stat().st_size
                if size > end - start + 1:
                    p.unlink(missing_ok=True)
                    size = 0
                received["n"] += size
        clock["done"] = received["n"]
        next_idx = [0]

        def take_index() -> int | None:
            with idx_lock:
                while next_idx[0] < count:
                    i = next_idx[0]
                    next_idx[0] += 1
                    p = seg_paths[i]
                    start, end = spans[i]
                    if p.exists() and p.stat().st_size >= end - start + 1:
                        continue
                    return i
                return None

        def download_span(i: int) -> None:
            start, end = spans[i]
            path = seg_paths[i]
            want = end - start + 1
            have = path.stat().st_size if path.exists() else 0
            attempt = 0
            while have < want:
                if self.cancel_flag:
                    raise _Cancelled()
                if self._is_pause_requested(item):
                    raise _PauseRequested()
                if stop.is_set():
                    return
                seg_headers = dict(headers)
                seg_headers["Range"] = f"bytes={start + have}-{end}"
                try:
                    self._pace_request()
                    self._acquire_conn()
                    try:
                        req = urllib.request.Request(url, headers=seg_headers)
                        with urllib.request.urlopen(req, timeout=60) as resp:
                            if resp.status != 206:
                                raise _RangeUnsupported()
                            with open(path, "ab" if have else "wb") as f:
                                while have < want:
                                    if self.cancel_flag:
                                        raise _Cancelled()
                                    if self._is_pause_requested(item):
                                        raise _PauseRequested()
                                    if stop.is_set():
                                        return
                                    chunk = resp.read(min(SEG_CHUNK, want - have))
                                    if not chunk:
                                        break
                                    self._mark_downloading(item)
                                    f.write(chunk)
                                    have += len(chunk)
                                    self._consume_bandwidth(len(chunk))
                                    with idx_lock:
                                        received["n"] += len(chunk)
                                        now = time.time()
                                        if now - clock["t"] >= 0.35:
                                            speed = (received["n"] - clock["done"]) / max(0.01, now - clock["t"])
                                            clock["t"] = now
                                            clock["done"] = received["n"]
                                            item["received"] = received["n"]
                                            item["bps"] = int(speed)
                                            item["total"] = total
                                            item["progress"] = int(min(99, received["n"] * 100 / total))
                                            item["speed"] = f"{fmt_size(int(speed))}/s"
                    finally:
                        self._release_conn()
                    if have >= want:
                        return
                    raise IOError("连接提前中断")
                except (_PauseRequested, _Cancelled, _RangeUnsupported):
                    raise
                except urllib.error.HTTPError as e:
                    if e.code == 429:
                        self._on_rate_limited()
                        attempt += 1
                        if attempt >= 6:
                            raise
                        time.sleep(min(8, attempt * 2))
                        continue
                    if e.code in (404, 410):
                        raise _LinkDead(f"原链接已失效（HTTP {e.code}），源站已删除该文件；换一个版本重试")
                    attempt += 1
                    if attempt >= 3:
                        raise
                    time.sleep(attempt)
                except Exception:  # noqa: BLE001
                    attempt += 1
                    if attempt >= 3:
                        raise
                    time.sleep(attempt)

        def worker() -> None:
            try:
                while not stop.is_set():
                    if self.cancel_flag:
                        raise _Cancelled()
                    if self._is_pause_requested(item):
                        raise _PauseRequested()
                    i = take_index()
                    if i is None:
                        return
                    download_span(i)
            except BaseException as e:  # noqa: BLE001
                errors.append(e)
                stop.set()

        def spawn(n: int) -> None:
            for _ in range(n):
                t = threading.Thread(target=worker, daemon=True)
                threads.append(t)
                t.start()

        threads: list[threading.Thread] = []
        spawn(conn_target())
        # 下载途中开启加速会继续补线程，已建立的连接不受影响
        while any(t.is_alive() for t in threads):
            if not stop.is_set():
                target = conn_target()
                alive = sum(1 for t in threads if t.is_alive())
                if alive < target:
                    spawn(target - alive)
            time.sleep(0.25)
        for t in threads:
            t.join(timeout=5)

        if errors:
            err = errors[0]
            if isinstance(err, _RangeUnsupported):
                for p in seg_paths:
                    p.unlink(missing_ok=True)
                _layout_path(part).unlink(missing_ok=True)
                return None
            if not isinstance(err, _Cancelled):
                got_now = sum(p.stat().st_size for p in seg_paths if p.exists())
                item["received"] = got_now
                item["total"] = total
                item["progress"] = int(min(99, got_now * 100 / total)) if total else 0
            raise err
        got = 0
        with open(part, "wb") as out:
            for p in seg_paths:
                if not p.exists():
                    raise IOError("分段文件缺失")
                with open(p, "rb") as f:
                    shutil.copyfileobj(f, out, 1024 * 1024)
                got += p.stat().st_size
        for p in seg_paths:
            p.unlink(missing_ok=True)
        _layout_path(part).unlink(missing_ok=True)
        if total and got != total:
            raise IOError(f"文件不完整：{got}/{total} 字节")
        return self._finish(part, mod, item, total, resp_headers, final_url)

    def _finish(self, part: Path, mod: dict, item: dict, total: int,
                resp_headers: dict, final_url: str) -> Path:
        got = part.stat().st_size
        item["received"] = got
        item["progress"] = int(min(99, got * 100 / total)) if total else 0
        if total and got < total:
            raise IOError(f"文件不完整：{got}/{total} 字节")
        with open(part, "rb") as f:
            head = f.read(32).lstrip().lower()
        if head.startswith(b"<") or b"<!doctype" in head or b"<html" in head:
            part.unlink(missing_ok=True)
            raise IOError("下载到的是网页，可能被站点拦截；请稍后重试")
        final = self._final_path(part.parent, mod, item, resp_headers, final_url)
        if final.exists() and final.stat().st_size == got:
            part.unlink(missing_ok=True)
        else:
            os.replace(part, final)
        return final

    def _final_path(self, folder: Path, mod: dict, item: dict, headers: dict, final_url: str) -> Path:
        cd = headers.get("content-disposition") or ""
        ext = ""
        m = re.search(r"filename\*?=(?:UTF-8''|\")?([^\";]+)", cd, re.I)
        if m:
            name = urllib.parse.unquote(m.group(1)).strip().strip('"')
            ext = Path(name).suffix.lower()
        if not ext:
            ext = Path(urllib.parse.urlparse(final_url).path).suffix.lower()
        if ext not in (".zip", ".7z", ".rar"):
            ctype = (headers.get("content-type") or "").lower()
            if "7z" in ctype:
                ext = ".7z"
            elif "rar" in ctype:
                ext = ".rar"
            else:
                ext = ".zip"
        base = f"{safe_name(mod.get('name') or 'mod')} {item.get('version') or ''}".strip()
        candidate = folder / f"{base}{ext}"
        index = 2
        while candidate.exists():
            candidate = folder / f"{base} ({index}){ext}"
            index += 1
        return candidate


DOWNLOADER = Downloader()
UPDATE_LOCK = threading.Lock()


def reload_data() -> None:
    load_dataset()


def run_update() -> None:
    with UPDATE_LOCK:
        if DOWNLOADER.update_running:
            return
        DOWNLOADER.update_running = True
        DOWNLOADER.update_log = "启动抓取脚本…\n"
    try:
        cmd = [sys.executable, str(ROOT / "scripts" / "fetch_data.py")]
        proc = subprocess.Popen(
            cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            with DOWNLOADER.lock:
                DOWNLOADER.update_log += line
                if len(DOWNLOADER.update_log) > 20000:
                    DOWNLOADER.update_log = DOWNLOADER.update_log[-12000:]
        proc.wait()
        with DOWNLOADER.lock:
            DOWNLOADER.update_log += f"\n退出码：{proc.returncode}\n"
        if proc.returncode == 0:
            with DOWNLOADER.lock:
                DOWNLOADER.update_log += "合并中文与冲突数据…\n"
            build = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "build_final.py")],
                cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            with DOWNLOADER.lock:
                DOWNLOADER.update_log += (build.stdout or "") + (build.stderr or "") + "\n"
            reload_data()
            with DOWNLOADER.lock:
                DOWNLOADER.update_log += "数据已重新加载。\n"
    except Exception as e:
        with DOWNLOADER.lock:
            DOWNLOADER.update_log += f"更新失败：{e}\n"
    finally:
        with UPDATE_LOCK:
            DOWNLOADER.update_running = False


def fetch_thumb(mid: int) -> tuple[bytes, str] | None:
    m = BY_ID.get(mid)
    if not m:
        return None
    THUMBS.mkdir(parents=True, exist_ok=True)
    for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        p = THUMBS / f"{mid}{ext}"
        if p.exists():
            return p.read_bytes(), mimetypes.guess_type(str(p))[0] or "image/png"
    url = m.get("thumbnail") or ""
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Referer": "https://sp-mod.com/"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read(3 * 1024 * 1024 + 1)
            if len(data) > 3 * 1024 * 1024:
                return None
            ctype = (resp.headers.get("Content-Type") or "image/png").split(";")[0]
            ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}.get(ctype)
            if not ext:
                ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                ext = ".png"
            (THUMBS / f"{mid}{ext}").write_bytes(data)
            return data, ctype
    except Exception:
        return None


def fetch_mod_page(url: str) -> bytes | None:
    """抓取 mod 原网站页面，去掉同源限制后给详情弹窗的 iframe 用。"""
    if not url.startswith("https://sp-mod.com/"):
        return None
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read(4 * 1024 * 1024)
        html = raw.decode("utf-8", "replace")
        # 页面里的相对链接按原站解析；去掉原站的 X-Frame-Options（由本地服务转发）
        if "<base " not in html[:4000]:
            html = html.replace("<head>", '<head><base href="https://sp-mod.com/" target="_blank">', 1)
        html = html.replace(
            "</head>",
            "<style>header,footer,nav{display:none!important}"
            "[data-flux-skeleton],[data-flux-skeleton-group]{display:none!important}"
            "html,body{margin:0}main{min-height:100vh}</style></head>",
            1,
        )
        return html.encode("utf-8")
    except Exception:
        return None


class Handler(BaseHTTPRequestHandler):
    server_version = "Forge41ModHub/1.0"

    def log_message(self, fmt, *args):  # 静默静态请求
        return

    def _send(
        self,
        status: int,
        body: bytes,
        ctype: str = "application/json; charset=utf-8",
        cache: str = "no-store",
    ) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _shutdown_soon(self) -> None:
        """先让 HTTP 响应发出去，再关服务（更新器需要进程退出后才能替换文件）。"""
        time.sleep(0.6)
        try:
            self.server.shutdown()
        except Exception:  # noqa: BLE001
            pass

    def _install_update(self, staged: str) -> None:
        """拉起 updater 子进程替换程序文件并重启；本进程随后退出。"""
        port = self.server.server_address[1]
        time.sleep(0.8)
        try:
            flags = 0
            if os.name == "nt":
                flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            CACHE.mkdir(parents=True, exist_ok=True)
            out = open(CACHE / "update_apply.log", "ab")
            subprocess.Popen(
                [sys.executable, str(ROOT / "updater.py"), "--apply-staged", staged, "--port", str(port)],
                cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                creationflags=flags,
            )
            log("更新包已下载，正在退出服务交给更新器替换文件")
        except Exception as e:  # noqa: BLE001
            log(f"启动更新器失败：{e}")
        finally:
            time.sleep(0.5)
            try:
                self.server.shutdown()
            except Exception:  # noqa: BLE001
                pass

    def _json(self, status: int, obj) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/" or path == "/index.html":
            self._serve_file(APP / "index.html")
            return
        if path.startswith("/app/"):
            rel = path[len("/app/"):]
            target = (APP / rel).resolve()
            try:
                target.relative_to(APP.resolve())
            except ValueError:
                self._json(403, {"error": "forbidden"})
                return
            self._serve_file(target)
            return
        if path == "/api/mods":
            maybe_reload()
            with DATA_LOCK:
                mods = MODS
                snapshot = SNAPSHOT
            self._json(200, {"snapshot": snapshot, "count": len(mods), "mods": mods})
            return
        if path == "/api/oddba":
            payload = oddba_payload()
            self._json(200, {**payload, "logged_in": oddba_logged_in()})
            return
        if path == "/api/oddba/detail":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                pid = int((q.get("post_id") or ["0"])[0])
            except ValueError:
                self._json(400, {"error": "bad post_id"}); return
            try:
                d = oddba_api("/api/pc/detail/article", {"post_id": pid}).get("data") or {}
            except Exception as e:  # noqa: BLE001
                self._json(502, {"error": str(e)}); return
            raw_files = d.get("post_file") or {}
            if isinstance(raw_files, list):
                raw_files = {"open": raw_files, "hide": []}
            price = float(d.get("power_price") or 0)
            actions = d.get("power_actions") or []
            has_pay = any((a or {}).get("action") == "pay" for a in actions)
            has_comment = any((a or {}).get("action") == "comment" for a in actions)
            unlocked = bool(d.get("has_access", True))
            paid = price > 0 and not has_pay and unlocked
            if unlocked:
                oddba_mark_unlocked(pid)
            # 网盘链接：站点在未解锁时会把 url/password 置空并标 locked=true，
            # 解锁（支付/评论）后重新请求详情才拿得到真实地址。
            netdisk = []
            for n in (d.get("netdisk_files") or []):
                if not isinstance(n, dict):
                    continue
                url = (n.get("url") or "").strip()
                netdisk.append({
                    "name": n.get("name") or "",
                    "platform": n.get("platform") or "",
                    "platform_name": n.get("platform_name") or "",
                    "url": url,
                    "password": n.get("password") or n.get("code") or "",
                    "locked": not url,
                })
            if not netdisk:
                netdisk = extract_pan_links(d.get("content") or "")
            self._json(200, {
                "post_id": pid,
                "title": d.get("title_text") or "",
                "text": html_to_text(d.get("content") or ""),
                "content_html": oddba_rich_html(d.get("content") or ""),
                "files": {
                    "open": raw_files.get("open") or [],
                    "hide": raw_files.get("hide") or [],
                },
                "netdisk": netdisk,
                "coins": price,
                "paid": paid,
                "unlocked": unlocked,
                "need_pay": has_pay,
                "need_comment": has_comment,
                "power_actions": actions,
                "has_access": unlocked,
                "comment_power": d.get("comment_power"),
                "comment_can_view": d.get("comment_can_view"),
                "tags": [t.get("name") for t in (d.get("tag_list") or []) if t.get("name")],
            })
            return
        if path == "/api/oddba/file":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                pid = int((q.get("post") or ["0"])[0])
                fid = int((q.get("file") or ["0"])[0])
            except ValueError:
                self._json(400, {"error": "bad file"}); return
            name = safe_name((q.get("name") or [f"{pid}-{fid}.zip"])[0])
            try:
                resp = oddba_request(f"/file/post/{pid}/{fid}?download=1", None, timeout=600)
            except urllib.error.HTTPError as e:
                self._json(401 if e.code in (401, 403) else 502, {"error": f"HTTP {e.code}"}); return
            except Exception as e:  # noqa: BLE001
                self._json(502, {"error": str(e)}); return
            ctype = resp.headers.get("Content-Type") or "application/octet-stream"
            if "text/html" in ctype:
                resp.read()
                self._json(401, {"error": "需要登录或权限不足。"}); return
            length = resp.headers.get("Content-Length")
            try:
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                if length:
                    self.send_header("Content-Length", length)
                self.send_header("Content-Disposition",
                                 "attachment; filename*=UTF-8''" + urllib.parse.quote(name))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                pass
            finally:
                resp.close()
            return
        if path.startswith("/api/mod/"):
            maybe_reload()
            try:
                mid = int(path.rsplit("/", 1)[1])
            except ValueError:
                self._json(400, {"error": "bad id"})
                return
            with DATA_LOCK:
                m = BY_ID.get(mid)
                desc = DESCRIPTIONS.get(str(mid), "")
            if not m:
                self._json(404, {"error": "not found"})
                return
            self._json(200, {"mod": m, "description": desc or m.get("teaser") or ""})
            return
        if path.startswith("/api/thumb/"):
            try:
                mid = int(path.rsplit("/", 1)[1])
            except ValueError:
                self._json(400, {"error": "bad id"})
                return
            got = fetch_thumb(mid)
            if not got:
                self._send(404, b"", "image/png")
                return
            data, ctype = got
            self._send(200, data, ctype, "private, max-age=86400")
            return
        if path.startswith("/api/page/"):
            maybe_reload()
            try:
                mid = int(path.rsplit("/", 1)[1])
            except ValueError:
                self._json(400, {"error": "bad id"})
                return
            with DATA_LOCK:
                m = BY_ID.get(mid)
            url = (m or {}).get("detail_url") or ""
            if not url:
                self._json(404, {"error": "not found"})
                return
            now = time.time()
            with PAGE_LOCK:
                hit = PAGE_CACHE.get(mid)
                body = hit[1] if hit and now - hit[0] < 600 else None
            if body is None:
                body = fetch_mod_page(url)
                if not body:
                    self._json(502, {"error": "页面加载失败"})
                    return
                with PAGE_LOCK:
                    PAGE_CACHE[mid] = (now, body)
            self._send(200, body, "text/html; charset=utf-8")
            return
        if path == "/api/status":
            self._json(200, DOWNLOADER.snapshot())
            return
        if path == "/api/app/check":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            force = (q.get("force") or ["0"])[0].lower() in ("1", "true", "yes")
            self._json(200, app_version_check(force))
            return
        if path == "/api/list":
            self._json(200, list_payload())
            return
        if path == "/proxy-img":
            self._proxy_image()
            return
        if path == "/proxy-files" or path.startswith("/proxy-files/"):
            self._proxy("GET", self.path, host="files.sp-mod.com")
            return
        if path == "/proxy" or path.startswith("/proxy/"):
            self._proxy("GET", self.path)
            return
        if not path.startswith("/api/"):
            self._proxy("GET", self.path)
            return
        self._json(404, {"error": "not found"})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/proxy" or path.startswith("/proxy/") or not path.startswith("/api/"):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            host = "files.sp-mod.com" if path == "/proxy-files" or path.startswith("/proxy-files/") else "sp-mod.com"
            self._proxy("POST", self.path, raw, host=host)
            return
        body = self._read_body()
        try:
            if path == "/api/oddba/unlock":
                try:
                    pid = int(body.get("post_id") or 0)
                    quote = oddba_api("/api/pay/get-pay-info", {"post_id": pid})
                    res = oddba_api("/api/pay/create", {
                        "type": "content", "post_id": pid,
                        "pay_type": "credit", "pay_channel": "",
                    })
                    ok = res.get("code") == 1
                    if ok:
                        oddba_mark_unlocked(pid)
                    balance = None
                    if ok:
                        try:
                            info = oddba_api("/api/pay/get-pay-info", {"post_id": pid})
                            balance = ((info or {}).get("data") or {}).get("user_balance")
                        except Exception:  # noqa: BLE001
                            pass
                    self._json(200, {"ok": ok, "balance": balance, "quote": quote, "result": res})
                except Exception as e:  # noqa: BLE001
                    self._json(502, {"ok": False, "error": str(e)})
                return
            if path == "/api/oddba/comment":
                try:
                    pid = int(body.get("post_id") or 0)
                    text = str(body.get("text") or "111")[:200]
                    res = oddba_api("/api/comment/add", {
                        "post_id": pid, "comment_id": 0,
                        "comment_content": text, "at_str": "",
                    })
                    self._json(200, {"ok": res.get("code") == 1, "result": res})
                except Exception as e:  # noqa: BLE001
                    self._json(502, {"ok": False, "error": str(e)})
                return
            if path == "/api/queue":
                items = body.get("items") or []
                q = DOWNLOADER.set_queue(items)
                self._json(200, {"ok": True, "queue": q})
                return
            if path == "/api/queue/remove":
                q = DOWNLOADER.remove(int(body.get("id")), str(body.get("version") or ""))
                self._json(200, {"ok": True, "queue": q})
                return
            if path == "/api/queue/reorder":
                q = DOWNLOADER.reorder(body.get("items") or [])
                self._json(200, {"ok": True, "queue": q})
                return
            if path == "/api/queue/swap":
                q = DOWNLOADER.swap(body.get("a") or {}, body.get("b") or {})
                self._json(200, {"ok": True, "queue": q})
                return
            if path == "/api/queue/retry":
                mid = body.get("id")
                q = DOWNLOADER.retry(
                    int(mid) if mid is not None else None,
                    str(body.get("version") or ""),
                )
                self._json(200, {"ok": True, "queue": q})
                return
            if path == "/api/boost":
                DOWNLOADER.set_boost(bool(body.get("enabled")))
                self._json(200, {"ok": True, "boost": DOWNLOADER.boost})
                return
            if path == "/api/concurrency":
                n = DOWNLOADER.set_concurrency(int(body.get("value") or 1))
                self._json(200, {"ok": True, "concurrency": n})
                return
            if path == "/api/start":
                ok, pairs = DOWNLOADER.start(bool(body.get("ack_conflicts")))
                if not ok:
                    self._json(409, {"error": "conflicts", "conflicts": pairs})
                else:
                    self._json(200, {"ok": True})
                return
            if path == "/api/cancel":
                DOWNLOADER.cancel()
                self._json(200, {"ok": True})
                return
            if path == "/api/pause":
                DOWNLOADER.pause()
                self._json(200, {"ok": True})
                return
            if path == "/api/resume":
                DOWNLOADER.resume()
                self._json(200, {"ok": True})
                return
            if path == "/api/clear":
                q = DOWNLOADER.clear()
                self._json(200, {"ok": True, "queue": q})
                return
            if path == "/api/config":
                folder = str(body.get("folder") or "").strip()
                if not folder:
                    self._json(400, {"error": "路径为空"})
                    return
                p = Path(folder).expanduser()
                if not p.is_absolute():
                    self._json(400, {"error": "请填写绝对路径"})
                    return
                p.mkdir(parents=True, exist_ok=True)
                CONFIG["download_folder"] = str(p)
                write_json(CONFIG_PATH, CONFIG)
                self._json(200, {"ok": True, "folder": str(p)})
                return
            if path == "/api/open-folder":
                folder = CONFIG.get("download_folder") or str(DEFAULT_FOLDER)
                Path(folder).mkdir(parents=True, exist_ok=True)
                if os.name == "nt":
                    os.startfile(folder)  # type: ignore[attr-defined]
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", folder])
                else:
                    subprocess.Popen(["xdg-open", folder])
                self._json(200, {"ok": True})
                return
            if path == "/api/refresh":
                with DOWNLOADER.lock:
                    running = DOWNLOADER.update_running
                if not running:
                    threading.Thread(target=run_update, daemon=True).start()
                self._json(200, {"ok": True, "running": True})
                return
            if path == "/api/app/check":
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                force = (q.get("force") or ["0"])[0].lower() in ("1", "true", "yes")
                self._json(200, app_version_check(force))
                return
            if path == "/api/app/apply":
                try:
                    res = updater.download_and_stage(ROOT)
                except Exception as e:  # noqa: BLE001
                    self._json(400, {"ok": False, "error": str(e)})
                    return
                self._json(200, {"ok": True, "version": res.get("version"),
                                 "size": res.get("size"), "sha256": res.get("sha256"),
                                 "checked": res.get("checked")})
                threading.Thread(target=self._install_update, args=(str(res.get("staged")),), daemon=True).start()
                return
            if path == "/api/app/shutdown":
                self._json(200, {"ok": True})
                threading.Thread(target=self._shutdown_soon, daemon=True).start()
                return
            if path == "/api/list/create":
                existed = MOD_LIST_PATH.exists()
                if not existed:
                    with LIST_LOCK:
                        save_mod_list([], name=str(body.get("name") or LIST_NAME))
                self._json(200, {"ok": True, "created": not existed, "list": list_payload()})
                return
            if path == "/api/list/add":
                target = str(body.get("spt") or "4.1.6")
                with DATA_LOCK:
                    by_id = dict(BY_ID)
                entries = []
                skipped = []
                for raw in body.get("ids") or []:
                    try:
                        mid = int(raw)
                    except (TypeError, ValueError):
                        continue
                    m = by_id.get(mid)
                    if not m:
                        skipped.append(mid)
                        continue
                    version, _exact, used = resolve_for_target(m, target)
                    if not version:
                        skipped.append(mid)
                        continue
                    entries.append(build_list_entry(m, version, used or target, "manual"))
                payload = add_list_entries(entries)
                self._json(200, {"ok": True, "added": len(entries), "skipped": skipped, "list": payload})
                return
            if path == "/api/list/import":
                self._json(200, import_list_payload(body))
                return
            if path == "/api/list/scan":
                self._json(200, scan_mod_lists())
                return
            if path == "/api/list/remove":
                mid = int(body.get("id") or 0)
                version = str(body.get("version") or "")
                with LIST_LOCK:
                    current = read_mod_list()
                    items = [
                        x for x in current["items"]
                        if not (int(x["id"]) == mid and (not version or str(x.get("version")) == version))
                    ]
                    payload = save_mod_list(items)
                self._json(200, {"ok": True, "list": payload})
                return
            if path == "/api/list/clear":
                with LIST_LOCK:
                    payload = save_mod_list([])
                self._json(200, {"ok": True, "list": payload})
                return
            if path == "/api/list/auto":
                enabled = bool(body.get("enabled"))
                CONFIG["auto_list"] = enabled
                write_json(CONFIG_PATH, CONFIG)
                self._json(200, {"ok": True, "auto": enabled, "list": list_payload()})
                return
            if path == "/api/list/open":
                if not MOD_LIST_PATH.exists():
                    with LIST_LOCK:
                        save_mod_list([])
                if os.name == "nt":
                    os.startfile(str(MOD_LIST_PATH))  # type: ignore[attr-defined]
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(MOD_LIST_PATH)])
                else:
                    subprocess.Popen(["xdg-open", str(MOD_LIST_PATH)])
                self._json(200, {"ok": True})
                return
        except Exception as e:
            self._json(400, {"error": str(e)[:300]})
            return
        self._json(404, {"error": "not found"})

    def _proxy_image(self) -> None:
        """代理原站描述里的第三方图片，避免直连被防盗链或跨站策略拦掉。"""
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        url = (query.get("url") or [""])[0].strip()
        if not url.startswith(("http://", "https://")):
            self._send(400, b"", "image/png")
            return
        parsed = urllib.parse.urlparse(url)
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
            "Referer": "https://sp-mod.com/" if (parsed.hostname or "").endswith("sp-mod.com") else f"{parsed.scheme}://{parsed.netloc}/",
        }
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read(12 * 1024 * 1024 + 1)
                ctype = (resp.headers.get("Content-Type") or "image/png").split(";")[0]
        except Exception:
            self._send(502, b"", "image/png")
            return
        if len(data) > 12 * 1024 * 1024:
            self._send(413, b"", "image/png")
            return
        try:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "private, max-age=86400")
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _proxy(self, method: str, raw_path: str, body: bytes | None = None, host: str = "sp-mod.com") -> None:
        """把 sp-mod.com / files.sp-mod.com 反向代理到本地，保留 cookie 和 Livewire 请求。"""
        prefix = "/proxy-files" if host == "files.sp-mod.com" else "/proxy"
        if raw_path.startswith(prefix):
            raw_path = raw_path[len(prefix):]
        if not raw_path.startswith("/"):
            raw_path = "/" + raw_path
        if raw_path.startswith("//"):
            raw_path = "/" + raw_path.lstrip("/")
        target = f"https://{host}" + raw_path
        fwd = {
            "User-Agent": USER_AGENT,
            "Accept": self.headers.get("Accept") or "*/*",
            "Accept-Language": self.headers.get("Accept-Language") or "en-US,en;q=0.9",
            "Referer": "https://sp-mod.com/",
            "Origin": "https://sp-mod.com",
        }
        for name in ("Cookie", "Content-Type", "X-XSRF-TOKEN", "X-CSRF-TOKEN", "X-Livewire", "X-Requested-With"):
            value = self.headers.get(name)
            if value:
                fwd[name] = value
        try:
            req = urllib.request.Request(target, data=body, headers=fwd, method=method)
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
                status = resp.status
                resp_headers = resp.headers
        except urllib.error.HTTPError as e:
            data = e.read()
            status = e.code
            resp_headers = e.headers
        except Exception:
            if "text/html" in (self.headers.get("Accept") or ""):
                error_html = (
                    '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
                    "<style>body{margin:0;padding:24px;font:14px 'Segoe UI','Microsoft YaHei',sans-serif;"
                    "background:#1e1e1e;color:#ccc}a{color:#4daafc}</style></head><body>"
                    '<h2 style="font-size:15px;margin:0 0 8px">原网站加载失败</h2>'
                    '<p style="margin:0 0 10px;color:#9d9d9d">本地代理暂时连不上 sp-mod.com，请稍后重试。</p>'
                    f'<a href="https://sp-mod.com{urllib.parse.quote(raw_path, safe="/%?&=")}" '
                    'target="_blank" rel="noreferrer">在新标签页中打开原网站 ↗</a>'
                    "</body></html>"
                )
                self._send(502, error_html.encode("utf-8"), "text/html; charset=utf-8")
            else:
                self._json(502, {"error": "proxy failed"})
            return
        ctype = resp_headers.get("Content-Type") or "application/octet-stream"
        if "text/html" in ctype:
            text = data.decode("utf-8", "replace")
            # Livewire 配置里的地址是 JSON 转义形式（https:\/\/sp-mod.com\/...），
            # 不处理会导致浏览器绕过代理直连原站，被 CORS 拦截后懒加载永远停在骨架屏。
            text = text.replace("https:\\/\\/sp-mod.com\\/", "/proxy/")
            text = text.replace("https:\\/\\/files.sp-mod.com\\/", "/proxy-files/")
            text = text.replace("https://files.sp-mod.com/", "/proxy-files/")
            text = re.sub(r'(href|action)="https://sp-mod\.com/(?!build/)', r'\1="/proxy/', text)
            text = re.sub(r'src="https://sp-mod\.com/', 'src="/proxy/', text)
            text = text.replace("https://sp-mod.com/livewire", "/proxy/livewire")
            text = re.sub(
                r'(<img\b[^>]*?\bsrc=")(https?://[^"]+)(")',
                lambda m: m.group(1) + "/proxy-img?url=" + urllib.parse.quote(m.group(2), safe="") + m.group(3),
                text, flags=re.I,
            )
            img_fix = (
                "<script>(function(){function f(i){var s=i.getAttribute('src');"
                "if(s&&/^https?:\\/\\//i.test(s)){i.setAttribute('src','/proxy-img?url='+encodeURIComponent(s));}}"
                "function a(r){if(!r||r.nodeType!==1)return;if(r.tagName==='IMG')f(r);"
                "var l=r.querySelectorAll?r.querySelectorAll('img[src]'):[];"
                "for(var i=0;i<l.length;i++)f(l[i]);}"
                "document.addEventListener('DOMContentLoaded',function(){a(document.documentElement);});"
                "new MutationObserver(function(ms){for(var i=0;i<ms.length;i++){var m=ms[i];"
                "if(m.type==='attributes')f(m.target);"
                "else for(var j=0;j<m.addedNodes.length;j++)a(m.addedNodes[j]);}})"
                ".observe(document.documentElement,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});})();</script>"
            )
            inject = (
                '<base href="/proxy/">'
                "<style>header,footer,nav{display:none!important}"
                "html,body{margin:0}main{min-height:100vh}</style>"
                + img_fix
            )
            text = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + inject, text, count=1, flags=re.I)
            data = text.encode("utf-8")
            ctype = "text/html; charset=utf-8"
        elif "application/json" in ctype:
            # Livewire 懒加载返回的 HTML 片段也在 JSON 里，图片地址同样要改走本地代理。
            text = data.decode("utf-8", "replace")
            text = text.replace("https:\\/\\/sp-mod.com\\/", "/proxy/")
            text = text.replace("https:\\/\\/files.sp-mod.com\\/", "/proxy-files/")
            text = text.replace("https://files.sp-mod.com/", "/proxy-files/")
            text = text.replace("https://sp-mod.com/", "/proxy/")
            data = text.encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            if "text/html" in ctype:
                self.send_header("Cache-Control", "no-store")
            else:
                self.send_header("Cache-Control", "private, max-age=300")
            for cookie in (resp_headers.get_all("Set-Cookie") or []):
                cookie = re.sub(r";\s*Domain=[^;]+", "", cookie, flags=re.I)
                cookie = re.sub(r";\s*Secure", "", cookie, flags=re.I)
                cookie = re.sub(r";\s*SameSite=None", "; SameSite=Lax", cookie, flags=re.I)
                self.send_header("Set-Cookie", cookie)
            location = resp_headers.get("Location")
            if location:
                location = location.replace("https://sp-mod.com", "/proxy")
                if location.startswith("/") and not location.startswith("/proxy/"):
                    location = "/proxy" + location
                self.send_header("Location", location)
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _serve_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self._json(404, {"error": "not found"})
            return
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        data = path.read_bytes()
        self._send(200, data, ctype)


def main() -> None:
    data_path = DATA / "mods.json"
    if not data_path.exists():
        log("data/mods.json 不存在，先使用 data/mods_raw.json")
    DATA.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    migrate_list_file()
    load_dataset()
    class LocalServer(ThreadingHTTPServer):
        allow_reuse_address = False

    port = PORT
    for _ in range(10):
        try:
            httpd = LocalServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            port += 1
    else:
        log("找不到可用端口")
        sys.exit(1)
    url = f"http://127.0.0.1:{port}"
    try:
        (ROOT / "打开网站.url").write_text(
            "[InternetShortcut]\r\nURL=" + url + "\r\n", encoding="ascii"
        )
    except OSError:
        pass
    log(f"服务已启动：{url}")
    if "--no-browser" not in sys.argv:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("已停止")


if __name__ == "__main__":
    main()
