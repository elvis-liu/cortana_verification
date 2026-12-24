# tools-readme — design review

> **Review**: 2026-12-24 — post-landing review of [tools-readme.md](tools-readme.md).
> Upstream scenario: none — opened from origins pool [O-002](../../origins/ideas.md).
> Status: clean

## 1. Verdict

All phases landed: `tools-readme.md` §7 has its single phase **P0** marked `[x] ✅ (2026-12-24 完成)`
with the mandatory checklist ticked, and both §10 decisions (§8.1 location, §8.2 language) are resolved
and honored by the landed files. Two findings, both `nice-to-have` (0 blocker, 0 should-fix), across
2 dimensions; recommended destination: **direct fix** for GAP-2 (one-line README clarification) and
**no action** for GAP-1. The landed pair (`tools/README.md`, `tests/test_tools_readme.py`) matches the
design, and re-run probes confirm the documented CLI surface (see dimension 9 evidence).

## 2. Dimension summary

| # | Dimension | Result | Findings |
| --- | --- | --- | --- |
| 1 | Design omissions | clean | 0 |
| 2 | Implementation deviations | gaps | 1 |
| 3 | Dangling decisions | clean | 0 |
| 4 | Leftover deferrals | clean | 0 |
| 5 | Weak tests | clean | 0 |
| 6 | Architecture drift | clean | 0 |
| 7 | Cross-cutting debt | clean | 0 |
| 8 | Implementation quality | gaps | 1 |
| 9 | Runtime effect & operability | clean | 0 |

## 3. Findings

### GAP-1 — tools/README.md exceeds the design's ~40-line budget
- **Dimension**: 2 Implementation deviations
- **Severity**: nice-to-have
- **Evidence**: `tools/README.md:1-47` — file is 47 lines; `tests/test_tools_readme.py:1-34`.
- **Design said**: `tools-readme.md` §5.2 — "`tools/README.md` 控制在约 40 行以内".
- **Reality**: The landed README is 47 lines (blank lines and two fenced usage blocks included).
- **Impact**: None in practice — the extra lines are formatting, not added scope; the soft "约" qualifier
  makes this a minor deviation, not a regression.
- **Suggestion**: Leave as is; do not compress away the section structure just to hit the number.
- **Destination**: no action

### GAP-2 — "exit semantics" pointer resolves to a docstring that does not enumerate exit codes
- **Dimension**: 8 Implementation quality
- **Severity**: nice-to-have
- **Evidence**: `tools/README.md:41-42` — "See the script docstring for the full flow and exit semantics."
  `tools/pr_merge.py:2-36` documents the five-step flow and only one non-zero case (`tools/pr_merge.py:26-27`,
  baseline drift "non-zero exit is data for the caller"); actual exit codes are `0` on success
  (`tools/pr_merge.py:641`, `tools/pr_merge.py:673`) and `1` on every refusal/failure via `_fail`
  (`tools/pr_merge.py:95-97`, e.g. `:437`, `:440`, `:601`, `:701`).
- **Design said**: `tools-readme.md` §5.2 item 3 outlines pr_merge's purpose/usage/precondition but does not
  require an exit-code line (only check_all's section requires exit codes).
- **Reality**: A reader following the README pointer to learn pr_merge's exit contract finds no exit-code
  statement there; only `check_all.py` has an explicit "Exit code:" line (`tools/README.md:22`).
- **Impact**: Minor operator friction — the caller/user must read `main()`/`_fail` to learn that success is
  `0` and every refusal/timeout is `1`.
- **Suggestion**: Add one line under the `pr_merge.py` bullet list, mirroring check_all:
  `Exit code: 0 on a completed merge, 1 on any refusal, CI failure, or timeout.` (verified against
  `_fail` and the two `return 0` paths).
- **Destination**: direct fix

## 4. Destinations

- **Refinement design** (`tools-readme-refine.md`): none — no design decision needed.
- **Origins pool**: none — design §10 future-work items (auto-generation, architecture doc, CI docs) are
  already recorded deferrals and belong to `scenario-finalize`'s drain-back, not to this review.
- **Direct fix** (no design needed): GAP-2 — one-line exit-code statement in `tools/README.md` — landed 2026-12-24 (direct-fix).
- **No action**: GAP-1 — recorded so it isn't re-reported; 47 lines is within "约 40 行".

### Evidence notes (dimension 9)

Re-run probes on 2026-12-24 from the repo root:

- `python3 tools/check_all.py` → 6 tests OK, exit 0 (both `test_readme` and `test_tools_readme`).
- `python3 tools/check_all.py --changed` → matched `test_tools_readme`, 4 tests OK, exit 0.
- `python3 tools/check_all.py --help` → flags `--changed`, `--timeout` match `tools/README.md:14`.
- `python3 tools/pr_merge.py --help` → flags `--interval` (default 15), `--timeout` (default 1800) match
  `tools/README.md:33-37`.
- Landing commit `8198e85` touches only `docs/designs/2026.12/tools-readme.md`, `tools/README.md`,
  `tests/test_tools_readme.py` — `README.md` and `tools/*.py` untouched, matching §6 manual-acceptance item 3.
- §7/§8.1/§8.2 claims verified against code: `_select_test_modules` at `tools/check_all.py:45`,
  `main` at `tools/check_all.py:68`, `run_merge` at `tools/pr_merge.py:586`, workflow gate callers at
  `.cortana/workflows/station-chain-land/workflow.yaml:99` and
  `.cortana/workflows/station-scenario-finalize/workflow.yaml:92`.
