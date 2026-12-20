#!/usr/bin/env python3
"""Docs semantic access CLI — one deterministic read surface for project docs.

The browsable document set is self-described by `.cortana/docs.yaml`
(docs-browsing-entry §5.1; shared contract with the platform read path) and
the traversal rules are the ones documented in the docs-semantic-access-cli
design §5.3. This CLI collects every deterministic part of that access —
declaration parsing, depth / exclude / hidden / symlink pruning, markdown-only
filtering, H1 title extraction — so that skill texts and agents call semantic
operations instead of re-deriving scope from the manifest:

  categories                declared categories in declaration order, with
                            their directory paths (the write-face resolution
                            anchor — skill-docs-path-contract §9.2; `--json`
                            only, the human rendering stays path-free),
                            document counts and a per-category state
                            (`ok` / `empty` / `unavailable`)
  list --category KEY       documents inside one declared category, each with
                            a repo-relative id (feed it to `show`) and title
  find QUERY                documents across every declared category whose id,
                            file name or title contains QUERY (case-insensitive
                            substring)
  search QUERY              line hits inside declared scope, each with title,
                            1-based line number and a ±2-line context
  show ID                   one document's verbatim markdown + category / id /
                            title; ids outside the declared scope are refused
                            exactly like ids that do not exist
  validate                  declaration validity + declared category directory
                            existence, with per-category / per-field diagnostics
                            (exit 0 = valid or not onboarded, 1 = invalid)

Self-contained and portable (design D2 / AC-14): depends only on the stdlib +
`pyyaml`, imports no repo modules, references no host-project paths. Copy recipe
(design §5.1): copy `tools/docs.py` + `tools/tests/test_docs_cli.py` +
`tools/docs_semantics_fixtures.json` into the host project, and give that
project its own `.cortana/docs.yaml` — without one the CLI answers "not
onboarded" explicitly instead of erroring. `pyyaml` is the only runtime
dependency; the fixture is test-side only. The manifest is read from the fixed
repo-relative path `<repo root>/.cortana/docs.yaml` (design D2 — not
parameterized per invocation); `--repo-root` exists as the test seam for
tmp-dir fixtures and defaults to this script's parent directory's parent.

Output contract (design §5.4.1): human-readable by default; `--json` emits a
single stable envelope on stdout (`{"ok": true, "command": ..., "data": ...}`
on success, `{"ok": false, "command": ..., "error": {"code", "message"}}` on
failure). Exit codes: 0 = operation succeeded (including `empty` /
`unavailable` / not-onboarded states), 1 = negative verdict or error, 2 =
argparse usage error. In `--json` mode stdout carries only the envelope;
diagnostics go to stderr.

Usage:

  python tools/docs.py <subcommand> [options]
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_REL_PATH = Path(".cortana") / "docs.yaml"

# Sub-directory layers below a category directory; hard cap mirrored from
# be/app/public/services/docs_manifest.py (design §5.1).
MAX_DEPTH = 8
# Titles only need the first H1 — 4 KiB, mirrored from docs_reader.py (design §5.1).
HEAD_BYTES = 4096
# Single-document read limit, mirrored from workspace_file.py's 1 MB read cap (§5.4.6).
MAX_FILE_BYTES = 1024 * 1024
# `search` context window: hit line ± 2 lines, truncated past 400 chars (§5.4.5).
CONTEXT_RADIUS = 2
CONTEXT_MAX_CHARS = 400

# Category key: stable identifier, lowercase letters / digits / hyphens.
_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
# ATX H1 + code-fence recognition: a `#` inside a fence is not a heading.
_H1_RE = re.compile(r"^#[ \t]+(.+?)[ \t]*$")
_FENCE_RE = re.compile(r"^[ \t]*(```|~~~)")


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class CliError(Exception):
    """A stable, machine-readable failure (design §5.4.1 error table)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class Violation:
    """One manifest structure violation, locatable by category and field."""

    field: str
    message: str
    category: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"category": self.category, "field": self.field, "message": self.message}

    def render(self) -> str:
        prefix = f"[{self.category}] " if self.category is not None else ""
        return f"{prefix}{self.field}: {self.message}"


class ManifestInvalid(Exception):
    """The declaration is structurally invalid (design §5.2)."""

    def __init__(self, violations: list[Violation]) -> None:
        super().__init__("; ".join(violation.render() for violation in violations))
        self.violations = violations


