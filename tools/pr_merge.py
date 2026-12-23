#!/usr/bin/env python3
"""GitHub PR merge helper used by the chain-tail deterministic merge step
(`workspace.command.run`).

This is the repo-level single implementation of the merge helper: do not copy
it back into a skill directory or add a second copy elsewhere (2026-09-16,
PR #878 — two copies drifted, the repo copy's REST mergeable-mapping bug
stalled a merge after CI had gone green).

Usage:

  python3 tools/pr_merge.py [--interval N] [--timeout N]

Drives a "green-light merge" end to end:

  1. Match the current local branch to an OPEN PR on GitHub (abort if none).
  2. Poll CI checks until every check has completed.
     - Any failing check (FAILURE / CANCELLED / TIMED_OUT / ...) -> exit immediately.
     - All SUCCESS / NEUTRAL / SKIPPED -> proceed.
     - No active workflow triggers on push/pull_request (minutes exhausted,
       `gh workflow disable`; dispatch/schedule-only workflows may stay
       active) -> skip the remote gate with a loud log; the caller's local
       full gate (check_all) is then the merge gate.
  3. Confirm `mergeable` (briefly UNKNOWN right after push; CONFLICTING aborts).
  4. Re-check baseline freshness immediately before the merge write: the PR
     head must contain the target branch's current tip (`merge_base_commit ==
     base` via compare). Drifted or unreadable -> refuse (non-zero exit is
     data for the caller).
  5. Plain checkout: check out main, `gh pr merge --merge --delete-branch`,
     `git pull --ff-only`, best-effort local branch cleanup.
     Linked worktree (chain tails): main is permanently held by the main
     checkout, so checkout/pull/local-delete are impossible — merge without
     `--delete-branch`, delete the remote branch via `git push`, and leave
     main-sync + local cleanup to the caller.

Merge method is fixed to `--merge` (merge commit) to match repo history.

GraphQL -> REST fallback: inside managed containers the PAT often lacks
Checks:read, and `gh pr view` GraphQL queries (statusCheckRollup / mergeable)
fail with "Resource not accessible by personal access token". On that error
this script switches to REST for the rest of the run (checks via
actions/runs?head_sha=, mergeable via pulls/{n}). REST `mergeable` is a bool
plus `mergeable_state` ("dirty" = conflict), not the GraphQL three-value
string — mapping it wrong crashed an earlier copy of this helper with
AttributeError after CI had already gone green (PR #878, 2026-09-16).

Baseline freshness (2026-12): `mergeable` is a textual verdict, so a target
branch that advanced while CI was polling still reads MERGEABLE even though
the merge tree now contains commits no gate has verified. Immediately before
`gh pr merge` the helper re-reads `pulls/{n}` and requires the compare
`merge_base_commit == base`; anything but proven containment (including a
failed read) refuses the merge. The same rule lives on the platform side
(`be/app/shared/code_host` `is_ancestor`), where it gates the merge handoff.
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path

# CI check conclusions that count as "passing":
# - SUCCESS: the normal pass
# - NEUTRAL: e.g. success() not called, or skipped via set-output; does not block merge
# - SKIPPED: a job whose `if` condition was not met; does not block merge
# Any other conclusion (FAILURE / TIMED_OUT / CANCELLED / ACTION_REQUIRED /
# STARTUP_FAILURE / STALE) is treated as a failure and aborts immediately.
_OK_CONCLUSIONS = {"SUCCESS", "NEUTRAL", "SKIPPED"}

# Hard per-command timeout (seconds). gh / git network calls block forever when
# a proxied HTTPS or SSH connection stalls half-open (symptom: the PR is already
# merged on GitHub but the script never exits). Without a per-call cap, the CI
# polling deadline is only checked between calls — one hung `gh` call breaks it.
_CMD_TIMEOUT_S = 120

# When the PAT lacks Checks:read, `gh pr view --json statusCheckRollup` /
# `--json mergeable` (GraphQL) fail with "Resource not accessible by personal
# access token". First hit flips the fallback flag; the rest of this run
# (one-shot CLI = one merge) queries REST exclusively: checks via
# actions/runs?head_sha=, mergeable + head SHA via pulls/{n}. On hosts where
# the PAT has normal permissions the flag never flips — zero behavior change.
_PERMISSION_ERROR_MARKER = "Resource not accessible by personal access token"
_REST_FALLBACK = False
_REST_REPO_SLUG: str | None = None


def _log(msg: str) -> None:
    print(f"[pr_merge] {msg}", file=sys.stderr, flush=True)


def _fail(msg: str) -> int:
    _log(f"ERROR: {msg}")
    return 1


def _run(
    cmd: Sequence[str],
    *,
    check: bool = True,
    capture: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run a subprocess.

    check=True (default) raises CalledProcessError on non-zero exit; callers
    wrap it in try/except and convert to _fail. capture=False lets stdout/stderr
    flow to the terminal so the user sees gh / git output in real time.
    Timing out (after _CMD_TIMEOUT_S) raises subprocess.TimeoutExpired, caught
    once in main() and converted to a _fail exit.
    """
    _log(f"$ {' '.join(cmd)}")
    return subprocess.run(
        list(cmd),
        capture_output=capture,
        text=True,
        check=check,
        timeout=_CMD_TIMEOUT_S,
    )


