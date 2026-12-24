---
name: origin-analyze
description: Use this skill whenever the user wants to turn a raw requirement — a fuzzy idea, an issue, a feature request, a future-work item, a tech-debt note, or an origin item from the pool — into a normalized requirement-analysis doc in the project's scenario directory (layout declared in `.cortana/origins.yaml`; fixed six-section structure, zero implementation content). Trigger on phrases like "analyze this requirement", "requirement analysis", "write the scenario doc", "立项", "需求分析", "分析一下这个需求/想法", "把这条 origin 拿去分析", or whenever the user references the origins pool or the scenario docs and wants analysis produced. Also trigger when an idea is already clear enough to write Given/When/Then acceptance criteria — skip `origin-capture` and come straight here (back-filling a trace item is allowed). Do NOT trigger when the user wants tech design or implementation right now — that belongs to `feature-design` / `phase-implement`. Do NOT trigger for merely storing a fuzzy thought without analysis — that is `origin-capture`.
---

# origin-analyze — turn a raw requirement into a scenario doc

This skill converts a raw requirement (conversation fuzz or an origins-pool item) into `<scenarios_dir>/<topic>.md` — the scenario directory comes from the project configuration (see Project configuration below) — the normalized requirement analysis that answers **why / what / how far**, with acceptance criteria every downstream station consumes. It exists because requirements used to live inside design-doc §1s, mixing "what we need" with "how we'll build it"; the scenario doc separates the two, and `scenario-specify`, `feature-design`, and `scenario-test` all key off its AC numbering.

The unit of work is **one requirement → one scenario doc**. No design doc, no code.

## Project configuration

Before doing anything else, read `<repo>/.cortana/origins.yaml` at the repository root. It is the pool's self-describing manifest — it declares where this project's collaboration artifacts live and what the pool's queue set is:

```yaml
language: zh-CN                    # the language pool items and scenario docs are written in
scenarios_dir: docs/requirements   # repo-relative scenario-doc directory
pool:
  dir: docs/pool                   # repo-relative pool directory
  queues:                          # the complete queue set — hosts declare their own
    - key: wishlist                # stable semantic id (grouping key, addressing)
      path: wishlist.md            # storage location, a single .md file relative to pool.dir
      shard_dir: wishlist-shards   # optional (manifest v2): shard dir for parallel writers —
                                   # new entries land here as dated shard files, path file is frozen
      nature: exploratory thoughts — "wouldn't it be nice if X", not yet a committed ask
    - key: bugs
      path: bugs.md
      nature: known defects and problems, incl. issue summaries with links
```

(Example values are placeholders — queue keys, paths, optional `shard_dir`s, and `nature` wording follow the host's own manifest. `nature` descriptions are written in the manifest's `language`.)

- `language` — the language the scenario doc is written in.
- `scenarios_dir` — repo-relative directory this skill writes scenario docs to.
- `pool.dir` — repo-relative directory holding the queue files (the input side of this skill).
- `pool.queues[]` — the declared queue set: each queue carries a `key` (stable semantic identifier), a `path` (file name relative to `pool.dir`), a `nature` description of what belongs there (`origin-capture` routes by it), and an optional `shard_dir` (single-segment directory name relative to `pool.dir`): a queue that declares it takes new entries as dated shard files under that directory while its `path` file is frozen stock.

The queue set is host-defined — never assume a fixed file list. If the manifest is missing, unparsable, or structurally invalid, stop and ask the user to fix it — show the template above, explain what each key controls, and do not guess a default. Writing to a guessed location hides the doc where nobody will find it.

Deterministic pool access goes through the platform-carried CLI module (`agent_runner.mechanisms.origins`): appending a new item → `append` (it allocates the ID too), status flips → `set-status`, ID allocation → `next-id`, pool overview / queue listing → `list`, locating one item → `show`. Invoke it from the repo root: `python3 -m agent_runner.mechanisms.origins <subcommand>` — the runner package carries the CLI, its item schema, and the runtime dependencies (`jsonschema` + `pyyaml`) in every session environment (managed container image venv; connector device user-site install), and the repo root is discovered upward from the current directory (`.cortana/origins.yaml`). Never install dependencies: a missing-module error is a deployment bug — surface it, never self-rescue.

