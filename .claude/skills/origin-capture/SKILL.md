---
name: origin-capture
description: Use this skill whenever the user wants to record a raw idea, issue, feature request, future-work item, or tech-debt note into the project's origins pool (layout declared in `.cortana/origins.yaml`) — the front door of the development workflow. Trigger on phrases like "capture this idea", "save this for later", "add this to the backlog", "log this as tech debt", "存个想法", "记一笔", "先留着", "登记需求", "加进需求池", "这个是个 issue / future work / tech debt", or any time a fuzzy thought shows up that is not yet ready for analysis. Also trigger for a read-only pool overview on "看看池里有什么", "池子概览", "list the origins pool", "what's in the pool". Also trigger when the user references the origins pool and wants an item added. Do NOT trigger when the idea is already clear enough to write Given/When/Then acceptance criteria — that belongs to `origin-analyze` (suggest it instead). Do NOT trigger for work the user wants to design or implement right now.
---

# origin-capture — record a raw idea into the origins pool

This skill captures raw, unshaped requirements into the persistent pool at the location declared in the pool manifest (see Project configuration below). It exists because ideas used to live in chat history and died there — the pool gives every "maybe later" thought a retrievable home, and the workflow's closed loop starts here.

The unit of work is **one idea → one origin item appended to the right pool queue file**. No analysis, no design doc, no code.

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
    - key: deploy-topics
      path: deploy-topics.md
      kind: ref                    # optional: ref queue — a read-only topic index holding
                                   # references to entity entries; never a capture target
      nature: production-deployment topic group — index only, receives no new items
