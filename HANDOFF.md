# Forge 4.1 Mod Hub 交接文档

更新时间：2026-12-08 01:40（北京时间）
工作目录：`d:\tkfmodtool`

> 下一个对话先读完本文件再动手。不要重新抓数据、不要重新翻译、不要重置用户队列。

---

## 0. 当前状态与下一步（最重要）

### 当前版本
- 前端版本：`?v=20261207y63`（`app/index.html` 的 CSS/JS 两处一致）。
- 线上服务：**只允许一个实例**，当前运行在 `http://127.0.0.1:8899`，工作目录是发布包解压目录：
  `d:\tkfmodtool\release\Forge41ModHub_v1.0_20261207\网站本地服务器`
- 启动方式：在该目录执行 `python server.py --no-browser`。
- 当前版本号：`version.json` = **1.0.1**；线上仓库 https://github.com/rhzswlmm/Forge41ModHub（v1.0.0、v1.0.1 均已发布）。
- 发布 zip：`release\Forge41ModHub_v1.0_20261207.zip`，**已重建为 y63，1,716,118 字节，sha256 `7edc98cddc8cd934314047a12c060a372c62f120336ce8a565912ba3f0a8eca3`**（2026-12-08 01:35，可复现构建）。解包后 11 个文件与源码 sha256 全一致。

### 下载器提速与安装包（2026-12-08）

**提速诊断**（同一个 WTT 文件，Cloudflare 托管）：单连接要 5–10 秒才爬升，20 秒内从 0.6 爬到 2.7 MB/s；8 连接约 6 MB/s，16 连接 13 MB/s，32 连接 22 MB/s。旧实现两个瓶颈：全局连接上限 16、单文件上限 8；以及 6GB 文件固定 256 片（每片 26MB），每片下完就重连，反复吃 TCP 慢启动。

**改动**（`server.py`）：
- `BASE_CONNS` 16 → 64；`SEG_MAX_THREADS` 4 → 8；`SEG_BOOST_THREADS` 16 → 32。
- `HOST_POLICIES`：welcometotarkov 32、github/githubusercontent 16、Dropbox 8、pixeldrain 2。
- 分片改为动态：每个连接 4 片，片大小 4–256MB（6GB 文件约 46–50MB/片），连接活得久、少重连。
- 旧布局兼容：已下载一半的文件不能换分片，检测到残留 `.seg` 且无 `.layout.json` 时沿用旧 256 片公式，并把布局写入 `.part-*.layout.json`；成功合并后清理布局文件。

**实测**：隔离实例 2512 v2.0.5（boost 开）20–35 MB/s；线上 2512 v2.0.7 重启后 12–38 MB/s（重启前 1.1 MB/s），队列 92 项无损。另发现旧版进度虚高（显示 70%，磁盘实际约 45%）：新代码按分片文件实际大小统计，重启后显示 49% 并继续，属修正而非丢数据。

**安装包**：方案改为**在线安装**——`installer/bootstrap.ps1` 在安装时查询 GitHub 最新 Release，下载 `Forge41ModHub-update.zip`（校验 sha256）并解压，再从 `main` 拉取 `data/*.json` 快照；Inno Setup 只负责向导、快捷方式、卸载器与 Python 检查。安装到 `%LOCALAPPDATA%\Programs\Forge41ModHub`；重复运行即更新（保留 downloads/cache/配置）。**安装包不进 git，也不上传 GitHub Release**。

**发布状态（2026-12-08 修订）**：v1.1.0 曾按早期「完成后发布」指令发布，用户随后要求**删除并等待明确发布指令**。已删除 v1.1.0 Release 与远端/本地 tag，`version.json` 与前端 `?v=` 回退到 **1.0.1 / y63**；仓库最新 Release 恢复为 v1.0.1。以后只有用户当次明确说「发布」才发版，任务说明里的「完成后发布」不算授权。

