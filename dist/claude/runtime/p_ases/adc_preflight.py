"""Read-only ADC path closure and implementation-scope audit."""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping

from .adc import ADC, ADCError, VerifiedADC, parse_adc
from .execution import ExecutionBinding, is_execution_epoch
from .git import (GitError, changed_paths_between, commit_parents_sha40, current_branch,
                  head_sha40, is_ancestor, run_git, worktree_clean)
from .immutable_object_reads import read_operation


class ADCPreflightError(ValueError):
    pass


SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
REQ = re.compile(r"^REQ-(?:[0-9]+|[A-Z][A-Z0-9]*-[0-9]{3})$")
DOC_LINK = re.compile(r"^(docs/(?:specs|design|testing)/[A-Za-z0-9._/-]+)#([A-Za-z0-9._-]+)$")
TEST_SOURCE = re.compile(r"^tests/[A-Za-z0-9._/-]+$")
RUNTIME_MODULE = re.compile(r"^runtime/p_ases/[A-Za-z0-9._/-]+\.py$")
SUPPORTED_ROOTS = ("runtime/", "tests/", "docs/", "workflow/", "adapters/", "dist/", "tools/")
SUPPORTED_ROOT_FILES = frozenset({"README.md", "README.ja.md"})
TRACE_IDENTITIES = {
    "specification": re.compile(r"^REQ-[A-Z0-9-]+$"),
    "design": re.compile(r"^DES-[A-Z0-9-]+$"),
    "oracle": re.compile(r"^ORA-[A-Z0-9-]+$"),
    "test": re.compile(r"^TST-[A-Z0-9-]+$"),
}
TABLE_HEADINGS = {
    "Requirement path map": ("REQ", "Specification", "Design", "Oracle", "Test",
                             "Executable test source", "Runtime implementation modules"),
    "Path impact classification": ("Path", "Classification", "Reason"),
    "Implementation change boundaries": ("Family", "Record classes", "Restrictions"),
}
BASE_TABLE_HEADINGS = frozenset({"Requirement path map", "Path impact classification"})
PROTECTED_RECORD_PATHS = frozenset({
    ".github/**", ".p_ases/**", "docs/contracts/**",
    "runtime/p_ases/github.py", "runtime/p_ases/git.py", "runtime/p_ases/parent_gate.py",
})
RECORD_CLASSIFICATIONS = frozenset({"edit", "read-only"})
ARTIFACT_ROLES = frozenset({
    "specification", "design", "test-oracle", "test-source", "runtime-module",
    "workflow-guidance", "distribution", "documentation", "status", "adapter", "tool",
})


