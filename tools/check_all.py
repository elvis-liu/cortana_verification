#!/usr/bin/env python3
"""Repository gate runner — runs the test suite under ``tests/``.

The workflow gate commands (``.cortana/workflows/*/workflow.yaml``) invoke this
script as ``python tools/check_all.py [--changed] [--timeout N]`` from the repo
root. Stdlib only: the suite is plain ``unittest``.

  --changed   incremental mode: run only the test modules related to paths
              changed against ``origin/main`` (including the working tree).
              Falls back to the whole suite when no changed path maps to a
              test module.
  --timeout N wall-clock limit in seconds; 0 (default) disables it.

Exit code 0 when every selected test passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import signal
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = REPO_ROOT / "tests"


def _changed_paths() -> list[str]:
    """Paths changed vs origin/main plus uncommitted changes."""
    paths: set[str] = set()
    commands = (
        ["git", "diff", "--name-only", "origin/main...HEAD"],
        ["git", "diff", "--name-only", "HEAD"],
        ["git", "ls-files", "--others", "--exclude-standard"],
    )
    for cmd in commands:
        proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
        if proc.returncode == 0:
            paths.update(line.strip() for line in proc.stdout.splitlines() if line.strip())
    return sorted(paths)


def _select_test_modules(changed: list[str]) -> list[str]:
    """Map changed paths onto test module stems; empty means run everything."""
    test_stems = {p.stem for p in TESTS_DIR.glob("test_*.py")}
    selected: set[str] = set()
    for rel in changed:
        path = Path(rel)
        if path.suffix != ".py":
            continue
        if path.stem in test_stems:
            selected.add(path.stem)
        elif f"test_{path.stem}" in test_stems:
            selected.add(f"test_{path.stem}")
    return sorted(selected)


def _build_suite(modules: list[str]) -> unittest.TestSuite:
    loader = unittest.TestLoader()
    sys.path.insert(0, str(TESTS_DIR))
    if modules:
        return loader.loadTestsFromNames(modules)
    return loader.discover(str(TESTS_DIR))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the repository test suite.")
    parser.add_argument(
        "--changed",
        action="store_true",
        help="only run tests related to paths changed against origin/main",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=0,
        help="wall-clock limit in seconds; 0 disables it",
    )
    args = parser.parse_args()

    modules = _select_test_modules(_changed_paths()) if args.changed else []
    if args.changed:
        print(
            f"[check_all] incremental: {len(modules)} matched test module(s)"
            f"{': ' + ', '.join(modules) if modules else ' — running full suite'}",
            file=sys.stderr,
        )

    if args.timeout > 0:
        def _on_alarm(_signum: int, _frame: object) -> None:
            raise TimeoutError(f"gate exceeded {args.timeout}s timeout")

        signal.signal(signal.SIGALRM, _on_alarm)
        signal.alarm(args.timeout)

    try:
        result = unittest.TextTestRunner(verbosity=2).run(_build_suite(modules))
    except TimeoutError as exc:
        print(f"[check_all] FAILED: {exc}", file=sys.stderr)
        return 1
    finally:
        if args.timeout > 0:
            signal.alarm(0)

    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
