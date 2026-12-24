---
name: design-review
description: Use this skill whenever the user wants a post-landing review of a fully-landed design doc — verify what the design promised against what the code actually does, and review the implementation's own quality and runtime effect, producing a standalone review record `<designs_dir>/<YYYY.M>/<topic>-review.md` with code evidence. Trigger on phrases like "review this design", "refine this design", "post-landing review", "review what landed", "review the implementation", "查漏补缺", "复盘这篇设计", "review 一下", "refine 一下", "看看实现有什么问题", "remediation review", or whenever the user references a design doc whose phases are all landed and wants a design-vs-reality plus implementation-quality review. Do NOT trigger for docs with unlanded phases (that's `phase-implement`'s job), for drafting new designs (`feature-design`), for architecture-doc sync and leftover drain-back (`scenario-finalize`), or for promoting `@wip` BDD specs (`scenario-test`).
---

# design-review — post-landing review of a design doc and its implementation

This skill is the deliberate, once-per-doc review pass that runs **after** a design doc's phases have all landed. It does two things the original "gap analysis only" pass did not:

1. **Promise vs reality** — what the design said it would do, checked against what the code and tests actually do.
2. **Implementation effect** — whether the landed implementation is *good enough to live with*: its code quality, its runtime behavior, its operability. A design can be fully honored by code nobody wants to maintain.

The **unit of work is one landed design doc → one review record** (`<designs_dir>/<YYYY.M>/<topic>-review.md`), which is a first-class, reviewable, commit-able artifact — not a chat dump. Producing a refinement design (`<topic>-refine.md`) is a **separate, optional** follow-up that `feature-design` owns; this skill only converges the gaps into a brief for it.

This skill writes no code and edits no architecture doc.

## Project configuration

This station needs: `<designs_dir>`, `<architecture_dir>`, `<scenarios_dir>`.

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

## Input

Takes one argument: the path to the design document to review (under `<designs_dir>/<YYYY.M>/`, or a legacy doc in the frozen root `designs/` archive). Resolve relative paths from the repo root. A given path is read directly — no CLI round-trip.

If no path is provided, locate candidates through the docs CLI instead of scanning the tree: `list --category designs` enumerates the declared design docs (id + title) and `find <topic>` narrows them by file name / title substring — then ask the user which one to review. Do not guess. Invocation: `uv run python tools/docs.py <subcommand>` when `uv` is on PATH, otherwise `python3 tools/docs.py <subcommand>` — never install dependencies; a missing-module error is a deployment bug to surface.

## Workflow

### 1. Pre-flight gate

Three checks; all must pass before any analysis:

1. **All phases landed.** Locate the implementation-phase section (checkbox rows or table rows — same structural search `/phase-implement` uses). Every phase must carry a completion marker (`[x]`, `✅`, "完成", "landed"). If any phase is still pending, **stop** — "gaps" in a half-landed doc are usually just "the phase that would have closed them hasn't run yet." Tell the user to finish landing via `phase-implement` first.
2. **Not already reviewed — judged per *design family*, not per path.** Check the doc's top for a guard marker — `> **Reviewed**: YYYY-MM-DD — see …` (or the superseded `> **Refined**: …` marker written by the retired skill, which still means "this doc had its one pass"). The review record itself is a normal artifact, not a design doc, and is never re-reviewed; a refinement doc it spawns *is* a normal design doc and can be reviewed after *it* lands, under its own guard.
   - **Given a family root that is already reviewed** (the usual chain case: the review station hands over `<topic>.md`, whose marker was written by an earlier pass): look for the newest `<topic>-refine*.md` descendant that is fully landed and carries **no** marker. Review that one — it is the family's only unreviewed member — and say in the record which member you reviewed.
   - **Whole family already reviewed** (the given doc plus every `<topic>-refine*.md` descendant carries a marker): the family is **closed**. Write no record, edit no marker, and report the family as closed together with the path of the newest existing review record. **Reopening a closed family is forbidden** — no "fresh full re-review", no superseding the canonical `<topic>-review.md`, no re-review of post-review commits. On the chain this is exactly what turns `review → refine → implement → review` into an unbounded loop: every re-review of a growing implementation surface finds fresh should-fix findings, which spawn another refine, whose landing becomes the next "unreviewed surface". A closed family leaves the chain through `test` / `finalize`, never through another refine.
