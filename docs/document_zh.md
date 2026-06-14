###### 项目目标

Astro-Colibri 天文 REPL（交互式读取-求值-打印循环）框架旨在通过混合 REPL/TUI（终端用户界面）界面，为查询、浏览、分析和导出天文暂现源事件数据提供交互式科学 Shell 环境。

# Astro-Colibri 天文 REPL 框架

## 1. 基于 REPL 的交互式 CLI 系统
Astro-Colibri CLI（命令行界面）应支持基于别名的交互式 REPL 系统，具有动态模式切换和上下文提示功能。
当用户使用以下命令启动终端程序时：
bash (acolibri)
应用程序应启动一个交互式 Shell 会话。
启动后，应提示用户输入 Astro-Colibri UID（用户标识符）以访问模式界面。
如果输入的 UID 无效，系统应显示错误消息，指示 UID 不正确，并要求用户在继续之前重新输入有效的 UID。
成功认证或 UID 验证后，主命令提示符应变为：
text acolibri>

---

### Schema 模式
当用户输入：
text schema
提示符应切换为：
text schema>
并出现一个基于 TUI 的界面。
Schema TUI 应包含两个主要部分：
- category（类别）
- values（值）

界面应将以下 Schema 组视觉上分离为独立面板，而不是将所有条目合并到单个容器中：

- types（类型）
- observatories（观测站）
- instruments（仪器）

每个类别面板应独立显示其对应的值。
界面行为应类似于受以下工具启发的混合 REPL/TUI 系统：

- ranger
- htop
- Julia REPL 模式切换

TUI 内部导航应通过键盘驱动。

---

### Stats 模式
当用户输入：
text stats
命令提示符应切换为：
text stats>
并显示一个面向统计的 TUI 界面。

---

### List 模式
当用户输入：
text list
应出现一个 TUI 界面，允许用户使用键盘导航交互式浏览和选择子项。

---

### 全局退出行为

在任何命令提示符状态下，包括：

- acolibri>
- schema>
- stats>
- help>

输入命令：

text quit

应终止应用程序。

退出前，应向用户显示以下选项：

1. 将当前会话日志文件保存到 data/ 目录
2. 退出应用程序

---

## 2. 帮助系统

CLI 应提供专用的帮助界面。
当用户输入：
text help
或：
text ?
提示符应切换为：
text help>
帮助界面应自动枚举通过以下方式注册的所有命令：
python @app.command()
对于每个命令，应显示以下信息：

- 命令名称
- 使用语法
- 可用参数/选项
- 简洁的功能描述

帮助输出应格式清晰、一致，便于终端阅读。

---

## 3. 规划功能（TODO）
以下功能应在未来更新中添加：

### 锥形搜索支持
添加对天文锥形搜索的支持，包括可选参数。

---

### 观测者位置管理
允许用户动态修改和存储观测者位置设置。

---

### 事件导出与批量保存
支持使用以下语法保存单个或多个事件：
bash -M 001,002
支持的导出格式应包括：

- 官方 XML
- JSON

---

## 4. 扩展的 show 命令输出
通过添加对以下字段的支持来增强 show 命令。
如果查询的对象包含某个字段，则应显示该字段。
如果某个字段不可用或为空，则应自动从输出中省略。
URL 必须始终以完整形式显示，且不得截断或缩短。
支持的字段：

- archive_id
- assoc
- astro_colibri_id
- broker
- broker_attributes
- classification
- comment
- confidential_observatory
- constellation
- dec
- discoverer_internal_name
- distance
- distance_error
- dm
- energy
- energy_time_url
- err
- event_display_url
- event_url
- extinction_ebv
- far
- follow_up
- gw_BBH
- gw_BNS
- gw_MassGap
- gw_NSBH
- gw_Noise
- gw_contours
- Parameter
- gw_hasNS
- gw_hasSSM
- gw_pipeline
- identifier
- image_urls
- instrument
- ivorn
- ivorn_history
- ivorn_time
- last_modified
- latest_lc_url
- lc_url
- longterm_lc_url
- map_areas
- observatory
- photometry
- pkt_ser_num
- ra
- redshift
- reference
- sed_url
- signalness
- significance
- simbad_link
- slew
- source_name
- sun_distance
- time
- timestamp
- transient_flux
- transient_flux_band
- transient_flux_error
- transient_flux_units
- trigger_id
- type
- unistellar_deeplink
- url
- url_name

## 5. Shell 架构
Astro-Colibri CLI 应区分：
模式
具有专用提示符和上下文行为的持久交互式环境。
示例：

* schema>
* stats>
* help>

命令

一次性执行的操作，不会永久改变 Shell 状态。

示例：

* show
* export
* save
* cone-search


## 6. 事件数据模型
为以下方面定义标准化的内部事件表示：
事件模型应作为所有 REPL 子系统的规范内部表示。

* schema 渲染
* TUI 导航
* 导出序列化
* 过滤
* 统计生成

## 7. 状态转换模型
定义 Shell 模式与交互上下文之间的有效转换。

示例转换：
当前状态         命令         下一状态
acolibri>        schema       schema>
acolibri>        stats        stats>
acolibri>        quit         exit
acolibri>        help         help>
无效转换应生成上下文相关的错误消息，而不终止会话。


## 8. Schema 表示
内部 schema 结构应将事件元数据组织为分类集合：

* types（类型）
* observatories（观测站）
* instruments（仪器）

每个类别应维护独立的值注册表，以支持：

* TUI 渲染
* 过滤
* 交互式导航
* 统计聚合

## 9. 会话日志记录
CLI 应可选地持久化以下内容：

* 执行的命令
* 时间戳
* 模式转换
* 查询结果
* 导出操作
* 运行时错误

日志应使用带时间戳的文件名保存在 data/ 目录下。


## 10. 命令路由系统
REPL 环境应包含一个集中的命令路由器，负责：

* 解析用户输入
* 验证参数
* 分发命令
* 处理模式感知行为
* 生成上下文相关的错误消息

命令应相对于当前 Shell 模式进行解释。

示例：
        当前模式        输入            行为

        acolibri>       schema          进入 schema 模式

        schema>         show            显示 schema 相关内容

        stats>          export          导出统计数据



## 11. 错误处理系统
REPL 环境应优雅地处理：

* 无效命令
* 不支持的转换
* 格式错误的参数
* 网络/API 故障
* 无效的事件标识符
* 导出错误

除非是致命错误，否则错误不应终止 Shell 会话。
所有错误应生成上下文相关的、人类可读的反馈。


## 12. 可扩展性
CLI 架构应支持未来的扩展模块，包括：

* 新的科学查询系统
* 额外的 TUI 仪表盘
* 自定义导出器
* 观测站插件
* 外部 API 集成

## 13. 推荐框架栈
Astro-Colibri 天文 REPL 框架可以使用以下 Python 框架和库实现：

### 终端渲染
- Rich
  - 彩色终端渲染
  - 表格
  - 实时控制台更新
  - 格式化日志

### 交互式 TUI 系统
- Textual
  - 基于面板的布局
  - 键盘导航
  - 响应式终端 UI
  - 交互式仪表盘

### REPL 和提示处理
- PromptToolkit
  - 命令历史
  - 语法高亮
  - 自动补全
  - 多行输入
  - 自定义提示

框架架构应保持模块化，以便在将来版本中替换单个 UI 或 REPL 后端。
