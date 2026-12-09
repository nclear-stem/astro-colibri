# Astro-Colibri UI 重设计规格

> **项目：** `nclear-stem/astro-colibri`  
> **目标版本：** 0.4.0（建议版本号，最终由维护者决定）  
> **文档状态：** 可执行开发规格  
> **基线：** GitHub `main` 分支；仓库当前 README 标注版本 0.3.0  
> **本阶段主题：** UI First，Performance Later

---

## 1. 项目目标

将 Astro-Colibri 从“以 REPL 命令为主、TUI 仅用于查看部分结果”的混合工具，升级为具有统一启动流程、独立 CLI/TUI 工作模式、完整交互式 TUI 的天文数据工作台。

本次工作的重点是**改变功能的可发现性与操作方式**，不是重写天文数据处理逻辑，也不是性能专项重构。

改造完成后，用户启动 `acolibri`，应当能够完成以下流程：

1. 看到重新设计的 Astro-Colibri Welcome / Splash 页面。
2. 输入 Astro-COLIBRI UID，并完成现有 UID 验证流程。
3. 看到明确的初始化状态与结果。
4. 选择进入 CLI Mode 或 TUI Mode。
5. 在 TUI Mode 中通过菜单、表单、列表、详情面板和操作按钮使用全部现有主要功能，不需要先进入 CLI 输入命令。
6. 在 TUI 中查看事件时，原有完整事件字段信息块必须保留，不能因界面重构而丢失字段、字段值或复制能力。

### 1.1 核心产品原则

- CLI 与 TUI 是两个平等的应用入口。
- CLI 与 TUI 共用现有业务逻辑、数据模型、过滤器、API 客户端和持久化能力。
- TUI 不应通过拼接 CLI 命令文本来实现业务功能；应直接调用现有业务函数或明确的应用层接口。
- TUI 不再是 CLI 执行结果的查看器，而是能够独立完成主要工作流的完整交互界面。
- 保留全部现有 CLI 命令与一次性命令行为。
- 本阶段不做性能优化；只允许为界面接入所必需的最小适配。

---

## 2. 当前仓库基线与实施注意事项

根据当前仓库 README、中文使用手册、`CURRENT_STATE_zh.md` 与主要源文件，当前项目具有以下基础：

- Python 3.12+，Typer CLI，prompt-toolkit REPL，Rich 终端渲染，Textual TUI。
- `src/acolibri/cli.py` 是 Typer 入口。
- `src/acolibri/shell.py` 是 REPL 内核，包含 UID 验证、命令分发、后台任务、插件钩子及 TUI 子进程启动逻辑。
- `src/acolibri/tui.py` 是现有 Textual 应用。
- `src/acolibri/tui_runner.py` 是 TUI 独立子进程入口。
- `src/acolibri/client.py` 提供 `validate_uid()`、`fetch_latest()`、`async_fetch_latest()`、`cone_search()` 等现有 API 能力。
- `src/acolibri/models.py` 提供 `Event` 数据模型；详情字段由 `Event.display_fields()` 提供。
- `src/acolibri/filters.py`、`taxonomy.py`、`classifier.py`、`export.py`、`storage.py`、`observer.py`、`renderers.py` 等模块承载现有业务和数据功能。
- README 声明现有测试为 31 项；实际实施时必须重新运行测试并记录真实结果，不得只引用文档中的历史状态。

### 2.1 当前 TUI 的限制

当前 `tui.py` 主要包括以下屏幕：

- `SchemaScreen`
- `StatsScreen`
- `ListBrowserScreen`
- `EventListScreen`
- `EventDetailScreen`

目前 REPL 的 `tui` 命令只允许 `schema`、`stats`、`list` 三种初始模式。TUI 主要用于浏览，不具备完整的主导航与全功能操作工作区。

当前实现还存在以下 UI 层限制：

- `EventListScreen` 对传入事件列表使用 `events[:200]`。
- `ListBrowserScreen` 每种事件类型最多加入前 50 条记录。
- 事件详情页使用 `Event.display_fields()` 展示字段，并支持复制当前字段和全部字段。
- 当前剪贴板代码直接调用 `pbcopy`，这是现有实现事实；本次不要求展开跨平台剪贴板性能或平台层重构，但不能因此移除复制功能。

### 2.2 UID 与连接状态的准确语义

项目使用的是 `COLIBRI_UID`，不是传统的用户名/密码登录系统。UI 文案应称为：

- `Astro-COLIBRI UID`
- `API Credentials`
- `API Connection`

不要自行设计并宣称存在服务器 Session、OAuth、用户名/密码认证等当前仓库没有的认证机制。

现有 `client.validate_uid()` 会通过现有 API 请求进行验证。它有一个需要 UI 正确表达的行为：

- 服务端明确拒绝 UID 时，返回验证失败。
- 网络不可达或请求异常时，现有实现会返回可继续使用本地缓存的结果，并附带 `Could not reach...` 提示。

因此 UI 必须区分：

