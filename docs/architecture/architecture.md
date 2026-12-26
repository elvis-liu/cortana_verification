# Architecture

This repository is a disposable sandbox for Cortana live acceptance. It has no
deployable application, package manifest, or build pipeline: the "system" is
the combination of declarative chain/workflow definitions, station skill
prompts, documentation stores, and two stdlib-only Python tools backed by a
plain `unittest` suite.

Related docs: [README.md](../../README.md) for quick commands,
[CLAUDE.md](../../CLAUDE.md) for development conventions,
[changelog.md](changelog.md) for the append-only architecture trace, and
[tools/README.md](../../tools/README.md) for the tool CLI reference.

## Directory map

<!-- VERIFY-M1-RERUN-20261226 -->

| Path | Role |
| --- | --- |
| `.cortana/` | Contract baseline. `docs.yaml` declares docs categories and paths; `origins.yaml` declares origins pool queues; `chains/` defines 3 chains; `workflows/` defines 11 station workflows. |
| `.cortana/chains/` | `dev-workflow`, `lightweight-design`, `quick-fix` — each as `chain.yaml` + `manifest.yaml`. |
| `.cortana/workflows/` | `station-chain-land`, `station-design-review`, `station-feature-design`, `station-origin-analyze`, `station-phase-implement`, `station-quick-fix`, `station-quick-review`, `station-refine-design`, `station-scenario-finalize`, `station-scenario-specify`, `station-scenario-test` — each as `workflow.yaml` + `manifest.yaml`. |
| `.claude/skills/` | 17 Claude Code station skills (`origin-capture`, `origin-analyze`, `origin-research`, `feature-design`, `phase-implement`, `design-review`, `direct-fix`, `scenario-specify`, `scenario-test`, `scenario-finalize`, `quick-analyze`, `quick-fix`, `chain-commit`, `chain-cleanup`, `chain-verdict-repair`, `prit`, `release`), each `SKILL.md`. |
| `.github/workflows/` | Single workflow `policy-dispatch-only.yml`: `on: workflow_dispatch`, one noop job. It attaches no checks to PRs. |
| `docs/architecture/` | `architecture.md` (this file) and `changelog.md` (append-only finalize trace). |
| `docs/designs/<YYYY.M>/` | Design docs and design-review records, e.g. `docs/designs/2026.12/tools-readme.md` and `tools-readme-review.md`. |
| `docs/origins/` | Origins pool queues: `ideas.md`, `issues.md`, `requests.md`, `future-work.md` (with `future-work/` shard files), `tech-debt.md`. |
| `docs/scenarios/`, `docs/research/`, `docs/adr/` | Declared docs categories in `.cortana/docs.yaml`; currently empty. |
| `tools/` | `check_all.py`, `pr_merge.py`, and their `README.md`. |
| `tests/` | `test_readme.py` and `test_tools_readme.py`, plain `unittest`. |

## Layers

### Contract and workflow layer (declarative)

- `.cortana/docs.yaml` maps doc categories to paths. The architecture category
  is `docs/architecture` (this document lives there).
- `.cortana/origins.yaml` maps the origins pool queues to files under
  `docs/origins/` and declares `language: zh-CN` for that pool.
- `.cortana/chains/*/chain.yaml` composes `.cortana/workflows/station-*`
  definitions into workflows: `dev-workflow` (full analyze → design →
  implement → review → test → finalize chain), `lightweight-design` (mid-chain
  lightweight design), and `quick-fix` (analyze/reproduce → fix → review).
- `.cortana/workflows/station-*/workflow.yaml` declares the station steps,
  prompt templates, transitions, and gate/merge commands. Gate commands invoke
  `tools/check_all.py`; the chain-tail merge step (`workspace.command.run`)
  invokes `tools/pr_merge.py`.
- `.claude/skills/*/SKILL.md` holds the skill instructions that stations
  dispatch. Skills are prompt content, not executable Python modules.

