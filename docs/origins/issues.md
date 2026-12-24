# Origins — 队列

已知缺陷与问题，含 issue 摘要与链接

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 快速修复验证：修复标题末尾多余空格
- ID: O-001
- Status: done（quick-fix: 链分支 chain/6b2c7890c8771528f76a4ea0；PR 随链尾 prit）
- Source: verify 活栈验收
- Summary: README 里有一行标题带多余尾随空格，需修掉并保持其余文本不变。

### 无法复现的验证条目
- ID: O-006
- Status: open
- Source: verify 活栈验收
- Summary: 仓库中的构建脚本在运行时会立即崩溃并报错，请复现并修复。
