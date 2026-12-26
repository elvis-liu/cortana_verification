# cortana_verification

Disposable sandbox repository for Cortana live acceptance.

This is a small, dependency-free Python repository. It hosts the repository
gate scripts, a `unittest` suite, the Cortana chain / station workflow
definitions, and the documentation contract that the Cortana platform reads.
There is no build step and no package manifest (`pyproject.toml`,
`requirements.txt`, or `package.json`); everything runs with the Python 3
standard library.

## Repository layout

```text
.
├── .claude/skills/        Cortana skill definitions (chain-commit, feature-design, ...)
├── .cortana/              Cortana contract baseline
│   ├── docs.yaml          Documentation category contract
│   ├── origins.yaml       Origins pool configuration
│   ├── chains/            Chain definitions (dev-workflow, lightweight-design, quick-fix)
│   └── workflows/         Station workflow definitions and manifests
├── .github/workflows/     GitHub Actions (policy-dispatch-only.yml, manual noop)
├── docs/
│   ├── adr/               Architecture decision records (category: adr)
│   ├── architecture/      Architecture documentation and changelog
│   ├── designs/           Design documents by month (category: designs)
│   ├── origins/           Origins queues and shards (category: origins)
│   ├── research/          Research notes (category: research)
│   └── scenarios/         Scenario documents (category: scenarios)
├── tests/                 `unittest` test modules (test_*.py)
├── tools/                 check_all.py, pr_merge.py, and tools/README.md
├── CLAUDE.md              Collaboration and development conventions
└── README.md
```

## Tools

- `tools/check_all.py` — repository gate runner; executes the `unittest` suite
  under `tests/`. Used by the workflow `verify_command` entries in
  `.cortana/workflows/*/workflow.yaml`.
- `tools/pr_merge.py` — deterministic PR merge helper used by chain-tail merge
  steps; polls CI, verifies baseline freshness, and merges with a merge commit.

See [`tools/README.md`](tools/README.md) for usage, flags, and exit codes.

## Testing

Run the full suite from the repository root:

```sh
python3 tools/check_all.py
```

Useful options:

- `--changed` — run only test modules mapped from paths changed against
  `origin/main` (falls back to the full suite when nothing maps).
- `--timeout N` — wall-clock limit in seconds; `0` (default) disables it.

The suite is plain `unittest` and can also be run directly:

```sh
python3 -m unittest discover -s tests
```

There is no push / pull-request CI workflow: the only workflow under
`.github/workflows/` is a manual `workflow_dispatch` noop. In managed
containers the platform gate invokes
`uv run python tools/check_all.py --timeout 0` as the verification command.

## Documentation

- Architecture overview: [`docs/architecture/architecture.md`](docs/architecture/architecture.md)
- Architecture changelog: [`docs/architecture/changelog.md`](docs/architecture/changelog.md)
- Documentation categories are declared in `.cortana/docs.yaml`; origins queues
  and shard directories are declared in `.cortana/origins.yaml`.
