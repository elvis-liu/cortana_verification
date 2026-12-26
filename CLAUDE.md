# CLAUDE.md

Guidance for working in this repository. The project is a small, stdlib-only
Python repository used for Cortana live acceptance: it contains the gate
scripts, tests, chain / station workflow definitions, and the docs contract.

## Commands

Run all checks from the repository root:

```sh
python3 tools/check_all.py              # full unittest suite under tests/
python3 tools/check_all.py --changed    # only tests mapped from changed paths
python3 tools/check_all.py --timeout N  # wall-clock limit in seconds (0 = off)
python3 -m unittest discover -s tests   # equivalent direct invocation
```

- There is no build step, package manifest, or third-party dependency; keep
  code and tests on the Python 3 standard library.
- Tests live in `tests/test_*.py` and use plain `unittest`.
- The only GitHub Actions workflow (`.github/workflows/policy-dispatch-only.yml`)
  is a manual `workflow_dispatch` noop; there is no push / PR CI. Run the local
  gate before proposing changes.
- `tools/pr_merge.py` requires an authenticated `gh` CLI and is only for the
  chain-tail merge step; do not use it for local development.

## Repository conventions

- **Contract baseline `.cortana/`**: `.cortana/docs.yaml` declares docs
  categories, `.cortana/origins.yaml` declares origins queues, and
  `.cortana/chains/` + `.cortana/workflows/` define chains and station
  workflows. Treat these as the source of truth; do not change them unless the
  task explicitly requires it. Workflow `verify_command` entries call
  `tools/check_all.py`, and `workspace_command` entries call
  `tools/pr_merge.py`.
- **Documentation layout** (from `.cortana/docs.yaml`):
  - `docs/scenarios/` — scenario documents
  - `docs/designs/<YYYY.MM>/` — design documents and review records
  - `docs/research/` — research notes
  - `docs/adr/` — architecture decision records
  - `docs/architecture/` — `architecture.md` (module / directory overview) and
    append-only `changelog.md`
  - `docs/origins/` — origins queues (`ideas.md`, `issues.md`, `requests.md`,
    `tech-debt.md`, `future-work.md`) plus `future-work/` shards
- **Tool documentation**: document a new script's purpose and usage in its
  header docstring, and add a matching section to `tools/README.md`.
- **Style**: write code-side docs and docstrings in English, match the
  surrounding style, and keep files free of trailing whitespace (the README
  tests enforce this for `README.md` and `tools/README.md`).
- **Merging**: `tools/pr_merge.py` is the single repo-level PR merge helper
  (merge commit method). Do not copy it into a skill directory or add a second
  copy elsewhere.
