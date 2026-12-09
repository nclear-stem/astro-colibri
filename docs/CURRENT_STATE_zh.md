# Astro-Colibri — 当前状态

**版本：** 0.3.0（UI 重设计完成）
**Python：** 3.12+（已在 conda 环境 `acolibri` / Python 3.12.14 实测）
**Textual：** 8.2.8（`pyproject.toml` 声明 `textual>=2.0`）

---

## 项目状态：UI 重设计全部完成（PR-01 ～ PR-06）

Astro-Colibri 现已升级为具备全屏统一启动流程（带随机多主题动态 ASCII 横幅 `Constellation Lettering` / `Particle Rain Lettering` 的 Welcome → API Credentials → 6 步真实初始化 → CLI/TUI 模式选择）、平等 CLI REPL 与全功能 Textual TUI 入口、共享深 `StartupSession` / `Workspace` 模块、真分页 Event Explorer、100% 保留 `Event.display_fields()` 的 Event Detail、Command Palette（`Ctrl+P`）以及三档响应式布局的天文数据工作台。

本阶段严格遵循 **UI First, Performance Later**：未重写 HTTP 客户端、未迁移 SQLite、未混入性能专项重构。

---

## 模块概览

| 模块 | 职责 |
|------|------|
| `cli.py` | Typer CLI 组合根（`create_cli_app`）、统一启动路由（`--mode`、`--uid`、`repl`、`tui`、非 TTY 安全）及全部原有一次性命令 |
| `startup.py` | `StartupSession` 启动状态机、严格 4 态连接语义（`CONNECTED`、`OFFLINE_CACHED`、`OFFLINE_NO_CACHE`、`UID_REJECTED`）、6 步真实初始化 |
| `workspace.py` | CLI / REPL / TUI 平等复用的核心深模块（分页查询、`EventDetail`、统一统计与分类树、AND/OR/NOT 筛选管道、锥形搜索、更新、导出保存、Observer、后台任务、UID 脱敏会话日志） |
| `ports.py` | Category-4 外部端口及生产适配器（`ColibriClientPort`、`ClipboardPort`、`ModeLauncherPort`） |
| `_analytics.py` / `_detail.py` / `_filter_codec.py` / `_tasks.py` / `_redact.py` | 供 `Workspace` 与 `renderers.py` 共用的内部实现模块 |
| `shell.py` | prompt-toolkit REPL 内核（支持接收已认证 `Workspace` 跳过重复认证，完整保留命令历史、补全、插件钩子及 PTY 隔离 TUI 子进程） |
| `tui/` | 全功能 Textual TUI 包（`wizard.py`、`app.py`、`navigation.py`、`messages.py`、含多主题 `animated_banner.py` 的 `widgets/`、`screens/`，覆盖全部 10 个核心功能区 + Settings/Help + 完整保真 `EventDetailScreen`） |
| `tui_runner.py` | 独立子进程 TUI 启动器，保持 REPL PTY 隔离与 `--events` 向下兼容 |
| `models.py` / `filters.py` / `client.py` / `export.py` / `storage.py` / `observer.py` / `taxonomy.py` / `classifier.py` / `plugin.py` / `renderers.py` / `commands.py` / `util.py` / `_paths.py` | 原有领域、持久化、HTTP 与渲染模块（保持存储格式与 HTTP 实现不变） |

---

## 测试

**65 项测试全部通过**（实测环境：conda `acolibri`，Python 3.12.14，pytest 9.1.1）：

| 测试文件 | 测试数 | 覆盖范围 |
|---------|--------|----------|
| `tests/test_models.py` | 10 | Event 构造、匹配、`display_fields()`、`compact_row()`、`normalize_events()`、工具函数 |
| `tests/test_filters.py` | 10 | 过滤工厂、`&` / `|` / `~` 运算符与组合筛选 |
| `tests/test_export.py` | 7 | JSON / XML 字符串与文件导出、空列表导出 |
| `tests/test_observer.py` | 4 | Observer 保存/加载/清除/默认值 |
| `tests/test_startup_and_cli.py` | 15 | 4 态 UID 语义、`HttpColibriAdapter` 归一化、UID 优先级、6 步真实初始化（零自动 update）、CLI 路由、非 TTY 安全、一次性命令回归、多主题动态 Welcome 横幅与 Textual Pilot 向导测试 |
| `tests/test_event_detail_fidelity.py` | 3 | 宽/中/窄三档响应式布局、260 条事件真分页与详情返回上下文保持、100% `Event.display_fields()` 字段保真与分组双射、单行与全量复制 |
| `tests/test_workspace_core.py` | 5 | Analytics 与 CLI `render_advanced_stats()` 口径一致、AND/OR/NOT 与旧扁平 `saved_filters.json` 双向兼容、Cone Search 校验与非空更新缓存、后台任务协作取消/完成/冲突、Observer 校验、文件覆盖保护、UID 脱敏与 `.repl_history` 保护 |
| `tests/test_tui_workflows.py` | 3 | 端到端 Textual Pilot 工作流：Scientific Search、Taxonomy、Analytics、Data Management、Observer、Task Manager、Saved Filters、Session & History、Command Palette（`Ctrl+P`）、Settings、Help（`F1`）及焦点安全快捷键 |
| `tests/test_login_persistence.py` | 8 | 单次登录与保留本机登录：0600 原子写入、UID 优先级（`--uid` > 环境变量 > 本机保存）、仅保存验证通过的 UID（被拒绝/离线一律不落盘）、欢迎页一键 Sign In、向导/Workspace/`acolibri logout` 清除、`--mode` 与 `update` 复用保存登录 |

说明：当前 conda `acolibri` 环境中未安装 `ruff` 与 `mypy`；已执行 `python -m compileall` 语法校验并通过。

---

## 已知限制

- 保留本机登录的 `data/.credentials.json` 为明文 JSON，仅由 `0600` 权限与 `.gitignore` 保护，未接入系统钥匙串；公用电脑请使用单次登录。
- 后台任务取消沿用原有**拉取后协作取消**机制（拉取完成后丢弃结果不写缓存，不强行中断在途 HTTP 连接）；底层网络与取消机制重构属于下一阶段。
- 剪贴板沿用现有 `pbcopy` 实现，在缺少 `pbcopy` 的平台会安全降级提示不可用。
- 本地缓存与会话日志继续使用 `data/` 下 JSON 格式（SQLite 迁移、索引与 HTTP 连接池留待性能阶段）。
- 锥形搜索与数据更新需连通 Astro-COLIBRI 并通过 UID 验证。
