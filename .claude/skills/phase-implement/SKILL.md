---
name: phase-implement
description: Use this skill when the user wants to pick up the next unimplemented phase from a design doc and land it end-to-end — implement the phase, update the doc to match what was actually built, run the project's incremental check gate (host-declared incremental gate, `gate.incremental`; the full gate is deferred to /prit / the chain tail), then stop and hand off for landing — `/prit` in a plain session (landing the PR is an explicit user decision, not an automatic step), or `chain-commit` when the session lives in a chain-rhythm worktree — a Cortana platform worktree on a `chain/*` branch (dogfood station) or a Claude-native worktree under `.claude/worktrees/` on a `worktree-*` branch (local feature chain). Trigger on phrases like "execute the next phase", "land P2", "implement the next phase", "continue implementing the design", "继续落地", "落地下一个 phase", "实现下一个 phase", or whenever the user references a design doc (usually under `<designs_dir>/YYYY.M/`, or a legacy doc with pending phases in the frozen root `designs/` archive) and wants the next chunk of work done. Also trigger when the user explicitly types `/phase-implement <path>`. This skill is the default path whenever a design doc has unimplemented phases and the user wants to keep landing them one reviewable unit at a time — do not fall back to ad-hoc implementation unless the user opts out.
---

# phase-implement — implement the next design phase, then hand off for landing