def artifact_role_matches_path(artifact_role: str, path: str) -> bool:
    """Keep each scope-record role tied to the repository path type it describes."""
    if artifact_role == "specification":
        return path.startswith("docs/specs/")
    if artifact_role == "design":
        return path.startswith("docs/design/")
    if artifact_role == "test-oracle":
        return path.startswith("docs/testing/")
    if artifact_role == "test-source":
        return re.fullmatch(r"tests/(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+\.py", path) is not None
    if artifact_role == "runtime-module":
        return RUNTIME_MODULE.fullmatch(path) is not None
    if artifact_role == "workflow-guidance":
        return path.startswith(("workflow/skills/", "workflow/standards/", "workflow/templates/"))
    if artifact_role == "distribution":
        return path.startswith("dist/")
    if artifact_role == "documentation":
        return path in SUPPORTED_ROOT_FILES
    if artifact_role == "status":
        return path.startswith("docs/status/")
    if artifact_role == "adapter":
        return path.startswith(("adapters/openai/", "adapters/claude/", "adapters/antigravity/"))
    if artifact_role == "tool":
        return path.startswith("tools/")
    return False


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _report(base: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    result["report_sha256"] = hashlib.sha256(_canonical(base)).hexdigest()
    return result


def _path_base(value: str) -> str:
    return value.split("#", 1)[0]


def _safe_repo_path(value: str, *, allow_glob: bool = False) -> str:
    if (not isinstance(value, str) or not value or value.startswith("/") or "\\" in value
            or any(char in value for char in "\x00\r\n?#:%")):
        raise ADCPreflightError(f"unsafe path: {value!r}")
    if allow_glob and value == "dist/**":
        return value
    candidate = value
    family_root = False
    if allow_glob and candidate.endswith("/**"):
        candidate = candidate[:-3]
        family_root = True
    if "*" in candidate or "?" in candidate or "[" in candidate or "]" in candidate:
        raise ADCPreflightError(f"unsupported path pattern: {value}")
    path = PurePosixPath(candidate)
    supported = (candidate in SUPPORTED_ROOT_FILES or candidate.startswith(SUPPORTED_ROOTS)
                 or (family_root and any((candidate + "/").startswith(root) for root in SUPPORTED_ROOTS)))
    if (path.is_absolute() or any(part in {"", ".", ".."} for part in candidate.split("/"))
            or not supported):
        raise ADCPreflightError(f"unsupported repository path: {value}")
    return value


def _outside_fence_sections(text: str) -> dict[str, str]:
    lines = text.splitlines(keepends=True)
    headings: list[tuple[int, int, str]] = []
    fence: tuple[str, int] | None = None
    offset = 0
    for line in lines:
        raw = line.rstrip("\r\n")
        if fence is not None:
            marker, width = fence
            if re.match(rf"^ {{0,3}}{re.escape(marker)}{{{width},}}[ \t]*$", raw):
                fence = None
        else:
            fenced = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", raw)
            if fenced and (fenced.group(1)[0] == "~" or "`" not in fenced.group(2)):
                fence = (fenced.group(1)[0], len(fenced.group(1)))
            else:
                heading = re.match(r"^ {0,3}#{2,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", raw)
                if heading:
                    title = re.sub(r"[ \t]+#+[ \t]*$", "", heading.group(1)).strip()
                    headings.append((offset, offset + len(line), title))
        offset += len(line)
    result: dict[str, str] = {}
    for index, (_start, body_start, title) in enumerate(headings):
        next_start = headings[index + 1][0] if index + 1 < len(headings) else len(text)
        if title in TABLE_HEADINGS:
            if title in result:
                raise ADCPreflightError(f"ADC contains duplicate {title} tables")
            result[title] = text[body_start:next_start]
    return result


def _table_rows(section: str, title: str) -> tuple[list[str], list[list[str]]]:
    rows: list[list[str]] = []
    header: list[str] | None = None
    for raw in section.splitlines():
        line = raw.strip()
        if not line.startswith("|") or not line.endswith("|"):
            continue
        cells = [cell.strip() for cell in line[1:-1].split("|")]
        if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        if header is None:
            header = cells
            continue
        rows.append(cells)
    expected = list(TABLE_HEADINGS[title])
    if header != expected:
        raise ADCPreflightError(f"{title} table must use the canonical columns: {' | '.join(expected)}")
    if any(len(row) != len(expected) for row in rows):
        raise ADCPreflightError(f"{title} table contains a row with the wrong number of columns")
    return expected, rows


def _list_cell(value: str) -> tuple[str, ...]:
    values = tuple(item.strip().strip("`") for item in value.split(";") if item.strip())
    if not values or len(values) != len(set(values)):
        raise ADCPreflightError("path-map cells must be non-empty semicolon-separated unique values")
    return values


def _parse_tables(contract: ADC) -> tuple[dict[str, dict[str, tuple[str, ...]]], dict[str, dict[str, str]]]:
    text = contract.content.decode("utf-8", errors="strict")
    sections = _outside_fence_sections(text)
    if BASE_TABLE_HEADINGS - sections.keys():
        missing = sorted(BASE_TABLE_HEADINGS - sections.keys())
        raise ADCPreflightError("candidate ADC is missing required table(s): " + ", ".join(missing))
    _header, map_rows = _table_rows(sections["Requirement path map"], "Requirement path map")
    maps: dict[str, dict[str, tuple[str, ...]]] = {}
    for row in map_rows:
        requirement, spec, design, oracle, test, sources, modules = row
        if not REQ.fullmatch(requirement) or requirement in maps:
            raise ADCPreflightError("Requirement path map has an invalid or duplicate REQ row")
        maps[requirement] = {
            "specification": _list_cell(spec),
            "design": _list_cell(design),
            "oracle": _list_cell(oracle),
            "test": _list_cell(test),
            "sources": _list_cell(sources),
            "modules": _list_cell(modules),
        }
    if set(maps) != set(contract.requirement_ids):
        raise ADCPreflightError("Requirement path map rows must match the ADC REQ set exactly")

    _header, class_rows = _table_rows(sections["Path impact classification"], "Path impact classification")
    classifications: dict[str, dict[str, str]] = {}
    for path, classification, reason in class_rows:
        path = _safe_repo_path(path, allow_glob=True)
        normalized = _path_base(path)
        if normalized in classifications:
            raise ADCPreflightError(f"path is classified more than once: {normalized}")
        value = classification.strip().lower()
        if value == "edit (generated only)" and path == "dist/**":
            kind, qualifier = "edit", "generated only"
        elif value in {"edit", "read-only"}:
            kind, qualifier = value, ""
        else:
            raise ADCPreflightError(f"unsupported path classification for {path}: {classification}")
        if not reason.strip():
            raise ADCPreflightError(f"path classification needs a reason: {path}")
        classifications[normalized] = {"classification": kind, "reason": reason.strip(), "qualifier": qualifier}
    if not classifications:
        raise ADCPreflightError("Path impact classification table is empty")
    _parse_implementation_boundaries(contract, required=False)
    return maps, classifications


def _path_tokens(text: str) -> tuple[str, ...]:
    matches = re.findall(
        r"(?<![A-Za-z0-9_.-])(?:\.(?:github|p_ases)/(?:[A-Za-z0-9_.-]+/)*(?:[A-Za-z0-9_.-]+|\*\*)|"
        r"(?:runtime|tests|docs|workflow|adapters|dist|tools)/(?:[A-Za-z0-9_.-]+/)*(?:[A-Za-z0-9_.-]+|\*\*))",
        text,
    )
    return tuple(dict.fromkeys(value.rstrip(".,;:") for value in matches))


def _parse_implementation_boundaries(contract: ADC, *, required: bool = False) -> tuple[dict[str, Any], ...]:
    text = contract.content.decode("utf-8", errors="strict")
    sections = _outside_fence_sections(text)
    boundary_section = sections.get("Implementation change boundaries")
    if boundary_section is None:
        if required:
            raise ADCPreflightError("new candidate ADC must include an Implementation change boundaries table")
        return ()
    _header, rows = _table_rows(boundary_section, "Implementation change boundaries")
    if not rows:
        raise ADCPreflightError("Implementation change boundaries table is empty")
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    protected: set[str] = set()
    for raw_family, raw_classes, restrictions in rows:
        families = _list_cell(raw_family)
        classes_raw = tuple(item.strip().lower() for item in raw_classes.split(";") if item.strip())
        classes: set[str] = set()
        generated_only = False
        for value in classes_raw:
            if value == "edit (generated only)":
                classes.add("edit")
                generated_only = True
            elif value in RECORD_CLASSIFICATIONS:
                classes.add(value)
            else:
                raise ADCPreflightError(f"unsupported scope-record class: {value}")
        if not classes or not restrictions.strip():
            raise ADCPreflightError("each implementation boundary needs record classes and restrictions")
        for family in families:
            _safe_repo_path(family, allow_glob=True)
            if family != "dist/**" and not family.endswith("/**") and family not in SUPPORTED_ROOT_FILES:
                raise ADCPreflightError(f"implementation boundary is not an exact path family: {family}")
            if family in seen:
                raise ADCPreflightError(f"implementation boundary is duplicated: {family}")
            seen.add(family)
            result.append({"family": family, "classes": tuple(sorted(classes)),
                           "generated_only": generated_only, "restrictions": restrictions.strip()})
        for line in restrictions.splitlines():
            if any(word in line.lower() for word in ("protected", "excluded", "outside")):
                protected.update(_path_tokens(line))
    # Global protected roots/paths are stated separately from the boundary table.
    for line in boundary_section.splitlines():
        lower = line.lower()
        if "outside the editable record boundary" in lower or "protected exclusions" in lower:
            protected.update(_path_tokens(line))
    protected.update(path for path in PROTECTED_RECORD_PATHS if path in text)
    for path in protected:
        if path in PROTECTED_RECORD_PATHS:
            continue
        _safe_repo_path(path, allow_glob=True)
    for path in sorted(seen):
        allowed = next(row for row in result if row["family"] == path)
        prefix = path[:-2] if path.endswith("/**") else path
        if any(item != path and item.startswith(prefix) for item in seen):
            raise ADCPreflightError("Implementation change boundary families overlap")
        if allowed["generated_only"] and path != "dist/**":
            raise ADCPreflightError("generated-only classification is valid only for dist/**")
    protected_paths = tuple(sorted(protected))
    return tuple({**row, "protected_paths": protected_paths} for row in result)


def boundary_allows(contract: ADC, path: str, classification: str) -> bool:
    boundaries = _parse_implementation_boundaries(contract, required=True)
    protected_paths = set(boundaries[0].get("protected_paths", PROTECTED_RECORD_PATHS))
    if any(_matches_family(path, protected) for protected in protected_paths):
        return False
    rules = [row for row in boundaries if _matches_family(path, row["family"])]
    if len(rules) != 1:
        return False
    if classification not in rules[0]["classes"]:
        return False
    explicit = _parse_tables(contract)[1]
    exact = explicit.get(_path_base(path))
    if exact is not None:
        return exact["classification"] == classification
    return True


def _matches_family(path: str, family: str) -> bool:
    if family.endswith("/**"):
        return path.startswith(family[:-2])
    return path == family


def _validate_initial_boundary_scope(contract: ADC, classifications: Mapping[str, Mapping[str, str]]) -> None:
    boundaries = _parse_implementation_boundaries(contract, required=True)
    initial_edits = set(_extract_inline_paths(contract.section("exact_changes")))
    for path in sorted(initial_edits):
        if not any(_matches_family(path, row["family"]) for row in boundaries):
            raise ADCPreflightError(f"initial edit path is outside implementation boundaries: {path}")
        if path == "dist/**":
            continue
        if "*" in path:
            raise ADCPreflightError(f"initial edit path pattern is not permitted: {path}")
        if _path_base(path) != path:
            raise ADCPreflightError(f"initial edit path must be exact: {path}")
        protected_paths = set(boundaries[0].get("protected_paths", PROTECTED_RECORD_PATHS))
        if any(_matches_family(path, protected) for protected in protected_paths):
            raise ADCPreflightError(f"initial edit path is protected: {path}")
        classification = _path_class(path, classifications)
        if classification is None or classification["classification"] != "edit":
            raise ADCPreflightError(f"initial edit path is not classified as edit: {path}")
        if not boundary_allows(contract, path, "edit"):
            raise ADCPreflightError(f"initial edit path is not permitted by its boundary family: {path}")


def _path_class(path: str, classifications: Mapping[str, Mapping[str, str]]) -> Mapping[str, str] | None:
    direct = classifications.get(_path_base(path))
    if direct is not None:
        return direct
    for pattern, row in classifications.items():
        if pattern.endswith("/**") and path.startswith(pattern[:-2]):
            return row
    return None


def _extract_inline_paths(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(re.findall(
        r"`((?:(?:runtime|tests|docs|workflow|adapters|dist|tools)/[^`]+|README(?:\.ja)?\.md))`", text,
    )))


def _validate_exact_changes(contract: ADC, classifications: Mapping[str, Mapping[str, str]]) -> None:
    sections = _outside_fence_sections(contract.content.decode("utf-8", errors="strict"))
    exact_body = contract.section("exact_changes")
    artifact_body = contract.section("artifact_impact")
    positive_refs: set[str] = set()
    for line in exact_body.splitlines():
        lower = line.lower()
        if "unless implementation proves" in lower or lower.lstrip().startswith(("- do not", "do not")):
            continue
        positive_line = re.split(r"(?i)\.\s+(?:do not|never)", line, maxsplit=1)[0]
        positive_lower = positive_line.lower()
        if "python " in positive_lower or "runtime:" not in positive_lower and not any(
                word in positive_lower for word in ("update", "add", "distribution", "generate")
        ):
            continue
        positive_refs.update(_path_base(path) for path in _extract_inline_paths(positive_line))
    artifact_refs = {_path_base(path) for path in _extract_inline_paths(artifact_body)}
    has_doc_cross_reference = ("documentation paths listed in the artifact impact" in exact_body.lower()
                               and "test sources" in exact_body.lower())
    for path, row in classifications.items():
        if row["classification"] != "edit":
            continue
        if path == "dist/**" and (
                "dist/**" in exact_body
                or "python tools/build_dist.py" in exact_body and "generated distribution" in exact_body.lower()):
            continue
        if path in positive_refs or path in artifact_refs:
            continue
        if path.startswith("tests/") and has_doc_cross_reference:
            continue
        if path.startswith(("docs/", "workflow/", "adapters/")) and has_doc_cross_reference:
            continue
        raise ADCPreflightError(f"edit path is not declared by Exact changes or Artifact impact: {path}")
    for path in positive_refs:
        row = _path_class(path, classifications)
        if row is None:
            raise ADCPreflightError(f"Exact changes contains an unclassified path: {path}")
        if row["classification"] != "edit":
            raise ADCPreflightError(f"Exact changes contains a read-only path: {path}")


def _relative_link_set(cell: str, *, requirement: str, role: str) -> set[str]:
    values = set()
    entries = _list_cell(cell) if isinstance(cell, str) else tuple(cell)
    for value in entries:
        if role in {"specification", "design", "oracle", "test"}:
            match = DOC_LINK.fullmatch(value)
            if match is None:
                raise ADCPreflightError(f"{requirement} {role} entry must be a repository Markdown path with an anchor")
            values.add(value)
        elif role == "sources":
            if not TEST_SOURCE.fullmatch(value):
                raise ADCPreflightError(f"{requirement} executable source must be under tests/: {value}")
            values.add(value)
        elif role == "modules":
            if not RUNTIME_MODULE.fullmatch(value):
                raise ADCPreflightError(f"{requirement} runtime implementation module is invalid: {value}")
            values.add(value)
    return values


def _markdown_anchors(text: str) -> set[str]:
    anchors = set(re.findall(r'<a\s+id=["\']([^"\']+)["\']\s*>\s*</a>', text, re.IGNORECASE))
    anchors.update(re.findall(r"^\s*<a\s+id=[\"']([^\"']+)[\"']\s*/?>\s*$", text, re.MULTILINE | re.IGNORECASE))
    for line in text.splitlines():
        heading = re.match(r"^ {0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not heading:
            continue
        title = re.sub(r"<[^>]+>", "", heading.group(1)).lower()
        title = re.sub(r"`([^`]*)`", r"\1", title)
        title = re.sub(r"[^\w\- ]", "", title, flags=re.UNICODE).strip()
        anchors.add(re.sub(r"\s+", "-", title))
    return anchors


def _anchor_section(text: str, anchor: str) -> str | None:
    match = re.search(rf'<a\s+id=["\']{re.escape(anchor)}["\']\s*>\s*</a>', text, re.IGNORECASE)
    if match is None:
        return None
    following = text[match.end():]
    heading = re.search(r"^(#{1,6})\s+.+$", following, re.MULTILINE)
    if heading is None:
        return None
    level = len(heading.group(1))
    start = heading.end()
    next_heading = re.search(rf"^#{{1,{level}}}\s+.+$", following[start:], re.MULTILINE)
    end = len(following) if next_heading is None else start + next_heading.start()
    return following[start:end]


def _repo_bytes(root: Path, path: str, content_reader: Callable[[str], bytes] | None = None) -> bytes:
    path = _safe_repo_path(path)
    if content_reader is not None:
        try:
            content = content_reader(path)
        except Exception as exc:
            raise ADCPreflightError(f"repository file is missing or unsafe: {path}") from exc
        if not isinstance(content, bytes):
            raise ADCPreflightError(f"repository file reader returned non-bytes for {path}")
        return content
    local = root
    for component in PurePosixPath(path).parts:
        local = local / component
        if local.is_symlink():
            raise ADCPreflightError(f"repository file is missing or unsafe: {path}")
    if not local.is_file():
        raise ADCPreflightError(f"repository file is missing or unsafe: {path}")
    try:
        return local.read_bytes()
    except OSError as exc:
        raise ADCPreflightError(f"repository file is unreadable: {path}") from exc


def _traceability_rows(root: Path, requirement: str,
                       content_reader: Callable[[str], bytes] | None = None) -> list[list[str]]:
    try:
        text = _repo_bytes(root, "docs/testing/traceability.md", content_reader).decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise ADCPreflightError("canonical traceability matrix is not valid UTF-8") from exc
    rows: list[list[str]] = []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and re.search(rf"\[{re.escape(requirement)}\]\(", cells[0]):
            rows.append(cells)
    return rows


def _repo_text(root: Path, path: str, content_reader: Callable[[str], bytes] | None = None) -> str:
    try:
        return _repo_bytes(root, path, content_reader).decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise ADCPreflightError(f"repository Markdown is not valid UTF-8: {path}") from exc


def _links_in_cell(cell: str) -> list[tuple[str, str]]:
    return re.findall(r"\[([^]]+)\]\(([^)]+)\)", cell)


def _local_design_links(root: Path, target: str,
                        content_reader: Callable[[str], bytes] | None = None) -> set[str]:
    path, _anchor = target.split("#", 1)
    try:
        text = _repo_bytes(root, path, content_reader).decode("utf-8", errors="strict")
    except (ADCPreflightError, UnicodeError):
        return set()
    links: set[str] = set()
    for _label, destination in _links_in_cell(text):
        if destination.startswith(("http://", "https://", "/")) or "#" not in destination:
            continue
        file_part, anchor = destination.split("#", 1)
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), file_part)) if file_part else path
        if resolved.startswith("docs/design/") and anchor:
            links.add(f"{resolved}#{anchor}")
    return links


