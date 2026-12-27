# 架构说明

本文档说明仓库的实际结构、各目录 / 模块的职责、依赖关系与扩展约定。
仓库是 Cortana 开发的活体验收沙盒，不包含应用源码或构建产物；核心组成是
工具脚本、测试、流程 / 契约配置与文档。

## 1. 总体结构

```text
仓库根
├── .claude/skills/<skill>/SKILL.md   # 技能定义（行为规程），共 17 个技能
├── .cortana/                         # 契约与流程配置（基线）
│   ├── docs.yaml                     # 文档类别 → 目录映射
│   ├── origins.yaml                  # origins 队列 → 文件 / 分片目录映射
│   ├── chains/<chain>/               # 链定义（chain.yaml + manifest.yaml）
│   └── workflows/<station>/          # 站点 workflow（workflow.yaml + manifest.yaml）
├── .github/workflows/                # CI 配置
├── docs/
│   ├── architecture/                 # 本文档与 changelog.md
│   ├── designs/YYYY.M/               # 设计文档与评审记录
│   └── origins/                      # origins 队列文件与分片
├── tests/                            # unittest 测试，校验文档与工具约定
└── tools/                            # 仓库级工具脚本与 README.md
```

## 2. 分层与职责

### 2.1 契约层（`.cortana/`）

唯一来源，描述平台 / 技能如何定位仓库内的文档与队列，不承载实现逻辑：

| 文件 | 职责 |
| --- | --- |
| `.cortana/docs.yaml` | 声明文档类别及路径：`scenarios`（`docs/scenarios`）、`designs`（`docs/designs`，depth 1）、`research`（`docs/research`）、`adr`（`docs/adr`）、`architecture`（`docs/architecture`） |
| `.cortana/origins.yaml` | 声明 `language: zh-CN`、`scenarios_dir` 与 origins 池队列：`ideas`、`issues`、`requests`、`future-work`（分片目录 `future-work/`）、`tech-debt` |
| `.cortana/chains/<chain>/` | 链的站点编排：`chain.yaml` 定义站点序、任务模板、跳转边与 outputs；`manifest.yaml` 提供链元数据 |
| `.cortana/workflows/<station>/` | 站点 workflow：`workflow.yaml` 定义步骤（agent / execute）、门禁与转移；`manifest.yaml` 提供元数据 |

当前已声明的文档类别中，仓库实际存在的是 `docs/architecture`、`docs/designs`、
`docs/origins`；`docs/scenarios`、`docs/research`、`docs/adr` 尚未创建，需要时按
`docs.yaml` 声明路径创建。

### 2.2 流程与技能层（`.cortana/chains/`、`.cortana/workflows/`、`.claude/skills/`）

- 三条链：
  - `dev-workflow`：站序 `analyze → specify → design → implement → review → refine → test → finalize`。
  - `lightweight-design`：站序 `design → implement → review → refine → finalize`。
  - `quick-fix`：站序 `fix → review → land`。
- 11 个站点 workflow：`station-origin-analyze`、`station-scenario-specify`、
  `station-feature-design`、`station-phase-implement`、`station-scenario-test`、
  `station-design-review`、`station-refine-design`、`station-scenario-finalize`、
  `station-quick-fix`、`station-quick-review`、`station-chain-land`。
- 技能（`.claude/skills/`）：`chain-cleanup`、`chain-commit`、`chain-verdict-repair`、
  `design-review`、`direct-fix`、`feature-design`、`origin-analyze`、`origin-capture`、
  `origin-research`、`phase-implement`、`prit`、`quick-analyze`、`quick-fix`、`release`、
  `scenario-finalize`、`scenario-specify`、`scenario-test`。
- workflow 通过 `skills` 引用技能；跨站信息通过 `outputs` / `inputs` 传递，站内跨 step
  通过 structured result 传递。链内各站只 commit + push 到链分支，链尾站点创建整链 PR。
- 链尾收口段（`station-scenario-finalize`、`station-chain-land` 等）引用
  `tools/check_all.py` 作为本地验证命令，并引用 `tools/pr_merge.py` 作为
  `workspace.command.run` 的确定性合并命令。

### 2.3 工具层（`tools/`）

