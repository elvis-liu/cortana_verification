---
name: scenario-finalize
description: Use this skill whenever the user wants to close out a fully-landed scenario — verify every derived design doc (including the refinement chain) is fully landed, sync `<architecture_dir>/architecture.md` when (and only when) the landing changed the architecture shape, and drain leftover Future-work/tech-debt items from the design docs back into the origins pool (declared in `.cortana/origins.yaml`; marking the origin item done). Trigger on phrases like "finalize this scenario", "close out this scenario", "wrap up the scenario", "收尾", "结项", "闭环", "同步架构文档", "引流回 origins", "architecture doc sync", or whenever the user references a scenario doc (or its design docs) whose phases have all landed and wants the loop closed. Also accept a standalone fully-landed design doc with no upstream scenario (the lite path — verify + architecture check + drain-back only). Timing is path-dependent — on the chain rhythm (dogfood `chain/*` or Claude-native `worktree-*`) finalize is the LAST in-chain station and runs BEFORE the chain-tail `/prit`, where fully-landed means every phase is chain-committed (not merged to main) and finalize's outputs (architecture sync, changelog entry, origins drain-back, origin done) chain-commit into the one wrapping PR; on the plain-session path it runs after the last phase PR has merged; the only post-merge chain finalize is the cross-chain aggregation case. Do NOT trigger for docs with unlanded phases (that's `phase-implement`), for gap analysis of what landed (`design-review`), or for promoting `@wip` BDD specs (`scenario-test`).
---

# scenario-finalize — close the loop on a landed scenario

This is the last station of the development workflow (see [`docs/development-workflow.md`](../../../docs/development-workflow.md) §3.8). Design docs that have landed leave three loose ends: the architecture map may have drifted, their Future-work sections are still sinking at the bottom of archived docs, and the origin item that started it all is still marked open. This skill closes all three — verify, sync, drain. It writes markdown only (including editing `<architecture_dir>/architecture.md` and appending to `<architecture_dir>/changelog.md`); it never writes product code.

## Project configuration

This station needs: `<scenarios_dir>`, `<designs_dir>`, `<architecture_dir>`, `<pool_dir>`, `<research_dir>`.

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

## Timing relative to the chain-tail `/prit`

The two rhythms invert the order — never carry one onto the other:

- **Chain rhythm** (Cortana `chain/*` worktree or Claude-native `worktree-*` worktree): finalize is the **last in-chain station**, run inside the chain worktree **before** the chain-tail `/prit`. The pre-flight gate's "everything landed" means every phase row is chain-committed — not merged to main. Its outputs (architecture sync, changelog entry, drain-back, origin done) chain-commit and land in the one wrapping PR; prit-first would ship the chain with the origin still open, the changelog entry missing, and — when guarded surfaces moved — a red arch-doc-facts gate.
- **Plain-session path**: finalize runs on main after the last phase PR has merged, in small-fix rhythm (direct edit + `/prit`).
- **Sole post-merge exception on chains**: a scenario whose artifacts span multiple chains (including a refine chain in a separate worktree) defers aggregate `scenario-test` / `scenario-finalize` to main, after the last chain's tail PR — the earlier worktrees are already torn down.

## Input

Takes one argument, one of:

- the path to a **scenario doc** under `<scenarios_dir>/` (the full path — resolves the derived design chain itself), or
- the path to a **single design doc** (under `<designs_dir>/<YYYY.M>/` or the frozen root `designs/` archive) with no upstream scenario — the **lite path**: verify landing, check architecture drift, drain leftovers, and close the origin item named by the task description's `来源 origins 条目: O-NNN` line (an empty value means no origin item to close).

If no path is provided, stop and ask which scenario or design doc to finalize. Do not guess.

## Workflow

### 1. Resolve the derived chain