### 维护性改造（2026-12-08，无前端/接口变化）
用户要求：让项目以后更易维护、更易更新。盘点出的问题与改法：

- **程序文件清单 3 处重复**（`updater.PROGRAM_FILES`、`scripts/build_update_zip.py`、`scripts/build_release.py`）→ 新增 `scripts/project_meta.py` 作为打包路径/清单唯一来源，两个打包脚本改为 import 它；清单本身仍只在 `updater.py` 维护。
- **版本号要手改两处**（`version.json` + `app/index.html` 的 `?v=`）→ 新增 `scripts/bump_version.py`（`--version` 自动把 yNN 加 1，支持 `--show` / `--dry-run`）。
- **没有自检/CI** → 新增 `scripts/check_project.py`（版本/`?v=` 一致/程序清单/语法/`.gitignore`/可选包一致性），加 `.github/workflows/check.yml` 在 push/PR 自动跑。
- **没有维护文档** → 新增 `docs/维护指南.md`（架构图、改哪里对照表、三条硬规则、日常命令、常见坑）；`发布与更新.md` 改成用 bump/check 的新流程。
- **构建不可复现** → `project_meta.write_zip()` 固定条目时间戳（2020-01-01）并固定排序，同样源码 → 同样字节；连续两次构建 sha256 相同（完整包 `7edc98cd…`、更新包 `e9a2052c…`）。

验证：`python scripts/check_project.py` 全通过；`--packages` 通过（完整包 12 条目、更新包 9 条目，逐条 sha256 与源码一致）。

影响：版本仍 1.0.1 / 前端 y63，**未发版**；运行目录程序文件未改，**不需要重启服务**；本地两个包已按新构建重建（GitHub v1.0.1 资产未动）。

### y63：下载队列行文案「已下载 X / 文件大小 Y」
用户要求：队列里下载中的条目原来显示「已下载 X / 剩余 Y」，改成「已下载 X / 文件大小 Y」。

改动：`app/app.js` 里 `sizeInfo` 一行，剩余量改为总大小（`item.size || item.total`），去掉不再用的 `remaining` 变量。

验收：线上页面（y63）队列前几行实测为「已下载 1.53 GB / 文件大小 4.53 GB」「已下载 1.78 GB / 文件大小 2.29 GB」「已下载 958.9 MB / 文件大小 1.43 GB」；页面里含「剩余」的条目数 = 0。

已发布 **v1.0.1**：commit `36beb15`，tag `v1.0.1`，Release https://github.com/rhzswlmm/Forge41ModHub/releases/tag/v1.0.1 ，资产 `Forge41ModHub-update.zip`（78,995 字节，sha256 `f4ad1d4ef56ff1a8e014cdc518d84aefe79b1553052e92d880addaef28f5f633`）；线上 `/api/app/check` 已返回 current=1.0.1、latest=1.0.1、无更新。

**开源协议（2026-12-08）**：项目采用 **MIT**，根目录 `LICENSE`；README 的「开源协议」写明 `data/` 中 mod 说明/封面等第三方内容版权归原作者，MIT 只覆盖本项目代码与文档。

**LICENSE 进包（2026-12-08 01:14）**：按 MIT「分发副本需带许可声明」补进两个打包白名单（`updater.py` 的 PROGRAM_FILES、`scripts/build_update_zip.py`、`scripts/build_release.py`），本地完整包/更新包已重建：完整包 1,716,302 字节（sha `d0ff9cd0…`），更新包 79,731 字节（sha `268317e8…`）。**GitHub v1.0.1 的资产没有动**（仍是 78,995 字节、无 LICENSE 的旧包），下次用户说「发布」时用新包。

**发布纪律（用户 2026-12-08 明确）**：不要频繁发版，**只有用户说「发布」时才升版本号、打 tag、发 Release**；平时改动只提交代码（commit + push），不重建/不上传更新包。

### y62：软件自动更新（GitHub Releases）
用户要求：加更新功能 + 更新程序，更新源是自己的 GitHub 仓库（**已建好并发布 v1.0.0**）。

