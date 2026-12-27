# CLAUDE.md

本文件记录在本仓库中工作的协作与开发约定。仓库是 Cortana 开发的活体验收沙盒，
以工具脚本、`unittest` 测试、流程配置与文档为主。

## 仓库定位

- 没有应用源码与构建产物；改动通常落在 `tools/`、`tests/`、`docs/` 或流程配置。
- 文档语言以中文为主（`.cortana/origins.yaml` 声明 `language: zh-CN`）。
- 不虚构仓库中不存在的目录、脚本或命令；文档必须反映实际结构。

## 契约基线（`.cortana/`）

- `.cortana/docs.yaml` 声明文档类别及目录：`scenarios`、`designs`（depth 1）、
  `research`、`adr`、`architecture`。写文档时使用对应目录，不要另起旧路径。
- `.cortana/origins.yaml` 声明 origins 队列：`ideas`、`issues`、`requests`、
  `future-work`（带 `future-work/` 分片目录）、`tech-debt`。
- 除非任务明确要求修改契约，否则不要改动 `.cortana/` 下的任何文件；它是唯一来源。
- 新增 origins 条目时取全池现存最大 ID + 1，并写入对应队列文件。

## 文档约定

- 架构文档统一写在 `docs/architecture/architecture.md`，不写到旧的
  `docs/architecture.md`。
- 架构形态发生变更时，在 `docs/architecture/changelog.md` 追加一条带日期的记录
  （链名、设计文档链接、PR / origin 状态）。
- 设计文档放在 `docs/designs/<YYYY.M>/` 下，文件名使用 `<topic>.md`，评审记录使用
  `<topic>-review.md`。
- 文档不得有行尾多余空白；`tests/` 中的文档测试会检查这一点。
- 新增工具时，在脚本头部 docstring 写明用途、用法与退出码，并同步更新
  `tools/README.md`。

## 测试与门禁

- 测试框架为标准库 `unittest`，位于 `tests/`，文件名 `test_*.py`。
- 门禁入口：从仓库根运行 `python3 tools/check_all.py`。
  - `--changed` 按 `git diff`（对比 `origin/main` 及工作区）映射测试模块，无匹配时回退全量。
  - `--timeout N` 设置墙钟超时秒数，`0` 表示不限制。
- 文档类改动同样需要跑通门禁；修改文档后确认对应文档测试仍通过。
- CI 当前只有 `.github/workflows/policy-dispatch-only.yml`（仅手动触发的空任务）；
  本地 `tools/check_all.py` 是主要质量门。

## 工具约定

- `tools/` 下脚本只使用 Python 3 标准库。
- `tools/check_all.py`：仓库门禁测试运行器。
- `tools/pr_merge.py`：链尾确定性合并助手，负责匹配 PR、轮询 CI、校验基线新鲜度并
  执行 merge commit；在 CI 被禁用时跳过远端门，由本地门禁作为合并门。
- 保留脚本已有的参数与退出码语义，不改动未要求改动的行为。

## 提交流程

- 提交信息采用 Conventional Commits，可带站点 / 阶段作用域，例如
  `docs(o002-design): ...`、`fix(readme): ...`。
- 只显式 `git add` 指定路径，不使用 `git add -A` / `git add .` 扫入无关文件。
- 不使用 `--no-verify`，pre-commit 检查失败需修复后重新提交。
- 链内站点工作提交并 push 到链分支（`chain/*`），整链在链尾合成一个 PR；
  不要在每个站点单独建 PR 或合并。
- 链 / 站点的结构与步骤定义见 `.cortana/chains/` 与 `.cortana/workflows/`，
  对应的行为说明见 `.claude/skills/*/SKILL.md`。

## 禁止事项

- 不修改 `.cortana/` 契约基线（除非任务明确要求做契约变更）。
- 不编造不存在的目录、脚本、命令或配置。
- 不跳过验证就宣称完成；验证不通过需如实记录。