# ---------------------------------------------------------------------------
# Declaration parsing (mirror of be/app/public/services/docs_manifest.py)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CategoryDecl:
    key: str
    path: str
    depth: int = 0
    exclude: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Manifest:
    categories: tuple[CategoryDecl, ...] = ()

    def decl_for_key(self, key: str) -> CategoryDecl | None:
        for category in self.categories:
            if category.key == key:
                return category
        return None


def _is_relative_repo_dir(value: str) -> bool:
    if not value.strip() or value.startswith("/") or "\\" in value:
        return False
    return all(segment not in ("", ".", "..") for segment in value.split("/"))


def _is_single_segment_glob(value: str) -> bool:
    return bool(value) and "/" not in value and "\\" not in value and value not in (".", "..")


def parse_manifest(text: str) -> Manifest:
    """Parse + structurally validate the declaration (mirror rules, all violations).

    Unknown keys are ignored — the CLI never tightens beyond the platform, so a
    declaration the platform accepts can never be rejected here (design §5.2).
    """
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ManifestInvalid([Violation("manifest", f"YAML parse error: {exc}")]) from exc
    if not isinstance(data, dict):
        raise ManifestInvalid([Violation("manifest", "top level must be a mapping")])
    if "docs" not in data:
        # Not declared = empty category set (project not onboarded), not an error.
        return Manifest()
    docs = data.get("docs")
    if not isinstance(docs, dict):
        raise ManifestInvalid([Violation("manifest", "'docs' must be a mapping")])
    raw_categories = docs.get("categories")
    if not isinstance(raw_categories, list) or not raw_categories:
        raise ManifestInvalid(
            [Violation("categories", "'docs.categories' must be a non-empty list")]
        )

    violations: list[Violation] = []
    categories: list[CategoryDecl] = []
    seen_keys: set[str] = set()
    for idx, raw in enumerate(raw_categories):
        if not isinstance(raw, dict):
            violations.append(Violation("categories", f"categories[{idx}] must be a mapping"))
            continue
        key = raw.get("key")
        if not isinstance(key, str) or not _KEY_RE.fullmatch(key):
            violations.append(
                Violation("key", f"categories[{idx}]: invalid 'key'", category=_raw_category(key))
            )
            continue
        path = raw.get("path")
        if not isinstance(path, str) or not _is_relative_repo_dir(path):
            violations.append(
                Violation(
                    "path",
                    "must be a relative directory path without '.'/'..' segments",
                    category=key,
                )
            )
            continue
        if path.endswith(".md"):
            violations.append(
                Violation("path", "must be a directory, not a single .md file", category=key)
            )
            continue
        depth = raw.get("depth", 0)
        # YAML parses `true` as bool (an int subclass) — exclude explicitly.
        if isinstance(depth, bool) or not isinstance(depth, int) or not 0 <= depth <= MAX_DEPTH:
            violations.append(
                Violation("depth", f"must be an integer in 0..{MAX_DEPTH}", category=key)
            )
            continue
        raw_exclude = raw.get("exclude", [])
        if not isinstance(raw_exclude, list) or not all(
            isinstance(pattern, str) and _is_single_segment_glob(pattern)
            for pattern in raw_exclude
        ):
            violations.append(
                Violation(
                    "exclude", "must be a list of single-segment glob patterns", category=key
                )
            )
            continue
        if key in seen_keys:
            violations.append(Violation("key", f"duplicated category key '{key}'", category=key))
            continue
        seen_keys.add(key)
        categories.append(
            CategoryDecl(key=key, path=path, depth=depth, exclude=tuple(raw_exclude))
        )

    if violations:
        raise ManifestInvalid(violations)
    return Manifest(categories=tuple(categories))


def _raw_category(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def read_manifest_text(repo_root: Path) -> str | None:
    """Raw declaration text; ``None`` when the manifest file is absent.

    Read failures stay distinct from structure failures (design §5.2): a
    permission / IO / decoding problem is an environment issue, not a bad
    declaration, so it keeps its own code instead of becoming invalid.
    """
    path = repo_root / MANIFEST_REL_PATH
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise CliError("docs_manifest_unreadable", f"cannot read {MANIFEST_REL_PATH}: {exc}") from exc


def read_manifest(repo_root: Path) -> Manifest:
    """Read + parse `<repo_root>/.cortana/docs.yaml`; absent file = not onboarded."""
    text = read_manifest_text(repo_root)
    if text is None:
        return Manifest()
    try:
        return parse_manifest(text)
    except ManifestInvalid as exc:
        raise CliError("docs_manifest_invalid", str(exc)) from exc


# ---------------------------------------------------------------------------
# Traversal (mirror of docs_reader._walk_managed, design §5.3)
# ---------------------------------------------------------------------------


def _excluded(patterns: tuple[str, ...], name: str) -> bool:
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns)