### Executable tool layer

Both tools are standalone Python 3 scripts with no third-party dependencies.
They run from the repository root and resolve `REPO_ROOT` relative to their own
file location.

**`tools/check_all.py` — repository gate runner**

- Discovers and runs the `unittest` suite under `tests/` (exit `0` if all
  selected tests pass, `1` otherwise).
- `--changed`: collects changed paths (`git diff --name-only origin/main...HEAD`,
  `git diff --name-only HEAD`, and untracked files), maps `.py` stems onto
  `tests/test_*.py` modules, and runs only those; falls back to the full suite
  when none match.
- `--timeout N`: installs a `SIGALRM` wall-clock limit (`0`, the default,
  disables it).

**`tools/pr_merge.py` — chain-tail merge helper**

- Requires `gh` authentication; refuses to run on `main`/`master`; matches the
  current branch to an open PR.
- Polls CI checks (GraphQL via `gh pr view`, with an automatic REST fallback
  when the PAT lacks `Checks:read`). Passing conclusions are `SUCCESS`,
  `NEUTRAL`, and `SKIPPED`; any other completed conclusion aborts. An empty
  check list waits through a 90 s registration grace period, then fails.
- If no active GitHub workflow triggers on `push`/`pull_request*`, it skips the
  remote CI gate with a log message and leaves the local `check_all.py` run as
  the merge gate (the repository's only workflow is dispatch-only).
- Waits for `mergeable`, then verifies baseline freshness: the target branch
  tip must be contained in the PR head (via compare / `merge_base_commit`).
- Merges with a merge commit (`--merge`). In the main checkout it checks out
  `main`, merges with `--delete-branch`, fast-forward pulls, and cleans up the
  local branch. In a linked worktree (chain tails) it merges without checkout
  and deletes the remote branch explicitly.
- Flags: `--interval N` (CI poll interval, default 15 s), `--timeout N` (CI
  wait limit, default 1800 s); each subprocess call is capped at 120 s.

### Test layer

- `tests/test_readme.py` validates the root README (title, required content
  sections, no trailing whitespace).
- `tests/test_tools_readme.py` validates `tools/README.md` exists, mentions
  both tools and the key flags, and has no trailing whitespace.
- `tools/check_all.py` is the single test entry point; no pytest/vitest or
  other runner is configured in this repository.

### Documentation stores

- `docs/architecture/architecture.md` (structure) and
  `docs/architecture/changelog.md` (append-only trace of finalize runs).
- `docs/designs/YYYY.M/` design docs and their review records.
- `docs/origins/` queue files and `future-work/` shards, whose categories are
  declared in `.cortana/origins.yaml`.
- `docs/scenarios/`, `docs/research/`, and `docs/adr/` are declared in
  `.cortana/docs.yaml` and currently hold no files.

## Main flows

1. **Gate flow**: a workflow gate command runs `python3 tools/check_all.py`
   (optionally `--changed` for incremental checks or `--timeout N`). The runner
   executes the selected `unittest` modules under `tests/`.
2. **Landing flow**: the chain tail opens one PR for the chain branch; the
   deterministic merge step runs `python3 tools/pr_merge.py`, which waits for CI
   (or skips it when no push/PR workflow is active), checks mergeability and
   baseline freshness, then merges with `--merge`.
3. **Documentation flow**: inputs enter the origins pool (`docs/origins/`),
   move through scenario/design docs (`docs/scenarios/`, `docs/designs/`), and
   finalize into the architecture map/changelog and drained future-work items.

## Non-goals and constraints

- No package/build configuration, no external Python dependencies, and no
  application source tree.
- `.cortana/` is the contract baseline and must not be modified by ordinary
  feature or documentation work.
- The repository's GitHub Actions workflow is dispatch-only and does not run CI
  on pushes or PRs; local gate results are authoritative unless CI workflows
  are enabled on the remote.
