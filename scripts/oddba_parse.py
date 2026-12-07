# -*- coding: utf-8 -*-
"""ODDBA 帖子文本解析：SPT 版本、模组版本、下载线索。

站点文章格式不统一：SPT 版本可能写在标题方括号、帖子标签、正文标签块
（如 `<code>#4.1.6</code>`）或“适用版本：SPT 4.1.6”这种句子里；模组版本
可能写成 `v1.2.3`、`版本 1.2.3`，也可能只在标题末尾裸写 `1.2.3`。
这里只做文本归一与提取，不发请求、不写文件。
"""
from __future__ import annotations

import html
import re
from urllib.parse import urlparse

_FULLWIDTH = str.maketrans("０１２３４５６７８９．：（）　", "0123456789.:() ")


def norm(text: str) -> str:
    """去 HTML 实体、全角转半角、合并空白。"""
    s = html.unescape(str(text or "")).translate(_FULLWIDTH)
    return re.sub(r"\s+", " ", s).strip()


SPT_RE = re.compile(r"(?<![\d.])([345])\.(\d+)(?:\.(\d+))?(?:\s*BE)?(?![\d])", re.I)
SPT_X_RE = re.compile(r"(?<![\d.])([345])\.[xX](?![\w])", re.I)
_GENERIC = {"3": "3.x", "4": "4.1.x", "5": "5.0"}


def detect_spt_versions(*texts: str) -> list[str]:
    """提取 3.x / 4.0 / 4.1.patch / 4.1.x / 5.0，返回排序后的去重列表。"""
    text = norm(" ".join(str(t or "") for t in texts))
    out: set[str] = set()
    for m in SPT_X_RE.finditer(text):
        out.add(_GENERIC[m.group(1)])
    for m in SPT_RE.finditer(text):
        major, minor, patch = m.group(1), m.group(2), m.group(3)
        if major == "4" and minor == "1":
            out.add(f"4.1.{patch}" if patch else "4.1.x")
        elif major == "4" and minor == "0":
            out.add("4.0")
        elif major == "5":
            out.add("5.0")
        elif major == "3":
            out.add("3.x")
    return sorted(out)


def supports_spt(versions, target: str = "4.1.6") -> bool:
    """判断版本列表是否支持目标 SPT；`4.1.x`/`4.1` 视为兼容任意 4.1 小版本。"""
    vs = {str(v) for v in (versions or [])}
    if target in vs:
        return True
    head = ".".join(str(target).split(".")[:2])
    return f"{head}.x" in vs or head in vs


def _spt_forbidden(text: str) -> set[str]:
    """文本里所有 SPT 版本片段，避免把它们误当成模组版本。"""
    s = norm(text)
    banned = set()
    for m in SPT_RE.finditer(s):
        banned.add(m.group(0).strip())
        banned.add(m.group(0).strip().lower())
    for m in SPT_X_RE.finditer(s):
        banned.add(m.group(0))
    banned.update({"4.1", "4.1.x", "5.0", "4.0", "3.x"})
    return banned


_VERSION_TOKEN = r"(\d+(?:\.\d+){0,3})"
_PREFIX_RE = re.compile(r"(?<![A-Za-z0-9.])[vV][\s.]?" + _VERSION_TOKEN + r"(?![\w.])")
_WORD_RE = re.compile(
    r"(?:版本|ver(?:sion)?|ver\.)\s*(?:更新|升级)?\s*[:：]?\s*" + _VERSION_TOKEN, re.I)
_UPDATE_RE = re.compile(
    r"(?:更新到|更新至|更新为|升级到|升级至|版本更新)\s*[vV]?" + _VERSION_TOKEN, re.I)
_BARE_RE = re.compile(r"(?<![A-Za-z0-9.])(\d+\.\d+(?:\.\d+){0,3})(?![\w.])")
_SIZE_RE = re.compile(r"(?:B|KB|MB|GB)\b", re.I)


def _clean_version(token: str) -> str:
    return token.strip().strip(".").rstrip(".")


