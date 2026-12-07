# Forge 4.1 Mod Hub

本地运行的 SPT 4.1.x mod 浏览器 + 批量下载器。原生 HTML/CSS/JS 前端 + Python 标准库后端，只监听本机。

## 功能

- 同时浏览 **The Forge**（sp-mod.com）与 **ODDBA** 两个来源的 mod，按 SPT 版本筛出 4.1.x。
- 分类、搜索、排序、Fika 兼容性三态筛选（兼容 / 不兼容 / 未知）、收藏、隐藏。
- 批量勾选后加入下载队列：多连接分片下载、并行队列、限速、429 退避、暂停/继续、重启续传。
- 按托管商自动调整策略（GitHub / Dropbox / pixeldrain 等），死链和不可达托管当场报明确原因。
- 下载前检查冲突前置、已选 mod 清单（`.sptmodlist`）。
- **自动更新**：从本仓库的 GitHub Releases 检查新版本，只替换程序文件，不动数据、缓存和下载目录。

## 运行

要求 Windows + Python 3.10+（不需要安装任何第三方包）。

```text
双击 启动服务器.bat
```

或命令行：

```powershell
python server.py --no-browser
```

然后打开 <http://127.0.0.1:8899>。只允许一个实例运行。

## 数据

- `data/mods.json`、`data/oddba_mods.json`：4.1.x 的 mod 快照（The Forge 996 条 + ODDBA 391 条）。
- `data/descriptions.json`：The Forge 作者原文说明。
- 页面里的「更新数据」会调用 `scripts/fetch_data.py` 等脚本重新抓取（需要能访问对应站点）。

## 自检

```powershell
python scripts\check_project.py            # 语法 + 版本一致 + 程序清单
python scripts\check_project.py --packages  # 再加：本地包是否落后于源码
```

push/PR 时 GitHub Actions 会自动跑同一份自检（`.github/workflows/check.yml`）。

## 更新

- 当前版本写在 `version.json`（改版本用 `python scripts\bump_version.py --version x.y.z`）。
- 网页标题栏的「检查软件更新」（云下载图标）或 `检查更新.bat` 检查本仓库 Releases。
- 发版流程见 [`发布与更新.md`](发布与更新.md)。

## 目录

```text
app/                 前端（index.html / app.js / style.css）
server.py            HTTP 服务、数据加载、下载器、更新接口
updater.py           更新器（GitHub Releases）
version.json         当前版本 + 更新仓库配置
发布与更新.md         发版与回滚说明
data/                mod 快照数据
scripts/             抓取、打包、自检脚本（见 docs/维护指南.md）
docs/维护指南.md      改代码/加文件/改版本/打包的唯一入口说明
```

## 开源协议

本项目代码以 [MIT 协议](LICENSE) 开源：可自由使用、修改、分发，保留版权与许可声明即可。

注意：`data/` 里的 mod 说明文字、封面图链接等内容来自 The Forge / ODDBA 的各位原作者，版权归原作者，仅作为索引元数据收录；MIT 协议只覆盖本项目自己的代码与文档。如原作者要求下架，请开 issue 或联系仓库所有者。

## 免责声明

个人项目，与 SPT 团队、Battlestate Games 无关。所有 mod 的版权归原作者，本项目只做索引与下载。
