# 数据维护说明

本文档说明模组数据的来源、生成流程、人工维护项及更新后的校验要求，供维护者参考。

---

## 0. 核心约定

- 自动能拿到的：mod 列表、版本、作者、下载量、收藏量、推荐量、发布时间、前置（deps）、描述原文。
- **必须人工 / AI 维护的：中文名与中文摘要、冲突对、术语表、前端版本号。**
- `data/mods.json` 由 `scripts/build_final.py` 生成，禁止手工修改；手工修改会在下次构建时被覆盖。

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

## 2. 人工维护项

| 内容 | 文件 / 位置 | 触发条件 | 变更方式 |
| --- | --- | --- | --- |
| 中文名、中文摘要 | `data/cn_batch_*.json` | 新增 mod 缺中文，或译文不准 | 每项固定格式 `{"id": 123, "name_cn": "…", "summary_cn": "…"}`；摘要 20–70 字，平实说明，不用宣传腔 |
| 翻译术语 | `prompts/glossary.txt` | 出现新的游戏术语/译名不统一 | 按现有格式追加“英文 = 中文”，再让模型按新术语表重译 |
| 已知冲突白名单 | `scripts/build_final.py` → `SEED_PAIRS` | 作者明确写了冲突但启发式没抓到 | 追加 `("Mod A 英文名", "Mod B 英文名")`，名字用 mod 的 `name`（英文） |
| 冲突误判黑名单 | `scripts/build_final.py` → `BLOCK_PAIRS` | `cache/conflicts_debug.json` 里发现误判 | 追加 `(id_a, id_b)`，构建时会强制移除这对冲突 |
| 前端资源版本号 | `app/index.html` 里 `?v=…` | 每次改 `app.js` / `style.css` 后 | 两处 `?v=` 同步 +1，防止浏览器缓存旧文件 |
| 快照来源信息 | 自动（`snapshot` 字段） | 不需要手改 | 来自 `mods_raw.json` |

> 前置（deps）、Fika 兼容性与 `profile_notice` 均由抓取流程生成，不应手工维护。

---

## 3. 更新流程

### 3.1 刷新数据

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

### 3.4 前端资源变更

```powershell
node --check app\app.js
```

然后同步把 `app/index.html` 里 `style.css?v=…` 和 `app.js?v=…` 的版本号 +1。

---

## 4. 更新后校验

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

## 5. 禁止事项

- 禁止手工修改 `data/mods.json`、`data/mods_raw.json`、`data/descriptions.json`，均为生成物。
- 不得以“全量重译”方式覆盖已有 `data/cn_batch_*.json`；仅补充新增 ID 或修正个别条目。
- 不得修改 `server.py` 的 `PORT = 8899`（`127.0.0.1:8770` 属于其他项目）。
- 中文字段名固定为 `name_cn` / `summary_cn`，其他命名前端无法读取。

---

## 6. 故障排查

| 现象 | 处理方式 |
| --- | --- |
| 新抓取的模组缺少中文 | `build_final.py` 输出“缺中文 N 个”时，执行 `make_cn_prompts.py` 仅为缺失 ID 生成提示词，结果保存为新的 `cn_batch_*.json` 后重新构建 |
| 冲突数量异常增长 | 启发式规则基于作者原文关键词，存在误判可能；查看 `cache/conflicts_debug.json`，将误判对加入 `BLOCK_PAIRS` |
| 修改 `mods.json` 后页面未更新 | 服务按文件修改时间自动重载，无需重启；浏览器需强制刷新。若仍未生效，确认访问端口为 8899 |
| 摘要长度超过 70 字 | 新增条目应控制在 70 字以内；历史数据中曾人工缩短 |
| `profile_notice` 的来源 | 来自 `cache/mods/<id>.json` 的 `shows_profile_binding_notice`，由 `enrich_metrics()` 自动补全，无需手工维护 |

---


## 7. ODDBA 资源（sns.oddba.cn）

ODDBA 数据与 The Forge 完全独立，禁止合并进 `data/mods.json`。

### 7.1 抓取命令

```powershell
cd d:\tkfmodtool

# 完整更新（推荐顺序）：先抓列表到临时文件，不覆盖线上数据
python scripts\fetch_oddba.py --cookie-file data\oddba_cookie.txt --out cache\oddba_crawl.json
python scripts\enrich_oddba.py --input cache\oddba_crawl.json --refresh-41 --refresh-newer
python scripts\fetch_oddba.py --filter-spt 4.1.6 --input cache\oddba_crawl.json --out data\oddba_mods.json

# 调试
python scripts\fetch_oddba.py --only 6j7T4fg0Wtv --pages 1 --out tmp\oddba_test.json
python scripts\fetch_oddba.py --list-boards       # 列出板块 slug
python scripts\fetch_oddba.py --keep-no-download  # 没附件/网盘的讨论帖也保留
```

默认跳过 12 个纯讨论/求助/公告板块（水吧、新人报道、疑难解答、官方发布区、教程、资源求助、其他游戏区），列表见脚本里的 `DEFAULT_SKIP`。`SPT授权Mod` 板块几乎全是 The Forge 的搬运/汉化，站内原创 mod 主要散落在 `客户端Mods`、皮肤区、`其他`、`MG-Mod专区`、`Project Fika` 等板块，所以默认全抓。

输出：

- `--out` 指定的文件（默认 `data/oddba_mods.json`）：站内发布的 mod（含衍生版）。
- `cache/oddba_excluded.json`：被剔除的“原名搬运”。
- `cache/oddba_boards.json`：各板块抓取统计。

