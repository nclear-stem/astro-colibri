# Astro-Colibri — 完整使用手册

## 快速启动

```bash
# 统一交互式启动向导（Welcome -> UID 认证 -> 初始化 -> CLI/TUI 模式选择）
acolibri

# 指定 UID 预填启动流程（优先级：--uid > COLIBRI_UID 环境变量 > 页面输入）
acolibri --uid "YOUR_UID"

# 直接进入 CLI REPL 或全功能 Textual TUI 工作台
acolibri --mode tui
acolibri --mode cli
acolibri tui
acolibri repl

# 一次性命令（交互与非交互环境均可直接执行）
acolibri update --days 30
acolibri stats
acolibri tree
acolibri list grb
acolibri show "AC 2026pmm"
```

---

## update — 拉取最新数据

从 Astro-COLIBRI API 获取最新暂现源事件并保存到本地缓存。

```bash
# 拉取最近 7 天所有事件
update --days 7

# 拉取最近 365 天所有事件（默认）
update

# 按类型筛选拉取
update --type grb --days 30

# 按观测站拉取
update --obs Swift --days 90

# 按仪器拉取
update --instrument BAT --days 90

# 组合筛选
update --type sne --obs ZTF --days 60
```

### 一次性 CLI 模式
```bash
acolibri update --days 30
acolibri update --type grb --days 7
```

---

## schema — 浏览分类结构

按 type（类型）/ observatory（观测站）/ instrument（仪器）三个维度展示所有可能值。

```bash
# 进入 schema 模式，显示分类面板
schema

# 在该模式下可按 Enter 浏览具体事件
# 按 q 或 escape 返回
```

### 一次性 CLI 模式
```bash
acolibri schema
```

---

## stats — 统计数据

显示详细的统计分布：月度柱状图、类型/观测站/仪器百分比、天区覆盖。

```bash
# 进入 stats 模式
stats

# 在任何模式下直接查看
stats
```

### 一次性 CLI 模式
```bash
acolibri stats
```

---

## list — 浏览事件

列出所有缓存事件的类型，或预览某类型的详细事件。

```bash
# 列出所有类型及数量
list

# 预览 grb 类型的前 20 条事件
list grb

# 指定显示行数
list grb --limit 50
list sne --limit 0    # 显示全部
```

### 一次性 CLI 模式
```bash
acolibri list
acolibri list grb --limit 10
```

---

## show — 查看事件详情

显示一个事件的完整字段信息（约 50+ 个字段，分 10 个类别）。

```bash
# 按名称查找
show "AC 2026pmm"
show "SN 2026oyv"

# 可以用空格或完整 ID
show TNS2026oyv
```

### 一次性 CLI 模式
```bash
acolibri show "AC 2026pmm"
```

---

## tree — 分类树

以树状结构展示缓存事件的分类层次（大类 → 子类 → 观测站）。

```bash
# 显示分类树
tree
```

### 一次性 CLI 模式
```bash
acolibri tree
```

---

## filter — 筛选事件

按条件筛选本地缓存的事件，支持 AND 逻辑组合、管道保存/加载。

```bash
# 按类型筛选
filter --type grb

# 按观测站筛选
filter --obs Swift

# 按仪器筛选
filter --instrument BAT

# 按名称关键词筛选
filter --contains SN2026

# 组合筛选（AND）
filter --type sne --obs ZTF

# 三重组合
filter --type grb --obs Fermi --instrument GBM

# 筛选后保存为管道
filter --type grb --obs Swift --save swift_grb

# 加载已保存的管道
filter --load swift_grb

# 列出所有已保存的管道
filter --list
```

---

## export — 导出

将缓存事件导出为 XML 或 JSON 格式，可选按类型/观测站筛选。

```bash
# 导出全部为 JSON（打印到终端）
export

# 导出为 XML
export --format xml

# 保存到文件
export --format json --output /tmp/events.json

# 按类型筛选后导出
export --type grb
export --type sne --format xml

# 按观测站筛选导出
export --obs Swift --format json --output /tmp/swift.json

# 组合筛选导出
export --type grb --obs Fermi --format xml --output /tmp/fermi_grb.xml
```

---

## save — 保存事件到磁盘

选择特定事件保存到 `data/` 目录。

```bash
# 保存全部事件
save all

# 按索引保存（索引从 1 开始）
save 1 3 5

# 按名称保存
save "AC 2026pmm" "SN 2026oyv"

# 指定格式
save all --format xml
save 1 2 3 --format json
```