- **Scenario input**: find every design doc derived from this scenario. Primary mechanism: docs whose §1 / Overview cites the scenario doc's relative path — search the designs category (`<designs_dir>`; and only when the user names a legacy doc, the frozen root `designs/`) for links back to the scenario. Then walk each doc's **refinement chain**: a refinement doc is `<topic>-refine.md` in some `<designs_dir>/<YYYY.M>/`, and its §1 links back to the original design doc — cross-check the filename convention against the §1 link before counting it in. The chain is: scenario → {design docs} → {their refine docs}. **Review records (`<topic>-review.md`) are not design docs**: they carry no phases and are never part of the landed chain — read them for context (they cite the gaps the refinement doc addressed), but never require them to "land" and never count them in the chain.
- **Design-doc input (lite path)**: the chain is that single doc plus its own refinement chain, if any.

Report the resolved chain to the user before proceeding. If the scenario has no derived design docs at all, stop — a scenario with nothing landed has nothing to finalize.

### 2. Pre-flight gate: verify everything landed

For **every** doc in the chain, check its implementation-phase section (same structural search `/phase-implement` and `/design-review` use): every phase row / checkbox must carry a completion marker (`[x]`, `✅`, "完成", "landed").

- Any pending phase → **stop**. Tell the user to finish landing via `phase-implement` first. The iron rule: never sync the architecture doc for a half-landed scenario — "verify everything landed before touching architecture" is inherited from argus and exists because syncing a map to a half-built reality bakes the wrong shape in.
- A pending manual-acceptance item explicitly deferred by user decision (a dated note in the doc) does not block the gate — the decision is recorded; flag it in the report so it isn't forgotten.

`scenario-test` (BDD promotion) is a **soft** precondition: if `@wip` specs still exist for this scenario, note it in the report and suggest running `scenario-test` first — but do not block on it.

### 3. Architecture sync (trigger-gated)

`<architecture_dir>/architecture.md` is a **steady-state map**: it describes the current architecture shape — system composition, runtime topology, per-subproject modules and dependencies, cross-subproject contracts, guard-boundary index, machine-verified fact table — and nothing else. Its size scales with architectural complexity, never with development history; `tools/check_architecture_doc.py` enforces this (size / line budgets, forbidden history patterns), so a sync that violates the shape contract fails the gate.

**Step 1 — trigger check.** Decide whether the landed chain changed the architecture *shape*:

- a module / package / subproject-internal structure added, removed, renamed, or merged;
- a dependency edge added / removed / redirected (module tables, layering invariants);
- a cross-subproject contract family added, or its authority / drift-guard changed;
- a runtime or deployment-topology change (new service, new runtime, data-plane change);
- an architecture guard boundary added or removed (a guard-boundary index row);
- a machine-verified fact value moved (the fact table — re-verify **every row** against its authority source, the 权威来源 column names it; finalize is the scheduled sync point between gate runs).

Behavior landing inside existing modules — new endpoints, fields, tests, mechanism detail, limitations — is **not** a trigger.

- **Not on the trigger surface** → leave the map byte-identical and say so explicitly in the report and changelog entry ("no architecture change") — the negative result is a deliverable, not an omission.
- **On the surface** → edit `<architecture_dir>/architecture.md` directly (this is the *only* skill that does), updating only the affected rows to their new steady state, under the altitude contract: one row per module / boundary / contract; mechanism detail stays in runbooks and design docs (indexed via changelog), never inlined; numeric values live in the machine-verified fact table, not prose.

**Never enters the map** (machine-enforced): chain-name citations (the「链定型」marker), design-doc / review-record links, PR numbers, ADR links, runbook content paraphrased, guard-test inventories beyond the one-line guard-boundary index, limitation ledgers (their home is the origins pool). Links to *current authorities* (protocol specs, guard files, runbook top level) are fine — link, never paraphrase.

