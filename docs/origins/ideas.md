# Origins — 队列

探索性想法——「要是能 X 就好了」类，尚不明确要不要做

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 为 check_all.py 的增量选择与超时行为补单元测试
- ID: O-009
- Status: open
- Source: 仓库现状排查
- Summary: tools/check_all.py 的 --changed 路径映射与 --timeout 行为目前没有自动化测试保护，可考虑用临时目录与伪造 git 仓库补充单元测试。