def _check_gh_authed() -> int | None:
    try:
        _run(["gh", "auth", "status"])
    except FileNotFoundError:
        return _fail("`gh` CLI is not installed. See https://cli.github.com/.")
    except subprocess.CalledProcessError:
        return _fail("`gh` is not authenticated. Run `gh auth login` first.")
    return None


def _current_branch() -> str:
    result = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture=True)
    return result.stdout.strip()


def _find_open_pr(branch: str) -> dict | None:
    """Find the OPEN PR whose head is `branch`. Usually at most one exists."""
    result = _run(
        [
            "gh",
            "pr",
            "list",
            "--head",
            branch,
            "--state",
            "open",
            "--json",
            "number,title,url",
            "--limit",
            "5",
        ],
        capture=True,
    )
    prs = json.loads(result.stdout)
    return prs[0] if prs else None


def _gh_api(path: str) -> dict:
    """GET one REST path via gh api; non-2xx raises through _run."""
    result = _run(["gh", "api", path], capture=True)
    return json.loads(result.stdout)


def _rest_repo_slug() -> str:
    """REST queries need an explicit owner/repo slug.

    `gh repo view` is a repo-metadata query (nameWithOwner) that does not touch
    checks permissions, so it works under the managed PAT; cached per run
    (one merge queries it at most once).
    """
    global _REST_REPO_SLUG
    if _REST_REPO_SLUG is None:
        result = _run(
            ["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"],
            capture=True,
        )
        _REST_REPO_SLUG = result.stdout.strip()
    return _REST_REPO_SLUG


def _activate_rest_fallback() -> None:
    global _REST_FALLBACK
    if not _REST_FALLBACK:
        _REST_FALLBACK = True
        _log("GraphQL query denied (PAT lacks Checks:read) — switching to REST for this run.")


def _get_pr_checks(pr_number: int) -> list[dict]:
    """Fetch the PR's CI checks. gh flattens statusCheckRollup into a 1-D array.

    On a GraphQL permission failure (PAT lacks Checks:read), flip the fallback
    flag and serve this query (and all later ones) from REST.
    """
    if _REST_FALLBACK:
        return _get_pr_checks_rest(pr_number)
    try:
        result = _run(
            ["gh", "pr", "view", str(pr_number), "--json", "statusCheckRollup"],
            capture=True,
        )
    except subprocess.CalledProcessError as e:
        if _PERMISSION_ERROR_MARKER in (e.stderr or ""):
            _activate_rest_fallback()
            return _get_pr_checks_rest(pr_number)
        raise
    return json.loads(result.stdout).get("statusCheckRollup", []) or []


