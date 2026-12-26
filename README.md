# cortana_verification

<!-- VERIFY-M1-RERUN-20261226 -->

Disposable sandbox repository for Cortana live acceptance. It is used to verify
the Cortana workflow, chain, and skill machinery end to end rather than to ship
an application: it holds the declarative `.cortana/` contract baseline, the
`.claude/skills/` station prompts, documentation stores under `docs/`, and a
small stdlib-only Python tool layer plus its `unittest` suite.

## Repository layout

```text
.
├── .claude/skills/          # station skills used by the workflows (17 skills)
├── .cortana/                # contract baseline: docs/origins config, chains, workflows
│   ├── docs.yaml            # docs category paths (scenarios, designs, research, adr, architecture)
│   ├── origins.yaml         # origins pool queues (ideas, issues, requests, future-work, tech-debt)
│   ├── chains/              # chain definitions: dev-workflow, lightweight-design, quick-fix
│   └── workflows/           # station workflows (11 stations, manifest + workflow each)
├── .github/workflows/       # policy-dispatch-only.yml (manual workflow_dispatch noop only)
├── docs/
│   ├── adr/                 # architecture decision records (currently empty)
│   ├── architecture/        # architecture.md + append-only changelog.md
│   ├── designs/YYYY.M/      # design and design-review docs (e.g. 2026.12/)
│   ├── origins/             # origins pool queue files + future-work/ shards
│   ├── research/            # research docs (currently empty)
│   └── scenarios/           # scenario docs (currently empty)
├── tests/                   # plain unittest suite
│   ├── test_readme.py
│   └── test_tools_readme.py
└── tools/
    ├── README.md            # tool usage reference
    ├── check_all.py         # repository test gate runner
    └── pr_merge.py          # chain-tail deterministic PR merge helper
```

- `tools/check_all.py` runs the `tests/` `unittest` suite. `--changed` selects
  only test modules related to changed paths (falling back to the full suite);
  `--timeout N` sets a wall-clock limit in seconds (`0` disables it).
- `tools/pr_merge.py` drives the chain-tail merge: matches the current branch's
  open PR, polls CI, verifies mergeability and baseline freshness, then merges
  with `--merge`. It requires an authenticated `gh` CLI.
- `docs/architecture/architecture.md` maps the repository structure, and
  `docs/architecture/changelog.md` is an append-only per-finalize trace.
- `.cortana/` is the contract baseline; see
  [docs/architecture/architecture.md](docs/architecture/architecture.md) for
  how chains, workflows, skills, and tools relate.

See [tools/README.md](tools/README.md) for the full tool command reference.

## Build

There is no build step and no package/dependency manifest (no `pyproject.toml`,
`package.json`, `Makefile`, or `requirements.txt`). The tools and tests use the
Python 3 standard library only.

## Test

Run the full suite from the repository root:

```sh
python3 tools/check_all.py
```

Incremental run (maps changed `.py` paths onto `tests/test_*.py` modules):

```sh
python3 tools/check_all.py --changed
```

With a wall-clock timeout in seconds:

```sh
python3 tools/check_all.py --timeout 60
```

`check_all.py` exits `0` when all selected tests pass and `1` otherwise. The
same suite can be run directly with:

```sh
python3 -m unittest discover -s tests -v
```

The `tests/` modules are plain `unittest` files with no third-party
dependencies; they also assert the README and `tools/README.md` contain their
expected content and no trailing whitespace.

## Development conventions

See [CLAUDE.md](CLAUDE.md) for the repository's collaboration and development
conventions. Do not edit files under `.cortana/` for ordinary feature work:
that directory is the contract baseline.