做法（全部 Python 标准库，不引入 git/第三方库）：
- `version.json`：`version`（当前 1.0.0）、`repo`（**rhzswlmm/Forge41ModHub**）、`asset`、`api_base`。
- `updater.py`：查 GitHub `releases/latest` → 比版本号（数字分段）→ 下载更新包 → 校验 sha256（GitHub 的 `digest`，或同发的 `SHA256SUMS.txt`）→ 安全解压（路径白名单，挡 `..`/绝对路径）→ 备份旧文件 `cache/update/backup-<时间>/` → 逐个替换 8 个程序文件 → 拉起新 `server.py`。
- 服务端接口：`GET /api/app/check`、`POST /api/app/apply`（下载并暂存，然后退出交给 updater）、`POST /api/app/shutdown`。
- 前端：标题栏新增「检查软件更新」按钮（云下载图标，位于主题按钮和「更新数据」之间），弹窗显示版本/大小/校验方式/更新说明；安装后自动轮询 `/api/status`，服务回来就刷新页面。
- 只有程序文件会被替换：`app/*`、`server.py`、`updater.py`、`version.json`、`启动服务器.bat`、`检查更新.bat`；`data/`、`cache/`、`downloads/`、`网站快照数据/` 一律不碰。
- `检查更新.bat`：命令行版更新程序（检查后询问 y/N 再安装）。
- `scripts/build_update_zip.py`：打 `dist/Forge41ModHub-update.zip` + `SHA256SUMS.txt`，并打印发版步骤。
  当前产物：`dist/Forge41ModHub-update.zip`（78,987 字节，sha256 `69165997877bd2c0fd242e115df3c752b4e8d1547cf9cbdac54d955f5b6d28ca`），首次发 Release 直接上传它。
- `发布与更新.md`：仓库准备、发版流程、回滚办法。`.gitignore` 已排除 cache/downloads/dist/release/tmp。

隔离端到端验收（假 GitHub API + 独立副本，1.0.0 → 1.0.1）：检查正确报 `update_available=true` 且带 sha256 digest；安装后 8 个程序文件被替换（app.js 出现测试标记）、版本变 1.0.1、服务自动重启可用；**用户数据全部保留**（data 标记文件、downloads/keep.bin、cache/queue.json 原样）；再次检查返回「已是最新」。

上线核验（00:40 重启正式服务）：队列 92 项顺序与已完成数（79）完全一致；`/api/app/check` 正常返回 `configured:false`（仓库未填）；页面 y62，标题栏三个按钮在 390 窄屏也不溢出；点更新按钮弹窗正确提示「尚未配置更新仓库」。

**仓库与首个发布（2026-12-08 00:39 完成）**：
- 仓库：https://github.com/rhzswlmm/Forge41ModHub（public，默认分支 main，commit 9621def，46 个文件）
- Release v1.0.0：https://github.com/rhzswlmm/Forge41ModHub/releases/tag/v1.0.0 ，资产 `Forge41ModHub-update.zip`（79,001 字节，sha256 `3688082ac060e611d8b0d4f3981a3681d869647c84a9a9204864c9568cefcfa3`，GitHub 已带 digest）+ `SHA256SUMS.txt`
- 线上实测 `/api/app/check`：`configured=true, latest=v1.0.0, update_available=false`（本地也是 1.0.0），digest 正常返回
- 以后发版：改代码 → 升 `version.json` 版本（如 1.0.1）→ `python scripts\build_update_zip.py` → commit/`git tag v1.0.1`/push → GitHub Release 上传新包；细则见 `发布与更新.md`

### 下载器改造（服务端，无前端版本号变化；**2026-12-08 00:13 已重启生效**）
背景：抽样 30 条 Forge 下载链接（最大 15 + 随机 15）：最终托管 GitHub 15、welcometotarkov 9、pixeldrain 3、Cloudflare Workers 3；**6 条已 404 死链**；21 条支持 Range；3 条 workers.dev 本机连不上。结论是瓶颈在“托管商各异 + 死链 + 不可达”，不在分片算法。