def _get_pr_checks_rest(pr_number: int) -> list[dict]:
    """Checks via REST: actions/runs?head_sha=<PR's current head SHA>.

    workflow_runs map onto the rollup shape (REST's lower_snake constants vs
    GraphQL's UPPER_SNAKE: timed_out→TIMED_OUT, action_required→
    ACTION_REQUIRED, ...), so verdicts reuse _evaluate_checks. Empty runs and
    an empty rollup share the same grace semantics. The head SHA is looked up
    fresh each poll instead of cached: statusCheckRollup semantics follow the
    PR's current head, so a push during polling must be picked up.
    """
    slug = _rest_repo_slug()
    head_sha = _gh_api(f"repos/{slug}/pulls/{pr_number}").get("head", {}).get("sha", "")
    if not head_sha:
        raise RuntimeError(
            f"PR #{pr_number} pulls response is missing head.sha; REST checks lookup aborted."
        )
    runs = (
        _gh_api(f"repos/{slug}/actions/runs?head_sha={head_sha}").get("workflow_runs")
        or []
    )
    return [
        {
            "name": run.get("name") or str(run.get("id", "?")),
            "status": (run.get("status") or "").upper(),
            "conclusion": (run.get("conclusion") or "").upper() or None,
        }
        for run in runs
    ]


def _evaluate_checks(rollup: list[dict]) -> tuple[str, str | None]:
    """Classify CI status (rollup must be non-empty — the empty case is
    handled by the registration grace in _wait_ci_ready).

    Returns one of:
        ("pass", None)       - every check completed with an allowed conclusion
        ("fail", reason)     - a check failed; the caller should abort
        ("pending", reason)  - a check is still running; keep polling
    """
    for check in rollup:
        name = check.get("name", "?")
        status = check.get("status")
        conclusion = check.get("conclusion")
        if status != "COMPLETED":
            return ("pending", f"{name} (status={status})")
        if conclusion not in _OK_CONCLUSIONS:
            return ("fail", f"{name} (conclusion={conclusion})")
    return ("pass", None)


# After a PR is created or pushed to, the workflow needs a few seconds before
# its check runs show up in statusCheckRollup. Until then the rollup is empty —
# which must NOT count as a pass: a repo whose workflow runs on every PR (no
# path filters) can only have an empty rollup while checks are still being
# registered, or because the workflow never ran (broken/renamed file). Many
# repos using this skill have no branch protection (private repos need GitHub
# Pro), which makes this script the sole merge gate. Wait out the grace
# period; still empty afterwards -> fail, never merge silently.
_CHECK_REGISTRATION_GRACE_S = 90


# Workflow `on:` events that attach check runs to a PR (or its head branch)
# without human action. A workflow triggered only by workflow_dispatch /
# schedule / workflow_run / ... never produces PR checks on its own, so an
# active dispatch-only workflow (e.g. a release pipeline) must not keep the
# remote gate armed while the PR-triggered CI sits disabled — the exact combo
# this repo lives in for days after free minutes run out.
_CI_TRIGGER_EVENTS = {"push", "pull_request", "pull_request_target"}


def _locate_on_key(lines: list[str]) -> tuple[int, int] | None:
    """Top-level `on:` line index + indent, or None when absent."""
    top_indent: int | None = None
    for i, raw in enumerate(lines):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if top_indent is None:
            top_indent = indent
        if indent == top_indent and stripped.startswith("on:"):
            return i, indent
    return None


def _parse_inline_events(inline: str) -> set[str] | None:
    """The value after `on:` on the same line: list / scalar / refuse flow map."""
    if inline.startswith("[") and inline.endswith("]"):
        events = {t.strip().strip("'\"").lower() for t in inline[1:-1].split(",")}
        events.discard("")
        return events or None
    if inline.startswith("{"):
        return None  # flow mapping: split unreliable — stay conservative
    token = inline.split("#", 1)[0].strip().strip("'\"")
    return {token.lower()} if token else None


