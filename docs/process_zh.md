# Astro-Colibri 开发路线图 (Development Roadmap)

## 第一阶段 — REPL 内核基础 (REPL Kernel Foundation)
目标:
构建核心交互式 shell 环境。

任务:
- 实现基础 REPL 循环
- 添加动态提示符:
  - acolibri>
  - schema>
  - stats>
- 实现模式切换
- 添加:
  - quit（退出）
  - help（帮助）
  - ?（帮助）
- 实现集中式命令路由
- 添加基础命令解析
- 添加上下文相关错误处理
- 实现会话启动流程
- 添加 UID 验证工作流

推荐技术栈:
- Typer
- PromptToolkit
- Rich

重要注意事项:
- 保持所有操作为同步
- 暂不集成 Textual
- 仅专注于 shell 稳定性

预估复杂度:
低到中

**状态: ✅ COMPLETE**
`cli.py` — Typer 入口点；`shell.py` — `AstroShell` 类，包含 `PromptSession`、`FileHistory`、`AutoSuggestFromHistory`、按模式区分的 `WordCompleter`、按模式颜色区分的样式化 `<HTML>` 提示符；通过 `validate_uid()` 进行 UID 验证；带保存提示的退出处理。

---

## 第二阶段 — 事件数据模型与模式系统 (Event Data Model and Schema System)
目标:
构建内部科学事件表示系统。

任务:
- 创建标准化事件模型
- 添加:
  - dataclass（数据类）
  - 或 Pydantic 模型
- 实现模式表示
- 添加分类元数据集合:
  - types（类型）
  - observatories（天文台）
  - instruments（仪器）
- 添加过滤支持
- 添加模式导航逻辑
- 实现扩展的 `show` 命令字段
- 保留完整 URL 渲染

重要注意事项:
- 将事件模型视为规范内部表示
- 保持渲染层与数据层分离

预估复杂度:
中

**状态: ✅ COMPLETE**
`models.py` — `Event` 数据类，包含 `matches()`、`has_field()`、`display_fields()`；`filters.py` — `EventFilter`，支持 AND/OR/NOT 逻辑及工厂函数（`by_type`、`by_observatory`、`by_instrument`、`by_field_contains`）；`taxonomy.py` — `Taxonomy` 模式构建器，从 `filters.json` + 缓存事件构建。

---

## 第三阶段 — 日志与会话持久化 (Logging and Session Persistence)
目标:
添加持久的 shell 行为与会话追踪。

任务:
- 实现结构化会话日志
- 保存:
  - 命令 (commands)
  - 时间戳 (timestamps)
  - 错误 (errors)
  - 模式切换 (mode transitions)
- 添加带时间戳的日志文件
- 将日志保存至:
  - data/
- 添加命令历史支持
- 添加会话恢复辅助函数

重要注意事项:
- 日志记录不应阻塞 REPL
- 为未来异步集成做准备

预估复杂度:
低

**状态: ✅ COMPLETE**
`storage.py` — 结构化字典条目（时间戳、类型、模式、命令、详情）；双输出 `.json` + `.log` 格式；提供 `list_session_logs()` / `load_session_log()` 辅助函数；shell 中的 `log` / `history` 命令。

---

## 第四阶段 — 富终端渲染 (Rich Terminal Rendering)
目标:
改进终端可视化与输出格式化。

任务:
- 添加 Rich 表格
- 添加彩色提示符
- 添加格式化 `show` 输出
- 添加面板渲染
- 添加状态指示器
- 添加格式化帮助系统
- 添加结构化统计显示

重要注意事项:
- 保持渲染模块化
- 避免将渲染逻辑与路由逻辑混合

预估复杂度:
中

**状态: ✅ COMPLETE**
`renderers.py` — `render_event_detail`（10 个分类，字段/值/原始列，`[link]` 高亮 URL）；`render_stats`（摘要标题面板）；`render_help`（分组显示：导航/数据/显示/系统）；`render_event_table`（按类型颜色编码行）；`render_advanced_stats`（月度柱状图、百分比分布、天空覆盖率）；`render_banner`（pyfiglet `ansi_shadow` 字体）。

---

## 第五阶段 — Textual TUI 集成 (Textual TUI Integration)
目标:
构建交互式终端仪表盘与面板系统。

任务:
- 实现 schema（模式）TUI 面板
- 添加键盘导航
- 添加事件选择界面
- 添加统计仪表盘
- 添加多面板布局
- 添加响应式更新
- 添加交互式浏览系统

推荐技术栈:
- Textual

重要注意事项:
- 本阶段 token 消耗极高
- TUI 状态管理复杂性显著增加
- 预期需要大量调试工作

预估复杂度:
高