改动（`server.py`）：
1. **死链/被拒预检**：`_probe()` 遇 404/410 立即报“原链接已失效（HTTP 404）…换一个版本重试”；403 报“源站拒绝下载…直链过期/需登录”；返回 HTML 时报“下载地址返回的是网页”。不再干重试 6 次。
2. **托管不可达快速判定**：`_fast_link_check()` 先 HEAD 跟随首跳，命中 `workers.dev` 等已知不可达托管立刻报错（实测 112s → 7s），错误里带完整跳转链。
3. **托管策略表**：按最终域名限制单文件连接数——GitHub 12、welcometotarkov 8、Dropbox 4、pixeldrain 2（官方按 IP 限并发/流量，超限要人工验证）、workers.dev 2。未匹配沿用原 4/16。
4. 单文件直连失败时错误信息从 `<urlopen error …>` 改为“连不上托管站点：原因”。

隔离验收（tmp 独立包 + 端口 8901/8902，不碰正式队列）：死链 5.1s 报明确错误；2.2MB 正常文件 7.6s 完成且大小一致；workers.dev 7.1s 报不可达并带跳转链；pixeldrain 日志显示“单文件连接数 2”；杀进程重启后续传——重启 5.3s 时已接收 18.5MB（杀前保留分片 18.0MB），**确认复用分片不是从 0 开始**。

上线核验（00:13 重启正式服务）：队列 92 项、顺序与已完成数（73）完全一致，无丢失；重启后日志出现「托管 release-assets.githubusercontent.com 策略：单文件连接数 12」「…welcometotarkov.com…8」，策略生效；下载恢复且有进度增长（4.38 MB/s，0 error）。

顺带修一个重启残留问题：`_load()` 原来只把残留 `downloading` 复位成 pending，`starting` 会一直显示「连接中」；现两者都复位（**下次启动生效**，zip 已含此修改）。

### y61：Fika 兼容性拆成三态（兼容/不兼容/未知）
用户要求：加「Fika 兼容性未知」，且未知不能算进「Fika 不兼容」。

数据事实：Forge 站点只在**版本级**给三态（compatible / unknown / incompatible）：996 条里 557 条有 compatible、38 条出现过 incompatible、371 条各版本全是 unknown；mod 级只有布尔 `fika`，把 unknown 和 incompatible 混在一起，旧代码就是这个布尔直接当过滤条件，所以 ODDBA 391 条（根本没有 Fika 字段）也全被算成“不兼容”。

判定规则（`app/app.js` 的 `fikaState()`）：
- `m.fika === true` → 兼容（587 条；这里保留站点 mod 级声明，30 条“mod 级 true 但版本级 unknown”仍算兼容）
- mod 级 false 且任一版本标了 `incompatible` → 不兼容（38 条）
- 其余（版本全是 unknown、无版本数据、ODDBA） → 兼容性未知（371 + 391 = 762 条）

改动点：`app/index.html` 侧栏加第三个勾选框；`app/app.js` 加 `fikaState()`/`FIKA_CN`、`state.fikaUnknownOnly`、加载时写 `m.fika_state`、筛选与三处计数改用三态、跳转/重置两处补清空、详情弹窗 Fika 一栏从“兼容/未声明”改为“兼容/不兼容/未知”。

实测（y61，视口 1258）：侧栏 587 / 38 / 762，三者相加 1387 = 全部；勾选三个框分别得到 587 / 38 / 762 条，与计数一致；详情弹窗对不兼容样本显示“不兼容”、对未知样本（BigBrain）显示“未知”；侧栏三行文字无截断。

### y60：修下载队列「刚刚完成」横幅被压扁
用户发来截图：下载队列里那条蓝色「刚刚完成：xxx」横幅只剩一条 3px 高的文字，认不出来。

