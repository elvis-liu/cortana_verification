---
name: quick-fix
description: Use this skill to implement a minimal, verified quick fix for a diagnosed problem — apply the smallest fix for the root cause, add or update tests, verify the reproduction no longer occurs and the acceptance definition holds, and run the host's declared incremental gate (`gate.incremental`). Runs in two modes chosen by the prompt — first fix (after `quick-analyze`) or review rework (after a quick review returned concerns) — and submits `summary` + `verified`. Trigger when invoked by the `fix` / `rework_fix` steps of the quick-fix chain, or on phrases like "quick fix", "最小修复", "快速修复". Do NOT trigger for analysis/reproduction (`quick-analyze`), for design-doc work (`feature-design`), or for opening/merging a PR (`prit`).
---

# quick-fix — minimal fix, verified against its acceptance

The unit of work is **one diagnosed problem → the minimal verified fix**. The prompt tells you which mode you are in and gives you the inputs:

- **First fix** (after `quick-analyze`): the root cause, reproduction steps, reproduction evidence, and the `acceptance` definition.
- **Review rework** (after a quick review returned concerns): the same context plus the review summary and its findings (the blocking items to address).

Either mode ends the same way: the problem is fixed at its root cause, tests cover it, the reproduction no longer occurs, `acceptance` holds, the host's incremental gate is green, and `submit_result` reports `summary` + `verified`.

## Project configuration

This station needs: none.

Resolve path placeholders before any file operation. Docs-side categories
(`<designs_dir>` / `<research_dir>` / `<adr_dir>` / `<architecture_dir>`)
resolve through the docs CLI: `uv run python tools/docs.py categories --json`
when `uv` is on PATH, otherwise `python3 tools/docs.py categories --json` —
a missing-module error is a deployment bug — surface it, never self-rescue.
Origins-side anchors (`<scenarios_dir>`, `<pool_dir>`) come from
`.cortana/origins.yaml` at the repo root. Full field semantics and failure
handling: see the `origin-analyze` skill's Project configuration section. If
a needed key is missing or its path does not exist, stop and ask the user —
never guess a default.

## Gate commands

This station's gate commands come from the host environment manifest,
`.cortana/environment.yaml` at the repo root — read it when a gate step is
reached. `gate.incremental` (incremental gate steps) and `gate.full` (full gate
steps) are independent: when only one is declared, only that gate runs.

- **Declared** — run the declared command string exactly, from the repo root.
- **Undeclared** — manifest missing, or the needed key absent / null / empty
  (including whitespace-only): skip that gate, continue the flow, and state in
  the station output that the host declares no `gate.incremental` / `gate.full`
  command so the gate did not run. Never pass silently, never guess a default,
  never fall back to a hardcoded command.
- **Broken manifest** — file present but unparseable or structurally invalid
  (not valid YAML, top level not a mapping, unknown top-level key, `language`
  missing, empty, or not a string, `gate` present and non-null but not a
  mapping or holding an unknown member or a non-string value):
  stop at the gate step and surface the broken manifest; never treat it as
  "not wired".

## Workflow

### 1. Read the contract

- **First fix**: work from the root cause, reproduction steps, reproduction evidence, and `acceptance` in the prompt.
- **Rework**: additionally address every review finding — especially the blockers; rework is the second pass on the same fix, not a fresh investigation.

### 2. Make the minimal fix

- Fix the root cause the analysis identified — the smallest change that resolves it.
- Do not refactor adjacent code, rename unrelated things, or add speculative abstraction.
- If the accepted fix would require a design decision (a structural change, a new contract, a multi-part redesign), stop and report it in `summary` rather than forcing a sprawling change — set `verified: false` and explain why.

### 3. Cover it with tests

- Add or update the tests `acceptance` asks for (or the equivalent test for the fixed behavior).
- The tests must fail before the fix and pass after it — a passing test that would also pass on the broken tree proves nothing.

### 4. Verify

All three checks must hold before `verified: true`:

1. **The reproduction no longer occurs** — re-run the reproduction from the analysis and confirm it passes.
2. **`acceptance` holds** — run the acceptance check (test command / observable assertion) and confirm the expected outcome.
3. **The incremental gate is green** — from the repo root, run the command declared in `gate.incremental` (see Gate commands). The declared command routes changed paths itself; do not narrow or replace it with a hand-picked subset. A red incremental gate is a failure to fix, never something to report past.

Do not run the full gate (`gate.full`) — it is deferred to the chain tail. If `gate.incremental` is undeclared, skip it and say so in `summary`; if the manifest is broken, stop at the gate step and surface it.

### 5. Submit result

Call `submit_result` with:

- `summary` — what changed (files and the fix), the verification results, and anything the user must know (including a skipped undeclared gate or a blocker);
- `verified` — `true` only when the reproduction is gone, `acceptance` holds, and the incremental gate is green; otherwise `false` with the reason in `summary`.

## Iron rules

- **Minimal fix at the root cause.** No drive-by refactors, no unrelated file edits.
- **No design document.** The design-doc path is `feature-design` / `lightweight-design`, not this chain.
- **No PR.** Landing is the chain tail's job (`prit`); leave the change uncommitted for the `land` step.
- **Tests ride with the fix.** The acceptance definition names tests or observable checks — satisfy them.
- **Never report a red gate as success.** `verified` is the honest conjunction of the reproduction, `acceptance`, and `gate.incremental` — when any is red or unverified, submit `verified: false`.
- **Never run the full gate or a hardcoded gate command.** Only the host-declared `gate.incremental` (see Gate commands).

## Pitfalls

- **Don't "fix" around the reproduction.** Making the symptom disappear without addressing the diagnosed root cause is not a fix.
- **Don't weaken the acceptance.** If `acceptance` cannot be met, report `verified: false` with the reason — do not rewrite the acceptance to fit the patch.
- **Don't hand-narrow the gate.** Run the declared command as-is; the selector routes changed paths itself.
- **Don't mark `verified: true` before every check passed.** The chain uses it to decide whether the repair may flow to the PR.

## When NOT to use this skill

- **The problem is not yet analyzed / reproduced** — that's `quick-analyze`.
- **The change needs a design document** — that's `feature-design` (and the lightweight-design chain).
- **You are opening or merging the PR** — that's `prit`.
