---
name: release
description: Use this skill whenever the user wants to cut and publish a new project version — the full lockstep release sequence: preconditions, level/inventory assessment with a single user confirmation pause (including whether a full gate is actually needed; `--skip-gate` skips it outright), full gate when chosen, version bump + push, release workflow dispatch (tag + GitHub Release + installer asset), concise user-facing release notes replacing the auto-generated changelog dump, local image build and registry push, and production deploy instructions handed to the user as commands. Trigger on phrases like "release a version", "cut a release", "publish a version", "ship a release", "发版", "发布新版本", "release a minor/patch", or when the user explicitly types `/release` (optional args: a level `minor|patch` to adopt directly, `--skip-gate` to skip the full gate). Do NOT trigger for production deploy-only asks with no release to cut, for smoke drills, or for release-note-only edits unless asked.
---

# release — cut a version, publish it, hand over the prod deploy steps

One skill for the whole release pipeline. The repo uses a lockstep version model: a single `vX.Y.Z` describes the entire repo snapshot (`VERSION` is the SSOT, mirrored into four distribution points). A release publishes three artifact groups — git tag + GitHub Release with the installer asset `cortana-installer-vX.Y.Z.sh` (via the dispatch workflow), and the be/fe images pushed to the registry (local command) — then hands the production upgrade commands to the user.

Runbooks for failures and anything this skill does not cover inline: `docs/release.md` (release pipeline; §5 remediation table, §6 CI-down local fallback) and `docs/deployment.md` (production ops). Point, don't paraphrase.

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

## Flow

### Step 0 — Preconditions

Run from the **main checkout** (not a worktree), on branch `main`:

```bash
git status --porcelain              # must be empty
git fetch origin && git status -sb  # must be in sync with origin/main
```

- The release commit goes straight to main (`release.py bump` only commits on main — release commits are purely mechanical, zero PR value).
- If unmerged chains or in-flight work exist, surface that and ask the user whether to wait. Never assume main is green — parallel chains can break it; the gate in step 3 is the check, not the assumption.

### Step 1 — Assessment: level, inventory, and gate necessity

```bash
git tag -l 'v*' | grep -v -- '-' | sort -V | tail -1   # last pure-semver tag (smoke tags excluded)
git log --no-merges <last-tag>..HEAD --oneline
```

- Level rule over the non-merge commit set: any `feat` or any `!` → **minor**; only `fix` → **patch**; pure docs/chore/refactor/test set → usually no release at all — surface and ask.
- If the user already named a level (in the invocation or earlier), adopt it and skip the level question.
- Build the **release inventory** (it feeds the notes and deploy caveats):
  - content — which user-perceivable changes are in the range (the notes material);
  - new DB migrations — `git diff --name-only <last-tag>..HEAD -- be/migrations/`;
  - new env keys — `git diff <last-tag>..HEAD -- devops/docker/.env.production.example` (added keys);
  - protocol bump — `git diff <last-tag>..HEAD -- docs/runner-protocol-changelog.md` (new entries).
- **Gate necessity assessment (read-only).** Run the declared `gate.full` command with `--plan --json` appended (see Gate commands). This is the gate's read-only plan query: it takes no gate lock, executes nothing, and writes no ledger record. Inspect the three subproject groups (`agent-runner`, `be`, `fe`):
  - every group's `action` is `carried` or `untouched` → a full gate round would execute no test legs; the current content tree already has a complete, recent conclusion (including the periodic true-full refresh not being due). Judge: **not necessary**.
  - any group's `action` is `run` → judge **necessary**; quote the reason(s) (`content_changed_rerun`, `failure_continuation`, `record_incomplete`, `record_unusable:*`, `no_record`, `worktree_snapshot_failed`, `periodic_full_due`, `forced`, …).
  - query failed, manifest declares no `gate.full`, or output unparseable → default to **necessary** (conservative; never guess that verification is unnecessary).
- **Gate decision already fixed**: `--skip-gate` (or the user explicitly asking to skip the full gate) fixes it to **skip**; the user explicitly asking to run the full gate fixes it to **run**. In either case do not ask about the gate in step 2.

### Step 2 — The one mandatory pause: level + gate decision

Present: proposed level, a one-line inventory, any special points found, and the gate assessment — the recommendation (**run** or **skip**) with the step-1 reason. Ask the user to confirm the level **and** choose between the two gate options (run full gate / skip). **Wait for the user's answer before touching `VERSION` or running the gate.** If the gate decision was already fixed (see step 1), only confirm the level.

### Step 3 — Full gate (run only when the decision is run)

If the step-2 decision is **run**, run the command declared in `gate.full` from the repo root (see Gate commands).

- **Full run, not the incremental gate** — a release validates the whole tree.
- It is long (tens of minutes). Run it **in the foreground with an explicit timeout large enough to finish**, and wait for the result: the runner raises the foreground Bash hold ceiling to cover any legal step bound, so the call returns when the gate exits. Do **not** background it and poll with `sleep` + `tail`/`grep` — that turns one wait into an unbounded string of polls. The gate log path it prints as its first line is for reading afterwards; don't pipe the command to `tail` (that hides streaming progress and swallows the exit code).
- The declared value may carry its own environment prefix (e.g. a proxy bypass for localhost test traffic) — run it as declared, never strip or add to it.
- The gate lock serializes against every other test leg in the clone — queue and wait, never skip the lock.
- **Skip** only when the user explicitly asks (`--skip-gate` or in words), or the user chooses skip at step 2. State the skip loudly in the final summary ("full gate skipped by user request" / "full gate skipped by decision at step 2: <assessment reason>") — never skip silently.
- Any red → stop and root-cause; rerolling a red test as a "flake" is forbidden. Before blaming code on a loaded machine, check `uptime` — some suites have known load-sensitivity.

