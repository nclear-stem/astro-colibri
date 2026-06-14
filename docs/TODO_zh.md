# Astro-Colibri — 未来路线图

> 全部 8 个核心阶段已完成。此文件跟踪未来的优化和新功能。

## 短期

- [ ] **代码检查与类型检查** — 配置 `ruff` 和 `mypy`，添加 `make lint` / `make typecheck` 目标
- [ ] **CI 流水线** — GitHub Actions 在 push/PR 时自动运行 `pytest`
- [ ] **多格式导出** — 单条命令同时导出 XML+JSON
- [ ] **锥形搜索结果表格** — 在 REPL 中以 Rich 表格展示搜索结果
- [ ] **事件列表分页** — 突破 200 条上限，支持滚动翻页

## 中期

- [ ] **SSH / 远程服务器支持** — 查询远程 Astro-COLIBRI 实例
- [ ] **光变曲线可视化** — 内联 ASCII 或外置 matplotlib 绘图
- [ ] **多观测站交叉筛选** — 跨多个观测站匹配事件
- [ ] **插件市场** — 社区插件注册中心
- [ ] **缓存优化** — 增量更新、缓存淘汰策略
- [ ] **TUI 内嵌模式** — 评估将 TUI 嵌入 REPL 的可行性

## 长期

- [ ] **Web 界面** — Flask/FastAPI Web 仪表盘，复用同一数据层
- [ ] **数据库后端** — SQLite/PostgreSQL 持久化（替代 JSON 缓存）
- [ ] **预警系统** — 监控符合用户标准的新事件
- [ ] **交叉匹配引擎** — 跨星表关联（SIMBAD、TNS 等）
- [ ] **机器学习集成** — 暂现源类型预测分类模型
- [ ] **文档网站** — 专用文档站，含教程和 API 参考

## 基础设施

- [ ] **Pre-commit hooks** — 每次提交前自动 ruff + mypy + pytest
- [ ] **发布自动化** — `bumpversion` + `twine publish` 工作流
- [ ] **覆盖率报告** — `pytest-cov` 目标 ≥ 80%
- [ ] **基准测试套件** — 评估 REPL 启动时间、缓存加载、TUI 渲染速度