```

(Example values are placeholders — queue keys, paths, optional `shard_dir`s / `kind`s, and `nature` wording follow the host's own manifest. `nature` descriptions are written in the manifest's `language`.)

- `language` — the language pool items are written in.
- `scenarios_dir` — repo-relative directory holding scenario docs (this skill's downstream `origin-analyze` writes there).
- `pool.dir` — repo-relative directory holding the queue files (where this skill appends items).
- `pool.queues[]` — the declared queue set: each queue carries a `key` (stable semantic identifier), a `path` (file name relative to `pool.dir`), a `nature` description of what belongs there — `nature` is the routing authority (step 2 below) — and two optional fields: `shard_dir` (single-segment directory name relative to `pool.dir`): a queue that declares it takes new entries as dated shard files under that directory while its `path` file is frozen stock (step 5); and `kind` (`entity` (default) | `ref`): a `kind: ref` queue is a read-only topic index of references to existing entity entries — it holds no items of its own and is never a capture target (step 2).

The queue set is host-defined — never assume a fixed file list; route against what the manifest declares. If the manifest is missing, unparsable, or structurally invalid, stop and ask the user to fix it — show the template above, explain what each key controls, and do not guess a default. Writing to a guessed location hides items where nobody will find them.

Deterministic pool access goes through the platform-carried CLI module (`agent_runner.mechanisms.origins`): appending a new item → `append` (it allocates the ID too), ID allocation → `next-id`, pool overview / queue listing → `list`, locating one item → `show`. Invoke it from the repo root: `python3 -m agent_runner.mechanisms.origins <subcommand>` — the runner package carries the CLI, its item schema, and the runtime dependencies (`jsonschema` + `pyyaml`) in every session environment (managed container image venv; connector device user-site install), and the repo root is discovered upward from the current directory (`.cortana/origins.yaml`). Never install dependencies: a missing-module error is a deployment bug — surface it, never self-rescue.

## Workflow

### 1. Understand what the idea is

Ask (or pull from the conversation) only two things:

- **What** — the thought itself, in the user's words.
- **Why / where from** — what prompted it (a chat, a GitHub issue, a retrospective, a design doc's Future work section). This becomes the `Source` line.

If the user dumped a paragraph of fuzz, that's fine — converging fuzz is this skill's job. But if the idea is already concrete enough that acceptance criteria could be written as Given/When/Then on the spot, don't capture it: point the user at `origin-analyze` instead (see the skip rule below).

### 2. Route it to a declared queue

Pick the target by the *nature of the thought*, not by how urgent it feels. The queue set is declared in the manifest (`pool.queues`) — there is no fixed file list. For each declared queue, read its `nature` description (what belongs there) and match the thought against it; the matching queue is the target, and where the item lands (the queue's `path` file or its shard dir) is the CLI's call from the manifest's write face (step 5). One item goes to exactly one queue.

Routing considers **entity queues only**: a queue declared `kind: ref` is a read-only topic index of references to existing entries — it is never a capture target, no matter how well the thought seems to match its `nature`. Route only against queues whose `kind` is absent or `entity` (the CLI's `append` rejects ref queues mechanically, so a misroute fails loud rather than landing silently).

Edge cases, phrased against natures: a thought about *improving an existing compromise* belongs in the queue whose nature covers known-compromise implementations, not the exploratory one; a defect the user hasn't hit yet but that is *known from code reading* still belongs in the queue whose nature covers defects. When genuinely torn between two queues, ask the user — routing is a judgment they may care about.

### 3. Draft the item

Follow the template in the target file's header exactly:

```markdown
### <一句话标题，动宾结构，可检索>
- ID: O-NNN
- Status: open | analyzed（已产出 scenario 文档，附链接）| done（已落地，附 design/PR 链接）
- Source: GitHub issue #N | 聊天 YYYY-MM-DD | 复盘 | design 文档 §N 引流
- Summary: 是什么 + 为什么，一至三句；（可选）末句粗略完成判据（只写用户能观察到什么，不写怎么做到）。
```

A new item always starts as `Status: open`.

**Allocate the ID via the CLI** before drafting: run `python3 -m agent_runner.mechanisms.origins next-id` — it scans every declared source (queue files plus shard files) and prints the next free ID (max + 1 over the whole pool). Allocation rules: three-digit zero-padded, globally unique, never reused. If the pool directory ships a README, consult it for project-specific details. The draft shown to the user must include its ID line.

Write items in the language declared by the project config (`language`); keep field labels as-is — they are part of the template.

Rules that make an item compliant:

- **Title** is verb-object and searchable ("任务列表支持按负责人筛选", not "关于任务列表的一点想法") — it is the pool's read-and-scan entry. The **ID** is the stable reference key; a new item gets a fresh one, an existing item's ID is never edited.
- **Summary** is one to three sentences: what + why. At most one optional trailing rough completion criterion, phrased as what the user would *observe*, never how it would be built.
- **No implementation content** — no tech choices, APIs, data models, or file paths. Those belong downstream (`origin-analyze` refuses them; `feature-design` owns them).

When the user's raw wording overflows these rules, **compress it yourself and confirm** — help shrink, never expand. Show the user the drafted item before writing it.

### 4. Validate, then push back if it doesn't fit

Before writing, check the draft against the rules above. If it fails, rewrite it until it doesn't — the bounce-back is this skill's core discipline. A violation looks like:

```markdown
### 任务筛选优化
- Status: open
- Source: 聊天
- Summary: 想优化任务筛选。可以在后端任务路由里加一个 assignee query 参数，
  FE 侧在任务列表页顶部加一个下拉选择组件，选项从用户列表接口
  拉取，另外最好顺便把状态筛选也重构一下……
```

(Implementation prescription in the Summary, way over three sentences, vague title.) Compress it to the core ask; if two unrelated asks are tangled in one item ("顺便把状态筛选也重构"), split them into separate items or drop the tail with the user's consent.

### 5. Dedup, then append

Scan the target queue (and skim sibling queues when unsure) for an existing item covering the same thing — `python3 -m agent_runner.mechanisms.origins list --queue <key>` renders it, `show O-NNN` prints one item's full fields. Origins is a pool, not a log — duplicates rot into conflicting statuses. If a near-duplicate exists, locate it by its `O-NNN` ID and update that item instead of appending a new one — the ID is the addressing key, so the update lands on exactly the item shown to the user, regardless of title wording.

Append via the CLI, never by editing a queue file by hand — the command renders the entry block in the fixed four-field order and decides the write face from the manifest:

```bash
python3 -m agent_runner.mechanisms.origins append --queue <key> --writer origin-capture \
  --title "<verb-object title>" --status open \
  --source "<where this came from>" --summary "<one to three sentences.>"
