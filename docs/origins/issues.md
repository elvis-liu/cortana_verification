# Origins — 队列

已知缺陷与问题，含 issue 摘要与链接

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### README 与架构文档引用的工具脚本缺失
- ID: O-003
- Status: open
- Source: 仓库现状盘点（README.md、docs/architecture/architecture.md）
- Summary: README.md 与 docs/architecture/architecture.md 均列出 tools/check_all.py、tools/pr_merge.py 和 tools/README.md，但当前工作树中 tools/ 目录不存在，文档与仓库实际内容不一致。

### docs/architecture/changelog.md 尚未建立
- ID: O-004
- Status: open
- Source: 仓库现状盘点（README.md、docs/architecture/architecture.md）
- Summary: README 与架构文档将 docs/architecture/changelog.md 描述为 append-only 变更日志，但该文件当前不存在，文档链接指向缺失目标。

### docs.yaml 声明的多个文档分类目录不存在
- ID: O-005
- Status: open
- Source: 仓库现状盘点（.cortana/docs.yaml、docs/）
- Summary: .cortana/docs.yaml 声明了 docs/scenarios、docs/designs、docs/research 与 docs/adr 四个分类路径，但仓库当前仅存在 docs/architecture 与 docs/origins，缺少对应目录占位或说明。
