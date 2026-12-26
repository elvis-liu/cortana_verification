# CLAUDE.md

Collaboration and development conventions for this repository. See
[README.md](README.md) for the layout and quick commands, and
[docs/architecture/architecture.md](docs/architecture/architecture.md) for the
structural map.

## What this repository is

`cortana_verification` is a disposable sandbox repository for Cortana live
acceptance. It contains workflow/chain contract definitions (`.cortana/`),
station skills (`.claude/skills/`), documentation stores (`docs/`), and a small
stdlib-only Python tool layer (`tools/`) with a plain `unittest` suite
(`tests/`). There is no application package, build step, or dependency
manifest.

## Contract baseline (do not modify casually)

- `.cortana/docs.yaml` declares the docs categories and paths:
  `docs/scenarios`, `docs/designs` (depth 1), `docs/research`, `docs/adr`,
  `docs/architecture`.
- `.cortana/origins.yaml` declares the origins pool queues and file layout
  under `docs/origins/` (`ideas.md`, `issues.md`, `requests.md`,
  `future-work.md` + `future-work/` shards, `tech-debt.md`).
- `.cortana/chains/` (`dev-workflow`, `lightweight-design`, `quick-fix`) and
  `.cortana/workflows/` (11 station definitions) are the contract data that
  drives the Cortana chains.
- Treat `.cortana/` as the single source of truth. Do not edit it for ordinary
  feature or documentation work; contract changes belong to their own task.

## Code and tooling conventions

- Python code uses the standard library only; there is no virtualenv or
  package install step.
- Tools live in `tools/` and are standalone scripts run from the repository
  root. Each script starts with a header docstring describing purpose, flags,
  and exit codes.
- Adding or changing a tool: update its docstring, document it in
  `tools/README.md` (purpose, usage, flags, exit code), and add or update tests
  under `tests/`.
- Tests are plain `unittest` modules named `tests/test_*.py`. Run the full
  suite with `python3 tools/check_all.py`; use `--changed` for the incremental
  gate and `--timeout N` for a wall-clock limit.
- Keep test assertions in sync with documentation edits: `test_readme.py`
  validates the root README and `test_tools_readme.py` validates
  `tools/README.md` (both also reject trailing whitespace).

## Documentation conventions

- Architecture documentation belongs at
  `docs/architecture/architecture.md`; do not create the legacy path
  `docs/architecture.md`.
- `docs/architecture/changelog.md` is an append-only, dated trace of
  `scenario-finalize` runs (summary plus design/origin/PR links).
- Design docs and review records go under `docs/designs/<YYYY.M>/`
  (for example `docs/designs/2026.12/tools-readme.md`).
- Origins pool entries live in the queue files under `docs/origins/`;
  future-work shards go in `docs/origins/future-work/`.
- Prefer English for root/tool documentation and script docstrings, matching
  the existing `README.md`, `tools/README.md`, and `tools/*.py` headers.
- Avoid trailing whitespace in Markdown files; the docs tests enforce it.

## Workflow, chain, and landing conventions

- Station workflows live in `.cortana/workflows/station-*/` and invoke the
  skills in `.claude/skills/`; chains compose those stations and are defined
  in `.cortana/chains/`.
- Chain work commits to a chain branch (`chain/*` for Cortana-owned worktrees)
  and only the chain tail opens the single wrapping PR. Quick one-off fixes
  can go through `/prit` directly.
- The chain tail's deterministic merge step runs `tools/pr_merge.py`, which
  requires an authenticated `gh` CLI, polls CI checks, checks mergeable state
  and baseline freshness, and merges with a merge commit (`--merge`).
- `.github/workflows/policy-dispatch-only.yml` is a `workflow_dispatch`-only
  noop, so it produces no PR checks; when no active workflow triggers on
  `push` / `pull_request`, `pr_merge.py` logs the skipped remote gate and the
  local `tools/check_all.py` run is the merge gate.
- Do not commit or push unless the task asks for it; follow the existing
  commit style and attribution rules.
