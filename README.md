# cortana_verification

Cortana 开发的活体验收沙盒仓库：用于端到端验证 Cortana 的链（chain）、站点 workflow、
技能（skill）与仓库门禁脚本。仓库本身没有产品源码或构建产物，主要由工具脚本、
`unittest` 测试、流程 / 契约配置以及文档组成。

## 目录结构

```text
.
├── .claude/skills/              # Cortana 技能定义（SKILL.md），按技能名分目录
├── .cortana/                    # Cortana 契约与流程配置（基线，勿随意修改）
│   ├── docs.yaml                # 文档类别与目录映射（docs categories）
│   ├── origins.yaml             # origins 队列定义与语言配置（zh-CN）
│   ├── chains/                  # 链定义：dev-workflow / lightweight-design / quick-fix
│   └── workflows/               # 站点 workflow：各 station-* 的 manifest.yaml + workflow.yaml
├── .github/workflows/           # CI 配置（当前仅 policy-dispatch-only 手动触发空流程）
├── docs/
│   ├── architecture/            # 架构文档与变更记录（architecture.md、changelog.md）
│   ├── designs/                 # 设计文档，按 YYYY.M 分目录
│   └── origins/                 # 待办 / 想法 / 问题 / 请求 / 技术债队列
├── tests/                       # 基于标准库 unittest 的测试
│   ├── test_readme.py           # README 结构校验
│   └── test_tools_readme.py     # tools/README.md 内容校验
└── tools/                       # 仓库级工具脚本及说明
    ├── README.md                # 工具用法说明
    ├── check_all.py             # 仓库门禁测试运行器
    └── pr_merge.py              # 链尾 PR 确定性合并助手
```

## 构建与测试

仓库只依赖 Python 3 标准库，无构建步骤，也无需安装第三方依赖。

从仓库根目录运行测试：

```sh
python3 tools/check_all.py                 # 运行 tests/ 下全部 unittest
python3 tools/check_all.py --changed       # 仅运行与变更路径相关的测试模块
python3 tools/check_all.py --timeout 600   # 带墙钟超时（秒）；0 表示不限制
```

退出码：全部通过返回 `0`，否则返回 `1`。

也可直接运行单个测试模块：

```sh
python3 -m unittest discover -s tests -v
```

## 文档

- 协作者开发与流程约定：[CLAUDE.md](CLAUDE.md)
- 架构与目录说明：[docs/architecture/architecture.md](docs/architecture/architecture.md)
- 架构变更记录：[docs/architecture/changelog.md](docs/architecture/changelog.md)
- 工具用法说明：[tools/README.md](tools/README.md)
- 设计文档：[docs/designs/](docs/designs/)
- 待办队列：[docs/origins/](docs/origins/)

## 约束

- `.cortana/` 下的契约与流程配置是唯一来源，改动需与契约变更配套，文档写作不得修改它们。
- 文档与测试约定：所有文档行尾不得有多余空白（`tests/` 中有对应断言）。

<!-- verify pinit content m5 content-update marker (rerun5): updated station-1 README content -->