Independently of the trigger outcome, append one entry to `<architecture_dir>/changelog.md` per finalize run — append-only, dated, following the entry contract in that doc's header (roughly three lines max). The changelog is the *only* traceability surface: chain name, scenario / design / PR links, and the ADR link when the entry records an architecture-level decision that has one (recording ADRs is `phase-implement`'s duty — if a trigger-list decision has no ADR yet, flag it in the report instead of writing one here).

Do not invent architecture prose: every edit needs the landed code as evidence, the same standard `design-review` applies to gaps.

### 4. Drain leftovers back to origins

Collect the **open** leftover items from every doc in the chain — 遗留待办 / Future work sections, and open mandatory-checklist deferrals that were never picked up:

- Route by nature: read `.cortana/origins.yaml` (`pool.queues`) and match each leftover against the declared queues' `nature` descriptions — deferred capability ("future work") and known-suboptimal implementations ("凑合", deliberate shortcuts) land in the queues whose natures cover them (in this repo: `future-work` / `tech-debt`); ideas or feature requests route to the exploratory / named-request queues (`ideas` / `requests`). Entries land on the manifest's write face — a queue declaring `shard_dir` takes them as dated shard files under that directory (its `path` file is frozen stock), a single-file queue takes them at its `path` file.
- Each item follows the origins template (title as verb-object one-liner; Summary ≤ 3 sentences, zero implementation detail) with `Source: <design-doc> §N 引流` pointing back to the doc. Write every new item via the CLI — `append` allocates the ID (max existing + 1 across the whole pool; rules in `<pool_dir>/README.md`), renders the entry block, and picks the landing spot from the manifest:

  ```bash
  python3 -m agent_runner.mechanisms.origins append --queue <key> --writer <chain-id> \
    --title "<verb-object title>" --status open \
    --source "<design doc> §N 引流" --summary "<one to three sentences.>"
  ```

  `--writer` is the current chain's id (the `chain/<id>` branch name without its prefix) — each chain writes its own dated shard file on shard-declaring queues, the same shard reused all day, so parallel chain tails never append to the same file. Never edit a queue or shard file by hand to add entries; run `python3 -m agent_runner.mechanisms.origins validate` after writing as the manual double-check.
- **Dedupe before writing**: scan the target queue (`python3 -m agent_runner.mechanisms.origins list --queue <key>`, neighbors when unsure) for near-duplicates — if an existing origin item already covers it, locate that item by its `O-NNN` (`show O-NNN` prints its file) and update it instead of adding a new one. Origins is a pool, not a log.
- Items explicitly marked as landed/closed in the doc (a Future-work line already struck through or resolved by a later phase) do not drain.

### 5. Close the origin item

The origin ID comes from one of two entry points:

- **Full path (scenario input)**: read the scenario doc's §1 trace line for its ID (primary key, e.g. `O-003（<pool_dir>/<queue-file>）`).
- **Lite path (design-doc input)**: read the task description for its `来源 origins 条目: O-NNN` line (the rendered `chain.origin_id` value). A non-empty ID closes that item below; an empty value means no origin item to close — say so in the report and skip the rest of this step.

With the ID in hand, locate it with `python3 -m agent_runner.mechanisms.origins show O-NNN` (prints the file it lives in), and flip its status via the CLI — every other byte of the pool stays untouched:

```bash
python3 -m agent_runner.mechanisms.origins set-status O-NNN --status "done（design: <design doc relative path>；<annotation>）"
```

