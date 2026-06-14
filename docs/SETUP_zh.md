# 环境搭建指南

## 系统要求

- macOS / Linux
- Python 3.12+
- conda 或 pip

---

## 方式一：conda 环境（推荐）

```bash
# 1. 创建环境
conda create -n acolibri python=3.12 -y
conda activate acolibri

# 2. 安装依赖（6 个核心包）
pip install typer>=0.15 prompt-toolkit>=3.0 rich>=13.0 \
            textual>=2.0 requests>=2.32 aiohttp>=3.10

# 3. 安装项目自身
cd /path/to/astro_Colibri
pip install -e .

# 4. 设置 UID（从 https://astro-colibri.science 获取）
export COLIBRI_UID="your_uid_here"

# 5. 启动
acolibri
```

## 方式二：pip venv

```bash
python3.12 -m venv acolibri-env
source acolibri-env/bin/activate
pip install -e /path/to/astro_Colibri
export COLIBRI_UID="your_uid_here"
acolibri
```

---

## 依赖列表

共 **6 个第三方包**（均在 `pyproject.toml` 中定义）：

| 包 | 最低版本 | 用途 |
|---|---------|------|
| `typer` | 0.15 | CLI 入口（`acolibri update --days 30` 等） |
| `prompt-toolkit` | 3.0 | REPL 交互（命令历史、自动补全、彩色提示符） |
| `rich` | 13.0 | 终端渲染（表格、面板、颜色、统计图表） |
| `textual` | 2.0 | TUI 界面（`tui schema / stats / list`） |
| `requests` | 2.32 | 同步 HTTP 请求（`update`, `cone-search`, `validate_uid`） |
| `aiohttp` | 3.10 | 异步 HTTP 请求（`bg start` 后台任务） |

> **不含** pyfiglet / numpy / pandas / matplotlib / scipy 等科学计算包。

---

## 开发环境（可选）

用于运行测试和代码检查：

```bash
pip install pytest>=8.0 ruff>=0.6

# 运行测试
pytest tests/ -v        # 31 个测试，全部通过

# 代码检查
ruff check src/acolibri/ tests/

# 或一键完成
make install-dev   # 安装所有 dev 依赖
make test          # 运行测试
make lint          # 代码检查
```

---

## 验证安装

启动后执行以下命令验证各功能正常：

```bash
acolibri> update --days 7          # API 连通性
acolibri> stats                     # 渲染系统
acolibri> tui schema                # TUI 界面
acolibri> cone-search --ra 348.39 --dec 4.33 --radius 0.5  # 锥形搜索
acolibri> filter --type grb         # 筛选系统
acolibri> export --format xml       # 导出系统
acolibri> help                      # 帮助系统
```

---

## 常见问题

**Q: 提示 `ModuleNotFoundError: No module named 'acolibri'`**

A: 没有执行 `pip install -e .`。项目使用 `src/` 布局（PEP 517），必须安装后才能被 Python 找到。

```bash
pip install -e /path/to/astro_Colibri
```

**Q: 登录时提示 UID 无效**

A: 确保设置了有效的 `COLIBRI_UID` 环境变量，或启动时传入：

```bash
acolibri --uid "your_uid_here"
```

也可以在启动时按提示粘贴 UID。

**Q: TUI 界面无法启动或无响应**

A: TUI 在子进程中运行，需要终端支持 PTY。确保 `textual>=2.0` 已安装。如果完全不需要 TUI，`textual` 可以省略（仅 `tui` 命令不可用）。
