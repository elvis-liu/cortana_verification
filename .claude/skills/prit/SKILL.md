---
name: prit
description: Use this skill whenever the user wants to take their current uncommitted changes (or unmerged commits on the current branch) and turn them into a GitHub PR — nothing more. It opens the PR and stops; it never merges and never tears down a worktree. Trigger on phrases like "prit", "PR it", "create a PR for this", "open a PR", "ship this", "land this", or any signal that the user wants the work packaged into a PR they (or the platform) can then merge. Also trigger when the user explicitly types `/prit`. This skill is the create-PR step for both chain owners — dogfood chains (Cortana platform worktree on a `chain/*` branch) and local feature chains (Claude-native worktree under `.claude/worktrees/` on a `worktree-*` branch) — one wrapping PR per chain branch. After a human merges the PR, use `chain-cleanup` to clean up the branch / worktree.
---

# prit — create a PR for it

This skill packages the user's current work into a GitHub PR and reports its URL. It stops there: **merging is a human decision** (GitHub review / merge) and **cleanup is a separate step** (`chain-cleanup`). On a dogfood chain tail the platform's verdict loop owns the merge — it dispatches the deterministic merge step, which calls the repo-level helper `tools/pr_merge.py`; prit is never in that path. The two chain owners (`cortana` dogfood trees on `chain/*`, `claude-native` local trees on `worktree-*`) both arrive at this same create-PR path.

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

## Workflow

### 1. Analyze the changes

Run `git status` and `git diff HEAD` (and `git log --oneline -10` for recent commit style) to understand what's changing. First decide **where the PR content comes from**:

- **Uncommitted changes** (the default path): `git status` shows modifications or untracked files — analyze the working-tree diff.
- **Unmerged commits on the current branch**: the working tree is clean but the current branch is ahead of `origin/main` (`git log --oneline origin/main..HEAD` is non-empty). Those commits are the PR content — analyze them via `git log origin/main..HEAD` + `git diff origin/main...HEAD` instead of a working-tree diff. This is the chain-mode path — dogfood chain tails (`chain/*` in a Cortana platform worktree) and local feature chains (`worktree-*` in a Claude-native `.claude/worktrees/` worktree) both arrive here (branch already exists, commits already made, tree already clean); the PR lands the branch as-is, wrapping the whole chain as one reviewable unit.

**Chain-tail precondition — downstream stations complete.** When the content is a chain branch (either owner), confirm the scenario work is actually finished before opening the PR: if the chain carries a scenario doc or a standalone design doc, `scenario-finalize` must have already run in-chain — its products are visible on the branch (a `<architecture_dir>/changelog.md` entry crediting this chain; the origin item flipped `done` — for an `o<NNN>-*` worktree name, `python3 -m agent_runner.mechanisms.origins show O-NNN` from the repo root answers it). If neither signal is present, **stop and surface**: the chain-tail order is finalize-before-prit, and prit is never a station-skipper — direct the user to the remaining stations (`scenario-test` / `scenario-finalize`) first. The cross-chain aggregation case (aggregate finalize deliberately deferred to main after the last chain lands) and an explicit user override (e.g. abandoning a chain mid-way) are the only legitimate prit-first paths, and both are the user's stated call — never the default suggestion. **Carve-out — doc-less chains.** A chain that carries neither a scenario doc nor a standalone design doc (for example the `quick-fix` chain, which has no `scenario-finalize` station) has no scenario work to confirm: this precondition and its stop-and-surface check do not apply — land it directly through the unmerged-commits path above; there are no remaining stations to send it back to.

In either case, look at:

- **What kind of change** is this — feature, fix, refactor, docs, test, chore? The commit `type(scope): subject` and PR title both depend on this.
- **Recent commit messages** in the repo — the repo may enforce Conventional Commits (check for `tools/hooks/commit_msg.py`, a `.commitlintrc`, or just the pattern in `git log`). Match that style exactly.
- **Scope creep** — if the diff contains two unrelated changes, ask the user whether to split into two PRs before doing anything else. One PR per concern makes review and revert far easier.
- **Anything that should not be committed** — secrets (`.env`, credentials), large binaries, editor scratch files. Stop and warn the user before staging if you see any.
- **Whether this is a design-doc phase landing.** Scan the diff for any markdown file under **both** `<designs_dir>/` (the current design-doc root) and the frozen legacy root `designs/` where a phase row flips from `- [ ]` to `- [x]` (or gains a `✅` marker + `完成` / `landed` suffix). If so, this PR came from `/phase-implement` and the **mandatory checklist** flow kicks in — note it for step 3. A chain-mode PR must scan the **entire** `origin/main..HEAD` range, not just the latest commit: find every phase this PR lands (phase rows flipped to complete anywhere in the range, plus phases already marked complete inside a brand-new design doc added by the PR), then aggregate the `Mandatory checklist:` sub-bullets of every one of them, grouped by design doc → phase. Any open `- [ ]` item in **any** phase is a blocker — that phase isn't actually done; surface to the user before continuing.

