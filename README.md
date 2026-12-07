# Forge 4.1 Mod Hub

跑在本机的 SPT 4.1.x 模组浏览与批量下载工具。前端是原生 HTML/CSS/JS，后端只用 Python 标准库，服务只监听 `127.0.0.1:8899`，不对外网开放。

数据来自 The Forge（sp-mod.com）和 ODDBA（sns.oddba.cn）：把两站的 4.1.x 模组汇总到一起，按分类和关键词找，看前置与冲突，选中后加入下载队列，多连接并行下到本地目录。工具只做索引和下载，不托管任何模组文件，也不改游戏本体。

## 功能

- 浏览两个数据源的模组，按 SPT 4.1.x 过滤，支持搜索、排序、收藏、隐藏。
- Fika 兼容性分三档：兼容、不兼容、兼容性未知；未知单独统计，不并入不兼容。
- 下载队列：多连接分片、并行调度、总速率上限、429 退避、失败重试、断点续传。
- 按最终托管站点调整单文件连接数（GitHub、Dropbox、pixeldrain 等）；失效链接和连不上的站点在预检阶段直接报原因。
- 前置依赖自动补全，冲突对提示，选择清单可导出/导入 `.sptmodlist`。
- 从本仓库的 GitHub Release 检查更新，只替换程序文件，数据、缓存和下载目录不动。

## 运行

需要 Windows 10/11 和 Python 3.10 及以上，不装任何第三方包。

1. 解压发布包。
2. 双击 `启动服务器.bat`，或在解压目录执行 `python server.py --no-browser`。
3. 浏览器打开 <http://127.0.0.1:8899>。

同一端口只运行一个实例；端口被占时服务会自动递增端口，注意确认实际地址。

## 配置

- `version.json`：当前版本号、更新仓库（现为 `rhzswlmm/Forge41ModHub`）、更新资产名。
- `data/config.json`：首次运行自动生成，保存下载目录、并发数、极速模式、总速率上限。

## 数据与更新

- 快照数据在 `data/`：`mods.json`（The Forge）、`oddba_mods.json`（ODDBA）、`descriptions.json`（作者原文）。页面「更新数据」会增量重新抓取。
- 软件更新走 GitHub Releases；入口是标题栏的「检查软件更新」，或运行 `检查更新.bat`。
- 更新包经 SHA-256 校验，替换前备份到 `cache/update/backup-<时间戳>/`。
- 发版流程、资产规范和回滚方式见 [发布与更新.md](发布与更新.md)。

## 目录

```text
app/        前端页面（index.html / app.js / style.css）
server.py   服务、数据加载、下载调度、更新接口
updater.py  更新器
version.json  版本与更新配置
data/       模组快照
scripts/    数据抓取、构建、自检
docs/       维护和数据说明
```

## 开发

```powershell
python scripts\check_project.py              # 语法、版本一致性、程序清单
python scripts\check_project.py --packages   # 再核对本地构建产物
python scripts\build_release.py              # 完整发布包（含快照）
python scripts\build_update_zip.py           # 更新包（仅程序文件）
```

推送和合并请求会跑 `.github/workflows/check.yml` 里的同一份自检。构建产物可复现，相同源码生成相同的 ZIP 和 SHA-256。更多维护约定见 [docs/维护指南.md](docs/维护指南.md)，数据抓取和人工维护项见 [docs/更新mod数据.md](docs/更新mod数据.md)。

## 许可

代码和文档采用 [MIT 许可](LICENSE)。`data/` 里的模组名称、说明文字和封面链接版权归各原作者，仅作索引元数据收录，不在 MIT 许可范围内；如原作者要求移除，提交 issue 即可。

本项目为个人维护，与 SPT 团队及 Battlestate Games 无关联。