Docs-side placeholders (`<research_dir>`, and any other declared category a station needs — `<designs_dir>` / `<adr_dir>` / `<architecture_dir>`) resolve through the docs CLI instead of the manifest: `uv run python tools/docs.py categories --json` when `uv` is on PATH, otherwise `python3 tools/docs.py categories --json`. Each JSON row carries the category `key` and its repo-relative `path` — the write-face resolution anchor; the human-readable rendering is deliberately path-free, so skills never teach agents to read `.cortana/docs.yaml` directly. A missing key, or a `path` that is not an existing directory, means the host manifest is broken: stop and ask the user, never guess a default. No dependency installs; a missing-module error is a deployment bug — surface it, never self-rescue.

## Workflow

### 1. Take the input

Two entry shapes:

- **An origin item** — the user names one, preferably by its stable ID (`分析 O-003`): run `python3 -m agent_runner.mechanisms.origins show O-003` — the hit (full fields plus the queue file the item lives in) locks the item — no title comparison, no confirmation round. Natural-language naming still works, but only locks directly when it matches exactly one item semantically; on ambiguity or miss, show the pool overview (`python3 -m agent_runner.mechanisms.origins list`, grouped by queue key, one line per item `ID | Status | 标题`) and ask the user to name the target by `O-NNN`. Read the locked item, follow its `Source` line to any linked material (GitHub issue, design doc section), and cite the item in the doc's §1 trace line with the **ID as primary key**, the item's file path as auxiliary: `O-003（docs/pool/wishlist.md）` — the ID survives the item moving files or rewriting its title; the queue file may not.
- **A raw requirement stated in conversation** — including ideas clear enough that `origin-capture` was skipped. When the analysis came in cold, back-fill an origin item as a trace (written at step 7, once the doc exists): route it to the right declared queue by matching its nature against the manifest's `nature` descriptions (see `origin-capture`'s routing step), and write it via `python3 -m agent_runner.mechanisms.origins append` — ID auto-assigned (max + 1 over the whole pool, three-digit zero-padded, globally unique, never reused), `--status "analyzed（<scenario doc relative path>）"`, `--source` pointing at this conversation's date, one-sentence `--summary`.

### 2. Clarify until every AC is writable

#### 2a. Triage for granularity (default: regular)

Before clarifying, judge the entry's granularity against its uncertainty position. The verdict belongs to the USER — you may propose a channel with your observations, but a proposal is not a verdict; without explicit user confirmation proceed as REGULAR.

- REGULAR (default): granularity fits → continue with the standard single-scenario path (the clarify questions below).
- SPLIT-OBVIOUS: the ask is clear, it is just large → direct split (see 2a.1).
- RESEARCH-FIRST: the split itself is uncertain (solution space unexplored) → research doc (see 2a.2).

A proposal is raised from clarification observations — e.g. "the sub-asks each stand alone and there are many of them" (split-obvious) or "where to split depends on an unexplored solution space" (research-first) — with the evidence attached; only the user's verdict moves the entry into 2a.1 / 2a.2. `origin-capture` is not part of this gate: capture only stores, triage lives at the analyze door.

#### 2a.1. Direct split (SPLIT-OBVIOUS)

The whole path rides existing pool operations — no new mechanism:

1. **Draft the child list** — from the umbrella entry's Summary, draft the child items (verb-object title + one-sentence summary each). The user confirms the list before any pool write: confirming the child set is as much the user's decision as the channel verdict.
2. **Append the children** — one `append` per child, routed to whichever queue's `nature` matches (children need not share a queue), each with `--source "O-<umbrella-ID> 伞拆分"` — the Source convention pointing back at the umbrella entry (an in-repo artifact; no chat archaeology).
3. **Create the aggregation view** — one ref queue per umbrella: add a `kind: ref` declaration to `.cortana/origins.yaml` (semantic key of your choosing, e.g. `devsuite`) plus the member file (queue-file skeleton; member lines `- O-NNN[ [<priority>]] — <note>`, priority and note both optional). Members = the full child set; from here on, child status flips are followed live at render time, and an optional `[priority]` label orders the rendered group (P0 < P1 < P10; unlabelled last).
4. **Close the umbrella** — `set-status O-<umbrella-ID> --status "done（伞拆分：子项 <ID range or list>，见 <ref-queue-key> 队列）"` — done-with-destination is the pool's existing convention (the `analyzed（…）` family); the destination names the child set plus the aggregation view.
5. **Re-validate** — `validate` green (stale ref-queue references and duplicate members are caught by the existing checks).

After the umbrella flips done, its ref queue keeps living and aggregating live status — the umbrella's lifecycle ends at split-complete, and each child then takes its own regular chain. The split produces no scenario doc: the umbrella's analysis is the split itself.

#### 2a.2. Research-first (RESEARCH-FIRST)

