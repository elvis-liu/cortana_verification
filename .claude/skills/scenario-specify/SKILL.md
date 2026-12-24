---
name: scenario-specify
description: Use this skill whenever the user wants to translate a scenario doc's acceptance criteria (§6, Given/When/Then with AC-N IDs) into executable BDD specs — Gherkin `.feature` files under `be/bdd/features/` plus black-box step definitions under `be/bdd/steps/` (pytest-bdd, `@wip` scenarios auto-skipped until implemented). Trigger on phrases like "write the BDD spec", "spec this scenario", "translate the AC to Gherkin", "make the AC executable", "写 spec", "转 spec", "spec 一下", "AC 转黑盒", or whenever the user references `be/bdd/` and wants specs produced. Do NOT trigger when the user wants feature design or implementation — that is `feature-design` / `phase-implement`. Do NOT trigger for writing or running pytest/vitest tests in `be/tests/` or `fe/` — those are white-box/integration tests, not BDD specs. Do NOT trigger for promoting existing `@wip` specs to real guards — that is `scenario-test`.
---

# scenario-specify — turn scenario ACs into black-box BDD specs

This skill translates the acceptance criteria of a scenario doc (`<scenarios_dir>/<topic>.md` §6) into executable Gherkin specs under `be/bdd/`. It exists to force the question **"what exactly does this Then assert?"** at spec time — before any design or code exists — so requirement ambiguity surfaces here, not at acceptance time. Unimplemented ACs are tagged `@wip` and auto-skipped by `be/bdd/conftest.py`, so the suite can land before the implementation and stay CI-green; `scenario-test` later strips the tags to turn them into real guards.

The unit of work is **one scenario doc → one `.feature` + one steps module**. No design doc, no product code.

## Project configuration

This station needs: `<scenarios_dir>`.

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

### 1. Read the scenario doc

Read the whole doc. §6 (验收标准) is the direct input — each AC-N becomes one Gherkin Scenario. §1–§5 supply the context you need to translate faithfully: §3 现状 tells you what already exists (existing endpoints, existing fallback behavior are fair game for Given/Then), §5 names the cross-cutting constraints the spec is guarding.

If the input is an origin item or a raw conversation instead of a scenario doc, stop — analysis comes first (`origin-analyze`).

### 2. Screen each AC for a black-box surface

A spec can only exist per AC if the AC has an observable black-box surface in `be/`:

- **HTTP user surface** — an API endpoint the scenario's user-visible behavior flows through. Drive it with the `async_client` fixture (session-scoped ASGI client against the real `create_app()`, hosted in the root `be/conftest.py` so `tests/` and `bdd/` share one registration).
- **Filesystem-observable behavior** — a command, script, or tool whose outcome is observable via exit code / stdout / files on disk. Drive it with `subprocess` against a fixture tree.

For each AC, decide:

- **Black-box surface exists** → translate it (step 3).
- **AC describes an internal code contract** (class signature, `__all__`, internal protocol, module layout) with no HTTP or filesystem entry point → **stop and feed back**. Do not write a "formally BDD, actually white-box" spec that imports `app.*` internals. Suggest either revising the scenario doc (add an observable surface) or explicitly skipping this AC's spec — the guard belongs in `be/tests/` white-box tests.
- **AC's user surface is purely frontend** (no BE API entry at all) → the whole station may be skippable; tell the user, and if they confirm skip, annotate the scenario doc with "spec 跳过：无 BE 黑盒面" (FE behavior guards live in `fe/` vitest, covered by feature-design's testing design).

### 3. Write the `.feature` file