**状态: ✅ COMPLETE**
`tui.py` — `AstroTUIApp(App)`，包含 5 个屏幕：`SchemaScreen`（3 列 ListView，按类型/天文台/仪器分类）、`StatsScreen`（摘要 + 3 个交互式 ListView 含计数）、`ListBrowserScreen`（类型→事件→详情下钻）、`EventListScreen`（DataTable 使用斑马纹、3 列、200 事件上限）、`EventDetailScreen`（DataTable 字段/值显示）。全部使用 Textual 8.x 模式，包含 CSS class var、`height: 1fr`、`ListItem compact`。TUI 通过 `shell.py` 中的 `tui` 命令启动，使用 `_spawn_with_resize()`（自定义 `os.forkpty()` + `select.select()` + SIGWINCH 转发）。

---

## 第六阶段 — 异步事件与后台任务系统 (Async Event and Background Task System)
目标:
支持异步科学工作流。

任务:
- 添加异步 API 请求
- 添加后台事件获取
- 添加实时更新
- 添加异步安全日志记录
- 添加任务队列处理
- 添加非阻塞 shell 操作

推荐技术栈:
- asyncio

重要注意事项:
- 不要过早引入异步
- 仅对网络和后台操作进行异步化
- 避免不必要地将整个 REPL 变为异步

预估复杂度:
高

**状态: ✅ COMPLETE**
`client.py` — `async_fetch_latest()` 和 `async_validate_uid()`，基于 `aiohttp`；`shell.py` — 后台任务基础设施（`bg start` / `bg status` / `bg cancel`），使用 `asyncio.get_event_loop().run_in_executor()` 实现并发获取任务，`update --async` 标志。

---

## 第七阶段 — 导出与科学工作流功能 (Export and Scientific Workflow Features)
目标:
将 shell 转变为完整的科学工作流环境。

任务:
- 添加 XML 导出
- 添加 JSON 导出
- 添加批量保存支持
- 添加锥形搜索 (cone search)
- 添加观测者位置管理
- 添加过滤管道 (filtering pipelines)
- 添加高级事件统计
- 添加科学查询工作流

预估复杂度:
中到高

**状态: ✅ COMPLETE**
`export.py` — XML 通过 `ElementTree` + `lxml` 美化，JSON 通过 `json.dump`；`observer.py` — `ObservatoryLocation` 数据类，持久化至 `data/observer.json`；`client.py` — `cone_search(ra, dec, radius)`；`storage.py` — `save_filter()` / `load_saved_filters()` / `delete_saved_filter()`；`renderers.py` — `render_advanced_stats()`（月度分布柱状图、百分比分布、天空覆盖率）；`shell.py` — 支持 `export`、`save`、`cone-search`、`observer`、`query` 命令；`filter --save/--load/--list` 管道支持。

---

## 第八阶段 — 稳定性、重构与可扩展性 (Stability, Refactoring, and Extensibility)
目标:
为长期维护和未来扩展做好准备。

任务:
- 重构重复逻辑
- 改进模块化
- 添加插件架构
- 添加扩展钩子
- 改进命令路由抽象
- 添加测试基础设施
- 改进错误恢复
- 优化 TUI 响应性

重要注意事项:
- 优先考虑可维护性而非功能数量
- 保持架构模块化

预估复杂度:
非常高

**状态: ✅ COMPLETE**
已删除死代码文件（`query.py`、`schema.py`）；创建 `util.py`（`cached_events()`、`find_event()`、`option_value()`、`parse_limit()`）；创建 `plugin.py`（`Plugin` 基类、`PluginManager` 带自动发现、`on_startup/before_command/after_command` 钩子）；31 个单元测试，覆盖 4 个测试文件；项目重构为 `src/` 布局（PEP 517/518）；`_paths.py` 用于共享的 DATA_DIR/PROJECT_ROOT；修复 TUI 子进程终端挂起问题（`_spawn_with_resize()`）；添加横幅；所有屏幕已用正确的 Textual 8.x 模式重写（DataTable、zebra_stripes、CSS class var、基于索引的 ID）。

---

# 下一个里程碑 (Next Milestone)

全部 8 个阶段已完成。当前状态请参阅 `CURRENT_STATE.md`，未来路线图请参阅 `TODO.md`。

---

# 推荐开发工作流 (Recommended Development Workflow)

对于每个主要里程碑:

1. 更新:
   - document.md
   - CURRENT_STATE.md
   - TODO.md

2. 创建 git 检查点:
bash git commit -m "implemented repl core"

3. 恢复 Codex 会话:
bash codex continue

4. 恢复项目上下文:
text Read document.md and CURRENT_STATE.md before continuing.

---

# 重要工程建议 (Important Engineering Recommendations)

- 不要一次性生成整个项目
- 增量构建
- 保持架构模块化
- 分离:
  - 路由 (routing)
  - 渲染 (rendering)
  - 数据 (data)
  - 状态管理 (state management)
- 避免过早引入异步复杂性
- 将 Textual 集成视为后期系统
- 使用规范文档作为持久化外部记忆