The split itself is uncertain — where the child lines fall depends on an unexplored solution space, so a direct split would be guesswork. The carrier is a research doc: `<research_dir>/<topic>.md` (kebab-case slug). No scenario doc is produced for the umbrella: the research doc is its carrier, and the umbrella entry stays `open` for as long as the research runs.

Execution moves to the `origin-research` skill from here — it drives the whole lifecycle: landing the skeleton (problem-frame first draft + empty split table, `draft` status line), advancing the research incrementally, incubating children from the split table (only on the user's verdict), first-incubation finalization, and closing the umbrella on the last incubation. Family conventions — structure, split-table schema, lifecycle — live in `<research_dir>/README.md` (the human-readable authority). The research doc carries the problem frame and the split conclusions only — solution detail belongs to `feature-design`, one station later, per child.

Iterate with the user until each acceptance criterion can be written as Given/When/Then. The questions to close:

- **Why now** — what triggered this requirement?
- **Who** — whose observable behavior does this change?
- **Current state** — what does the system do today, factually?
- **Done looks like** — what is observable when this is finished?
- **Explicitly out** — what adjacent things are NOT being asked for?

"We'll figure it out during design" is a fine answer for *how* questions — it is a blocker for *what / acceptance* questions. An AC that can't be written as Given/When/Then means the requirement isn't understood yet, not that the AC is optional.

### 3. Enter a feature worktree before the first write

The worktree decision must happen **before the first repo write** — creating one later strands already-written files in the main checkout. After the requirement is understood (step 2) but before drafting the scenario doc, the pool item, or any other repo file, classify the session:

1. **Cortana station context** — the prompt explicitly places the session inside a Cortana workflow station → the platform has already seated this session in its own worktree. Continue; never call `EnterWorktree` / `ExitWorktree` from a station.
2. **Already in a Claude-native worktree** — the session is bound to one entered earlier (conservatively: a linked git worktree rooted under the main checkout's `.claude/worktrees/` with a `worktree-*` branch checked out) → reuse it; do not create a second tree.
3. **Foreign linked worktree** — a linked git worktree that is neither a Cortana platform tree nor rooted under `.claude/worktrees/` → stop and fail loud: write nothing, create nothing. Ask the user to clarify the tree's origin or move the session to the main checkout. (`EnterWorktree` would be refused anyway — the session already lives in a worktree — but failing with an explanation beats failing with a bare tool error.)
4. **Plain session** — judge the trajectory:
   - chat-only analysis (the user wants conclusions without files), a one-off quick fix, or a read-only review → no worktree;
   - **the analysis will write its scenario doc (or touch any repo file)** → tell the user in one line, then call `EnterWorktree(name)` — name = `o<NNN>-<topic>` when an origin item ID is known, otherwise a kebab-case topic slug — and start writing only after the session has migrated in. The bar is *will a repo file be written*, not *will this continue into implementation*: a scenario written in the plain checkout is stranded there — a later `EnterWorktree` (from `feature-design`) branches fresh from `origin/<default>` and cannot see uncommitted work, so the doc would have to be ferried across by hand.

When it is genuinely unclear whether the user wants files at all, ask rather than guessing in either direction.

### 4. Draft the doc — fixed six sections

Output to `<scenarios_dir>/<topic>.md` (the directory comes from the project config; kebab-case slug — propose one and confirm with the user before writing). The structure is fixed:

1. **背景与动机** — why now.
2. **用户故事** — 作为…我想要…以便… (as a… I want… so that…).
3. **现状与差距** — what the current system lacks. Describe current *behavior*; naming existing files and conventions is fine (that's 现状), prescribing new ones is not.
4. **范围** — in / out. Every out item must be defensible on requirement grounds — "实现困难" (implementation difficulty) is never a valid exclusion reason, because this doc doesn't know about implementation.
5. **横切约束清单** — the five cross-cutting constraints (step 6 below); each gets an explicit applicable / not-applicable verdict, applicable ones state their guard method (BDD AC / design testing / review convention).
6. **验收标准** — each criterion as Given/When/Then with a stable **AC-N** ID.

Write the doc in the language declared by the project config (`language`); keep structural headings as listed above.

**AC IDs are load-bearing.** `scenario-specify` tags Gherkin scenarios with them, `feature-design` keeps them corresponding in its testing design, and `scenario-test` maps them to design phases to strip `@wip`. Once the doc is published, never renumber — append new ACs instead.

### 5. Enforce zero implementation content

This is the core discipline — the bounce-back rule of this station. The doc must not contain:

- tech choices (frameworks, libraries, tools),
- data models or API shapes,
- file paths for *new* things,
- implementation phases or rollout sequencing.

Describing what **already exists** (current files, current conventions, current fallback behavior) is allowed — that's §3 现状. Prescribing what should be built is `feature-design`'s job, one station later. When the user's phrasing drags implementation in ("add a query param to X"), strip it back to the observable need and note the *what*; the *how* returns at design time.

### 6. Walk the cross-cutting checklist

Go through all five constraints explicitly (API envelope, i18n, subproject isolation, simplicity-first, security boundary):

- **Applicable** → checked, with the guard method named (which AC guards it, or "design testing design must cover X", or "review convention").
- **Not applicable** → explicitly marked, one line why. Silence is not a verdict — every item gets one.

### 7. Update the origin item

Locate the origin item by its `O-NNN` (the same ID recorded in the doc's §1 trace line — `python3 -m agent_runner.mechanisms.origins show O-NNN` prints its full fields and the file it lives in) and flip its status from open to analyzed via the CLI — every other byte of the pool stays untouched:

```bash
python3 -m agent_runner.mechanisms.origins set-status O-NNN --status "analyzed（<scenario doc relative path>）"
```

If the input came in cold, write the back-fill trace item from step 1 instead — `append` assigns the ID (the command output's `appended O-NNN -> <path>` is authoritative) and lands it on the manifest's write face: a queue declaring `shard_dir` takes it as a dated shard file (`--writer origin-analyze`, same shard reused that day; the queue's `path` file is frozen stock), a single-file queue takes it at the `path` file's `## 队列` tail:

```bash
python3 -m agent_runner.mechanisms.origins append --queue <key> --writer origin-analyze \
  --title "<verb-object title>" --status "analyzed（<scenario doc relative path>）" \
  --source "<conversation date>" --summary "<one sentence.>"
```

### 8. Prompt the next station

After the doc lands, tell the user where it goes next — do not chain there automatically:

- **AC have a BE black-box surface** → strongly recommend `scenario-specify` (it is the default path per the workflow's 待审核决策 #4; only skip when the user explicitly opts out).
- **No BE black-box surface** (pure FE behavior, pure refactor) → note "spec 跳过：无 BE 黑盒面" in the scenario doc and point at `feature-design`.
- **The requirement turns out too small for the chain** → `feature-design` directly (lightweight entry), or plain code + `/prit` for trivial fixes.

## Iron rules

- **Zero implementation content** — see step 5. When in doubt, cut it.
- **Iterate to Given/When/Then** — a requirement that can't produce writable ACs isn't analyzed yet.
- **Proposing a channel is never deciding it** — the granularity verdict (regular / direct split / research-first) belongs to the user; without explicit confirmation proceed as REGULAR.
- **Don't exclude scope for implementation difficulty** — out items need requirement-level defenses.
- **No design, no code** — tech decisions all wait for `feature-design`.
- **AC IDs are stable after publish** — append, never renumber.
- **Every cross-cutting item gets an explicit verdict** — no silent skips.

## Pitfalls

- **Don't enter a worktree for read-only work.** Chat-only analysis, reviews, and quick fixes skip the worktree gate (step 3) — a tree per idle analysis is pure residue. Enter whenever the analysis will write its scenario to the repo (the bar is the write, not whether implementation follows); never from inside a Cortana station, and never from inside a foreign worktree.
- **Don't let 现状 drift into 方案.** The line between "describing the current system" and "prescribing the new one" is easy to cross mid-paragraph. Reread §3 with that lens before finishing.
- **Don't write the design doc's job.** Testing frameworks, phase splits, file layouts — none of it appears here, even as "suggestions".
- **Don't invent ACs the user didn't ask for.** Clarify, or record the assumption explicitly in the doc and flag it during review. Speculative ACs become speculative Gherkin downstream.
- **Don't renumber ACs when revising.** Downstream stations reference AC-N by ID.
- **Don't skip the cross-cutting walk.** An unchecked checklist item reads as "forgot", not as "not applicable" — write the verdict.
- **Don't analyze two requirements into one doc.** If a second, separable need surfaces mid-analysis, capture it as its own origin item and keep this doc single-topic. A need that is large but clearly splittable from the start goes through the granularity triage instead (2a / 2a.1) — the user confirms both the channel and the child list.

## When NOT to use this skill

- **The user wants design or implementation now.** Go to `feature-design` (design doc) or `phase-implement` / plain code + `/prit` (implementation).
- **The thought is still fuzzy and the user just wants it stored.** That's `origin-capture` — analysis would be premature.
- **The user wants to edit an existing scenario doc.** Edit the file directly; respect the AC-ID stability rule while doing so.