def _normalize_matrix_link(destination: str, role: str) -> str:
    if role == "sources":
        if destination.startswith("../../tests/"):
            return "tests/" + destination.removeprefix("../../tests/")
        return destination
    if destination.startswith("#"):
        return "docs/testing/traceability.md" + destination
    if destination.startswith(("http://", "https://", "/")):
        return destination
    if destination.startswith("docs/"):
        path = destination
    else:
        file_path, separator, anchor = destination.partition("#")
        if not file_path:
            file_path = "traceability.md"
        path = posixpath.normpath(posixpath.join("docs/testing", file_path))
        if separator:
            return f"{path}#{anchor}"
        return path
    if "#" not in path:
        return path
    file_path, anchor = path.split("#", 1)
    return f"{file_path}#{anchor}"


def _validate_traceability(root: Path, requirement: str, mapping: Mapping[str, tuple[str, ...]],
                           classifications: Mapping[str, Mapping[str, str]],
                           scoped_modules: Mapping[str, set[str]] | None = None,
                           content_reader: Callable[[str], bytes] | None = None) -> tuple[list[str], list[str]]:
    rows = _traceability_rows(root, requirement, content_reader)
    mapped = {role: set(_relative_link_set(mapping[role], requirement=requirement, role=role))
              for role in ("specification", "design", "oracle", "test", "sources", "modules")}
    if not rows:
        missing_sources: list[str] = []
        for source in mapped["sources"]:
            try:
                _repo_bytes(root, source, content_reader)
            except ADCPreflightError:
                missing_sources.append(source)
        if missing_sources:
            raise ADCPreflightError(
                f"{requirement} executable test source missing or unsafe: {', '.join(sorted(missing_sources))}"
            )
        doc_paths = [target for role in ("specification", "design", "oracle", "test")
                     for target in mapped[role]]
        missing_plan_anchor = False
        for target in doc_paths:
            path, anchor = target.split("#", 1)
            try:
                text = _repo_text(root, path, content_reader)
            except ADCPreflightError:
                missing_plan_anchor = True
                continue
            if anchor not in _markdown_anchors(text):
                missing_plan_anchor = True
        if not missing_plan_anchor:
            raise ADCPreflightError(f"{requirement} has no traceability row although all mapped anchors already exist")
        return ["planned mapping; traceability row and one or more anchors are not committed yet"], []

    actual: dict[str, set[str]] = {key: set() for key in ("specification", "design", "oracle", "test", "sources")}
    for row in rows:
        if len(row) < 5:
            raise ADCPreflightError(f"traceability row for {requirement} is malformed")
        cells_by_role = dict(zip(("specification", "design", "oracle", "test", "sources"), row[:5]))
        for role, cell in cells_by_role.items():
            links = _links_in_cell(cell)
            if role == "sources":
                selected = [(label, dest) for label, dest in links if dest.startswith("../../tests/")]
                if not selected:
                    raise ADCPreflightError(f"traceability row for {requirement} has no executable test source")
            else:
                accepted = TRACE_IDENTITIES[role]
                selected = [(label, dest) for label, dest in links if accepted.fullmatch(label)]
                if role == "specification":
                    selected = [(label, dest) for label, dest in selected if label == requirement]
                if role in {"oracle", "test"} and len(selected) != 1:
                    raise ADCPreflightError(f"traceability row for {requirement} needs exactly one {role} link")
                if role in {"specification", "design"} and not selected:
                    raise ADCPreflightError(f"traceability row for {requirement} is missing its {role} link")
            for _label, destination in selected:
                actual[role].add(_normalize_matrix_link(destination, role))

    for role in ("specification", "oracle", "test", "sources"):
        if actual[role] != mapped[role]:
            missing = sorted(actual[role] - mapped[role])
            unreferenced = sorted(mapped[role] - actual[role])
            raise ADCPreflightError(
                f"{requirement} {role} path map differs from all matching traceability rows "
                f"(missing={missing}, unreferenced={unreferenced})"
            )
    # The canonical matrix owns one stable Design ID per row. Additional ADC-mapped
    # design artifacts are allowed only when that artifact explicitly links back
    # to a Design target owned by the matching traceability rows.
    if not actual["design"].issubset(mapped["design"]):
        missing = sorted(actual["design"] - mapped["design"])
        raise ADCPreflightError(f"{requirement} design path map omits traceability owners: {missing}")
    for secondary in sorted(mapped["design"] - actual["design"]):
        if not (_local_design_links(root, secondary, content_reader) & actual["design"]):
            raise ADCPreflightError(
                f"{requirement} secondary design path has no explicit link to a traceability-owned design: {secondary}"
            )

    blockers: list[str] = []
    for role in ("specification", "design", "oracle", "test"):
        for target in sorted(mapped[role]):
            path, anchor = target.split("#", 1)
            try:
                text = _repo_text(root, path, content_reader)
            except ADCPreflightError:
                blockers.append(f"{requirement} {role} file missing or unsafe: {path}")
                continue
            if anchor not in _markdown_anchors(text):
                blockers.append(f"{requirement} {role} anchor missing: {target}")
    for source in sorted(mapped["sources"]):
        try:
            _repo_bytes(root, source, content_reader)
        except ADCPreflightError:
            blockers.append(f"{requirement} executable test source missing or unsafe: {source}")
    for module in sorted(mapped["modules"]):
        classification = _path_class(module, classifications)
        if classification is None:
            blockers.append(f"{requirement} runtime module is unclassified: {module}")
        elif content_reader is None:
            local = root / module
            if ((local.is_symlink() or not local.is_file())
                    and classification["classification"] != "edit"):
                blockers.append(f"{requirement} read-only runtime module missing or unsafe: {module}")
        else:
            try:
                _repo_bytes(root, module, content_reader)
            except ADCPreflightError:
                blockers.append(f"{requirement} runtime module missing or unsafe: {module}")

    design_modules: set[str] = set()
    for target in sorted(mapped["design"]):
        path, anchor = target.split("#", 1)
        try:
            text = _repo_text(root, path, content_reader)
        except ADCPreflightError:
            continue
        section = _anchor_section(text, anchor)
        if section is None:
            continue
        pattern = re.compile(rf"(?im)^\s*[-*]?\s*Implementation modules for {re.escape(requirement)}:\s*(.*?)\s*$")
        lines = pattern.findall(section)
        if not lines:
            blockers.append(f"{requirement} design anchor has no implementation-module mapping: {target}")
        for line in lines:
            declared = re.findall(r"`([^`]+)`", line)
            if not declared and line.strip().casefold() not in {"none", "n/a"}:
                blockers.append(f"{requirement} design implementation-module mapping is malformed: {target}")
            for value in declared:
                if not RUNTIME_MODULE.fullmatch(value):
                    blockers.append(
                        f"{requirement} design implementation-module mapping contains an invalid path: {target}"
                    )
                else:
                    design_modules.add(value)
    expected_modules = mapped["modules"] | set((scoped_modules or {}).get(requirement, set()))
    if design_modules != expected_modules:
        blockers.append(
            f"{requirement} design implementation modules differ from ADC map "
            f"(design={sorted(design_modules)}, approved={sorted(expected_modules)})"
        )
    return [], blockers


