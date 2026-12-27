# Origins — 队列

已知缺陷与问题，含 issue 摘要与链接

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### future-work 分片引用了不存在的 README 链接
- ID: O-006
- Status: open
- Source: 仓库现状排查
- Summary: docs/origins/future-work/2026-12-24-6b2c7e1dc8771528f76a5524.md 多处引用 ../README.md 作为条目语法权威，但 docs/origins/ 下实际没有 README.md，形成断链。

### docs/ 下大部分文档缺少行尾空白自动校验
- ID: O-007
- Status: open
- Source: 仓库现状排查
- Summary: CLAUDE.md 约定所有文档行尾不得有多余空白且 tests/ 有对应断言，但当前仅 tests/test_readme.py 与 tests/test_tools_readme.py 覆盖了 README.md 和 tools/README.md，docs/ 下的架构、设计与 origins 文档未被检查。