def _hidden_or_git(name: str) -> bool:
    return name == ".git" or name.startswith(".")


def category_directory(repo_root: Path, decl: CategoryDecl) -> Path | None:
    """The category directory's realpath; missing / outside root / not a dir → None."""
    try:
        root_real = repo_root.resolve()
        category_real = (repo_root / decl.path).resolve(strict=True)
    except OSError:
        return None
    if not category_real.is_relative_to(root_real) or not category_real.is_dir():
        return None
    return category_real


def walk_category(directory: Path, decl: CategoryDecl) -> list[Path]:
    """Depth-limited explicit walk: depth layers + exclude pruning + no symlinks."""
    found: list[Path] = []
    frontier: list[tuple[Path, int]] = [(directory, 0)]
    while frontier:
        current, level = frontier.pop()
        try:
            children = list(os.scandir(current))
        except OSError:
            continue  # unreadable directory = empty, never breaks the whole category
        for child in children:
            name = child.name
            if _hidden_or_git(name) or _excluded(decl.exclude, name):
                continue
            if child.is_symlink():
                # Directories are not followed (loops / escape); a listed file
                # that cannot be read is meaningless (show's realpath gate
                # rejects it as doc_not_found).
                continue
            if child.is_dir(follow_symlinks=False):
                if level < decl.depth:
                    frontier.append((Path(child.path), level + 1))
            elif name.endswith(".md") and child.is_file(follow_symlinks=False):
                found.append(Path(child.path))
    found.sort(key=lambda path: path.relative_to(directory).as_posix())
    return found


def first_heading_title(text: str) -> str | None:
    """The first ATX H1 text; a `#` inside a code fence does not count."""
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _H1_RE.match(line)
        if match:
            title = match.group(1).strip().rstrip("#").strip()
            if title:
                return title
    return None


def entry_title(*, path: str, head: str) -> str:
    """Listing title: first H1, falling back to the file stem."""
    title = first_heading_title(head)
    return title if title is not None else PurePosixPath(path).stem


def _read_head(path: Path) -> str:
    try:
        with path.open("rb") as handle:
            return handle.read(HEAD_BYTES).decode("utf-8", "replace")
    except OSError:
        return ""


@dataclass(frozen=True, slots=True)
class DocEntry:
    id: str
    title: str


@dataclass(frozen=True, slots=True)
class CategoryListing:
    state: str  # ok / empty / unavailable
    entries: list[DocEntry]


def list_category(
    repo_root: Path, decl: CategoryDecl, *, with_titles: bool = True
) -> CategoryListing:
    """List one category; ``with_titles=False`` skips head reads (count-only call)."""
    directory = category_directory(repo_root, decl)
    if directory is None:
        return CategoryListing("unavailable", [])
    entries = [
        DocEntry(
            id=f"{decl.path}/{path.relative_to(directory).as_posix()}",
            title=(
                entry_title(path=path.relative_to(directory).as_posix(), head=_read_head(path))
                if with_titles
                else ""
            ),
        )
        for path in walk_category(directory, decl)
    ]
    return CategoryListing("ok" if entries else "empty", entries)


# ---------------------------------------------------------------------------
# Output envelope
# ---------------------------------------------------------------------------


def emit_json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def emit_error(*, command: str, as_json: bool, error: CliError) -> None:
    if as_json:
        emit_json(
            {
                "ok": False,
                "command": command,
                "error": {"code": error.code, "message": error.message},
            }
        )
    else:
        print(f"error [{error.code}]: {error.message}", file=sys.stderr)


def emit_data(*, command: str, as_json: bool, data: dict[str, Any], human: list[str]) -> None:
    if as_json:
        emit_json({"ok": True, "command": command, "data": data})
    else:
        for line in human:
            print(line)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def _load_manifest(repo_root: Path) -> Manifest:
    if not repo_root.is_dir():
        raise CliError("repo_root_invalid", f"not a directory: {repo_root}")
    return read_manifest(repo_root)


def _require_categories(manifest: Manifest) -> None:
    if not manifest.categories:
        raise CliError(
            "no_categories_declared", "no document categories declared in .cortana/docs.yaml"
        )