def _build_scoped_paths(contract: ADC, *, allow_legacy: bool) -> tuple[
        dict[str, dict[str, tuple[str, ...]]], dict[str, dict[str, str]], bool]:
    text = contract.content.decode("utf-8", errors="strict")
    table_presence = set(_outside_fence_sections(text))
    if BASE_TABLE_HEADINGS.issubset(table_presence):
        maps, classifications = _parse_tables(contract)
        _validate_exact_changes(contract, classifications)
        if "Implementation change boundaries" in table_presence:
            _validate_initial_boundary_scope(contract, classifications)
        for requirement, mapping in maps.items():
            for role in ("specification", "design", "oracle", "test", "sources", "modules"):
                _relative_link_set(mapping[role], requirement=requirement, role=role)
                for path in mapping[role]:
                    base = _path_base(path)
                    if _path_class(base, classifications) is None:
                        raise ADCPreflightError(f"{requirement} path is unclassified: {base}")
        return maps, classifications, False
    if not allow_legacy:
        raise ADCPreflightError("candidate ADC must include Requirement path map and Path impact classification tables")
    sections = _outside_fence_sections(text)
    exact = contract.section("exact_changes")
    negative = {"do not", "never", "unless"}
    edits: set[str] = set()
    for line in exact.splitlines():
        lower = line.lower()
        if any(word in lower for word in negative):
            continue
        edits.update(_path_base(path) for path in _extract_inline_paths(line))
    if not edits:
        raise ADCPreflightError("legacy Exact changes has no unambiguous explicit edit paths")
    readonly: set[str] = set()
    artifact = contract.section("artifact_impact")
    for line in artifact.splitlines():
        lower = line.lower()
        if "read-only" in lower or "readonly" in lower:
            readonly.update(_path_base(path) for path in _extract_inline_paths(line))
    if edits & readonly:
        raise ADCPreflightError("legacy ADC classifies the same path as edit and read-only")
    classifications: dict[str, dict[str, str]] = {}
    for path in sorted(edits | readonly):
        _safe_repo_path(path)
        classifications[path] = {
            "classification": "edit" if path in edits else "read-only",
            "reason": "legacy Exact changes" if path in edits else "explicit legacy Artifact impact read-only declaration",
            "qualifier": "",
        }
    maps = {requirement: {key: () for key in ("specification", "design", "oracle", "test", "sources", "modules")}
            for requirement in contract.requirement_ids}
    return maps, classifications, True


