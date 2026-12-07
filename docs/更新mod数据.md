# Forge 4.1 Mod Hub 数据更新指南

给之后的 AI / 维护者用。目标是：**知道哪些数据能自动抓、哪些必须人工维护、按什么顺序跑、改哪里**。

---

## 0. 一句话原则

- 自动能拿到的：mod 列表、版本、作者、下载量、收藏量、推荐量、发布时间、前置（deps）、描述原文。
- **必须人工 / AI 维护的：中文名与中文摘要、冲突对、术语表、前端版本号。**
- **永远不要手改 `data/mods.json`**，它是 `scripts/build_final.py` 的生成物，改了下次构建会被覆盖。

---

## 1. 数据流总览

```text
sp-mod.com 公开 API
        │  python scripts/fetch_data.py
        ▼
data/mods_raw.json          ← 原始 mod 数据（含 deps / versions / best）
data/descriptions.json      ← 作者原文（用于启发式冲突识别）
cache/mods/<id>.json        ← 每个 mod 的详情（收藏/推荐/时间/profile_notice）
        │
        │  python scripts/make_cn_prompts.py
        ▼
prompts/cn_batch_1.txt … cn_batch_8.txt   ← 翻译提示词（每批约 125 条）
        │  人工或 AI 跑模型 → 结果保存为
        ▼
data/cn_batch_1.json … cn_batch_8.json    ← 中文结果（人工校对）
        │
        │  人工维护 prompts/glossary.txt、build_final.py 里的冲突表
        ▼
python scripts/build_final.py
        ▼
data/mods.json              ← 前端真正读取的数据（自动热重载，无需重启服务）
cache/conflicts_debug.json  ← 冲突识别调试信息（查误判用）
```

服务端 `server.py` 会按文件修改时间自动重载 `data/mods.json` / `data/descriptions.json`，**构建完刷新浏览器即可**。

---

## 2. 必须手动维护的数据（重点）

| 内容 | 文件 / 位置 | 何时需要改 | 怎么改 |
| --- | --- | --- | --- |
| 中文名、中文摘要 | `data/cn_batch_*.json` | 新增 mod 缺中文，或译文不准 | 每项固定格式 `{"id": 123, "name_cn": "…", "summary_cn": "…"}`；摘要 20–70 字，平实说明，不用宣传腔 |
| 翻译术语 | `prompts/glossary.txt` | 出现新的游戏术语/译名不统一 | 按现有格式追加“英文 = 中文”，再让模型按新术语表重译 |
| 已知冲突白名单 | `scripts/build_final.py` → `SEED_PAIRS` | 作者明确写了冲突但启发式没抓到 | 追加 `("Mod A 英文名", "Mod B 英文名")`，名字用 mod 的 `name`（英文） |
| 冲突误判黑名单 | `scripts/build_final.py` → `BLOCK_PAIRS` | `cache/conflicts_debug.json` 里发现误判 | 追加 `(id_a, id_b)`，构建时会强制移除这对冲突 |
| 前端资源版本号 | `app/index.html` 里 `?v=…` | 每次改 `app.js` / `style.css` 后 | 两处 `?v=` 同步 +1，防止浏览器缓存旧文件 |
| 快照来源信息 | 自动（`snapshot` 字段） | 不需要手改 | 来自 `mods_raw.json` |

> 前置（deps）、Fika 兼容、是否永久修改存档（`profile_notice`）都是抓取时自动带的，**不要手写**。

---

## 3. 标准更新流程

### 3.1 只刷新数据（最常见）

```powershell
cd d:\tkfmodtool
python scripts\fetch_data.py          # 增量：有缓存就跳过，适合日常更新下载量/收藏
python scripts\build_final.py         # 重新生成 data/mods.json
```

想强制全量重抓：

```powershell
python scripts\fetch_data.py --fresh
```

### 3.2 有新 mod、需要补中文

```powershell
python scripts\make_cn_prompts.py     # 默认 8 批，写到 prompts/cn_batch_1..8.txt
```

1. 打开 `prompts/cn_batch_N.txt`，整段丢给模型。
2. 模型返回 JSON 数组，保存成 `data/cn_batch_N.json`（UTF-8）。
3. 人工校对：`id` 必须与原文一致、`name_cn` / `summary_cn` 非空、摘要 20–70 字。
4. 只为新增 mod 补译时，可以新建 `data/cn_batch_9.json` 这类新文件，`build_final.py` 会读全部 `cn_batch_*.json`。

### 3.3 调整冲突