3. **The doc has a stable scope surface.** Identify the files/modules the design's implementation phases name (the "implementation surface"). Every finding in step 3 must stay inside it — see the scope rule below.

If the gate fails, report why and stop. Do not review half-landed docs "just the landed parts."

### 2. Pass A — promise vs reality

Read the **entire** design doc, then verify its claims against the actual code and tests along exactly seven dimensions:

1. **Design omissions** — things the design's body promised (a field, an endpoint, a behavior, an error case) that never landed. Evidence: the design section that promises it + the actual file where it should live (cite the file, note the absence).
2. **Implementation deviations** — places where the code diverges from the design (different shape, naming, cascade/validation behavior) **and** the divergence wasn't recorded as an implementation note (`实施注记`) when the phase landed. Deviations already documented in the doc are reconciled, not gaps.
3. **Dangling unresolved decisions** — Pending Review Decisions (`待审核决策`) items that never got a Decision line, or got one the implementation doesn't actually honor.
4. **Leftover deferrals** — Future-work entries, deferred checklist promises, and in-code `TODO` / `FIXME` comments in the implementation surface that trace back to this design.
5. **Weak tests** — testing-design promises (categories, case counts, manual-acceptance steps) the actual test files don't cover. Cite the test file and what's missing.
6. **Architecture drift** — the landed code's structure diverging from what the design described (package layout, layering, module boundaries). Evidence: design section vs. actual paths.
7. **Cross-cutting constraint debt** — the five-item checklist in [`docs/development-workflow.md`](../../../docs/development-workflow.md) §5 (API envelope + error-code/i18n sync, i18n, subproject isolation, simplicity-first, security boundary): constraints the design was subject to (explicitly, or via its upstream scenario §5) that the implementation violates or silently dropped.

### 3. Pass B — implementation effect

Pass A asks "did they build what they said?" Pass B asks "is what they built worth keeping?" Read the implementation surface as a reviewer, not an auditor — this is where the review earns its keep beyond bookkeeping. Two dimensions:

8. **Implementation quality** — defects and costs in the code itself:
   - **Complexity** — functions/modules past this repo's budgets (be module-line budgets are architecture-enforced; check `architecture_tests/` rules), deeply nested branches, or a step function that has quietly become an orchestrator.
   - **Duplication** — the same logic copy-pasted in three or more places instead of extracted.
   - **Error handling** — swallowed exceptions, broad `except`, silent failure paths, error codes raised but never registered in `errors.json`, or user-facing failures that surface as a generic 500.
   - **Concurrency and races** — shared mutable state without a lock/owner, blocking calls inside an event/consumer loop, awaits that interleave over shared state, retry paths that can double-apply.
   - **Resources** — connections/files/tasks never closed, unbounded in-memory accumulation, leaked background tasks.
   - **Performance** — N+1 queries, IO inside loops, unbounded polling, per-request work that should be cached or precomputed.
   - **Observability** — critical failure paths with no log, logs without the identifier needed to correlate, no way to answer "why did this fail for this user."
   - **Data integrity** — non-idempotent writes on retryable paths, partial-failure states with no reconciliation, migrations that can't be re-run.
9. **Runtime effect and operability** — whether the promised behavior is actually reachable and diagnosable in the running system:
   - **Reachability** — the design promised a behavior; is it actually exercisable by the intended user/API/UI, or is the code dead code behind a path nothing calls?
   - **Manual acceptance** — the design's manual-acceptance checklist: is there evidence it was really walked (or is it still unticked and quietly forgotten)?
   - **Evidence standard** — a `clean` verdict on this dimension needs a re-runnable behavioral observation: a subprocess probe, a short-interval run, or a scripted scenario that asserts the observed state — not just a unit-test pass count. Tests written alongside the implementation prove the new branch works; they cannot prove neighboring paths still hold. When no such observation exists, mark the dimension `unknown` with a finding instead of `clean`.
   - **Diagnosability** — when the feature fails in production, can an operator tell from logs/status surfaces what happened?
   - **Configuration and switches** — settings that are read but never applied, defaults that silently override the documented behavior, flags with no off-path.
   - **Edge behavior** — empty state, timeout, retry, and degradation paths: designed or left to crash?
   - **Migration and compatibility** — existing data/config on the upgrade path; a behavior change with no migration step.