def effective_requirement_scope(
    root: Path,
    contract: ADC,
    entries: Any,
    *,
    content_reader: Callable[[str], bytes] | None = None,
) -> tuple[dict[str, dict[str, tuple[str, ...]]], dict[str, dict[str, str]]]:
    """Combine the immutable ADC maps with verified scope-record entries.

    Documentation and test-source entries must resolve to exact links in every
    matching traceability row. Runtime modules are resolved by the mapped Design
    anchor's implementation-module declaration. Other artifact roles contribute
    path classes but do not impersonate traceability artifacts.
    """
    maps, raw_classes, legacy = _build_scoped_paths(contract, allow_legacy=True)
    if legacy and entries:
        raise ADCPreflightError("legacy ADCs cannot consume implementation-scope records")
    effective_maps = {
        requirement: {role: tuple(values) for role, values in mapping.items()}
        for requirement, mapping in maps.items()
    }
    classifications = {path: dict(row) for path, row in raw_classes.items()}
    if not isinstance(entries, (list, tuple)):
        raise ADCPreflightError("verified scope-record entries must be a sequence")
    seen_paths: set[str] = set()
    role_targets = {
        "specification": ("specification",),
        "design": ("design",),
        "test-oracle": ("oracle", "test"),
        "test-source": ("sources",),
        "runtime-module": ("modules",),
    }

    def resolve_matrix_targets(requirement: str, map_role: str, path: str) -> set[str]:
        role_index = {"specification": 0, "design": 1, "oracle": 2, "test": 3, "sources": 4}[map_role]
        targets: set[str] = set()
        for row in _traceability_rows(root, requirement, content_reader):
            if len(row) < 5:
                raise ADCPreflightError(f"traceability row for {requirement} is malformed")
            for label, destination in _links_in_cell(row[role_index]):
                if map_role == "specification" and label != requirement:
                    continue
                if map_role == "sources":
                    if not destination.startswith("../../tests/"):
                        continue
                elif not TRACE_IDENTITIES[map_role].fullmatch(label):
                    continue
                normalized = _normalize_matrix_link(destination, map_role)
                if _path_base(normalized) == path:
                    targets.add(normalized)
        return targets

    for entry in entries:
        if not isinstance(entry, Mapping):
            raise ADCPreflightError("verified scope-record entry is malformed")
        requirement, artifact_role = entry.get("requirement"), entry.get("artifact_role")
        classification, raw_path = entry.get("classification"), entry.get("path")
        if (not isinstance(requirement, str) or requirement not in effective_maps
                or not isinstance(artifact_role, str) or artifact_role not in ARTIFACT_ROLES
                or classification not in RECORD_CLASSIFICATIONS):
            raise ADCPreflightError("verified scope-record entry has an unknown REQ, role, or classification")
        path = _safe_repo_path(raw_path)
        if not artifact_role_matches_path(artifact_role, path):
            raise ADCPreflightError(f"scope-record artifact role {artifact_role} does not match path type: {path}")
        if path in seen_paths:
            raise ADCPreflightError(f"verified scope-record path is duplicated: {path}")
        seen_paths.add(path)
        if not boundary_allows(contract, path, classification):
            raise ADCPreflightError(f"verified scope-record class conflicts with ADC boundaries: {path}")
        existing = raw_classes.get(path)
        if existing is not None and existing["classification"] != classification:
            raise ADCPreflightError(f"verified scope-record class conflicts with ADC path class: {path}")
        classifications[path] = {
            "classification": classification,
            "reason": str(entry.get("reason", "verified implementation-scope record")),
            "qualifier": "",
        }

        mapped_roles = role_targets.get(artifact_role)
        if mapped_roles is None:
            effective_maps[requirement][artifact_role] = tuple(sorted(
                set(effective_maps[requirement].get(artifact_role, ())) | {path},
            ))
            continue

        resolved_roles: dict[str, set[str]] = {}
        for map_role in mapped_roles:
            targets = ({path} if map_role == "modules" else
                       resolve_matrix_targets(requirement, map_role, path))
            if len(targets) > 1:
                raise ADCPreflightError(
                    f"scope-record {artifact_role} path has ambiguous {map_role} anchors in traceability: {path}"
                )
            resolved_roles[map_role] = targets
        if artifact_role == "test-oracle":
            resolved_roles = {role: targets for role, targets in resolved_roles.items() if targets}
            if not resolved_roles:
                raise ADCPreflightError(
                    f"scope-record test-oracle path is not linked by the matching traceability rows: {path}"
                )
        elif any(not targets for targets in resolved_roles.values()):
            raise ADCPreflightError(
                f"scope-record {artifact_role} path is not linked by the matching traceability rows: {path}"
            )
        for map_role, additions in resolved_roles.items():
            effective_maps[requirement][map_role] = tuple(sorted(
                set(effective_maps[requirement][map_role]) | additions,
            ))
    return effective_maps, classifications