def extract_mod_version(text: str, spt_versions=None) -> str:
    """从标题里取模组自身版本，返回 `vX.Y[.Z]`；取不到返回空串。"""
    s = norm(text)
    banned = _spt_forbidden(s)
    for v in (spt_versions or []):
        banned.add(str(v))
    # 1) v 前缀最可靠
    for m in _PREFIX_RE.finditer(s):
        token = _clean_version(m.group(1))
        if token and token not in banned and len(token.split(".")) <= 4:
            return "v" + token
    # 2) “版本：1.2.3”“版本更新 2.2.6”
    for m in _WORD_RE.finditer(s):
        token = _clean_version(m.group(1))
        if token and token not in banned:
            return "v" + token
    # 3) “更新到 2.2.6”
    for m in _UPDATE_RE.finditer(s):
        token = _clean_version(m.group(1))
        if token and token not in banned:
            return "v" + token
    # 4) 裸版本：排除 SPT 版本、大小、日期
    for m in _BARE_RE.finditer(s):
        token = _clean_version(m.group(1))
        if not token or token in banned:
            continue
        head = token.split(".")[:2]
        if ".".join(head) in {"4.1", "5.0", "4.0"}:
            continue
        tail = s[m.end():m.end() + 3].strip().upper()
        if tail.startswith(("KB", "MB", "GB")):
            continue
        if re.match(r"^\d{4}$", token.split(".")[0]):
            continue
        return "v" + token
    return ""


_SPT_DISPLAY_ORDER = ("4.1.6", "4.1.5", "4.1.4", "4.1.3", "4.1.2", "4.1.1", "4.1.0")


def display_spt(versions) -> str:
    """展示用 SPT 版本：优先具体 4.1.x，其次 4.1.x 泛称。"""
    vs = {str(v) for v in (versions or [])}
    for v in _SPT_DISPLAY_ORDER:
        if v in vs:
            return v
    if "4.1.x" in vs or "4.1" in vs:
        return "4.1.x"
    for v in sorted(vs):
        if v.startswith("4.1"):
            return v
    return ""


_LINK_HOST_RE = re.compile(
    r"(pan\.baidu\.com|aliyundrive|alipan|lanzou[a-z]*|lanzn\.com|123pan|123684|"
    r"quark|pan\.xunlei|xunlei|cloud\.189|189\.cn|caiyun|weiyun|115\.com|mega\.nz|"
    r"mediafire|drive\.google|dropbox|gitee\.com|github\.com|gitlab|ctfile|545c\.com|"
    r"蓝奏|夸克|百度网盘|迅雷|阿里云盘|天翼云盘|123云盘|微云)",
    re.I,
)
_URL_RE = re.compile(r"https?://[^\s<>\"'）)】\]]+", re.I)
_HREF_RE = re.compile(r"href=[\"']([^\"']+)[\"']", re.I)
_FILE_LINK_RE = re.compile(r"/file/post/\d+")


def extract_links(text: str, limit: int = 12) -> list[dict]:
    """从正文 HTML/文本里提取下载相关链接（含本站附件链接）。"""
    raw = norm(text)
    urls = set(_HREF_RE.findall(raw))
    urls.update(_URL_RE.findall(re.sub(r"<[^>]+>", " ", raw)))
    out: list[dict] = []
    seen: set[str] = set()
    for u in urls:
        u = html.unescape(u).strip().rstrip(".,;，。；")
        if not u.lower().startswith("http"):
            continue
        if u in seen:
            continue
        seen.add(u)
        if "sns.oddba.cn" in u and not _FILE_LINK_RE.search(u):
            continue
        out.append({"url": u, "host": urlparse(u).netloc.lower()})
        if len(out) >= limit:
            break
    return out


def has_download_hint(text: str) -> bool:
    """正文里是否出现网盘/附件/下载入口的迹象。"""
    s = norm(re.sub(r"<[^>]+>", " ", str(text or "")))
    if _LINK_HOST_RE.search(s):
        return True
    if _FILE_LINK_RE.search(s):
        return True
    return bool(re.search(r"(下载地址|网盘地址|附件下载|回复可见|登录可见|提取码|下载链接)", s))