**Scope rule for Pass B (hard):** findings must live inside the implementation surface named by the design's phases, or in code the design's behavior directly passes through. A beautiful repo-wide code review is out of scope — this skill reviews *this design's* landing, not the repository. If a real problem sits just outside the surface, record it as one line pointing at the owning doc/origin instead of analyzing it.

**Severity, assigned per finding (both passes):**

- `blocker` — the design's stated behavior is wrong, missing, or dangerous in production.
- `should-fix` — correct but carrying a real cost (maintenance, diagnosability, a known failure mode).
- `nice-to-have` — genuine improvement with no current cost; these are the first to be pruned if the list is long.

**Every finding must carry code evidence** — a `file:line` citation, a path with a note on what's absent, or an explicit "no corresponding code/test found" after a real search. A finding you can't evidence is a hypothesis; either verify it or leave it out. **No fabricated findings to fill quota** — "dimension N: clean" is a valid and common outcome.

**Iron rule for dimension 6:** architecture drift is *recorded* in the review, but this skill **never edits `<architecture_dir>/architecture.md`** — architecture-doc sync belongs exclusively to `scenario-finalize`, which runs its own "verify everything landed first" gate.

### 4. Write the review record

Write `<designs_dir>/<YYYY.M>/<topic>-review.md` — `<YYYY.M>` is the month the review is written; `<topic>` is the reviewed doc's slug. Fixed structure so downstream stations and humans can read it without prose parsing:

```markdown
# <topic> — design review

> **Review**: YYYY-MM-DD — post-landing review of [<topic>.md](<topic>.md).
> Upstream scenario: [<scenario>.md](<scenarios_dir>/<scenario>.md) (omit when none)
> Status: clean | gaps-found

## 1. Verdict

One short paragraph: phases all landed (cite the doc's phase section), N findings
across M dimensions, and the recommended destination (refine design / direct fix /
origins / no action).

## 2. Dimension summary

| # | Dimension | Result | Findings |
| --- | --- | --- | --- |
| 1 | Design omissions | clean \| gaps | 0 |
| 2 | Implementation deviations | clean \| gaps | 0 |
| 3 | Dangling decisions | clean \| gaps | 0 |
| 4 | Leftover deferrals | clean \| gaps | 0 |
| 5 | Weak tests | clean \| gaps | 0 |
| 6 | Architecture drift | clean \| gaps | 0 |
| 7 | Cross-cutting debt | clean \| gaps | 0 |
| 8 | Implementation quality | clean \| gaps | 0 |
| 9 | Runtime effect & operability | clean \| gaps | 0 |

## 3. Findings

### GAP-1 — <one-line title>
- **Dimension**: 8 Implementation quality
- **Severity**: blocker | should-fix | nice-to-have
- **Evidence**: `path/to/file.py:42` — <what the code does>
- **Design said**: `<topic>.md` §N — <the promise, or "design was silent">
- **Reality**: <what actually happens, concretely>
- **Impact**: <the failure mode or cost, in one sentence>
- **Suggestion**: <the shape of the fix — not code>
- **Destination**: refine doc §N | origins (kind) | direct fix

(repeat per finding, ordered by severity)

## 4. Destinations

- **Refinement design** (`<topic>-refine.md`): GAP-1, GAP-3 — these need a design decision or a phased landing.
- **Origins pool**: GAP-5 (tech-debt) — deferred, not this doc's chain.
- **Direct fix** (no design needed): GAP-2 — small enough to land on its own; on the chain these land mechanically in this station's `direct_fix` step right after the human review pass.
- **No action**: GAP-4 — recorded so it isn't re-reported.
```

Rules for the record:

- **Fixed headings and the dimension table stay as above** — the table is what `scenario-finalize` and the chain's recommendation step read to decide the next station.
- **`GAP-N` IDs are stable within the record** and are what the refinement design's §1 cites back.
- **Status line is machine-read**: `clean` when zero `blocker`/`should-fix` findings (nice-to-haves do not make it dirty), `gaps-found` otherwise.
- **Nothing is invented to fill a dimension** — a clean dimension says `clean` and carries no findings.

### 5. Guard marker

Add the marker at the top of the **reviewed** design doc (not the review record):