1. **Connected / UID verified**：API 请求成功，UID 已验证。
2. **Offline / Local cache available**：当前无法连通 API，但允许在有本地缓存时进入离线工作区。
3. **UID rejected**：服务端拒绝 UID，提示重新输入。
4. **No local data**：无法连接 API 且没有可用本地缓存，明确提示哪些远程操作暂不可用。

不得将第 2 种状态显示为“UID 已成功验证”或绿色 Connected。

### 2.3 依赖版本核对

当前 `pyproject.toml` 声明 `textual>=2.0`。仓库状态文档中出现过不同的 Textual 版本描述。实现时应以当前检出的 `pyproject.toml` 和实际安装环境为准，不要仅根据 README 或状态文档升级、降级或锁定 Textual 版本。本阶段不应为了 UI 重构随意增加大型依赖。

---

## 3. 总体启动体验

### 3.1 启动状态机

启动流程按以下状态推进：

```text
START
  |
  v
WELCOME
  |
  v
UID_INPUT
  |
  v
UID_VALIDATING
  |------------------------------|
  |                              |
  v                              v
UID_VERIFIED                 API_UNAVAILABLE
  |                              |
  |                              v
  |                       LOCAL_CACHE_CHECK
  |                              |
  |                    |---------|---------|
  |                    |                   |
  |                    v                   v
  |              CACHE_AVAILABLE       NO_CACHE
  |                    |                   |
  |                    |             RETRY / EXIT
  |                    |
  |--------------------|
           |
           v
     INITIALIZING
           |
           v
      MODE_SELECT
        /     \
       v       v
   CLI_MODE  TUI_MODE
```

明确要求：

- `UID_VERIFIED` 和 `API_UNAVAILABLE` 必须是不同状态。
- 本地缓存检查只能表示当前缓存是否存在/可读取，不应假装已完成远程同步。
- 不要为了显示初始化动画而执行没有必要的 API 请求。
- 启动时不应自动触发全量 `update`；数据更新由用户在工作区中主动发起。
- 在任何步骤按 `Ctrl+C` / `Esc` 时，行为应稳定、可预测，不得留下终端状态异常。

### 3.2 Screen 01 — Welcome / Splash

目标：建立统一的应用入口和清晰的品牌识别。

建议呈现：

- Astro-Colibri 名称与版本号。
- 简洁的天文主题 ASCII / Unicode Logo 或终端图形元素。
- 副标题：`Astronomical Transient Research Workspace`。
- 一句简短说明：查询、浏览、筛选、分析及导出 Astro-COLIBRI 暂现源事件。
- `Continue` 操作提示。

设计要求：

- 以终端原生排版实现，不依赖在线图片或远程资源。
- 深色主题优先，但必须保证 ANSI 色彩不足时仍可读。
- 适配较小终端尺寸；内容不能溢出或破坏布局。

### 3.3 Screen 02 — API Credentials

页面标题：`Connect to Astro-COLIBRI`

主要内容：

- UID 输入框。
- 输入值默认可遮蔽，并允许用户切换显示/隐藏。
- `Connect` / `Validate` 操作。
- `Use COLIBRI_UID from environment` 状态提示（环境变量存在时）。
- 说明 UID 用途的简短帮助文本。
- 网络错误、UID 被拒绝、输入为空等状态的内联错误提示。

UID 来源优先级建议：

1. 显式 CLI 参数 `--uid`。
2. 环境变量 `COLIBRI_UID`。
3. 用户在此页面输入。

本阶段不新增明文凭据持久化功能。若仓库已有安全凭据存储能力，可先审查后决定是否接入；不得为了添加“Remember UID”而将 UID 明文写入普通日志、历史记录或不受保护的配置文件。

交互要求：

- 空 UID 不可提交。
- 验证期间显示真实的加载状态，避免重复提交。
- UID 无效时保留输入框并允许重试。
- 网络不可达时，根据本地缓存情况提供 `Continue Offline` 或 `Retry`。
- 离线继续时明确告知远程查询、更新和锥形搜索不可用；本地浏览、筛选、统计、导出等操作可在数据允许的情况下继续。

### 3.4 Screen 03 — Initialization

页面标题：`Preparing your workspace`

只展示真实发生的初始化步骤，例如：

1. Resolve API UID / connection state。
2. Load local event cache。
3. Build taxonomy and event counts。
4. Load observer settings and saved filters（如当前启动流程确实执行）。
5. Initialize existing plugin lifecycle（如当前插件初始化可从独立 TUI 入口安全复用）。
6. Prepare workspace.

每一项必须有真实状态：`Pending`、`Running`、`Done`、`Warning` 或 `Failed`。

不要在没有真实操作时显示虚假的进度百分比。若某步骤失败但不影响进入本地工作区，应显示 Warning 并允许继续；若关键步骤失败，应提供 Retry / Back / Exit。

### 3.5 Screen 04 — Mode Selection

页面标题：`Choose your workspace`

提供两个清楚、平等的选项：

**CLI Mode**
- 进入现有 prompt-toolkit REPL。
- 保留命令历史、补全、模式提示、命令分发及插件钩子。
- 面向偏好命令行的用户。

