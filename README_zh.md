# Astro-Colibri 天文暂现源科研工作台

<!-- 截图展示 -->

<div align="center">

# Astro-Colibri

**统一启动向导 · 交互式 CLI REPL · 全功能 Textual TUI 天文暂现源科研工作台**

<table>
  <tr>
    <td align="center">
      <img src="./docs/screenshots/welcome.png" width="400" alt="全屏 Welcome — Constellation Lettering"><br>
      <sub><b>全屏启动欢迎页</b> · Constellation Lettering（星空连线）</sub>
    </td>
    <td align="center">
      <img src="./docs/screenshots/welcome_rain.png" width="400" alt="全屏 Welcome — Particle Rain Lettering"><br>
      <sub><b>全屏启动欢迎页</b> · Particle Rain Lettering（粒子雨，启动随机切换 / 按 <code>T</code> 切换）</sub>
    </td>
  </tr>
</table>

<p>
  <img src="./docs/screenshots/tui.png" width="820" alt="Astro-Colibri 全功能 Textual TUI 工作台"><br>
  <sub><b>Textual TUI 工作台</b> · 10 个核心功能区、真分页 Event Explorer 与右侧实时 Event Inspector</sub>
</p>

<p>
  <img src="./docs/screenshots/repl.png" width="820" alt="Astro-Colibri 交互式 CLI REPL"><br>
  <sub><b>交互式 CLI REPL</b> · 上下文提示符、自动补全、Rich 表格与查询导出管道</sub>
</p>

</div>

交互式天文数据工作台，提供统一全屏启动向导及平等的 CLI REPL 与全功能 Textual TUI 界面，用于查询、浏览、筛选、分析和导出 Astro-COLIBRI 暂现源事件数据。