根因（已实测复现）：`.panel-body` 是 `display:flex;flex-direction:column` 的滚动容器，子项默认 `flex:0 1 auto`；队列条目多、内容高 1861px 远超面板 693px 时，flex 会压缩允许收缩的子项。`.q-done-flash` 带 `overflow:hidden`，它的自动最小尺寸按 0 算，于是被压到 12px 高（上下 padding 10 + 边框 2），文字被裁掉。

改法：`app/style.css` 在 `.panel-body` 规则后加 `.panel-body > *{flex:0 0 auto}`——滚动列表里的子项一律不参与压缩，内容超出就滚动。

实测：修复前横幅 12px 高，修复后 28px 高（1258 与 390 视口都一样），文字完整；队列条目布局不变。

### y59（上一轮）：队列按钮改名+移位（已验收、已打包）
用户要求：
1. 底部状态栏的「下载队列 69/92」改为「正在下载 69/92」（数字含义保持不变：已完成/总数）。
2. 把这个按钮从状态栏挪到选择栏「加入下载队列」按钮的右边。

已改：
- `app/index.html`：状态栏删除队列按钮；选择栏在 `#selQueueBtn` 右边新增
  `<button class="btn ghost" id="queueOpenBtn"><span id="statusQueue">正在下载</span></button>`。
- `app/app.js`：`renderQueue()` 里文案改为 `正在下载 ${done}/${q.length}`，空队列显示「正在下载」。
- `app/style.css`：删除旧的 `.status-queue-btn`、`.status-sep` 样式。
- 已把 `app/*` 三个文件同步到发布解压目录，页面返回 y59。

**已验收（2026-12-07 23:2x）：**
- 选择栏按钮顺序：加入清单 → mod清单 → 跳至 → 加入下载队列 → **正在下载 70/92** → 直接下载 → 下载目录。
- 文案为「正在下载 已完成数/总数」，空队列只显示「正在下载」。
- 点击该按钮能打开下载队列面板（92 项，待下载 22，已完成 70）。
- 窄屏实测（headless CDP 改视口宽 1258/900/640/390）：文档无横向溢出；选择栏 640 时两行、390 时三行，按钮均不越界，队列按钮始终紧跟「加入下载队列」。

### 已知小瑕疵（y59 之前就有，未改，用户未提）
- 390px 宽度下分页行尾部（「1387 个 mod ·」和「共 28 页」）会被裁掉一点点，pager 行内溢出，与 y59 无关。

### 下一步
y58 遗留两项已全部完成，等用户下一轮需求。改前端仍按第 2 节流程：改源码 → 版本号 +1 → 复制到发布解压目录 → 强刷 → 实测 → 重建 zip（见第 7 节）。不要把「实际 N」旧文案找回；用户已明确只要「正在下载 x/y」。

---

## 1. 项目定位

本地运行的 SPT 4.1.x mod 浏览器 + 下载器，名为 **Forge 4.1 Mod Hub**。

- 数据源：The Forge（sp-mod.com）996 条 + ODDBA（sns.oddba.cn）391 条，只保留支持 SPT 4.1.x 的帖子。
- 前端：原生 HTML/CSS/JS，无框架，VS Code 风格，浅色/深色主题。
- 后端：Python 标准库 `ThreadingHTTPServer`，只监听本机 `127.0.0.1:8899`。

---

## 2. 启动与验收

```powershell
# 源码目录运行（若 8899 被占用会自动 +1 端口，容易产生“双实例”问题，务必确认只有一个）
cd d:\tkfmodtool
python server.py --no-browser

# 当前实际在跑的是发布解压目录
cd "d:\tkfmodtool\release\Forge41ModHub_v1.0_20261207\网站本地服务器"
python server.py --no-browser
```

每次改前端必须：

```powershell
node --check app\app.js
python -m py_compile server.py
```

