#!/usr/bin/env python3
"""合并抓取数据、中文结果和冲突声明，生成 data/mods.json。"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / "cache"

NEG = re.compile(
    r"(incompatib|not compatible|conflict|do not use|don't use|dont use|must not|cannot be used|"
    r"breaks|break with|crash|exception spam|不兼容|冲突|不要与|不要和|不能与|不能和|会导致|会破坏)",
    re.I,
)
POS = re.compile(
    r"(no currently known conflicts|no known conflicts|no conflicts|compatible with|works with|"
    r"recommend|recommended|i recommend|建议|兼容)",
    re.I,
)
NOISE = re.compile(
    r"(report(ing)?\s+(on\s+)?(mod\s+)?incompat|bug report|feel free|contact me|"
    r"discord|github issue|support me|ko-fi|keybinds?|key binds?|avoid conflicts|"
    r"development tool|do not leave|if you found|if you encounter|let me know|"
    r"remove mods one by one|there could be a mod conflict|not planning|"
    r"compatibility with mods|mods can conflict with each other|very rare occasions|"
    r"didn’t load|didn't load)",
    re.I,
)
NOTE_CONFLICT = re.compile(
    r"(incompatible|not compatible|do not use|don't use|conflict with|"
    r"不兼容|不要与|不要和|不能与|不能和)",
    re.I,
)
NEG_CONFLICT = re.compile(
    r"(don[’']?t|doesn[’']?t|do not|does not|not)\s+conflict|no conflicts?|not necessarily incompatible",
    re.I,
)
STRONG = re.compile(
    r"(incompatible|not compatible|conflicts?\s+with|conflicting\s+with|do not use|"
    r"不要与|不要和|不能与|不能和|不兼容|冲突)",
    re.I,
)
GENERIC = {
    "mod", "mods", "plugin", "plugins", "addon", "addons", "server", "client",
    "bots", "bot", "items", "item", "gear", "weapons", "weapon", "quest", "quests",
    "trader", "traders", "map", "maps", "ui", "api",
}

BLOCK_PAIRS = {
    (1232, 3135),   # Lotus 原文说的是 SPT Realism Mod，不是 Realism Common Lib
    (2860, 3149),   # 原文是 limited but tested compatibility，不是冲突
    (2888, 3082),   # 原文只是泛指其他 HUD/任务 mod
    (3002, 3490),   # 原文没有声明冲突
    (3169, 3368),   # 原文说的是 Classic/Old Tushonka Movement，不是 Tushonka-800
    (3368, 3455),
    (3368, 3471),
    (3368, 3509),
}

SEED_PAIRS = [
    ("ORBIT 3.0", "Looting Bots"),
    ("ORBIT 3.0", "Questing Bots"),
    ("HollywoodFX", "Amands's Graphics"),
    ("Continuous Healing", "Better Meds Revised"),
    ("Keys In Loot", "KeyHunter"),
    ("All Quests Checkmarks", "MoreCheckmarks"),
    ("SAIN", "Better Spawns Plus"),
    ("SAIN", "No Bush ESP"),
    ("SAIN", "No Grenade ESP"),
    ("SAIN", "No AI ESP"),
    ("SAIN", "No Boss PMCs"),
    ("SAIN", "Separate Hostility"),
    ("Lotus", "Server Value Modifier"),
    ("Lotus", "SPT Realism Mod"),
    ("Lotus", "Kalashnikov Enhanced Modding"),
    ("Croupier - loadout generator + flea quicksell", "bluehead's AIO Trader"),
    ("Dynamic Maps", "DynamicMaps Extended"),
]

# 手工指定说明的冲突对（键与 SEED_PAIRS 的英文名一致；note 会同时写进两边的 conflicts）
SEED_NOTES = {
    ("Dynamic Maps", "DynamicMaps Extended"):
        "客户端插件元数据声明两者不兼容",
}


def load(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def norm(text: str) -> str:
    s = str(text or "").lower()
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    s = re.sub(r"\b(the|a|an|mod|mods|plugin|plugins|addon|addons)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def strip_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def enrich_metrics(mods: list[dict]) -> int:
    """从 cache/mods/<id>.json 补收藏、推荐和发布时间，供前端排序使用。"""
    fields = {
        "favourites": "favourites_count",
        "endorsements": "endorsements_count",
        "created_at": "created_at",
        "published_at": "published_at",
        "updated_at": "updated_at",
        "profile_notice": "shows_profile_binding_notice",
    }
    filled = 0
    for m in mods:
        mid = int(m["id"])
        obj = load(CACHE / "mods" / f"{mid}.json", None)
        meta = (obj or {}).get("mod") or {}
        if not meta:
            continue
        for dst, src in fields.items():
            if meta.get(src) is not None:
                m[dst] = meta[src]
        filled += 1
    return filled


def merge_cn(mods: list[dict]) -> tuple[dict, list[str]]:
    cn = {}
    missing_files = []
    files = sorted(DATA.glob("cn_batch_*.json"))
    if not files:
        missing_files.append("未找到 data/cn_batch_*.json")
    for path in files:
        data = path.read_bytes()
        raw = ""
        for enc in ("utf-8-sig", "utf-16", "gb18030"):
            try:
                raw = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if not raw:
            raw = data.decode("utf-8", errors="replace")
        try:
            obj = json.loads(strip_fences(raw))
        except json.JSONDecodeError as e:
            missing_files.append(f"{path.name} 解析失败：{e}")
            continue
        if isinstance(obj, dict):
            items = obj.get("items") or obj.get("data") or obj.get("mods") or obj.get("results")
            if isinstance(items, dict):
                items = list(items.values())
        else:
            items = obj
        if not isinstance(items, list):
            missing_files.append(f"{path.name} 不是数组")
            continue
        for it in items:
            if not isinstance(it, dict):
                continue
            try:
                mid = int(it.get("id"))
            except (TypeError, ValueError):
                continue
            name_cn = str(it.get("name_cn") or "").strip()
            summary = str(it.get("summary_cn") or "").strip()
            if name_cn:
                cn[mid] = {"name_cn": name_cn, "summary_cn": summary}
    return cn, missing_files


class AliasMatcher:
    def __init__(self, mods: list[dict]):
        mapping: dict[str, set[int]] = {}
        for m in mods:
            mid = int(m["id"])
            names = {m.get("name") or "", m.get("slug") or ""}
            base = re.split(r"\s*[-–—:]\s*", m.get("name") or "")
            if len(base) > 1:
                names.add(base[0])
            for name in names:
                n = norm(name)
                if len(n) < 4 or n in GENERIC:
                    continue
                mapping.setdefault(n, set()).add(mid)
        self.map = mapping
        keys = sorted(mapping.keys(), key=len, reverse=True)
        if keys:
            self.pattern = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(k) for k in keys) + r")(?![a-z0-9])")
        else:
            self.pattern = None

    def find(self, window: str, self_id: int) -> set[int]:
        return {mid for _, _, mid in self.spans(window) if mid != self_id}

    def spans(self, window: str) -> list[tuple[int, int, int]]:
        if not self.pattern:
            return []
        low = " " + norm(window) + " "
        out = []
        for m in self.pattern.finditer(low):
            for mid in self.map.get(m.group(1), ()):
                out.append((m.start(), m.end(), mid))
        return out


HEADINGS = {
    "mod conflicts", "mod conflict", "conflicts", "conflict",
    "incompatibilities", "incompatibility", "incompatible mods",
    "compatibility", "known issues", "notes", "important",
}


def split_segments(text: str):
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        for part in re.split(r"(?<=[.!?])\s+", line):
            part = part.strip(" -–—:：")
            if part:
                yield part


def extract_conflicts(mods: list[dict], descs: dict[str, str]) -> tuple[dict[int, dict[int, str]], dict[int, list[str]], dict[int, list[str]]]:
    matcher = AliasMatcher(mods)
    by_id = {int(m["id"]): m for m in mods}
    conflicts: dict[int, dict[int, str]] = {int(m["id"]): {} for m in mods}
    notes: dict[int, list[str]] = {int(m["id"]): [] for m in mods}
    debug: dict[int, list[str]] = {}
    for m in mods:
        mid = int(m["id"])
        text = descs.get(str(mid), "") or ""
        if not text:
            continue
        snippets = []
        segments = list(split_segments(text))
        for idx, seg in enumerate(segments):
            low = seg.lower()
            if "no currently known conflicts" in low or "no known conflicts" in low:
                continue
            if low.strip(" :：") in HEADINGS:
                continue
            if NOISE.search(seg) or NEG_CONFLICT.search(seg):
                continue
            if not NEG.search(seg):
                continue
            # 同时出现 Compatible mods / Incompatible mods 时，只取 Incompatible 之后的部分
            if re.search(r"compatible mods?\s*:", low) and re.search(r"incompatible mods?\s*:", low):
                cut = re.search(r"incompatible mods?\s*:", low)
                if cut:
                    seg = seg[cut.end():]
            search_text = seg
            # “NOT Compatible” 这种短标题，名字通常在下一行
            if len(seg) < 40 and not matcher.find(seg, mid):
                extra = []
                for nxt in segments[idx + 1:idx + 3]:
                    if len(nxt) > 120:
                        break
                    extra.append(nxt)
                    if matcher.find(" ".join(extra), mid):
                        break
                if extra:
                    search_text = seg + " " + " ".join(extra)
            strong_positions = [m.start() for m in STRONG.finditer(search_text)]
            spans = matcher.spans(search_text)
            ids = {
                cid for s, e, cid in spans
                if cid != mid and any(abs(s - p) <= 120 or abs(e - p) <= 120 for p in strong_positions)
            }
            for cid in ids:
                if cid in conflicts[mid]:
                    continue
                other = by_id.get(cid)
                if not other:
                    continue
                conflicts[mid][cid] = f"说明中提到与 {other.get('name_cn') or other.get('name')} 有兼容性问题"
            if not ids:
                note = re.sub(r"\s+", " ", seg).strip(" -–—:：")
                if re.match(r"^(A|Q)\s*:", note):
                    continue
                has_mod = re.search(r"\bmods?\b|plugins?|addons?", note, re.I)
                generic = re.search(r"\b(another|other|any)\b.{0,50}\bmods?\b|\bmods? that\b", note, re.I)
                proper_mod = re.search(r"\b(?:[A-Z][\w'’\-]+\s+){1,3}(?:Mod|Bots?|Trader|Framework)\b", note)
                if NOTE_CONFLICT.search(note) and has_mod and (generic or proper_mod) and len(note) >= 25 and len(note.split()) >= 4:
                    note = note[:180]
                    if note and not any(note == n for n in notes[mid]):
                        notes[mid].append(note)
            if search_text not in snippets:
                snippets.append(search_text[:240])
        if snippets:
            debug[mid] = snippets[:6]
    return conflicts, notes, debug


def add_pair(conflicts: dict[int, dict[int, str]], a: int, b: int, note_a: str, note_b: str) -> None:
    if a == b:
        return
    conflicts[a].setdefault(b, note_a)
    conflicts[b].setdefault(a, note_b)


def apply_seeds(mods: list[dict], conflicts: dict[int, dict[int, str]]) -> None:
    def find_seed(name: str) -> int | None:
        n = norm(name)
        candidates = []
        for m in mods:
            key = norm(m.get("name") or "")
            if key == n or key.startswith(n + " ") or n.startswith(key + " "):
                candidates.append(m)
        if not candidates:
            return None
        candidates.sort(key=lambda m: (norm(m.get("name") or "") != n, -(m.get("downloads") or 0)))
        return int(candidates[0]["id"])

    seeded = set()
    for left, right in SEED_PAIRS:
        a = find_seed(left)
        b = find_seed(right)
        if not a or not b:
            continue
        a_name = next((m.get("name") for m in mods if int(m["id"]) == a), left)
        b_name = next((m.get("name") for m in mods if int(m["id"]) == b), right)
        note = SEED_NOTES.get((left, right))
        if note:
            add_pair(conflicts, a, b, note, note)
        else:
            add_pair(conflicts, a, b, f"作者说明中与 {b_name} 不兼容", f"作者说明中与 {a_name} 不兼容")
        seeded.add((a, b))
        seeded.add((b, a))
    # 如果两个 mod 有前置关系，不把这对当作冲突
    dep_pairs = set()
    for m in mods:
        mid = int(m["id"])
        for info in (m.get("deps") or {}).values():
            for d in info.get("dep_ids") or []:
                dep_pairs.add((mid, int(d)))
                dep_pairs.add((int(d), mid))
    for mid, items in list(conflicts.items()):
        for cid in list(items.keys()):
            if (mid, cid) in dep_pairs and (mid, cid) not in seeded:
                items.pop(cid, None)


def main() -> None:
    raw = load(DATA / "mods_raw.json", None)
    if not raw:
        print("缺少 data/mods_raw.json，先运行 scripts/fetch_data.py")
        return
    descs = load(DATA / "descriptions.json", {}) or {}
    mods = raw.get("mods") or []
    cn, problems = merge_cn(mods)
    for p in problems:
        print("中文数据：", p)
    conflicts, notes, debug = extract_conflicts(mods, descs)
    apply_seeds(mods, conflicts)
    enrich_metrics(mods)
    by_id = {int(m["id"]): m for m in mods}
    for a, b in BLOCK_PAIRS:
        conflicts.get(a, {}).pop(b, None)
        conflicts.get(b, {}).pop(a, None)
    for a, items in list(conflicts.items()):
        for b, note in list(items.items()):
            if a == b:
                continue
            other = by_id.get(a)
            label = (other.get("name_cn") or other.get("name")) if other else str(a)
            conflicts.setdefault(b, {}).setdefault(a, f"由 {label} 的说明声明")
    missing_cn = 0
    for m in mods:
        mid = int(m["id"])
        meta = cn.get(mid)
        if meta:
            m["name_cn"] = meta["name_cn"]
            m["summary_cn"] = meta["summary_cn"] or m.get("teaser") or ""
            if not m["summary_cn"]:
                m["summary_cn"] = "作者未提供说明。"
        else:
            missing_cn += 1
            m["name_cn"] = m.get("name") or ""
            m["summary_cn"] = m.get("teaser") or "作者未提供说明。"
        items = []
        for cid, note in conflicts.get(mid, {}).items():
            other = by_id.get(cid)
            if not other:
                continue
            items.append({
                "id": cid,
                "name": other.get("name_cn") or other.get("name") or str(cid),
                "note": note,
            })
        items.sort(key=lambda x: x["name"])
        m["conflicts"] = items
        m["notes"] = notes.get(mid, [])[:3]
    payload = {
        "snapshot": raw.get("snapshot"),
        "count": len(mods),
        "source": "https://sp-mod.com",
        "mods": mods,
    }
    out = DATA / "mods.json"
    tmp = out.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    tmp.replace(out)
    with open(CACHE / "conflicts_debug.json", "w", encoding="utf-8") as f:
        json.dump(debug, f, ensure_ascii=False, indent=1)
    conflict_pairs = sum(len(v) for v in conflicts.values()) // 2
    print(f"已生成 {out}：{len(mods)} 个 mod，{conflict_pairs} 对冲突，{len(cn)} 个有中文，{missing_cn} 个缺中文")


if __name__ == "__main__":
    main()