**TUI Mode**
- 直接进入全功能 Textual Workspace。
- 用户无需先输入 CLI 命令。
- 面向以菜单、列表、表单、详情和状态面板完成工作的用户。

TUI 可以作为推荐默认项，但不能隐藏或弱化 CLI。

---

## 4. CLI / TUI 启动和兼容性要求

### 4.1 推荐入口行为

建议实现以下入口语义：

| 命令 | 预期行为 |
|---|---|
| `acolibri` | 交互式启动流程：Welcome → UID → Initialization → Mode Selection |
| `acolibri --uid <UID>` | 使用指定 UID 预填充启动流程，然后验证并进入模式选择 |
| `acolibri --mode cli` | 完成 UID/连接初始化后直接进入现有 REPL |
| `acolibri --mode tui` | 完成 UID/连接初始化后直接进入全功能 TUI |
| `acolibri repl` | 显式进入现有 CLI REPL |
| `acolibri tui` | 显式启动全功能 TUI |
| `acolibri update ...` | 保持现有一次性 CLI 命令行为 |
| `acolibri stats` 等现有命令 | 保持现有一次性 CLI 命令行为 |

如果 Typer 当前版本或命令注册方式不适合在根 callback 中实现上述组合，可以调整命令路由，但必须保持表格中已有命令的语义。不要让 `--mode` 与现有子命令参数产生歧义。

### 4.2 非交互环境

当没有可用 TTY（例如重定向输入、CI、脚本调用）时：

- 不得强行进入 Textual 向导或等待用户交互。
- 现有一次性 CLI 命令照常执行。
- 无子命令启动时，应输出清楚的非交互提示和可用选项，或按显式文档化的兼容策略启动 REPL；不得挂起等待。

### 4.3 子进程与终端隔离

当前项目通过独立子进程运行 TUI，并有终端尺寸转发等逻辑。此次不要求移除该隔离机制。

优先在现有 `tui_runner.py` / `shell.py` 结构上完成独立 TUI 启动能力。除非测试证明必须调整，否则不要在本阶段重写 PTY、信号处理或终端恢复实现。

---

## 5. TUI 主工作区信息架构

### 5.1 总体布局