1. 跑完 `build_final.py` 后打开 `cache/conflicts_debug.json`，看每条冲突命中的原文片段。
2. 误判 → 加到 `BLOCK_PAIRS`；漏判且作者明确写了 → 加到 `SEED_PAIRS`。
3. 重跑 `python scripts\build_final.py`。

### 3.4 改前端后

```powershell
node --check app\app.js
```

然后同步把 `app/index.html` 里 `style.css?v=…` 和 `app.js?v=…` 的版本号 +1。

---

## 4. 更新后必做的校验

```powershell
python -m py_compile server.py
node --check app\app.js
python scripts\build_final.py
```

看 `build_final.py` 最后一行输出，例如：

```text
已生成 …\data\mods.json：996 个 mod，23 对冲突，996 个有中文，0 个缺中文
```

- `缺中文` 必须为 **0**（否则前端会显示英文名）。
- 冲突对数量突变（比如从 23 变成几百）说明启发式误判，去查 `conflicts_debug.json`。
- 中文数据解析失败时，脚本会打印 `中文数据：…解析失败`，按提示修对应批次文件。

浏览器端再确认一次：

```powershell
curl.exe http://127.0.0.1:8899/api/mods
```

---

## 5. 禁区

- 不要手改 `data/mods.json`、`data/mods_raw.json`、`data/descriptions.json`（都是生成物）。
- 不要覆盖已有的 `data/cn_batch_*.json` 去“重译全部”，只补新增 id 或单独修正错误条目。
- 不要改 `server.py` 的 `PORT = 8899`（`127.0.0.1:8770` 是别的项目）。
- 中文字段名固定为 `name_cn` / `summary_cn`，改别的名字前端读不到。

---

## 6. 常见问题

**Q：新抓的 mod 没有中文怎么办？**
A：`build_final.py` 会打印“缺中文 N 个”。跑 `make_cn_prompts.py` 只为缺的 id 生成提示词，结果存成新的 `cn_batch_*.json`，再构建。

**Q：冲突数量暴涨 / 明显不对？**
A：启发式基于作者原文关键词，容易把“不冲突”“报告 bug”误判。查 `cache/conflicts_debug.json`，把误判对加入 `BLOCK_PAIRS`。

**Q：改了 `mods.json` 页面没变化？**
A：不用重启服务，服务按 mtime 自动重载；浏览器要 Ctrl+F5 强刷。若仍不对，确认访问的是 `8899`。

**Q：翻译批次 2 有几条摘要超 70 字？**
A：历史上手动缩短过 15 条；以后再出现，直接改对应 id，不要让摘要超过 70 字。

**Q：`profile_notice`（永久修改存档提示）在哪里控制？**
A：来自 `cache/mods/<id>.json` 的 `shows_profile_binding_notice`，由 `enrich_metrics()` 自动补入；不需要手写。

---

## 7. ODDBA 社区站内 mod（sns.oddba.cn）

与 The Forge 数据完全独立，**不要合并进 `data/mods.json`**。

### 7.1 抓取命令

```powershell
cd d:\tkfmodtool
python scripts\fetch_oddba.py                     # 抓全站 mod 板块（默认，含交流区/皮肤区等）
python scripts\fetch_oddba.py --only 6j7T4fg0Wtv  # 只抓指定板块
python scripts\fetch_oddba.py --pages 2           # 每个板块只抓 2 页（调试）
python scripts\fetch_oddba.py --all-boards        # 连水吧/疑难解答等纯讨论板块也抓（很慢）
python scripts\fetch_oddba.py --keep-no-download  # 没附件/网盘的讨论帖也保留
python scripts\fetch_oddba.py --list-boards       # 列出板块 slug
```

默认跳过 12 个纯讨论/求助/公告板块（水吧、新人报道、疑难解答、官方发布区、教程、资源求助、其他游戏区），列表见脚本里的 `DEFAULT_SKIP`。`SPT授权Mod` 板块几乎全是 The Forge 的搬运/汉化，站内原创 mod 主要散落在 `客户端Mods`、皮肤区、`其他`、`MG-Mod专区`、`Project Fika` 等板块，所以默认全抓。

输出：

- `data/oddba_mods.json`：站内发布的 mod（含衍生版）。
- `cache/oddba_excluded.json`：被剔除的“原名搬运”。
- `cache/oddba_boards.json`：各板块抓取统计。

### 7.2 数据来源与字段

站点是 SPA，数据走公开 POST 接口（无需登录）：

- `/api/pc/bbs/index`：板块信息（slug → `bbs_id`）。
- `/api/pc/bbs/post-list`：板块帖子列表，每页最多 20 条；返回标题、作者、时间、浏览/评论/点赞/收藏、标签、附件（`post_file`）、网盘（`netdisk_files`）、金币价格、可见性。

