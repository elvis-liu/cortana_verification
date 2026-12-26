# Architecture

This document describes the current directory and module structure of
`cortana_verification`. The repository is a disposable sandbox for Cortana live
acceptance: it combines a small Python gate toolchain with the contract files
that define Cortana chains, stations, and documentation categories.

## Directory map

| Path | Role |
| --- | --- |
| `tools/check_all.py` | Repository gate runner. Runs the `unittest` suite in `tests/`; supports `--changed` (map changed paths to test modules, fall back to full suite) and `--timeout N`. Exit code `0` on success, `1` otherwise. |
| `tools/pr_merge.py` | Deterministic GitHub PR merge helper for chain-tail merge steps. Matches the local branch to an open PR, polls CI, checks mergeability and baseline freshness, then merges with `--merge`. Uses GraphQL with a REST fallback. Exit code `0` on completed merge, `1` on refusal / failure / timeout. |
| `tools/README.md` | Usage documentation for the two tools above. |
| `tests/test_readme.py` | `unittest` assertions on the root `README.md` (title, content, no trailing whitespace). |
| `tests/test_tools_readme.py` | `unittest` assertions on `tools/README.md` (existence, tool names, key flags, no trailing whitespace). |
| `docs/` | Documentation tree, partitioned by the categories in `.cortana/docs.yaml`. |
| `.cortana/` | Cortana contract baseline: docs categories, origins pool configuration, chain definitions, and station workflows. |
| `.claude/skills/` | Cortana skill definitions invoked by station workflows. |
| `.github/workflows/` | GitHub Actions configuration; currently a single manual `workflow_dispatch` noop (`policy-dispatch-only.yml`). |
| `README.md` | Project overview, layout, and build / test instructions. |
| `CLAUDE.md` | Collaboration and development conventions. |

## Documentation structure

`.cortana/docs.yaml` declares the documentation categories:

- `docs/scenarios/` — scenario documents
- `docs/designs/` (depth 1) — design documents, organized by month such as
  `docs/designs/2026.12/`
- `docs/research/` — research notes
- `docs/adr/` — architecture decision records
- `docs/architecture/` — this document (`architecture.md`) and the append-only
  `changelog.md` with one dated entry per finalize run

`.cortana/origins.yaml` declares the origins pool under `docs/origins/`:
queues `ideas.md`, `issues.md`, `requests.md`, `tech-debt.md`, `future-work.md`,
with `future-work` also supporting shard files under `docs/origins/future-work/`.

## Cortana contract baseline

`.cortana/` is the source of truth for the managed workflow configuration:

- `.cortana/docs.yaml` — docs category paths.
- `.cortana/origins.yaml` — origins pool queues, shard directory, and language
  (`zh-CN`).
- `.cortana/chains/` — three chains, each with `chain.yaml` and `manifest.yaml`:
  - `dev-workflow` (head `analyze`): analyze → (specify) → design → implement
    (loop) → review → (refine) → (test) → finalize
  - `lightweight-design` (head `design`): design → implement (loop) → review →
    (refine) → finalize
  - `quick-fix` (head `fix`): fix → review → land
- `.cortana/workflows/` — eleven station workflow bundles, each with
  `workflow.yaml` and `manifest.yaml`: `station-origin-analyze`,
  `station-scenario-specify`, `station-feature-design`, `station-phase-implement`,
  `station-design-review`, `station-refine-design`, `station-scenario-test`,
  `station-scenario-finalize`, `station-quick-fix`, `station-quick-review`,
  `station-chain-land`.

## Skill layer

`.claude/skills/` contains the skill documents referenced by station workflows:

- Analysis / design: `origin-analyze`, `origin-capture`, `origin-research`,
  `scenario-specify`, `feature-design`, `design-review`, `direct-fix`,
  `quick-analyze`
- Implementation / verification: `phase-implement`, `scenario-test`,
  `quick-fix`, `scenario-finalize`
- Chain / git plumbing: `chain-commit`, `chain-cleanup`,
  `chain-verdict-repair`, `prit`, `release`

## Control flow

1. A chain in `.cortana/chains/` selects station workflows from
   `.cortana/workflows/`; each station invokes a skill from `.claude/skills/`.
2. Each station commits its work to the chain branch (`chain-commit`); the
   chain tail opens a PR (`prit`).
3. The platform gate step runs the workflow's `verify_command`, which executes
   `tools/check_all.py` (in managed containers:
   `uv run python tools/check_all.py --timeout 0`).
4. On a passing verdict, the merge step runs `tools/pr_merge.py`, which polls
   CI, checks baseline freshness, and merges the PR with a merge commit.

## Dependencies and boundaries

- Python 3 standard library only; there is no package manifest, lockfile, or
  third-party dependency.
- `tools/pr_merge.py` is the single merge-helper implementation in the
  repository; skills and workflows reference it rather than carrying copies.
- Tests depend only on the docs they assert and the Python standard library.
- `.cortana/` files are the contract baseline consumed by the platform; docs
  under `docs/` follow the paths declared there.
