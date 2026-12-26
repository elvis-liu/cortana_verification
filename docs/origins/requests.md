# Origins — 队列

明确的功能请求，用户 / 使用方点名要的

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 补齐 README 与架构文档引用的工具及测试文件
- ID: O-001
- Status: open
- Source: 仓库现状盘点（README.md、docs/architecture/architecture.md）
- Summary: README 和架构文档描述了 tools/check_all.py、tools/pr_merge.py、tools/README.md 与 tests/test_tools_readme.py，但当前仓库缺少这些文件；需要补齐最小实现与测试，使文档描述与实际仓库一致，并让声明的门禁命令可用。

### 为 origins 队列补充项目级格式说明文档
- ID: O-002
- Status: open
- Source: 仓库现状盘点（.cortana/origins.yaml、docs/origins/*.md）
- Summary: 各 origins 队列的「格式约定」写明条目语法与 ID 分配由项目自行维护，但仓库尚未沉淀对应说明；需要新增 docs/origins/README.md，记录四字段写法、Status 取值与全池最大 ID + 1 的分配规则。