def _parse_block_events(lines: list[str], on_idx: int, on_indent: int) -> set[str] | None:
    """Child keys of a block `on:` mapping (deeper lines are a child's filters)."""
    events: set[str] = set()
    child_indent: int | None = None
    for raw in lines[on_idx + 1 :]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent <= on_indent:
            break  # next top-level key (jobs:, ...) — the `on:` block is done
        if child_indent is None:
            child_indent = indent
        if indent != child_indent:
            continue
        key = stripped.split(":", 1)[0].strip().strip("'\"")
        if not key or any(c in key for c in " {}[],"):
            return None
        events.add(key.lower())
    return events or None


def _parse_on_events(workflow_text: str) -> set[str] | None:
    """Top-level `on:` event names of a workflow file; None when unparsable.

    Minimal indentation scan instead of a YAML dependency (the helper runs in
    the managed container's stock interpreter): `on:` may be a scalar (`on: push`), an inline
    list (`on: [push, pull_request]`), or a block mapping whose child keys
    are the events (deeper lines are a child's filters and are skipped).
    None — not an empty set — means "could not read it"; the caller treats
    an unparsable active workflow as possibly CI-bearing (fail-safe).
    """
    lines = workflow_text.splitlines()
    located = _locate_on_key(lines)
    if located is None:
        return None
    on_idx, on_indent = located
    inline = lines[on_idx].strip()[len("on:") :].strip()
    if inline:
        return _parse_inline_events(inline)
    return _parse_block_events(lines, on_idx, on_indent)


def _workflow_triggers(path: str) -> set[str] | None:
    """Fetch one workflow file (contents API) and return its `on:` events.

    None on any fetch/decode/parse failure — never an empty set: an active
    workflow we cannot read must count as possibly CI-bearing.
    """
    if not path:
        return None
    try:
        data = _gh_api(f"repos/{_rest_repo_slug()}/contents/{path}")
        if data.get("encoding") != "base64" or not data.get("content"):
            return None
        text = base64.b64decode(data["content"]).decode("utf-8", "replace")
    except (subprocess.CalledProcessError, json.JSONDecodeError, RuntimeError, ValueError):
        return None
    return _parse_on_events(text)


def _ci_workflows_disabled() -> bool | None:
    """Whether any workflow able to produce PR checks is active.

    True  -> no active workflow triggers on push / pull_request(*) — the
             events that attach check runs to a PR without human action —
             so CI can never produce checks for this PR and the remote gate
             is knowingly skipped (GitHub free minutes run out
             periodically; the disable/re-enable cycle must not require
             editing this script). Dispatch/schedule-only workflows staying
             active (e.g. a release pipeline) do not keep the gate armed.
    False -> an active push/pull_request workflow exists: CI should produce
             checks.
    None  -> no workflows defined, or a lookup/parse failed: unknown.
             Callers keep the fail-safe path (empty rollup past grace ->
             abort); an unparsable active workflow counts as possibly
             CI-bearing — never a silent exemption.
    """
    try:
        data = _gh_api(f"repos/{_rest_repo_slug()}/actions/workflows")
    except (subprocess.CalledProcessError, json.JSONDecodeError, RuntimeError, ValueError):
        return None
    workflows = data.get("workflows") or []
    if not workflows:
        return None
    for w in workflows:
        if w.get("state") != "active":
            continue
        triggers = _workflow_triggers(w.get("path") or "")
        if triggers is None:
            return None
        if triggers & _CI_TRIGGER_EVENTS:
            return False
    return True


