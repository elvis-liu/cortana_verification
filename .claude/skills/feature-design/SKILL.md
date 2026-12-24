---
name: feature-design
description: Use this skill whenever the user wants to plan, design, or write up a feature, refactor, or architectural change as a design doc under `<designs_dir>/<YYYY.M>/` (the kind of document `/phase-implement` later consumes). Trigger on phrases like "write a design doc", "design this feature", "plan the implementation", "draft an RFC", "概述 + 设计", "写设计文档", "帮我设计", "出个设计", or any time the user wants to think through scope, alternatives, and phased rollout before coding begins. This skill is the default path for every **new** design document in this repo — it supersedes the legacy `design` skill, whose output tree `designs/` (repo root) is frozen. It also serves as the mid-chain entry point for lightweight work (small changes, bugfixes, architecture refactors) entering the workflow without an upstream scenario doc; when the input comes from a `<scenarios_dir>/` doc, the scenario-chain conventions in this skill apply. Trigger this skill proactively even when the user says "let's figure out how X should work" and the goal is to capture it as a written doc. Do NOT trigger for tiny bug fixes, quick refactorings, or "just ship it" requests where a full design doc would outweigh the change itself.
---

# feature-design — analyze and write a cortana design doc

This skill produces a design document under `<designs_dir>/<year>.<month>/` that captures scope, alternatives, and a phased rollout plan **before any code is written**. It exists because "let's design X" should produce a doc that fits this repo's conventions, not a chat-only brain dump — the doc is what `/phase-implement` later consumes to drive implementation one PR at a time.

The unit of work is **one design doc → one markdown file**. No code changes ship from this skill.

## Project configuration

This station needs: `<designs_dir>`, `<scenarios_dir>`, `<research_dir>`.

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

### 1. Scope the problem

Before writing, get answers to:

- **What** is being designed — feature, refactor, model change, API addition, new subystem?
- **Why now** — what triggered this (user request, incident, prep for downstream work)?
- **Where it lives** — which subproject(s) does this touch: `be/`, `fe/`, `agent-runner/`?
- **What's in / out of scope** — non-goals matter as much as goals; the doc has to defend them.

Pull these from the conversation first; only ask the user when genuinely ambiguous. If the prompt already gives the what + why, don't re-ask.