def cmd_categories(repo_root: Path, *, as_json: bool) -> int:
    manifest = _load_manifest(repo_root)
    rows: list[dict[str, Any]] = []
    for decl in manifest.categories:
        # Counts only need the walk — skip the 4 KiB head reads (platform parity:
        # its categories endpoint calls the listing with ``with_titles=False``).
        listing = list_category(repo_root, decl, with_titles=False)
        # `path` rides the JSON payload only (skill-docs-path-contract §9.2):
        # discovery reads never needed the layout, but the write face does —
        # and the human rendering stays path-free.
        rows.append(
            {
                "key": decl.key,
                "path": decl.path,
                "doc_count": len(listing.entries),
                "state": listing.state,
            }
        )
    human = (
        [f"{row['key']} | {row['doc_count']} | {row['state']}" for row in rows]
        if rows
        else ["(no document categories declared)"]
    )
    emit_data(
        command="categories", as_json=as_json, data={"categories": rows}, human=human
    )
    return 0


def cmd_list(repo_root: Path, *, category: str, as_json: bool) -> int:
    manifest = _load_manifest(repo_root)
    _require_categories(manifest)
    decl = manifest.decl_for_key(category)
    if decl is None:
        raise CliError("docs_category_not_found", f"category not declared: {category}")
    listing = list_category(repo_root, decl)
    human = [f"category: {decl.key} (state: {listing.state})"]
    human += [f"{entry.id} | {entry.title}" for entry in listing.entries]
    emit_data(
        command="list",
        as_json=as_json,
        data={
            "category": decl.key,
            "state": listing.state,
            "items": [{"id": entry.id, "title": entry.title} for entry in listing.entries],
        },
        human=human,
    )
    return 0


def _declared_listings(
    repo_root: Path, manifest: Manifest
) -> tuple[list[tuple[CategoryDecl, CategoryListing]], list[str]]:
    """Every declared category in declaration order, plus the unavailable keys.

    A missing / escaping category directory is a state, not an error: it is
    skipped and reported in ``unavailable`` so one bad category never breaks a
    cross-category call (design §5.4.4 / AC-4).
    """
    listings: list[tuple[CategoryDecl, CategoryListing]] = []
    unavailable: list[str] = []
    for decl in manifest.categories:
        listing = list_category(repo_root, decl)
        if listing.state == "unavailable":
            unavailable.append(decl.key)
            continue
        listings.append((decl, listing))
    return listings, unavailable


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _search_context(lines: list[str], index: int) -> str:
    """Hit line ± ``CONTEXT_RADIUS`` lines, rstripped, blank ends trimmed."""
    window = lines[max(0, index - CONTEXT_RADIUS) : index + CONTEXT_RADIUS + 1]
    context = "\n".join(line.rstrip() for line in window).strip("\n")
    if len(context) > CONTEXT_MAX_CHARS:
        context = context[:CONTEXT_MAX_CHARS] + "…"
    return context


def cmd_find(repo_root: Path, *, query: str, as_json: bool) -> int:
    manifest = _load_manifest(repo_root)
    _require_categories(manifest)
    needle = query.lower()
    items: list[dict[str, str]] = []
    listings, unavailable = _declared_listings(repo_root, manifest)
    for decl, listing in listings:
        for entry in listing.entries:
            haystack = (entry.id, PurePosixPath(entry.id).name, entry.title)
            if any(needle in value.lower() for value in haystack):
                items.append({"id": entry.id, "title": entry.title, "category": decl.key})
    human = (
        [f"{item['id']} | {item['title']} | {item['category']}" for item in items]
        if items
        else ["(no matching documents)"]
    )
    emit_data(
        command="find",
        as_json=as_json,
        data={"query": query, "items": items, "unavailable_categories": unavailable},
        human=human,
    )
    return 0


def cmd_search(repo_root: Path, *, query: str, as_json: bool) -> int:
    manifest = _load_manifest(repo_root)
    _require_categories(manifest)
    needle = query.lower()
    items: list[dict[str, Any]] = []
    listings, unavailable = _declared_listings(repo_root, manifest)
    for decl, listing in listings:
        for entry in listing.entries:
            lines = _read_text(repo_root / entry.id).splitlines()
            matches = [
                {"line": number, "context": _search_context(lines, number - 1)}
                for number, line in enumerate(lines, start=1)
                if needle in line.lower()
            ]
            if matches:
                items.append(
                    {
                        "id": entry.id,
                        "title": entry.title,
                        "category": decl.key,
                        "matches": matches,
                    }
                )
    human: list[str] = []
    for item in items:
        if human:
            human.append("")
        human.append(f"{item['id']} | {item['title']} | {item['category']}")
        human.extend(f"  {match['line']}: {match['context']}" for match in item["matches"])
    if not human:
        human = ["(no matching documents)"]
    emit_data(
        command="search",
        as_json=as_json,
        data={"query": query, "items": items, "unavailable_categories": unavailable},
        human=human,
    )
    return 0


