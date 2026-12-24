---
name: origin-research
description: Use this skill whenever the work means driving a research doc under `<research_dir>/` — the carrier for large-granularity, research-flavored origins whose split boundary depends on an unexplored solution space (the RESEARCH-FIRST channel). Trigger on phrases like "research this origin", "start the research doc", "land the research skeleton", "advance the research", "推进研究", "继续研究", "先研究通道", "落研究骨架", "拆分表孵化", or whenever the user references a doc under `<research_dir>/` and wants it advanced, incubated from, or closed — including handover from `origin-analyze` after a RESEARCH-FIRST verdict, and direct commissions of research-flavored investigations that have no pool umbrella yet. Do NOT trigger for the granularity triage itself (that verdict belongs to `origin-analyze`'s door), for writing a scenario doc (`origin-analyze`), for solution design (`feature-design`), or for implementing anything (`phase-implement`).
---

# origin-research — drive a research doc for a large-granularity origin

This skill drives the full lifecycle of a research doc under `<research_dir>/<topic>.md` — the carrier for **large-granularity, research-flavored origins** whose split boundary depends on an unexplored solution space (the RESEARCH-FIRST channel). It exists because "where the child lines fall" cannot be answered by requirement analysis alone: the answer has to be *researched* — against the codebase, external material, and the user's judgment — and crystallized into a machine-readable split table over time.

The division of labor is fixed:

- The **granularity verdict** (regular / direct split / research-first) belongs to `origin-analyze`'s front door — this skill never re-triages; it receives the RESEARCH-FIRST verdict, or a direct commission that needs no triage at all.
- The **carrier's structure, split-table row schema, and lifecycle** are owned by `<research_dir>/README.md` (the human-readable authority) — this skill drives the workflow and never restates the schema; when the two disagree, the README wins and this file gets fixed.
- The **research doc** carries the problem frame and the split conclusions only — solution detail belongs to `feature-design`, one station later, per incubated child.

## Project configuration

This station needs: `<research_dir>`.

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

### 1. Take the input

Three entry shapes:

- **An umbrella origin item (RESEARCH-FIRST handover)** — handed over by `origin-analyze` after the user's research-first verdict, or the user names the item directly ("research O-003"). Lock it the way `origin-analyze` does: `python3 -m agent_runner.mechanisms.origins show O-003` — the hit locks the item, no title comparison. Cite the ID as the primary key in the doc's source line, the item's queue file as auxiliary — the ID survives the item moving files; the queue file may not.
- **A direct commission with no umbrella** — the user commissions a research-flavored investigation in conversation (the topic is too coarse or too uncertain to be a scenario, and no pool item stands behind it). This is a legal entry: land the skeleton with a source line recording the commission (date + one-line background, in the no-umbrella form); if the topic later enters the pool, back-fill the O-NNN into the source line — never invent an ID.
- **An existing research doc** — the user names `<research_dir>/<topic>.md` or says "继续推进 X 研究". Before reading, confirm the path through the docs CLI rather than trusting a hand-assembled one — `find <topic>` locates it by file name / title substring, `show <id>` returns the body (invocation: `uv run python tools/docs.py <subcommand>` when `uv` is on PATH, otherwise `python3 tools/docs.py <subcommand>`; never install dependencies — a missing-module error is a deployment bug to surface). Then read the doc; the header status line decides what is legal now: `draft` → every section is freely rewritable; `finalized（…）` → only dated `## 增补` entries are allowed (ADR-style — existing sections are never rewritten).

### 2. Classify the session before the first write

The same classification `origin-analyze` performs before its first write — the worktree decision must precede any repo write, or already-written files strand in the wrong checkout:

1. **Cortana station context** — the platform has already seated this session in its own worktree → continue; never call `EnterWorktree` / `ExitWorktree` from a station.
2. **Already in a Claude-native worktree** (under `.claude/worktrees/`, `worktree-*` branch) → reuse it; do not create a second tree.
3. **Foreign linked worktree** → stop and fail loud: write nothing, create nothing; ask the user to clarify the tree's origin.
4. **Plain session** — judge the trajectory: read-only research discussion with no file output needs no worktree; once the session will write its research doc (or touch any repo file), say so in one line, then `EnterWorktree(name)` — name = `o<NNN>-<topic>` when an umbrella ID is known, otherwise a kebab-case topic slug — and write only after migrating in.

When it is genuinely unclear whether the user wants files at all, ask rather than guessing in either direction.

### 3. Land the skeleton (first contact with a new topic)

Follow the skeleton in `<research_dir>/README.md` exactly: H1 title, header status line (`draft`) and source line, `## 问题框架` (first draft of what the research must answer — background, constraints, known ground, open questions), `## 抽象结论` (explicitly empty is legal), `## 拆分表` (fenced YAML; an empty table is legal), `## 增补`.

Writing is incremental by design — a skeleton with an empty table is a legal carrier; there is no "finish the doc first" gate. The umbrella entry stays `open` for as long as the research runs: the doc's existence is the carrier, so the item is never left dangling.

Write in the language declared by the project config (`language`).

### 4. Advance the research

This is the skill's core value — the skeleton above is plumbing; the research itself is disciplined investigation:

- **The problem frame is the worklist.** Every open question in `## 问题框架` is either under investigation or answered — an answered question moves its conclusion into `## 抽象结论` and leaves the frame (during `draft`). Never let the frame silently rot: each session starts by re-reading it and reconciling it against what has been learned since.
- **Evidence discipline.** A conclusion in `## 抽象结论` must be re-checkable: codebase claims carry `file:line` anchors; external material is quoted with a reachable citation or snapshotted into an appendix (the established appendix-snapshot practice for out-of-repo sources); user-judgment inputs are recorded as attributed decisions, never presented as findings.
- **Four material sources**, in preference order: the repo itself (Read / Grep — current behavior is ground truth), external material (docs, articles, prior art), the user's judgment (ask targeted questions when an open question is a judgment call — do not guess it), and the outputs of already-incubated children (the feedback loop below).
- **Feed incubated-child results back.** Each session on an existing doc starts by taking stock of the split table's `incubated` rows: check the children's current state (the umbrella ref queue's live aggregation, or `show` per ID), read any downstream output that has landed since (scenario doc, design doc, spike conclusion, implementation result), and absorb it into the frame — a hypothesis in `## 抽象结论` that a child has now verified becomes a stated conclusion citing the child's O-NNN; an open question the child answered closes; remaining `pending` rows get their summary and boundary corrected to match the new facts. During `draft` these updates are direct edits; after finalization the same information goes in as a dated `## 增补` note. The doc absorbs *conclusions*, never *progress*: execution state of incubated children is aggregated live by the umbrella's ref queue, and a table row freezes at `incubated` (ID recorded) — the research doc is not a progress board.
- **Crystallize split rows as boundaries clear.** When a region of the solution space is clear enough to state *what it is and why it stands alone as a child*, add a table row (verb-object title + one-sentence summary, per the README's row schema). During `draft` the table is freely editable — rows may be added, reworded, merged, or dropped as the research sharpens the boundary. Do not incubate on your own; incubation is always the user's call (step 5).

A research doc may sit at `draft` for weeks with a partially-filled table — that is the designed state, not a stall. Do not force conclusions to "finish" the doc.

### 5. Incubate from the split table (user's verdict only)

Propose from the research conclusions — which row is ripe, and why — never decide. Once the user confirms a row, follow the incubation recipe in `<research_dir>/README.md` (the authoritative steps). In summary: append the child to the pool via the CLI (`--source "<research_dir>/<topic>.md 拆分表孵化"` — resolve `<research_dir>` first, the pool stores the host's real path, never the placeholder — queue routed by `nature`), flip the row `pending → incubated` and record its ID, add the child to the umbrella's ref queue (created at first incubation if the umbrella does not have one yet), flip the header to `finalized（…）` on the first incubation, and close the umbrella (`set-status done` with a destination note) when the last row incubates.

Two entry-dependent variants:

- **No-umbrella commission (entry shape 2)** — pool-side umbrella actions (ref queue, umbrella close) are skipped: there is no umbrella to act on. First-incubation finalization still applies. If the topic later enters the pool with a back-filled O-NNN, umbrella actions resume from there.
- **Post-finalization additions** — a new child after finalization goes through a dated `## 增补` note + a new table row, then incubates the same way; the doc's append lifecycle is independent of the umbrella's close.

Deterministic pool access goes through the platform-carried CLI module `origin-analyze` uses: `python3 -m agent_runner.mechanisms.origins <subcommand>` — never install dependencies; a missing-module error is a deployment bug to surface, not self-rescue. Re-validate after every pool write: `validate` green.

### 6. Prompt the next station

Each incubated child takes its own regular chain from here — `origin-analyze` for children that still need requirement framing, `feature-design` directly for ones already clear enough to design (its lightweight entry). Tell the user the options; do not chain there automatically.

## Iron rules

- **Proposing is never deciding** — which row incubates, when, and when the umbrella closes are the user's verdicts. The original RESEARCH-FIRST triage likewise happened at `origin-analyze`'s door, never here.
- **Frame and split conclusions only** — solution detail belongs to `feature-design`. When the research drags a *how* in, park it as an open question or as a table row for a child — never as a design inside the doc.
- **Incremental by design** — empty conclusions and an empty table are legal states; there is no finish-first gate.
- **Finalized means append-only** — after the first incubation, only dated `## 增补` entries; existing sections are never rewritten (ADR-style).
- **The README owns the family** — structure, row schema, and lifecycle conventions live in `<research_dir>/README.md`; this skill drives the workflow and never redefines the carrier.
- **Field validation splits at the window boundary** — when an incubated child's verification material is elapsed real time or collected data (pilot window, observation period, A/B comparison), the pilot *apparatus* (guidance text, tool wiring, observation caliber) is its own short chain that closes the moment it lands; the window is observed in the real world (no chain spans it), and the verdict lands as a dated `## 增补` entry on the research doc. Post-window implementation is a separate, explicitly-prerequisite unit. Full rule in the README's field-validation section (2026-12-05 O-1418 verdict).