```

A queue declaring `shard_dir` takes the entry in a dated shard file (`<shard_dir>/<YYYY-MM-DD>-<writer>.md`; `--writer` is required and uses this skill's name — the shard file is bootstrapped from the standard template on first write, and the same writer reuses the same shard that day). Its `path` file is frozen stock and never receives new entries. A single-file queue appends to the `path` file's `## 队列` section tail (the `（暂无条目）` placeholder is replaced automatically); `--writer` is ignored there. The appended ID is assigned at write time (max + 1 over the whole pool) and the command prints it (`appended O-NNN -> <path>`) — that ID is authoritative; if the pool moved since the draft was shown, correct the ID in your reply. The write point checks the candidate itself before touching disk — item schema, ID uniqueness, and the ID allocation bound — so a bad entry is rejected at the write (exit 1, pool unchanged) instead of surfacing at the next gate run; `validate` remains the whole-pool audit face.

### 6. Prompt the next station

After writing, tell the user where this idea can go next — do not chain there automatically:

- **The idea is now clear enough for acceptance criteria** → suggest `origin-analyze` (it can also back-fill a `done`/`analyzed` origin item as a trace when invoked directly).
- **More thoughts to capture** → stay here and loop.
- **Nothing else** → done. The item waits in the pool.

## Pool overview (transition behavior)

Reads the pool and answers "what's in there" in one shot:

- **Trigger**: the user asks "池里现在有什么" / "list the origins pool" directly, or invokes this skill without a locked target item.
- **Render**: grouped by queue key, one line per item — `ID | Status | 标题` (exactly the output of `python3 -m agent_runner.mechanisms.origins list`; `--queue` / `--status` filter it). Any two items stay distinguishable even with identical titles: IDs are globally unique.
- **Close**: prompt the user to name the item to act on by its `O-NNN`. The overview itself is read-only — no status flips, no edits during listing.

This is a shared shape across the consumer skills (`origin-capture`, `origin-analyze`, `scenario-finalize`). The deterministic rendering is owned by the CLI (`python3 -m agent_runner.mechanisms.origins list`) — the agent only interprets and answers; no layout knowledge lives in this text.

## Iron rules

- **No requirement analysis** — answering "why / what / how far / acceptance criteria" is `origin-analyze`'s job. If you find yourself writing scope or AC, stop.
- **No design** — tech choices, models, API shapes belong to `feature-design`, two stations downstream.
- **No code, ever.**
- **Compress, don't expand** — a Summary that can't fit in three sentences means the idea hasn't fermented; store the one-sentence core ask, not a brain dump.
- **Skip rule**: an idea already clear enough to write Given/When/Then should not be captured at all — send it to `origin-analyze` directly (capture just to leave a trace is allowed but optional).

## Pitfalls

- **Don't write the analysis into the Summary.** "What + why" leaks easily into "what + why + how" — the how is the tell. Check every draft for tech nouns.
- **Don't route by urgency or size.** Small ≠ tech debt; important ≠ request. Route by the declared queues' `nature` descriptions in the manifest.
- **Don't skip dedup.** Appending without scanning the queue is how a pool becomes a log.
- **Don't fill in `analyzed`/`done` status preemptively.** A captured item starts `open`; downstream stations flip the status when they actually produce/land something.
- **Don't turn capture into an interview.** Two questions (what, where from) plus at most one clarifying round — this station must stay low-cost, or people will stop using it and ideas go back to dying in chat.

## When NOT to use this skill

- **The idea is ready for acceptance criteria.** Go to `origin-analyze`.
- **The user wants a design or an implementation now.** Go to `feature-design` / `phase-implement` (or plain code + `/prit` for tiny fixes) — capture is for thoughts that wait.
- **The item is being routed out of a finished design doc.** That's `scenario-finalize`'s 引流 flow, which handles the `Source` link-back and dedup itself.