# ---------------------------------------------------------------------------
# `show`: three-layer gate (syntax → declared scope → filesystem realpath)
# ---------------------------------------------------------------------------


def _path_syntax_ok(doc_id: str) -> bool:
    """Layer 1: relative POSIX path, no ``\\`` / empty / ``.`` / ``..`` / ``.git``."""
    if not doc_id or "\\" in doc_id or doc_id.startswith("/") or not doc_id.endswith(".md"):
        return False
    parts = doc_id.split("/")
    return all(part not in ("", ".", "..", ".git") for part in parts)


def _in_declared_scope(doc_id: str, decl: CategoryDecl) -> bool:
    """Layer 2: id under the category path and inside its full §5.3 scope.

    The platform only checks the ``<category.path>/`` prefix; the CLI tightens
    to depth / exclude / hidden segments so the readable set equals the listed
    set (design §5.4.6 — deliberate, documented difference).
    """
    prefix = f"{decl.path}/"
    if not doc_id.startswith(prefix):
        return False
    relative_parts = doc_id[len(prefix) :].split("/")
    if any(_hidden_or_git(name) or _excluded(decl.exclude, name) for name in relative_parts):
        return False
    return len(relative_parts) - 1 <= decl.depth


def _match_declared_category(doc_id: str, manifest: Manifest) -> CategoryDecl:
    """Layers 1 + 2: the first declared category (declaration order) accepting it."""
    if _path_syntax_ok(doc_id):
        for decl in manifest.categories:
            if _in_declared_scope(doc_id, decl):
                return decl
    raise CliError("doc_not_found", f"document not found: {doc_id}")


def _resolve_document(repo_root: Path, doc_id: str) -> Path:
    """Layer 3: realpath must stay inside the repo root and be a regular file.

    Missing files, directories and symlinks escaping the root all share one
    code, so a caller cannot probe for existence (design §5.4.6 / AC-8). A
    symlink whose target stays inside the root is readable, as on the platform
    (``workspace_file._read_file_under_root`` only rejects realpath escapes).
    """
    try:
        root_real = repo_root.resolve()
        target_real = (repo_root / doc_id).resolve(strict=True)
    except OSError:
        raise CliError("doc_not_found", f"document not found: {doc_id}") from None
    if not target_real.is_relative_to(root_real) or not target_real.is_file():
        raise CliError("doc_not_found", f"document not found: {doc_id}")
    return target_real


def _read_document(target: Path, doc_id: str) -> str:
    """Read one document: 1 MB cap + strict UTF-8 (design §5.4.6)."""
    try:
        if target.stat().st_size > MAX_FILE_BYTES:
            raise CliError("doc_too_large", f"document exceeds {MAX_FILE_BYTES} bytes: {doc_id}")
        return target.read_text(encoding="utf-8")
    except CliError:
        raise
    except (OSError, UnicodeDecodeError) as exc:
        raise CliError("doc_unreadable", f"cannot read document {doc_id}: {exc}") from exc


def cmd_show(repo_root: Path, *, doc_id: str, as_json: bool) -> int:
    manifest = _load_manifest(repo_root)
    _require_categories(manifest)
    decl = _match_declared_category(doc_id, manifest)
    markdown = _read_document(_resolve_document(repo_root, doc_id), doc_id)
    # Full text, not the 4 KiB head: the platform's single-document read does
    # the same, so a late H1 titles `show` but not `list` (design §5.3 rule 7).
    title = first_heading_title(markdown) or PurePosixPath(doc_id).stem
    if as_json:
        emit_json(
            {
                "ok": True,
                "command": "show",
                "data": {
                    "id": doc_id,
                    "title": title,
                    "category": decl.key,
                    "markdown": markdown,
                },
            }
        )
    else:
        # Verbatim body after a three-line header + blank line, so stripping the
        # header makes the output byte-identical to `cat` (design §5.4.6).
        sys.stdout.write(f"category: {decl.key}\nid: {doc_id}\ntitle: {title}\n\n{markdown}")
    return 0


# ---------------------------------------------------------------------------
# `validate`: structure + declared category directory existence (design §5.4.7)
# ---------------------------------------------------------------------------


