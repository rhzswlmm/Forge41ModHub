#!/usr/bin/env python3
"""根据抓取结果生成用于手动跑小模型的中文整理提示词。

输出：
  prompts/cn_batch_1.txt ... 3
  prompts/README.txt
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "prompts"
BATCHES = 8


def load(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


SKIP_PARTS = (
    "installation", "how to install", "uninstall", "credits", "support me", "ko-fi",
    "demonstration video", "report issue", "github issue", "discord", "changelog",
    "known issues", "special thanks", "stepping back", "personal life",
)


def clean(text: str, limit: int) -> str:
    if not text:
        return ""
    text = re.sub(r"https?://\S+", "", str(text))
    text = re.sub(r"[ \t]+", " ", text)
    parts = [p.strip() for p in re.split(r"\n+|(?<=[.!?])\s{2,}", text) if p.strip()]
    good = []
    for part in parts:
        low = part.lower()
        if any(k in low for k in SKIP_PARTS):
            continue
        good.append(part)
        if sum(len(x) for x in good) >= limit:
            break
    joined = " ".join(good) if good else text
    joined = re.sub(r"\s+", " ", joined).strip()
    return joined[:limit]


def deps_for(mod: dict) -> list[str]:
    best = mod.get("best") or {}
    versions = best.values()
    names: list[str] = []
    for ver in versions:
        info = (mod.get("deps") or {}).get(ver) or {}
        for d in info.get("deps") or []:
            name = d.get("name")
            if name and name not in names:
                names.append(name)
    return names[:6]


HEADER = """你在整理 SPT（单机版逃离塔科夫）mod 列表。为下面每个 mod 写一个中文名和一句中文说明。

要求：
1. name_cn：自然的中文名。专有名词、作者名、品牌名保留英文；描述性名称翻成简洁中文。例如 Looting Bots -> 搜刮机器人，Amands's Graphics -> Amand 画质，WTT - Content Backport -> WTT 内容回溯移植。
2. summary_cn：1 到 2 句中文说明，写清楚它做什么；如果资料里明确写了前置、冲突、体积或版本限制，就带上。长度 20 到 70 字。
3. 只写资料里的事实。资料不足时按名称和简介写，不要编造功能。
4. 用平实的说明语气，不要用宣传词。禁止使用：强大、全面、一站式、轻松、极致、打造、助力、沉浸、旨在、无论是、不仅、而且、完美、革命性、颠覆、史诗级、丝滑。
5. 不要以“这个 mod”“该 mod”开头，直接写功能。
6. 输出严格为一个 JSON 对象：{"items":[{"id":数字,"name_cn":"...","summary_cn":"..."}]}。不要输出 Markdown 代码块，不要输出解释，不要输出多余文字。id 必须与输入一一对应，顺序一致。

示例：
输入：[{"id":812,"name":"Looting Bots","category":"Bots","teaser":"Makes bots loot containers","requires":["Waypoints","BigBrain"]}]
输出：{"items":[{"id":812,"name_cn":"搜刮机器人","summary_cn":"让 PMC 和 Scav 搜刮容器、拾取并装备战利品。需要 Waypoints 与 BigBrain。"}]}

现在处理下面这批数据：
"""

FOOTER = """

请直接输出 JSON，不要写其他内容。
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--batches", type=int, default=BATCHES, help="拆分成几批，默认 8")
    args = ap.parse_args()
    raw = load(DATA / "mods_raw.json", None)
    if not raw:
        print("缺少 data/mods_raw.json，先运行 scripts/fetch_data.py")
        return
    descs = load(DATA / "descriptions.json", {}) or {}
    mods = raw.get("mods") or []
    mods.sort(key=lambda m: m.get("downloads") or 0, reverse=True)
    OUT.mkdir(parents=True, exist_ok=True)

    total = len(mods)
    batches = max(1, args.batches)
    size = math.ceil(total / batches)
    for i in range(batches):
        chunk = mods[i * size:(i + 1) * size]
        if not chunk:
            continue
        items = []
        for m in chunk:
            mid = str(m.get("id"))
            desc = descs.get(mid, "")
            items.append({
                "id": m.get("id"),
                "name": m.get("name"),
                "category": m.get("category"),
                "teaser": clean(m.get("teaser"), 180),
                "desc": clean(desc, 420),
                "requires": deps_for(m),
            })
        glossary = ""
        try:
            glossary = (OUT / "glossary.txt").read_text(encoding="utf-8").strip()
        except OSError:
            pass
        glossary_block = f"\n术语约束（优先使用以下译名）：\n{glossary}\n" if glossary else ""
        prompt = HEADER + glossary_block + json.dumps(items, ensure_ascii=False, separators=(",", ":")) + FOOTER
        path = OUT / f"cn_batch_{i + 1}.txt"
        path.write_text(prompt, encoding="utf-8")
        print(f"{path}  {len(chunk)} 个 mod  {len(prompt)} 字符")

    readme = f"""提示词已经按 {batches} 批生成，共 {total} 个 mod。

用法：
1. 打开 prompts/cn_batch_1.txt，把全文作为一次提问发给你的模型。
2. 模型会输出一个 JSON 对象。把输出保存为 data/cn_batch_1.json（UTF-8）。
3. 对其余批次重复，保存为 data/cn_batch_2.json、data/cn_batch_3.json……
4. 全部保存后运行：python scripts\\build_final.py
5. 刷新网页即可看到中文名和中文说明；服务会自动重新加载数据。

如果模型输出被截断，运行：
  python scripts\\make_cn_prompts.py --batches 16
生成更小的批次后重跑。

如果输出带了 ```json 代码块，保存时去掉代码块标记，只保留 JSON。
"""
    (OUT / "README.txt").write_text(readme, encoding="utf-8")
    print(f"共 {total} 个 mod，{batches} 批")


if __name__ == "__main__":
    main()
