---
name: scenario-test
description: Use this skill whenever the user wants to promote a scenario's `@wip` BDD specs into real CI guards — verify the scenario's derived design docs (including the refinement chain) are all fully landed, strip `@wip` from the Gherkin scenarios whose ACs the landing actually closed (mixed state: only the landed ones), run the host-declared incremental gate green, and triage any red spec. Trigger on phrases like "promote the spec", "promote the BDD specs", "strip the @wip", "turn the specs into real guards", "spec 转守护", "摘 @wip", "转真守护", "BDD 转守护", "scenario test", or whenever the user references a scenario whose design chain has fully landed and wants its `be/bdd/` specs activated. Do NOT trigger for writing new specs (`scenario-specify`), for closing out the scenario or syncing architecture docs (`scenario-finalize`), for post-landing gap analysis (`design-review`), or for implementing phases (`phase-implement`).
---

# scenario-test — promote `@wip` BDD specs into real guards

BDD specs land tagged `@wip` (auto-skipped by `be/bdd/conftest.py`) so the suite stays CI-green before the implementation exists. This skill flips them live — but only when the implementation *actually* exists. It is the station between `design-review` and `scenario-finalize` (see [`docs/development-workflow.md`](../../../docs/development-workflow.md) §3.7): verify the scenario's whole design chain landed, strip `@wip` selectively per AC, run the incremental gate green, and triage reds.

The unit of work is **one scenario → its `.feature` files promoted + suite green**. It edits `.feature` files and (for translation drift only) their steps modules; it never writes product code.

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

Takes one argument: the path to a **scenario doc** under `<scenarios_dir>/`. If the user names a design doc instead, resolve its upstream scenario via the doc's §1 / Overview link — a design doc with no upstream scenario has no specs to promote (specs link to scenario docs; the lite path skips this station). If no path is provided, stop and ask which scenario. Do not guess.

## Workflow

### 1. Pre-flight gate: the whole chain landed

Resolve the scenario's derived design chain — every design doc whose §1 cites the scenario, plus each doc's refinement chain (`<topic>-refine.md` linking back). Same resolution mechanism as `scenario-finalize` step 1. Review records (`<topic>-review.md`) carry no phases — read them for context, never count them in the chain.

Then verify every doc in the chain has all phases complete (same completion-marker search `/phase-implement` and `/design-review` use). Any pending phase → **stop** and tell the user to finish landing via `phase-implement` first. A tag stripped before its implementation exists just converts a green skip into a red failure.

### 2. Find the scenario's specs

Scan `be/bdd/features/*.feature` for first-line `# link: <scenarios_dir>/<topic>.md` comments pointing back to this scenario — each file carries the host's resolved directory, so match against the resolved `<scenarios_dir>` value. No hits → the scenario skipped the spec station; report that and end — `scenario-finalize` does not wait for this station, so the user can proceed there directly.

### 3. Map ACs to landed phases, strip selectively

For each `@wip` Scenario (scenario names carry the `AC-N` prefix), decide whether the landed chain actually closed that AC:

- Evidence: the design doc's testing-design section and phase rows attributing AC-N to specific phases, phase-completion markers on those rows, and any 实施注记 recording that a landed phase closed an AC. A phase-implement report line "this phase closes AC-N" is exactly this evidence.
- **Closed** → delete the `@wip` tag line above that Scenario.
- **Not attributable, or attribution uncertain** → leave it tagged and say so in the report. Promoting a spec on a guess produces a red suite and a false alarm.
- **Mixed state is the norm** — one `.feature` may end up partially promoted (some ACs landed, others deferred to future work). Never strip wholesale "since the chain is done": the chain being done doesn't mean every AC shipped — scope trims and deferrals are common.

Also update the feature file's **first-line link comment** when its `@wip` inventory note (e.g. `全部 @wip：…`) goes stale after promotion.

### 4. Run the incremental gate green

From the repo root, run the command declared in `gate.incremental` (see Gate commands). The declared command routes changed paths itself — do not narrow or replace it with a hand-picked subset. For this station's change set that means:

- a `.feature` change routes to the step module(s) bound by its `scenarios(...)` literal;
- a step-module or shared-fixture change routes to the module itself plus its reverse import closure; a conftest change routes to its directory subtree;
- the precise round keeps `@long_tail` scenarios in scope (its mark expression only excludes slow / quarantine).

Expected: every promoted scenario **passes** (not skipped), every remaining `@wip` scenario in the touched feature files is skipped. Confirm the promoted scenario IDs appear under *passed*, not *skipped* — a tag removed from the wrong scenario (or a stale duplicate tag) silently degrades the guard into a no-op.

The **full** gate is deliberately deferred to the chain tail / CI: per-station incremental green is fast feedback, and the chain-tail gate (`gate.full` on the finalize station, or the remote PR run when CI is active) plus the gate's periodic true-full refresh are the suite-wide backstop. Unrelated full-suite reds are not this station's job — this station only owns the scenarios it promotes. If the gate is undeclared, follow Gate commands (skip it and state that it did not run).

### 5. Triage red specs — exactly four dispositions

A promoted scenario that fails is a signal, and the signal has four possible causes. Diagnose from the gate's failure output before touching anything — and locate the fix's owning surface before picking a disposition:

1. **Implementation genuinely missing, inside this scenario's design family** — the design doc claims the phase landed, but the observable behavior doesn't exist, and the fix belongs on a surface one of this scenario's design docs owns. **Stop.** Hand back to `phase-implement` and flag the design-vs-reality gap explicitly (this is also `design-review` material later). Do not proceed to `scenario-finalize` on top of a broken guard.
2. **Out-of-family pre-existing defect** — the failing Then exercises a surface **no design doc in this scenario's family owns** (a pre-existing defect elsewhere in the product, e.g. an older chain's landed code). **Never route this back to `phase-implement`**: that station can only land phases of the family's docs, so the handoff is an empty bounce that loops the chain (`test → implement → review → test`, the mirror of the review→refine loop `design-review`'s closed-family rule guards against). Two exits, in order:
   - **Verifiably fixed elsewhere since the spec went red** — the current tree contains the fix (typically: this scenario stalled, the defect was fixed on main, and this chain synced main since). Strip the `@wip` and let the run prove it: the passing scenario itself plus a pointer to the fixing change is the promotion evidence.
   - **Still broken** — keep the spec `@wip`, record the blocker in the scenario doc (root cause with `file:line` and the owning surface), capture an origins entry so the defect gets its own chain, and proceed to `scenario-finalize`. A documented `@wip` with a drained origin is a legitimate terminal state; an unbounded rework loop is not.
3. **Spec translation drift** — the step details mismatch reality: the most common case is a provisional invocation surface that `scenario-specify` had to guess before `feature-design` decided the real shape (isolated in a single module-level constant, commented provisional). **Fix the spec/steps themselves** — this is the *only* case where editing spec content is allowed: fix the mechanical translation (command shape, endpoint path, fixture setup) to match the landed reality. Never touch the acceptance semantics — no new assertions, no dropped Then-clauses.
4. **AC ambiguity** — the Then cannot be decided as written ("the report is clear" — clear how?). **Stop.** The scenario doc needs revision first; send the user back to `origin-analyze`. Don't silently pick a semantics to make it pass.

Iterate steps 4–5 until the promoted specs are green or a stop condition fires. Never end a run in a silently half-green state: the outcome is either *green + report* or *stopped + triage report naming the disposition*.

### 6. Report + next station

Report: which ACs were promoted, which stay `@wip` and why (for out-of-family blockers: the recorded root cause and the origin ID it drained to), any translation drift fixed (pointing at the constant/step that changed), and the gate round's pytest tally for the touched modules (passed / skipped). Then prompt the next station: `scenario-finalize` — the soft precondition this station posed is now satisfied (or explicitly N/A for the ACs still `@wip`).

## Iron rules

- **Out-of-family reds exit forward, not back.** A red spec whose root cause lies outside the design family drains to origins and finishes through `scenario-finalize` — or promotes once the fix is verifiably in the tree. It never bounces to `phase-implement`, which has no phase to land and would loop the chain.
- **Whole-chain-landed before stripping.** The pre-flight gate is not negotiable — half-landed chains promote specs that can only fail.
- **Only verifiably-closed ACs get promoted.** Uncertain attribution stays `@wip`; a skipped scenario costs nothing, a false guard costs a red CI and a false alarm.
- **No product code.** A red spec never means patching `be/app/` to make it pass — it means triage (step 5).
- **Spec edits only fix translation drift.** Acceptance semantics are untouchable here — a Given/When/Then change that alters what is asserted belongs in the scenario doc, not in this skill.
- **AC IDs are stable.** Never renumber, never absorb.
- **Promotion is observed, not assumed.** A promoted scenario must show as passed (not skipped) in the gate output; if the gate did not run, say so in the report.
- **The run ends green, or ends stopped.** No in-between.

## Pitfalls

- **Don't strip wholesale.** "The chain is done" ≠ "every AC shipped". Walk the AC ↔ phase attribution per scenario; mixed promotion states are the expected outcome, not an anomaly.
- **Don't touch `smoke.feature`.** Its `@wip` scenario is the deliberate infrastructure self-check (one pass + one skip proves the skip hook works). It stays tagged forever.
- **Don't forget the steps side of drift.** The `.feature` file can be perfectly faithful while the steps module drifted — the provisional invocation constant `scenario-specify` left behind is the prime suspect. Check both before concluding "implementation missing".
- **Don't narrow the gate by hand.** Run the declared `gate.incremental` command as-is — its selector routes `.feature` changes to bound step modules and step / fixture changes through import closure / conftest subtrees; the whole-suite backstop belongs to the chain-tail full gate / CI, not this station.
- **Don't leave the first-line link comment stale.** The `# link:` line often carries a parenthetical `@wip` inventory that goes false the moment you promote.
- **Don't read "skipped" as "promoted".** After step 4, confirm the promoted scenario IDs appear under *passed*, not *skipped* — a tag removed from the wrong scenario (or a stale duplicate tag) silently degrades the guard into a no-op.

## When NOT to use this skill

- **The design chain still has pending phases** — that's `phase-implement`; the specs must keep skipping.
- **The scenario has no specs** (`be/bdd/` has no `.feature` linking back) — the station was skipped at specify time; go straight to `scenario-finalize`.
- **The user wants new specs for new ACs** — that's `scenario-specify` (which decides black-box surface and tags `@wip` itself).
- **A red spec's diagnosis reveals landed code diverges from the design** — stop and surface it; `design-review` is where design-vs-reality gaps get systematically collected, but the immediate handoff is back to the user.