<!-- 状态徽章 -->
![Python](https://img.shields.io/badge/python-3.12+-blue)
![Tests](https://img.shields.io/badge/tests-65%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

**版本:** 0.3.0 (UI 重设计) | **Python:** 3.12+ | **测试:** 65/65 全部通过

---

## 快速开始

```bash
# 1. 创建环境
conda create -n acolibri python=3.12 -y
conda activate acolibri

# 2. 克隆并安装
git clone https://github.com/nclear-stem/astro-colibri.git
cd astro-colibri
pip install -e .

# 3. 启动全屏统一向导（Welcome -> UID 认证 -> 初始化 -> CLI / TUI 模式选择）
#    在凭据页可选「单次登录（One-time）」或「保留本机登录（Remember on this machine）」
#    保留本机登录后，下次启动在欢迎页直接 Sign In，无需重新输入 UID
acolibri

# 清除本机保存的登录
acolibri logout

# 预填 UID 或直入 CLI REPL / 全功能 TUI 工作台
acolibri --uid "YOUR_UID"
acolibri --mode tui
acolibri --mode cli
acolibri tui
acolibri repl

# 或使用一次性命令（兼容非交互环境）
acolibri update --days 30
acolibri stats
acolibri tree
acolibri list grb
acolibri show "<event-name>"
```

> 详细安装说明见 [docs/SETUP_zh.md](docs/SETUP_zh.md) 或 [docs/SETUP_en.md](docs/SETUP_en.md)。

---

## REPL 命令

| 命令 | 说明 |
|------|------|
| `schema` | 浏览事件类型、观测站、仪器分类 |
| `stats` | 高级事件统计分布 |
| `list [type]` | 浏览缓存事件，可按类型筛选 |
| `show <name>` | 显示一个事件的完整字段信息 |
| `tree` | 缓存事件的分类树 |
| `update` | 从 Astro-COLIBRI API 拉取最新事件 |
| `filter` | 按类型/观测站/仪器/名称筛选事件 |
| `export` | 导出事件为 XML 或 JSON |
| `save` | 保存指定事件到磁盘 |
| `cone-search` | 按 RA/Dec/半径进行天文锥形搜索 |
| `observer` | 管理观测站位置设置 |
| `query` | 科学工作流：筛选 + 导出管道 |
| `bg` | 后台异步更新任务 |
| `tui` | 启动全功能 Textual TUI 工作台（支持 `dashboard`/`explorer`/`search`/`taxonomy`/`analytics`/`data`/`observer`/`tasks`/`filters`/`history`/`schema`/`stats`/`list`） |
| `log` / `history` | 查看会话日志或浏览历史日志 |
| `help` / `?` | 列出所有命令及说明 |
| `quit` | 退出 REPL |
| `logout` | 清除本机保存的登录 |

> 每个命令的详细用法见 [docs/USAGE_zh.md](docs/USAGE_zh.md) 或 [docs/USAGE_en.md](docs/USAGE_en.md)。

---

## 功能总览

| 类别 | 功能 |
|------|------|
| **REPL** | 模式切换 Shell、上下文提示符、`FileHistory`、`AutoSuggest`、`WordCompleter` |
| **数据** | 50+ 字段事件模型、分类体系（类型/观测站/仪器） |
| **筛选** | `AND`/`OR`/`NOT` 运算符、筛选管道（保存/加载/列表）、6 种筛选函数 |
| **渲染** | Rich 表格、面板、统计图表（月度柱状图、百分比、天区覆盖）、ASCII 横幅 |
| **导出** | XML（`ElementTree` + 美化）、JSON、筛选后导出、批量保存 |
| **启动流程** | 全屏 4 步交互式启动向导：每次启动随机展示多主题动态 ASCII 横幅（`Constellation Lettering` 星空连线 / `Particle Rain Lettering` 粒子雨，按 `T` 可实时切换）、可遮蔽 UID 凭据、6 步真实初始化、CLI/TUI 平等模式选择；严格区分在线/离线带缓存/离线无缓存/UID 被拒绝 4 态，非 TTY 环境不挂起 |
| **登录方式** | 可选 **单次登录**（UID 仅保存在当前会话内存）或 **保留本机登录**（验证通过的 UID 保存到已 git-ignore 的 `data/.credentials.json`，权限 `0600`）。保留登录后可在欢迎页一键 Sign In，并被 `--mode`、`repl`、`tui`、`update` 复用；可在凭据页、TUI Settings、REPL `logout` 或 `acolibri logout` 清除。UID 优先级：`--uid` > `COLIBRI_UID` > 本机保存登录 |
| **TUI** | Textual 8.x 全功能工作台：10 个核心功能区 + Settings/Help、三栏真分页 Event Explorer（移除 50/200 截断）+ 右侧实时 Event Inspector、100% 保留 `Event.display_fields()` 的 Event Detail、Command Palette（`Ctrl+P`）、三档响应式布局 |
| **API** | 同步 + 异步 HTTP、锥形搜索、UID 验证、后台任务 |
| **持久化** | JSON 缓存、会话日志（`.json` + `.log`）、已保存筛选、观测站位置 |
| **可扩展** | 插件系统（自动发现）、3 个扩展钩子（`on_startup`、`before_command`、`after_command`） |

---

## 项目结构

```
astro-colibri/
├── src/acolibri/         # 源码包
│   ├── cli.py            # Typer CLI 入口与组合根
│   ├── startup.py        # 启动状态机、入口路由与 6 步真实初始化
│   ├── workspace.py      # CLI / REPL / TUI 共享的深 Workspace 模块
│   ├── ports.py          # Category-4 外部端口与生产适配器
│   ├── shell.py          # REPL 内核（AstroShell）
│   ├── models.py         # 事件数据模型（Event 数据类与 display_fields）
│   ├── filters.py        # 筛选系统（EventFilter + 工厂函数）
│   ├── client.py         # API 客户端（同步 + 异步、锥形搜索）
│   ├── renderers.py      # Rich 终端渲染（与 TUI 共享统计与详情计算）
│   ├── export.py         # XML/JSON 导出
│   ├── storage.py        # 缓存、会话日志、已保存筛选
│   ├── observer.py       # 观测站位置管理
│   ├── taxonomy.py       # 分类体系构建器
│   ├── plugin.py         # 插件架构（Plugin + PluginManager）
│   ├── util.py           # 共享工具函数
│   ├── tui/              # 全功能 Textual TUI 包（启动向导、主框架、导航、多主题 animated_banner、12 个页面）
│   ├── tui_runner.py     # TUI 子进程启动器（REPL PTY 隔离）
│   ├── commands.py       # 命令注册表
│   ├── classifier.py     # 事件分类
│   ├── _paths.py         # 路径解析（DATA_DIR、PROJECT_ROOT）
│   ├── __init__.py       # 包初始化（__version__）
│   └── __main__.py       # python -m 入口
├── tests/                # 65 个单元与 Textual Pilot 测试（全部通过）
├── docs/                 # 双语文档与界面截图（welcome / welcome_rain / tui / repl）
├── data/                 # 运行时数据（缓存、日志、筛选）
├── Makefile              # install / test / lint / typecheck / clean
├── pyproject.toml        # 构建配置、依赖、元数据
└── .env.example          # COLIBRI_UID 环境变量模板
```

---

## 文档

| 文档 | English | 中文 | 说明 |
|------|---------|------|------|
| 使用手册 | [USAGE_en.md](docs/USAGE_en.md) | [USAGE_zh.md](docs/USAGE_zh.md) | 所有命令的详细用法示例 |
| 搭建指南 | [SETUP_en.md](docs/SETUP_en.md) | [SETUP_zh.md](docs/SETUP_zh.md) | 环境搭建与安装 |
| 项目状态 | [CURRENT_STATE_en.md](docs/CURRENT_STATE_en.md) | [CURRENT_STATE_zh.md](docs/CURRENT_STATE_zh.md) | 项目状态、架构、测试结果 |
| 规格说明 | [document_en.md](docs/document_en.md) | [document_zh.md](docs/document_zh.md) | 原始设计规格 |
| 开发记录 | [process_en.md](docs/process_en.md) | [process_zh.md](docs/process_zh.md) | 8 阶段开发路线图 |
| 未来计划 | [TODO_en.md](docs/TODO_en.md) | [TODO_zh.md](docs/TODO_zh.md) | 短/中/长期计划 |
| API 凭证 | [API_en.markdown](docs/API_en.markdown) | [API_zh.md](docs/API_zh.md) | UID 设置 |

---

## 开发

```bash
make install-dev     # 安装开发依赖（pytest、ruff）
make test            # 运行全部 65 个单元与 TUI Pilot 测试
make lint            # 代码风格检查（ruff）
make typecheck       # 类型注释检查（mypy）
make clean           # 清理构建产物
```

---

## 依赖

| 包 | 最低版本 | 用途 |
|----|---------|------|
| `typer` | 0.15 | CLI 框架 |
| `prompt-toolkit` | 3.0 | REPL 提示符、历史、自动补全 |
| `rich` | 13.0 | 终端渲染（表格、面板、颜色） |
| `textual` | 2.0 | TUI 界面 |
| `requests` | 2.32 | 同步 HTTP API 客户端 |
| `aiohttp` | 3.10 | 异步 HTTP（后台任务） |

---

## 架构要点

- **`src/` 布局**（PEP 517/518）— 标准现代 Python 打包
- **共享深核心** — `StartupSession` 与 `Workspace` 平等驱动 CLI、REPL 与 TUI，统计、筛选、分页与 `Event.display_fields()` 详情渲染保持单一事实来源
- **清晰外部边界** — HTTP、剪贴板与模式启动端口集中在 `ports.py`，由 65 个单元与 Textual Pilot 测试端到端覆盖
- **TUI 子进程隔离** — 从 REPL 启动时通过 `os.forkpty()` 隔离运行并转发 SIGWINCH，避免终端挂死
- **零破坏持久化** — 完全兼容原有 JSON 缓存、会话日志、已保存筛选文件与 HTTP 客户端
