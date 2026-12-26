# Origins — 队列

探索性想法——「要是能 X 就好了」类，尚不明确要不要做

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 增加文档与仓库实际文件一致性检查
- ID: O-006
- Status: open
- Source: 仓库现状盘点（README.md、tests/test_readme.py）
- Summary: 当前测试只校验 README 的标题与关键片段，可考虑增加 unittest 解析文档中的路径引用并检查文件是否存在，以便及时发现文档漂移。
