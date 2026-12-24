# 工具说明文档（tools/README.md）设计

> **Reviewed**: 2026-12-24 — see [tools-readme-review.md](tools-readme-review.md) (design + implementation review pass; do not re-review).

## 1. 概述

本设计来自 origins 池条目 [O-002](../../origins/ideas.md)（「轻量设计验证：补充一个小工具说明」），
无上游 scenario，按 feature-design 的轻量入口（mid-chain）工作。目标是为仓库补一份最小的工具说明文档，
让使用者能在不看源码的情况下知道 `tools/` 下两个脚本各自做什么、怎么调用。

当前 `tools/check_all.py` 与 `tools/pr_merge.py` 的行为只写在文件头 docstring 里
（`tools/check_all.py:2-13`、`tools/pr_merge.py:2-36`）：前者是仓内门禁的测试运行器，后者是链尾
确定性合入的 PR 合并助手。仓库根 `README.md` 只有 10 行 sandbox 说明，且内容被
`tests/test_readme.py::test_title_and_content_unchanged` 逐行钉死，不能扩展来承载工具说明。

为什么现在做：这是轻量设计链从 origins 开链到收口的一次端到端验证，改动刻意保持最小
（一份文档 + 一个测试），以便验证设计文档→实施→复盘→收尾整条链路。

## 2. 目标 / 非目标

**目标**

- 新增 `tools/README.md`，以最少篇幅说明两个现有工具：用途、调用方式、参数与退出码、与工作流门禁的关系。
- 新增 `tests/test_tools_readme.py`，用现有 `unittest` 风格为文档的存在性与关键内容加自动校验。
- 不修改任何工具脚本本身的行为。

**非目标**

- 不改 `tools/check_all.py` / `tools/pr_merge.py` 的实现或参数。
- 不改根 `README.md`（被 `tests/test_readme.py` 精确断言，改动会破坏既有测试）。
- 不引入从 argparse 自动生成文档的机制（只有两个脚本，生成器成本大于收益）。
- 不新建 `docs/architecture/architecture.md`（属收尾站范畴，与本次工具说明无关）。

## 3. 关键设计决策

| # | 决策 | 一句话理由 |
|---|------|-----------|
| 1 | 新增 `tools/README.md`，而不是扩写根 `README.md` | 根 README 被 `tests/test_readme.py` 逐行钉死，扩写会直接击穿既有测试 |
| 2 | 手写说明，不做自动生成 | 只有两个脚本、参数极少；生成器是假想未来的过度设计 |
| 3 | 新增 `tests/test_tools_readme.py` 校验文档关键内容 | 沿用 `tests/test_readme.py` 的文档断言惯例，避免文档腐烂 |
| 4 | 单个 phase（P0）一次落地 | 文档与它的测试必须同 PR 落地，拆开无法独立合入 |

## 4. 现状 vs 设计

| 维度 | 现状 | 本设计新增 |
|------|------|-----------|
| 工具脚本 | `tools/check_all.py`（门禁测试运行器，`main` 在 `:68`，参数 `--changed` / `--timeout`）、`tools/pr_merge.py`（PR 合并助手，`run_merge` 在 `:586`，参数 `--interval` / `--timeout`） | 行为不变 |
| 工具文档 | 仅脚本内 docstring，无独立入口说明 | `tools/README.md` |
| 根 README | `README.md` 10 行，被 `tests/test_readme.py` 逐行断言 | 不改 |
| 测试 | `tests/test_readme.py` 一个测试模块 | 新增 `tests/test_tools_readme.py` |

## 5. 设计细节

### 5.1 文档位置

落在 `tools/README.md`，与被说明的脚本同目录：

- 与脚本放在一起，读者打开 `tools/` 即可见。
- 不触碰根 `README.md`：`tests/test_readme.py` 的 `EXPECTED_LINES` 精确断言其全部行，任何增行都会让
  `test_title_and_content_unchanged` 失败。
- 不放 `docs/`：本次说明是工具目录的伴随文档，不是跨模块的架构/设计文档。

> 位置决定：`tools/README.md`（见 §8.1 决策）。

### 5.2 内容大纲

`tools/README.md` 控制在约 40 行以内，结构固定为：

1. 标题与一句话定位（仓内工具的入口说明）。
2. `check_all.py` 小节：
   - 用途：运行 `tests/` 下的 `unittest` 套件，是 `.cortana/workflows/*/workflow.yaml` 门禁命令的调用入口；
   - 用法：`python3 tools/check_all.py [--changed] [--timeout N]`，从仓库根运行；
   - 参数：`--changed` 按变更路径映射测试模块（无匹配时回退全量，见 `_select_test_modules`，
     `tools/check_all.py:45`）；
   - 退出码：全部通过为 0，否则为 1。