采用统一的工作台布局：

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ ASTRO-COLIBRI                  API ● CONNECTED       Cache ● READY  UTC     │
├──────────────────┬──────────────────────────────────────┬───────────────────┤
│ WORKSPACE        │ MAIN WORK AREA                       │ EVENT INSPECTOR   │
│                  │                                      │ (optional panel)  │
│ ▸ Dashboard      │ Current page title                   │                   │
│   Event Explorer│ Search / filters / forms / tables     │ Selected event    │
│   Scientific     │                                      │ summary           │
│     Search       │                                      │                   │
│   Taxonomy       │                                      │ Quick actions     │
│   Analytics      │                                      │                   │
│   Data           │                                      │                   │
│     Management   │                                      │                   │
│   Observer       │                                      │                   │
│   Task Manager   │                                      │                   │
│   Saved Filters  │                                      │                   │
│   Session        │                                      │                   │
│     & History    │                                      │                   │
│                  │                                      │                   │
├──────────────────┴──────────────────────────────────────┴───────────────────┤
│ STATUS: 1,248 cached events     TASKS: 0     F1 Help  Ctrl+P Commands  Q Back │
└─────────────────────────────────────────────────────────────────────────────┘
```

实际可按终端宽度自适应：

- 宽终端：左侧导航 + 中央工作区 + 右侧事件详情/Inspector。
- 中等终端：左侧导航 + 中央工作区；Inspector 以弹出详情或独立 Screen 显示。
- 窄终端：导航可折叠；详情使用单列布局。

### 5.2 全局区域

**顶部状态栏**至少显示：

- 应用名与版本。
- API 状态：Connected / Offline / UID Rejected / Unknown。
- 本地缓存状态及当前事件数量（能可靠读取时）。
- 后台任务数量或状态。
- 时间基准提示（UTC）。

**左侧主导航**必须让所有主要功能可见，不要求用户记忆 CLI 命令。

**中央工作区**显示当前功能页面及交互内容。

**右侧 Inspector**用于展示当前选中事件的简要信息或上下文；窄屏时允许隐藏。

**底部状态栏**显示当前页面快捷键、帮助提示和操作反馈。

### 5.3 主导航清单

建议固定主导航如下：

1. Dashboard
2. Event Explorer
3. Scientific Search
4. Taxonomy & Catalog
5. Analytics
6. Data Management
7. Observer
8. Task Manager
9. Saved Filters
10. Session & History

系统区：

- Settings（本阶段只包含已经存在或 UI 必需的设置，不要借机扩展成新的配置平台）。
- Help & About。

插件：

- 继续初始化和执行现有插件系统及生命周期钩子。
- 本阶段不必新增一套完整的动态 TUI 插件 UI API；除非现有插件接口已经提供此能力。

---

## 6. TUI 页面与功能规格

### 6.1 Dashboard

显示工作区摘要：

- 本地缓存事件总数。
- 已识别事件类型数量。
- 观测站数量。
- 仪器数量。
- 最近使用/最近查看事件（若已有可靠来源）。
- 最近数据更新时间（只有存在可靠时间戳时显示）。
- 当前后台任务状态。
- 快捷入口：Browse Events、Search Events、Update Data、Statistics。

Dashboard 不应在打开时自动触发远程数据更新。

### 6.2 Event Explorer

提供完整的事件浏览流程：

- 浏览全部缓存事件。
- 按事件类型查看。
- 搜索事件名称/标识符。
- 排序（仅对当前数据模型支持的字段提供）。
- 分页或分批加载。
- 选择事件并查看详情。
- 单条事件 Save / Export / Copy。
- 多选事件并批量 Save / Export（若现有 save/export 方法支持批量操作）。
- 空结果、无缓存、加载失败状态。

重要要求：

- 移除 UI 层 `events[:200]` 和 `[:50]` 这类硬编码截断作为最终行为。
- 对大量记录使用分页、按需填充或滚动加载；不要把“全部加载并同时渲染到 DataTable”当作分页。
- 不改变底层数据规模或缓存结构；分页只解决界面展示问题。
- 表格至少保留事件名称、时间、类型等当前可用核心列。

### 6.3 Event Detail — 完整事件信息

此页面是本次改造的强制保留项。

当前事件详情使用 `Event.display_fields()` 产生字段列表。重设计后必须继续以该模型/接口为字段来源，或提供经过测试的等价适配；不得重新手写一份不完整字段白名单。

必须满足：

1. 展示 `display_fields()` 返回的全部字段。
2. 字段顺序、名称和值与现有详情语义一致。
3. 不因屏幕空间不足而丢弃字段；使用滚动、分组或展开结构展示。
4. 保留当前字段行复制能力。
5. 保留复制全部字段能力。
6. 提供返回事件列表的自然导航。
7. 提供现有业务逻辑支持的 Save / Export 操作。
8. 可选提供右侧 Inspector 的摘要视图，但摘要不能替代完整详情页。

可优化视觉呈现：

- 顶部：事件名称、类型、时间等最重要的标识信息。
- 主体：Field / Value 两列，完整展示所有字段。
- 可按字段类别分组，但必须验证分组后的字段集合与 `display_fields()` 完全一致。
- 长文本、多行值可换行或展开，不能静默截断。

测试必须使用包含大量字段、空值、长文本和特殊字符的 Event 样例，比较 UI 展示字段集合与 `Event.display_fields()` 的结果。

### 6.4 Scientific Search

汇总现有查询能力：

**Cone Search 表单：**

- RA（度）。
- Dec（度）。
- Radius（度）。
- Days / Time Window。
- 使用当前 UID 执行现有 `cone_search()`。
- 展示参数校验错误、网络错误、零结果和结果列表。
- 结果按现有实现规则更新缓存，不自行另造数据写入路径。

**Query Workflow：**

- 组合现有筛选条件。
- 支持当前已实现的类型、观测站、仪器、名称/字段条件。
- 如果现有过滤器支持 AND / OR / NOT，则 UI 提供相应组合能力；不得只实现 AND 而丢失底层已有的逻辑能力。
- 可选指定 JSON / XML 导出和目标路径，调用现有导出能力。

### 6.5 Taxonomy & Catalog

提供：

- Schema：事件类型、观测站、仪器三个维度。
- 分类树：复用现有 `taxonomy` / `classifier` / `render_tree` 数据语义。
- 每个类型/观测站/仪器可查看匹配事件数量。
- 选择某一分类项后，可跳转 Event Explorer 并应用对应筛选条件。

### 6.6 Analytics

复用现有 `stats` / advanced statistics 能力，展示：

- 总事件数。
- 类型分布。
- 观测站分布。
- 仪器分布。
- 月度事件数量分布（如果现有统计逻辑能提供）。
- 天区覆盖相关统计（如果现有统计逻辑能提供）。

本阶段以现有统计结果为基准。可以调整布局和可读性，但不要在本阶段引入复杂图表引擎或更改科学统计口径。

### 6.7 Data Management

提供三个一级操作：

**Update Data**

- Days。
- Event Type（可选）。
- Observatory（可选）。
- Instrument（可选）。
- Start / Cancel / View status（取消仅在现有后台任务机制允许时开放）。
- 完成后显示新增/保存事件数（按现有结果可确认的数量显示）。

**Save Events**

- 当前选中事件。
- 当前选中多条事件。
- 按名称选择。
- 全部事件（若现有功能支持）。
- 选择 JSON / XML（按现有 save 能力支持范围呈现）。

**Export Events**

- JSON / XML。
- 全部或当前筛选结果。
- 目标路径。
- 覆盖文件前确认。
- 完成/失败反馈。

### 6.8 Observer

复用 `observer.py`：

- 查看当前观测者配置。
- 设置名称。
- 设置纬度、经度。
- 设置海拔。
- 保存。
- 清除。
- 验证经纬度与海拔输入范围。

不在本阶段实现新的天文可见性计算引擎；仅接入当前已有能力。

### 6.9 Task Manager

把现有 `bg start` / `bg status` / `bg cancel` 能力做成图形化入口：

- 启动后台数据更新。
- 查看任务类型、状态、开始时间、进度/结果（仅展示后台任务真实提供的信息）。
- 取消任务（仅在现有实现确实支持取消时启用）。
- 显示错误详情。

不能只把 CLI 命令文本显示在屏幕上；用户必须通过 TUI 控件直接执行操作。

### 6.10 Saved Filters

复用现有保存筛选管道能力：

- 列出已保存过滤器。
- 加载过滤器。
- 保存当前过滤条件为新名称。
- 删除过滤器前确认。
- 加载后跳转 Event Explorer 并显示结果。

### 6.11 Session & History

复用当前 session log / history 存储：

- 查看当前会话的命令/操作历史（按已有日志结构可提供的内容）。
- 浏览历史日志文件。
- 查看错误记录（如现有日志包含）。
- 保留 CLI 命令历史文件，不因 TUI 引入而清空或覆盖。

### 6.12 Settings / Help

本阶段只实现 UI 启动和导航所必需的设置：

- 当前 UID 来源/连接状态。
- 显示版本与依赖信息（能可靠读取时）。
- 主题切换（若实现，至少支持默认主题与高对比度/终端兼容方案）。
- 快捷键说明。
- 项目使用帮助。

不要在本阶段启动完整 Settings Manager 重构；那属于后续可独立讨论的工作。

---

## 7. 全局交互与快捷键

建议默认快捷键：

| 快捷键 | 操作 |
|---|---|
| `F1` | 打开帮助/快捷键说明 |
| `Ctrl+P` | 打开 Command Palette |
| `Ctrl+K` | 聚焦全局搜索（如实现） |
| `Tab` / `Shift+Tab` | 在交互控件间切换焦点 |
| `Enter` | 确认/打开所选项目 |
| `Esc` | 关闭弹窗/返回上一层（根页面除外） |
| `q` | 在非文本输入焦点时返回/退出当前页面 |
| `c` / `y` | 复制当前选中项（遵循现有复制语义） |
| `a` | 在 Event Detail 复制全部字段 |

注意：

- 文本输入框聚焦时，不得让普通字母快捷键吞掉用户输入。
- 破坏性操作（清除 Observer、删除 Saved Filter、覆盖文件等）必须确认。
- 命令面板搜索的是应用可用动作，动作执行时直接调用对应功能处理器，不应通过模拟键盘输入 CLI 命令实现。

### 7.1 Command Palette

使用 `Ctrl+P` 打开全局命令面板，支持模糊搜索功能名称和动作，例如：

- Open Dashboard
- Browse Events
- Open Cone Search
- Update Latest Events
- Open Statistics
- Export Events
- Configure Observer
- Open Task Manager
- Open Session History

Command Palette 作为导航和动作快捷入口，不取代左侧主导航。

### 7.2 全局状态栏

最少显示：

```text
API: CONNECTED | CACHE: READY | EVENTS: 1,248 | TASKS: 0 | UTC
```

示例中的数值仅作界面参考。实际数值必须从应用状态中读取，不得写死。

---

## 8. 代码文件改造映射

以下是建议的逐文件实施计划。编码 Agent 在开始修改前必须重新检查仓库，确认文件仍存在且接口未变化。

| 文件 | 本阶段职责 | 处理原则 |
|---|---|---|
| `src/acolibri/cli.py` | 统一启动路由；识别默认交互启动、`--mode`、`repl`、`tui` 及一次性命令 | 保留所有现有 Typer 命令语义；小步修改 |
| `src/acolibri/shell.py` | 保留现有 REPL；复用 UID 验证、插件生命周期和命令处理能力 | 不重写 CLI；尽可能抽取可共享的初始化入口，但不重复业务逻辑 |
| `src/acolibri/tui.py` | 构建全功能 TUI App、主导航、各功能页面、状态栏和详情页面 | 以现有 Screen 为基础演进；不要简单删除旧屏幕 |
| `src/acolibri/tui_runner.py` | 支持从统一启动器独立启动全功能 TUI，并传入 UID/初始化状态/启动参数 | 优先保留当前子进程隔离和终端恢复方案 |
| `src/acolibri/client.py` | 复用 `validate_uid()`、`fetch_latest()`、`cone_search()`、现有异步请求 | 本阶段不改 HTTP 实现、不做连接池或性能改造 |
| `src/acolibri/models.py` | 提供 Event 数据模型和 `display_fields()` | 不缩减字段、不改变科学字段语义 |
| `src/acolibri/filters.py` | 提供现有过滤条件组合与过滤执行 | 直接复用，UI 只负责收集参数 |
| `src/acolibri/taxonomy.py` | 提供 schema 和统计分类数据 | 复用现有逻辑 |
| `src/acolibri/classifier.py` | 提供分类树/分类能力 | 复用现有逻辑 |
| `src/acolibri/export.py` | 提供 JSON / XML 导出 | 复用现有逻辑 |
| `src/acolibri/storage.py` | 缓存、session logs、saved filters | 不变更存储格式，不迁移 SQLite |
| `src/acolibri/observer.py` | Observer 配置读写 | 复用现有能力 |
| `src/acolibri/renderers.py` | 复用已有统计、详情和帮助格式化语义 | 允许适配 UI 呈现，不改变业务结果 |
| `src/acolibri/commands.py` | 更新帮助描述和命令注册说明 | 让帮助文档与新的 TUI 入口一致 |
| `tests/` | 增加启动、模式切换、TUI 页面和功能适配测试 | 不删除原有测试；覆盖现有行为回归 |
| `README.md` / `README_zh.md` | 更新 Quick Start 与新启动模式 | 同步中英文文档 |
| `docs/USAGE_zh.md` / `docs/USAGE_en.md` | 更新启动流程、CLI/TUI 操作方式 | 现有 CLI 用法继续保留 |
| `docs/CURRENT_STATE_zh.md` / `docs/CURRENT_STATE_en.md` | 更新 TUI 状态与限制 | 仅在功能真正完成后更新 |

### 8.1 可以新增的模块（按需要）

如果 `tui.py` 继续增长到难以维护，可以在不改变现有外部 API 的前提下拆分：

```text
src/acolibri/
├── startup.py                 # Welcome / UID / initialization / mode selection
└── tui/
    ├── __init__.py
    ├── app.py                 # AstroTUIApp 与全局布局
    ├── navigation.py          # Sidebar / route registry
    ├── widgets/
    │   ├── status_bar.py
    │   ├── command_palette.py
    │   └── event_inspector.py
    └── screens/
        ├── dashboard.py
        ├── event_explorer.py
        ├── event_detail.py
        ├── scientific_search.py
        ├── taxonomy.py
        ├── analytics.py
        ├── data_management.py
        ├── observer.py
        ├── task_manager.py
        └── history.py
