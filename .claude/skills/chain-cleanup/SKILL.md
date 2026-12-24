---
name: chain-cleanup
description: Use this skill after a human has merged a PR, to sync main and clean up the branch and (for a Claude-native chain) the worktree. Trigger on phrases like "chain-cleanup", "clean up after the merge", "the PR is merged, tidy up", or right after `/prit` opened a PR and someone merged it. It never creates, pushes to, or merges a PR — merging is a human decision; this skill only does the deterministic cleanup afterwards.
---

# chain-cleanup — clean up after a human-merged PR

`/prit` opens a PR and stops. Once a human has reviewed and merged it on GitHub, this skill runs the deterministic cleanup: verify the merge, sync `main`, and remove the branch / worktree by **ownership** — never by worktree shape alone. It never merges, never pushes new commits, and never touches a tree whose owner it cannot vouch for.

## 1. Confirm the PR is actually merged

Run `gh pr view <branch-or-number> --json state,mergeCommit` (or `gh pr list --head <branch> --state merged --json number,url`). If the PR is not `MERGED`, **stop** and tell the user to merge it first — cleaning up an unmerged branch deletes work that never landed.

## 2. Classify the checkout (ownership, never worktree shape)

Walk in order — first match wins. A linked-worktree shape or a branch prefix alone is never ownership proof.

- **`cortana`** — a Cortana platform worktree (`<project>/worktrees/<chain_id>/source`) on a `chain/*` branch, or a session explicitly inside a Cortana station.
- **`claude-native`** — a linked git worktree (git-dir ≠ git-common-dir) rooted under the main checkout's `.claude/worktrees/` with a `worktree-*` branch checked out (created by Claude Code's `EnterWorktree`).
- **`plain`** — the main checkout or an ordinary feature branch.
- **`foreign`** — any other linked worktree.

## 3. Dispatch by owner

| owner | action |
| --- | --- |
| `claude-native` | Resolve the main checkout's root (`git worktree list`). If it sits on a clean `main`: run `git -C <main-checkout> pull --ff-only` **before** calling `ExitWorktree` — its new-commits check compares the chain branch against the **local** `main` ref only (it knows nothing of `origin/main` or PR merges), so without this sync every PR-merged chain tail false-positives. This guarded ff-only pull is the **one sanctioned** Git operation on the main checkout from inside the native tree — `git worktree remove`, branch deletion, and any other redirect stay forbidden (Claude Code created the tree and owns its lifecycle). Then call `ExitWorktree` and let Claude Code run its built-in changed/untracked/new-commits check and present the keep/remove decision. If the main checkout is dirty or off `main`, skip the pre-exit pull and expect the refusal path. If `ExitWorktree` fails or is unavailable, **fail loud** — keep the directory and branch exactly as they are; never degrade to a forced Git deletion. Once the exit completes and the session is back in the main checkout on a clean `main`, run `git pull --ff-only` as a no-op catch-all. |
| `plain` | `git checkout main`, then `git pull --ff-only`, then delete the local branch (`git branch -d <branch>`) and the remote branch (`git push origin --delete <branch>`). Delete only after the merged-state check in step 1. |
| `cortana` | **Refuse — the platform owns teardown.** For a platform tree: never call `ExitWorktree`, never delete the source. Its teardown is fully platform-owned: once the finalize session ends, the platform's post-session hook tears the terminal chain's worktree down (best-effort remove + local chain branch; residue falls to terminate / prune). Report the merge result and return; do not issue teardown commands of any kind. |
| `foreign` | **Foreign → report only.** Do not remove, do not exit, do not print deletion commands for a tree whose owner you cannot vouch for — hand it back to its creator. |

## 3a. Verify the gate-record write-through (claude-native only)

Before the pre-exit pull / `ExitWorktree`, confirm `main` can read this worktree's verification record (zero-fallback design §5.7 / K9). Gate records are written through to `<git common dir>/cortana-gate-cache/records/` on every round, so teardown needs **no explicit write-back** — this step is a read-only idempotence check:

- read `.cortana/state/gate-checkpoint.json` inside the worktree (a gitignored per-worktree pointer map: group → `{tree, at}`). A missing or corrupt index is the normal "never verified here" state, not an error;
- for each pointer, check `<git common dir>/cortana-gate-cache/records/<tree>.json` exists and carries a `groups.<name>` entry;
- if a pointed record is missing, print one warning line naming the group and tree and **continue**.

Warn only: never block the teardown, never re-write records, never degrade to a forced Git deletion.

## 4. Report

Tell the user, in 1–3 sentences: the PR's merged state, that `main` is synced, and what was cleaned up — for `claude-native` state the exit outcome (torn down via `ExitWorktree`, or retained if the user chose keep); for `cortana` state that teardown is left to the platform; for `foreign` state that nothing was touched. Do not pad.

## Boundaries and pitfalls

- **Never merge, never push.** If step 1 shows the PR open, stop — do not merge it yourself. Merging is the human's call (or, on a dogfood chain, the platform verdict loop's).
- **No tool calls after the session's own source tree is gone.** If the worktree hosting this session is deleted from under it **outside an orchestrated exit**, do not issue any further filesystem or shell tool calls — a subshell `cd` cannot rescue a session whose cwd no longer exists. `ExitWorktree` is the exception by construction — it migrates the session back to the main checkout before any removal.
- **Teardown authority comes from ownership, never by worktree shape.** A linked worktree only routes you into the native path; a `chain/*` prefix on a tree nobody proved platform-owned is still foreign until classified.
- **A dirty main checkout is not an error to force through.** Skip the pull, expect `ExitWorktree`'s refusal path, and let the user decide.