def _wait_ci_ready(pr_number: int, interval_s: int, timeout_s: int) -> int | None:
    """Poll until every CI check completes and passes. Fail fast on any failure."""
    if _ci_workflows_disabled() is True:
        _log(
            f"PR #{pr_number}: no active workflow can trigger on PRs/pushes — "
            "skipping the remote CI gate (merging without CI). The caller's local "
            "full gate is the merge gate. Re-enable with `gh workflow enable` "
            "when the quota resets."
        )
        return None
    _log(f"Waiting for PR #{pr_number} CI to finish (poll {interval_s}s, timeout {timeout_s}s)...")
    deadline = time.time() + timeout_s
    empty_since: float | None = None
    while time.time() < deadline:
        rollup = _get_pr_checks(pr_number)
        if not rollup:
            if empty_since is None:
                empty_since = time.time()
            if time.time() - empty_since > _CHECK_REGISTRATION_GRACE_S:
                return _fail(
                    f"PR #{pr_number} has no CI checks at all (none registered within "
                    f"{_CHECK_REGISTRATION_GRACE_S}s grace) — did the workflow trigger? "
                    "Check .github/workflows/."
                )
            _log(f"  ...checks not registered yet (within grace), retrying in {interval_s}s")
            time.sleep(interval_s)
            continue
        state, reason = _evaluate_checks(rollup)
        if state == "pass":
            _log(f"PR #{pr_number} all CI checks passed.")
            return None
        if state == "fail":
            return _fail(f"PR #{pr_number} CI failed: {reason}. Fix it on GitHub and retry.")
        _log(f"  ...still running: {reason} (retrying in {interval_s}s)")
        time.sleep(interval_s)
    return _fail(f"PR #{pr_number} CI timed out after {timeout_s}s.")


def _get_pr_mergeable(pr_number: int) -> str:
    """Return mergeable state: MERGEABLE / CONFLICTING / UNKNOWN (or null)."""
    if _REST_FALLBACK:
        return _get_pr_mergeable_rest(pr_number)
    try:
        result = _run(
            ["gh", "pr", "view", str(pr_number), "--json", "mergeable"],
            capture=True,
        )
    except subprocess.CalledProcessError as e:
        if _PERMISSION_ERROR_MARKER in (e.stderr or ""):
            _activate_rest_fallback()
            return _get_pr_mergeable_rest(pr_number)
        raise
    return json.loads(result.stdout).get("mergeable") or "UNKNOWN"


def _get_pr_mergeable_rest(pr_number: int) -> str:
    """Mergeable via REST: pulls/{n}.

    REST semantics differ from GraphQL: `mergeable` is a bool (null = still
    computing) and the conflict detail lives in `mergeable_state` ("dirty" =
    conflict). Map back onto the GraphQL three values: true -> MERGEABLE;
    false + dirty -> CONFLICTING; anything else (computing / unknown /
    blocked / ...) -> UNKNOWN so the caller keeps polling.
    """
    data = _gh_api(f"repos/{_rest_repo_slug()}/pulls/{pr_number}")
    if data.get("mergeable") is True:
        return "MERGEABLE"
    if data.get("mergeable") is False and data.get("mergeable_state") == "dirty":
        return "CONFLICTING"
    return "UNKNOWN"


