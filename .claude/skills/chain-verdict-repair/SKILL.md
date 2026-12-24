---
name: chain-verdict-repair
description: Use this skill as the chain-tail land-merge **repair step** — the platform dispatches it after an external verdict failed (merge conflict, a stale merge baseline, failing host checks, a review requesting changes, or a failed local verification). It reads the structured verdict facts, fixes the change request on the current branch, pushes, and ends the turn so the closing step re-takes the verdict. It never creates or merges the change request — `prit` opens the PR, and on a dogfood tail the platform dispatches the deterministic merge step.
---

# chain-verdict-repair — fix a failed change-request verdict

The platform runs this step only when the chain tail declares it (`repair_verdict: true`) and the last verdict was a failure. The repair step's job is narrow and one-directional:

**read the verdict facts → fix the change request on the current branch → push → end the turn.**

After the turn ends, the workflow's back-edge re-dispatches the closing (`verify_merge: true`) step, which re-takes the verdict. You do not decide whether the chain lands — the next verdict does.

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

## Where the verdict facts live

The platform injects the facts into **this step's first-turn prompt** as a fixed section:

```markdown
## Verdict facts (platform-injected)
The platform dispatched this repair step because the change-request verdict failed.
These facts are authoritative; do not re-derive them.

```json
{ ... }
```
```

The payload contains the verdict snapshot (`state`, `checked_at`, `mergeable_state`,
`failed_checks[]`, `reviews[]`, `sources[]`, and — when a merge step is declared — the
baseline facts `baseline_fresh` / `base_sha`) **plus** the wait context you need to act:
`change_request_url`, `change_request_number`, `repository_display_name`, `provider`,
`push_reason`, `retry_count` / `retry_limit`, and `local_verification`
(`status` / `exit_code` / `summary`). A `baseline_drift` verdict additionally carries
`gate_baseline` (`sha` / `checked_at` — the last target-branch tip proven contained in the
gate-verified head), `target_tip` (the tip read in the drifting check), and `drift_round`
(how many drift repairs have already run). Use them instead of guessing which tip to
re-sync with. Do not guess the change request from the branch if the facts are present.

Two additional faces exist but are **not** your first-turn input:

- `NodeExecution.input.verdict` is the machine-readable audit shape; you cannot read it
  from a tool — treat it as the same JSON shown in the prompt.
- A SYSTEM message in the session store carries the same JSON for the UI / later turns.

If the `## Verdict facts` section is missing, do **not** fabricate a failure cause and do
not burn the turn re-deriving it: end the turn with a summary explaining the facts were
absent. The next verdict will re-dispatch with the facts.

`verdict.state` is one of:

| `state` | What failed | What to fix |
| --- | --- | --- |
| `conflict` | The change request cannot merge (conflict with the target branch) | Rebase / merge the target branch into the current branch, resolve conflicts, push. |
| `baseline_drift` | The target branch advanced past the head the gate verified, so a merge would land a tree no gate run has verified (whether or not it is text-mergeable) | Merge the target branch into the current branch (`git fetch origin` → `git merge origin/<base>`), resolve conflicts, push. If the merge conflicts, end the turn without pushing — the next verdict reports `conflict` under the row above. |
| `checks_failed` | One or more host checks failed | Read `failed_checks[].name` / `url` / `summary`, reproduce the failure locally, fix it, push. |
| `review_changes_requested` | A reviewer requested changes | Read the latest review body per author in `reviews[]`, address the feedback, push. |
| `local_verification_failed` | The platform's local verification command failed | Read the verification summary, fix the failure, push. |
| `local_verification_unavailable` | The platform could not run the declared verification command | This is an environment problem, not a code problem — do not fabricate a fix. End the turn and report the unavailability; the next verdict will surface it. |

`sources[]` tells you which verdict sources were actually read (`checks` / `reviews` /
`baseline`, and `*_unavailable` when a source could not be read) — do not assume an absent
source is "clean".

## Workflow

1. **Read the verdict.** Use the `## Verdict facts (platform-injected)` section of this turn's prompt. If it is missing, end the turn without changes — the platform will re-take the verdict.
2. **Fix on the current branch.** Work inside the chain worktree on the branch the change request already points at. Address the failure named by `verdict.state` using the facts (failed check names/URLs/summaries, review bodies, the conflict, or the `target_tip` to re-sync with). Do not switch to a different change request, do not create a new one, do not open a PR.
3. **Push the fix to the same branch.** Pushing updates the existing change request in place; the hosted checks re-run against the new head commit.
4. **Submit a one-line summary, then end the turn.** The step's result schema requires `summary` — call `submit_result` with `summary` (what you fixed, or why you could not fix it). Do not call any merge action. Do not claim the change request is merged. The closing step re-takes the verdict and decides the next disposition (land / repair again / needs a human / non-success terminal).

## Boundaries

- **Never merge the change request and never create one.** The platform never merges on its own and never presents a pushed repair as merged; you must keep the same stance. (Merging the *target branch into the current branch* — the `baseline_drift` repair above — is expected; merging the change request itself is not.)
- **Never fabricate a verdict.** If the facts are missing or the failure is environmental (`local_verification_unavailable`), say so and end the turn — a bogus "fixed" turn only burns the repair budget.
- **Design-level review feedback you cannot satisfy** (for example, a request that needs a human decision): end the turn anyway and explain why. The next verdict will still fail; the loop will either try another repair or stop honestly when the budget is exhausted.
- **Stay on the current change request.** The verdict names the URL/number; the repair is about that entity, not a replacement.
- **Do not re-run the full local gate.** After you push, the closing step re-takes the verdict and the platform runs the declared full verification (`verify_command`) itself on the new head. Reproduce only the failure named by the verdict facts and verify the affected subset (the failing test modules, or the incremental gate `gate.incremental`; see Gate commands); do not run the full gate (`gate.full`) / full `verify_command` — it duplicates the platform's authoritative run and delays the chain. A merge conflict or `baseline_drift` repair needs no local gate at all.
