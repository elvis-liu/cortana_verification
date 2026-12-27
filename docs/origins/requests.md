# Origins — 队列

明确的功能请求，用户 / 使用方点名要的

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 为仓库补充自动触发的 CI 检查工作流
- ID: O-008
- Status: open
- Source: 仓库现状排查
- Summary: 当前 .github/workflows/ 仅有手动 workflow_dispatch 的空任务，缺少 push / pull_request 触发的测试门禁，仓库质量检查完全依赖本地运行 tools/check_all.py。