def _scope_summary(classifications: Mapping[str, Mapping[str, str]]) -> tuple[list[str], list[str]]:
    edits = sorted(path for path, row in classifications.items() if row["classification"] == "edit")
    readonly = sorted(path for path, row in classifications.items() if row["classification"] == "read-only")
    if set(edits) & set(readonly):
        raise ADCPreflightError("edit and read-only path sets overlap")
    return edits, readonly


def candidate_preflight(root: Path, raw: bytes, repository: str, issue_number: int) -> dict[str, Any]:
    """Build a deterministic, write-free report over exact candidate bytes and source HEAD."""
    root = Path(root).resolve()
    digest = hashlib.sha256(raw).hexdigest() if isinstance(raw, bytes) else None
    blockers: list[str] = []
    try:
        source_head = head_sha40(root)
    except GitError as exc:
        source_head = None
        blockers.append(f"source HEAD unavailable: {exc}")
    try:
        if not worktree_clean(root):
            blockers.append("candidate preflight requires a clean source worktree")
    except GitError as exc:
        blockers.append(f"source worktree status unavailable: {exc}")
    req_reports: list[dict[str, Any]] = []
    path_classes: list[dict[str, str]] = []
    boundary_reports: list[dict[str, Any]] = []
    try:
        contract = parse_adc(raw, repository, issue_number)
        maps, classifications, legacy = _build_scoped_paths(contract, allow_legacy=False)
        edits, readonly = _scope_summary(classifications)
        _validate_exact_changes(contract, classifications)
        boundaries = _parse_implementation_boundaries(contract, required=True)
        _validate_initial_boundary_scope(contract, classifications)
        boundary_reports = [{"family": row["family"], "classes": list(row["classes"]),
                             "generated_only": row["generated_only"],
                             "restrictions": row["restrictions"]} for row in boundaries]
        for path, row in sorted(classifications.items()):
            path_classes.append({"path": path, **row})
        for requirement in contract.requirement_ids:
            mapping = maps[requirement]
            planned, req_blockers = _validate_traceability(root, requirement, mapping, classifications)
            req_reports.append({
                "requirement": requirement,
                "traceability_rows": len(_traceability_rows(root, requirement)),
                "paths": {key: list(mapping[key]) for key in sorted(mapping)},
                "planned": bool(planned),
                "notes": planned,
                "blockers": req_blockers,
            })
            blockers.extend(req_blockers)
        if legacy:
            blockers.append("candidate ADC cannot use the approved-legacy compatibility fallback")
    except (ADCError, ADCPreflightError, OSError, UnicodeError) as exc:
        edits, readonly = [], []
        blockers.append(str(exc))
    base = {
        "schema": "PASES_ADC_SCOPE_PREFLIGHT_V1",
        "status": "PASS" if not blockers else "BLOCKED",
        "repository": repository,
        "issue": issue_number,
        "candidate_sha256": digest,
        "source_head_sha40": source_head,
        "requirements": req_reports,
        "path_classes": path_classes,
        "implementation_boundaries": boundary_reports,
        "edit_paths": edits,
        "read_only_paths": readonly,
        "blockers": sorted(set(blockers)),
        "writes_performed": 0,
    }
    return _report(base)