脚本限速 1.2 秒/请求；遇到 429/5xx 自动退避重试。

### 7.3 保留 / 剔除规则（重要）

用户要求：**只剔除与 sp-mod.com（The Forge）同名的原名搬运；汉化、移植、改进、重制、续作等衍生版一律保留。**

每条记录带 `kind` 字段：

| kind | 含义 | 处理 |
| --- | --- | --- |
| `original` | 未识别出衍生标记 | 若判重命中 Forge（链接或名称）→ 剔除；否则保留 |
| `translation` | 标题/摘要含 汉化、中文化、本地化、翻译 | 保留，附 `forge_match` |
| `port` | 含 移植、反向移植、适配版 | 保留，附 `forge_match` |
| `improved` | 含 改进版、优化版、重制版、续作、魔改、修改美化、大修 | 保留，附 `forge_match` |

判重方式（任一命中）：

1. 正文/标题出现 `sp-mod.com/mod/<id>`；
2. 标题+摘要出现 Forge mod 的特征短语（完整英文名、英文名前两词、slug 前两段、少见品牌词整词匹配）。

被剔除项写进 `cache/oddba_excluded.json`，含命中的 `forge_match`，方便人工复核。

### 7.4 登录 / 金币帖
公开列表、附件名、下载次数不需要登录。**金币付费帖**（`coins > 0` 或 `need_login = true`）的附件链接可能要求登录后才能下载。

需要时：

1. 运行 `python scripts\oddba_login.py`，会弹出 Edge；
2. 在窗口里手动登录 ODDBA（扫码/账号密码均可），脚本检测到登录后自动把 Cookie 写到 `data/oddba_cookie.txt`；
3. 抓取时带上 Cookie：

```powershell
python scripts\fetch_oddba.py --cookie-file data\oddba_cookie.txt
```

也可以手动在 F12 → Network → 任意请求里复制 `Cookie`，存成一行文本再用 `--cookie-file`。

未登录时，皮肤区/资源区/部分作者专区的附件接口返回空列表（`{"open":[],"hide":[]}`），这些板块会抓不到下载文件；带上 Cookie 后 `--detail-max` 会自动补查详情。

`data/oddba_cookie.txt` 含账号凭证，**不要提交/外传**。

### 7.5 筛选 4.1 与生成简介

1. `python scripts\enrich_oddba.py`：逐帖补全详情，缓存到 `cache/oddba_detail/<post_id>.json`（支持断点续跑，`--only-missing`）。
   - 从标题/标签/正文提取支持的 SPT 版本（4.0 / 4.1.x / 5.0 / 3.x）。
   - 生成简介 `summary`：去掉作者/授权/安装/网盘/QQ 群等噪声，取前 1–2 句。
2. `python scripts\fetch_oddba.py --filter-41`：只保留支持 4.1.x 的条目，把 `summary`、`versions` 写回 `data/oddba_mods.json`；被剔除的写到 `cache/oddba_not41.json`，原始全量备份在 `cache/oddba_all.json`。

### 7.6 站内下载 / 金币 / 评论

- 附件下载走本地代理：`GET /api/oddba/file?post=<post_id>&file=<file_id>&name=<附件名>`，用 Cookie 转发到 `https://sns.oddba.cn/file/post/<post>/<file>?download=1`。
- 金币帖：`POST /api/oddba/unlock`（服务端调 `/api/pay/get-pay-info` + `/api/pay/create`，`pay_type=credit`，**会真实扣除金币**）。
- 评论解锁：`POST /api/oddba/comment`（`comment_content=111`），成功后可再次尝试下载。
- 详情弹窗：`GET /api/oddba/detail?post_id=<id>`，返回正文、附件（open/hide）、网盘、金币、可见性。
- 前端点击附件“下载”时：金币帖先自动扣费，隐藏附件自动评论 111，然后经代理下载。

### 7.7 注意

- 站点页面结构可能变；接口路径或字段变了要同步改 `scripts/fetch_oddba.py`。
- 前端已接入 `oddba_mods.json`：侧栏“全部 → spmod / oddba → 板块”分类，列表行与 spmod 同网格，详情弹窗支持多附件下载。
- 默认丢弃没有附件/网盘链接的帖子（`has_download=false`，多为纯讨论帖）；需要时加 `--keep-no-download`。
- 下载链接只从列表摘要（约 400 字）里识别，链接藏在长文后面的帖可能被误判为无下载。