3. `pr_merge.py` 小节：
   - 用途：驱动「绿灯合入」，匹配当前分支的 open PR、轮询 CI、确认 mergeable 与基线新鲜度后合入；
   - 用法：`python3 tools/pr_merge.py [--interval N] [--timeout N]`；
   - 前提：`gh` 已登录；CI 全禁用时跳过远端门，由本地 `check_all` 作为合并门（细节见脚本 docstring）。
4. 新增工具时的约定：脚本头部写清用途与用法，并在本文件补一节。

文档只复述脚本 docstring 已写明的既有事实，不发明新参数或新行为。

### 5.3 文档语言

技术标识（命令、参数、路径）保持英文原样；正文使用英文，与根 `README.md` 及两个脚本的英文
docstring 保持一致（见 §8.2 决策）。

### 5.4 自动校验设计

`tests/test_tools_readme.py` 沿用 `tests/test_readme.py` 的 `unittest` 写法，约 4 个用例：

- `test_file_exists_and_non_empty`：`tools/README.md` 存在且有内容；
- `test_mentions_both_tools`：正文同时出现 `check_all.py` 与 `pr_merge.py`；
- `test_mentions_key_flags`：正文包含 `--changed`、`--interval`、`--timeout`；
- `test_no_trailing_whitespace`：无行尾空白（与 `tests/test_readme.py` 同款断言）。

## 6. 测试设计

**自动化**

- 新增 `tests/test_tools_readme.py`，约 4 个用例（见 §5.4），覆盖文档存在性、关键工具与参数提及、
  行尾空白。
- `tools/check_all.py` 的增量选择对非 `.py` 路径不映射任何测试模块，会回退跑全量套件
  （`tools/check_all.py:45-58`），因此本测试在 `--changed` 模式下也会被执行。
- 验证命令：从仓库根运行 `python3 tools/check_all.py`，要求全绿（既有 `tests/test_readme.py` 与新增
  `tests/test_tools_readme.py` 均通过）。

**人工验收**

- [x] 打开 `tools/README.md`，不看源码即可说出两个工具的用途与调用方式。
- [x] 按文档命令执行 `python3 tools/check_all.py --help` 与 `python3 tools/pr_merge.py --help`，
  参数名称与文档一致。
- [x] 确认 `README.md` 与 `tools/*.py` 未被修改（`git diff --stat` 只含设计文档、新 README、新测试）。

## 7. 实施阶段

各阶段顺序落地，每个阶段一个 PR；落地后勾选复选框。

- [x] **P0** ✅ — 新增 `tools/README.md`（按 §5.2 大纲）与 `tests/test_tools_readme.py`（按 §5.4 用例）（**2026-12-24 完成**）。
  Validation: `python3 tools/check_all.py` 全绿；按 §6 人工验收项走查一遍。
  - Mandatory checklist:
    - [x] 落地前确认 §8.1（文档位置：`tools/README.md`）决策。
    - [x] 落地前确认 §8.2（文档语言：英文）决策。

## 8. 待审核决策点

1. **§5.1 文档位置** — 工具说明放在哪里？
   - 选项 A `tools/README.md`：优点是与工具同目录、直观；缺点是根目录下多一个说明文件。
   - 选项 B 扩写根 `README.md`：优点是单一入口；缺点是会打破 `tests/test_readme.py` 的逐行断言，需连带改测试，diff 扩大。
   - 选项 C `docs/tools.md`：优点是集中到 `docs/`；缺点是与被说明的脚本分离，且 `docs/` 当前只放 origins/设计类文档。
   - 倾向：选项 A（`tools/README.md`）——同目录可见，且完全不触碰被测试钉死的根 README。
   - 决策：选项 A（`tools/README.md`），2026-12-24 经本链决策点拍板。
2. **§5.3 文档语言** — `tools/README.md` 正文用英文还是中文？
   - 选项 A 英文：优点是根 `README.md` 与两个脚本 docstring 均为英文，局部惯例一致；缺点是中文读者需要切换。
   - 选项 B 中文：优点是 `.cortana/origins.yaml` 声明 `language: zh-CN`，且本设计文档为中文；缺点是仓库代码侧现有文档是英文。
   - 倾向：选项 A（英文）——局部惯例优先，代码目录下的伴随文档与 docstring 保持一致。
   - 决策：选项 A（英文），2026-12-24 经本链决策点拍板。

## 9. 非目标（重述）

- **不改工具脚本**：本次只补说明文档，脚本行为变更不在范围内，避免扩大验证面。
- **不改根 README**：被 `tests/test_readme.py` 钉死，改动无收益且有回归风险。
- **不自动生成文档**：两个脚本、少量参数，手写维护成本更低。
- **不建架构文档**：`docs/architecture/architecture.md` 属于收尾站核对范畴，不在本设计内。

## 10. 未来工作

- 新增第三个工具时，再评估是否从 argparse 自动生成参数表。
- 在收尾站核对并补齐 `docs/architecture/architecture.md`（如仍缺失）。
- 为 `.github/workflows/` 下的 CI 配置补充说明。