然后：
1. 把 `app/index.html` 两处 `?v=20261207yNN` 同时 +1。
2. 把 `app/app.js`、`app/index.html`、`app/style.css` 复制到发布解压目录的 `app\` 下（**这是当前线上服务读取的目录**）。
3. 若改了 `server.py`，复制到发布解压目录并重启该目录的服务（同一时间只能有一个实例）。
4. 浏览器 Ctrl+F5 强刷。
5. 用 browser_use 验收关键交互。
6. 重建发布 zip。

接口自检：

```powershell
curl.exe http://127.0.0.1:8899/api/mods     # 996 条
curl.exe http://127.0.0.1:8899/api/oddba    # 391 条
curl.exe http://127.0.0.1:8899/api/status   # running/paused/boost/concurrency/speedCap/queue
```

注意：`127.0.0.1:8770` 是本机另一个项目，不是本项目。

---

## 3. 关键文件

| 路径 | 作用 |
| --- | --- |
| `server.py` | HTTP 服务、数据加载、ODDBA 代理、**并行下载器/限速/429 退避/重试/交换队列** |
| `app/index.html` | 页面结构，CSS/JS 带 `?v=` 版本参数 |
| `app/app.js` | 全部前端逻辑：列表、分类、筛选、排序、详情、下载、队列、收藏/隐藏 |
| `app/style.css` | 主题变量、布局、行样式、chip、队列面板、响应式 |
| `data/mods.json` | spmod 最终数据 996 条 |
| `data/oddba_mods.json` | ODDBA 最终数据 391 条 |
| `data/descriptions.json` | spmod 作者原文（约 2.8 MB） |
| `cache/queue.json` | 下载队列状态（**用户数据，不要重置**） |
| `release/Forge41ModHub_v1.0_20261207/` | 当前线上解压目录（服务从这里运行） |
| `release/Forge41ModHub_v1.0_20261207.zip` | 发布包（当前 y63，1,716,118 字节） |
| `scripts/project_meta.py` | 打包路径/清单唯一来源；固定时间戳，可复现 zip |
| `scripts/bump_version.py` | 一键改版本号（version.json + 前端 ?v=） |
| `scripts/check_project.py` | 项目自检（CI 同一份） |
| `docs/维护指南.md` | 维护入口：改哪里、加文件、发版、常见坑 |
| `.github/workflows/check.yml` | push/PR 自动跑自检 |
| `updater.py` | 更新器：查 GitHub Release、校验、替换程序文件、重启 |
| `version.json` | 当前版本 + GitHub 仓库配置（`repo` 需填写） |
| `检查更新.bat` | 命令行版更新程序入口 |
| `scripts/build_update_zip.py` | 打 GitHub Release 用的更新包（dist/） |
| `发布与更新.md` | 发版与回滚说明 |

---

## 4. 下载器现状（改前必读）

### 4.1 并行调度
- `Downloader.concurrency` 默认 3，面板「并行」输入框可改，持久化在 `data/config.json` 的 `concurrency`。
- 用户当前设置为 **5**。
- `_run()` 是调度器：同时启动不超过 `concurrency` 个条目线程；运行中可增删/拖动队列。
- 条目状态：`pending`（等待）、`starting`（连接中，线程已启动但还没收到数据）、`downloading`（下载中）、`paused`、`done`、`error`。

### 4.2 多连接与加速
- 单文件按 Range 固定分片下载：分片大小 `max(2MB, total/256)`，最多 256 片。
- 普通模式每文件 4 线程，极速模式（面板「极速加速」开关）最多 16 线程；`boost_download` 持久化。
- 全局同时连接上限 `BASE_CONNS = 16`；429 时自动 -2（最低 2），25 秒无 429 逐步恢复。
- 全局新建请求限速：每秒最多 4 条（`REQ_BURST`），避免瞬时并发触发站点 429。

### 4.3 429 处理
- 捕获 `HTTPError 429`：进入 10 秒全局冷却、降低全局连接数；单文件最多重试 6 次；失败后可手动重试。
- 站点实测（2026-12-07，1.7GB 文件）：
  - 1 连接 6–12 MB/s；4 连接约 29 MB/s；8 连接约 67 MB/s；16 连接 70–110 MB/s；32 连接 70–117 MB/s。
  - 站点没有明显带宽上限；429 只在高频/瞬时新建连接时出现，所以用请求限速 + 冷却解决。

### 4.4 总速度上限
- `speed_cap` 默认 **100 MB/s**（留出实测峰值余量），持久化 `max_total_speed`。
- `_consume_bandwidth()` 用令牌桶对**所有连接合计**限速。
- 面板显示「上限 100.0 MB/s」（固定值，不再随网速跳动）。
- 早期那版“实际并行随网速跳动”的逻辑已删除，不要再恢复。

### 4.5 队列交互
- 并行下载进行中允许追加、删除未下载项、拖动排序。
- 拖动替换：拖动项与目标项任一方是「下载中」时走 `POST /api/queue/swap`，两者交换位置；被换下的项保留进度、回到等待队列。
- 失败项：行内「重试」按钮 + 面板底部「重试失败（N）」；`POST /api/queue/retry`。
- 待下载/已完成两个页签，编号各自从 01 连续补位。
- 小文件快速完成：`starting` → 收到首块数据才变 `downloading`；待下载页顶部会显示「刚刚完成：xxx」6 秒。

### 4.6 关键接口
| 接口 | 作用 |
| --- | --- |
| `POST /api/queue` | 并入新条目（运行中也可） |
| `POST /api/queue/remove` | 移除条目（正在下载/连接中的拒绝） |
| `POST /api/queue/reorder` | 调整顺序 |
| `POST /api/queue/swap` | 交换两个条目（`a`/`b` 各含 id、version） |
| `POST /api/queue/retry` | 重试失败项（传 id/version 单个；空对象=全部） |
| `POST /api/start` / `pause` / `resume` / `cancel` | 下载控制 |
| `POST /api/boost` | `{enabled:bool}` 极速加速 |
| `POST /api/concurrency` | `{value:int}` 并行数 |
| `GET /api/status` | 快照：running/paused/boost/concurrency/activeLimit/speedCap/netSpeed/queue |

---

## 5. 其它已完成的前端改动

- 行高改为 `min-height:100px` 自适应，修掉了前置 chip 多时被裁切的问题。
- 分类侧栏：三级数量按当前二级站点计数；未选二级时显示两站合计。
- 状态栏队列按钮已移到选择栏「加入下载队列」右侧（y59，已验收）。
- 下载队列「刚刚完成：xxx」横幅被 flex 压缩：加 `.panel-body > *{flex:0 0 auto}` 修好（y60，实测 12px→28px）。
- 侧栏 Fika 兼容性拆成三态（y61）：兼容 587 / 不兼容 38 / 兼容性未知 762，未知不再并进不兼容。
- 旧版本遗留：`.count.dual`、`.status-queue-btn`、`.status-sep` 已删除。

---

## 6. 后端数据要点

- `_resolve_data_dir(root)` 依次尝试：`root/data` → `root.parent/网站快照数据/网站数据` → `root.parent/网站快照数据` → `root/网站快照数据/网站数据` → `root/网站快照数据`。开发目录命中第一个，发布包命中第二个。
- ODDBA 分类是 `app.js` 的 `ODDBA_CAT_RULES` 前端映射，不在 JSON 里。
- `scripts/build_final.py` 只生成 spmod 的 `mods.json`，不处理 ODDBA，也不打发布包。

---

## 7. 发布包

当前 zip：`release\Forge41ModHub_v1.0_20261207.zip`（已重建为 y63，1,716,118 字节，sha256 `7edc98cddc8cd934314047a12c060a372c62f120336ce8a565912ba3f0a8eca3`，可复现构建）

结构：

```text
网站快照数据/网站数据/descriptions.json
网站快照数据/网站数据/mods.json
网站快照数据/网站数据/oddba_mods.json
网站本地服务器/app/app.js
网站本地服务器/app/index.html
网站本地服务器/app/style.css
网站本地服务器/server.py
网站本地服务器/updater.py
网站本地服务器/version.json
网站本地服务器/启动服务器.bat
网站本地服务器/检查更新.bat
```

重建用 `python scripts/build_release.py`（Python zipfile，中文路径更稳；脚本内含 11 条目映射、版本号与 sha256 自检，任一项失败退出码非 0），源文件取 `d:\tkfmodtool` 下的最新文件。不要把 `data/oddba_cookie.txt`、`cache/`、`downloads/` 打进包。

映射关系（源文件都在 `d:\tkfmodtool` 下）：

| 包内路径 | 源文件 |
| --- | --- |
| `网站快照数据/网站数据/mods.json` | `data/mods.json` |
| `网站快照数据/网站数据/oddba_mods.json` | `data/oddba_mods.json` |
| `网站快照数据/网站数据/descriptions.json` | `data/descriptions.json` |
| `网站本地服务器/server.py` | `server.py` |
| `网站本地服务器/app/app.js` | `app/app.js` |
| `网站本地服务器/app/index.html` | `app/index.html` |
| `网站本地服务器/app/style.css` | `app/style.css` |
| `网站本地服务器/启动服务器.bat` | `release/Forge41ModHub_v1.0_20261207/网站本地服务器/启动服务器.bat` |

重建后必须核对：8 个条目、包内 `index.html` 的 `?v=` 为当前版本、每个条目与源文件 sha256 一致、不含上面三类文件。y62 包内字节数：mods 1844332、oddba 911987、descriptions 2869135、server.py 107925、app.js 124891、index.html 9939、style.css 51990、updater.py 14913、version.json 118、检查更新.bat 604、启动服务器.bat 567。

---

## 8. 已知坑（重点）

1. **双实例**：曾同时跑 8899 和 8900，浏览器连到旧后端时新接口返回 `not found`（如“替换下载位置失败：not found”）。改完后确认只有一个监听 8899 的实例。
2. **后台任务失败通知**：升级/重启时被替换掉的旧进程会报 exit -1，这是正常的，先确认 8899 当前实例版本即可。
3. **线上目录不是源码目录**：当前服务从 `release\...\网站本地服务器` 运行，改完源码必须复制过去。
4. **版本缓存**：`index.html` 里 CSS 与 JS 的 `?v=` 必须同时改，否则浏览器用旧缓存。
5. **队列是用户数据**：测试下载请用开发目录 + 临时队列（可备份 `cache/queue.json`、`data/mod_list.sptmodlist`），不要清空/重排正式队列。
6. **429 不要靠加并发硬冲**：已有请求限速 + 冷却；若再出现 429，先检查 `REQ_BURST`、`BASE_CONNS` 与 429 日志。
7. **行内标签对齐/字号**：用户对 UI 数值非常敏感，改动前先量 DOM，截图自审。

---

## 9. 用户硬性要求

- 严格按原话逐条执行，不折中、不降级、不自行发挥。
- 不确定先问，禁止猜测；但已经明确的小改动不要反复确认。
- 未通过实测的项不要汇报“已完成”。
- 回复简短直接。
- 不要生成/恢复被用户否定的方案；本次用户明确要求写交接文档，故更新本文件。

---

## 10. 下一对话提示词（可直接复制）

读 `d:\tkfmodtool\HANDOFF.md`，按第 0 节继续。当前 y63 / 版本 1.0.1（维护性改造完成：清单/版本/自检/CI/维护指南；仓库 rhzswlmm/Forge41ModHub，v1.0.0 与 v1.0.1 均已发布）；y59–y63 都已验收并打进发布 zip。先问用户这轮要做什么，再按第 2 节流程改。当前服务 http://127.0.0.1:8899（只能有一个实例），不要动用户队列。
