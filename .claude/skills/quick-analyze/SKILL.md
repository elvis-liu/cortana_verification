---
name: quick-analyze
description: Use this skill for the read-only analyze-and-reproduce phase of a quick fix — locate the root cause, actually reproduce the problem with recorded evidence, and state an explicit post-fix acceptance method (`acceptance`) that the fix and rework steps verify against. Trigger when invoked by the `analyze_reproduce` step of `station-quick-fix` (the quick-fix chain's head), or when a quick fix needs its problem analyzed, reproduced, and given a verifiable acceptance definition before any code is changed. Do NOT trigger to implement the fix (`quick-fix`), to write a design doc (`feature-design`), or to land a PR (`prit`).
---

# quick-analyze — analyze, reproduce, and define the post-fix acceptance

The quick-fix chain never starts writing code from a vague bug report. This skill is its read-only first stage: **analyze** the problem to a root cause, **actually reproduce** it with recorded evidence, and **commit to a concrete post-fix acceptance method** (`acceptance`) that both the fix step and the review-rework step will verify against. It exists so "verify the fix" is a settled contract defined before a single line changes, not a judgement made afterwards by whoever wrote the patch.

The unit of work is **one problem → a root cause + reproduction evidence + an acceptance definition**. It changes no product code.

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

## Workflow

### 1. Analysis first

Before running anything, find where the problem lives and form a root-cause hypothesis:

- Read the task description and the code paths it points at — entry point, call chain, the failure site.
- Cite concrete `file:line` locations for the suspected cause. A hypothesis without a code path is a guess.
- Record the reasoning that connects the observed symptom to the suspected cause.

### 2. Actually reproduce

Reproduction is mandatory — a plausible hypothesis is not evidence.

- Construct and run a **minimal** reproduction: a failing command, a focused test, or a short observable sequence. Keep it as small as the problem allows.
- Record the reproduction **evidence**: the exact command and the relevant output (error, assertion, response).
- Temporary files created for reproduction live **outside the repository** or are cleaned up before you finish — the working tree must stay clean of scratch files.

### 3. Define the post-fix acceptance

Write `acceptance` as a concrete, checkable definition of "fixed" — this text is the contract the fix and rework steps verify against:

- Which tests to add or update (name the test file and behavior under test), and the expected command outcome;
- Or the observable behavior assertion (specific response, log line, state transition) that must hold after the fix;
- It must be verifiable without guessing — "works correctly" is not an acceptance definition.

### 4. Origins background lookup

If the task description carries a `来源 origins 条目: O-NNN` line with a non-empty ID (the rendered `chain.origin_id` value), read that entry directly — `python3 -m agent_runner.mechanisms.origins show <id>` prints its Summary as background. Only when no ID is given (a topic-only task that still looks like it came from the origins pool) fall back to looking the entry up by title — `python3 -m agent_runner.mechanisms.origins list` enumerates entries, and `python3 -m agent_runner.mechanisms.origins show <id>` reads the matching entry's Summary as background. If the lookup is ambiguous or finds nothing, ask the user with `AskUserQuestion`. The origins CLI ships inside the agent-runner package as `agent_runner.mechanisms.origins`; a missing-module error is a deployment bug — surface it, never self-rescue.

### 5. Submit result

End the step through `submit_result` with the structured payload:

- `root_cause` — the diagnosed cause with its code locations;
- `repro_steps` — the reproduction steps/commands;
- `repro_evidence` — the observed output proving the problem;
- `acceptance` — the post-fix acceptance definition from step 3;
- `reproduced` — `true` when the problem reproduced, `false` when it could not.

When `reproduced` is `false`, do not guess a fix: submit `reproduced: false` and state the blocker in the summary/root_cause text — the workflow fails the chain on it.

## Iron rules

- **No product code changes.** Analysis and reproduction only — the fix step owns the change.
- **Reproduce, don't assume.** A root cause without recorded reproduction evidence is not done.
- **Every fix needs an acceptance definition.** `acceptance` must be concrete and checkable before the fix step starts.
- **Cannot reproduce → say so.** Submit `reproduced: false` with the blocker explained; never invent a fix path.
- **No scratch residue.** Temporary reproduction artifacts stay outside the repo or are removed.
- **No PR, no full gate.** This stage neither opens a PR nor runs the full gate (`gate.full`); the fix step owns the incremental gate.

## Pitfalls

- **Don't skip reproduction because the bug "is obvious".** The reproduction evidence is what the fix step and the reviewer check the fix against.
- **Don't write the acceptance after the fact.** It is fixed here, before the fix — softening it afterwards hides a failed fix.
- **Don't widen the investigation into a refactor plan.** Record adjacent problems you notice in the summary; they are not this quick fix's scope.
- **Don't edit product code to make a failure observable.** Instrument temporarily outside the repo or via commands; leave no edits behind.

## When NOT to use this skill

- **The problem is analyzed and reproduced — now fix it** — that's `quick-fix`.
- **The work needs a design document** — that's `feature-design`.
- **You are landing a finished chain** — that's `prit`.