### 2. Create branch + commit (and run the PR-before full gate)

- **Gate policy: prit runs the full gate once, before the PR exists — for `claude-native` / plain chains.** Dogfood chain tails (a Cortana platform worktree on a `chain/*` branch) are the exception: the platform's `land-gate` step runs the full gate inside the verdict loop after the PR exists, so prit must not run it (running both doubles a 20–40 minute gate). Everything before prit (per-phase checks, mid-work runs) is incremental — the host's declared incremental gate (`gate.incremental`; see Gate commands). Pick the gate by CI availability:
  - chain branches get it as the chain-tail full gate below (local feature chains only; dogfood chain tails defer it to `land-gate`);
  - fresh branches (the uncommitted-work path): after committing and **before pushing** — CI active → the remote PR run is the gate; CI disabled → run the host's declared full gate (`gate.full`; see Gate commands) from the repo root now: that local run is the hard gate, because the PR's hosted checks will never run. Never push an ungated branch.
- **If the content is unmerged commits already on this branch** (clean tree, ahead of `origin/main`): do nothing here — no new branch, no new commit. The branch and its commits are the deliverable. But first run the **chain-tail sync** (every chain owner) and, for `claude-native` / plain chains, the **full gate** — in that order: **never run the full gate on the pre-sync HEAD**. Only the merged HEAD is the tree that lands; a green before the sync validates a state that will never be merged. Dogfood chain tails skip the full gate here: `land-gate` runs it after the PR exists.
  1. `git fetch origin`, then `git merge origin/main` — resolve any conflicts yourself if they are mechanical (docs, import order), and stop-and-surface if a conflict needs a design decision. Absorbing main's evolution here keeps the conflicts out of GitHub's CONFLICTING state and in front of you instead.
  2. On the merged HEAD, pick the full gate by **CI availability** — state-driven, not era-driven (GitHub free minutes run out and reset monthly; never assume CI is up or down): run `gh workflow list` and check whether any workflow that triggers on PRs/pushes is `active` (`gh workflow list` shows only states — judge by the workflow's role; in cortana that is the `CI` entry, while the dispatch-only `Release` entry never runs on PRs and doesn't count either way).
     - **Dogfood chain tail** (`chain/*` in a Cortana platform worktree) → **skip the full gate**: push the merge and create the PR; the platform's `land-gate` runs the gate and the verdict loop, then the deterministic merge step merges. Do not run the full gate here.
     - **CI active** → the remote PR run is the full gate: push and create the PR; the hosted checks on the PR are the gate.
     - **CI disabled** (no active PR/push-triggered workflow, e.g. minutes exhausted — dispatch-only workflows like `Release` staying active don't keep CI alive) → run the host's declared **full gate** (`gate.full`; see Gate commands) on the merged HEAD as the **hard gate**. This local run is then the only full gate the chain ever sees; hosted checks will not appear. Per-phase green lights during the chain were fast feedback only; this run validates the accumulated post-merge state.
     - **Where to run it**: run the declared command from the repo root; environment prefixes, container tuning, and test-service provisioning belong to the declared value or the host execution surface — never edit the declared command. If the gate fails on a missing host service (e.g. an unprovisioned test database), surface it — never push ungated.
  3. Push the merge (`git push`); then proceed to step 3.
- **If on `main` / `master`**: create a new branch. Name it after the change: `feat/<short-slug>`, `fix/<short-slug>`, `docs/<short-slug>`, `refactor/<short-slug>`, etc. Use kebab-case, keep it short.
- **If already on a feature branch**: stay there.
- **Stage specific files**, not `git add -A` / `git add .` — explicit paths avoid accidentally staging secrets or scratch files.
- **Commit message** must match the repo's style. For Conventional Commits repos: first line `type(scope?): subject` ≤ 72 chars, blank line, then a body explaining why. Add the `Co-Authored-By: Claude <noreply@anthropic.com>` trailer.
- **Do not use `--no-verify`** or any flag that skips pre-commit hooks. If a hook fails, read the failure, fix the underlying issue, and re-stage.

### 3. Push and draft the PR description

- `git push -u origin <branch>`
- **Read `.github/pull_request_template.md` if it exists** — the PR body should follow the repo's template structure (Summary / Test plan, etc.).
- **Draft title + body in English.** The PR is the team-facing artifact; English is the default unless the user explicitly says otherwise. Title ≤ 70 chars. Body's Summary is 1–3 bullets on *what + why* (not a restatement of the diff). Test plan lists how the change was verified — check items that are true, add manual verification steps when the change has a UI or runtime component.
- **Do not stuff the body with padding.** If the template has placeholders like `<!-- ... -->`, drop them. Tight beats long.
- **If step 1 detected a design-doc phase landing, the PR body must include a `## Mandatory checklist` section.** This is the enforcement gate for the design ↔ phase-implement ↔ prit contract — it's what stops a phase from landing with an open commitment (a deferred item that was supposed to be picked up, a manual-verify promise, a blocking decision). Insert it between Summary and Test plan:
  ```markdown
  ## Mandatory checklist

  ### <designs_dir>/<YYYY.M>/<topic>.md

  - **P2** — no mandatory checklist items for this phase.
  - **P3**
    - [x] Resolve §10.2 (`get_session_principal` dep shape) — done in `be/app/agent/deps.py`.
    - [x] Carry forward P4's deferred ws auth branch — `be/app/agent/api/ws.py` updated.

  ### designs/2026.6/legacy-doc.md

  - **P1**
    - [x] Manual verify: Workshop ws handshake — verified locally 2026-06-30.
  ```
  Rules:
  - **Aggregate every phase this PR lands, grouped by design doc → phase** — including phases flipped in earlier chain commits, phases inside brand-new design docs the PR adds, and phases from more than one design doc. Checking only the last-landed phase defeats the gate's whole purpose.
  - Every item must be `[x]`. Any open `[ ]` in **any** phase is a blocker — **abort the PR** (do not call `gh pr create`), surface to the user, and let them decide whether to send the phase back to `/phase-implement` or accept the gap explicitly (in which case they, not you, edit the design doc to remove or rescope the item).
  - The items must match each landed phase's `Mandatory checklist:` sub-bullets in the design doc. Cross-check by reading the design-doc hunks in the diff / `origin/main..HEAD` range.
  - A phase with no `Mandatory checklist:` sub-bullets (early phases often don't) still gets its line under its doc, with `no mandatory checklist items for this phase` — presence of the grouping is what matters; the empty case is fine.
  - This check only fires when the PR actually lands a phase. PRs that aren't phase landings (standalone fixes, direct edits, design drafts with no phase flip) skip it entirely.

### 4. Show what's about to land, then keep going

Print the branch name, commit subject (one line), PR title, and the full PR body as a code block so the user can see what's being pushed as one piece. Then immediately proceed to step 5 — this skill opens the PR end-to-end without an approval pause.

### 5. Create the PR

Use `gh pr create --title "<title>" --body "$(cat <<'EOF' ... EOF)"` with a HEREDOC to preserve formatting. Capture the returned PR URL — you'll need it for the final report.

**Do not merge.** Never run `gh pr merge`, `tools/pr_merge.py`, or any merge / branch-deletion command from this skill. Merging is a human action on GitHub; on a dogfood chain tail the platform's verdict loop dispatches the deterministic merge step after its own gate passes.

### 6. Report

Tell the user, in 1–3 sentences:

- The PR URL (from `gh pr create`).
- That it is **open and not merged** — they should review and merge it on GitHub themselves.
- That after merging they should run `/chain-cleanup` to sync main and clean up the branch / worktree (for a dogfood chain the platform owns teardown and the helper-free cleanup path does not apply).

Do not pad this with a restatement of what just happened.

## When NOT to use this skill

- **The user wants the work merged right now.** That is a separate, human decision; this skill stops at the PR. (On a dogfood chain the platform's verdict loop merges after the gate passes — never the agent.)
- **The user wants a draft PR.** Use `gh pr create --draft` directly.
- **The change is a hotfix that needs to bypass CI.** This skill runs the gate by design; a hotfix flow is different.
- **The user is mid-debugging and the changes are not yet in a finished state.** This skill is for *done* work.

## Common pitfalls

- **Don't stage secrets.** If you see `.env`, `*.pem`, `credentials.json`, or anything that looks like a token, stop and ask before staging.
- **Don't split work that shouldn't be split.** "One PR per concern" is the rule, but if the user's change is genuinely one thing (even if it touches many files), keep it as one PR.
- **Don't merge, don't delete branches, don't tear down worktrees.** The merge helper (`tools/pr_merge.py`) is the chain-tail deterministic merge step's path; the `prit` skill never calls it. Teardown after a human merge belongs to `chain-cleanup` (or, on a dogfood chain, to the platform's post-session hook).
- **Don't open a phase landing without the `## Mandatory checklist` section.** If the PR lands any design-doc phase (under `<designs_dir>/` or legacy `designs/`), the PR body must include the section with every phase's items ticked — **all** phases the PR lands, not just the latest one. This is the only automated gate stopping a phase from shipping with an open commitment (a deferred item, an unresolved decision, an unverified manual check). Skipping it recreates exactly the silent-regression pattern that `admin-assistant-management-implementation-deviations.md` §8 documents.
- **Don't land a chain that still has stations to run.** Chain-mode prit is the tail of the chain, not a station skipper — if `scenario-finalize` hasn't run (no `<architecture_dir>/changelog.md` entry crediting this chain, the origin item still open), stop and send the work back to the remaining stations first. The cross-chain aggregation exception and an explicit user override are the only prit-first paths. A doc-less chain (`quick-fix`: neither a scenario doc nor a standalone design doc, no `scenario-finalize` station) is not a station skipper — this rule does not apply and it lands directly.
- **Don't treat worktree shape as anything.** Both chain owners arrive at the same create-PR path; worktree lifecycle (exit / teardown) is not prit's business any more — it lives in `chain-cleanup`.
