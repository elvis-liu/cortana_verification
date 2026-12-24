---
name: direct-fix
description: Use this skill to land the "Direct fix" bucket of a design-review record — the small, no-design-needed findings (GAP-N items) the review classified as safe to fix on their own. It runs right after `design-review` (on the chain, its step inherits the review session's transcript context), fixes each bucketed item, runs the incremental check gate, and annotates the record with what landed. Trigger on "direct fix", "land the direct fixes", "落地直修项", "直接修复这些小问题", or when invoked declaratively by the `direct_fix` step of `station-design-review`. Do NOT trigger for producing a review record (`design-review`), for converging gaps into a phased remediation design (`feature-design` refinement mode), or for implementing design phases (`phase-implement`).
---

# direct-fix — land the Direct fix bucket of a review record

`design-review` records findings in a review record and sorts them into §4 Destinations buckets. The **Direct fix** bucket ("no design needed — small enough to land on its own") used to be a suggestion nobody owned; this skill is its owner. The unit of work is **one review record's Direct fix bucket → landed fixes + annotated record**.

This skill deliberately keeps review and repair separated: the reviewer that found the gap does now land it, but in this dedicated skill (on the chain, a step that inherits the review session), never inside `design-review` itself.

## Project configuration

This station needs: `<designs_dir>`, `<architecture_dir>`.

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

## Input

Takes one argument: the path to the review record (`<designs_dir>/<YYYY.M>/<topic>-review.md`). Resolve relative paths from the repo root.

If no path is provided, stop and ask the user which review record to target. Do not guess.

## Workflow

### 1. Pre-flight gate

1. **The record exists and is a review record** — its header carries `> **Review**: YYYY-MM-DD — post-landing review of …`. If not, stop: this skill only consumes review records.
2. **§4 Destinations is present and parseable.** If the record has no Direct fix bucket, or the bucket is empty, or every entry already carries a `landed` annotation — **report "no direct-fix items" and finish**. An empty bucket is a successful no-op, not a failure.

### 2. Land each bucketed item

Work the Direct fix bucket item by item. Each entry cites a `GAP-N`; before touching code, read that GAP's full finding in §3 (Evidence / Design said / Reality / Suggestion) — the suggestion is the shape of the fix; the evidence is where it lives.

Per item:

- **Fix it** if it stays inside the bucket's contract: a small, local change — no design decision, no new phase, no structural move. Tests ride along when the touched behavior is already under test.
- **Skip it, with an annotation** the moment it exceeds that contract — the fix would need a design decision, touch multiple phases, or reshape structure. Do not force it. Append to the bucket entry: `— not landed: <one-line reason>, belongs in <topic>-refine.md / origins`.

You inherited the review session's context (on the chain); the finding's reasoning is in the transcript. Still, **the record is the contract** — if the record and your memory disagree, trust the record and note the discrepancy in your summary.

### 3. Check gate

**Verification rhythm — targeted legs while fixing, one incremental-gate round at the end.** While landing the bucket's fixes, validate each one with a targeted leg against the files you touched (e.g. `cd be && uv run pytest tests/test_<module>.py -x`); the round below runs once after the whole bucket is handled, and once a round starts, stop editing — the round snapshots the tree at its start, so mid-round edits re-enter the next round's change set and get re-verified for nothing.

After all items are handled (fixed or annotated-skipped), run the command declared in `gate.incremental` from the repo root (see Gate commands).

Green → continue. Red → fix, verify with the targeted leg for the failing files, and re-run the round once the cluster converges; if failures look like a genuine design problem rather than a fixable defect, stop and report — do not widen the change to make the gate pass.

### 4. Annotate the record

Back in the review record's §4 Direct fix bucket, annotate each entry:

- Landed: `— landed YYYY-MM-DD (direct-fix)`
- Skipped: the `— not landed: …` line from step 2.

Do not renumber GAP-N IDs, do not touch other buckets, do not change the Status line — the record's machine-read surface stays as `design-review` wrote it.

### 5. Report and stop

Report per item: GAP-N, what changed (files), or why skipped. Then **stop** — do not commit, do not create a PR:

- On the chain, the station's `land` step runs `chain-commit` right after this skill and commits the record, the guard marker, and these fixes together.
- In a plain session, landing is the user's explicit `/prit` decision.

## Iron rules

- **Only the Direct fix bucket.** Items in Refinement design / Origins pool / No action buckets are not yours. If you believe a Refinement-bucket item is actually a direct fix, report it — do not fix it.
- **No scope creep.** A new problem found mid-fix is recorded in your report (and, if real, as an origins item) — never fixed here.
- **No commit, no PR.** This skill leaves the working tree dirty on purpose; the land step / `/prit` owns landing.
- **No `<architecture_dir>/architecture.md` edits.** Architecture sync is `scenario-finalize`'s exclusive job.
- **The gate is part of the fix.** An item is not landed until the host's declared incremental gate (`gate.incremental`; see Gate commands) is green with it in the tree.
- **Empty bucket is a clean no-op.** Report and finish; do not manufacture work.

## Pitfalls

- **Don't promote a bucket item into a refactor.** "While I'm here" is how a direct fix becomes a phase. If the honest fix is bigger than the bucket promised, it goes back with a not-landed annotation.
- **Don't lose GAP-N traceability.** Every annotation cites its GAP-N; the refine doc and `scenario-finalize` walk these links later.
- **Don't mark landed before the gate is green.** The annotation asserts the tree is green with the fix in it.
- **Don't re-run the review.** Doubts about a finding's validity are reported, not re-litigated by silently skipping the item.

## When NOT to use this skill

- **The user wants a review produced.** That's `design-review`.
- **The gaps need a phased remediation design.** That's `feature-design` (refinement mode) consuming the review record.
- **A design doc has unimplemented phases.** That's `phase-implement`.
- **There is no review record yet.** Direct fixes are born classified by a review; unclassified "small fixes" are just work — pick the right station for them.