```markdown
> **Reviewed**: YYYY-MM-DD — see [<topic>-review.md](<topic>-review.md) (design + implementation review pass; do not re-review).
```

The marker makes the "at most once" rule machine-checkable by the next run of this skill. Its link must point at the review record that actually exists; if the user renames or moves it, fix the marker in the same change.

### 6. Hand off (direct fixes, then optional refinement design)

Present the findings grouped by dimension, most severe first, each with its evidence. Then:

- **Direct fix bucket items land mechanically.** On the chain, this station's `direct_fix` step (inheriting this review session) runs right after the human review pass and lands exactly what the bucket says — keep the bucket honest, it will be executed as written. In a plain session, the user lands them via `/direct-fix` or folds them into the next `/prit`.
- **Nothing at `should-fix` or above outside the Direct fix bucket** — once the direct fixes land, the doc is clean; the review record + marker are the deliverable; stop.
- **Real findings remain that need a design decision** — converge them into a requirement brief (what to fix, in priority order, each traceable to its `GAP-N`) and hand it to `feature-design`, which produces `<designs_dir>/<YYYY.M>/<topic>-refine.md`. The refine doc's §1 links back to the original design, this review record, and the upstream scenario if one exists. **The user decides whether to produce the formal refinement doc** — the review record is a legitimate stopping point.

## Iron rules

- **No code.** This skill reads code and writes markdown only — landing the Direct fix bucket belongs to the dedicated `direct-fix` step/skill (on the chain it inherits this review's session), and phased remediation lands via refine → `phase-implement`.
- **No `<architecture_dir>/architecture.md` edits.** Architecture sync is `scenario-finalize`'s exclusive job.
- **Evidence or it didn't happen.** Every finding cites code or test files.
- **Once per doc, once per family.** The guard marker is the enforcement; respect it and write it. A **closed** family stays closed: when every member already carries a marker, the correct output is "family closed, reuse `<newest>-review.md`" — never a new record and never an overwrite of the canonical one. If a station or invoker insists on a record anyway, that insistence does not override this rule; report the closure and hand the existing record back.
- **Pass B stays inside the implementation surface.** Reviewing this design's landing is the job; a repo-wide refactor wishlist is not.
- **The review record is not a design doc.** It carries no phases and no pending decisions; `scenario-test` and `scenario-finalize` must not treat it as part of the derived design chain.
- **The refinement doc is a normal design doc.** It gets phases, a mandatory checklist, Pending Review Decisions — everything `feature-design` produces — and after it lands it can itself be reviewed (one pass, its own guard).

## Pitfalls

- **Don't review half-landed docs.** The gate exists because "gaps" in an in-flight doc are mostly "not yet." Re-check the gate even if the user insists the doc is done — the checkboxes are the truth.
- **Don't manufacture findings.** Nine dimensions is a checklist to *consult*, not a quota to *fill*.
- **Don't re-report reconciled deviations.** If an implementation note (`实施注记`) in the doc already records the divergence, it's not a finding.
- **Don't turn Pass B into taste.** "I'd have written it differently" is not a finding. A Pass B item needs a named cost — a failure mode, a maintenance trap, a diagnosability gap — or it doesn't belong.
- **Don't fix things while finding them.** The temptation to "just touch up" a small gap mid-review breaks the no-code rule and contaminates the analysis. Note it, keep moving.
- **Don't lose the scenario linkage.** If the original doc has an upstream scenario, the review record and any refinement doc must link it too — the trace chain origin → scenario → design → review → refine is what `scenario-finalize` walks later.
- **Don't let the guard marker rot.** The marker's link must point at the review record that actually exists.

## When NOT to use this skill

- **The design doc still has pending phases.** Land them first via `phase-implement`.
- **The user wants a new feature designed.** That's `feature-design`.
- **The user wants the architecture doc updated.** That's `scenario-finalize`'s job, gated on the whole scenario chain being landed.
- **The doc has already been reviewed** (guard marker present). One pass per doc — the refinement doc gets its own pass after *it* lands.
- **The whole design family is already reviewed** (root + every refinement descendant carries a marker). The family is closed: reuse the newest review record and route to `test` / `finalize`; do not manufacture a new review pass.
- **The user wants the BDD specs promoted from `@wip`.** That's `scenario-test`.