```

这只是建议目录，不要求一次性创建所有文件。优先保持简单，避免为了“架构整洁”进行无收益的大规模移动。

---

## 9. 分阶段开发计划 / PR 拆分

### PR-01 — 启动入口与状态机

范围：

- Welcome 页面。
- UID 输入及验证状态。
- 初始化步骤。
- CLI / TUI 模式选择。
- `--uid`、环境变量 `COLIBRI_UID` 兼容。
- 默认交互启动与非交互启动分流。

验收：

- `acolibri` 在交互终端中进入新向导。
- 有效 UID 可以进入模式选择。
- 无效 UID 可以重试。
- 网络不可达时能明确显示 Offline 状态，并依据本地缓存决定是否允许离线进入。
- `acolibri --mode cli` 能进入原有 REPL。
- `acolibri --mode tui` 能直接启动 TUI。
- `acolibri repl` 能显式启动原有 REPL。
- 所有现有一次性命令仍可执行。
- 无 TTY 时不会卡在交互向导。

### PR-02 — TUI 主框架与导航

范围：

- 统一主布局。
- 左侧导航。
- 顶部 API / Cache / Task 状态栏。
- 中央工作区路由。
- 底部快捷键提示。
- 窄屏布局适配。

验收：

- 用户从模式选择进入 TUI 后直接看到 Dashboard。
- 左侧菜单包含全部规划中的主要模块。
- 页面切换不需要离开 TUI 或输入 CLI 命令。
- 当前选中页面、焦点、返回行为清楚且稳定。

### PR-03 — Event Explorer 与完整 Event Detail

范围：

- 全量事件浏览能力。
- 类型筛选、搜索、分页。
- 单击/回车进入详情。
- 右侧 Inspector（可选）。
- 完整 Event Detail。
- Copy row / Copy all / Save / Export。

验收：

- 不再以 50 或 200 条作为隐式永久上限。
- 分页切换和计数准确。
- `Event.display_fields()` 的所有字段完整显示。
- 复制单行和复制全部字段测试通过。
- 从详情返回后保留合理的列表上下文（当前页、过滤条件和选择位置）。

### PR-04 — Scientific Search / Taxonomy / Analytics

范围：

- Cone Search 表单。
- Query Workflow。
- Schema。
- Classification Tree。
- Statistics 页面。
- 分类项跳转到 Event Explorer。

验收：

- 所有现有查询参数有对应 UI 控件。
- 输入校验与错误消息完整。
- 统计值与现有 CLI / renderer 结果一致。
- 不改变统计口径。

### PR-05 — Data Management / Observer / Task Manager / Saved Filters / History

范围：

- Update Data 表单。
- Save / Export 操作。
- Observer 读写。
- 后台任务操作。
- 已保存筛选管道。
- Session & History 页面。

验收：

- 各操作直接调用现有业务能力。
- 有成功、失败、取消、空状态反馈。
- 破坏性动作有确认。
- 已保存筛选器和 Observer 配置可正确读取和保存。
- CLI 原有同等功能仍然有效。

### PR-06 — Command Palette / UI polish / 文档与回归

范围：

- Command Palette。
- 快捷键冲突检查。
- 空状态、错误状态、加载状态统一。
- TUI 视觉细节。
- README 与使用手册更新。
- 全量回归。

验收：

- 主要功能可通过左侧导航找到，也可通过 Command Palette 搜索。
- 键盘与鼠标操作均可用（Textual 控件支持范围内）。
- 输入框聚焦时不会误触发全局字母快捷键。
- README 的启动说明与真实行为一致。
- 所有原有测试及新测试通过。

---

## 10. 测试与质量门槛

### 10.1 启动流程测试

至少覆盖：

- 无 UID、命令行 `--uid`、环境变量 `COLIBRI_UID` 三种 UID 来源。
- UID 验证成功。
- UID 被拒绝。
- API 网络不可达且有缓存。
- API 网络不可达且无缓存。
- 用户重新输入 UID。
- 用户选择 CLI。
- 用户选择 TUI。
- 显式 `--mode cli` / `--mode tui`。
- 非交互 TTY 场景。
- `Ctrl+C` / `Esc` 退出和终端恢复。

### 10.2 功能映射测试

每个主要 TUI 控件都必须能触发真实功能处理器，并有对应测试或可自动化验证路径。禁止只做静态菜单或展示样例数据。

### 10.3 Event Detail 保真测试

对测试 Event：

- 获取 `expected = list(event.display_fields())`。
- 获取 Event Detail 页面用于渲染的字段数据。
- 验证字段数量、字段名、字段顺序和值均一致。
- 验证空值、长文本、Unicode、特殊字符没有丢失。
- 验证 Copy All 结果包含全部字段。

### 10.4 回归

至少执行：

```bash
make test
make lint
make typecheck  # 仅当项目 Makefile 提供该目标时执行
```

如果某个目标不存在，记录实际可用的检查命令，不要伪造成功结果。

必须保证现有一次性 CLI 命令仍然工作，包括但不限于：

```bash
acolibri update --days 30
acolibri stats
acolibri tree
acolibri list grb
acolibri show "<event-name>"
```

测试时应使用 mock 或 fixture，避免无意中向真实 API 发送大量请求。

---

## 11. 本阶段明确不做的事情

以下全部放到下一阶段，不属于本次 UI 重设计验收范围：

- HTTP 客户端重写、HTTPX 迁移或连接池优化。
- 同步/异步网络架构统一。
- 网络重试策略专项重构。
- 后台任务取消机制的底层重构（如果 UI 发现当前取消能力不可靠，应如实禁用或标注，不要在本阶段大幅重写）。
- JSON 缓存迁移 SQLite。
- 缓存格式升级、索引系统或数据库 Schema 设计。
- CPU、内存、渲染性能专项优化。
- 统计算法或天文学数据模型重写。
- 新增 Plotly、Astropy 等科学可视化依赖。
- Web GUI / FastAPI / 桌面 GUI。
- 新认证协议、OAuth 或用户密码系统。
- 全新的配置管理框架。

允许的最小适配：

- 为 TUI 调用现有业务函数增加薄包装。
- 为启动向导建立必要的状态对象。
- 为 TUI 页面传递 UID、缓存事件或任务状态。
- 为现有功能增加必要的输入校验、结果反馈和 UI 测试。
- 如 Textual 交互需要，使用其现有 worker / async 支持包装现有调用，但不改变底层客户端实现或执行性能专项改造。

---

## 12. 完成定义（Definition of Done）

只有满足以下全部条件，才能认为本次 UI 重设计完成：

- [ ] `acolibri` 提供完整 Welcome → UID → Initialization → Mode Selection 流程。
- [ ] UID、离线、API 错误状态准确且清晰。
- [ ] CLI 与 TUI 可以独立启动。
- [ ] 原有 CLI REPL 与一次性命令保持兼容。
- [ ] TUI 不需要先输入 CLI 命令即可完成全部主要现有工作流。
- [ ] 所有主要功能在导航中可见。
- [ ] Event Detail 完整保留 `Event.display_fields()` 的全部信息。
- [ ] 详情页复制单行和全部字段的功能保留。
- [ ] 事件浏览不再使用隐藏的 50 / 200 条硬编码上限；采用清晰分页或分批展示。
- [ ] Update、Cone Search、Export、Save、Observer、Task、Saved Filters、History 均有真实交互入口。
- [ ] 现有插件生命周期行为没有被无意删除。
- [ ] 所有新旧测试通过。
- [ ] README 和使用手册与实际行为一致。
- [ ] 本阶段没有混入 HTTP、缓存、数据库和算法性能重构。

---

## 13. 可直接交给编码 Agent 的总控 Prompt

将下面内容整体交给 Claude Code、Codex 或其他能够读取本地仓库并执行代码修改的编码 Agent：

```text
你现在负责实施 Astro-Colibri 仓库的 UI 重设计。