def _initial_edit_paths(contract: Any, classifications: Mapping[str, Mapping[str, str]]) -> set[str]:
    """Include explicitly named, edit-classified artifact-impact paths."""
    paths = set(_extract_inline_paths(contract.section("exact_changes")))
    for path in _extract_inline_paths(contract.section("artifact_impact")):
        row = _path_class(path, classifications)
        if row is not None and row["classification"] == "edit":
            paths.add(path)
    return paths


def _scope_paths_with_base_integrations(root: Path, binding: Any, github: Any,
                                        initial_head: str, current_head: str) -> tuple[set[str], list[dict]]:
    """Exclude only tree entries proven to come from the bound base branch."""
    from .work import WorkError, _readback_pull, read_pr_binding_history
    from .github import GitHubError
    from .execution import execution_identity_base

    def paths_between(left: str, right: str) -> set[str]:
        return set(changed_paths_between(root, left, right)) | set(changed_paths_between(root, right, left))

    net = paths_between(initial_head, current_head)
    if github is None:
        return net, []
    try:
        history = read_pr_binding_history(root, binding.issue_number, github=github)
        if not history:
            return net, []
        latest = history[-1][1]
        base_ref, frozen_base = execution_identity_base(binding)
        branch_ref = binding.branch_ref
        if (not isinstance(base_ref, str) or current_branch(root) != branch_ref
                or latest.repository.casefold() != binding.repository.casefold()
                or latest.issue_number != binding.issue_number or latest.branch_ref != branch_ref
                or latest.base_sha40 != frozen_base
                or (getattr(binding, "pr_number", latest.pr_number) != latest.pr_number)
                or not is_ancestor(root, latest.pr_head_sha40, current_head)):
            raise ADCPreflightError("PRBinding identity or forward HEAD differs from the execution binding")
        effective_base = latest.current_base_sha40 or frozen_base
        pull = github.pull_request(latest.pr_number)
        from .issue_association import parse_issue_association
        mode = parse_issue_association(pull.get("body"), binding.issue_number)
        _readback_pull(github, pull, repository=binding.repository, issue_number=binding.issue_number,
                       base_ref=base_ref, base_sha40=effective_base, head_ref=branch_ref,
                       head_sha40=current_head, expected_association_mode=mode)
        initial_proof = getattr(latest, "initial_base_proof", None)
        integrations = [item for _path, item in history if item.main_integration_sha256 is not None]
        approved_merges: dict[str, str] = {}
        if integrations:
            if not is_execution_epoch(binding):
                raise ADCPreflightError("base integration requires a verified execution epoch")
            from .main_integration import validate_main_integration_history
            for item in integrations:
                proof = validate_main_integration_history(
                    root, github, repository=binding.repository, issue_number=binding.issue_number,
                    execution_epoch=binding, pr_binding=item,
                )
                if proof.base_ref != base_ref:
                    raise ADCPreflightError("base integration refers to a different base branch")
                approved_merges[proof.merge_head_sha40] = proof.new_effective_base_sha40
        commits = run_git(root, "rev-list", "--first-parent", "--reverse",
                          f"{initial_head}..{current_head}").splitlines()
        parent = initial_head
        segment_start = initial_head
        issue_paths: set[str] = set()
        inherited: set[str] = set()
        edges: list[dict] = []
        initial_merge_used = False
        for commit in commits:
            parents = commit_parents_sha40(root, commit)
            if not parents or parents[0] != parent:
                raise ADCPreflightError("execution history does not follow the first parent")
            changed = paths_between(parent, commit)
            if len(parents) > 1:
                issue_paths.update(paths_between(segment_start, parent))
                base = approved_merges.get(commit)
                # An initial-base observation covers only the first integration
                # of that base before the recorded initial PR HEAD.
                if base is None and initial_proof is not None and len(parents) == 2:
                    if (not initial_merge_used and parents[1] == initial_proof.current_base_sha40
                            and (is_ancestor(root, commit, initial_proof.initial_head_sha40)
                                 or is_ancestor(root, initial_proof.initial_head_sha40, parent))
                            and not is_ancestor(root, parents[1], parent)):
                        base = parents[1]
                        initial_merge_used = True
                if len(parents) != 2 or base != parents[1]:
                    raise ADCPreflightError("merge lacks verified base integration evidence")
                inherited_here = changed - paths_between(base, commit)
                inherited.update(inherited_here)
                issue_paths.update(changed - inherited_here)
                edges.append({"merge_sha40": commit, "base_sha40": base,
                              "inherited_paths": sorted(inherited_here)})
                segment_start = commit
            parent = commit
        if parent != current_head:
            raise ADCPreflightError("execution history does not reach current HEAD")
        issue_paths.update(paths_between(segment_start, current_head))
        return (net - inherited) | issue_paths, edges
    except (WorkError, GitHubError, GitError, ValueError) as exc:
        if isinstance(exc, ADCPreflightError):
            raise
        raise ADCPreflightError(f"base integration evidence cannot be verified: {exc}") from exc


