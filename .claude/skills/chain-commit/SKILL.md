---
name: chain-commit
description: Use this skill when a work unit on the chain rhythm needs to be committed to its chain branch and pushed — no PR is created. Two entry contexts — a dogfood chain station's land step (Cortana-owned worktree on a `chain/*` branch), or a local feature-chain session living in a Claude-native worktree (`.claude/worktrees/` on a `worktree-*` branch). Trigger on phrases like "chain-commit", "commit to the chain branch", "land this station to the chain branch", "commit this phase to the chain branch", or "commit this work unit to the chain branch". One-off quick fixes that never adopted the chain rhythm go straight to `cortana/prit` instead — this skill never creates or merges PRs.
---

# chain-commit — commit chain work units (the chain rhythm's commit-only step)

This skill lands a work unit by committing it to the branch its chain lives on and pushing — nothing more. The name means "the chain rhythm's commit-only step", **not** a branch-prefix contract: two owners run chains today and their branch conventions deliberately differ — Cortana dogfood chains on `chain/*`, Claude Code local feature chains on Claude-native `worktree-*` (owner classification below). It exists because units land mid-chain, where creating a PR per unit would fragment the chain into pieces; the chain is one reviewable unit, and only its tail turns the branch into a single PR. `cortana/prit` is deliberately not reused here: prit's trigger semantics are "land all the way" (branch → PR → merge), and a commit-only companion keeps both skills' trigger surfaces clean.

## Workflow

### 1. Classify the owner, then resolve the branch

Branch resolution is owner-aware. Walk the classification in order — first match wins. A `chain/*` checkout or a linked-worktree shape alone is never ownership proof.

1. **`cortana`** — the session is explicitly inside a Cortana workflow station (a station land prompt, or equivalent station framing). Resolve the branch from the worktree's checked-out branch — the platform pinned it before the session started; take it **verbatim** (`git branch --show-current`), never infer, guess, or synthesize. The resolved name **must start with `chain/`**, otherwise stop and fail — the prefix is what makes abandoned-chain residue scannable (`git branch --list 'chain/*'`) and identifies branch occupancy mid-chain.
2. **`claude-native`** — the session lives in a linked git worktree (`git rev-parse --git-dir` ≠ `git rev-parse --git-common-dir`) rooted under the main checkout's `.claude/worktrees/` with a `worktree-*` branch checked out. Use that checked-out branch **as-is**: never check out a different branch, never rename it to `chain/*`, never synthesize a `chain/` name. Claude Code created this tree and owns its branch lifecycle — renaming severs the native resume/exit bookkeeping. Any *other* worktree shape is not this owner.
3. **`plain-or-foreign`** — everything else: a plain session (main checkout or ordinary branch), or a linked worktree that matches neither owner above. **Stop and fail**: quick fixes belong to `cortana/prit`; a worktree of unknown origin must be clarified by the user before anything is committed from it — do not adopt it into the chain rhythm, and never delete it. A plain session has nothing to resolve a branch from — failing loudly beats committing to a made-up branch that splits the chain's history.

### 2. Align the working tree with the branch (cortana stations only)

Run `git fetch origin` first, then branch into one of three cases — this realignment logic exists for the station flow, where the session's workspace may have drifted:

- **The branch does not exist locally** (first station of the chain) → `git checkout -b <branch> origin/main`. Base the new branch on the freshly fetched remote main, not the local main — the local main may be stale.
- **The branch exists but you are not on it** (the workspace was switched away mid-chain — e.g. the user did manual work on another branch) → `git checkout <branch>`. This is the designed self-heal. Uncommitted changes that do not conflict ride along with the checkout — that is usually exactly this station's output waiting to be committed. If checkout is **refused** (uncommitted changes conflict with the target branch), stop and fail for human intervention — do not stash, force, or discard anything.
- **Already on it** → continue.

In a per-chain platform worktree (chain-worktree-isolation P1+) the third case is the norm — the platform has already created the chain branch and checked it out before the session started, and the "switched away mid-chain" self-heal effectively disappears (a worktree pins its branch).

**Claude-native sessions skip this step entirely.** A Claude-native worktree pins its `worktree-*` branch for the whole feature; checking anything out or renaming would break the native lifecycle. Step 1 already resolved the branch to "the current checkout, as-is".

### 3. Commit

- **Stage explicit paths**, never `git add -A` / `git add .` — explicit paths avoid sweeping in secrets or scratch files.
- **Conventional Commits message** matching the repo's hook-enforced style. Carrying the station or feature identity in the scope (e.g. `docs(o198-analyze): ...`) makes the chain-tail PR easier to review commit-by-commit — recommended, not enforced.
- **Never `--no-verify`.** The pre-commit ruff / eslint hooks are the unit's lightweight quality gate; if a hook fails, fix the issue and re-stage.
- **No changes to commit** → skip the commit entirely (idempotent re-run) and proceed to the push step. Do not fabricate an empty commit.

### 4. Push

`git push -u origin <branch>`. Every unit pushes: the remote branch is the chain's live backup, and the chain-tail PR will consume these commits directly. This holds for both owners — a Claude-native chain pushes its `worktree-*` branch just the same.

### 5. Report

Report the branch name and the commit sha. For dogfood stations the sha flows into the station's `submit_result` payload (`{commit_sha}`), so end the reply with both clearly labeled, e.g.:

```
branch: chain/o198-chat-visibility
commit: 3f2a1bc
```

A Claude-native (local feature-chain) session just reports branch + sha inline. On an idempotent no-change run, report the branch with the existing HEAD sha.

## When NOT to use this skill

- **One-off quick fixes (work not on the chain rhythm).** The carve-out is about *rhythm*, not session kind: if the work never adopted the chain mode — a quick fix in the main checkout, a plain `feat/*` branch — landing it is `cortana/prit`'s job (or a plain commit if they say so). This skill never creates or merges PRs.
- **Chain-tail landing.** The tail's merge step (existing branch + commits + clean tree → one PR → merge) is `cortana/prit`'s job, not this skill's — true for dogfood finalize stations and local feature chains alike.
- **Abandoned-chain cleanup.** Deleting a leftover branch after a chain is terminated is a manual ops decision (for Claude-native trees, Claude Code's own exit flow owns it) — do not delete branches from this skill.

## Common pitfalls

- **Don't create a PR.** This skill commits and pushes, full stop. PR creation and merge live at the chain tail.
- **Don't guess the branch name.** The only legitimate sources are a Cortana station worktree's pinned `chain/*` checkout and a Claude-native worktree's checked-out `worktree-*` branch. Anything else fails loudly — committing to a made-up branch splits the chain's history.
- **Don't rename or re-branch a Claude-native worktree.** The `worktree-*` name looks off-convention next to `chain/*`, but Claude Code created the tree and tracks the branch — renaming severs the native resume/exit lifecycle. The per-owner branch split is a design decision, not a defect to fix.
- **Don't let a foreign worktree in.** A linked worktree that is neither a Cortana platform tree nor under `.claude/worktrees/` has an owner you cannot vouch for — fail loud and hand the decision to the user.
- **Don't skip the commit because "the next unit will see the files anyway".** The whole contract is that each unit lands with a clean, committed tree — that is what makes mid-chain handoffs lossless.
- **Don't treat a refused checkout as something to force through.** Stashing or discarding changes to complete the checkout can destroy the user's in-progress manual work — stop and ask.
- **Don't rebase or merge main into the branch from here.** Absorbing main's evolution is the chain-tail merge step's concern; mid-chain units stay on the branch as-is.