请先完整阅读仓库中的 UI_REDESIGN_SPEC.md，并将它视为本阶段的产品与实施验收规格。

目标：将 Astro-Colibri 从“CLI/REPL 主导、TUI 仅查看部分结果”的工具，升级为具有统一启动向导、独立 CLI/TUI 模式和全功能 Textual 工作台的应用。

强制原则：
1. 先审计当前仓库代码，再制定文件级实施计划；不要假设文档中的代码细节一定与当前 checkout 完全一致。
2. 不要删除、弱化或破坏任何现有 CLI 命令、一次性命令、REPL 补全、历史记录或插件生命周期。
3. CLI 和 TUI 必须是平等入口，共用现有业务逻辑。
4. TUI 必须可以独立使用全部主要功能，不再要求用户先通过 CLI 输入命令。
5. 原有 Event Detail 必须完整保留，字段来源继续使用 Event.display_fields() 或经过测试的严格等价接口。不能使用一份手写的缩减字段白名单。
6. 取消 TUI 对事件列表的隐式 50/200 条截断，改为分页或分批显示。
7. UID 是 Astro-COLIBRI UID，不要擅自实现用户名/密码、OAuth 或虚构的服务端 Session。
8. 正确区分 UID 验证成功、API 不可达但可用本地缓存、UID 被拒绝三种状态。
9. 所有 TUI 菜单、按钮、表单都必须触发真实业务逻辑。不得只实现静态演示界面，也不得通过模拟输入 CLI 命令作为 TUI 的业务执行方式。
10. 本阶段只做 UI 与必要接口适配。HTTP 客户端性能优化、连接池、缓存/SQLite、算法、内存和 CPU 优化全部留到下一阶段。