Output `be/bdd/features/<topic>.feature` (underscore slug derived from the scenario doc's kebab-case `<topic>`; matches `smoke.feature` precedent). Structure:

- **First line is a comment linking back to the scenario doc** — `# link: <scenarios_dir>/<topic>.md`, with the placeholder resolved to the host's real directory before writing (the feature file carries a concrete path, never the placeholder) — this is how `scenario-test` later finds the specs belonging to a scenario.
- One `Feature:` block titled after the scenario, with a short description.
- **One Scenario per AC**, named with the AC ID prefix so the AC ↔ scenario mapping is greppable: `Scenario: AC-2 — missing zh-CN entry fails the gate`.
- Given/When/Then lines translate the AC's own Given/When/Then faithfully — see the iron rules for what "faithfully" forbids.
- Tag scenarios `@wip` **iff** the AC is not yet implemented (default for specs written before `feature-design`). Already-implemented ACs run live untagged.

### 4. Write the steps module

Output `be/bdd/steps/test_<topic>.py`:

- `scenarios("../features/<topic>.feature")` at module top.
- Step definitions are **black-box only**:
  - HTTP surface → inject `async_client` and call real endpoints; assert on `response.status_code`, `response.json()` (envelope `{code, message, data}` where applicable).
  - Filesystem surface → build a fixture tree under `tempfile`, invoke the tool via `subprocess`, assert on exit code / stdout / files.
  - **Never `import app.*`** (or any internal module) to drive or inspect the system under test. Importing test helpers from `be/tests/` is fine; importing product internals is not.
- If the invocation surface (command name, CLI shape) isn't decided yet because `feature-design` hasn't run, pick the most natural provisional shape per repo conventions, isolate it in one module-level constant with a comment marking it provisional, and flag the assumption to the user — `scenario-test` is allowed to fix translation drift when the real shape lands.

### 5. Run the suite

```bash
cd be && uv run pytest bdd/ -q
```

Expected: every live (untagged) scenario green, every `@wip` scenario skipped. If a live scenario is red **because the implementation doesn't exist yet**, the answer is `@wip` — never patching `be/app/` to make a spec pass. If it's red because the step translation itself is wrong, fix the step.

### 6. Prompt the next station

After the spec lands, tell the user where it goes next — do not chain there automatically: `feature-design` (the specs' @wip inventory is useful input — it tells design which ACs already have a guard scaffold waiting). Remind them that per the workflow's 待审核决策 #4, this station was the strongly-recommended default, and skipping it for future scenarios is an explicit user decision.

## Iron rules

- **Translate ACs, never rewrite them.** No added or dropped acceptance points. A Given/When/Then line in the feature file must trace back to the AC's own clauses. If you find yourself inventing a new assertion, stop — that's a new AC, and it belongs in the scenario doc (flag it to the user instead).
- **Ambiguity → stop and feed back.** If an AC can't be translated without guessing ("the report is clear" — clear how? exit code? message content?), surface the ambiguity and propose a scenario-doc revision. Don't silently pick a semantics.
- **Black-box only** — no `import app.*` in steps, no direct service/model calls, no DB inspection to verify outcomes when an HTTP response or file already carries the outcome.
- **No product code.** If the implementation is missing, the remedy is `@wip`, not `be/app/`.
- **AC IDs are stable** — scenario names carry the AC-N prefix; never renumber.
- **No dedup against `be/tests/`.** White-box/integration tests and BDD black-box specs are complementary; covering the same AC in both is expected and fine.

## Pitfalls

- **Don't write white-box specs in Gherkin clothing.** If the only way to make a Scenario pass is importing an internal module, the AC has no black-box surface — feed back (step 2), don't force it.
- **Don't let Given steps build implementation-shaped fixtures.** Fixture trees should mimic the *observable* inputs (files a real change would contain, requests a real user would send), not internal data structures.
- **Don't tag already-implemented ACs `@wip`.** `@wip` means "AC not implemented yet", not "not verified yet" — a live green spec on existing behavior is a valid regression guard landing today.
- **Don't forget the first-line `# link:` comment.** `scenario-test` discovers specs by that link; a feature file without it is orphaned from its scenario.
- **Don't over-parameterize.** One Scenario per AC with concrete literal values beats a Scenario Outline that abstracts the AC away. Spec readability to non-engineers is the point of Gherkin.
- **Don't spec ACs the scenario doc doesn't have.** If the spec exposes a missing acceptance point, that's scenario-doc feedback, not a spec you quietly add.

## When NOT to use this skill

- **The scenario doc doesn't exist yet** — the input must be a `<scenarios_dir>/` doc (or the user must be sent to `origin-analyze` first).
- **No AC has a BE black-box surface** — pure FE behavior or pure internal-contract scenarios skip this station; guard coverage belongs to `fe/` vitest or `be/tests/` white-box tests.
- **The user wants to promote existing `@wip` specs to real guards** — that's `scenario-test`, a later station that requires the derived design docs to have landed.
- **The user wants design or implementation** — `feature-design` / `phase-implement`.