**If the task description carries a `来源 origins 条目: O-NNN` line with a non-empty ID** (the chain's rendered `chain.origin_id` value), read that entry directly — `python3 -m agent_runner.mechanisms.origins show <id>` prints its Summary as background. **Only when no ID is given and the task description gives only a topic and looks like it came from the origins pool** (the lightweight chain head hands off a bare topic), fall back to looking the entry up by title — `python3 -m agent_runner.mechanisms.origins list` enumerates entries and `python3 -m agent_runner.mechanisms.origins show <id>` prints the matching entry's Summary as background; if the lookup is ambiguous or finds nothing, ask the user with `AskUserQuestion`.

**If the input arrives via a scenario doc** (`<scenarios_dir>/<topic>.md`, produced by `origin-analyze`), the what / why / in-out / acceptance criteria already exist there — pull them from the scenario instead of re-asking, and apply the scenario-chain conventions in step 5. The design's job is the *how*; don't re-litigate the *what* unless you found a genuine contradiction, in which case surface it to the user rather than silently resolving it.

### 2. Survey current state

A design doc that ignores existing code sends the implementer in the wrong direction. Before drafting:

- **Read related design docs** — discover them through the docs CLI instead of re-walking the tree: `list --category designs` enumerates the declared design docs (id + title), `find <topic>` locates one by file name / title substring, and `search <keyword>` grep-searches inside the declared scope; feed the picked id to `show`, or just read its path. Invocation: `uv run python tools/docs.py <subcommand>` when `uv` is on PATH, otherwise `python3 tools/docs.py <subcommand>` — never install dependencies; a missing-module error is a deployment bug to surface. Almost every new feature builds on or extends a prior design — e.g. `public-explore-chat-design.md` consumes `agent-sdk-integration-design.md` + `public-project-detail-design.md`. Reference prior docs by relative path in the new doc. The frozen root `designs/` archive (90+ historical docs; most prior art still lives there) is **not** a declared category, so the CLI does not cover it — browse it literally.
- **Read the code paths** the feature will touch. The "current state vs. proposed" table only works if you actually know the current state — cite real file paths and line numbers.
- **Check `CLAUDE.md` files** (root + per-subproject) for conventions the design must respect — API envelope, domain isolation, auth, test patterns, commit style.

Capture findings as you go; you'll cite them in the doc.

### 3. Pick the placement path

All new design docs in this repo live under:

```
<designs_dir>/<year>.<month>/<topic>.md
```

- **`<year>.<month>`** = today's date (when the doc is being written, not when the work ships). It groups with sibling docs from the same month.
- **slug** = kebab-case topic, **no `-design` suffix** — `error-code-sync-gate.md`, `public-explore-chat.md`, `worker-refactor.md`. Short but specific.
- If the user gave you a slug, use it. Otherwise propose one and confirm before writing.

The legacy tree at the repo root, `designs/`, is **frozen**: historical docs stay in place for reference and citation, but **no new docs are added there** — see `<designs_dir>/README.md`.

**Refinement mode — when the input is a review record.** If the input arrives as
`<designs_dir>/<YYYY.M>/<topic>-review.md` (produced by `design-review`), you are writing a
refinement design: the output doc is `<designs_dir>/<YYYY.M>/<topic>-refine.md` — same
directory, `<topic>-refine` naming, and the month of *this* doc's writing (not the reviewed
doc's month). Everything below applies unchanged, with these substitutions:

- **§1 trace section** joins the original design doc, the review record it came from, and
  the upstream scenario: `origin → scenario → design → review → refine`.
- **Scope input** is the review record's §3 findings plus its §4 destinations. The phases
  you plan must cover every finding marked "refinement design", plus any "direct fix"
  finding the user chose to fold in. Findings marked "origins" were already drained — do
  not re-plan them.
- **Non-goals** explicitly exclude re-litigating findings the review marked `no action`.
- **Incremental document shape.** The refinement doc is a delta, not a second full design.
  Keep the mandatory sections (testing design / phased plan / pending decisions) and the §1
  trace, but the body covers only what changes: (a) the findings taken over and their
  destinations, (b) the changed surface named by `file:function` / contract / data shape,
  (c) invariant deltas, (d) regression risks and the guards that cover them, (e) the
  relation to prior refine rounds. Do not restate the original's overview, goals,
  non-goals, or full design body — the original stays the single complete narrative.
  Repeating the whole design each round inflates refine docs past 1:1 against the code and
  buries the actual delta.
- **Do not re-run the review.** If a finding looks wrong, say so in the refinement doc's §1
  and adjust the plan — never silently drop it.

Do **not** place docs at the repo root, in the frozen `designs/` tree, elsewhere in `docs/`, or inside a subproject. `<designs_dir>/` is the single source of truth for in-flight proposals.

### 4. Enter a feature worktree before the first write (fallback gate)

`origin-analyze` is the preferred worktree entry — when work arrives here through a scenario doc, the session usually already lives in the right tree. When it didn't (lightweight entry: the requirement came straight here without a scenario doc), run the same judgment **before creating the design doc**:

- **Cortana station context** (an explicit station prompt) → the platform has already seated the session in its own worktree; continue, and never call `EnterWorktree` / `ExitWorktree` from a station.
- **Already in a Claude-native worktree** (a linked git worktree rooted under the main checkout's `.claude/worktrees/` with a `worktree-*` branch checked out) → reuse it; do not create a second tree.
- **Foreign linked worktree** (linked, but neither a Cortana platform tree nor rooted under `.claude/worktrees/`) → stop and fail loud: write nothing, create nothing; ask the user to clarify the tree's origin or move the session to the main checkout.
- **Plain session** → design review, read-only retrospective, or the user explicitly choosing the plain rhythm → no worktree. Otherwise, **whenever a design doc will be written**, tell the user in one line, then call `EnterWorktree(name)` (name: `o<NNN>-<topic>` if an origin ID is known, else the doc's kebab-case topic slug), and start writing only after the session has migrated in. The bar is *will the doc be written*, not *will implementation follow* — the same stranding rule as `origin-analyze` step 3: a doc written in the plain checkout is invisible to a later fresh `EnterWorktree`, which branches from `origin/<default>`.

**Incoming scenario continuity check.** If the input is a scenario doc, verify it is visible from a committed, merged state before entering a fresh worktree: it must exist as a clean tracked file in the current checkout. An uncommitted scenario (untracked / modified in `git status`) or one that only exists on an unmerged branch (a chain still in flight — `worktree-*` or `chain/*`) would be invisible to the fresh tree → fail loud: either return to the worktree that produced it, or land the scenario via `/prit` first.

When the trajectory is genuinely unclear, ask the user rather than guessing in either direction.

### 5. Draft the doc

Use the section structure below. **Three sections are mandatory** — the doc is incomplete without them. The rest are established convention in this repo; include them unless the scope genuinely doesn't need one.

#### Mandatory section 1: Testing design

The doc must describe how the change will be verified. "We'll test it" is not a design. Cover both automated tests and manual acceptance:

- **Automated**: which test files will be added or extended, what categories of cases (auth, happy path, edge cases, error matrix), rough case count. Cortana conventions:
  - `be/` — pytest, one file per API surface (e.g. `tests/test_user_agent_explore_api.py`), ~10–25 cases per file covering auth + happy + error + cross-user isolation.
  - `fe/` — vitest, spec files co-located with the unit under test (e.g. `views/__tests__/ProjectExploreView.spec.ts`); component specs for pure-display components, composable specs for WS/state logic.
  - `agent-runner/` — pytest; mark wheel-build / clean-venv-install cases with `@pytest.mark.slow`.
- **Manual acceptance**: a checklist of scenarios a human walks through once the code lands — especially for UI / WebSocket / transport features that automated tests can't fully cover.

#### Mandatory section 2: Phased implementation plan

The doc must break the work into numbered phases (`P0`, `P1`, `P2`, ...) where **each phase is one PR** and phases land sequentially (P3 needs P2 merged first). Track completion with **markdown todo items**, not a plain table — `/phase-implement` scans for the first `- [ ]` row to find what to do next:

```markdown
## N. Implementation phases

Phases land sequentially; each phase is one PR. Flip the checkbox when the phase ships.

- [ ] **P0** — one-line scope summary. Validation: `cmd` all green; manual smoke of X.
- [ ] **P1** (deps: P0) — one-line scope summary. Validation: ...
- [ ] **P2** (deps: P0, P1) — one-line scope summary. Validation: ...
```

When a phase lands, flip `- [ ]` → `- [x]` and append a completion marker with the date and (optionally) the PR link:

```markdown
- [x] **P0** ✅ (2026-06-24 landed in #42) — one-line scope summary. Validation: ...
```

Rules:

- One phase = one independently-mergeable PR. If P2 can't merge without P3, they're one phase — combine them.
- A phase whose **validation material is elapsed real time or collected data** (pilot window, observation period, A/B comparison) does not close inside the phase table: split at the window boundary — the pilot *apparatus* (guidance text, tool wiring, observation caliber) is its own short chain that closes the moment it lands; the window itself is observed in the real world with no chain spanning it, and the verdict lands as a dated `## 增补` entry on the research doc; post-window implementation becomes a separate, explicitly-prerequisite origins entry (full rule: `<research_dir>/README.md` field-validation section, 2026-12-05 O-1418 verdict).
- The lowest unchecked phase is the next work. Don't reorder once checked.
- Older cortana docs (e.g. `agent-sdk-integration-design.md` §17) use a markdown table with `✅` row markers instead of checkboxes. **New docs use the todo-item format above** — that's what `/phase-implement` now scans for. Don't copy the table style from older docs into new ones.

#### Per-phase mandatory checklist

Every phase row carries an optional **mandatory checklist** as a sub-bullet. This is the contract between the design and `/phase-implement` / `/prit`: each item must be ticked before the phase can land. A phase with no checklist items is fine — most early phases have none. But the moment a decision or a deferred item touches a phase, that phase's checklist must record it.

```markdown
- [ ] **P5** (deps: P4) — Workshop session REST API + Workshop UI. Validation: ...
  - Mandatory checklist:
    - [ ] Resolve §10.2 (`get_session_principal` dep shape) — needed before ws.py auth can be extended.
    - [ ] Carry forward P4's deferred `ws.py::_authenticate_ws` admin-domain branch (see P4 实施注记).
    - [ ] Manual verify: super admin opens Workshop → ws handshake succeeds with admin token via query.
```

When the phase lands, every `- [ ]` under `Mandatory checklist:` flips to `- [x]`, in addition to the parent phase row. **If any sub-item can't be ticked, the phase is not done** — `/phase-implement` will stop and `/prit` will refuse to merge.

**Two sources feed the checklist, and both must be mirrored here, not just implied elsewhere:**

1. **Pending Review Decisions that block this phase.** If §N (Pending Review Decisions) has an item whose resolution is required before this phase can ship, mirror it into the checklist with a `§<ref>` cross-reference. The §N entry stays as the "decision history"; the checklist entry is the "must-close-before-land" enforcement. A decision that's still open at land time is a blocker — design review should have caught this, but the checklist is the safety net.
2. **Deferred items from prior phase 实施注记.** When phase N's `> **P<N> 实施注记**：...` block says "X 留 P(N+1)" or "deferred to P(N+1)", that deferral must be copied into P(N+1)'s checklist at land time (by `/phase-implement` in step 5). The 实施注记 records *why* it was deferred; the checklist records *that it must be picked up*. The deviation pattern this guards against: a deferral lives only in prose, gets missed by the next phase, and silently rots — see `designs/2026.6/admin-assistant-management-implementation-deviations.md` §8 for the incident this convention exists to prevent.

**What does NOT belong in the checklist:** validation steps (those live in the phase row's `Validation:` clause), routine implementation details, or items with no clear "done" criterion. The checklist is for *commitments* — decisions, deferrals, manual-verify promises — that a reviewer or `/prit` can objectively check.

#### Mandatory section 3: Pending Review Decisions

The doc must have a "Pending Review Decisions" section (待审核决策点 in Chinese docs). This is where every "I picked A over B but want a second opinion" question raised throughout the body gets collected. **The section is mandatory; the list inside can be empty** (no pending items) — but the section header must exist.

For each pending decision, use this exact shape:

```markdown
1. **§<section-ref> <topic>** — the question, in one line.
   - Lean: what the draft currently assumes and why.
```

When the user resolves a decision, **they** add a second sub-bullet:

```markdown
1. **§<section-ref> <topic>** — the question, in one line.
   - Lean: what the draft currently assumes and why.
   - Decision: what was actually decided, when, where it landed.
```

In Chinese docs the equivalents are `倾向` and `决策`.

The division of labor is load-bearing:

- **The Lean line is yours to write.** You wrote the body, you know what you picked — say so, with reasoning. A Lean that hedges ("could go either way") is useless; pick a side.
- **The Decision line is the user's to add.** Never write Decision lines yourself at draft time. The whole point of the section is to be a review gate — pre-filling decisions defeats it.

**Option comparison text.** When a decision item has concrete options, write each option's brief pros and cons as plain text in the decision's description (the `question` text in the station payload and the item text in the doc) — e.g. `Option A — pros: …; cons: …`. This is a UX aid for the person deciding, not a required schema field: include it only when it genuinely helps the choice, never pad it. Keep `options` as short labels — they are the answer values and the `preferred_option` match target.

Order decisions by where they appear in the body (§4.3 before §5.2). Group decisions about the same topic; don't split one question into multiple items.

If the body genuinely has zero open questions (rare — usually means the design hasn't been stress-tested), state that explicitly:

```markdown
## N. Pending Review Decisions

> No open decisions as drafted. Items will be added here as the doc is reviewed.
```

**Station decision delivery (`pending_decisions`).** When this skill runs as a station workflow step (a `submit_result` tool is available), the doc's open Pending Review Decisions items are also delivered through the structured result: submit a `pending_decisions` array in the `submit_result` payload alongside `doc_path`, one entry per open decision item — `{question, options, preferred_option?}` (`question` 1..2000 chars, may carry the plain-text option pros/cons; `options` up to 10 label strings, each 1..500 chars, may be empty when the item is free-form; `preferred_option` optional, must be one of `options` — it carries your lean, never a preselection). The platform pauses the workflow at the decision point and renders these on the execution page for direct resolution; the doc section stays the human-readable record — the payload mirrors it, it does not replace it. In plain sessions (no `submit_result`), skip this — the doc section alone is the deliverable.

#### Scenario-chain input conventions (when the input is a scenario doc)

When the requirement arrives via a `<scenarios_dir>/<topic>.md` doc, three extra conventions apply on top of the structure above:

1. **§1 cites the scenario.** The doc's Overview / requirement-background section must link the scenario doc by relative path — the trace origin item → scenario → design is what `scenario-finalize` later walks to verify the whole chain landed.
2. **AC numbering corresponds.** The scenario's §6 AC IDs (`AC-1`, `AC-2`, …) must stay visible and stable in this doc — the testing design maps each AC to where it gets verified. `scenario-test` later relies on the AC ↔ design-phase mapping to strip `@wip` from BDD specs phase by phase; renumbering or silently absorbing ACs breaks that mapping.
3. **Cross-cutting constraints are fulfilled one by one.** Every constraint the scenario's §5 marked applicable (API envelope, i18n, subproject isolation, simplicity-first, security boundary — see [`docs/development-workflow.md`](../../../docs/development-workflow.md) §5) must be visibly honored in the body — e.g. an applicable i18n constraint means the testing design includes bilingual locale assertions; an applicable API-envelope constraint means new user-facing BE error codes carry the fe `errors.json` sync note. If a scenario constraint genuinely can't be honored by this design, that's a Pending Review Decision — never a silent drop.

When there is **no** upstream scenario (lightweight entry — small change, bugfix, architecture refactor entering the chain at this station), these conventions don't apply; the doc stands alone.

#### Conventional structure (the rest)

Most cortana design docs follow this shape (numbers vary; the order matters):

1. **Overview** — what the feature is, 2–4 paragraphs. Include "why now" and a one-line product framing.
2. **Goals / Non-goals** — explicit lists. Non-goals are not "things we didn't get to" — they're "things we deliberately excluded and want to defend."
3. **Key design decisions** — a table of `# | Decision | One-line reason`. Executive summary; the body explains each row.
4. **Current state vs. proposed** — a table per dimension (model, API, frontend, etc.) showing what exists today vs. what this doc adds. Cite real file paths.
5. **Body sections** — domain-specific: data model, API contracts, frontend architecture, transport, security, etc. Include code skeletons where they aid the discussion; don't write the whole implementation.
6. **Testing design** — *(mandatory, see above)*.
7. **Phased implementation plan** — *(mandatory, see above)*.
8. **Pending Review Decisions** — *(mandatory, see above)*.
9. **Non-goals (restated)** — repeat the non-goals from §2 with one-line "why not now" explanations. Feels redundant but it's the section reviewers skim first to push back on scope.
10. **Future work** — explicitly out of scope but worth remembering. Adjacent features go here so they don't creep into the current phase.

Skip a conventional section only when it genuinely doesn't apply. The three mandatory sections are never skippable.

### 6. Cite real paths, link related docs

A design doc that says "we'll add a service function" without naming the file is half a design. When you reference code, cite the actual path (relative from repo root, with line numbers or symbol names when discussing specific code):

> `be/app/agent/services/session.py::create_session` signature extended (the only change to existing P3 code).

When you reference other design docs, link by relative path:

> Based on [`agent-sdk-integration-design.md`](./agent-sdk-integration-design.md) (P0–P7 all landed).

### 7. Surface pending decisions as you draft

Don't try to resolve every design question while drafting — that's what Pending Review Decisions is for. When you hit a fork:

1. Pick the option you'd default to (the Lean).
2. Keep writing the body assuming that choice.
3. Add a Pending Review Decisions entry with the section reference, the question, and your lean + reasoning.

This keeps the draft moving without burying the question. The user reviews the section, decides, and adds the Decision line (or tells you the decision and you add it together).

**When a decision blocks a specific phase, mirror it into that phase's mandatory checklist.** The §N Pending Review Decisions entry records the question + lean + (later) decision. The phase's checklist records the *enforcement* — "this must be resolved before the phase lands." Both entries cross-reference each other (the checklist item cites `§<ref>`, the decision can mention which phase it gates). Without the mirror, the decision lives in a section reviewers skim, and a phase can land with the decision still open.

### 8. Review with the user

Hand the draft back and walk through:

- **Placement path** — confirm the slug and the month.
- **Phase breakdown** — confirm scope splits make sense and each phase is independently shippable.
- **Every Pending Review Decision item** — get a decision, then add the Decision bullet together (or have the user add it themselves).

Once the user signs off, the doc is done. Implementation is `/phase-implement`'s job, not this skill's — prompt the user to invoke it against the new doc to land P0.

## Pitfalls

- **Don't enter a worktree for read-only work.** Design reviews, retrospectives, and explicitly plain-rhythm requests skip the worktree gate (step 4); enter whenever a design doc will be written, and never from inside a Cortana station or a foreign worktree.
- **Don't write the implementation.** A design doc with full code is a PR description, not a design. Show skeletons that clarify the shape; don't fill in every line.
- **Don't skip the Current State table.** Reviewers need to see "what's there today" to evaluate "what's changing." A doc that jumps straight to the new design reads as if the author didn't look at the code.
- **Don't invent phases that don't ship independently.** If P2 can't merge without P3, they're one phase — combine them.
- **Don't use a plain table for the phased plan.** The `- [ ]` / `- [x]` checkbox format is required; `/phase-implement` scans for it. Tables with `✅` row markers are the legacy style — don't copy them into new docs.
- **Don't fill in Decision lines preemptively.** The Lean is yours; the Decision is the user's. Filling both at draft time defeats the review gate.
- **Don't leave a phase's mandatory checklist implicit.** If a Pending Review Decision gates a phase, mirror it into that phase's checklist (with `§<ref>`). If you can't decide yet which phase a decision gates, that's a sign the phase decomposition isn't settled — say so in Pending Review Decisions and resolve it before the user signs off.
- **Don't use 实施注记 as the only record of a deferral.** Design docs aren't the place for 实施注记 (those are `/phase-implement`'s job), but you *can* pre-populate each phase's checklist with items you already know will be deferred (e.g., "fs chmod hardening deferred until SDK permissions DSL is validated in P5"). Setting that up at design time means the deferral has a tracking slot from day one.
- **Don't place docs anywhere except `<designs_dir>/<year>.<month>/`.** Not at repo root, not in the frozen root `designs/` archive, not elsewhere in `docs/`, not in subprojects.
- **Don't break AC correspondence when the input is a scenario doc.** Renumbering or silently absorbing the scenario's AC-N IDs breaks `scenario-test`'s AC ↔ phase mapping downstream.
- **Don't drop a scenario §5 constraint silently.** An applicable cross-cutting constraint that this design can't honor goes into Pending Review Decisions with the conflict spelled out — never a quiet omission.
- **Don't start coding during this skill.** Drafting the doc, talking to the user, resolving decisions — that's the whole job. Implementation belongs to `/phase-implement`.
- **Don't fake file paths.** If you haven't read the file, don't cite a line number. Either read it or describe the path without the line anchor.

## When NOT to use this skill

- **The user wants to start coding right now.** Skip the doc; just implement.
- **The change is small enough that a design doc would outweigh the code.** A 5-line bugfix doesn't need a doc — just a commit message.
- **The user wants requirement analysis, not tech design.** That's `origin-analyze` — this skill's job starts once the *what* is settled.
- **The user wants to update an existing design doc.** This skill drafts new docs. For edits to an existing doc (recording what landed, fixing a stale section), edit the file directly — or use `/phase-implement` if the edit is part of landing a phase.
- **The user wants a quick brain dump in chat.** This skill produces a file under `<designs_dir>/`. If they want chat-only planning, that's a different conversation.