### 7.2 数据来源与字段

站点是 SPA，数据走公开 POST 接口（无需登录）：

- `/api/pc/bbs/index`：板块信息（slug → `bbs_id`）。
- `/api/pc/bbs/post-list`：板块帖子列表，每页最多 20 条；返回标题、作者、时间、浏览/评论/点赞/收藏、标签、附件（`post_file`）、网盘（`netdisk_files`）、金币价格、可见性。

脚本限速 1.2 秒/请求；遇到 429/5xx 自动退避重试。

### 7.3 保留与剔除规则

用户要求：**只剔除与 sp-mod.com（The Forge）同名的原名搬运；汉化、移植、改进、重制、续作等衍生版一律保留。**

每条记录带 `kind` 字段：

| kind | 含义 | 处理 |
| --- | --- | --- |
| `original` | 未识别出衍生标记 | 若判重命中 Forge（链接或名称）→ 剔除；否则保留 |
| `translation` | 标题/摘要含 汉化、中文化、本地化、翻译 | 保留，附 `forge_match` |
| `port` | 含 移植、反向移植、适配版 | 保留，附 `forge_match` |
| `improved` | 含 改进版、优化版、重制版、续作、魔改、修改美化、大修 | 保留，附 `forge_match` |

判重方式：

1. **强命中（剔除）**：正文/标题出现 `sp-mod.com/mod/<id>`；或标题+摘要出现 Forge mod 的完整名/前两词短语。
2. **弱命中（只提示，不剔除）**：只撞到罕见品牌词（如 `sentinel`、`universal`）。同品牌的不同系列、同名小工具都会撞词，早期把这当成搬运会误删站内原创（实际踩过：SENTINEL Min、HideoutQoL 被误判），现在只写 `forge_hint` 字段。

被剔除项写进 `cache/oddba_excluded.json`，含命中的 `forge_match`，方便人工复核；弱命中在记录的 `forge_hint` 里。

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

### 7.5 补全详情、筛选指定 SPT 版本

1. `python scripts\enrich_oddba.py --input cache\oddba_crawl.json --refresh-41 --refresh-newer`
   - 逐帖补全详情，缓存到 `cache/oddba_detail/<post_id>.json`。
   - `--refresh-41`：只重抓“没缓存”或“缓存/标题里出现 4.1”的帖子，比全量重抓快很多；`--refresh-newer` 额外补帖子有新回复的条目；`--force` 全量重抓。
   - 版本与模组版本解析统一在 `scripts/oddba_parse.py`，覆盖这些写法：`【SPT4.1.6】`、`#4.1.6` 标签块、`适用版本：SPT 4.1.6`、`4.1.6-2026-12-03`、`SPT5.0.0BE`、`STP5.0.0BE`（站点拼写错误）、全角数字；模组版本支持 `v1.2.3`、`版本更新2.2.6`、`名1.2.3`，并排除 SPT 版本号。
   - 同时提取正文里的网盘/附件链接（`links`）与下载迹象（`download_hint`），用于判断“有没有下载入口”。
2. `python scripts\fetch_oddba.py --filter-spt 4.1.6 --input cache\oddba_crawl.json --out data\oddba_mods.json`
   - 只保留支持目标版本的条目；`4.1.x`/`4.1` 泛称视为兼容任意 4.1 小版本。
   - 写回 `versions`、`spt_version`、`summary`；`stats` 里给出 `kept_exact`（明确写 4.1.6）与 `kept_generic`（泛称 4.1.x）。
   - 被剔除项写到 `cache/oddba_not41.json`；首次筛选前的全量备份在 `cache/oddba_all.json`。
   - 其他目标版本用 `--filter-spt 5.0`；旧参数 `--filter-41` 仍保留，等价于任意 4.1.x。

### 7.6 站内下载 / 金币 / 评论

- 附件下载走本地代理：`GET /api/oddba/file?post=<post_id>&file=<file_id>&name=<附件名>`，用 Cookie 转发到 `https://sns.oddba.cn/file/post/<post>/<file>?download=1`。
- 金币帖：`POST /api/oddba/unlock`（服务端调 `/api/pay/get-pay-info` + `/api/pay/create`，`pay_type=credit`，**会真实扣除金币**）。
- 评论解锁：`POST /api/oddba/comment`（`comment_content=111`），成功后可再次尝试下载。
- 详情弹窗：`GET /api/oddba/detail?post_id=<id>`，返回正文、附件（open/hide）、网盘、金币、可见性。
- 前端点击附件“下载”时：金币帖先自动扣费，隐藏附件自动评论 111，然后经代理下载。

### 7.7 注意事项

- 站点结构变更时需同步更新 `scripts/fetch_oddba.py` 的接口路径与字段映射。
- 前端已接入 `oddba_mods.json`：侧栏“全部 → spmod / oddba → 板块”分类，列表行与 spmod 同网格，详情弹窗支持多附件下载。
- 默认丢弃没有附件/网盘链接的帖子（`has_download=false`，多为纯讨论帖）；金币/登录可见帖例外——列表里附件是隐藏的，保留下来交给详情和筛选判断。
- 下载链接只从列表摘要（约 400 字）里识别，链接藏在长文后面的帖可能被误判为无下载；这类帖如果正文有 `下载/网盘/附件` 字样仍会保留，详情补全会补出 `links`。
- 判重里“弱命中”只写 `forge_hint`，不再剔除；同一品牌的不同系列不会互相误删。
