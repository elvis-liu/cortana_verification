# Origins — 队列

明确的功能请求，用户 / 使用方点名要的

## 格式约定

条目语法、取值规则与 ID 分配规则由项目自行维护；新增条目取全池现存最大 ID + 1。

## 队列

### 引入源码目录与构建 / 测试工具链
- ID: O-001
- Status: open
- Source: 仓库初始化盘点
- Summary: 仓库目前仅含文档与契约基线，缺少源码目录、包配置及构建 / 测试入口；引入首个代码模块与工具链时须同步更新 README.md 与 docs/architecture.md。

### 补充各文档分类的首批文档
- ID: O-002
- Status: open
- Source: 仓库初始化盘点
- Summary: docs/scenarios、docs/designs、docs/research、docs/adr、docs/architecture 目前均无文档；需按 .cortana/docs.yaml 的分类路径补充首批场景与设计文档，并满足 designs 深度为 1 的约束。
