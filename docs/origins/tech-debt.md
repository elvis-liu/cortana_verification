# Origins — 队列

明知凑合的实现、remediation 没吃完的部分

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 文档测试缺少相对链接有效性检查
- ID: O-009
- Status: open
- Source: verify 初始需求梳理
- Summary: test_readme.py 与 test_tools_readme.py 仅校验标题、关键词与尾随空格，未验证 Markdown 相对链接指向的文件是否存在，因此悬空链接（如 docs/origins/README.md）不会被基线测试发现。
