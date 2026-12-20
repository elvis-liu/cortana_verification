# Origins — 队列

已知缺陷与问题，含 issue 摘要与链接

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 文档列出的空分类目录未纳入版本库
- ID: O-003
- Status: open
- Source: 仓库初始化盘点
- Summary: README.md 与 docs/architecture.md 的目录树列出 docs/architecture、docs/adr、docs/designs、docs/research、docs/scenarios，但这些空目录未被 git 跟踪，实际检出后并不存在，与文档描述不一致。