def _wait_mergeable(pr_number: int, timeout_s: int = 60) -> int | None:
    """Wait for GitHub to compute `mergeable` (briefly UNKNOWN after a push)."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        mergeable = _get_pr_mergeable(pr_number)
        if mergeable == "MERGEABLE":
            return None
        if mergeable == "CONFLICTING":
            return _fail(f"PR #{pr_number} has merge conflicts. Resolve them on GitHub first.")
        _log(f"  ...mergeable={mergeable}, GitHub is still computing (retrying in 3s)")
        time.sleep(3)
    return _fail(f"PR #{pr_number} mergeable lookup timed out after {timeout_s}s.")


def _get_pr_base_and_head(pr_number: int) -> tuple[str, str]:
    """Target-branch tip and PR head SHA from `pulls/{n}` (`base.sha` / `head.sha`).

    Raises RuntimeError when either is missing or malformed: a baseline we
    cannot read must never be treated as fresh.
    """
    data = _gh_api(f"repos/{_rest_repo_slug()}/pulls/{pr_number}")
    base = data.get("base") if isinstance(data, dict) else None
    head = data.get("head") if isinstance(data, dict) else None
    base_sha = base.get("sha") if isinstance(base, dict) else None
    head_sha = head.get("sha") if isinstance(head, dict) else None
    if not isinstance(base_sha, str) or not base_sha:
        raise RuntimeError(
            f"PR #{pr_number} pulls response is missing base.sha; "
            "cannot verify the merge baseline."
        )
    if not isinstance(head_sha, str) or not head_sha:
        raise RuntimeError(
            f"PR #{pr_number} pulls response is missing head.sha; "
            "cannot verify the merge baseline."
        )
    return base_sha, head_sha


def _base_is_contained(base_sha: str, head_sha: str) -> bool:
    """Whether the target-branch tip is an ancestor of the PR head.

    Mirrors the platform's compare rule (`be/app/shared/code_host` §5.2):
    `merge_base_commit.sha == base` proves containment; `status` is a fallback
    only when the response omits `merge_base_commit` (the two unambiguous
    values `ahead` / `identical`). Any other shape — and any read failure —
    is reported as False: an unproven baseline is never fresh.
    """
    try:
        data = _gh_api(f"repos/{_rest_repo_slug()}/compare/{base_sha}...{head_sha}")
    except (subprocess.CalledProcessError, json.JSONDecodeError, RuntimeError, ValueError) as e:
        _log(f"baseline compare read failed ({e}); treating the baseline as not fresh.")
        return False
    if not isinstance(data, dict):
        return False
    if "merge_base_commit" not in data:
        return data.get("status") in {"ahead", "identical"}
    merge_base = data.get("merge_base_commit")
    if isinstance(merge_base, dict):
        sha = merge_base.get("sha")
        if isinstance(sha, str) and sha:
            return sha.lower() == base_sha.lower()
    return False


def _verify_baseline_freshness(pr_number: int) -> int | None:
    """Refuse the merge unless the verified head contains the target tip (D7).

    Runs immediately before the write: CI polling above can take minutes, and
    `MERGEABLE` is only a textual mergeability verdict. An advanced target
    would merge a tree no gate has verified; a read failure is equally not
    fresh. Both refuse with a non-zero exit, which the caller treats as data.
    """
    try:
        base_sha, head_sha = _get_pr_base_and_head(pr_number)
    except (subprocess.CalledProcessError, json.JSONDecodeError, RuntimeError, ValueError) as e:
        return _fail(
            f"refusing to merge PR #{pr_number}: cannot read the target-branch "
            f"baseline ({e})."
        )
    if not _base_is_contained(base_sha, head_sha):
        return _fail(
            f"refusing to merge PR #{pr_number}: target branch tip {base_sha} is not "
            f"contained in the verified head {head_sha} (baseline drift or unreadable "
            "compare)."
        )
    _log(f"PR #{pr_number}: baseline fresh — target tip {base_sha} is contained in head {head_sha}.")
    return None


def _local_branch_exists(branch: str) -> bool:
    result = _run(["git", "branch", "--list", branch], capture=True, check=False)
    return bool(result.stdout.strip())


def _in_linked_worktree() -> bool:
    """Whether the cwd is a linked git worktree (not the main working tree).

    In a linked worktree, main is permanently checked out by the main checkout,
    so checkout main / pull / branch -d are all impossible (chain tails hit
    this). Detection compares git-dir vs git-common-dir: a linked worktree's
    git-dir is `<main>/.git/worktrees/<name>` while common-dir always points
    at the main `.git`; in the main checkout the two are identical. realpath
    normalizes relative paths.
    """
    git_dir = _run(["git", "rev-parse", "--git-dir"], capture=True).stdout.strip()
    common_dir = _run(["git", "rev-parse", "--git-common-dir"], capture=True).stdout.strip()
    return Path(git_dir).resolve() != Path(common_dir).resolve()


def run_merge(interval_s: int, timeout_s: int) -> int:
    # 1. Preconditions: gh is authenticated.
    rc = _check_gh_authed()
    if rc is not None:
        return rc

    # 2. Current branch (main / master has no PR to merge).
    branch = _current_branch()
    if branch in ("main", "master"):
        return _fail(f"Currently on {branch}; no associated PR to merge.")
    _log(f"Current branch: {branch}")

    # 3. Match a PR.
    pr = _find_open_pr(branch)
    if pr is None:
        return _fail(f"No OPEN PR found for head '{branch}' on GitHub.")
    pr_number = pr["number"]
    _log(f"Matched PR #{pr_number}: {pr['title']}")
    _log(f"  {pr['url']}")

    # 4. Wait for CI to go green.
    rc = _wait_ci_ready(pr_number, interval_s, timeout_s)
    if rc is not None:
        return rc

    # 5. Confirm mergeable (usually resolved by the time CI finishes, but verify).
    rc = _wait_mergeable(pr_number)
    if rc is not None:
        return rc

    # 5b. Baseline freshness: the head that passed the gate must contain the
    #     target branch's current tip. CI polling above may have taken minutes;
    #     a target that advanced meanwhile would merge a never-verified tree.
    rc = _verify_baseline_freshness(pr_number)
    if rc is not None:
        return rc

    if _in_linked_worktree():
        # 6a. Linked worktree (chain tails): main is held by the main checkout,
        #     so checkout / pull / local branch cleanup are left to the caller.
        #     Merge without --delete-branch (avoids gh's local cleanup attempts)
        #     and delete the remote branch explicitly.
        _log(
            "Linked worktree detected: skipping checkout main / pull / local "
            "branch cleanup (left to the caller)."
        )
        try:
            _run(["gh", "pr", "merge", str(pr_number), "--merge"])
        except subprocess.CalledProcessError as e:
            return _fail(f"gh pr merge #{pr_number} failed (exit={e.returncode}).")
        try:
            _run(["git", "push", "origin", "--delete", branch])
        except subprocess.CalledProcessError as e:
            return _fail(f"git push origin --delete {branch} failed (exit={e.returncode}).")
        _log(f"PR #{pr_number} merged, remote branch {branch} deleted.")
        return 0

    # 6. Check out main first: `gh pr merge --delete-branch` tries to delete the
    #    local branch, which fails if it's currently checked out.
    _log("Checking out main ...")
    try:
        _run(["git", "checkout", "main"])
    except subprocess.CalledProcessError as e:
        return _fail(f"git checkout main failed (exit={e.returncode}).")

    # 7. Merge + delete the remote branch (--delete-branch also deletes local).
    try:
        _run(["gh", "pr", "merge", str(pr_number), "--merge", "--delete-branch"])
    except subprocess.CalledProcessError as e:
        return _fail(f"gh pr merge #{pr_number} failed (exit={e.returncode}).")
    _log(f"PR #{pr_number} merged, remote branch {branch} deleted.")

    # 8. Sync main.
    try:
        _run(["git", "pull", "--ff-only"])
    except subprocess.CalledProcessError as e:
        return _fail(f"git pull failed (exit={e.returncode}).")

    # 9. Fallback cleanup: gh --delete-branch usually removes local too; verify.
    if _local_branch_exists(branch):
        _log(f"Local branch {branch} still exists, deleting ...")
        try:
            _run(["git", "branch", "-d", branch])
        except subprocess.CalledProcessError as e:
            _log(f"  warning: git branch -d {branch} failed (exit={e.returncode}); delete manually.")

    _log(f"Done: PR #{pr_number} merged, branches cleaned up.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="tools/pr_merge.py",
        description=(
            "GitHub PR merge helper for the chain-tail deterministic merge "
            "step: wait for CI to pass, merge, sync main, delete branches."
        ),
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=15,
        help="Polling interval for CI status, in seconds (default 15)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=1800,
        help="Max time to wait for CI, in seconds (default 1800 = 30min; abort on timeout)",
    )
    args = parser.parse_args()
    try:
        return run_merge(args.interval, args.timeout)
    except subprocess.TimeoutExpired as e:
        cmd = " ".join(e.cmd) if isinstance(e.cmd, list) else str(e.cmd)
        return _fail(f"Command timed out after {e.timeout}s (network stall?): {cmd}")


if __name__ == "__main__":
    sys.exit(main())