实施步骤：
A. 检查 git status，确认用户已有未提交修改；不要覆盖或丢弃用户变更。
B. 阅读 cli.py、shell.py、tui.py、tui_runner.py、client.py、models.py、filters.py、taxonomy.py、classifier.py、renderers.py、export.py、storage.py、observer.py、commands.py，以及现有 tests。
C. 运行当前测试，记录基线结果。
D. 输出简短的文件级实施计划，列出需要改动和新增的文件，以及每个改动的目的。
E. 按 UI_REDESIGN_SPEC.md 中 PR-01 到 PR-06 的顺序小步实施；每完成一个阶段运行相关测试。
F. 先完成统一启动向导和模式选择，再搭建 TUI 主导航，然后接入具体功能。
G. 接入功能时优先复用现有函数和数据结构；不要重复实现过滤、统计、导出、Observer 或缓存逻辑。
H. 对 Event Detail 编写字段保真测试，确保 display_fields() 的字段数量、名称、顺序和值全部保留。
I. 为 UID 在线、离线、无效、无缓存等状态编写测试。
J. 保持非交互环境和现有一次性 CLI 命令可用。
K. 最后更新 README / 中文与英文使用手册 / 当前状态文档。
L. 运行测试、lint 和项目实际支持的类型检查，报告真实输出。

