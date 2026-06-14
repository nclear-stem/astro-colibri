# Astro-Colibri — 当前状态

**版本：** 0.3.0
**Python：** 3.12+
**Conda 环境：** acolibri

---

## 项目状态：已完成（全部 8 个阶段完成）

`docs/process.md` 中定义的全部八个开发阶段均已实现、测试并稳定运行。该项目是一个可用于生产环境的天文 REPL 框架。

---

## 模块概览

| 模块 | 描述 | 行数 |
|------|------|------|
| `cli.py` | Typer CLI 入口点（`acolibri` 命令） | ~60 |
| `shell.py` | REPL 内核，支持模式切换、路由、TUI 子进程、后台任务 | ~600 |
| `models.py` | `Event` 数据类 — 规范的内部表示 | ~120 |
| `filters.py` | `EventFilter`，支持 AND/OR/NOT 逻辑，工厂辅助函数（`by_type`、`by_field` 等） | ~140 |
| `client.py` | 同步 + 异步 API 客户端（`fetch_latest`、`cone_search`、`validate_uid`） | ~180 |
| `renderers.py` | 所有 Rich 渲染 — 表格、面板、统计、横幅、帮助 | ~350 |
| `export.py` | XML（`ElementTree`）+ JSON 导出到字符串/文件 | ~120 |
| `storage.py` | 缓存加载/保存、会话日志、已保存的过滤器管道 | ~170 |
| `observer.py` | `ObservatoryLocation` 数据类，持久化到 `data/observer.json` | ~80 |
| `taxonomy.py` | `Taxonomy` 模式构建器，基于过滤器 + 缓存事件 | ~70 |
| `plugin.py` | `Plugin` 基类 + `PluginManager`，支持自动发现 | ~80 |
| `util.py` | 共享辅助函数：`cached_events`、`find_event`、`option_value`、`parse_limit` | ~50 |
| `tui.py` | Textual 8.x TUI — 5 个屏幕（`SchemaScreen`、`StatsScreen`、`ListBrowserScreen`、`EventListScreen`、`EventDetailScreen`） | ~450 |
| `tui_runner.py` | TUI 的独立子进程入口点 | ~30 |

## 测试

**31 个测试，全部通过。**

| 测试文件 | 测试数 | 测试内容 |
|---------|--------|----------|
| `test_models.py` | 9 | Event 构造、`matches`、`has_field`、`display_fields`、`compact_row`、`normalize`、`is_empty`、`stringify` |
| `test_filters.py` | 10 | 工厂函数、AND/OR/NOT 运算符、组合过滤器、恒等性、边界情况 |
| `test_export.py` | 7 | JSON 字符串/文件、XML 字符串/文件、批量导出、空事件 |
| `test_observer.py` | 4 | 观测站位置的保存/加载/清除/默认值 |

运行：`make test` 或 `pytest tests/`

## 架构决策

- **`src/` 布局**（PEP 517/518）— 所有源代码位于 `src/acolibri/`，测试从已安装的包导入
- **同步 REPL** — 仅网络/后台操作通过 `aiohttp` 使用 `asyncio`
- **TUI 作为子进程运行** — 通过 `shell.py` 中的 `_spawn_with_resize()` 启动（自定义 `os.forkpty()` + `select.select()` I/O 循环 + SIGWINCH 转发）
- **渲染在 `renderers.py`** 中，路由在 `shell.py` 中 — 数据层、显示层和控制层分离
- **`_paths.py`** — 零内部导入解析 `DATA_DIR`/`PROJECT_ROOT`，打破循环依赖链
- **TUI 中的 Widget ID** 仅使用 `[a-zA-Z0-9_-]`（Textual 约束），基于索引的格式（`s_types_0`、`el-5`）
- **事件类型匹配** 使用 `e.event_type.lower() == value.lower()`（读取 `raw["type"]`），而非 `e.matches("type", value)`

## 主要功能

- [x] 交互式 REPL，支持模式切换（`acolibri>` / `schema>` / `stats>` / `help>`）
- [x] Rich 终端渲染（表格、面板、统计、帮助、横幅）
- [x] Textual TUI（模式浏览器、统计浏览器、事件列表、事件详情）
- [x] 支持 AND/OR/NOT 运算符的事件过滤
- [x] 会话日志记录（结构化 `.json` + `.log`）
- [x] 过滤器管道（保存/加载/列出/删除已保存的过滤器）
- [x] XML + JSON 导出
- [x] 锥形搜索（Cone search）
- [x] 观测站位置管理
- [x] 后台异步任务（`bg start` / `bg status` / `bg cancel`）
- [x] 支持自动发现的插件系统
- [x] 扩展钩子（`on_startup`、`before_command`、`after_command`）
- [x] 31 个单元测试

## 已知限制

- TUI 作为子进程运行（而非嵌入 REPL）— 有意为之，避免终端挂起
- 事件列表上限为 200 条
- 锥形搜索需要网络访问 Astro-COLIBRI API
- 不支持 SSH/远程部署
- 无 GUI/Web 界面