只依赖 Python 3 标准库。

- `tools/check_all.py`：仓库门禁测试运行器。
  - 默认发现并运行 `tests/` 下的 `unittest` 套件。
  - `--changed` 通过 `git diff --name-only` 对比 `origin/main...HEAD`、工作区以及未跟踪
    文件，按 `*.py` 文件名映射到 `tests/test_<stem>.py` 或同名测试模块；无匹配时回退全量。
  - `--timeout N` 使用 `SIGALRM` 设置墙钟超时，超时返回 `1`。
  - 退出码：全部通过 `0`，否则 `1`。
- `tools/pr_merge.py`：链尾 PR 合并助手，流程为：匹配当前分支的 open PR → 轮询 CI
  （失败立即退出；CI 全禁用时跳过远端门）→ 确认 `mergeable` → 合并前校验目标分支基线
  包含关系 → 执行 `--merge` 合并（普通 checkout 与 linked worktree 分不同收尾路径）。
  当 PAT 缺少 `Checks:read` 时从 GraphQL 回退到 REST。退出码：成功 `0`，任何拒绝 /
  CI 失败 / 超时 `1`。
- `tools/README.md`：两个脚本的用途、用法、参数与退出码说明，由
  `tests/test_tools_readme.py` 校验存在性与关键内容。

### 2.4 测试层（`tests/`）

纯标准库 `unittest`：

- `tests/test_readme.py`：校验根 `README.md` 的存在性、关键章节与无行尾空白。
- `tests/test_tools_readme.py`：校验 `tools/README.md` 非空、提及 `check_all.py` /
  `pr_merge.py` 及关键参数（`--changed`、`--interval`、`--timeout`）、无行尾空白。

测试同时扮演文档契约守护：文档改动后跑 `python3 tools/check_all.py` 即可验证。

### 2.5 CI 层（`.github/workflows/`）

当前只有 `policy-dispatch-only.yml`：仅 `workflow_dispatch` 手动触发，执行一个空 `noop`
任务，不承载 PR 检查。因此本地 `tools/check_all.py` 是实际门禁；`pr_merge.py` 在检测到
无 push / pull_request 触发的工作流时跳过远端门并依赖本地门禁。

### 2.6 文档层（`docs/`、`README.md`、`CLAUDE.md`）

- `README.md`：项目简介、目录结构、构建与测试方式。
- `CLAUDE.md`：协作与开发约定（契约、文档、测试、工具、提交）。
- `docs/architecture/architecture.md`：本文档；`docs/architecture/changelog.md`：架构性
  收尾记录的追加式变更日志。
- `docs/designs/2026.12/`：现有设计文档 `tools-readme.md` 与评审记录
  `tools-readme-review.md`。
- `docs/origins/`：`ideas.md`、`issues.md`、`requests.md`、`future-work.md`、
  `tech-debt.md` 队列，以及 `future-work/` 分片目录。

## 3. 典型变更流程

1. 需求 / 问题记录在 `docs/origins/` 对应队列。
2. 按任务规模进入 `.cortana/chains/` 中的一条链，由站点 workflow 驱动技能执行。
3. 设计文档写入 `docs/designs/<YYYY.M>/`；实现与测试落地到 `tools/`、`tests/`、`docs/`。
4. 站点内通过 `tools/check_all.py`（增量 / 全量）验证；链尾创建整链 PR。
5. 平台判定门运行本地验证，通过后由 `tools/pr_merge.py` 确定性合并。
6. 收尾站同步架构文档、追加 `docs/architecture/changelog.md`，并将遗留项引流回
   `docs/origins/`。

## 4. 扩展约定

- 新增工具：在 `tools/` 新增仅依赖标准库的脚本，头部 docstring 写清用途、用法、退出码；
  在 `tools/README.md` 补一节；必要时在 `tests/` 增加文档 / 行为测试。
- 新增文档类别：以 `.cortana/docs.yaml` 为准，不另起路径；架构文档固定写到
  `docs/architecture/architecture.md`。
- 新增测试：放在 `tests/test_*.py`，可被 `check_all.py --changed` 的文件名映射覆盖。
- 修改契约（`.cortana/`）属于独立变更，不与普通文档 / 工具改动混在一起。