重要约束：
- 不要一次性大规模重排目录。
- 不要为了 UI 引入不必要的新依赖。
- 不要在启动时自动全量 update。
- 不要显示虚假的加载进度或虚假的 API Connected 状态。
- 不要在普通日志或历史文件中记录完整 UID。
- 对当前实现不支持的任务取消、进度或统计细节，应清楚显示“不可用/未提供”，不要伪造。
- 如果某个现有功能在 TUI 中接入存在困难，先定位对应现有函数和调用路径，提出最小适配；不要擅自改写底层业务逻辑。

最终交付：
1. 完成的启动与 TUI 改造代码。
2. 更新后的测试。
3. 更新后的中英文文档。
4. 一份变更摘要：修改了哪些文件、实现了哪些功能、哪些功能因现有底层限制暂未接入。
5. 测试结果与未解决问题清单。
6. 明确声明本阶段没有实施性能专项优化。

现在开始审计仓库并报告基线，不要先大规模修改代码。
```

---

## 14. 当前规格引用的仓库基线文件

实施前建议编码 Agent 重新读取以下文件，以当前 checkout 为准：

- `README.md`
- `README_zh.md`
- `pyproject.toml`
- `src/acolibri/cli.py`
- `src/acolibri/shell.py`
- `src/acolibri/tui.py`
- `src/acolibri/tui_runner.py`
- `src/acolibri/client.py`
- `src/acolibri/models.py`
- `src/acolibri/filters.py`
- `src/acolibri/taxonomy.py`
- `src/acolibri/classifier.py`
- `src/acolibri/renderers.py`
- `src/acolibri/export.py`
- `src/acolibri/storage.py`
- `src/acolibri/observer.py`
- `src/acolibri/commands.py`
- `docs/USAGE_zh.md`
- `docs/USAGE_en.md`
- `docs/CURRENT_STATE_zh.md`
- `docs/CURRENT_STATE_en.md`

**最终交付标准：** 让 TUI 成为真正完整的 Astro-Colibri 使用入口，同时让现有 CLI 与科学数据行为保持稳定；本阶段只重做交互，不把性能优化混入范围。