**Lite path — don't rewrite an already-closed item.** On the lite path, if `show` reports the item's status token is already `done` (this chain's own rerun, or another chain / a person closed it first), do not run `set-status` — leave the pool file untouched and say in the report that the origin item was already closed. The full path keeps its existing behavior.

The annotation is `PR #N` on the full path and `PR 随链尾 prit` on the lite path (the pool file is committed to the chain branch before the tail `/prit` opens the PR, so the PR number does not exist yet). Resolve by ID, not by title or file position — the item may have moved files or been reworded since analysis. This is the last state transition: open → analyzed → done.

**Research-incubated child — flag for the report.** If the item's `Source` line (printed by `show`) matches the research-doc incubation form `<research_dir>/<topic>.md 拆分表孵化`, this child's conclusions are feedback material for that research doc. Resolve `<research_dir>` first, then match the source string on its `<topic>.md 拆分表孵化` suffix — the prefix is the host's declared directory, so suffix matching is what survives a host move. Do not run anything here — note the topic path for step 6, where the user is pointed back to the `origin-research` skill.

The same transition pool-overview behavior applies here as in the other consumer skills: if the user asks what's in the pool during finalize, render it read-only — `python3 -m agent_runner.mechanisms.origins list`, grouped by queue key, one line per item `ID | Status | 标题` — and let them name any target by its `O-NNN`.

### 6. Report

Summarize: the chain verified, the architecture sync result (what changed or "no drift"), the items drained (file + count), the origin item closed (or that there was none to close). Then present the next-station options: the loop is closed — the natural next move is picking the next origin from the pool (human decision; there is deliberately no backlog-pull skill — see the workflow design §5.2), or nothing. When step 5 flagged a research-incubated child, add one more option: return to the `origin-research` skill for a feedback session on `<research_dir>/<topic>.md` — the child's conclusions feed the doc's frame (verified hypotheses, closed open questions, corrected split rows). A suggestion in the report, never an automatic chain.

## Iron rules

- **Verify-all-landed before touching `<architecture_dir>/architecture.md`.** No degraded handling of half-landed chains — stop and hand back to `phase-implement`.
- **Steady-state map contract.** The map is edited only on the trigger surface (module / dependency / contract / topology / guard-boundary / fact-value changes); a chain that changes no architecture shape leaves it byte-identical, with the negative result stated in the report and changelog. Chain names, design-doc links, PR / ADR references, runbook paraphrases, and limitation ledgers never enter the map — `tools/check_architecture_doc.py` fails them.
- **Only open items drain.** Re-read each leftover before writing; anything already resolved stays put.
- **Dedupe against existing origins before writing.** Near-duplicate → amend the existing item.
- **No new design docs, no product code.** Doc edits and origins entries are the entire write surface.
- **One changelog entry per finalize run, append-only.** Never rewrite history in `<architecture_dir>/changelog.md`; entries obey the length contract in that doc's header — summary plus links, not inline detail.
- **Fact-table rows re-verified every run.** Each fact-table row is checked against its authority source during architecture sync — the values it anchors (ALLOWLIST budget/floor, protocol version, domain list, view counts) drift silently, and only this recheck catches them between gate runs.

## Pitfalls

- **Don't finalize a scenario whose design docs live only in the frozen root archive without confirming.** New-process docs live under `<designs_dir>/`; the root `designs/` tree is frozen. A user naming a legacy doc is fine (the lite path) — but don't go *searching* the frozen tree for derived docs on your own initiative; new scenarios' docs won't be there.
- **Don't trust the design doc's promises for the architecture sync.** The doc says what was *intended*; `<architecture_dir>/architecture.md` must record what *exists*. Verify against the tree and the code.
- **Don't drain into the wrong queue.** "Future work" (deliberately deferred capability) and "tech debt" (known-suboptimal implementation) are different queues with different review cadences — check the item's own wording against the declared `nature` descriptions before routing.
- **Don't mark `Status: done` on an origin item the chain didn't actually fulfill.** If the scenario landed partially (scope trimmed), the item's Summary should be amended to reflect what shipped, not silently closed.
- **Don't re-run finalize for an already-finalized scenario.** Before step 3, check whether `<architecture_dir>/changelog.md` already carries an entry crediting this scenario — if the user asks again anyway, verify the chain hasn't grown (a new refine doc landed since) and only process the delta.
- **Don't skip the report on a clean run.** "No drift, nothing to drain, origin closed" is a successful outcome — say it explicitly rather than padding.
