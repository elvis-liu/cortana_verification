# tools

Utility scripts for running this repository's checks and landing chain PRs.

## `check_all.py`

Repository gate runner. It executes the plain `unittest` suite under `tests/`
and is the entry point invoked by the workflow gate commands in
`.cortana/workflows/*/workflow.yaml`.

Usage (from the repository root):

```sh
python3 tools/check_all.py [--changed] [--timeout N]
```

- `--changed` — incremental mode: run only the test modules related to paths
  changed against `origin/main` (including uncommitted changes). Falls back to
  the full suite when no changed path maps to a test module.
- `--timeout N` — wall-clock limit in seconds; `0` (default) disables it.

Exit code: `0` when every selected test passes, `1` otherwise.

## `pr_merge.py`

GitHub PR merge helper for the chain-tail deterministic merge step. It matches
the current local branch to an open PR, polls CI, confirms the PR is mergeable
and that its base is fresh, then merges.

Usage:

```sh
python3 tools/pr_merge.py [--interval N] [--timeout N]
```

- `--interval N` — CI polling interval in seconds (default `15`).
- `--timeout N` — max time to wait for CI in seconds (default `1800`).

Exit code: `0` on a completed merge, `1` on any refusal, CI failure, or timeout.

Requires `gh` to be authenticated. When CI is disabled on the repository (e.g.
Actions minutes exhausted), the remote gate is skipped with a loud log and the
local `check_all.py` run becomes the merge gate. See the script docstring for
the full flow and exit semantics.

## Adding a tool

Document the purpose and usage in the script's header docstring, and add a
matching section to this file.
