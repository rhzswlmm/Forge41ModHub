#!/usr/bin/env python3
"""抓取 ODDBA 社区（sns.oddba.cn）站内发布的 mod，剔除 sp-mod.com 已有的搬运/汉化。

数据来源（均为站点公开接口，无需登录）：
  POST /api/pc/bbs/index       板块信息
  POST /api/pc/bbs/post-list   板块帖子列表（每页 20 条，已含附件/网盘/标签/统计）

用法:
  python scripts/fetch_oddba.py                    # 抓默认 mod 板块
  python scripts/fetch_oddba.py --only 6j7T4fg0Wtv # 只抓 SPT授权Mod
  python scripts/fetch_oddba.py --pages 2          # 每个板块最多 2 页（调试）
  python scripts/fetch_oddba.py --include-reposts  # 连 sp-mod 已有的也保留（默认剔除）
  python scripts/fetch_oddba.py --cookie-file data/oddba_cookie.txt
  python scripts/fetch_oddba.py --list-boards      # 只打印板块清单

输出:
  data/oddba_mods.json        站内原创 mod（已剔除 Forge 已有）
  cache/oddba_excluded.json   被剔除的搬运/汉化（便于核对判重）
  cache/oddba_boards.json     板块抓取统计

登录说明:
  公开列表和附件名不需要登录；金币付费帖（power_price > 0 / has_access=false）
  的附件链接可能需要登录后才能下载。需要时在浏览器登录 sns.oddba.cn，
  按 F12 → Network → 任意请求 → 复制 Cookie，存到 --cookie-file 指定文件
  （一行，形如 `a=1; b=2`），脚本会带上该 Cookie 请求。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import oddba_parse as op

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / "cache"
BASE = "https://sns.oddba.cn"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
RATE = 1.2  # 秒/请求，别把人家站点打挂

# 站内 mod 相关板块（name 仅用于展示；slug 来自 /bbs/<slug>）
MOD_BOARDS = [
    ("6j7T4fg0Wtv", "SPT授权Mod"),
    ("Ctm8ZjdhLsd", "客户端Mods"),
    ("BvoEnq9DK0t", "离线版交流区"),
    ("0tbXQtqF5qg", "单机资源"),
    ("4Cr1pUZX0TH", "Bots数据"),
    ("ABMgY7yd2Ob", "藏身处"),
    ("IAEnycVPlNW", "独立物品道具"),
    ("8WrkoZGJfzT", "战局地图"),
    ("37pTPEiiMDG", "任务"),
    ("G0aMrWLkQEj", "语言环境"),
    ("7AkuI5a6cqV", "贸易商"),
    ("EOR8dstbJNS", "环境美化皮肤"),
    ("6taUYi7R46p", "人物皮肤"),
    ("9EnHOMb5nSb", "物品道具皮肤"),
    ("7OMvsu8tDxb", "服装防具皮肤"),
    ("DkhoiMhF8Dg", "配件皮肤"),
    ("4JmDn18C0xn", "武器皮肤"),
    ("JF0lEcaNqtW", "其他"),
    ("9fBXu8rEGMg", "超级模块衍生专区"),
    ("DodaaZsHHyi", "MG-Mod专区"),
    ("9s6VPNfxTRZ", "Project Fika项目组"),
    ("4vkn9UfJG59", "永恒梦境"),
    ("4kXJVTZDPMP", "金属熊猫"),
    ("5j3mEr5iJ5F", "Neko Manager"),
    ("8IEBVuRdQjT", "死神少爷的地府"),
    ("DAQ6Wll7pGy", "公主殿下的皮肤库"),
    ("EJ4l65vZTGi", "Griffin & Blue Archive TKF"),
    ("IxI0GUF6OYO", "离线版教程"),
    ("KdRtxSwknRt", "离线疑难解答"),
    ("LodIIAHsK9f", "线上疑难解答"),
    ("GLxjzZOPSEn", "线上版交流区"),
    ("CHB63riDXO8", "SPT正式版发布区"),
    ("Gsr5cosZUrp", "SPT测试版发布区"),
    ("8bQ8WLfCCHn", "资源求助区"),
    ("DTpm4FaPqa9", "Navy SEALs"),
    ("49ILs5htiGp", "Arma3"),
    ("7nZtOULVGQC", "潜行者2"),
    ("5o0jq2QhUml", "水吧"),
    ("DS8C03G6wgf", "新人报道"),
]

# 默认跳过的纯讨论/求助/公告板块（--all-boards 可强行全抓）
DEFAULT_SKIP = {
    "5o0jq2QhUml",  # 水吧
    "DS8C03G6wgf",  # 新人报道
    "KdRtxSwknRt",  # 离线疑难解答
    "LodIIAHsK9f",  # 线上疑难解答
    "GLxjzZOPSEn",  # 线上版交流区
    "CHB63riDXO8",  # SPT正式版发布区
    "Gsr5cosZUrp",  # SPT测试版发布区
    "8bQ8WLfCCHn",  # 资源求助区
    "49ILs5htiGp",  # Arma3
    "7nZtOULVGQC",  # 潜行者2
    "DTpm4FaPqa9",  # Navy SEALs
    "IxI0GUF6OYO",  # 离线版教程
}

# 这些板块的列表接口经常不带附件信息（皮肤、资源、作者专区），需要对无附件帖补查详情
DETAIL_BOARDS = {
    "EOR8dstbJNS", "6taUYi7R46p", "9EnHOMb5nSb", "7OMvsu8tDxb",
    "DkhoiMhF8Dg", "4JmDn18C0xn", "DAQ6Wll7pGy", "8IEBVuRdQjT",
    "5j3mEr5iJ5F", "4kXJVTZDPMP", "4vkn9UfJG59", "EJ4l65vZTGi",
    "JF0lEcaNqtW", "G0aMrWLkQEj",
}

FORGE_LINK = re.compile(r"sp-mod\.com/(?:mod|api/v0/mod)[/s]+(\d+)", re.I)
TAG_STRIP = re.compile(r"【[^】]*】|\[[^\]]*\]|（[^）]*）|\([^)]*\)")
CJK = re.compile(r"[\u4e00-\u9fff]")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9'&\-\.]*")

# 衍生版识别：汉化 / 移植 / 改进 / 重制 / 续作 / 整合
KIND_RULES = [
    ("translation", re.compile(r"汉化|中文化|中文版|简体中文|本地化|汉化预览|翻译", re.I)),
    ("port", re.compile(r"移植|反向移植|适配版|移植版|\bport(?:ed)?\b", re.I)),
    ("improved", re.compile(r"改进版|优化版|增强版|重制版|续作|魔改|整合版|修复版|合并版|兼容版|修改美化|美化版|大修|改版|remaster|revamp|overhaul", re.I)),
]

_last = 0.0


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def _sleep() -> None:
    global _last
    wait = _last + RATE - time.time()
    if wait > 0:
        time.sleep(wait)
    _last = time.time()


def post(path: str, data: dict, cookie: str = "", retries: int = 4) -> dict:
    body = urllib.parse.urlencode(data).encode()
    headers = {
        "User-Agent": UA,
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": BASE + "/",
        "Accept": "application/json, text/plain, */*",
    }
    if cookie:
        headers["Cookie"] = cookie
    last_err = None
    for attempt in range(1, retries + 1):
        _sleep()
        req = urllib.request.Request(BASE + path, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(3 * attempt)
                continue
            break
        except Exception as e:  # noqa: BLE001
            last_err = str(e)
            time.sleep(2 * attempt)
    raise RuntimeError(f"{path} 请求失败：{last_err}")


def article_detail(post_id: int, cookie: str = "") -> dict:
    return post("/api/pc/detail/article", {"post_id": post_id}, cookie).get("data") or {}


def read_json(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    tmp.replace(path)


def norm(text: str) -> str:
    s = str(text or "").lower()
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


class ForgeIndex:
    """用本地 data/mods.json 判断一条帖子是不是 sp-mod.com 已有 mod。

    匹配策略（任一命中即视为已有）：
      1. 正文/标题里出现 sp-mod.com/mod/<id>，且 id 在本地数据里；
      2. 帖子标题+摘要里出现该 mod 的“特征短语”：
         - 完整英文名（归一化后）；
         - 英文名前两个词（品牌词 + 限定词）；
         - slug 前两段；
         - 全库出现次数很少（df<=3）的英文词，或较长（len>=5）且 df<=8 的词。
    """

    GENERIC = {
        "mod", "mods", "spt", "the", "and", "for", "with", "full", "system",
        "version", "patch", "tool", "tools", "addon", "plugin", "plugins",
        "continued", "update", "updated", "new", "fix", "fixes", "pack",
    }
    # 生态/技术/泛用词：这些词出现在名字里也不代表品牌，不能拿来做“站外已有”匹配。
    # 例：帖子正文写 BepInEx、Server、CommonLib，不能因此判定为 ASBP / SVM / WTT 的搬运。
    TECH_GENERIC = {
        "bepinex", "harmony", "server", "client", "commonlib", "framework",
        "library", "module", "plugin", "loader", "patcher", "manager", "editor",
        "config", "configs", "settings", "support", "dll", "exe", "zip", "rar",
        "json", "unity", "assetbundle", "asset", "bundle", "texture", "textures",
        "model", "models", "animation", "anims", "sound", "audio", "map", "maps",
        "item", "items", "weapon", "weapons", "trader", "traders", "quest",
        "quests", "hideout", "bot", "bots", "fika", "tarkov", "escape", "from",
        "aki", "eft", "api", "sdk", "ui", "hud", "gui", "modding", "modder",
        "download", "install", "file", "files", "folder", "option", "options",
        "feature", "features", "performance", "optimization", "optimizations",
        "qol", "quality", "life", "visual", "graphics", "shader", "shaders",
        "effect", "effects", "launcher", "profile", "profiles", "save", "saves",
        "data", "database", "web", "python", "node", "net", "dotnet", "csharp",
        "java", "script", "scripts", "code", "source", "open", "free", "paid",
        "demo", "beta", "alpha", "test", "testing", "universal", "value",
        "better", "simple", "advanced", "custom", "dynamic", "smart", "fast",
        "quick", "enhanced", "improved", "realistic", "classic", "modern",
        "minimal", "lite", "core", "plus", "extended", "ultimate", "ultra",
    }

    def _generic(self, tok: str) -> bool:
        return tok in self.GENERIC or tok in self.TECH_GENERIC

    def __init__(self, mods: list[dict]):
        self.by_id: dict[int, str] = {}
        raw = []  # (label, name, slug)
        df: dict[str, int] = {}
        for m in mods:
            mid = m.get("id")
            label = m.get("name_cn") or m.get("name") or ""
            if mid is not None:
                self.by_id[int(mid)] = label
            name = m.get("name") or ""
            slug = m.get("slug") or ""
            raw.append((label, name, slug))
            for tok in set(self._tokens(name) + self._tokens(slug)):
                df[tok] = df.get(tok, 0) + 1

        # 特征短语 -> 展示名；长短语优先
        phrases: dict[str, str] = {}
        tokens: dict[str, str] = {}
        for label, name, slug in raw:
            n = norm(name)
            s = norm(slug.replace("-", " "))
            if len(n) >= 8:
                phrases.setdefault(n, label)
            nt = n.split()
            if (len(nt) >= 2 and len(" ".join(nt[:2])) >= 8
                    and not any(self._generic(t) for t in nt[:2])):
                phrases.setdefault(" ".join(nt[:2]), label)
            st = s.split()
            if (len(st) >= 2 and len(" ".join(st[:2])) >= 8
                    and not any(self._generic(t) for t in st[:2])):
                phrases.setdefault(" ".join(st[:2]), label)
            for tok in set(nt + st):
                if self._generic(tok) or tok.isdigit():
                    continue
                # 只收“罕见品牌词”：长词 df<=3，4 字母词 df<=2
                if (len(tok) >= 5 and df.get(tok, 99) <= 3) or (len(tok) == 4 and df.get(tok, 99) <= 2):
                    tokens.setdefault(tok, label)
        self.phrases = sorted(((k, v) for k, v in phrases.items() if len(k) >= 8),
                              key=lambda kv: len(kv[0]), reverse=True)
        self.tokens = tokens

        # 一次性编译成正则，避免每条帖子遍历几千个特征
        def _compile(keys: list[str]):
            if not keys:
                return None
            body = "|".join(re.escape(k) for k in sorted(keys, key=len, reverse=True))
            return re.compile(r"(?<![a-z0-9])(" + body + r")(?![a-z0-9])")

        self.phrase_map = dict(self.phrases)
        self.phrase_re = _compile([k for k, _ in self.phrases])
        self.token_map = dict(self.tokens)
        self.token_re = _compile(list(self.tokens))

    @staticmethod
    def _tokens(text: str) -> list[str]:
        return [t for t in re.split(r"[^a-z0-9]+", str(text or "").lower()) if t]

    def match_by_link(self, text: str) -> tuple[str, str] | None:
        for raw in FORGE_LINK.findall(text or ""):
            try:
                mid = int(raw)
            except ValueError:
                continue
            # 只要帖子里指向 sp-mod.com 的 mod，就说明站外已有（本地快照没有也算）
            return str(mid), self.by_id.get(mid) or f"sp-mod #{mid}"
        return None

    def _hay(self, title: str, content: str) -> str:
        clean = TAG_STRIP.sub(" ", title or "")
        return norm(clean + " " + (content or ""))

    def match_phrase(self, title: str, content: str) -> tuple[str, str] | None:
        """强匹配：出现 Forge mod 的完整名/前两词短语。命中即视为站外已有。"""
        hay = self._hay(title, content)
        if not hay:
            return None
        if self.phrase_re:
            m = self.phrase_re.search(hay)
            if m:
                key = m.group(1)
                return key, self.phrase_map.get(key, "")
        return None

    def match_token(self, title: str, content: str) -> tuple[str, str] | None:
        """弱匹配：只命中了罕见的英文品牌词（如 sentinel）。

        词相同不代表同一个 mod（同作者的新系列、同名词都会撞），只作为提示，
        不用于剔除，避免把真正的站内原创误判成搬运。
        """
        hay = self._hay(title, content)
        if not hay:
            return None
        if self.token_re:
            m = self.token_re.search(hay)
            if m:
                key = m.group(1)
                return key, self.token_map.get(key, "")
        return None

    def match_by_name(self, title: str, content: str) -> tuple[str, str] | None:
        """兼容旧调用：短语优先，其次品牌词。"""
        return self.match_phrase(title, content) or self.match_token(title, content)


def strip_html(text: str) -> str:
    s = re.sub(r"<[^>]+>", " ", text or "")
    s = html.unescape(s)
    s = re.sub(r"&nbsp;?", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


SIZE_RE = re.compile(r"([\d.]+)\s*(B|KB|MB|GB)", re.I)
SIZE_UNIT = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}


def parse_size_bytes(text: str) -> int:
    m = SIZE_RE.search(text or "")
    if not m:
        return 0
    try:
        return int(float(m.group(1)) * SIZE_UNIT[m.group(2).upper()])
    except (ValueError, KeyError):
        return 0


def normalize_title(title: str) -> tuple[str, str, str]:
    """返回（清洗后的名称, 模组版本, 展示用 SPT 版本）。

    站点标题格式不统一，版本判断交给 oddba_parse：先找 SPT 版本，再排除它们
    找模组版本（v 前缀 / 版本字样 / 末尾裸版本）。
    """
    raw = html.unescape(title or "")
    versions = op.detect_spt_versions(raw)
    core = re.sub(r"\s+", " ", TAG_STRIP.sub(" ", raw)).strip(" -–—·|")
    if not core:
        core = re.sub(r"\s+", " ", raw).strip()
    return core, op.extract_mod_version(raw, versions), op.display_spt(versions)


DETAIL_CACHE = CACHE / "oddba_detail"


def _detail(pid) -> dict | None:
    return read_json(DETAIL_CACHE / f"{pid}.json", None)


def record_versions(m: dict) -> list[str]:
    """帖子支持的 SPT 版本：优先详情缓存，其次标题/标签/摘要。"""
    d = _detail(m.get("post_id"))
    if d and d.get("versions"):
        return [str(v) for v in d["versions"]]
    return op.detect_spt_versions(
        m.get("title") or "", " ".join(m.get("tags") or []), m.get("snippet") or "")


def supports_target(m: dict, target: str) -> bool:
    versions = record_versions(m)
    if target == "4.1.x":
        return any(v.startswith("4.1") for v in versions)
    return op.supports_spt(versions, target)


def normalize_record(rec: dict) -> dict:
    """补展示字段：名称、版本、SPT 版本、附件数、总大小。"""
    versions = op.detect_spt_versions(
        rec.get("title") or "", " ".join(rec.get("tags") or []), rec.get("snippet") or "")
    name, version, spt = normalize_title(rec.get("title") or "")
    rec["display_name"] = name
    rec["version"] = version
    rec["spt_versions"] = versions
    rec["spt_version"] = spt or op.display_spt(versions)
    files = rec.get("files") or []
    rec["file_count"] = len(files)
    rec["size_bytes"] = sum(parse_size_bytes(f.get("size")) for f in files)
    if not rec.get("updated_at"):
        rec["updated_at"] = rec.get("post_date")
    return rec


def board_meta(slug: str, cookie: str) -> dict:
    d = post("/api/pc/bbs/index", {"bbs_id": slug}, cookie)
    data = d.get("data") or {}
    return {
        "slug": slug,
        "bbs_id": data.get("bbs_id"),
        "name": html.unescape(data.get("bbs_name") or slug),
    }


def board_posts(slug: str, cookie: str, max_pages: int, progress: int = 0) -> list[dict]:
    out: list[dict] = []
    page = 1
    total = None
    while True:
        d = post("/api/pc/bbs/post-list", {
            "bbs_id": slug, "page": page, "limit": 20,
            "menu_type": "latest", "need_total": 1,
        }, cookie)
        data = d.get("data") or {}
        lst = data.get("list") or []
        if total is None:
            total = data.get("total")
        if not lst:
            break
        out.extend(lst)
        if progress:
            log(f"  板块 {slug} 第 {page} 页：{len(lst)} 条（累计 {len(out)}/{total or '?'}）")
        page += 1
        if max_pages and page > max_pages:
            break
        if total and len(out) >= int(total):
            break
    return out


def classify_kind(title: str, content: str = "") -> str:
    """识别帖子是不是站外 mod 的汉化 / 移植 / 改进版（标题优先，其次看正文摘要）。"""
    text = f"{title or ''} {content or ''}"
    for kind, rx in KIND_RULES:
        if rx.search(text):
            return kind
    return "original"


def _file_items(raw) -> list[dict]:
    """列表接口给数组，详情接口给 {open:[...], hidden:[...]}，统一成数组。"""
    if isinstance(raw, list):
        return [x for x in raw if isinstance(x, dict)]
    if isinstance(raw, dict):
        out = []
        for v in raw.values():
            if isinstance(v, list):
                out.extend(x for x in v if isinstance(x, dict))
        return out
    return []


def parse_files(item: dict) -> list[dict]:
    out = []
    for f in _file_items(item.get("post_file")):
        link = f.get("link") or ""
        out.append({
            "name": f.get("name"),
            "ext": f.get("ext"),
            "size": f.get("size"),
            "downloads": f.get("download_times"),
            "link": BASE + link if link.startswith("/") else link,
            "need_login": bool(f.get("hide")),
        })
    return out


def parse_netdisk(item: dict) -> list[dict]:
    return [{
        "name": f.get("name") or f.get("title"),
        "link": f.get("link") or f.get("url"),
        "code": f.get("code") or f.get("pwd"),
    } for f in _file_items(item.get("netdisk_files"))]


DOWNLOAD_HINT = re.compile(
    r"(pan\.baidu\.com|aliyundrive|lanzou|123pan|夸克|迅雷|mega\.nz|mediafire)", re.I
)


def enrich_from_detail(rec: dict, detail: dict) -> None:
    """列表没给附件时，用详情接口补齐文件、网盘、金币、可见性和正文摘要。"""
    files = parse_files(detail)
    netdisk = parse_netdisk(detail)
    if files:
        rec["files"] = files
    if netdisk:
        rec["netdisk"] = netdisk
    content = strip_html(detail.get("content") or "")
    if content and len(content) > len(rec.get("snippet") or ""):
        rec["snippet"] = content[:400]
    price = float(detail.get("power_price") or 0)
    if price:
        rec["coins"] = price
    if not detail.get("has_access", True):
        rec["need_login"] = True
    rec["has_download"] = bool(rec["files"] or rec["netdisk"]) or bool(
        DOWNLOAD_HINT.search(rec.get("snippet") or "")
    )


def to_record(item: dict, board: dict) -> dict:
    files = parse_files(item)
    netdisk = parse_netdisk(item)
    tags = [t.get("name") for t in (item.get("tag_list") or []) if t.get("name")]
    price = float(item.get("power_price") or 0)
    snippet = strip_html(item.get("content") or "")[:400]
    links = op.extract_links(item.get("content") or "")
    has_download = (bool(files or netdisk or links)
                    or bool(DOWNLOAD_HINT.search(snippet))
                    or op.has_download_hint(snippet))
    rec = {
        "post_id": item.get("post_id"),
        "title": html.unescape(item.get("title_text") or strip_html(item.get("title") or "")),
        "kind": classify_kind(item.get("title_text") or item.get("title") or "", snippet),
        "url": BASE + (item.get("post_link") or ""),
        "board": board["name"],
        "board_slug": board["slug"],
        "author": html.unescape(item.get("nickname_text") or strip_html(item.get("nickname") or "")),
        "author_id": item.get("author_id"),
        "post_date": item.get("post_date"),
        "updated_at": item.get("last_comment_at") or item.get("post_date"),
        "views": item.get("view_number"),
        "comments": item.get("comment_count"),
        "likes": item.get("like_number"),
        "collects": item.get("collect_number"),
        "tags": tags,
        "files": files,
        "netdisk": netdisk,
        "links": links,
        "coins": price,
        "need_login": bool(not item.get("has_access", True) or price > 0),
        "has_download": has_download,
        "snippet": snippet,
        "cover": item.get("cover") or item.get("card_cover") or "",
    }
    return normalize_record(rec)


def main() -> None:
    ap = argparse.ArgumentParser(description="抓取 ODDBA 站内 mod，剔除 sp-mod.com 已有")
    ap.add_argument("--only", default="", help="只抓指定板块，逗号分隔 slug")
    ap.add_argument("--pages", type=int, default=0, help="每个板块最多抓几页（0=全部）")
    ap.add_argument("--include-reposts", action="store_true", help="保留 sp-mod 已有的原名搬运")
    ap.add_argument("--keep-no-download", action="store_true", help="连没有附件/网盘的讨论帖也保留")
    ap.add_argument("--all-boards", action="store_true", help="连水吧/疑难解答等纯讨论板块也抓（很慢）")
    ap.add_argument("--detail-max", type=int, default=1500, help="补查详情的最大次数（0=不补查）")
    ap.add_argument("--cookie", default="", help="直接给 Cookie 字符串（也可用 --cookie-file）")
    ap.add_argument("--normalize-only", action="store_true", help="不抓取，只整理已有的 data/oddba_mods.json")
    ap.add_argument("--filter-41", action="store_true", help="只保留支持 SPT 4.1.x 的 mod，并写入简介")
    ap.add_argument("--filter-spt", default="", help="只保留支持指定 SPT 版本的 mod（如 4.1.6），并写入简介")
    ap.add_argument("--input", default=str(DATA / "oddba_mods.json"), help="整理/筛选模式的输入文件")
    ap.add_argument("--out", default=str(DATA / "oddba_mods.json"), help="抓取/筛选结果输出文件")
    ap.add_argument("--cookie-file", default="", help="Cookie 文件路径（可选）")
    ap.add_argument("--list-boards", action="store_true", help="只打印板块清单")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if args.normalize_only:
        in_path, out_path = Path(args.input), Path(args.out)
        payload = read_json(in_path, None)
        if not payload:
            print(f"没有可整理的数据：{in_path}"); return
        mods = [normalize_record(m) for m in (payload.get("mods") or [])]
        payload["mods"] = mods
        write_json(out_path, payload)
        nover = sum(1 for m in mods if not m.get("version"))
        nospt = sum(1 for m in mods if not m.get("spt_version"))
        zero = sum(1 for m in mods if not m.get("file_count"))
        total = sum(m.get("size_bytes") or 0 for m in mods)
        print(f"已整理 {len(mods)} 条：无版本 {nover}，无 SPT 版本 {nospt}，"
              f"无附件 {zero}，附件总大小 {total / (1024 ** 3):.1f} GB")
        return

    target = args.filter_spt or ("4.1.x" if args.filter_41 else "")
    if target:
        in_path, out_path = Path(args.input), Path(args.out)
        payload = read_json(in_path, None)
        if not payload:
            print(f"没有可筛选的数据：{in_path}")
            return
        write_json(CACHE / "oddba_all.json", payload)  # 每次筛选前保存一份全量
        kept, dropped = [], []
        for m in payload.get("mods") or []:
            if not supports_target(m, target):
                dropped.append(m)
                continue
            versions = record_versions(m)
            m["versions"] = versions
            m["spt_version"] = op.display_spt(versions) or target
            d = _detail(m.get("post_id")) or {}
            if d.get("mod_version") and not m.get("version"):
                m["version"] = d["mod_version"]
            if d.get("summary") and not m.get("summary"):
                m["summary"] = d["summary"]
            if d.get("files"):
                raw = d["files"]
                if isinstance(raw, dict) and raw.get("hide"):
                    m["hide_files"] = raw.get("hide") or []
            if d.get("links"):
                m["links"] = d.get("links")
            coins = float(d.get("coins") or m.get("coins") or 0)
            if coins > 0:
                m["paid"] = bool(d.get("has_access", True))
            if not m.get("summary"):
                m["summary"] = (m.get("snippet") or "").strip()[:130]
            m["supports_spt"] = target
            kept.append(m)
        counts: dict[str, int] = {}
        for m in kept:
            slug = m.get("board_slug") or ""
            counts[slug] = counts.get(slug, 0) + 1
        for b in payload.get("boards") or []:
            b["kept"] = counts.get(b.get("slug"), 0)
        payload["mods"] = kept
        stats = payload.get("stats") or {}
        stats.update({"target": target, "kept_spt": len(kept), "dropped_not_spt": len(dropped)})
        if target not in ("4.1.x",):
            exact = sum(1 for m in kept if target in (m.get("versions") or []))
            stats.update({"kept_exact": exact, "kept_generic": len(kept) - exact})
        if target == "4.1.x":
            stats.update({"kept_41": len(kept), "dropped_not41": len(dropped)})
        payload["stats"] = stats
        payload["note"] = f"仅保留支持 SPT {target} 的站内 mod，含中文简介"
        write_json(out_path, payload)
        write_json(CACHE / "oddba_not41.json", {"target": target, "count": len(dropped), "items": dropped})
        print(f"筛选完成（SPT {target}）：保留 {len(kept)} 条，剔除 {len(dropped)} 条")
        return

    if args.list_boards:
        for slug, name in MOD_BOARDS:
            print(f"{slug}\t{name}")
        return

    boards = MOD_BOARDS
    if not args.all_boards:
        boards = [(s, n) for s, n in boards if s not in DEFAULT_SKIP]
    if args.only:
        wanted = {s.strip() for s in args.only.split(",") if s.strip()}
        boards = [(s, n) for s, n in MOD_BOARDS if s in wanted]
        if not boards:
            print("--only 里没有匹配的板块 slug"); sys.exit(1)

    cookie = (args.cookie or "").strip()
    if args.cookie_file:
        try:
            cookie = Path(args.cookie_file).read_text(encoding="utf-8").strip()
        except OSError as e:
            print(f"读取 Cookie 失败：{e}"); sys.exit(1)

    forge_mods = (read_json(DATA / "mods.json", {}) or {}).get("mods") or []
    index = ForgeIndex(forge_mods)
    log(f"本地 Forge 数据：{len(forge_mods)} 个 mod，用于判重")

    kept: list[dict] = []
    excluded: list[dict] = []
    board_stats: list[dict] = []
    seen: set[int] = set()
    detail_calls = 0

    for slug, name in boards:
        try:
            meta = board_meta(slug, cookie)
        except Exception as e:  # noqa: BLE001
            log(f"板块 {name}（{slug}）信息失败：{e}")
            continue
        board = {"slug": slug, "name": meta.get("name") or name, "bbs_id": meta.get("bbs_id")}
        log(f"抓取板块：{board['name']}（{slug}）")
        try:
            items = board_posts(slug, cookie, args.pages, progress=0 if args.quiet else 1)
        except Exception as e:  # noqa: BLE001
            log(f"板块 {board['name']} 列表失败：{e}")
            continue

        sub_kept = sub_excl = sub_deriv = sub_nodl = 0
        for item in items:
            pid = item.get("post_id")
            if not pid or pid in seen:
                continue
            seen.add(pid)
            rec = to_record(item, board)
            # 皮肤/资源/作者专区：列表常不带附件，补查详情（有上限，避免拖太久）
            if (not rec["has_download"] and slug in DETAIL_BOARDS
                    and args.detail_max and detail_calls < args.detail_max):
                try:
                    enrich_from_detail(rec, article_detail(pid, cookie))
                    detail_calls += 1
                except Exception:  # noqa: BLE001
                    pass
            hit = index.match_by_link(rec["snippet"] + " " + rec["title"])
            if not hit:
                hit = index.match_phrase(rec["title"], rec["snippet"])
            if hit:
                rec["forge_match"] = {"key": hit[0], "name": hit[1]}
            else:
                soft = index.match_token(rec["title"], rec["snippet"])
                if soft:
                    rec["forge_hint"] = {"key": soft[0], "name": soft[1]}
            # 交流区/疑难区大量纯讨论帖没有附件，默认丢弃（--keep-no-download 可保留）。
            # 金币/登录可见帖在列表里看不到附件（hide），保留它们，交给详情与筛选判断。
            if not rec["has_download"] and not args.keep_no_download:
                if not (rec.get("coins") or rec.get("need_login")):
                    sub_nodl += 1
                    continue
            # 汉化/移植/改进/重制/续作属于站内衍生内容，保留；只剔除“原名搬运”
            if rec["kind"] != "original":
                kept.append(rec)
                sub_kept += 1
                sub_deriv += 1
            elif hit:
                if args.include_reposts:
                    rec["is_repost"] = True
                    kept.append(rec)
                    sub_kept += 1
                else:
                    excluded.append(rec)
                    sub_excl += 1
            else:
                kept.append(rec)
                sub_kept += 1

        board_stats.append({
            "slug": slug, "name": board["name"], "posts": len(items),
            "kept": sub_kept, "kept_derivative": sub_deriv,
            "excluded_forge": sub_excl, "dropped_no_download": sub_nodl,
        })
        log(f"  完成：{len(items)} 条，保留 {sub_kept}（衍生版 {sub_deriv}），"
            f"剔除原名搬运 {sub_excl}，无附件跳过 {sub_nodl}")

    kept.sort(key=lambda r: (r.get("updated_at") or ""), reverse=True)
    payload = {
        "source": BASE,
        "snapshot": datetime.now(timezone.utc).isoformat(),
        "note": "站内发布的 mod；保留汉化/移植/改进等衍生版，只剔除与 sp-mod.com 同名的原名搬运",
        "stats": {
            "posts": len(kept) + len(excluded),
            "kept": len(kept),
            "kept_derivative": sum(1 for r in kept if r.get("kind") != "original"),
            "excluded_forge": len(excluded),
            "dropped_no_download": sum(b.get("dropped_no_download", 0) for b in board_stats),
            "detail_calls": detail_calls,
        },
        "boards": board_stats,
        "mods": kept,
    }
    out_path = Path(args.out)
    write_json(out_path, payload)
    write_json(CACHE / "oddba_excluded.json", {
        "snapshot": payload["snapshot"],
        "count": len(excluded),
        "items": excluded,
    })
    write_json(CACHE / "oddba_boards.json", board_stats)

    log(f"已生成 {out_path}：站内 mod {len(kept)} 个，剔除原名搬运 {len(excluded)} 个，补查详情 {detail_calls} 次")
    if excluded[:3]:
        log("剔除示例：" + "；".join(r["title"][:30] for r in excluded[:3]))


if __name__ == "__main__":
    main()