### Step 4 — Bump + push

```bash
uv run python tools/release.py bump <minor|patch> --push
```

- Refreshes both `uv.lock` files, commits exactly the seven version files as `chore(release): vX.Y.Z` (through the normal hooks), pushes main.
- Note the resulting `X.Y.Z` — every later step uses it.
- If the push times out, retry per the proxy rule in the environment notes below.

### Step 5 — Dispatch + verify artifacts

```bash
gh workflow run release.yml    # dispatch; default ref = main
```

- Poll `gh run list --workflow=release.yml --limit 1` (or `gh run watch`) until the run finishes, then verify all three artifacts:
  - tag: `git ls-remote --tags origin vX.Y.Z`
  - Release + asset: `gh release view vX.Y.Z` — must list `cortana-installer-vX.Y.Z.sh`.
- Rerunning the dispatch after a failure is safe (idempotent: tag reuse, Release skip, asset `--clobber`). A tag-conflict rejection means the tag name is taken by another commit — new bump needed; see `docs/release.md` §5.

### Step 6 — Concise release notes (mandatory replacement)

The CI-generated Release body is a developer changelog dump (chain bookkeeping, origin IDs, design-doc links, architecture-sync detail). **That is not release notes — always replace it**, even when it looks reasonable.

Write the concise body yourself:

- Exactly two sections — `## New` and `## Fixed`. Omit an empty one; if both would be empty, keep a one-line summary instead.
- One bullet per **user-perceivable** change, phrased from the user's perspective.
- **Forbidden**: commit subjects, PR numbers, design/scenario/ADR links, origin IDs, architecture-sync or internal-mechanism detail, internal jargon (chain names, gate internals, schema migration names).
- Source material: the step-1 inventory plus the `git log` subjects, rewritten for users.

Example of the bar:

- Good: "New free-chat sessions now default to auto-approve instead of prompting."
- Bad: "free-chat-permission-mode-header-default chain closed (O-1225, PR #1017): creation path writes `auto_approve` via a directed `$set`, field default stays `prompt`, zero migrations — see design doc."

Apply it:

```bash
gh release edit vX.Y.Z --notes-file /tmp/cortana-release-notes-vX.Y.Z.md
```

Finalize directly — no draft-approval pause. Show the final body in the summary so the user reviews the result (and can ask for a re-edit).

### Step 7 — Images (local build + registry push)

```bash
docker login ccr.ccs.tencentyun.com    # only if not logged in; credentials come from the user
uv run python tools/release.py images
```

- Builds and pushes both prod images (`--platform linux/amd64` cross-build on Apple Silicon; minutes-scale).
- Requires a clean tree — it is clean at this point (step 3 pushed everything).
- On failure, rerun the same command (idempotent). `--only be|fe` pushes a single image; `--dry-run` prints the buildx commands.

### Step 8 — Production deploy instructions (OUTPUT ONLY — never execute)

**Hard rule: never touch the production server yourself** — no ssh, no remote commands, no assumed host names or aliases. This step prints the commands; the user runs them **on the production server**. That server needs no repo clone; `gh` is already logged in there.

Default output when step 1 found no special points — exactly the two core commands:

```bash
gh release download vX.Y.Z --pattern 'cortana-installer-vX.Y.Z.sh' --dir /tmp --clobber
sudo bash /tmp/cortana-installer-vX.Y.Z.sh --deploy
```

One standing behavioral caveat (not version-specific): if agent task chains are in flight on the platform, the deploy's drain gate fails closed by design (zero side effects) — rerun the same command once they finish; do not rerun `deploy.sh` while a chain is mid-run.

Append extra caveats **only** for the special points step 1 actually found:

- New migrations → "deploy runs them automatically (backup → drain → migrate is built into the sequence); rolling back runs the downgrade path via `current/ops/deploy.sh vOld`."
- New env keys → "run the installer without `--deploy` first, fill the keys it warns about into `/srv/cortana/.env.production`, then run the deploy command."
- Anything else unusual → one line + a pointer to `docs/deployment.md`.

Close with a short summary: version, level, tag/Release/asset state, final notes body, images pushed, gate status (run green / skipped by request / skipped by decision at step 2), and the prod commands handed over. Post-upgrade verification for the user: `GET /api/v1/health` returns `data.version` == X.Y.Z.

## Remediation pointers

- Dispatch rerun is idempotent; tag conflict → new bump; asset build/upload failure → local `uv run python tools/release.py bundle --out cortana-installer-vX.Y.Z.sh` + `gh release upload vX.Y.Z cortana-installer-vX.Y.Z.sh --clobber`; image push failure → rerun. Full table: `docs/release.md` §5.
- CI fully down → local fallback sequence (manual tag + release create + bundle + upload + images): `docs/release.md` §6.
- Smoke drill (`gh workflow run release.yml -f smoke=true` + `images --smoke`) is a link drill, not a release; cleanup is manual — `docs/release.md`.

## Environment rules (no hardcoded hosts)

- **Proxy**: `gh` API calls and large git pushes may require the user's local proxy — direct connections can time out. Apply the proxy env (`HTTPS_PROXY`/`HTTP_PROXY`) per-command when a call fails that way. The proxy address is environment-specific: ask the user if unknown, and never write it into files, commits, or command output that gets persisted.
- **Registry credentials** (TCR login) come from the user; never store them.
- **The production server** is addressed only in prose ("the production server") — no host aliases, no IP, no ssh in anything this skill produces.