This skill turns a design doc into landed phases, one at a time. It exists because "the design says P2 is next, go do it" should be one command, not a multi-step explanation. The unit of work is **one phase → one reviewable unit**: in a plain session that is one phase → one PR; on the chain rhythm (a chain-rhythm worktree — a Cortana platform worktree on a `chain/*` branch for dogfood stations, or a Claude-native `.claude/worktrees/` worktree on a `worktree-*` branch for local feature chains) it is one phase → one commit, with a single wrapping PR at the feature tail. Either way this skill stops after the checks pass and the design doc is reconciled. The landing step is a separate, explicit user action — `/prit` in a plain session (auto-invoking prit would merge into `main` before any human review) or `chain-commit` on a chain (a unit commit merges nothing; the tail PR is still the user's explicit call) — because the workflow's rule is that landings (like station hops) are human-driven.

This skill never calls `EnterWorktree` — it does not first-create a worktree. By the time it runs, the scenario / design doc already exists; the entry gates that decide whether a feature gets its own worktree live in `origin-analyze` (preferred) and `feature-design` (fallback). phase-implement only classifies the context it is already in (see step 6).

## Project configuration

This station needs: `<designs_dir>`, `<scenarios_dir>`, `<adr_dir>`, `<architecture_dir>`, `<pool_dir>`.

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

Takes one argument: the path to the design document (usually a markdown file under `<designs_dir>/YYYY.M/`; legacy docs with pending phases under the frozen root `designs/` tree are equally valid targets). Resolve relative paths from the repo root.

If no path is provided, stop and ask the user which design doc to target. Do not guess.

## Workflow

### 1. Read the design doc and locate the phases section

Read the **entire** document — the phase row is a summary; the body has the real spec (data models, API contracts, code skeletons, decisions). Skipping the body leads to wrong implementations.

Find the implementation-phase section. In cortana design docs it is typically a markdown table with one row per phase (`P0`, `P1`, `P2`, ...), columns roughly *phase label / scope / validation criteria*. The heading varies — "落地阶段划分", "Implementation phases", "Phased rollout", "Roadmap", etc. Search by structure (heading + table with `P<N>` rows), not by fixed title.

Each phase row typically looks like:

```
| **P2** be/ 数据模型 + 管理 API | `be/app/agent/models/*` Beanie Document ... | `pytest be/tests/agent/` 全套；swagger 手测 admin CRUD |
```

Completed rows get a `✅` prefix and a `（**YYYY-MM-DD 完成**）` suffix on the label cell. Some docs use `[x]` / `[ ]` checkboxes in a separate acceptance-checklist section instead; handle both.

If the doc has no phase decomposition at all, stop and tell the user — this skill only fits docs that break work into named, sequenced phases.

#### Scenario-chain input convention

**If the design doc has an upstream scenario doc** (its §1 / Overview cites a `<scenarios_dir>/<topic>.md` doc, produced by `origin-analyze`):

- **Recognize the AC-number correspondence.** The scenario's §6 acceptance criteria (`AC-1`, `AC-2`, …) map to this doc's testing design and phases — `scenario-test` later relies on that mapping to strip `@wip` from BDD specs phase by phase. When landing a phase, check whether any AC IDs are attributed to it; if the landed phase closes an AC, say so in the report — that's the signal for when the corresponding spec can be promoted.
- **Don't renumber or absorb AC IDs in the doc.** Preserve them verbatim when reconciling the doc; the mapping downstream is positional and fragile.
- **BDD specs may exist for this scenario** under `be/bdd/features/` / `be/bdd/steps/` (written by `scenario-specify` ahead of implementation). They are `@wip`-skipped until the implementation lands — you don't touch them from this skill; promotion is `scenario-test`'s job. But they're useful reading: a spec's Then-clauses tell you exactly what observable behavior the AC demands.

When there is no upstream scenario (lightweight entry), these conventions don't apply.

### 2. Identify the next pending phase

Walk the rows in order. A phase is **done** if its label cell contains a completion marker (`✅`, "完成", "landed", "done", `[x]`). Otherwise it is **pending**.

Pick the **lowest-numbered pending phase**. Phases are designed to land in order — P3 assumes P2 is already merged — so jumping ahead breaks the sequence. If the user explicitly named a phase ("land P3"), honor it, but warn if earlier phases are still pending.

If every phase is marked done: report "all phases in `<doc>` are complete" and stop. Do not invent new work.

### 2.5. Aggregate this phase's mandatory checklist

Before writing any code, assemble the **mandatory checklist** for this phase. This is the contract the rest of the workflow enforces — step 3 works through it, step 5 propagates deferrals to the next phase, step 6 hands it to the landing path, and `/prit` (which aggregates every phase a PR lands, including chain-mode wrapping PRs) refuses to merge if any item is still open.

The checklist has two sources, both coming from the design doc itself:

1. **The phase row's own `Mandatory checklist:` sub-bullets.** The design's §N 实施阶段划分 section may have a nested checklist under this phase's row. Copy every item verbatim — these are pre-committed at design time (decisions, manual-verify promises, known deferrals).
2. **Deferred items from prior phase 实施注记 that point at this phase.** Scan every completed phase's `> **P<N> 实施注记**：...` blockquote in the doc. Any line that says "X 留 P(M)" / "deferred to P(M)" / "P(M) will handle" where M = current phase is a deferred item. **It must already be mirrored into this phase's checklist** (per the design skill's convention) — but verify, because the whole point of this aggregation is that the mirror step sometimes gets skipped. If you find a deferral in a prior 实施注记 that did *not* make it into this phase's checklist, treat that as a design-doc bug: add the missing item to the checklist in step 5, and flag it in the PR body.

Save the aggregated checklist somewhere handy — you'll reference it during implementation (step 3), tick items off as you go, propagate any new deferrals to the next phase in step 5, and paste it into the PR body in step 6.

If the aggregated checklist is empty, that's fine — most early phases have no items. Skip the per-item tracking; the PR body in step 6 will note "no mandatory checklist items for this phase."

### 3. Implement the phase

Re-read the phase's scope and validation cells, then scan the doc body for everything that scope references (data model definitions, API contracts, code skeletons, prior-phase decisions). Implement to the body spec, not just the row summary.

While implementing:

- Follow the repo's existing conventions (root `CLAUDE.md` has the layout). The repo has three independent toolchains (`be/`, `fe/`, `agent-runner/`) — `cd` into the right one before any subproject command. When the design's code skeleton conflicts with the repo's pattern (e.g., design writes `field: list[str] = []` but neighboring models use `Field(default_factory=list)`), **follow the repo pattern** — that is what "prefer reality" means in practice.
- Add or extend tests to cover the new code. **The validation cell's test path may not match the actual repo layout** (e.g., it might say `pytest be/tests/agent/` when the repo actually uses `be/tests/` flat). Check the existing test directory structure before placing new tests; do not blindly create the path from the design.
- When you hit a design-vs-reality divergence, **note it somewhere handy as you go** (a scratchpad, a comment, anything). Step 5 will fold each divergence back into the doc as an implementation note. Don't try to reconstruct the list from memory at the end — you will forget some.
- If the scope is ambiguous or underspecified, make a reasonable judgment call, proceed, and flag the decision in the doc update. Do not stop to ask unless the ambiguity is genuinely blocking. Design docs that say "略" / "same as v1" / "omitted" for a section the phase needs are *common* — fill the gap yourself based on the doc's existing patterns + the contract / data shapes the phase already references.
- **Exercise the regression surface, not just the new branch.** When the change touches state-machine / ledger / lifecycle semantics (slots, leases, queues, releases, retries, reconciliation, ownership), list every existing call site of each function you modified and add failure-injection assertions for at least the release / failure / retry / restart paths. New-branch tests that go green are not a verification signal for this class of change: the typical regression is a fix on one path breaking an invariant on a neighboring path (a release that never fires, a retry that burns its budget, a slot that leaks). This is also a mandatory-checklist item when the phase has one — record the injected paths in step 5.
- **Work through the mandatory checklist from step 2.5 in parallel with the implementation.** Each item is a commitment — a decision that had to be resolved, a manual-verify promise, a deferral being picked up. As you complete each one, note it. If an item turns out to be unnecessary (e.g., a decision was resolved differently and the checklist item no longer applies), explain why in step 5 — don't silently drop it. If an item is genuinely blocked (a decision the user needs to make, a dependency that isn't ready), **stop and surface** — do not land a phase with an open checklist item. The deviation pattern this prevents: a checklist item silently gets ignored, the phase ships "green," and the gap is discovered months later in a separate incident report.

### 4. Run the project's incremental check gate

**Verification rhythm — targeted legs during the work, one incremental-gate round at the station end.** While implementing (and while iterating on a red gate below), validate with targeted legs against the files you touched — e.g. `cd be && uv run pytest tests/test_<module>.py -x` — which finish in seconds to minutes. The full incremental-gate round is a **station-end** step, not a per-edit loop: every round costs minutes of shared test-mongod time under the cross-worktree gate lock, and re-running it after each small fix buys no extra signal. Once the station-end round starts, also **stop editing** — the round snapshots the tree at its start, so mid-round edits re-enter the next round's change set and get re-verified for nothing.

From the repo root, run the command declared in `gate.incremental` (see Gate commands).

The declared command decides its own changed-path routing, per-subproject grouping, and fallback scope — do not narrow or replace it with a hand-picked subset; pure-doc paths (like the design-doc edits in step 5) normally route nothing.

The **full** gate is deliberately deferred to the landing step — per-phase incremental green is fast feedback, not the final gate: `/prit` (plain session) or the chain tail runs the host-declared full gate (`gate.full`; see Gate commands) (the remote PR run when CI is active, the prit-time local full run when CI is disabled).

- **All green** → continue to step 5.
- **Failures** → read the failure output, apply a targeted fix, verify the fix with the targeted leg for the failing files, and re-run the incremental-gate round once the failure cluster converges — not after every individual fix. Keep iterating on **mechanical** issues (import errors, type mismatches, lint nits, missing test fixtures, mypy narrowing quirks, mutable-default warnings). There's no hard iteration cap — use judgment. The signal to stop is qualitative: once failures look like a **genuine design problem** (the phase spec itself is broken, a dependency doesn't exist, the approach is fundamentally wrong), **stop and report** — do not update the doc, do not invoke `/prit`. Surfacing the problem is more valuable than papering over it; a half-landed phase in `main` is worse than no phase.

  As a rough budget: if you've done ~5+ fix-and-rerun cycles on the *same* failure cluster and it's not converging, that's a strong signal you're papering over a design issue rather than fixing mechanical bugs. Step back and re-read the phase scope.

### 5. Update the design doc to match what was actually built

This step is what keeps the doc trustworthy over time. Expect it to take roughly as long as the implementation itself — the cognitive work is "compare what the design said to what's now in the code, decide what's worth flagging, write it up clearly." Do **all** of the following via `Edit` against the design doc:

1. **Mark the phase row complete.** Add `✅` and today's date to the label cell, matching the format of already-completed rows in the same table. Example: `| **P2** be/ 数据模型 + 管理 API | …` → `| **P2** ✅ be/ 数据模型 + 管理 API（**2026-06-25 完成**） | …`.

2. **Bump the top-of-doc status line.** Most design docs have a `> 状态：...` / `> Status: ...` line tracking cumulative progress. Update it to include the just-landed phase, matching the existing phrasing exactly. Example: `> 状态：**P0 + P1 已落地（2026-06-24）；P2+ 待实施**` → `> 状态：**P0–P2 已落地（2026-06-25）；P3+ 待实施**`.

3. **Reconcile code skeletons in the body.** Walk every section the phase touched and update the snippets / field definitions / API tables in place to match the committed code. This is mechanical fix-up — field names, type annotations, method signatures, file paths, version pins. The goal is: a reader who skims the design and a reader who skims the code see the same shapes.

4. **Fill gaps the design left.** Design docs that said "略" / "same as v1" / "omitted" for a section the phase needed should now have that section written out, based on what you actually built. The new content lives in the body at the appropriate spot.

5. **Add a `> **P<N> 实施注记**：...` blockquote per non-trivial deviation.** This is the hardest sub-step to calibrate. Worth a 实施注记:
   - A design decision you reversed (different field default, different validation location, different URL convention, different cascade behavior).
   - An embedded type / sub-model / helper the design referenced but didn't define, and you had to design.
   - A constraint the design implied but didn't spell out, that you made explicit (e.g., "transport × required fields validated at the schema layer, not the model layer").
   
   Not worth a 实施注记 (just fix in step 3):
   - Mutable-default fixes (`[]` → `Field(default_factory=list)`).
   - Missing timestamp defaults that follow the repo's existing pattern.
   - Whitespace, formatting, minor docstring polish.
   
   One bullet per concrete deviation. Match the tone of existing 实施注记 in the doc — terse, technical, focused on the *why*. Place each note near the section it affects, not in one giant pile at the top.

6. **Update the acceptance checklist if present.** If the doc has a `## 验收清单` / "Acceptance checklist" section with `[ ]` / `[x]` boxes, tick the ones this phase satisfied. Add a dated line matching the format of prior `[x]` entries.

7. **Tick this phase's mandatory checklist + propagate deferrals to the next phase.** Two coupled edits:
   - **Tick.** Under this phase's row in the §N 实施阶段划分 section, flip every `- [ ]` under `Mandatory checklist:` to `- [x]`. If you couldn't tick an item, the phase is not done — go back to step 3 or surface the blocker; do not proceed to step 6.
   - **Propagate.** For every new `> **P<N> 实施注记**：...` you added in step 5.5 that defers something to P(N+1) ("X 留 P(M)" / "deferred to P(M)"), append a corresponding `- [ ]` item under P(M)'s `Mandatory checklist:` block. The 实施注记 records *why*; the checklist records *that it must be picked up*. If P(M) has no checklist yet, create one. This is the load-bearing edit — without it, the deferral is prose only and the next `/phase-implement` run won't see it. This rule exists because we got burned by its absence (see `admin-assistant-management-implementation-deviations.md` §8: ws auth deferral lived only in 实施注记 across P4→P5→P6, was never tracked forward, and the workshop feature shipped broken).

8. **Prepend a changelog entry if the doc keeps one.** Many cortana design docs start with a `> 日期：...（vN, ...）` line listing per-version summaries. Prepend a new `v(N+1)` entry: one sentence stating the phase landed, then a numbered list summarizing each 实施注记 (the same deviations step 5.5 documented inline). **Read the existing entries' format carefully** — v3 / v4 / v5 entries have a specific tone and structure; copy it.

**Language rule.** The skill's own files (this SKILL.md, bundled scripts) and the PRs it generates are in English. But the doc content updates should **match the doc's existing language** — most cortana design docs are Chinese prose + English code, so keep that split. Do not translate Chinese prose to English when reconciling.

### 5.5. Record an ADR when the phase made an architecture-level decision

Check the landed phase against the ADR trigger list (`<adr_dir>/README.md` § 何时写 ADR — non-exhaustive, judgment applies):

- ALLOWLIST budget / floor raises;
- adding / removing a business domain, adding a cross-subproject wire contract, or bumping an existing contract version;
- adding / removing a machine guard mechanism (rule, checker, CI gate);
- isolation-boundary exceptions (new exemption categories beyond `ALLOWLIST`).

When a trigger applies, record the decision as `<adr_dir>/NNNN-<kebab-slug>.md` in the same PR: allocate the next number (`ls <adr_dir>/[0-9]*.md | sort | tail -1`, next = max + 1), write TOML frontmatter (`id` matching the file number, `title`, `status = "accepted"`, `date`, `supersedes = []`, `related` linking this design doc) plus the fixed three body sections (Context / Decision / Consequences). Capture the *why* — one decision per file, not a mini design doc; `tools/check_adr_schema.py` in the check gate enforces the shape. Architecture-level entries in `<architecture_dir>/changelog.md` get the ADR link at `scenario-finalize` time, not here.

Pure feature work, bugfixes, and non-architectural refactors do **not** get an ADR (anti-inflation rule) — when unsure, apply judgment: ADRs should stay rare enough to be worth indexing yet frequent enough to be worth searching.

### 6. Hand off for landing (/prit or chain-commit)

Once checks pass and the doc is reconciled, **stop** — do not invoke `/prit`, `chain-commit`, or any commit yourself. Which handoff applies depends on where the session lives:

- **Plain session** (main checkout or an ordinary branch) → stop at the handoff to `/prit`. Landing the PR is the user's explicit decision — one extra deliberate step, consistent with the workflow's "station hops are human-driven" philosophy.
- **Cortana chain worktree** (a dogfood chain station — the prompt explicitly places the session in a station; a linked worktree with a `chain/*` branch checked out is supporting evidence only — ownership comes from the station identity, never from the worktree shape alone) → stop at the handoff to `chain-commit`.
- **Claude-native chain worktree** (a local feature-chain session — a linked worktree rooted under the main checkout's `.claude/worktrees/` with a `worktree-*` branch checked out) → stop at the handoff to `chain-commit`. For both chain owners: phase completion means implementation + verification done; it does **not** mean merged to main — that only happens via the single wrapping PR at the feature tail (Cortana chains land it at the finalize station; Claude-native chains at the tail `/prit`).
- **Foreign worktree** (linked, but neither a Cortana platform tree nor a Claude-native `.claude/worktrees/` tree) → fail loud: no `chain-commit` handoff, no commit; ask the user to clarify the tree's origin before anything lands from it.
- **Wrong checkout for a chain still in flight** — the design doc clearly belongs to an unfinished feature chain, but this session is not in that chain's worktree (e.g. it sits in the main checkout while the chain lives in a worktree) → fail loud: tell the user to return to the owning worktree; never create a second tree for the same chain from here.
- Inside the product workflow's phase station (`station-phase-implement`), the station's land step invokes `cortana/chain-commit` to commit the phase to the chain branch — no PR is created mid-chain; the chain tail (the finalize station) lands the one wrapping PR.

When the user (or the chain tail) does run `/prit`, the PR should follow:

**PR title** should name the phase (or, at a chain tail, the feature): `feat(<scope>): land <phase-id> — <one-line summary>`. Examples:
- `feat(agent): land P2 — be/ data models + admin CRUD APIs`
- `feat(auth): land P3 — WebSocket session transport`

The PR body's Summary should mention both the implementation and any notable design reconciliations (so a reviewer knows to expect doc changes alongside code).

**The PR body must include a `## Mandatory checklist` section** (after Summary, before Test plan), copied from the aggregated checklist in step 2.5, with every item ticked:

```markdown
## Mandatory checklist

- [x] Resolve §10.2 (`get_session_principal` dep shape) — done in `be/app/agent/deps.py::get_session_principal`.
- [x] Carry forward P4's deferred `ws.py::_authenticate_ws` admin-domain branch — `be/app/agent/api/ws.py` now accepts admin tokens via `?token=` query param.
- [x] Manual verify: super admin opens Workshop → ws handshake succeeds — verified locally 2026-06-30.
```

Each ticked item should briefly say *how* it was resolved (file path, manual verify timestamp, etc.). **If any item can't be ticked, tell the user the phase is not ready to land** — either go back to step 3, or surface the blocker. `/prit` (step 1) detects phase landings from the diff and will refuse to merge without this section.

If the aggregated checklist is empty, write that explicitly:

```markdown
## Mandatory checklist

No mandatory checklist items for this phase.
```

On the chain rhythm this section lives in the **tail PR**, not per phase: `/prit` aggregates the mandatory checklists of every phase the wrapping PR lands (see prit step 1 / step 3), so an honest per-phase checklist here is what makes the tail aggregation complete.

### 7. Report

At the handoff (step 6), report in **2–4 sentences**:

- Which phase is implemented and gate-green (e.g., "P2 implemented, checks green").
- Any notable deviations from the design — one short line each, pointing at the 实施注记 in the doc.
- That the working tree is ready and uncommitted — in a plain session the user should run `/prit` to land it (or review the 实施注记 first); in a chain-rhythm worktree (Cortana `chain/*` or Claude-native `worktree-*`) the user should run `chain-commit` to commit the phase to the chain branch.
- What the next pending phase is (so the user knows what `/phase-implement <doc>` will pick up next time).

Do not restate what the diff contains — the user can read it. Focus on what's surprising or load-bearing for future phases.

#### End-of-doc station prompt

**If the phase you just landed was the doc's final phase** (no pending phases remain), append the next-station options to the report — the workflow's stations are human-driven, so present the choice and let the user pick:

- **`design-review`** — post-landing review of this doc (mandatory station, once per doc: the review pass itself, then its Direct fix bucket lands in the station's direct-fix step; `scenario-test` / `scenario-finalize` come after it).
- **`scenario-test` + `scenario-finalize`** — close out the whole scenario: promote any `@wip` BDD specs written for its ACs, then sync `<architecture_dir>/architecture.md` and drain leftovers back to `<pool_dir>/`. (Without an upstream scenario doc, `scenario-finalize` alone applies; without BDD specs, skip `scenario-test`.) On the chain rhythm this close-out is the last in-chain station and the tail `/prit` follows it — on dogfood chains the finalize station itself lands the wrapping PR, on Claude-native chains the user runs `/prit` once finalize has chain-committed. Never suggest prit-now-finalize-later on a chain; that inverted order belongs to the plain-session path, where finalize runs on main after the last phase PR has merged.

If earlier phases remain, the report's "next pending phase" line already covers it — no station prompt needed.

## When NOT to use this skill

- **No pending phases left.** If every phase is ✅, this skill has nothing to do. Report and stop.
- **The user wants this skill to land the work too.** It won't — step 6 stops at the handoff (`/prit` in a plain session, `chain-commit` on a chain), and both are separate, explicit invocations. If the user asks for both in one go, do steps 1–5 and tell them to run the landing step (or let them explicitly opt into invoking it in this session).
- **The phase is genuinely research / exploration**, not an implementation task. This skill implements settled designs; it does not investigate open questions.
- **The design doc itself is in flight** (being actively rewritten, not yet settled). Wait for the design to stabilize before phase-implementing against it.
- **The work spans multiple phases.** If the user says "do P2 and P3", explain that the unit of work is one phase per reviewable unit (one PR in a plain session, one commit on a chain) and suggest invoking the skill twice.

## Common pitfalls

- **Don't implement more than one phase per run.** The unit is one phase → one reviewable unit (one PR in a plain session, one commit on a chain). Even if the next phase looks small and tempting to bundle, resist. Smaller units review and revert better, and bundling breaks the clean phase → unit → doc-update mapping.
- **Don't skip the doc reconciliation.** A shipped phase with a stale doc is worse than no doc — the next reader trusts the doc and gets misled. Steps 5.1–5.7 are not optional.
- **Don't paper over check failures.** If the host's declared incremental gate (`gate.incremental`; see Gate commands) is red, the right move is almost always to fix the code, not to relax the check. Relaxing a check belongs in its own PR with its own justification.
- **Don't misread the status line.** Match the cumulative phrasing of prior landings precisely — "P0 + P1" vs "P0–P2" vs "P0/P1/P2" all carry meaning, and switching styles mid-doc makes the history unreadable.
- **Don't ship a partial phase.** If you run out of context, hit an ambiguity you can't resolve, or can't get checks green within the iteration budget — stop, report, and leave the working tree as-is for the user to inspect. A partial phase in `main` is strictly worse than no phase.
- **Don't trust the phase row alone.** The scope cell is a one-liner; the body of the design has the real spec (models, contracts, edge cases). Implement to the body, not the summary.
- **Don't trust the validation cell's test path verbatim.** It may say `pytest be/tests/agent/` when the repo's actual layout is flat under `be/tests/`. Always check the existing test directory structure before placing new tests; create subdirectories only if neighboring tests already use them.
- **Don't forget cross-collection cleanup in test fixtures.** If your tests seed data into shared collections the design doesn't mention (e.g., an `admins` collection for super-admin auth, when the phase's own tests target `agent_skills`), clean those too. An `autouse=True` fixture that only cleans the phase's "own" collections will leave the seed data behind, and the next test's `Admin(username="root").insert()` hits a `DuplicateKeyError` on the username unique index. Clean every collection you touch, in both setup and teardown.
- **Don't be sloppy with what counts as a deviation.** Mechanical fixes (mutable defaults, missing timestamp defaults) just get folded into the body's code skeletons — no 实施注记 needed. Reversed decisions, newly-designed embedded types, and made-explicit constraints DO get a 实施注记. When unsure, ask: "would a future reader of this doc be surprised if I didn't mention this?" If yes, write a note.
- **Don't defer in a 实施注记 without propagating to the next phase's checklist.** Step 5.7 is the load-bearing rule that breaks the silent-deferral pattern this convention exists to prevent. Writing "X 留 P(N+1)" in a 实施注记 alone is not enough — the next `/phase-implement` run scans the *checklist*, not 实施注记 prose. Every deferral must land both as a 实施注记 (the why) and as a `- [ ]` under P(N+1)'s `Mandatory checklist:` (the enforcement).
- **Don't ship a phase with an unticked checklist item.** If the aggregated checklist from step 2.5 has any open item at the end of step 3, the phase is not done — either resolve the item, scope it down explicitly with a follow-up checklist entry, or surface the blocker. Quietly dropping an item is the exact failure mode the checklist exists to make visible.
- **Don't land an architecture-level phase without its ADR.** If the work hits the trigger list (ALLOWLIST budget raise, domain / wire-contract change, guard mechanism added or removed, isolation exception), the ADR is part of the phase — write it in step 5.5 so it ships in the same PR. Conversely, don't pad: feature work and bugfixes never get one.
- **Don't touch BDD specs while landing a phase.** Specs under `be/bdd/` for the scenario's ACs are `@wip`-skipped by design; promoting them is `scenario-test`'s job after the design chain is fully landed. Landing a phase never edits `.feature` files or their steps.
- **Don't auto-advance to the next station at end-of-doc.** Present the review/refine/test/finalize options and stop — station hops are the user's decision, not this skill's. On the chain rhythm, keep the tail order visible when presenting them: review → (refine if gaps remain) → test → finalize → tail `/prit`.
