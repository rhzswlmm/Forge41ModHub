<h1 align="center">Forge 4.1 Mod Hub</h1>

<p align="center">SPT 4.1.x 模组的本机浏览与批量下载工具</p>

<p align="center">
  <a href="https://github.com/rhzswlmm/Forge41ModHub/actions/workflows/check.yml"><img src="https://github.com/rhzswlmm/Forge41ModHub/actions/workflows/check.yml/badge.svg" alt="check"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="license: MIT"></a>
  <a href="https://github.com/rhzswlmm/Forge41ModHub/releases"><img src="https://img.shields.io/github/v/release/rhzswlmm/Forge41ModHub" alt="release"></a>
</p>

<p align="center">
  <img src="docs/images/screenshot.png" alt="界面截图" width="90%">
</p>

Forge 4.1 Mod Hub 把 The Forge（sp-mod.com）和 ODDBA（sns.oddba.cn）上的 SPT 4.1.x 模组汇总到一个页面：按分类和关键词查找，查看前置与冲突，勾选后加入下载队列，多连接并行下载到本机。服务只监听 `127.0.0.1:8899`，前端是原生 HTML/CSS/JS，后端只用 Python 标准库。

## 主要特性

- **双数据源** —— 同时索引 The Forge 与 ODDBA，按 SPT 版本过滤 4.1.x。
- **Fika 兼容性三态** —— 兼容 / 不兼容 / 未知；未知单独统计，不并入不兼容。
- **下载队列** —— 多连接分片、并行调度、总速率上限、429 退避、失败重试、断点续传。
- **托管站点适配** —— 按最终托管域名调整连接数（GitHub、Dropbox、pixeldrain 等）；死链和不可达站点在预检阶段直接给出原因。
- **依赖与冲突** —— 前置依赖补全、冲突对提示，选择清单可导出/导入 `.sptmodlist`。
- **自动更新** —— 从本仓库的 GitHub Release 检查新版本，校验 SHA-256，只替换程序文件。

## 快速开始

需要 Windows 10/11 和 Python 3.10+，不需要安装其他依赖。

```powershell
python server.py --no-browser
```

或双击 `启动服务器.bat`，然后打开 <http://127.0.0.1:8899>。

> 同一端口只运行一个实例。端口被占用时服务会自动顺延端口，注意看启动日志里的实际地址。

## 使用

1. 左侧栏按来源、分类、Fika 兼容性筛选，顶部搜索框按名称/作者/说明检索。
2. 勾选模组，点「加入下载队列」，在队列面板点「开始下载」。
3. 有前置缺失或冲突时，入队前会提示；勾选确认后可继续。
4. 标题栏的云下载图标用于检查软件更新；`检查更新.bat` 是命令行入口。

## 配置

| 文件 | 说明 |
| --- | --- |
| `version.json` | 版本号、更新仓库（`owner/name`）、更新资产名、GitHub API 地址 |
| `data/config.json` | 运行时生成：下载目录、并发数、极速模式、总速率上限 |

## 数据来源

The Forge 公开 API（`/api/v0`）与 ODDBA 论坛。快照存放在 `data/`：`mods.json`、`oddba_mods.json`、`descriptions.json`。页面上的「更新数据」会增量重新抓取，抓取脚本在 `scripts/`。数据构建与人工维护项见 [docs/更新mod数据.md](docs/更新mod数据.md)。

## 项目结构

```text
app/          前端页面（index.html / app.js / style.css）
server.py     HTTP 服务、数据加载、下载调度、更新接口
updater.py    更新器
version.json  版本与更新配置
data/         模组快照
scripts/      抓取、构建、自检脚本
docs/         维护与数据说明
```

## 开发

```powershell
python scripts\check_project.py              # 语法、版本一致性、程序清单
python scripts\check_project.py --packages   # 再核对本地构建产物
python scripts\build_release.py              # 完整发布包（含快照）
python scripts\build_update_zip.py           # 更新包（仅程序文件）
```

构建产物可复现：相同源码生成相同的 ZIP 与 SHA-256。推送与合并请求会运行 `.github/workflows/check.yml` 中的自检。发布流程见 [发布与更新.md](发布与更新.md)，更多维护约定见 [docs/维护指南.md](docs/维护指南.md)。

## 许可

代码与文档采用 [MIT 许可](LICENSE)。`data/` 中的模组名称、说明文字和封面链接版权归各原作者，仅作索引元数据收录，不在 MIT 许可范围内；如原作者要求移除，提交 issue 即可。

本项目为个人维护的非官方工具，与 SPT 团队及 Battlestate Games 无关联。