---

## cone-search — 锥形搜索

按天球坐标和半径搜索区域内的历史事件。结果自动保存到缓存并显示表格。

```bash
# 基础用法：RA, Dec, 半径（度）
cone-search --ra 348.39 --dec 4.33 --radius 0.5

# 指定时间窗口
cone-search --ra 348.39 --dec 4.33 --radius 0.5 --days 30

# 常见半径参考：
#   0.5°  = 约一个满月宽度
#   1.0°  = 小范围精确搜索
#   3.0°  = 典型中微子事件误差范围
#   10.0° = 大范围搜索
cone-search --ra 0.29 --dec -25.98 --radius 3.0 --days 90
```

---

## observer — 观测站位置

管理观测者的地理位置（用于可见性计算等）。

```bash
# 查看当前设置
observer show

# 设置观测站位置
observer set --lat 45.5 --lon -73.5 --alt 200 --name Montreal

# 仅设置经纬度
observer set --lat 28.3 --lon -16.6

# 清空设置
observer clear
```

---

## query — 科学工作流查询

筛选事件并可选直接导出，适合一键式科学工作流。

```bash
# 按类型筛选并显示
query --type grb

# 筛选并导出 JSON
query --type sne --obs ZTF --export json

# 筛选并导出到文件
query --type grb --obs Fermi --instrument GBM --export json --output /tmp/result.json
```

---

## bg — 后台任务

在不阻塞 REPL 的情况下异步拉取数据。

```bash
# 启动后台更新
bg start --days 30

# 查看任务状态
bg status

# 取消后台任务
bg cancel
```

---

## tui — 全功能 Textual TUI 工作台

可通过 `acolibri`（模式选择）、`acolibri tui`、`acolibri --mode tui` 直接启动，也可在 REPL 内通过子进程隔离启动：

```bash
# 直接进入全功能工作台（Dashboard）
acolibri tui
acolibri --mode tui

# 在 REPL 内启动（支持全部工作区视图及旧别名）
tui
tui dashboard
tui explorer
tui search
tui taxonomy     # 或旧别名：tui schema
tui analytics    # 或旧别名：tui stats
tui data
tui observer
tui tasks
tui filters
tui history
tui list
```

TUI 包含 10 个核心功能区（Dashboard、真分页 Event Explorer、完整保真 Event Detail、支持 Cone Search 与 AND/OR/NOT 的 Scientific Search、Taxonomy & Catalog、Analytics、Data Management、Observer、Task Manager、Saved Filters、Session & History）及 Settings / Help。

TUI 快捷键：
- `F1` — 打开帮助与快捷键说明
- `Ctrl+P` — 打开全局 Command Palette（模糊搜索功能动作）
- `Ctrl+K` — 聚焦 Event Explorer 搜索框
- `Tab` / `Shift+Tab` / `方向键` — 在控件与行间导航
- `Enter` — 选中 / 打开完整事件详情
- `Space` — 在 Event Explorer 中多选事件
- `[` / `]` — 在 Event Explorer 中翻页
- `b` / `i` — 折叠/展开左侧导航栏与右侧 Event Inspector（输入框聚焦时不触发）
- `c` / `y` — 复制当前行
- `a` — 在 Event Detail 复制全部 `Event.display_fields()` 字段
- `v` — 在 Event Detail 展开查看长文本/多行字段值
- `g` — 在 Event Detail 切换原始顺序与分组视图
- `q` / `Esc` — 返回 / 退出（文本输入焦点下不吞键）

---

## log / history — 会话日志

查看当前会话的命令历史或浏览历史日志。

```bash
# 显示最近 20 条命令
log

# 显示最近 50 条
log 50

# 浏览保存的历史日志文件
log --list

# 同义命令
history
```

---

## help — 帮助

```bash
# 进入帮助模式
help

# 快捷方式
?
```

---

## quit — 退出

```bash
# 退出 REPL，会提示是否保存会话日志
quit
```

---

## 模式切换说明

所有命令可在任意模式下直接执行，提示符仅作为视觉提醒：

```
acolibri>  update --days 30   # 拉取数据
schema>    show "AC 2026pmm"  # 查看详情，仍显示 schema>
stats>     cone-search ...    # 搜索，仍显示 stats>
help>      filter --type grb  # 筛选，仍显示 help>

# 用 back 或 exit 返回主模式
back
```