def approved_path_scope(root: Path, verified_adc: VerifiedADC, binding: Any,
                        github: Any | None = None) -> dict[str, Any]:
    """Audit the complete committed diff from the immutable V1 binding start."""
    with read_operation() as context:
        context.metrics.stage("approved_path_scope", 1)
        return _approved_path_scope(root, verified_adc, binding,
                                    context.client(github) if github is not None else None)


def _approved_path_scope(root: Path, verified_adc: VerifiedADC, binding: Any,
                         github: Any | None = None) -> dict[str, Any]:
    root = Path(root).resolve()
    blockers: list[str] = []
    initial_head: str | None = None
    record_edit_paths: set[str] = set()
    record_readonly_paths: set[str] = set()
    base_integrations: list[dict] = []
    scope_record_sha256 = hashlib.sha256(b"PASES_IMPLEMENTATION_SCOPE_EMPTY_V1").hexdigest()
    try:
        contract = verified_adc.contract
        if (not isinstance(getattr(binding, "repository", None), str)
                or binding.repository.casefold() != contract.repository.casefold()
                or binding.issue_number != contract.issue_number
                or binding.adc_comment_id != verified_adc.pointer.comment_id
                or binding.adc_sha256 != verified_adc.contract.sha256):
            raise ADCPreflightError("current approved ADC and ExecutionBinding identities differ")
        if isinstance(binding, ExecutionBinding):
            initial_head = binding.initial_head_sha
            if Path(binding.work_directory).resolve() != root:
                raise ADCPreflightError("ExecutionBinding worktree differs from the selected root")
        elif isinstance(getattr(binding, "observed_start_head_sha40", None), str):
            initial_head = binding.observed_start_head_sha40
        else:
            initial_head = getattr(binding, "base_sha40", None)
        if not isinstance(initial_head, str) or not SHA40.fullmatch(initial_head):
            raise ADCPreflightError("ExecutionBinding has no exact immutable start commit")
        if not worktree_clean(root):
            raise ADCPreflightError("approved-scope audit requires a clean worktree")
        current_head = head_sha40(root)
        if not SHA40.fullmatch(current_head):
            raise ADCPreflightError("current source HEAD is invalid")
        if not is_ancestor(root, initial_head, current_head):
            raise ADCPreflightError("current HEAD does not descend from the immutable execution start")
        maps, classifications, legacy = _build_scoped_paths(contract, allow_legacy=True)
        boundaries = _parse_implementation_boundaries(contract, required=False)
        if boundaries:
            if github is None:
                raise ADCPreflightError("bounded implementation scope requires GitHub record verification")
            from .implementation_scope import verify_scope_record_history
            history = verify_scope_record_history(github, root, verified_adc, binding)
            record_edit_paths = set(history.edit_paths)
            record_readonly_paths = set(history.readonly_paths)
            scope_record_sha256 = history.chain_sha256
            # Reconcile the current exact HEAD against every completed record. V1
            # history keeps its original historical checks, but its paths must be
            # represented in the current map when the current documents declare them.
            maps, classifications = effective_requirement_scope(root, contract, history.entries)
            for entry in history.entries:
                path = entry["path"]
                classification = entry["classification"]
                existing = classifications.get(path)
                if existing is not None and existing["classification"] != classification:
                    raise ADCPreflightError(
                        f"scope-record path class conflicts with ADC or verified records: {path}"
                    )
                classifications[path] = {
                    "classification": classification,
                    "reason": entry["reason"],
                    "qualifier": "",
                }
        if legacy:
            edits, readonly = _scope_summary(classifications)
        else:
            edits, readonly = _scope_summary(classifications)
            for requirement in contract.requirement_ids:
                _planned, req_blockers = _validate_traceability(
                    root, requirement, maps[requirement], classifications,
                )
                blockers.extend(req_blockers)
        if boundaries:
            if set(edits) & record_readonly_paths or set(readonly) & record_edit_paths:
                raise ADCPreflightError("scope records conflict with immutable ADC path classifications")
            edits = sorted(set(edits) | record_edit_paths)
            readonly = sorted(set(readonly) | record_readonly_paths)
        audited_paths, base_integrations = _scope_paths_with_base_integrations(
            root, binding, github, initial_head, current_head,
        )
        changed = sorted(audited_paths)
        initial_paths = _initial_edit_paths(contract, classifications)
        generated_initial = ("dist/**" in initial_paths and any(
            row["family"] == "dist/**" and row["generated_only"] for row in boundaries
        ))
        outside: list[str] = []
        for path in changed:
            try:
                _safe_repo_path(path)
            except ADCPreflightError:
                outside.append(path)
                continue
            row = _path_class(path, classifications)
            if row is not None and row["classification"] == "read-only":
                outside.append(path)
                continue
            initial_edit = path in initial_paths or generated_initial and path.startswith("dist/")
            registered_edit = path in record_edit_paths
            boundary_ok = not boundaries or boundary_allows(contract, path, "edit")
            if not (initial_edit or registered_edit) or path in record_readonly_paths or not boundary_ok:
                outside.append(path)
        if outside:
            blockers.append("committed changed paths are outside the approved edit set: " + ", ".join(outside))
        if any(path.startswith("dist/") for path in changed):
            from .implementation_scope import verify_generated_distribution
            verify_generated_distribution(root)
    except (ADCError, ADCPreflightError, GitError, OSError, UnicodeError) as exc:
        current_head = None
        edits, readonly, changed, outside = [], [], [], []
        blockers.append(str(exc))
    base = {
        "schema": "PASES_ADC_SCOPE_AUDIT_V1",
        "status": "PASS" if not blockers else "BLOCKED",
        "repository": verified_adc.contract.repository,
        "issue": verified_adc.contract.issue_number,
        "candidate_sha256": verified_adc.contract.sha256,
        "source_head_sha40": current_head,
        "initial_head_sha40": initial_head,
        "edit_paths": edits,
        "read_only_paths": readonly,
        "changed_paths": changed,
        "outside_paths": outside,
        "base_integrations": base_integrations,
        "scope_record_sha256": scope_record_sha256,
        "scope_record_edit_paths": sorted(record_edit_paths),
        "scope_record_read_only_paths": sorted(record_readonly_paths),
        "blockers": sorted(set(blockers)),
        "writes_performed": 0,
    }
    return _report(base)