def _category_directory_violations(repo_root: Path, manifest: Manifest) -> list[Violation]:
    """Category directories must exist, be directories, and stay inside the root.

    This check is unique to `validate` (the platform has no counterpart): the
    other commands treat a missing directory as the `unavailable` state, while
    `validate` names it as a declaration problem (AC-9).
    """
    violations: list[Violation] = []
    root_real = repo_root.resolve()
    for decl in manifest.categories:
        try:
            category_real = (repo_root / decl.path).resolve(strict=True)
        except OSError:
            violations.append(
                Violation(
                    "path",
                    f"category directory does not exist: {decl.path}",
                    category=decl.key,
                )
            )
            continue
        if not category_real.is_relative_to(root_real):
            violations.append(
                Violation(
                    "path",
                    f"category directory escapes the repo root: {decl.path}",
                    category=decl.key,
                )
            )
        elif not category_real.is_dir():
            violations.append(
                Violation(
                    "path",
                    f"category path is not a directory: {decl.path}",
                    category=decl.key,
                )
            )
    return violations


def cmd_validate(repo_root: Path, *, as_json: bool) -> int:
    if not repo_root.is_dir():
        raise CliError("repo_root_invalid", f"not a directory: {repo_root}")
    text = read_manifest_text(repo_root)

    status = "not_onboarded"
    found: list[Violation] = []
    category_count = 0
    if text is not None:
        try:
            manifest = parse_manifest(text)
        except ManifestInvalid as exc:
            status, found = "invalid", exc.violations
        else:
            # No `docs` key = empty category set = not onboarded, not a failure.
            # (`docs.categories: []` is already rejected as invalid above.)
            category_count = len(manifest.categories)
            if not manifest.categories:
                status = "not_onboarded"
            else:
                found = _category_directory_violations(repo_root, manifest)
                status = "invalid" if found else "valid"

    violations = [violation.as_dict() for violation in found]
    if status == "invalid":
        human = [f"INVALID: {len(violations)} violation(s)"]
        human += [
            f"  - [{row['category'] or '-'}] {row['field']}: {row['message']}"
            for row in violations
        ]
    elif status == "valid":
        human = [f"OK: {category_count} categories"]
    else:
        human = ["NOT ONBOARDED"]

    emit_data(
        command="validate",
        as_json=as_json,
        data={"status": status, "violations": violations},
        human=human,
    )
    return 0 if status in ("valid", "not_onboarded") else 1


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tools/docs.py",
        description="Docs semantic access CLI — declared-category listing over `.cortana/docs.yaml`.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--repo-root",
        type=Path,
        default=DEFAULT_REPO_ROOT,
        help=f"repo root the manifest resolves against (default: {DEFAULT_REPO_ROOT}; test seam)",
    )
    common.add_argument(
        "--json", action="store_true", help="emit the stable JSON envelope instead of human text"
    )

    sub.add_parser(
        "categories", parents=[common], help="declared categories with counts and state"
    )
    p_list = sub.add_parser("list", parents=[common], help="list documents in one category")
    p_list.add_argument("--category", required=True, help="declared category key")
    p_find = sub.add_parser(
        "find", parents=[common], help="locate documents by id / file name / title fragment"
    )
    p_find.add_argument("query", help="case-insensitive substring")
    p_search = sub.add_parser(
        "search", parents=[common], help="search declared documents' content line by line"
    )
    p_search.add_argument("query", help="case-insensitive literal substring")
    p_show = sub.add_parser(
        "show", parents=[common], help="read one document: verbatim markdown + metadata"
    )
    p_show.add_argument("id", help="repo-relative document id as returned by `list` / `find`")
    sub.add_parser(
        "validate",
        parents=[common],
        help="validate the declaration and the declared category directories",
    )

    args = parser.parse_args(argv)
    as_json: bool = args.json
    try:
        if args.command == "categories":
            return cmd_categories(args.repo_root, as_json=as_json)
        if args.command == "find":
            return cmd_find(args.repo_root, query=args.query, as_json=as_json)
        if args.command == "search":
            return cmd_search(args.repo_root, query=args.query, as_json=as_json)
        if args.command == "show":
            return cmd_show(args.repo_root, doc_id=args.id, as_json=as_json)
        if args.command == "validate":
            return cmd_validate(args.repo_root, as_json=as_json)
        return cmd_list(args.repo_root, category=args.category, as_json=as_json)
    except CliError as error:
        emit_error(command=args.command, as_json=as_json, error=error)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
