"""Agent Development Contract validation, immutable publication, and recovery."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar, Token
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator, Sequence
from urllib.parse import urlsplit

from .github import GitHub, GitHubError
from .path_safety import path_has_symlink
from .phases import IssueKind, PhaseError, resolve_issue_kind
from .verification_reads import verification_read_pass, verified_reads


class ADCError(ValueError):
    pass


SHA256 = re.compile(r"^[0-9a-f]{64}$")
ADC_DIRECT_READ_MAX_WORKERS = 16
ISSUE_NUMBER = re.compile(r"^(?:#)?([1-9][0-9]*)$")
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
REQ_ID = re.compile(r"(?m)^ {0,3}[-*+]\s+(REQ-(?:[0-9]+|[A-Z][A-Z0-9]*-[0-9]{3})):\s*\S.*$")
CHECKLIST_ITEM = re.compile(r"^ {0,3}[-*+]\s+\[[ xX]\]\s+\S.*$")
SECRET_VALUE = re.compile(
    r"(?i)(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{16,}|"
    r"(?:password|client[_-]?secret|authorization|api[_-]?key|access[_-]?token)"
    r"\s*[:=]\s*\S+)"
)
POINTER_TITLE = "Agent Development Contract"
POINTER_FIELDS = re.compile(
    r"^## Agent Development Contract\n"
    r"Comment ID: ([1-9][0-9]{0,19})\n"
    r"SHA-256: ([0-9a-f]{64})\n"
    r"Bytes: ([0-9]{1,10})\n"
    r"State: (draft|approved)\n?$"
)
PUBLISH_TXN_PREFIX = "<!-- PASES_ADC_PUBLISH_V1\n"
PUBLISH_TXN_SENTINEL = "<!-- PASES_ADC_PUBLISH_V1"
PUBLISH_TXN_FIELDS = re.compile(
    r"^<!-- PASES_ADC_PUBLISH_V1\n"
    r"Operation ID: ([0-9a-f]{64})\n"
    r"Predecessor Comment ID: (none|[1-9][0-9]{0,19})\n"
    r"ADC SHA-256: ([0-9a-f]{64})\n"
    r"Bytes: ([0-9]{1,10})\n"
    r"State: (draft|approved)\n"
    r"-->$"
)
POINTER_RECORD_SENTINEL = "<!-- PASES_ADC_POINTER_V1"
ADC_SUPERSEDE_REPAIR_OBSERVATION_SCHEMA = "PASES_ADC_SUPERSEDE_REPAIR_OBSERVATION_V1"
ADC_POINTER_REPAIR_OBSERVATION_SCHEMA = "PASES_ADC_POINTER_REPAIR_OBSERVATION_V1"
ADC_POINTER_REPAIR_INTENT_SENTINEL = "<!-- PASES_ADC_POINTER_REPAIR_INTENT_V1\n"
ADC_POINTER_REPAIR_INTENT_FIELDS = re.compile(
    r"^<!-- PASES_ADC_POINTER_REPAIR_INTENT_V1\n"
    r"Operation ID: ([0-9a-f]{64})\n"
    r"Plan SHA-256: ([0-9a-f]{64})\n"
    r"Approval Scope SHA-256: ([0-9a-f]{64})\n"
    r"Owner Decision Comment ID: ([1-9][0-9]{0,19})\n"
    r"Anchor Comment ID: ([1-9][0-9]{0,19})\n"
    r"Anchor SHA-256: ([0-9a-f]{64})\n"
    r"Anchor Bytes: ([1-9][0-9]{0,9})\n"
    r"Anchor Record Comment ID: ([1-9][0-9]{0,19})\n"
    r"Anchor Record SHA-256: ([0-9a-f]{64})\n"
    r"Observation SHA-256: ([0-9a-f]{64})\n"
    r"Observation Comment Count: ([0-9]{1,10})\n"
    r"Observation Last Comment ID: ([1-9][0-9]{0,19})\n"
    r"ADC SHA-256: ([0-9a-f]{64})\n"
    r"ADC Bytes: ([1-9][0-9]{0,9})\n"
    r"State: intent\n"
    r"-->$"
)
ADC_POINTER_REPAIR_RECORD_SENTINEL = "<!-- PASES_ADC_POINTER_REPAIR_V1\n"
ADC_POINTER_REPAIR_RECORD_FIELDS = re.compile(
    r"^<!-- PASES_ADC_POINTER_REPAIR_V1\n"
    r"Operation ID: ([0-9a-f]{64})\n"
    r"Plan SHA-256: ([0-9a-f]{64})\n"
    r"Approval Scope SHA-256: ([0-9a-f]{64})\n"
    r"Owner Decision Comment ID: ([1-9][0-9]{0,19})\n"
    r"Anchor Comment ID: ([1-9][0-9]{0,19})\n"
    r"Anchor SHA-256: ([0-9a-f]{64})\n"
    r"Anchor Bytes: ([1-9][0-9]{0,9})\n"
    r"Anchor Record Comment ID: ([1-9][0-9]{0,19})\n"
    r"Anchor Record SHA-256: ([0-9a-f]{64})\n"
    r"Observation SHA-256: ([0-9a-f]{64})\n"
    r"Observation Comment Count: ([0-9]{1,10})\n"
    r"Observation Last Comment ID: ([1-9][0-9]{0,19})\n"
    r"ADC Comment ID: ([1-9][0-9]{0,19})\n"
    r"ADC SHA-256: ([0-9a-f]{64})\n"
    r"ADC Bytes: ([1-9][0-9]{0,9})\n"
    r"State: approved\n"
    r"-->$"
)
POINTER_RECORD_FIELDS = re.compile(
    r"^<!-- PASES_ADC_POINTER_V1\n"
    r"Operation ID: ([0-9a-f]{64})\n"
    r"Predecessor Comment ID: (none|[1-9][0-9]{0,19})\n"
    r"ADC Comment ID: ([1-9][0-9]{0,19})\n"
    r"SHA-256: ([0-9a-f]{64})\n"
    r"Bytes: ([0-9]{1,10})\n"
    r"State: (draft|approved)\n"
    r"-->$"
)
REQUIRED_SECTIONS = {
    "issue", "scope", "change_kind", "requirements", "architecture_decisions",
    "artifact_impact", "exact_changes", "invariants", "non_goals",
    "verification_obligations", "reviewer_checklist", "completion_gates",
}
ADC_PATH_MAP_HEADER = (
    "REQ", "Specification", "Design", "Oracle", "Test",
    "Executable test source", "Runtime implementation modules",
)
ADC_PATH_CLASS_HEADER = ("Path", "Classification", "Reason")
ADC_CHANGE_BOUNDARY_HEADER = ("Family", "Record classes", "Restrictions")
PREDECESSOR_ADC_FIELDS = re.compile(
    r"^Predecessor ADC:\s*Issue\s+#?([1-9][0-9]*)\s+comment\s+#?([1-9][0-9]*),\s*"
    r"SHA-256\s+`?([0-9a-f]{64})`?(?:[ \t]+\(([1-9][0-9]{0,9}) bytes\))?$"
)


@dataclass(frozen=True)
class ADC:
    repository: str
    issue_number: int
    content: bytes
    sha256: str
    byte_length: int
    sections: tuple[tuple[str, str], ...]
    requirement_ids: tuple[str, ...]
    child_key: str | None = None

    def section(self, name: str) -> str:
        for key, value in self.sections:
            if key == name:
                return value
        raise KeyError(name)


@dataclass(frozen=True)
class ADCPointer:
    comment_id: int
    sha256: str
    byte_length: int
    state: str


@dataclass(frozen=True)
class VerifiedADC:
    contract: ADC
    pointer: ADCPointer


@dataclass
class _ADCForwardGenerationScope:
    github: GitHub
    issue_number: int
    repository: str
    prior_comment_id: int
    prior_sha256: str
    current_comment_id: int
    current_sha256: str
    verified: tuple[VerifiedADC, ...] | None = None


@dataclass
class _ADCForwardGenerationSession:
    github: GitHub
    issue_number: int
    repository: str
    # Each tuple was read back against the live Issue and pointer journal. The
    # boolean is true only when its final generation was also proven current.
    ranges: list[tuple[tuple[VerifiedADC, ...], bool]]


_ADC_FORWARD_GENERATION_SCOPE: ContextVar[_ADCForwardGenerationScope | None] = ContextVar(
    "pases_adc_forward_generation_scope", default=None,
)
_ADC_FORWARD_GENERATION_SESSION: ContextVar[_ADCForwardGenerationSession | None] = ContextVar(
    "pases_adc_forward_generation_session", default=None,
)


def _repo_name(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ADCError("ADC Repository metadata is required")
    candidate = value.strip()
    if candidate.startswith(("https://", "http://")):
        parsed = urlsplit(candidate)
        if parsed.hostname is None or parsed.hostname.lower() not in {"github.com", "api.github.com"}:
            raise ADCError("ADC Repository must identify a GitHub owner/name")
        candidate = parsed.path.strip("/")
        if parsed.hostname.lower() == "api.github.com":
            if not candidate.startswith("repos/"):
                raise ADCError("GitHub API repository metadata must use /repos/owner/name")
            candidate = candidate.removeprefix("repos/")
        if candidate.endswith(".git"):
            candidate = candidate[:-4]
    if not REPOSITORY.fullmatch(candidate):
        raise ADCError("ADC Repository must be owner/name")
    return candidate.lower()


def _metadata(text: str) -> tuple[str, str | None, int | None]:
    repos: list[str] = []
    child_keys: list[str] = []
    issue_values: list[str] = []
    fence: tuple[str, int] | None = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip("\r")
        if fence is not None:
            marker, length = fence
            if re.match(rf"^ {{0,3}}{re.escape(marker)}{{{length},}}[ \t]*$", line):
                fence = None
            continue
        fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence_match and (fence_match.group(1)[0] == "~" or "`" not in fence_match.group(2)):
            fence = (fence_match.group(1)[0], len(fence_match.group(1)))
            continue
        if re.match(r"^ {0,3}##[ \t]+", line):
            break
        repo_match = re.fullmatch(r"Repository:[ \t]*(\S+)[ \t]*", line)
        child_match = re.fullmatch(r"Child key:[ \t]*([A-Za-z0-9][A-Za-z0-9._-]{0,63})[ \t]*", line)
        issue_match = re.fullmatch(r"Issue:[ \t]*(.+?)[ \t]*", line)
        if repo_match:
            repos.append(repo_match.group(1))
        if child_match:
            child_keys.append(child_match.group(1))
        if issue_match:
            issue_values.append(issue_match.group(1))
    if len(repos) != 1:
        raise ADCError("ADC must contain exactly one Repository: owner/name metadata line")
    if len(child_keys) > 1:
        raise ADCError("ADC has multiple Child key metadata lines")
    if len(issue_values) > 1:
        raise ADCError("ADC has multiple Issue metadata lines")
    issue_number: int | None = None
    if issue_values:
        match = ISSUE_NUMBER.fullmatch(issue_values[0].strip())
        if not match:
            raise ADCError("ADC Issue metadata must be a positive issue number")
        issue_number = int(match.group(1))
    return _repo_name(repos[0]), child_keys[0] if child_keys else None, issue_number


def _outside_fence_text(text: str) -> str:
    """Remove fenced code so examples cannot become contract fields."""
    lines: list[str] = []
    fence: tuple[str, int] | None = None
    for line in text.splitlines():
        if fence is not None:
            marker, length = fence
            if re.match(rf"^ {{0,3}}{re.escape(marker)}{{{length},}}[ \t]*$", line):
                fence = None
            continue
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if match and (match.group(1)[0] == "~" or "`" not in match.group(2)):
            fence = (match.group(1)[0], len(match.group(1)))
            continue
        lines.append(line)
    return "\n".join(lines)


def _outside_h2(text: str) -> tuple[tuple[int, str], ...]:
    headings: list[tuple[int, str]] = []
    fence: tuple[str, int] | None = None
    offset = 0
    for line in text.splitlines(keepends=True):
        raw = line.rstrip("\r\n")
        if fence is not None:
            marker, length = fence
            if re.match(rf"^ {{0,3}}{re.escape(marker)}{{{length},}}[ \t]*$", raw):
                fence = None
        else:
            fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", raw)
            if fence_match and (fence_match.group(1)[0] == "~" or "`" not in fence_match.group(2)):
                fence = (fence_match.group(1)[0], len(fence_match.group(1)))
            else:
                heading = re.match(r"^ {0,3}##[ \t]+(.+?)[ \t]*#*[ \t]*$", raw)
                if heading:
                    title = re.sub(r"[ \t]+#+[ \t]*$", "", heading.group(1)).strip()
                    headings.append((offset, title))
        offset += len(line)
    return tuple(headings)


def _canonical_section(title: str) -> set[str]:
    title = re.sub(r"^\s*\d+[.)]?\s*", "", title).strip().lower()
    title = re.sub(r"\s+", " ", title)
    aliases = {
        "issue": {"issue"},
        "scope": {"scope", "scope and change kind"},
        "change_kind": {"change kind", "scope and change kind"},
        "requirements": {"requirements", "requirements and acceptance"},
        "architecture_decisions": {"architecture decisions", "design decisions"},
        "artifact_impact": {"artifact impact"},
        "exact_changes": {"exact changes", "exact change set"},
        "invariants": {"invariants", "invariants and non-goals"},
        "non_goals": {"non-goals", "non-goals / forbidden changes", "invariants and non-goals"},
        "verification_obligations": {"verification obligations", "verification"},
        "reviewer_checklist": {"reviewer checklist"},
        "completion_gates": {"completion gates", "completion criteria"},
        "requirement_path_map": {"requirement path map"},
        "path_impact_classification": {"path impact classification"},
    }
    return {key for key, titles in aliases.items() if title in titles}


def _sections(data: bytes) -> tuple[tuple[str, str], ...]:
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ADCError("ADC must be valid UTF-8") from exc
    first_content = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if not re.fullmatch(r"# Agent Development Contract(?:\s+[—–-].*)?", first_content):
        raise ADCError("ADC must start with an Agent Development Contract H1")
    result: list[tuple[str, str]] = []
    text_lines = text.splitlines(keepends=True)
    starts: list[tuple[int, int, str]] = []
    fence = None
    line_offset = 0
    for line in text_lines:
        raw = line.rstrip("\r\n")
        if fence is not None:
            marker, length = fence
            if re.match(rf"^ {{0,3}}{re.escape(marker)}{{{length},}}[ \t]*$", raw):
                fence = None
        else:
            fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", raw)
            if fence_match and (fence_match.group(1)[0] == "~" or "`" not in fence_match.group(2)):
                fence = (fence_match.group(1)[0], len(fence_match.group(1)))
            else:
                heading = re.match(r"^ {0,3}##[ \t]+(.+?)[ \t]*#*[ \t]*$", raw)
                if heading:
                    title = re.sub(r"[ \t]+#+[ \t]*$", "", heading.group(1)).strip()
                    starts.append((line_offset, line_offset + len(line), title))
        line_offset += len(line)
    for index, (_heading_start, body_start, title) in enumerate(starts):
        next_start = starts[index + 1][0] if index + 1 < len(starts) else len(text)
        # Include the heading in the section value so requirement/changelog prose
        # remains available for evidence and future restoration.
        body = text[body_start:next_start].strip()
        keys = _canonical_section(title)
        for key in keys:
            if any(existing == key for existing, _ in result):
                raise ADCError(f"ADC contains duplicate section for {key}")
            result.append((key, body))
    return tuple(result)


def parse_adc(data: bytes, repository: str, issue_number: int) -> ADC:
    if not isinstance(data, bytes) or not data:
        raise ADCError("ADC must be non-empty exact bytes")
    if b"\x00" in data:
        raise ADCError("ADC must not contain NUL bytes")
    if type(issue_number) is not int or issue_number < 1:
        raise ADCError("Issue number must be a positive integer")
    expected_repo = _repo_name(repository)
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ADCError("ADC must be valid UTF-8") from exc
    if SECRET_VALUE.search(text):
        raise ADCError("ADC appears to contain a credential or secret value")
    actual_repo, child_key, declared_issue = _metadata(text)
    if actual_repo != expected_repo:
        raise ADCError("ADC Repository does not match the selected repository")
    if declared_issue is not None and declared_issue != issue_number:
        raise ADCError("ADC Issue metadata does not match the selected Issue")
    sections = _sections(data)
    section_map = dict(sections)
    missing = sorted(REQUIRED_SECTIONS - section_map.keys())
    if missing:
        raise ADCError("ADC is missing required sections: " + ", ".join(missing))
    empty = sorted(key for key in REQUIRED_SECTIONS if not section_map[key].strip())
    if empty:
        raise ADCError("ADC has empty required sections: " + ", ".join(empty))
    requirement_ids = tuple(REQ_ID.findall(_outside_fence_text(section_map["requirements"])))
    if not requirement_ids:
        raise ADCError("ADC Requirements must include at least one stable REQ-ID")
    if len(set(requirement_ids)) != len(requirement_ids):
        raise ADCError("ADC Requirements contain duplicate REQ-IDs")
    checklist = [line for line in _outside_fence_text(section_map["reviewer_checklist"]).splitlines()
                 if line.strip()]
    if not checklist or any(not CHECKLIST_ITEM.fullmatch(line) for line in checklist):
        raise ADCError("ADC Reviewer Checklist must contain only Markdown checkbox items")
    return ADC(
        repository=expected_repo,
        issue_number=issue_number,
        content=data,
        sha256=hashlib.sha256(data).hexdigest(),
        byte_length=len(data),
        sections=tuple(sorted(sections)),
        requirement_ids=requirement_ids,
        child_key=child_key,
    )


def validate_approval_ready_adc(
    data: bytes,
    repository: str,
    issue_number: int,
    *,
    current_pointer: ADCPointer | None = None,
    check_current_pointer: bool = False,
    require_path_tables: bool = False,
) -> ADC:
    """Validate a new approved publication without changing historical reads.

    ``parse_adc`` remains structural and is intentionally used by verification of
    old immutable generations. This stricter check applies only when preparing a
    new approved publication or its exact owner-authorization plan.
    """
    contract = parse_adc(data, repository, issue_number)
    if type(require_path_tables) is not bool:
        raise ADCError("candidate path-table policy must be boolean")
    if require_path_tables:
        _validate_candidate_path_tables(contract)
    if check_current_pointer and current_pointer is not None and not isinstance(current_pointer, ADCPointer):
        raise ADCError("current ADC predecessor pointer is malformed")

    text = data.decode("utf-8", errors="strict")
    lines = text.splitlines()
    first_nonempty = next((line.strip() for line in lines if line.strip()), "")
    if not first_nonempty.startswith("# Agent Development Contract"):
        raise ADCError("approved ADC must have a final Agent Development Contract title")
    if re.search(r"(?i)\b(?:draft|proposal|unapproved)\b", first_nonempty):
        raise ADCError("approved ADC title still marks the contract as a draft or proposal")

    preamble: list[str] = []
    for line in lines:
        if re.match(r"^ {0,3}##(?:[ \t]+|$)", line):
            break
        preamble.append(line)
    for line in preamble:
        value = line.strip()
        if re.match(r"(?i)^draft\b", value):
            raise ADCError("approved ADC header still contains a draft-only status")
        status = re.match(r"(?i)^(?:status|state)\s*:\s*(.+)$", value)
        if status and re.match(r"(?i)^(?:draft|unapproved|pending|not approved)\b", status.group(1).strip()):
            raise ADCError("approved ADC header status is not final")

    predecessor_lines = [line.strip() for line in preamble
                         if line.strip().startswith("Predecessor ADC:")]
    if len(predecessor_lines) > 1:
        raise ADCError("approved ADC header has multiple predecessor declarations")
    declared: tuple[int, int, str, int | None] | None = None
    if predecessor_lines:
        match = PREDECESSOR_ADC_FIELDS.fullmatch(predecessor_lines[0])
        if match is None:
            raise ADCError("approved ADC predecessor declaration is malformed")
        declared = (int(match.group(1)), int(match.group(2)), match.group(3),
                    int(match.group(4)) if match.group(4) is not None else None)

    if declared is not None and declared[3] is not None and not check_current_pointer:
        raise ADCError("predecessor byte length requires the direct current pointer")
    if check_current_pointer and declared is not None:
        # Current contracts may name their immediate predecessor, but no
        # historical ADC declaration or Issue-specific policy is required.
        if current_pointer is None:
            raise ADCError("approved ADC declares a predecessor but the current pointer is absent")
        if (declared[3] is not None
                and (type(current_pointer.byte_length) is not int or current_pointer.byte_length < 1)):
            raise ADCError("current ADC predecessor pointer byte length is invalid")
        if (declared[0] != issue_number or declared[1] != current_pointer.comment_id
                or declared[2] != current_pointer.sha256
                or declared[3] is not None and declared[3] != current_pointer.byte_length):
            raise ADCError("approved ADC predecessor does not match the current approved pointer")
    return contract


def _validate_candidate_path_tables(contract: ADC) -> None:
    """Check the optional candidate-only map structure; historical parse stays permissive."""
    try:
        path_map = contract.section("requirement_path_map")
        path_classes = contract.section("path_impact_classification")
    except KeyError as exc:
        raise ADCError("new approved ADC requires Requirement path map and Path impact classification tables") from exc

    def rows(section: str, expected: tuple[str, ...], name: str) -> list[list[str]]:
        header: list[str] | None = None
        values: list[list[str]] = []
        for raw in section.splitlines():
            line = raw.strip()
            if not line.startswith("|") or not line.endswith("|"):
                continue
            cells = [cell.strip() for cell in line[1:-1].split("|")]
            if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                continue
            if header is None:
                header = cells
            else:
                values.append(cells)
        if header != list(expected) or not values or any(len(row) != len(expected) for row in values):
            raise ADCError(f"{name} table has a non-canonical header or malformed rows")
        return values

    maps = rows(path_map, ADC_PATH_MAP_HEADER, "Requirement path map")
    mapped_requirements = [row[0] for row in maps]
    if (mapped_requirements != list(contract.requirement_ids)
            or len(mapped_requirements) != len(set(mapped_requirements))):
        raise ADCError("Requirement path map must contain one row per ADC REQ in contract order")
    for row in maps:
        if any(not cell.strip() for cell in row):
            raise ADCError(f"Requirement path map row for {row[0]} contains an empty path mapping")
        for cell in row[1:]:
            paths = [item.strip() for item in cell.split(";")]
            if any(not item for item in paths) or len(paths) != len(set(paths)):
                raise ADCError(f"Requirement path map row for {row[0]} has empty or duplicate paths")

    classifications = rows(path_classes, ADC_PATH_CLASS_HEADER, "Path impact classification")
    seen: set[str] = set()
    for path, classification, reason in classifications:
        if not path.strip() or path in seen or not reason.strip():
            raise ADCError("Path impact classification has an empty, duplicate, or unexplained path")
        if classification.strip().lower() not in {"edit", "read-only", "edit (generated only)"}:
            raise ADCError(f"Path impact classification is unsupported for {path}")
        seen.add(path)

    text = _outside_fence_text(contract.content.decode("utf-8", errors="strict"))
    lines = text.splitlines()
    headings = [index for index, line in enumerate(lines)
                if re.fullmatch(r" {0,3}#{3}[ \t]+Implementation change boundaries[ \t]*#*[ \t]*", line)]
    if len(headings) != 1:
        raise ADCError("new approved ADC requires one Implementation change boundaries table")
    start = headings[0] + 1
    end = next((index for index in range(start, len(lines))
                if re.match(r"^ {0,3}#{1,6}[ \t]+", lines[index])), len(lines))
    boundaries = rows("\n".join(lines[start:end]), ADC_CHANGE_BOUNDARY_HEADER,
                      "Implementation change boundaries")
    families: set[str] = set()
    for family_cell, class_cell, restrictions in boundaries:
        values = [item.strip().strip("`") for item in family_cell.split(";")]
        classes = [item.strip().lower() for item in class_cell.split(";")]
        if (not values or any(not value for value in values) or len(values) != len(set(values))
                or not classes or any(value not in {"edit", "read-only", "edit (generated only)"}
                                      for value in classes)
                or not restrictions.strip()):
            raise ADCError("Implementation change boundaries has an empty or unsupported row")
        for family in values:
            if (family in families or family.startswith("/") or "\\" in family
                    or any(part in {"", ".", ".."} for part in family.removesuffix("/**").split("/"))
                    or "*" in family.removesuffix("/**") or "?" in family):
                raise ADCError(f"Implementation change boundary family is unsafe or duplicated: {family}")
            if family != "dist/**" and not family.endswith("/**") and family not in {"README.md", "README.ja.md"}:
                raise ADCError(f"Implementation change boundary is not a family path: {family}")
            if "edit (generated only)" in classes and family != "dist/**":
                raise ADCError("generated-only path classification is valid only for dist/**")
            families.add(family)


def parse_pointer(body: str) -> ADCPointer | None:
    if not isinstance(body, str):
        raise ADCError("Issue body must be text")
    headings = [(start, title) for start, title in _outside_h2(body) if title == POINTER_TITLE]
    if not headings:
        return None
    if len(headings) != 1:
        raise ADCError("Issue body must contain at most one Agent Development Contract pointer")
    start = headings[0][0]
    next_heading = next((position for position, _ in _outside_h2(body) if position > start), None)
    end = len(body) if next_heading is None else next_heading
    block = body[start:end].strip("\r\n")
    match = POINTER_FIELDS.fullmatch(block)
    if match is None:
        raise ADCError("Agent Development Contract pointer is malformed")
    return ADCPointer(int(match.group(1)), match.group(2), int(match.group(3)), match.group(4))


def _pointer_block(pointer: ADCPointer) -> str:
    return (
        f"## {POINTER_TITLE}\n"
        f"Comment ID: {pointer.comment_id}\n"
        f"SHA-256: {pointer.sha256}\n"
        f"Bytes: {pointer.byte_length}\n"
        f"State: {pointer.state}\n"
    )


def _replace_pointer(body: str, pointer: ADCPointer) -> str:
    headings = [(start, title) for start, title in _outside_h2(body) if title == POINTER_TITLE]
    if len(headings) > 1:
        raise ADCError("Issue body contains multiple Agent Development Contract pointers")
    block = _pointer_block(pointer)
    if not headings:
        separator = "" if not body else ("\n" if body.endswith("\n") else "\n\n")
        return body + separator + block
    current = parse_pointer(body)
    if current is None:
        raise ADCError("Agent Development Contract pointer is missing")
    start = headings[0][0]
    next_heading = next((position for position, _ in _outside_h2(body) if position > start), None)
    end = len(body) if next_heading is None else next_heading
    return body[:start] + block + body[end:]


def _check_issue(issue: Any, repository: str, issue_number: int) -> dict[str, Any]:
    expected_repo = _repo_name(repository)
    expected_url = f"https://api.github.com/repos/{expected_repo}"
    repository_url = issue.get("repository_url") if isinstance(issue, dict) else None
    if (not isinstance(issue, dict) or type(issue.get("number")) is not int
            or issue.get("number") != issue_number or not isinstance(repository_url, str)
            or repository_url.lower() != expected_url
            or issue.get("pull_request") is not None):
        raise ADCError("GitHub Issue identity does not match the selected repository and Issue")
    return issue


def is_ordinary_issue_target(issue: Any, issue_number: int, *, repository: str | None = None) -> bool:
    """Return whether an Issue satisfies the canonical ordinary-target predicate.

    The ordinary Owner V4 path excludes special and bootstrap Issues and accepts
    single and child Issues. It raises when the kind cannot be decided, so that a
    caller never reads an unknown kind as "no owner decision needed". Keep this
    shared with ADC repair so the repair reader cannot accept a broader target set
    than Owner authorization.
    """
    if type(issue_number) is not int or issue_number < 1:
        return False
    # phase_evidence imports adc; resolve the bootstrap set only after module load.
    from .phase_evidence import BOOTSTRAP_ISSUES, BOOTSTRAP_REPOSITORY
    production = repository is None or repository.casefold() == BOOTSTRAP_REPOSITORY.casefold()
    if (production and issue_number in ({57, 63} | BOOTSTRAP_ISSUES)) or not isinstance(issue, dict):
        return False
    try:
        return resolve_issue_kind(issue) in {IssueKind.SINGLE, IssueKind.CHILD}
    except PhaseError as exc:
        raise ADCError(str(exc)) from exc


def _check_comment(comment: Any, repository: str, issue_number: int, comment_id: int) -> dict[str, Any]:
    expected_issue_url = f"https://api.github.com/repos/{_repo_name(repository)}/issues/{issue_number}"
    issue_url = comment.get("issue_url") if isinstance(comment, dict) else None
    if (not isinstance(comment, dict) or type(comment.get("id")) is not int
            or comment.get("id") != comment_id or not isinstance(issue_url, str)
            or issue_url.lower() != expected_issue_url):
        raise ADCError("named ADC comment does not belong to the selected Issue")
    return comment


def _repository_owner_id(github: GitHub) -> int:
    try:
        metadata = github.repository_metadata()
    except GitHubError as exc:
        raise ADCError(f"could not verify repository owner for ADC carrier: {exc}") from exc
    owner = metadata.get("owner") if isinstance(metadata, dict) else None
    expected_owner = github.repo.split("/", 1)[0]
    if (not isinstance(metadata, dict)
            or not isinstance(metadata.get("full_name"), str)
            or metadata["full_name"].casefold() != github.repo.casefold()
            or not isinstance(owner, dict) or type(owner.get("id")) is not int
            or owner["id"] < 1 or owner.get("type") != "User"
            or not isinstance(owner.get("login"), str)
            or owner["login"].casefold() != expected_owner.casefold()):
        raise ADCError("repository owner identity is incomplete or differs from the selected repository")
    return owner["id"]


def _comment_carrier_role(
    github: GitHub, comment: Any, owner_id: int,
    permission_cache: dict[str, tuple[int, str | None]] | None = None,
) -> str | None:
    """Return owner/publisher only for a currently authorized human commenter.

    Known Bot/Organization accounts are nonparticipants until an explicit App
    policy exists. Missing or contradictory identities and uncertain permission
    lookups fail closed instead of treating author_association as authority.
    """
    author = comment.get("user") if isinstance(comment, dict) else None
    if (not isinstance(author, dict) or type(author.get("id")) is not int or author["id"] < 1
            or not isinstance(author.get("login"), str)
            or not re.fullmatch(r"[A-Za-z0-9-]+(?:\[bot\])?", author["login"])
            or not isinstance(author.get("type"), str)):
        raise ADCError("ADC carrier commenter identity is missing or malformed")
    if author["type"] != "User":
        if author["type"] in {"Bot", "Organization"}:
            return None
        raise ADCError("ADC carrier commenter type is unknown")
    if author["id"] == owner_id:
        return "owner"

    login_key = author["login"].casefold()
    cached = permission_cache.get(login_key) if permission_cache is not None else None
    if cached is not None:
        cached_id, cached_role = cached
        if cached_id != author["id"]:
            raise ADCError("cached ADC commenter identity changed during readback")
        return cached_role
    try:
        permission_row = github.collaborator_permission(author["login"])
    except GitHubError as exc:
        if exc.status_code == 404:
            if permission_cache is not None:
                permission_cache[login_key] = (author["id"], None)
            return None
        raise ADCError(f"could not verify ADC carrier commenter permission: {exc}") from exc
    permission_user = permission_row.get("user") if isinstance(permission_row, dict) else None
    permission = permission_row.get("permission") if isinstance(permission_row, dict) else None
    if (permission not in {"none", "read", "triage", "write", "maintain", "admin"}
            or not isinstance(permission_user, dict)
            or type(permission_user.get("id")) is not int
            or permission_user.get("id") != author["id"]
            or not isinstance(permission_user.get("login"), str)
            or permission_user["login"].casefold() != login_key
            or permission_user.get("type") != "User"):
        raise ADCError("collaborator permission response is incomplete or mismatched for ADC carrier")
    role = "publisher" if permission in {"write", "maintain", "admin"} else None
    if permission_cache is not None:
        permission_cache[login_key] = (author["id"], role)
    return role


def _require_carrier_role(role: str | None, state: str, label: str) -> None:
    if role is None:
        raise ADCError(f"{label} author lacks verified current repository publishing permission")
    if state == "approved" and role != "owner":
        raise ADCError(f"approved {label} requires the repository Owner author")


def _require_current_publisher(github: GitHub, state: str) -> None:
    owner_id = _repository_owner_id(github)
    try:
        user = github.authenticated_user()
    except GitHubError as exc:
        raise ADCError(f"could not verify authenticated ADC publisher: {exc}") from exc
    role = _comment_carrier_role(github, {"user": user}, owner_id)
    _require_carrier_role(role, state, "ADC publication")


def _latest_pointer_record(
    github: GitHub,
    issue_number: int,
    *,
    issue_body: str,
    comments: Sequence[dict[str, Any]] | None = None,
) -> tuple[ADCPointer | None, str | None, int | None]:
    """Read only the current ADC pointer; never validate superseded generations."""
    if comments is not None:
        return _latest_current_adc_pointer(
            github, issue_number, {"body": issue_body}, pages=(comments,),
        )
    issue = _check_issue(github.issue(issue_number), github.repo, issue_number)
    if issue.get("body") != issue_body:
        raise ADCError("Issue body changed during current ADC pointer selection")
    return _latest_current_adc_pointer(github, issue_number, issue)


def _pointer_record_body(
    operation_id: str,
    predecessor_id: str,
    pointer: ADCPointer,
    repository: str,
    issue_number: int,
) -> str:
    fields = (
        "<!-- PASES_ADC_POINTER_V1\n"
        f"Operation ID: {operation_id}\n"
        f"Predecessor Comment ID: {predecessor_id}\n"
        f"ADC Comment ID: {pointer.comment_id}\n"
        f"SHA-256: {pointer.sha256}\n"
        f"Bytes: {pointer.byte_length}\n"
        f"State: {pointer.state}\n"
        "-->"
    )
    comment_url = (
        f"https://github.com/{_repo_name(repository)}/issues/{issue_number}"
        f"#issuecomment-{pointer.comment_id}"
    )
    summary = (
        f"ADC pointer: [comment #{pointer.comment_id}]({comment_url}) · "
        f"SHA-256 `{pointer.sha256}` · {pointer.byte_length} bytes · state `{pointer.state}`."
    )
    return fields + "\n\n" + summary


def _parse_pointer_record_body(body: str, repository: str, issue_number: int) -> re.Match[str] | None:
    parts = body.split("\n\n", 1)
    if len(parts) != 2:
        return None
    match = POINTER_RECORD_FIELDS.fullmatch(parts[0])
    if match is None:
        return None
    _operation_id, _predecessor_id, adc_comment_id_text, digest, byte_length_text, state = match.groups()
    pointer = ADCPointer(int(adc_comment_id_text), digest, int(byte_length_text), state)
    expected = _pointer_record_body(
        _operation_id, _predecessor_id, pointer, repository, issue_number,
    ).split("\n\n", 1)[1]
    return match if parts[1] == expected else None


def _publication_operation_id(
    repository: str,
    issue_number: int,
    predecessor_id: str,
    adc_sha256: str,
    byte_length: int,
    state: str,
) -> str:
    """Bind retries to the pointer they started from, so A→B→A is a new operation."""
    data = (
        f"{_repo_name(repository)}\n{issue_number}\n{predecessor_id}\n"
        f"{adc_sha256}\n{byte_length}\n{state}\n"
    ).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def _repair_comment_fingerprint(row: Any, repository: str, issue_number: int) -> tuple[Any, ...]:
    comment_id = row.get("id") if isinstance(row, dict) else None
    if type(comment_id) is not int or comment_id < 1:
        raise ADCError("ADC repair observation contains an invalid comment ID")
    comment = _check_comment(row, repository, issue_number, comment_id)
    body = comment.get("body")
    created, updated = comment.get("created_at"), comment.get("updated_at")
    author = comment.get("user")
    if (not isinstance(body, str) or not isinstance(created, str) or not isinstance(updated, str)
            or not isinstance(author, dict) or type(author.get("id")) is not int
            or author["id"] < 1 or not isinstance(author.get("login"), str)
            or not author["login"] or author.get("type") != "User"
            or created != updated):
        raise ADCError("ADC repair observation contains an incomplete comment identity")
    return (
        comment_id, hashlib.sha256(body.encode("utf-8")).hexdigest(), created, updated,
        author["id"], author["login"].casefold(), author["type"],
        comment.get("issue_url"), comment.get("html_url"), comment.get("url"),
    )


def _repair_observation_digest(
    issue: dict[str, Any], comments: Sequence[dict[str, Any]], repository: str, issue_number: int,
) -> tuple[str, int, int]:
    _ordered_comment_snapshot(comments)
    fingerprints = [_repair_comment_fingerprint(row, repository, issue_number) for row in comments]
    payload = {
        "repository": _repo_name(repository),
        "issue_number": issue_number,
        "issue_body_sha256": hashlib.sha256((issue.get("body") or "").encode("utf-8")).hexdigest(),
        "issue_state": issue.get("state"),
        "comments": fingerprints,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest(), len(fingerprints), fingerprints[-1][0] if fingerprints else 0


def _pointer_repair_record_body(
    *, operation_id: str, plan_sha256: str, approval_scope_sha256: str,
    owner_decision_comment_id: int, anchor: ADCPointer, anchor_record_comment_id: int,
    anchor_record_sha256: str, observation: dict[str, Any], pointer: ADCPointer,
) -> str:
    fields = (
        "<!-- PASES_ADC_POINTER_REPAIR_V1\n"
        f"Operation ID: {operation_id}\n"
        f"Plan SHA-256: {plan_sha256}\n"
        f"Approval Scope SHA-256: {approval_scope_sha256}\n"
        f"Owner Decision Comment ID: {owner_decision_comment_id}\n"
        f"Anchor Comment ID: {anchor.comment_id}\n"
        f"Anchor SHA-256: {anchor.sha256}\n"
        f"Anchor Bytes: {anchor.byte_length}\n"
        f"Anchor Record Comment ID: {anchor_record_comment_id}\n"
        f"Anchor Record SHA-256: {anchor_record_sha256}\n"
        f"Observation SHA-256: {observation['journal_observation_sha256']}\n"
        f"Observation Comment Count: {observation['observed_comment_count']}\n"
        f"Observation Last Comment ID: {observation['observed_last_comment_id']}\n"
        f"ADC Comment ID: {pointer.comment_id}\n"
        f"ADC SHA-256: {pointer.sha256}\n"
        f"ADC Bytes: {pointer.byte_length}\n"
        "State: approved\n"
        "-->"
    )
    return fields


def _pointer_repair_intent_body(
    *, operation_id: str, plan_sha256: str, approval_scope_sha256: str,
    owner_decision_comment_id: int, anchor: ADCPointer, observation: dict[str, Any],
    candidate_sha256: str, candidate_byte_length: int,
) -> str:
    return (
        "<!-- PASES_ADC_POINTER_REPAIR_INTENT_V1\n"
        f"Operation ID: {operation_id}\n"
        f"Plan SHA-256: {plan_sha256}\n"
        f"Approval Scope SHA-256: {approval_scope_sha256}\n"
        f"Owner Decision Comment ID: {owner_decision_comment_id}\n"
        f"Anchor Comment ID: {anchor.comment_id}\n"
        f"Anchor SHA-256: {anchor.sha256}\n"
        f"Anchor Bytes: {anchor.byte_length}\n"
        f"Anchor Record Comment ID: {observation['anchor_record_comment_id']}\n"
        f"Anchor Record SHA-256: {observation['anchor_record_sha256']}\n"
        f"Observation SHA-256: {observation['journal_observation_sha256']}\n"
        f"Observation Comment Count: {observation['observed_comment_count']}\n"
        f"Observation Last Comment ID: {observation['observed_last_comment_id']}\n"
        f"ADC SHA-256: {candidate_sha256}\n"
        f"ADC Bytes: {candidate_byte_length}\n"
        "State: intent\n"
        "-->"
    )


def _parse_pointer_repair_record_body(body: str) -> re.Match[str] | None:
    return ADC_POINTER_REPAIR_RECORD_FIELDS.fullmatch(body)


@verified_reads
def _pointer_repair_attempt_tail(
    github: GitHub, issue_number: int, *, observation: dict[str, Any],
    owner_decision_comment_id: int, plan_sha256: str, approval_scope_sha256: str,
    anchor: ADCPointer, contract: ADC,
) -> dict[str, Any]:
    """Read only exact artifacts from this already authorized repair attempt."""
    operation_id = _publication_operation_id(
        github.repo, issue_number, str(anchor.comment_id), contract.sha256,
        contract.byte_length, "approved",
    )
    predecessor_id = str(anchor.comment_id)
    marker_body = (
        "<!-- PASES_ADC_PUBLISH_V1\n"
        f"Operation ID: {operation_id}\n"
        f"Predecessor Comment ID: {predecessor_id}\n"
        f"ADC SHA-256: {contract.sha256}\n"
        f"Bytes: {contract.byte_length}\n"
        "State: approved\n"
        "-->"
    )
    intent_body = _pointer_repair_intent_body(
        operation_id=operation_id, plan_sha256=plan_sha256,
        approval_scope_sha256=approval_scope_sha256,
        owner_decision_comment_id=owner_decision_comment_id,
        anchor=anchor, observation=observation,
        candidate_sha256=contract.sha256, candidate_byte_length=contract.byte_length,
    )
    comments = github.issue_comments(issue_number)
    _ordered_comment_snapshot(comments)
    baseline_id = observation.get("observed_last_comment_id")
    tail = [row for row in comments if isinstance(row, dict)
            and type(row.get("id")) is int and row["id"] > baseline_id]
    decision_rows = [row for row in tail if row.get("id") == owner_decision_comment_id]
    if len(decision_rows) != 1 or owner_decision_comment_id <= baseline_id:
        raise ADCError("ADC pointer repair exact owner decision is outside its observed history tail")
    ids = {owner_decision_comment_id}
    marker_rows: list[dict[str, Any]] = []
    intent_rows: list[dict[str, Any]] = []
    candidate_rows: list[dict[str, Any]] = []
    repair_candidates: list[dict[str, Any]] = []
    pointer_candidates: list[dict[str, Any]] = []
    for row in tail:
        if row.get("id") == owner_decision_comment_id:
            continue
        body = row.get("body")
        if body == marker_body:
            marker_rows.append(row)
        elif body == intent_body:
            intent_rows.append(row)
        elif isinstance(body, str) and body.encode("utf-8") == contract.content:
            candidate_rows.append(row)
        elif isinstance(body, str) and body.startswith(ADC_POINTER_REPAIR_RECORD_SENTINEL):
            repair_candidates.append(row)
        elif isinstance(body, str) and body.startswith(POINTER_RECORD_SENTINEL):
            pointer_candidates.append(row)
        else:
            raise ADCError("ADC pointer repair has an unexpected comment after owner approval")
    if len(marker_rows) > 1 or len(intent_rows) > 1 or len(candidate_rows) > 1:
        raise ADCError("ADC pointer repair attempt has duplicate publication artifacts")
    marker_id = marker_rows[0].get("id") if marker_rows else None
    intent_id = intent_rows[0].get("id") if intent_rows else None
    candidate_id = candidate_rows[0].get("id") if candidate_rows else None
    if marker_id is not None:
        if type(marker_id) is not int or marker_id <= owner_decision_comment_id:
            raise ADCError("ADC pointer repair transaction marker precedes its Owner decision")
        ids.add(marker_id)
    if intent_id is not None:
        if type(intent_id) is not int or marker_id is None or intent_id <= marker_id:
            raise ADCError("ADC pointer repair Intent does not follow its transaction marker")
        ids.add(intent_id)
    if candidate_id is not None:
        if (intent_id is None or type(candidate_id) is not int or candidate_id <= intent_id
                or _comment_carrier_role(github, candidate_rows[0], _repository_owner_id(github)) != "owner"):
            raise ADCError("ADC pointer repair candidate is not the exact post-Intent Owner comment")
        ids.add(candidate_id)
    pointer = ADCPointer(candidate_id, contract.sha256, contract.byte_length, "approved") if candidate_id else None
    repair_body: str | None = None
    pointer_body: str | None = None
    if pointer is not None:
        anchor_record_id = observation.get("anchor_record_comment_id")
        anchor_record_sha = observation.get("anchor_record_sha256")
        if type(anchor_record_id) is not int or not isinstance(anchor_record_sha, str):
            raise ADCError("ADC pointer repair approved anchor identity is incomplete")
        repair_body = _pointer_repair_record_body(
            operation_id=operation_id, plan_sha256=plan_sha256,
            approval_scope_sha256=approval_scope_sha256,
            owner_decision_comment_id=owner_decision_comment_id,
            anchor=anchor, anchor_record_comment_id=anchor_record_id,
            anchor_record_sha256=anchor_record_sha,
            observation=observation, pointer=pointer,
        )
        pointer_body = _pointer_record_body(
            operation_id, predecessor_id, pointer, github.repo, issue_number,
        )
    repair_rows: list[dict[str, Any]] = []
    pointer_rows: list[dict[str, Any]] = []
    for row in tail:
        if row.get("id") in {owner_decision_comment_id, marker_id, intent_id, candidate_id}:
            continue
        body = row.get("body")
        if body == repair_body and repair_body is not None:
            repair_rows.append(row)
        elif body == pointer_body and pointer_body is not None:
            pointer_rows.append(row)
        else:
            raise ADCError("ADC pointer repair has an unexpected or mismatched commit record")
    if (len(repair_rows) > 1 or len(pointer_rows) > 1 or (pointer_rows and not repair_rows)
            or (repair_rows and (not candidate_id or not intent_id))
            or len(repair_candidates) != len(repair_rows)
            or len(pointer_candidates) != len(pointer_rows)):
        raise ADCError("ADC pointer repair commit record is duplicated or out of order")
    if repair_rows:
        repair_id = repair_rows[0].get("id")
        if type(repair_id) is not int or repair_id <= candidate_id:
            raise ADCError("ADC pointer repair checkpoint precedes its candidate ADC")
        ids.add(repair_id)
    if pointer_rows:
        pointer_record_id = pointer_rows[0].get("id")
        if type(pointer_record_id) is not int or pointer_record_id <= repair_rows[0].get("id"):
            raise ADCError("ADC pointer repair pointer record precedes its checkpoint")
        ids.add(pointer_record_id)
    return {
        "attempt_ids": ids, "marker_body": marker_body, "operation_id": operation_id,
        "observation": observation, "pointer": pointer,
        "marker_id": marker_id, "intent_id": intent_id, "candidate_id": candidate_id,
        "checkpoint_id": repair_rows[0].get("id") if repair_rows else None,
        "pointer_record_id": pointer_rows[0].get("id") if pointer_rows else None,
        "has_commit": bool(pointer_rows), "has_checkpoint": bool(repair_rows),
    }


def _append_pointer_repair_artifact(
    github: GitHub, issue_number: int, body: str, *, label: str,
    owner_id: int, minimum_comment_id: int | None = None,
    before_attempt: Callable[[], None] | None = None,
) -> int:
    """Append or reconcile one exact repair journal comment with direct/list/direct readback."""
    matches = [row for row in github.issue_comments(issue_number)
               if isinstance(row, dict) and row.get("body") == body
               and (minimum_comment_id is None
                    or (type(row.get("id")) is int and row["id"] > minimum_comment_id))]
    if len(matches) > 1:
        raise ADCError(f"duplicate ADC pointer repair {label} records exist")
    if matches:
        comment_id = matches[0].get("id")
    else:
        if before_attempt is not None:
            before_attempt()
        try:
            created = github.create_issue_comment(issue_number, body)
            comment_id = created.get("id") if isinstance(created, dict) else None
        except GitHubError as exc:
            matches = [row for row in github.issue_comments(issue_number)
                       if isinstance(row, dict) and row.get("body") == body
                       and (minimum_comment_id is None
                            or (type(row.get("id")) is int and row["id"] > minimum_comment_id))]
            if len(matches) != 1:
                raise ADCError(
                    f"ADC pointer repair {label} write is ambiguous; no retry was attempted"
                ) from exc
            comment_id = matches[0].get("id")
    if type(comment_id) is not int or comment_id < 1:
        raise ADCError(f"ADC pointer repair {label} is missing a valid Comment ID")
    try:
        before = _check_comment(github.issue_comment(issue_number, comment_id),
                                github.repo, issue_number, comment_id)
        listed_rows = [row for row in github.issue_comments(issue_number)
                       if isinstance(row, dict) and row.get("id") == comment_id]
        after = _check_comment(github.issue_comment(issue_number, comment_id),
                               github.repo, issue_number, comment_id)
    except GitHubError as exc:
        raise ADCError(f"ADC pointer repair {label} readback is unavailable") from exc
    if (len(listed_rows) != 1
            or _repair_comment_fingerprint(before, github.repo, issue_number)
               != _repair_comment_fingerprint(listed_rows[0], github.repo, issue_number)
            or _repair_comment_fingerprint(listed_rows[0], github.repo, issue_number)
               != _repair_comment_fingerprint(after, github.repo, issue_number)
            or after.get("body") != body
            or _comment_carrier_role(github, after, owner_id) != "owner"):
        raise ADCError(f"ADC pointer repair {label} failed exact Owner readback")
    return comment_id


def _publication_transaction(
    github: GitHub,
    issue_number: int,
    contract: ADC,
    *,
    state: str,
    current_pointer: ADCPointer | None,
) -> tuple[str, int]:
    """Find or write a durable marker that identifies this exact publish attempt."""
    predecessor_id = "none" if current_pointer is None else str(current_pointer.comment_id)
    operation_id = _publication_operation_id(
        github.repo, issue_number, predecessor_id, contract.sha256, contract.byte_length, state,
    )
    marker_body = (
        "<!-- PASES_ADC_PUBLISH_V1\n"
        f"Operation ID: {operation_id}\n"
        f"Predecessor Comment ID: {predecessor_id}\n"
        f"ADC SHA-256: {contract.sha256}\n"
        f"Bytes: {contract.byte_length}\n"
        f"State: {state}\n"
        "-->"
    )
    try:
        permission_cache: dict[str, tuple[int, str | None]] = {}
        with verification_read_pass(github):
            owner_id = _repository_owner_id(github)
            listed_comments = github.issue_comments(issue_number)
            same_operation: list[dict[str, Any]] = []
            for listed in listed_comments:
                if not isinstance(listed, dict) or not isinstance(listed.get("body"), str):
                    continue
                if not listed["body"].startswith(PUBLISH_TXN_SENTINEL):
                    continue
                author_role = _comment_carrier_role(github, listed, owner_id, permission_cache)
                if author_role is None:
                    continue
                listed_id = listed.get("id")
                if type(listed_id) is not int or listed_id < 1:
                    raise ADCError("ADC publication marker has an invalid Comment ID")
                _check_comment(listed, github.repo, issue_number, listed_id)
                match = PUBLISH_TXN_FIELDS.fullmatch(listed["body"])
                if match is None:
                    raise ADCError("malformed ADC publication marker; refusing to publish")
                marker_operation_id, marker_predecessor, marker_sha, marker_bytes, marker_state = match.groups()
                _require_carrier_role(author_role, marker_state, "ADC publication marker")
                computed_id = _publication_operation_id(
                    github.repo, issue_number, marker_predecessor, marker_sha, int(marker_bytes), marker_state,
                )
                if marker_operation_id != computed_id:
                    raise ADCError("ADC publication marker identity does not match its fields")
                if marker_operation_id == operation_id:
                    same_operation.append(listed)
                elif marker_predecessor == predecessor_id:
                    raise ADCError(
                        "another ADC publication is unresolved for this pointer; resume it before starting a different publish"
                    )
            if len(same_operation) > 1:
                raise ADCError("multiple ADC publication markers exist for this operation; refusing recovery")
            if not same_operation:
                _require_current_publisher(github, state)
        if same_operation:
            marker = same_operation[0]
            marker_id = marker.get("id")
            if type(marker_id) is not int or marker_id < 1:
                raise ADCError("ADC publication marker has an invalid Comment ID")
            if marker["body"] != marker_body:
                raise ADCError("ADC publication marker does not match the requested operation")
        else:
            created = github.create_issue_comment(issue_number, marker_body)
            marker_id = created.get("id") if isinstance(created, dict) else None
            if type(marker_id) is not int or marker_id < 1:
                raise ADCError("ADC publication marker is missing a valid Comment ID")
        with verification_read_pass(github):
            readback = _check_comment(
                github.issue_comment(issue_number, marker_id), github.repo, issue_number, marker_id,
            )
            readback_role = _comment_carrier_role(github, readback, owner_id, permission_cache)
            _require_carrier_role(readback_role, state, "ADC publication marker")
            if readback.get("body") != marker_body:
                raise ADCError("ADC publication marker readback does not match the requested operation")
        return operation_id, marker_id
    except GitHubError as exc:
        raise ADCError(str(exc)) from exc


def _find_reusable_comment(
    github: GitHub,
    issue_number: int,
    contract: ADC,
    *,
    current_pointer: ADCPointer | None,
    transaction_marker_id: int,
    state: str,
) -> int | None:
    """Find only a matching ADC created after this exact operation's marker."""
    matches: list[int] = []
    owner_id = _repository_owner_id(github)
    permission_cache: dict[str, tuple[int, str | None]] = {}
    for listed in github.issue_comments(issue_number):
        if not isinstance(listed, dict) or not isinstance(listed.get("body"), str):
            continue
        listed_bytes = listed["body"].encode("utf-8", errors="strict")
        if listed_bytes != contract.content:
            continue
        comment_id = listed.get("id")
        # Older exact matches are complete historical publications, not candidates
        # for this operation's recovery and therefore not current control carriers.
        if type(comment_id) is int and (comment_id <= transaction_marker_id
                or (current_pointer is not None and comment_id == current_pointer.comment_id)):
            continue
        author_role = _comment_carrier_role(github, listed, owner_id, permission_cache)
        if author_role is None:
            continue
        if type(comment_id) is not int or comment_id < 1:
            raise ADCError("matching unpointed ADC comment has an invalid Comment ID")
        _check_comment(listed, github.repo, issue_number, comment_id)
        _require_carrier_role(author_role, state, "ADC comment")
        digest = hashlib.sha256(listed_bytes).hexdigest()
        if digest != contract.sha256 or len(listed_bytes) != contract.byte_length:
            raise ADCError("matching unpointed ADC comment does not match the exact submitted bytes")
        matches.append(comment_id)
    if len(matches) > 1:
        raise ADCError("multiple identical unpointed ADC comments exist; refusing ambiguous recovery")
    return matches[0] if matches else None


def _publication_candidate(
    github: GitHub,
    issue_number: int,
    contract: ADC,
    *,
    issue_body: str,
    current_pointer: ADCPointer | None,
    repair_predecessor: dict[str, Any] | None,
    transaction_marker_id: int,
    state: str,
) -> int | None:
    """Check the publication after its marker and find a reusable ADC comment."""
    issue = _check_issue(github.issue(issue_number), github.repo, issue_number)
    if issue.get("state") != "open" or issue.get("body", "") != issue_body:
        raise ADCError("Issue identity, state, or ADC pointer changed during publication")
    pointer, _operation_id, _record_id = _latest_pointer_record(
        github, issue_number, issue_body=issue.get("body") or "",
    )
    if pointer != current_pointer:
        raise ADCError("ADC pointer journal advanced during publication")
    if repair_predecessor is not None:
        repair_pointer, observation = inspect_adc_supersede_repair(github, issue_number)
        if repair_pointer != current_pointer or observation != repair_predecessor:
            raise ADCError("ADC repair predecessor changed after the publication marker")
    return _find_reusable_comment(
        github, issue_number, contract, current_pointer=current_pointer,
        transaction_marker_id=transaction_marker_id, state=state,
    )


def _committed_pointer_record(
    github: GitHub,
    issue_number: int,
    *,
    operation_id: str,
    record_body: str,
    owner_id: int,
    permission_cache: dict[str, tuple[int, str | None]],
) -> int | None:
    """Find the pointer record that this exact publication already committed."""
    committed: list[tuple[int, str]] = []
    for listed in github.issue_comments(issue_number):
        listed_body = listed.get("body") if isinstance(listed, dict) else None
        if not isinstance(listed_body, str) or not listed_body.startswith(POINTER_RECORD_SENTINEL):
            continue
        listed_id = listed.get("id")
        pointer_role = _comment_carrier_role(github, listed, owner_id, permission_cache)
        if pointer_role is None:
            continue
        if type(listed_id) is not int or listed_id < 1:
            raise ADCError("ADC pointer record has an invalid Comment ID")
        _check_comment(listed, github.repo, issue_number, listed_id)
        match = _parse_pointer_record_body(listed_body, github.repo, issue_number)
        if match is None:
            raise ADCError("malformed ADC pointer record; refusing to publish")
        _require_carrier_role(pointer_role, match.group(6), "ADC pointer record")
        if match.group(1) == operation_id:
            committed.append((listed_id, listed_body))
    if len(committed) > 1 and len({body for _comment_id, body in committed}) != 1:
        raise ADCError("conflicting pointer records exist for this publication operation")
    if not committed:
        return None
    record_id, existing_record_body = max(committed)
    if existing_record_body != record_body:
        raise ADCError("ADC pointer record does not match the requested publication")
    return record_id


_ADC_REPAIR_LOCAL_STAGES = {
    "ready": 0,
    "transaction-marker-attempted": 1,
    "transaction-marker-readback": 2,
    "intent-attempted": 3,
    "intent-readback": 4,
    "candidate-attempted": 5,
    "candidate-readback": 6,
    "checkpoint-attempted": 7,
    "checkpoint-readback": 8,
    "pointer-attempted": 9,
    "complete": 10,
}


def _adc_repair_attempt_recorder(
    root: Path, issue_number: int, *, plan_sha256: str,
    approval_scope_sha256: str, owner_decision_comment_id: int,
    anchor: ADCPointer, contract: ADC, operation_id: str,
) -> Callable[[str, int | None], None]:
    workspace = Path(os.path.abspath(root))
    if root.is_symlink() or not workspace.is_dir():
        raise ADCError("ADC pointer repair requires a regular local workspace for its durable attempt journal")
    path = workspace / ".p_ases" / "state" / str(issue_number) / "adc-pointer-repair" / f"{plan_sha256}.json"
    try:
        path.relative_to(workspace)
    except ValueError as exc:
        raise ADCError("ADC pointer repair attempt journal escaped its workspace") from exc
    if path_has_symlink(path, root=workspace) or path.is_symlink():
        raise ADCError("ADC pointer repair attempt journal path cannot contain a symlink")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path_has_symlink(path, root=workspace) or path.is_symlink():
        raise ADCError("ADC pointer repair attempt journal path cannot contain a symlink")
    fixed = {
        "schema": "PASES_ADC_POINTER_REPAIR_LOCAL_STATE_V1",
        "operation_id": operation_id,
        "plan_sha256": plan_sha256,
        "approval_scope_sha256": approval_scope_sha256,
        "owner_decision_comment_id": owner_decision_comment_id,
        "issue_number": issue_number,
        "anchor_comment_id": anchor.comment_id,
        "anchor_sha256": anchor.sha256,
        "candidate_sha256": contract.sha256,
        "candidate_byte_length": contract.byte_length,
    }
    if path.exists():
        if not path.is_file():
            raise ADCError("ADC pointer repair attempt journal is not a regular file")
        try:
            raw = path.read_bytes()
            state = json.loads(raw.decode("utf-8", errors="strict"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ADCError("ADC pointer repair attempt journal is unreadable or malformed") from exc
        if (not isinstance(state, dict) or set(state) != {*fixed, "stage"}
                or any(state.get(key) != value for key, value in fixed.items())
                or _canonical_repair_state(state) != raw
                or state.get("stage") not in _ADC_REPAIR_LOCAL_STAGES):
            raise ADCError("ADC pointer repair attempt journal differs from the exact approved operation")
    else:
        state = {**fixed, "stage": "ready"}
        _write_adc_repair_state(path, state, workspace)

    def record(stage: str, observed_remote_stage: int | None = None) -> None:
        nonlocal state
        if stage == "reconcile":
            if type(observed_remote_stage) is not int or not 0 <= observed_remote_stage <= 5:
                raise ADCError("ADC pointer repair remote stage observation is invalid")
            attempted_thresholds = {1: 1, 3: 2, 5: 3, 7: 4, 9: 5}
            current_rank = _ADC_REPAIR_LOCAL_STAGES[state["stage"]]
            for threshold, remote_rank in attempted_thresholds.items():
                if current_rank == threshold and observed_remote_stage < remote_rank:
                    raise ADCError("ADC pointer repair has an ambiguous prior write; retry is blocked")
            observed_local_rank = observed_remote_stage * 2
            if observed_local_rank > current_rank:
                state = {**state, "stage": next(
                    name for name, rank in _ADC_REPAIR_LOCAL_STAGES.items()
                    if rank == observed_local_rank
                )}
                _write_adc_repair_state(path, state, workspace)
            elif observed_local_rank < current_rank and current_rank % 2 == 0:
                raise ADCError("ADC pointer repair remote evidence regressed behind its durable local journal")
            return
        if stage not in _ADC_REPAIR_LOCAL_STAGES:
            raise ADCError("ADC pointer repair local stage is unknown")
        target_rank = _ADC_REPAIR_LOCAL_STAGES[stage]
        current_rank = _ADC_REPAIR_LOCAL_STAGES[state["stage"]]
        if target_rank < current_rank:
            if target_rank % 2 == 0:
                return
            raise ADCError("ADC pointer repair local attempt stage cannot move backwards")
        if target_rank > current_rank + 1:
            raise ADCError("ADC pointer repair local attempt skipped a durable stage")
        if target_rank != current_rank:
            state = {**state, "stage": stage}
            _write_adc_repair_state(path, state, workspace)

    return record


def _canonical_repair_state(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _replace_adc_repair_state(temp_name: str, destination: Path) -> None:
    if os.name == "nt":
        # Windows requires a write-through replacement instead of directory fsync.
        import ctypes

        move_file_ex = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
        move_file_ex.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32)
        move_file_ex.restype = ctypes.c_int
        flags = 0x00000001 | 0x00000008  # REPLACE_EXISTING | WRITE_THROUGH
        if not move_file_ex(temp_name, str(destination), flags):
            error = ctypes.get_last_error()
            raise OSError(error, ctypes.FormatError(error), str(destination))
        return

    os.replace(temp_name, destination)
    directory_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def _write_adc_repair_state(path: Path, value: dict[str, Any], workspace: Path) -> None:
    if path_has_symlink(path, root=workspace) or path.is_symlink():
        raise ADCError("ADC pointer repair attempt journal path cannot contain a symlink")
    raw = _canonical_repair_state(value)
    fd, temp_name = tempfile.mkstemp(prefix=".adc-repair-", dir=path.parent)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        _replace_adc_repair_state(temp_name, path)
    except OSError as exc:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise ADCError("ADC pointer repair attempt journal write was interrupted") from exc
    if path.read_bytes() != raw:
        raise ADCError("ADC pointer repair attempt journal failed exact readback")


def publish_adc(
    github: GitHub,
    issue_number: int,
    data: bytes,
    *,
    state: str = "draft",
    explicitly_approved: bool = False,
    supersede: bool = False,
    expected_current: ADCPointer | None = None,
    repair_predecessor: dict[str, Any] | None = None,
    pointer_repair: dict[str, Any] | None = None,
    pointer_repair_owner_decision_comment_id: int | None = None,
    pointer_repair_plan_sha256: str | None = None,
    pointer_repair_approval_scope_sha256: str | None = None,
    attempt_root: Path | None = None,
) -> ADCPointer:
    """Publish an ADC, serializing authorized pointer repairs across processes."""
    kwargs = {
        "state": state, "explicitly_approved": explicitly_approved, "supersede": supersede,
        "expected_current": expected_current, "repair_predecessor": repair_predecessor,
        "pointer_repair": pointer_repair,
        "pointer_repair_owner_decision_comment_id": pointer_repair_owner_decision_comment_id,
        "pointer_repair_plan_sha256": pointer_repair_plan_sha256,
        "pointer_repair_approval_scope_sha256": pointer_repair_approval_scope_sha256,
    }
    if pointer_repair is None:
        return _publish_adc_unlocked(github, issue_number, data, **kwargs)
    if (attempt_root is None or not isinstance(pointer_repair, dict)
            or not isinstance(pointer_repair_plan_sha256, str)
            or not isinstance(pointer_repair_approval_scope_sha256, str)
            or type(pointer_repair_owner_decision_comment_id) is not int
            or not isinstance(expected_current, ADCPointer)):
        raise ADCError("ADC pointer repair requires its durable local lock and attempt journal")
    contract = parse_adc(data, github.repo, issue_number)
    operation_id = _publication_operation_id(
        github.repo, issue_number, str(expected_current.comment_id), contract.sha256,
        contract.byte_length, "approved",
    )
    try:
        from .owner_recovery import OwnerRecoveryError, _operation_lock
        with _operation_lock(
            Path(attempt_root), issue_number, f"adc-pointer-repair-{pointer_repair_plan_sha256}",
        ):
            attempt_progress = _adc_repair_attempt_recorder(
                Path(attempt_root), issue_number, plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                anchor=expected_current, contract=contract, operation_id=operation_id,
            )
            pointer = _publish_adc_unlocked(
                github, issue_number, data, **kwargs, attempt_progress=attempt_progress,
            )
            attempt_progress("reconcile", 5)
            attempt_progress("complete")
            return pointer
    except OwnerRecoveryError as exc:
        raise ADCError(str(exc)) from exc


@contextmanager
def _publication_errors() -> Iterator[None]:
    try:
        yield
    except GitHubError as exc:
        raise ADCError(str(exc)) from exc


def _publish_adc_unlocked(
    github: GitHub,
    issue_number: int,
    data: bytes,
    *,
    state: str = "draft",
    explicitly_approved: bool = False,
    supersede: bool = False,
    expected_current: ADCPointer | None = None,
    repair_predecessor: dict[str, Any] | None = None,
    pointer_repair: dict[str, Any] | None = None,
    pointer_repair_owner_decision_comment_id: int | None = None,
    pointer_repair_plan_sha256: str | None = None,
    pointer_repair_approval_scope_sha256: str | None = None,
    attempt_progress: Callable[[str, int | None], None] | None = None,
) -> ADCPointer:
    """Publish exact ADC bytes and commit an append-only pointer record."""
    if state not in {"draft", "approved"}:
        raise ADCError("ADC state must be draft or approved")
    if type(supersede) is not bool or type(explicitly_approved) is not bool:
        raise ADCError("ADC approval and supersession flags must be explicit booleans")
    if expected_current is not None and not isinstance(expected_current, ADCPointer):
        raise ADCError("expected current ADC pointer is malformed")
    repair_decision_context = (pointer_repair_owner_decision_comment_id,
                               pointer_repair_plan_sha256, pointer_repair_approval_scope_sha256)
    if pointer_repair is None:
        if any(value is not None for value in repair_decision_context):
            raise ADCError("ADC pointer repair decision fields require an exact repair observation")
    elif (state != "approved" or supersede is not True
          or not isinstance(pointer_repair, dict)
          or pointer_repair.get("schema") != ADC_POINTER_REPAIR_OBSERVATION_SCHEMA
          or not isinstance(expected_current, ADCPointer)
          or type(pointer_repair_owner_decision_comment_id) is not int
          or pointer_repair_owner_decision_comment_id < 1
          or not isinstance(pointer_repair_plan_sha256, str)
          or not SHA256.fullmatch(pointer_repair_plan_sha256)
          or not isinstance(pointer_repair_approval_scope_sha256, str)
          or not SHA256.fullmatch(pointer_repair_approval_scope_sha256)):
        raise ADCError("ADC pointer repair requires its exact approved observation and V4 decision")
    if state == "approved" and explicitly_approved is not True:
        raise ADCError("publishing an approved ADC requires explicit user approval")
    # Parse before reading the live pointer; strict approval validation runs
    # below once the directly observed predecessor pointer is available.
    contract = parse_adc(data, github.repo, issue_number)
    # Publication checks need few names, so their passes use no saved read names.
    # The repair route journals locally between its reads, so each of its inspections has its own pass.
    first_check = verification_read_pass(github) if pointer_repair is None else nullcontext()
    with _publication_errors(), first_check:
        try:
            before = _check_issue(github.issue(issue_number), github.repo, issue_number)
        except GitHubError as exc:
            raise ADCError(str(exc)) from exc
        if before.get("state") != "open":
            raise ADCError("ADC can only be published to an open Issue")
        if before.get("body") is not None and not isinstance(before.get("body"), str):
            raise ADCError("GitHub Issue body is not text")
        old_body = before.get("body") or ""
        repair_attempt_ids: set[int] | None = None
        if pointer_repair is None:
            existing_pointer, _existing_operation_id, _existing_record_id = _latest_pointer_record(
                github, issue_number, issue_body=old_body,
            )
        else:
            _verify_adc_pointer_repair_decision(
                github, issue_number, subject_sha256=contract.sha256,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
            )
            try:
                completed = verify_adc(github, issue_number)
            except ADCError:
                completed = None
            if completed is not None:
                if (completed.contract.content != contract.content
                        or completed.pointer.sha256 != contract.sha256
                        or completed.pointer.state != "approved"):
                    raise ADCError("ADC pointer repair plan is stale because another current ADC is healthy")
                completed_attempt = _pointer_repair_attempt_tail(
                    github, issue_number, observation=pointer_repair,
                    owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                    plan_sha256=pointer_repair_plan_sha256,
                    approval_scope_sha256=pointer_repair_approval_scope_sha256,
                    anchor=expected_current, contract=contract,
                )
                if (not completed_attempt["has_commit"]
                        or not completed_attempt["has_checkpoint"]
                        or completed_attempt["pointer"] != completed.pointer):
                    raise ADCError("healthy ADC does not carry this exact authorized pointer repair")
                completed_anchor, completed_observation = inspect_adc_pointer_repair(
                    github, issue_number, expected_observation=pointer_repair,
                    allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                    allowed_additional_comment_ids=completed_attempt["attempt_ids"],
                )
                if completed_anchor != expected_current or completed_observation != pointer_repair:
                    raise ADCError("completed ADC pointer repair no longer matches its approved observation")
                if attempt_progress is not None:
                    attempt_progress("reconcile", 5)
                    attempt_progress("complete")
                return completed.pointer
            repair_attempt = _pointer_repair_attempt_tail(
                github, issue_number, observation=pointer_repair,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
                anchor=expected_current, contract=contract,
            )
            repair_attempt_ids = repair_attempt["attempt_ids"]
            has_commit = repair_attempt["has_commit"]
            has_checkpoint = repair_attempt["has_checkpoint"]
            if has_commit:
                raise ADCError("ADC pointer repair has an ambiguous pointer commit; no retry was attempted")
            if has_checkpoint and repair_attempt["candidate_id"] is None:
                raise ADCError("ADC pointer repair checkpoint has no exact candidate; no retry was attempted")
            if attempt_progress is not None:
                observed_stage = (5 if repair_attempt["has_commit"] else
                                  4 if repair_attempt["has_checkpoint"] else
                                  3 if repair_attempt["candidate_id"] is not None else
                                  2 if repair_attempt["intent_id"] is not None else
                                  1 if repair_attempt["marker_id"] is not None else 0)
                attempt_progress("reconcile", observed_stage)
            existing_pointer, live_observation = inspect_adc_pointer_repair(
                github, issue_number, expected_observation=pointer_repair,
                allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                allowed_additional_comment_ids=repair_attempt_ids,
            )
            if live_observation != pointer_repair:
                raise ADCError("ADC pointer repair observation differs from the exact approved plan")
            _verify_adc_pointer_repair_decision(
                github, issue_number, subject_sha256=contract.sha256,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
            )
        current_verified: VerifiedADC | None = None
        if existing_pointer is not None:
            if pointer_repair is not None:
                if expected_current != existing_pointer:
                    raise ADCError("ADC pointer repair anchor differs from the exact expected predecessor")
            else:
                try:
                    current_verified = verify_adc(github, issue_number)
                except ADCError:
                    if repair_predecessor is None:
                        raise
                    repair_pointer, observation = inspect_adc_supersede_repair(github, issue_number)
                    if repair_pointer != existing_pointer or observation != repair_predecessor:
                        raise ADCError("ADC repair predecessor differs from the exact approved observation")
                    current_verified = None
                else:
                    if current_verified.pointer != existing_pointer:
                        raise ADCError("current ADC pointer changed while it was being verified")
                    if (existing_pointer.sha256 == contract.sha256
                            and existing_pointer.byte_length == contract.byte_length
                            and existing_pointer.state == state):
                        # This also makes a retry after the pointer record was created idempotent.
                        if current_verified.contract.content != contract.content:
                            raise ADCError("current ADC comment does not match the requested exact bytes")
                        return current_verified.pointer
                    if repair_predecessor is not None:
                        raise ADCError("ADC repair predecessor is healthy; create a normal supersession plan")
            if not supersede:
                raise ADCError("Issue already has an ADC; use explicit supersession to publish another immutable comment")
        if state == "approved":
            # Validate a new publication against the currently verified generation
            # before creating its durable transaction marker or any other comment.
            validate_approval_ready_adc(
                data, github.repo, issue_number,
                current_pointer=existing_pointer, check_current_pointer=True,
            )
        if expected_current is not None and existing_pointer != expected_current:
            raise ADCError("current ADC pointer differs from the exact expected predecessor")
        _require_current_publisher(github, state)
    try:
        body_text = data.decode("utf-8", errors="strict")
        if pointer_repair is not None:
            repair_attempt = _pointer_repair_attempt_tail(
                github, issue_number, observation=pointer_repair,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
                anchor=existing_pointer, contract=contract,
            )
            marker_anchor, marker_before_observation = inspect_adc_pointer_repair(
                github, issue_number, expected_observation=pointer_repair,
                allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                allowed_additional_comment_ids=repair_attempt["attempt_ids"],
            )
            if marker_anchor != existing_pointer or marker_before_observation != pointer_repair:
                raise ADCError("ADC pointer repair observation changed before its transaction marker")
        if (pointer_repair is not None and attempt_progress is not None
                and repair_attempt["marker_id"] is None):
            attempt_progress("transaction-marker-attempted")
        operation_id, transaction_marker_id = _publication_transaction(
            github, issue_number, contract, state=state, current_pointer=existing_pointer,
        )
        if pointer_repair is None:
            with verification_read_pass(github):
                comment_id = _publication_candidate(
                    github, issue_number, contract, issue_body=old_body, current_pointer=existing_pointer,
                    repair_predecessor=repair_predecessor, transaction_marker_id=transaction_marker_id,
                    state=state,
                )
            if comment_id is None:
                created = github.create_issue_comment(issue_number, body_text)
                comment_id = created.get("id") if isinstance(created, dict) else None
        else:
            after_marker = _check_issue(github.issue(issue_number), github.repo, issue_number)
            if after_marker.get("state") != "open" or after_marker.get("body", "") != old_body:
                raise ADCError("Issue identity, state, or ADC pointer changed during publication")
            repair_attempt = _pointer_repair_attempt_tail(
                    github, issue_number, observation=pointer_repair,
                    owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                    plan_sha256=pointer_repair_plan_sha256,
                    approval_scope_sha256=pointer_repair_approval_scope_sha256,
                    anchor=existing_pointer, contract=contract,
                )
            repair_attempt_ids = repair_attempt["attempt_ids"]
            if repair_attempt["has_commit"]:
                raise ADCError("ADC pointer repair has an ambiguous pointer commit; no retry was attempted")
            marker_pointer, marker_observation = inspect_adc_pointer_repair(
                github, issue_number, expected_observation=pointer_repair,
                allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                allowed_additional_comment_ids=repair_attempt_ids,
            )
            if marker_observation != pointer_repair:
                raise ADCError("ADC pointer repair observation changed after its transaction marker")
            def missing_marker_is_ambiguous() -> None:
                raise ADCError("ADC pointer repair transaction marker readback is missing")

            verified_marker_id = _append_pointer_repair_artifact(
                github, issue_number, repair_attempt["marker_body"],
                label="transaction marker", owner_id=_repository_owner_id(github),
                minimum_comment_id=pointer_repair_owner_decision_comment_id,
                before_attempt=missing_marker_is_ambiguous,
            )
            if verified_marker_id != transaction_marker_id:
                raise ADCError("ADC pointer repair transaction marker ID changed during readback")
            if attempt_progress is not None:
                attempt_progress("transaction-marker-readback")
            owner_id = _repository_owner_id(github)
            permission_cache: dict[str, tuple[int, str | None]] = {}
            intent_body = _pointer_repair_intent_body(
                operation_id=operation_id, plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                anchor=existing_pointer, observation=pointer_repair,
                candidate_sha256=contract.sha256, candidate_byte_length=contract.byte_length,
            )

            def recheck_repair_observation() -> None:
                current_attempt = _pointer_repair_attempt_tail(
                    github, issue_number, observation=pointer_repair,
                    owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                    plan_sha256=pointer_repair_plan_sha256,
                    approval_scope_sha256=pointer_repair_approval_scope_sha256,
                    anchor=existing_pointer, contract=contract,
                )
                current_anchor, current_observation = inspect_adc_pointer_repair(
                    github, issue_number, expected_observation=pointer_repair,
                    allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                    allowed_additional_comment_ids=current_attempt["attempt_ids"],
                )
                if current_anchor != existing_pointer or current_observation != pointer_repair:
                    raise ADCError("ADC pointer repair observation changed before its next append")

            def mark_intent_attempt() -> None:
                recheck_repair_observation()
                if attempt_progress is not None:
                    attempt_progress("intent-attempted")

            intent_id = _append_pointer_repair_artifact(
                github, issue_number, intent_body, label="Intent", owner_id=owner_id,
                before_attempt=mark_intent_attempt,
            )
            if intent_id <= transaction_marker_id:
                raise ADCError("ADC pointer repair Intent does not follow its transaction marker")
            if attempt_progress is not None:
                attempt_progress("intent-readback")
            repair_attempt = _pointer_repair_attempt_tail(
                github, issue_number, observation=pointer_repair,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
                anchor=existing_pointer, contract=contract,
            )
            intent_anchor, intent_observation = inspect_adc_pointer_repair(
                github, issue_number, expected_observation=pointer_repair,
                allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                allowed_additional_comment_ids=repair_attempt["attempt_ids"],
            )
            if intent_anchor != existing_pointer or intent_observation != pointer_repair:
                raise ADCError("ADC pointer repair observation changed after its Intent")
            if marker_pointer != existing_pointer:
                raise ADCError("ADC pointer journal advanced during publication")
            if repair_predecessor is not None:
                repair_pointer, observation = inspect_adc_supersede_repair(github, issue_number)
                if repair_pointer != existing_pointer or observation != repair_predecessor:
                    raise ADCError("ADC repair predecessor changed after the publication marker")
            repair_attempt = _pointer_repair_attempt_tail(
                github, issue_number, observation=pointer_repair,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
                anchor=existing_pointer, contract=contract,
            )
            intent_id = repair_attempt["intent_id"]
            if type(intent_id) is not int:
                raise ADCError("ADC pointer repair candidate requires its exact durable Intent")

            def mark_candidate_attempt() -> None:
                recheck_repair_observation()
                if attempt_progress is not None:
                    attempt_progress("candidate-attempted")

            comment_id = _append_pointer_repair_artifact(
                github, issue_number, body_text, label="candidate ADC", owner_id=owner_id,
                minimum_comment_id=intent_id, before_attempt=mark_candidate_attempt,
            )
            if attempt_progress is not None:
                attempt_progress("candidate-readback")
        if type(comment_id) is not int or comment_id < 1:
            raise ADCError("created ADC comment is missing a valid Comment ID")
        permission_cache: dict[str, tuple[int, str | None]] = {}
        with verification_read_pass(github):
            named = _check_comment(
                github.issue_comment(issue_number, comment_id), github.repo, issue_number, comment_id,
            )
            owner_id = _repository_owner_id(github)
            named_role = _comment_carrier_role(github, named, owner_id, permission_cache)
            _require_carrier_role(named_role, state, "ADC comment")
            if not isinstance(named.get("body"), str):
                raise ADCError("named ADC comment has no text body")
            readback = named["body"].encode("utf-8", errors="strict")
            digest = hashlib.sha256(readback).hexdigest()
            if (readback != contract.content or digest != contract.sha256
                    or len(readback) != contract.byte_length):
                raise ADCError("named ADC comment readback does not match the exact submitted bytes")
            after_comment = _check_issue(github.issue(issue_number), github.repo, issue_number)
            if after_comment.get("state") != "open" or after_comment.get("body", "") != old_body:
                raise ADCError("Issue identity, state, or ADC pointer changed during publication")
            pointer = ADCPointer(comment_id, digest, len(readback), state)
            predecessor_id = "none" if existing_pointer is None else str(existing_pointer.comment_id)
            record_body = _pointer_record_body(
                operation_id, predecessor_id, pointer, github.repo, issue_number,
            )
            # Pointer publication is append-only. GitHub does not support conditional PATCH on
            # Issues, so changing the body after a GET would risk replacing another writer's edit.
            # The comment journal is the source of truth; its comment IDs define ordering.
            if pointer_repair is not None:
                repair_attempt = _pointer_repair_attempt_tail(
                        github, issue_number, observation=pointer_repair,
                        owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                        plan_sha256=pointer_repair_plan_sha256,
                        approval_scope_sha256=pointer_repair_approval_scope_sha256,
                        anchor=existing_pointer, contract=contract,
                    )
                repair_attempt_ids = repair_attempt["attempt_ids"]
                if repair_attempt["has_commit"] or repair_attempt["pointer"] != pointer:
                    raise ADCError("ADC pointer repair commit already exists or candidate changed")
                latest_before_commit, latest_observation = inspect_adc_pointer_repair(
                    github, issue_number, expected_observation=pointer_repair,
                    allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                    allowed_additional_comment_ids=repair_attempt_ids,
                )
                if latest_observation != pointer_repair:
                    raise ADCError("ADC pointer repair observation changed before its commit record")
            else:
                latest_before_commit, _latest_operation_id, _latest_record_id = _latest_pointer_record(
                    github, issue_number, issue_body=after_comment.get("body") or "",
                )
            if latest_before_commit != existing_pointer:
                raise ADCError("ADC pointer journal advanced during publication; refusing a stale commit")
            if repair_predecessor is not None:
                repair_pointer, observation = inspect_adc_supersede_repair(github, issue_number)
                if repair_pointer != existing_pointer or observation != repair_predecessor:
                    raise ADCError("ADC repair predecessor changed before the pointer commit")
            committed_id = (None if pointer_repair is not None else _committed_pointer_record(
                github, issue_number, operation_id=operation_id, record_body=record_body,
                owner_id=owner_id, permission_cache=permission_cache,
            ))
        repair_record_id: int | None = None
        if pointer_repair is not None:
            anchor_record_id = pointer_repair.get("anchor_record_comment_id")
            anchor_record_sha = pointer_repair.get("anchor_record_sha256")
            if type(anchor_record_id) is not int or not isinstance(anchor_record_sha, str):
                raise ADCError("ADC pointer repair approved anchor record is incomplete")
            repair_record_body = _pointer_repair_record_body(
                operation_id=operation_id, plan_sha256=pointer_repair_plan_sha256,
                approval_scope_sha256=pointer_repair_approval_scope_sha256,
                owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                anchor=existing_pointer, anchor_record_comment_id=anchor_record_id,
                anchor_record_sha256=anchor_record_sha,
                observation=pointer_repair, pointer=pointer,
            )
            def mark_checkpoint_attempt() -> None:
                recheck_repair_observation()
                if attempt_progress is not None:
                    attempt_progress("checkpoint-attempted")

            repair_record_id = _append_pointer_repair_artifact(
                github, issue_number, repair_record_body, label="checkpoint",
                owner_id=owner_id, minimum_comment_id=comment_id,
                before_attempt=mark_checkpoint_attempt,
            )
            if repair_record_id <= comment_id:
                raise ADCError("ADC pointer repair checkpoint is missing or precedes its candidate ADC")
            if attempt_progress is not None:
                attempt_progress("checkpoint-readback")
            repair_attempt = _pointer_repair_attempt_tail(
                    github, issue_number, observation=pointer_repair,
                    owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                    plan_sha256=pointer_repair_plan_sha256,
                    approval_scope_sha256=pointer_repair_approval_scope_sha256,
                    anchor=existing_pointer, contract=contract,
                )
            repair_attempt_ids = repair_attempt["attempt_ids"]
            if repair_attempt["has_commit"]:
                raise ADCError("ADC pointer repair pointer record already exists; no retry was attempted")
            repair_anchor, repair_observation_now = inspect_adc_pointer_repair(
                github, issue_number, expected_observation=pointer_repair,
                allowed_owner_decision_comment_id=pointer_repair_owner_decision_comment_id,
                allowed_additional_comment_ids=repair_attempt_ids,
            )
            if repair_anchor != existing_pointer or repair_observation_now != pointer_repair:
                raise ADCError("ADC pointer repair observation changed before its pointer commit")
        if pointer_repair is not None:
            if type(repair_record_id) is not int:
                raise ADCError("ADC pointer repair pointer requires its exact checkpoint")

            def mark_pointer_attempt() -> None:
                recheck_repair_observation()
                if attempt_progress is not None:
                    attempt_progress("pointer-attempted")

            record_id = _append_pointer_repair_artifact(
                github, issue_number, record_body, label="pointer record", owner_id=owner_id,
                minimum_comment_id=repair_record_id, before_attempt=mark_pointer_attempt,
            )
        elif committed_id is not None:
            record_id = committed_id
        else:
            created_record = github.create_issue_comment(issue_number, record_body)
            record_id = created_record.get("id") if isinstance(created_record, dict) else None
            if type(record_id) is not int or record_id <= comment_id:
                raise ADCError("created ADC pointer record is missing a valid later Comment ID")
        with verification_read_pass(github):
            named_record = _check_comment(
                github.issue_comment(issue_number, record_id), github.repo, issue_number, record_id,
            )
            pointer_role = _comment_carrier_role(github, named_record, owner_id, permission_cache)
            _require_carrier_role(pointer_role, state, "ADC pointer record")
            if named_record.get("body") != record_body:
                raise ADCError("ADC pointer record readback does not match the requested publication")
            final = _check_issue(github.issue(issue_number), github.repo, issue_number)
            if final.get("state") != "open":
                raise ADCError("Issue closed during ADC publication")
            final_pointer, final_operation_id, final_record_id = _latest_pointer_record(
                github, issue_number, issue_body=final.get("body") or "",
            )
            if (final_pointer != pointer or final_operation_id != operation_id
                    or final_record_id is None or final_record_id < record_id):
                raise ADCError("ADC pointer journal readback changed during publication")
        if attempt_progress is not None and pointer_repair is not None:
            attempt_progress("complete")
        return pointer
    except GitHubError as exc:
        raise ADCError(str(exc)) from exc


def _latest_current_adc_pointer(
    github: GitHub, issue_number: int, issue: dict[str, Any],
    *, pages: Sequence[Sequence[dict[str, Any]]] | None = None,
) -> tuple[ADCPointer | None, str | None, int | None]:
    """Select the newest pointer, without validating superseded ADC generations.

    Validate the selected marker's exact identity and at most one immediately
    preceding marker to detect competing writes from the same predecessor.
    This reader never dereferences an old ADC body or traverses the full chain.
    """
    if pages is None:
        count = issue.get("comments")
        recent_reader = getattr(github, "issue_comment_pages_newest", None)
        if callable(recent_reader) and type(count) is int and count >= 0:
            pages = recent_reader(issue_number, count)
        else:
            # Legacy transports and test doubles supply their own local snapshot.
            pages = (github.issue_comments(issue_number),)

    selected: list[tuple[int, str, str, ADCPointer]] = []
    owner_id: int | None = None
    permission_cache: dict[str, tuple[int, str | None]] = {}
    for page in pages:
        for row in reversed(page):
            body = row.get("body") if isinstance(row, dict) else None
            if isinstance(body, str) and body.startswith(ADC_POINTER_REPAIR_RECORD_SENTINEL):
                if not selected:
                    raise ADCError("ADC pointer repair checkpoint has no committed successor pointer")
                repair_match = _parse_pointer_repair_record_body(body)
                if repair_match is None:
                    raise ADCError("ADC pointer repair checkpoint is malformed")
                repair_operation = repair_match.group(1)
                boundary_index = (0 if len(selected) == 1 else 1)
                boundary = selected[boundary_index]
                if repair_operation == boundary[1]:
                    full_comments = github.issue_comments(issue_number)
                    repair_id = row.get("id")
                    repair_rows = [candidate for candidate in full_comments
                                   if isinstance(candidate, dict) and candidate.get("id") == repair_id]
                    if len(repair_rows) != 1:
                        raise ADCError("ADC pointer repair checkpoint is missing or duplicated")
                    _verify_pointer_repair_record(
                        github, issue_number, repair_rows[0], boundary, full_comments,
                    )
                    return selected[0][3], selected[0][1], selected[0][0]
                if len(selected) == 1:
                    raise ADCError("ADC pointer repair checkpoint differs from its successor pointer")
                break
            if not isinstance(body, str) or not body.startswith(POINTER_RECORD_SENTINEL):
                continue
            if owner_id is None:
                owner_id = _repository_owner_id(github)
            author_role = _comment_carrier_role(github, row, owner_id, permission_cache)
            if author_role is None:
                continue
            record_id = row.get("id")
            if type(record_id) is not int or record_id < 1:
                raise ADCError("current ADC pointer record has no valid comment ID")
            _check_comment(row, github.repo, issue_number, record_id)
            match = _parse_pointer_record_body(body, github.repo, issue_number)
            if match is None:
                raise ADCError("current ADC pointer marker is malformed")
            operation, predecessor, adc_id, digest, byte_length, state = match.groups()
            _require_carrier_role(author_role, state, "ADC pointer record")
            pointer = ADCPointer(int(adc_id), digest, int(byte_length), state)
            if (pointer.comment_id >= record_id or operation != _publication_operation_id(
                    github.repo, issue_number, predecessor, digest, pointer.byte_length, state)):
                raise ADCError("current ADC pointer marker identity or order is invalid")
            selected.append((record_id, operation, predecessor, pointer))
            if len(selected) == 2:
                break
        if len(selected) == 2:
            break
    if not selected:
        return parse_pointer(issue.get("body") or ""), None, None

    current = selected[0]
    if len(selected) == 2:
        previous = selected[1]
        if (current[2] == previous[2]
                and (current[1] != previous[1] or current[3] != previous[3])):
            raise ADCError("current ADC pointer contains competing publications from one predecessor")
        if current[2] != str(previous[3].comment_id):
            raise ADCError("current ADC pointer does not name the directly previous trusted generation")
        if current[3].comment_id <= previous[3].comment_id:
            raise ADCError("current ADC pointer generation is not strictly forward")
    else:
        legacy = parse_pointer(issue.get("body") or "")
        expected_predecessor = "none" if legacy is None else str(legacy.comment_id)
        if current[2] != expected_predecessor:
            raise ADCError("current ADC pointer does not continue the legacy pointer")
        if legacy is not None and current[3].comment_id <= legacy.comment_id:
            raise ADCError("current ADC pointer generation is not strictly forward")
    return current[3], current[1], current[0]


def verify_adc(github: GitHub, issue_number: int) -> VerifiedADC:
    try:
        with verification_read_pass(github):
            issue = _check_issue(github.issue(issue_number), github.repo, issue_number)
            pointer, _operation_id, _record_id = _latest_current_adc_pointer(
                github, issue_number, issue,
            )
            if pointer is None:
                raise ADCError("Issue has no Agent Development Contract pointer")
            named = github.issue_comment(issue_number, pointer.comment_id)
            comment = _check_comment(named, github.repo, issue_number, pointer.comment_id)
            owner_id = _repository_owner_id(github)
            comment_role = _comment_carrier_role(github, comment, owner_id)
            _require_carrier_role(comment_role, pointer.state, "named ADC comment")
            issue_after = _check_issue(github.issue(issue_number), github.repo, issue_number)
            if (issue.get("body") != issue_after.get("body")
                    or issue.get("state") != issue_after.get("state")
                    or issue.get("comments") != issue_after.get("comments")):
                raise ADCError("Issue changed during current ADC readback")
    except GitHubError as exc:
        raise ADCError(str(exc)) from exc
    if not isinstance(comment.get("body"), str):
        raise ADCError("named ADC comment has no text body")
    content = comment["body"].encode("utf-8", errors="strict")
    digest = hashlib.sha256(content).hexdigest()
    if digest != pointer.sha256 or len(content) != pointer.byte_length:
        raise ADCError("ADC pointer SHA-256 or byte length does not match the named comment")
    contract = parse_adc(content, github.repo, issue_number)
    return VerifiedADC(contract, pointer)


@verified_reads
def inspect_adc_supersede_repair(
    github: GitHub, issue_number: int,
) -> tuple[ADCPointer, dict[str, Any]]:
    """Read an exact, repairable ADC predecessor without changing the pointer journal.

    This is only for planning an owner-approved ADC_SUPERSEDE when the current
    pointer record is valid but its named approved comment is missing or no
    longer matches the immutable pointer. A malformed, competing, or changed
    pointer record remains a hard failure.
    """
    issue_before = _check_issue(github.issue(issue_number), github.repo, issue_number)
    if issue_before.get("state") != "open" or not is_ordinary_issue_target(issue_before, issue_number, repository=github.repo):
        raise ADCError("ADC repair requires an open ordinary single or child Issue")
    comments = github.issue_comments(issue_number)
    _ordered_comment_snapshot(comments)
    pointer, _operation_id, pointer_record_id = _latest_current_adc_pointer(
        github, issue_number, issue_before, pages=(comments,),
    )
    if pointer is None or pointer_record_id is None:
        raise ADCError("ADC repair requires an existing current pointer record")
    if pointer.state != "approved":
        raise ADCError("ADC repair requires the current approved ADC pointer")

    def fingerprint(row: Any, comment_id: int) -> tuple[Any, ...]:
        comment = _check_comment(row, github.repo, issue_number, comment_id)
        body = comment.get("body")
        created, updated = comment.get("created_at"), comment.get("updated_at")
        author = comment.get("user")
        if (not isinstance(created, str) or not isinstance(updated, str)
                or not isinstance(author, dict) or type(author.get("id")) is not int
                or author["id"] < 1 or not isinstance(author.get("login"), str)
                or not author["login"] or author.get("type") != "User"):
            raise ADCError("ADC repair comment identity or timestamps are incomplete")
        return (
            comment_id, body, created, updated, author["id"], author["login"].casefold(),
            author["type"], comment.get("issue_url"), comment.get("html_url"), comment.get("url"),
        )

    def read_triplet(
        comment_id: int, *, allow_missing: bool = False,
    ) -> tuple[tuple[Any, ...], dict[str, Any]] | None:
        listed_rows = [row for row in comments if isinstance(row, dict) and row.get("id") == comment_id]
        if len(listed_rows) > 1:
            raise ADCError("ADC repair comment appears more than once in the complete Issue snapshot")
        try:
            direct_before = github.issue_comment(issue_number, comment_id)
        except GitHubError as exc:
            if not allow_missing or exc.status_code != 404 or listed_rows:
                raise ADCError("ADC repair direct comment read failed") from exc
            try:
                github.issue_comment(issue_number, comment_id)
            except GitHubError as second_exc:
                if second_exc.status_code != 404:
                    raise ADCError("ADC repair direct comment readback failed") from second_exc
                return None
            raise ADCError("ADC repair comment appeared during direct readback")
        if not listed_rows:
            raise ADCError("ADC repair comment is absent from the complete Issue snapshot")
        try:
            direct_after = github.issue_comment(issue_number, comment_id)
        except GitHubError as exc:
            raise ADCError("ADC repair direct comment readback failed") from exc
        values = (
            fingerprint(direct_before, comment_id),
            fingerprint(listed_rows[0], comment_id),
            fingerprint(direct_after, comment_id),
        )
        if values[0] != values[1] or values[1] != values[2]:
            raise ADCError("ADC repair comment changed during direct/list/direct readback")
        expected_urls = (
            f"https://api.github.com/repos/{github.repo}/issues/{issue_number}",
            f"https://github.com/{github.repo}/issues/{issue_number}#issuecomment-{comment_id}",
            f"https://api.github.com/repos/{github.repo}/issues/comments/{comment_id}",
        )
        actual_urls = tuple(value.casefold() if isinstance(value, str) else None for value in values[1][7:])
        if actual_urls != tuple(value.casefold() for value in expected_urls):
            raise ADCError("ADC repair comment URLs do not match its Issue")
        return values[1], direct_after

    pointer_readback = read_triplet(pointer_record_id)
    if pointer_readback is None:
        raise ADCError("current ADC pointer record is missing")
    pointer_fingerprint, pointer_carrier = pointer_readback
    if pointer_fingerprint[2] != pointer_fingerprint[3]:
        raise ADCError("current ADC pointer record was edited")
    pointer_body = pointer_fingerprint[1]
    if not isinstance(pointer_body, str):
        raise ADCError("current ADC pointer record has no text body")
    pointer_match = _parse_pointer_record_body(pointer_body, github.repo, issue_number)
    if pointer_match is None:
        raise ADCError("current ADC pointer record is malformed")
    operation, _predecessor_id, adc_comment_id, digest, byte_length, state = pointer_match.groups()
    if (int(adc_comment_id) != pointer.comment_id or digest != pointer.sha256
            or int(byte_length) != pointer.byte_length or state != "approved"
            or operation != _publication_operation_id(
                github.repo, issue_number, pointer_match.group(2), digest, int(byte_length), state,
            )):
        raise ADCError("current ADC pointer record identity changed")
    owner_id = _repository_owner_id(github)
    pointer_role = _comment_carrier_role(github, pointer_carrier, owner_id)
    if pointer_role != "owner":
        raise ADCError("current approved ADC pointer record was not authored by the repository owner")

    adc_readback = read_triplet(pointer.comment_id, allow_missing=True)
    observation: dict[str, Any]
    if adc_readback is None:
        observation = {
            "schema": ADC_SUPERSEDE_REPAIR_OBSERVATION_SCHEMA,
            "status": "MISSING",
            "pointer_record_comment_id": pointer_record_id,
            "pointer_record_body_sha256": hashlib.sha256(pointer_body.encode("utf-8")).hexdigest(),
            "adc_comment_created_at": None,
            "adc_comment_updated_at": None,
            "adc_comment_author_id": None,
            "adc_comment_body_sha256": None,
            "adc_comment_byte_length": None,
        }
    else:
        adc_fingerprint, adc_carrier = adc_readback
        adc_role = _comment_carrier_role(github, adc_carrier, owner_id)
        if adc_role != "owner":
            raise ADCError("current approved ADC comment author is not the repository owner")
        body = adc_fingerprint[1]
        content = body.encode("utf-8", errors="strict") if isinstance(body, str) else None
        body_sha = hashlib.sha256(content).hexdigest() if content is not None else None
        byte_length = len(content) if content is not None else None
        if body_sha == pointer.sha256 and byte_length == pointer.byte_length:
            raise ADCError("current ADC predecessor is healthy; use ordinary supersession")
        observation = {
            "schema": ADC_SUPERSEDE_REPAIR_OBSERVATION_SCHEMA,
            "status": "BODY_MISMATCH" if content is not None else "NON_TEXT",
            "pointer_record_comment_id": pointer_record_id,
            "pointer_record_body_sha256": hashlib.sha256(pointer_body.encode("utf-8")).hexdigest(),
            "adc_comment_created_at": adc_fingerprint[2],
            "adc_comment_updated_at": adc_fingerprint[3],
            "adc_comment_author_id": adc_fingerprint[4],
            "adc_comment_body_sha256": body_sha,
            "adc_comment_byte_length": byte_length,
        }

    issue_after = _check_issue(github.issue(issue_number), github.repo, issue_number)
    if (issue_before.get("body") != issue_after.get("body")
            or issue_before.get("state") != issue_after.get("state")
            or issue_before.get("comments") != issue_after.get("comments")):
        raise ADCError("Issue changed during ADC repair inspection")
    return pointer, observation


@verified_reads
def inspect_adc_pointer_repair(
    github: GitHub, issue_number: int, *, expected_observation: dict[str, Any] | None = None,
    allowed_owner_decision_comment_id: int | None = None,
    allowed_additional_comment_ids: set[int] | None = None,
) -> tuple[ADCPointer, dict[str, Any]]:
    """Select the last independently verified approved anchor before a damaged tail.

    The complete comment history is observed twice. Only a contiguous valid
    owner-authored pointer prefix followed by one or more malformed pointer
    records is repairable. A valid record after the first damaged record, an
    unstable snapshot, a non-owner control record, or a missing approved anchor
    remains a hard failure. No remote state is changed.
    """
    issue_before = _check_issue(github.issue(issue_number), github.repo, issue_number)
    if issue_before.get("state") != "open" or not is_ordinary_issue_target(issue_before, issue_number, repository=github.repo):
        raise ADCError("ADC pointer repair requires an open ordinary single or child Issue")
    try:
        comments_before = github.issue_comments(issue_number)
        _ordered_comment_snapshot(comments_before)
        issue_mid = _check_issue(github.issue(issue_number), github.repo, issue_number)
        comments_after = github.issue_comments(issue_number)
        _ordered_comment_snapshot(comments_after)
        issue_after = _check_issue(github.issue(issue_number), github.repo, issue_number)
    except GitHubError as exc:
        raise ADCError("ADC pointer repair could not observe the complete Issue history") from exc
    if (issue_before.get("body") != issue_mid.get("body") or issue_mid.get("body") != issue_after.get("body")
            or issue_before.get("state") != issue_mid.get("state") or issue_mid.get("state") != issue_after.get("state")
            or issue_before.get("comments") != issue_mid.get("comments")
            or issue_mid.get("comments") != issue_after.get("comments")):
        raise ADCError("Issue identity changed during ADC pointer repair observation")
    before_fingerprints = tuple(_repair_comment_fingerprint(row, github.repo, issue_number)
                                for row in comments_before)
    after_fingerprints = tuple(_repair_comment_fingerprint(row, github.repo, issue_number)
                               for row in comments_after)
    if before_fingerprints != after_fingerprints:
        raise ADCError("complete ADC pointer repair comment history changed during observation")
    if type(issue_after.get("comments")) is int and issue_after["comments"] != len(comments_after):
        raise ADCError("ADC pointer repair comment pagination is incomplete")

    owner_id = _repository_owner_id(github)
    permission_cache: dict[str, tuple[int, str | None]] = {}
    allowed_checkpoint_ids = set(allowed_additional_comment_ids or ())
    if allowed_owner_decision_comment_id is not None:
        allowed_checkpoint_ids.add(allowed_owner_decision_comment_id)
    record_rows = [row for row in comments_after
                   if isinstance(row, dict) and isinstance(row.get("body"), str)
                   and row["body"].startswith(POINTER_RECORD_SENTINEL)]
    if not record_rows:
        raise ADCError("ADC pointer repair requires a damaged pointer-journal tail and an approved anchor")
    previously_authorized_damage: set[int] = set()
    authorized_successor_ids: set[int] = set()
    for checkpoint in (row for row in comments_after if isinstance(row, dict)
                       and isinstance(row.get("body"), str)
                       and row["body"].startswith(ADC_POINTER_REPAIR_RECORD_SENTINEL)):
        checkpoint_id = checkpoint.get("id")
        checkpoint_match = _parse_pointer_repair_record_body(checkpoint.get("body"))
        if type(checkpoint_id) is not int or checkpoint_match is None:
            raise ADCError("ADC pointer repair history contains a malformed checkpoint")
        checkpoint_operation = checkpoint_match.group(1)
        successors: list[tuple[int, str, str, ADCPointer]] = []
        for candidate in record_rows:
            candidate_id = candidate.get("id")
            candidate_body = candidate.get("body")
            parsed = (_parse_pointer_record_body(candidate_body, github.repo, issue_number)
                      if isinstance(candidate_body, str) else None)
            if parsed is None or type(candidate_id) is not int or candidate_id <= checkpoint_id:
                continue
            operation, predecessor, adc_id, digest, byte_text, state = parsed.groups()
            if operation == checkpoint_operation:
                successors.append((candidate_id, operation, predecessor,
                                   ADCPointer(int(adc_id), digest, int(byte_text), state)))
        is_current_attempt_checkpoint = (
            checkpoint_id in allowed_checkpoint_ids and expected_observation is not None
            and checkpoint_id > expected_observation.get("observed_last_comment_id", 0)
        )
        if not successors and is_current_attempt_checkpoint:
            continue
        if len(successors) != 1:
            raise ADCError("ADC pointer repair history contains an unresolved checkpoint")
        _verify_pointer_repair_record(
            github, issue_number, checkpoint, successors[0], comments_after,
        )
        if is_current_attempt_checkpoint:
            authorized_successor_ids.add(successors[0][0])
        anchor_record_id = int(checkpoint_match.group(8))
        observation_last_id = int(checkpoint_match.group(12))
        for candidate in record_rows:
            candidate_id = candidate.get("id")
            candidate_body = candidate.get("body")
            if (type(candidate_id) is int and anchor_record_id < candidate_id <= observation_last_id
                    and isinstance(candidate_body, str)
                    and _parse_pointer_record_body(candidate_body, github.repo, issue_number) is None):
                previously_authorized_damage.add(candidate_id)
    valid: list[tuple[int, str, str, ADCPointer, dict[str, Any]]] = []
    damaged: list[dict[str, Any]] = []
    saw_damage = False
    legacy_pointer = parse_pointer(issue_before.get("body") or "")
    for listed in record_rows:
        record_id = listed.get("id")
        if type(record_id) is not int or record_id < 1:
            raise ADCError("ADC pointer repair record has an invalid Comment ID")
        _check_comment(listed, github.repo, issue_number, record_id)
        role = _comment_carrier_role(github, listed, owner_id, permission_cache)
        if role != "owner":
            raise ADCError("ADC pointer repair encountered a non-owner pointer record")
        try:
            direct_before = _check_comment(github.issue_comment(issue_number, record_id),
                                           github.repo, issue_number, record_id)
            listed_again = [row for row in github.issue_comments(issue_number)
                            if isinstance(row, dict) and row.get("id") == record_id]
            direct_after = _check_comment(github.issue_comment(issue_number, record_id),
                                          github.repo, issue_number, record_id)
        except GitHubError as exc:
            raise ADCError("ADC pointer repair record failed direct/list/direct readback") from exc
        if (len(listed_again) != 1
                or _repair_comment_fingerprint(listed, github.repo, issue_number)
                   != _repair_comment_fingerprint(listed_again[0], github.repo, issue_number)
                or _repair_comment_fingerprint(direct_before, github.repo, issue_number)
                   != _repair_comment_fingerprint(listed_again[0], github.repo, issue_number)
                or _repair_comment_fingerprint(listed_again[0], github.repo, issue_number)
                   != _repair_comment_fingerprint(direct_after, github.repo, issue_number)):
            raise ADCError("ADC pointer repair record changed during direct/list/direct readback")
        body = listed["body"]
        match = _parse_pointer_record_body(body, github.repo, issue_number)
        if match is None:
            if record_id in previously_authorized_damage:
                continue
            saw_damage = True
            damaged.append({
                "comment_id": record_id,
                "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            })
            continue
        if record_id in authorized_successor_ids:
            continue
        if saw_damage:
            raise ADCError("a valid ADC pointer record follows the damaged journal tail")
        operation, predecessor, adc_id, digest, byte_length_text, state = match.groups()
        pointer = ADCPointer(int(adc_id), digest, int(byte_length_text), state)
        if (operation != _publication_operation_id(
                github.repo, issue_number, predecessor, digest, pointer.byte_length, state,
            ) or pointer.comment_id >= record_id):
            raise ADCError("ADC pointer repair found a pointer record with invalid identity or order")
        expected_predecessor = (str(valid[-1][3].comment_id) if valid else
                                str(legacy_pointer.comment_id) if legacy_pointer is not None else "none")
        if predecessor != expected_predecessor:
            raise ADCError("ADC pointer repair anchor chain is discontinuous")
        valid.append((record_id, operation, predecessor, pointer, listed))
    if authorized_successor_ids and expected_observation is not None:
        saw_damage = True
        expected_damage = expected_observation.get("damaged_records")
        if not isinstance(expected_damage, list):
            raise ADCError("ADC pointer repair approved damage observation is malformed")
        damaged = list(expected_damage)
    if not saw_damage or not valid or valid[-1][3].state != "approved":
        raise ADCError("ADC pointer repair requires a damaged tail after a verified approved anchor")

    anchor_record_id, _operation, _predecessor, anchor, anchor_row = valid[-1]
    anchor_body = anchor_row.get("body")
    if not isinstance(anchor_body, str):
        raise ADCError("ADC pointer repair approved anchor has no text record")
    anchor_role = _comment_carrier_role(github, anchor_row, owner_id, permission_cache)
    _require_carrier_role(anchor_role, "approved", "ADC pointer repair anchor")
    anchor_comment = _check_comment(github.issue_comment(issue_number, anchor.comment_id),
                                    github.repo, issue_number, anchor.comment_id)
    anchor_listed = [row for row in comments_after
                     if isinstance(row, dict) and row.get("id") == anchor.comment_id]
    anchor_after = _check_comment(github.issue_comment(issue_number, anchor.comment_id),
                                  github.repo, issue_number, anchor.comment_id)
    if len(anchor_listed) != 1:
        raise ADCError("ADC pointer repair approved anchor comment is absent or duplicated")
    verified_anchor = _verify_adc_comment_triplet(
        github, issue_number, anchor, anchor_comment, anchor_listed[0], anchor_after,
    )
    if verified_anchor.contract.sha256 != anchor.sha256:
        raise ADCError("ADC pointer repair approved anchor body differs from its pointer")

    observation_sha256, observed_count, observed_last_id = _repair_observation_digest(
        issue_after, comments_after, github.repo, issue_number,
    )
    observation = {
        "schema": ADC_POINTER_REPAIR_OBSERVATION_SCHEMA,
        "anchor_comment_id": anchor.comment_id,
        "anchor_sha256": anchor.sha256,
        "anchor_byte_length": anchor.byte_length,
        "anchor_state": anchor.state,
        "anchor_record_comment_id": anchor_record_id,
        "anchor_record_sha256": hashlib.sha256(anchor_body.encode("utf-8")).hexdigest(),
        "damaged_records": damaged,
        "journal_observation_sha256": observation_sha256,
        "observed_comment_count": observed_count,
        "observed_last_comment_id": observed_last_id,
    }
    allowed_ids = set(allowed_additional_comment_ids or ())
    if allowed_owner_decision_comment_id is not None:
        allowed_ids.add(allowed_owner_decision_comment_id)
    if allowed_ids:
        if any(type(comment_id) is not int or comment_id < 1 for comment_id in allowed_ids):
            raise ADCError("ADC pointer repair allowed tail IDs are invalid")
        if type(allowed_owner_decision_comment_id) is not int or allowed_owner_decision_comment_id < 1:
            if allowed_owner_decision_comment_id is not None:
                raise ADCError("ADC pointer repair owner decision ID is invalid")
        if expected_observation is None:
            raise ADCError("ADC pointer repair retry requires its exact approved observation")
        expected_last_id = expected_observation.get("observed_last_comment_id")
        prefix = [row for row in comments_after
                  if isinstance(row, dict) and type(row.get("id")) is int
                  and row["id"] <= expected_last_id]
        tail = [row for row in comments_after
                if isinstance(row, dict) and type(row.get("id")) is int
                and row["id"] > expected_last_id]
        tail_ids = {row.get("id") for row in tail}
        if tail_ids != allowed_ids or len(tail) != len(allowed_ids):
            raise ADCError("ADC pointer repair history changed after its exact approval plan")
        prefix_digest, prefix_count, prefix_last_id = _repair_observation_digest(
            issue_after, prefix, github.repo, issue_number,
        )
        if (prefix_digest != expected_observation.get("journal_observation_sha256")
                or prefix_count != expected_observation.get("observed_comment_count")
                or prefix_last_id != expected_last_id
                or {**observation, "journal_observation_sha256": prefix_digest,
                    "observed_comment_count": prefix_count,
                    "observed_last_comment_id": prefix_last_id} != expected_observation):
            raise ADCError("ADC pointer repair approved observation no longer matches its complete history")
        return anchor, expected_observation
    if expected_observation is not None and observation != expected_observation:
        raise ADCError("ADC pointer repair observation changed after plan creation")
    return anchor, observation


def _verify_pointer_repair_record(
    github: GitHub, issue_number: int, listed: dict[str, Any],
    current: tuple[int, str, str, ADCPointer], comments: Sequence[dict[str, Any]],
) -> None:
    """Verify that a repair checkpoint authorizes exactly the current pointer."""
    repair_id = listed.get("id")
    if type(repair_id) is not int or repair_id < 1:
        raise ADCError("ADC pointer repair checkpoint has an invalid Comment ID")
    match = _parse_pointer_repair_record_body(listed.get("body"))
    if match is None:
        raise ADCError("ADC pointer repair checkpoint is malformed")
    (operation_id, plan_sha256, approval_scope_sha256, owner_decision_text,
     anchor_comment_text, anchor_sha256, anchor_bytes_text, anchor_record_text,
     anchor_record_sha256, observation_sha256, observation_count_text,
     observation_last_id_text, adc_comment_text, adc_sha256, adc_bytes_text) = match.groups()
    owner_decision_id = int(owner_decision_text)
    anchor = ADCPointer(int(anchor_comment_text), anchor_sha256, int(anchor_bytes_text), "approved")
    anchor_record_id = int(anchor_record_text)
    observed_count = int(observation_count_text)
    observed_last_id = int(observation_last_id_text)
    pointer = current[3]
    if (repair_id <= owner_decision_id or owner_decision_id <= observed_last_id
            or repair_id <= observed_last_id
            or anchor_record_id >= repair_id or observed_last_id < anchor_record_id
            or current[0] <= repair_id or current[2] != str(anchor.comment_id)
            or operation_id != current[1]
            or pointer.comment_id != int(adc_comment_text)
            or pointer.sha256 != adc_sha256 or pointer.byte_length != int(adc_bytes_text)
            or pointer.state != "approved"
            or operation_id != _publication_operation_id(
                github.repo, issue_number, str(anchor.comment_id), pointer.sha256,
                pointer.byte_length, pointer.state,
            )):
        raise ADCError("ADC pointer repair checkpoint does not bind its owner-approved pointer")
    _ordered_comment_snapshot(comments)
    prefix = [row for row in comments if isinstance(row, dict)
              and type(row.get("id")) is int and row["id"] <= observed_last_id]
    digest, count, last_id = _repair_observation_digest(
        _check_issue(github.issue(issue_number), github.repo, issue_number),
        prefix, github.repo, issue_number,
    )
    if (digest != observation_sha256 or count != observed_count or last_id != observed_last_id):
        raise ADCError("ADC pointer repair checkpoint no longer matches its bound history snapshot")
    pointer_rows = [row for row in prefix if isinstance(row, dict)
                    and isinstance(row.get("body"), str)
                    and row["body"].startswith(POINTER_RECORD_SENTINEL)]
    anchor_rows = [row for row in pointer_rows if row.get("id") == anchor_record_id]
    if (len(anchor_rows) != 1 or hashlib.sha256(anchor_rows[0]["body"].encode("utf-8")).hexdigest()
            != anchor_record_sha256):
        raise ADCError("ADC pointer repair checkpoint lost its exact approved anchor record")
    saw_damage = False
    last_valid: tuple[int, str, str, ADCPointer] | None = None
    for row in pointer_rows:
        record_id = row.get("id")
        if type(record_id) is not int or record_id > anchor_record_id:
            continue
        parsed = _parse_pointer_record_body(row["body"], github.repo, issue_number)
        if parsed is None:
            saw_damage = True
            continue
        operation, predecessor, adc_id, sha256, byte_text, state = parsed.groups()
        candidate = ADCPointer(int(adc_id), sha256, int(byte_text), state)
        if (operation != _publication_operation_id(
                github.repo, issue_number, predecessor, sha256, candidate.byte_length, state,
            ) or candidate.comment_id >= record_id):
            raise ADCError("ADC pointer repair checkpoint contains an invalid pre-anchor record")
        last_valid = (record_id, operation, predecessor, candidate)
    if (last_valid is None or last_valid[0] != anchor_record_id or last_valid[3] != anchor
            or saw_damage):
        raise ADCError("ADC pointer repair checkpoint anchor is not the last valid record before damage")
    tail_pointer_rows = [row for row in pointer_rows if isinstance(row, dict)
                         and type(row.get("id")) is int and row["id"] > anchor_record_id]
    if (not tail_pointer_rows or any(_parse_pointer_record_body(row["body"], github.repo, issue_number)
                                     is not None for row in tail_pointer_rows)):
        raise ADCError("ADC pointer repair checkpoint does not describe a damaged journal tail")
    for row in tail_pointer_rows:
        damaged_id = row.get("id")
        if type(damaged_id) is not int:
            raise ADCError("ADC pointer repair damaged record has no valid Comment ID")
        damaged_before = _check_comment(github.issue_comment(issue_number, damaged_id),
                                        github.repo, issue_number, damaged_id)
        damaged_listed = [candidate for candidate in comments
                          if isinstance(candidate, dict) and candidate.get("id") == damaged_id]
        damaged_after = _check_comment(github.issue_comment(issue_number, damaged_id),
                                       github.repo, issue_number, damaged_id)
        if (len(damaged_listed) != 1
                or _repair_comment_fingerprint(damaged_before, github.repo, issue_number)
                   != _repair_comment_fingerprint(damaged_listed[0], github.repo, issue_number)
                or _repair_comment_fingerprint(damaged_listed[0], github.repo, issue_number)
                   != _repair_comment_fingerprint(damaged_after, github.repo, issue_number)):
            raise ADCError("ADC pointer repair damaged record failed direct/list/direct readback")

    anchor_row = anchor_rows[0]
    anchor_direct = _check_comment(github.issue_comment(issue_number, anchor_record_id),
                                   github.repo, issue_number, anchor_record_id)
    anchor_listed = [row for row in comments if isinstance(row, dict) and row.get("id") == anchor_record_id]
    anchor_after = _check_comment(github.issue_comment(issue_number, anchor_record_id),
                                  github.repo, issue_number, anchor_record_id)
    if (len(anchor_listed) != 1 or _repair_comment_fingerprint(anchor_direct, github.repo, issue_number)
            != _repair_comment_fingerprint(anchor_row, github.repo, issue_number)
            or _repair_comment_fingerprint(anchor_after, github.repo, issue_number)
            != _repair_comment_fingerprint(anchor_row, github.repo, issue_number)):
        raise ADCError("ADC pointer repair checkpoint anchor failed direct/list/direct readback")
    named_before = _check_comment(github.issue_comment(issue_number, anchor.comment_id),
                                  github.repo, issue_number, anchor.comment_id)
    named_listed = [row for row in comments if isinstance(row, dict) and row.get("id") == anchor.comment_id]
    named_after = _check_comment(github.issue_comment(issue_number, anchor.comment_id),
                                 github.repo, issue_number, anchor.comment_id)
    if len(named_listed) != 1:
        raise ADCError("ADC pointer repair checkpoint anchor ADC comment is missing")
    _verify_adc_comment_triplet(github, issue_number, anchor, named_before, named_listed[0], named_after)

    owner_id = _repository_owner_id(github)
    try:
        from .owner_consent import OwnerDecisionError, read_verified_owner_decision
        decision = read_verified_owner_decision(
            github, issue_number=issue_number, owner_id=owner_id,
            operation="ADC_POINTER_REPAIR", subject_sha256=pointer.sha256,
            expected_plan_sha256=plan_sha256, repository_id=None,
            expected_approval_scope_sha256=approval_scope_sha256,
            expected_schema="PASES_OWNER_DECISION_V4",
        )
    except OwnerDecisionError as exc:
        raise ADCError("ADC pointer repair checkpoint lacks its exact V4 owner decision") from exc
    if decision.comment_id != owner_decision_id:
        raise ADCError("ADC pointer repair checkpoint names another owner decision")

    repair_observation = {
        "anchor_record_comment_id": anchor_record_id,
        "anchor_record_sha256": anchor_record_sha256,
        "journal_observation_sha256": observation_sha256,
        "observed_comment_count": observed_count,
        "observed_last_comment_id": observed_last_id,
    }
    expected_intent = _pointer_repair_intent_body(
        operation_id=operation_id, plan_sha256=plan_sha256,
        approval_scope_sha256=approval_scope_sha256,
        owner_decision_comment_id=owner_decision_id,
        anchor=anchor, observation=repair_observation,
        candidate_sha256=pointer.sha256, candidate_byte_length=pointer.byte_length,
    )
    intent_rows = [row for row in comments if isinstance(row, dict)
                   and row.get("body") == expected_intent]
    if (len(intent_rows) != 1 or type(intent_rows[0].get("id")) is not int
            or not owner_decision_id < intent_rows[0]["id"] < pointer.comment_id):
        raise ADCError("ADC pointer repair checkpoint lacks its exact preceding Intent")
    intent_id = intent_rows[0]["id"]
    intent_before = _check_comment(github.issue_comment(issue_number, intent_id),
                                   github.repo, issue_number, intent_id)
    intent_listed = intent_rows[0]
    intent_after = _check_comment(github.issue_comment(issue_number, intent_id),
                                  github.repo, issue_number, intent_id)
    if (_repair_comment_fingerprint(intent_before, github.repo, issue_number)
            != _repair_comment_fingerprint(intent_listed, github.repo, issue_number)
            or _repair_comment_fingerprint(intent_listed, github.repo, issue_number)
            != _repair_comment_fingerprint(intent_after, github.repo, issue_number)
            or _comment_carrier_role(github, intent_after, owner_id) != "owner"):
        raise ADCError("ADC pointer repair Intent failed direct/list/direct Owner readback")

    repair_before = _check_comment(github.issue_comment(issue_number, repair_id),
                                   github.repo, issue_number, repair_id)
    repair_listed = [row for row in comments if isinstance(row, dict) and row.get("id") == repair_id]
    repair_after = _check_comment(github.issue_comment(issue_number, repair_id),
                                  github.repo, issue_number, repair_id)
    if (len(repair_listed) != 1
            or _repair_comment_fingerprint(repair_before, github.repo, issue_number)
               != _repair_comment_fingerprint(repair_listed[0], github.repo, issue_number)
            or _repair_comment_fingerprint(repair_listed[0], github.repo, issue_number)
               != _repair_comment_fingerprint(repair_after, github.repo, issue_number)):
        raise ADCError("ADC pointer repair checkpoint failed direct/list/direct readback")
    if _comment_carrier_role(github, repair_after, owner_id) != "owner":
        raise ADCError("ADC pointer repair checkpoint was not authored by the repository Owner")


def _verify_adc_pointer_repair_decision(
    github: GitHub, issue_number: int, *, subject_sha256: str,
    owner_decision_comment_id: int, plan_sha256: str, approval_scope_sha256: str,
) -> None:
    try:
        from .owner_consent import OwnerDecisionError, read_verified_owner_decision
        decision = read_verified_owner_decision(
            github, issue_number=issue_number, owner_id=_repository_owner_id(github),
            operation="ADC_POINTER_REPAIR", subject_sha256=subject_sha256,
            expected_plan_sha256=plan_sha256, repository_id=None,
            expected_approval_scope_sha256=approval_scope_sha256,
            expected_schema="PASES_OWNER_DECISION_V4",
        )
    except OwnerDecisionError as exc:
        raise ADCError("ADC pointer repair lacks its exact V4 owner decision") from exc
    if decision.comment_id != owner_decision_comment_id:
        raise ADCError("ADC pointer repair decision ID differs from the exact owner carrier")


def _verify_adc_comment_triplet(
    github: GitHub,
    issue_number: int,
    pointer: ADCPointer,
    direct_before: Any,
    listed: Any,
    direct_after: Any,
) -> VerifiedADC:
    """Validate one ADC carrier against direct/list/direct reads from one operation."""
    fingerprints: list[tuple[Any, ...]] = []
    for row in (direct_before, listed, direct_after):
        _check_comment(row, github.repo, issue_number, pointer.comment_id)
        body = row.get("body")
        created, updated = row.get("created_at"), row.get("updated_at")
        author = row.get("user")
        if (not isinstance(body, str) or not isinstance(created, str) or not isinstance(updated, str)
                or created != updated or not isinstance(author, dict)
                or type(author.get("id")) is not int or author["id"] < 1
                or not isinstance(author.get("login"), str) or not author["login"]
                or author.get("type") != "User"):
            raise ADCError("historical ADC comment was edited or has no stable human author")
        fingerprints.append((row.get("id"), body, created, updated,
                             author["id"], author["login"].casefold(), author["type"],
                             row.get("issue_url"), row.get("html_url"), row.get("url")))
    if fingerprints[0] != fingerprints[1] or fingerprints[1] != fingerprints[2]:
        raise ADCError("historical ADC comment changed during direct/list/direct readback")
    comment_id = pointer.comment_id
    expected_urls = (f"https://api.github.com/repos/{github.repo}/issues/{issue_number}",
                     f"https://github.com/{github.repo}/issues/{issue_number}#issuecomment-{comment_id}",
                     f"https://api.github.com/repos/{github.repo}/issues/comments/{comment_id}")
    actual_urls = tuple(value.casefold() if isinstance(value, str) else None
                         for value in fingerprints[1][7:])
    if actual_urls != tuple(value.casefold() for value in expected_urls):
        raise ADCError("historical ADC comment repository URLs do not match its Issue")
    data = fingerprints[1][1].encode("utf-8", errors="strict")
    contract = parse_adc(data, github.repo, issue_number)
    digest = hashlib.sha256(data).hexdigest()
    if digest != pointer.sha256 or len(data) != pointer.byte_length:
        raise ADCError("historical ADC comment does not match its immutable pointer")
    if contract.sha256 != digest or contract.byte_length != pointer.byte_length:
        raise ADCError("historical ADC comment does not match its immutable pointer")
    return VerifiedADC(contract, pointer)


def _ordered_comment_snapshot(comments: Sequence[dict[str, Any]]) -> None:
    """Reject incomplete-looking, duplicated, or reordered paginated snapshots."""
    ids = [row.get("id") if isinstance(row, dict) else None for row in comments]
    if (any(type(comment_id) is not int or comment_id < 1 for comment_id in ids)
            or ids != sorted(set(ids))):
        raise ADCError("complete Issue comment snapshot is duplicated or reordered")


def _pointer_snapshot(
    github: GitHub,
    issue_number: int,
    issue_body: str,
    comments: Sequence[dict[str, Any]],
) -> tuple[tuple[tuple[int, str, str, ADCPointer], ...], ADCPointer | None,
           str | None, int | None]:
    """Validate the full pointer chain from one complete comment snapshot."""
    _ordered_comment_snapshot(comments)
    try:
        latest, latest_operation, latest_record_id = _latest_pointer_record(
            github, issue_number, issue_body=issue_body, comments=comments,
        )
    except ADCError:
        raise

    repair_rows = [row for row in comments if isinstance(row, dict)
                   and isinstance(row.get("body"), str)
                   and row["body"].startswith(ADC_POINTER_REPAIR_RECORD_SENTINEL)]
    authorized_damaged_ids: set[int] = set()
    for repair_row in repair_rows:
        repair_id = repair_row.get("id")
        repair_match = _parse_pointer_repair_record_body(repair_row.get("body"))
        if type(repair_id) is not int or repair_match is None:
            raise ADCError("ADC pointer repair checkpoint is malformed")
        operation_id = repair_match.group(1)
        successors: list[tuple[int, str, str, ADCPointer]] = []
        for candidate in comments:
            body = candidate.get("body") if isinstance(candidate, dict) else None
            candidate_id = candidate.get("id") if isinstance(candidate, dict) else None
            if (type(candidate_id) is not int or candidate_id <= repair_id
                    or not isinstance(body, str) or not body.startswith(POINTER_RECORD_SENTINEL)):
                continue
            parsed = _parse_pointer_record_body(body, github.repo, issue_number)
            if parsed is None:
                continue
            operation, predecessor, adc_id, digest, byte_text, state = parsed.groups()
            if operation == operation_id:
                successors.append((candidate_id, operation, predecessor,
                                   ADCPointer(int(adc_id), digest, int(byte_text), state)))
        if len(successors) != 1:
            raise ADCError("ADC pointer repair checkpoint has no unique committed successor")
        _verify_pointer_repair_record(github, issue_number, repair_row, successors[0], comments)
        anchor_record_id = int(repair_match.group(8))
        observed_last_id = int(repair_match.group(12))
        for candidate in comments:
            candidate_id = candidate.get("id") if isinstance(candidate, dict) else None
            body = candidate.get("body") if isinstance(candidate, dict) else None
            if (type(candidate_id) is int and anchor_record_id < candidate_id <= observed_last_id
                    and isinstance(body, str) and body.startswith(POINTER_RECORD_SENTINEL)):
                if _parse_pointer_record_body(body, github.repo, issue_number) is None:
                    authorized_damaged_ids.add(candidate_id)

    rows: list[tuple[int, str, str, ADCPointer]] = []
    operation_ids: set[str] = set()
    for listed in comments:
        body = listed.get("body") if isinstance(listed, dict) else None
        if not isinstance(body, str) or not body.startswith(POINTER_RECORD_SENTINEL):
            continue
        record_id = listed.get("id")
        if type(record_id) is not int or record_id < 1:
            raise ADCError("ADC pointer record has an invalid Comment ID")
        _check_comment(listed, github.repo, issue_number, record_id)
        match = _parse_pointer_record_body(body, github.repo, issue_number)
        if match is None:
            if record_id in authorized_damaged_ids:
                continue
            raise ADCError("ADC pointer journal contains a malformed generation")
        operation_id, predecessor_id, adc_id_text, digest, byte_text, state = match.groups()
        pointer = ADCPointer(int(adc_id_text), digest, int(byte_text), state)
        if (operation_id in operation_ids
                or operation_id != _publication_operation_id(
                    github.repo, issue_number, predecessor_id, digest, pointer.byte_length, state,
                )):
            raise ADCError("ADC pointer journal duplicates or misidentifies a publication operation")
        operation_ids.add(operation_id)
        if pointer.comment_id >= record_id:
            raise ADCError("ADC generation pointer is not forward of its journal record")
        rows.append((record_id, body, predecessor_id, pointer))

    legacy = parse_pointer(issue_body)
    pointers: list[ADCPointer] = []
    if legacy is not None:
        pointers.append(legacy)
    previous_id = "none" if legacy is None else str(legacy.comment_id)
    for record_id, _body, predecessor_id, pointer in rows:
        if predecessor_id != previous_id:
            raise ADCError("ADC pointer journal contains a gap, rollback, or reordered predecessor")
        if pointers and pointer.comment_id <= pointers[-1].comment_id:
            raise ADCError("ADC generation journal is duplicated or not forward-only")
        pointers.append(pointer)
        previous_id = str(pointer.comment_id)
    if latest != (pointers[-1] if pointers else None):
        raise ADCError("current ADC pointer is not the terminal generation in its journal")
    if rows and latest_record_id != rows[-1][0]:
        raise ADCError("current ADC pointer journal record is not terminal")
    return tuple(rows), latest, latest_operation, latest_record_id


def _adc_snapshot_rows(
    github: GitHub,
    issue_number: int,
    comments: Sequence[dict[str, Any]],
    pointers: Sequence[ADCPointer],
) -> dict[int, dict[str, Any]]:
    wanted = {pointer.comment_id for pointer in pointers}
    found: dict[int, dict[str, Any]] = {}
    for row in comments:
        comment_id = row.get("id") if isinstance(row, dict) else None
        if comment_id not in wanted:
            continue
        _check_comment(row, github.repo, issue_number, comment_id)
        if comment_id in found:
            raise ADCError("ADC generation comment is duplicated in the complete Issue snapshot")
        found[comment_id] = row
    if set(found) != wanted:
        raise ADCError("ADC generation comment is missing from the complete Issue snapshot")
    return found


def verify_adc_generation(github: GitHub, issue_number: int, comment_id: int, sha256: str,
                         *, state: str) -> VerifiedADC:
    """Verify an exact historical ADC generation from the append-only pointer journal."""
    if type(comment_id) is not int or comment_id < 1 or not isinstance(sha256, str) or not SHA256.fullmatch(sha256):
        raise ADCError("historical ADC identity is malformed")
    if state not in {"draft", "approved"}:
        raise ADCError("historical ADC state is unknown")
    try:
        issue = _check_issue(github.issue(issue_number), github.repo, issue_number)
        journal_comments = github.issue_comments(issue_number)
        records, _current, _operation, _record_id = _pointer_snapshot(
            github, issue_number, issue.get("body") or "", journal_comments,
        )
        generations = ([parse_pointer(issue.get("body") or "")]
                       if parse_pointer(issue.get("body") or "") is not None else [])
        generations.extend(row[3] for row in records)
        matching = [row for row in generations
                    if row.comment_id == comment_id and row.sha256 == sha256 and row.state == state]
        if len(matching) != 1:
            raise ADCError("historical ADC generation is missing, duplicated, or has the wrong state")
        direct = _check_comment(github.issue_comment(issue_number, comment_id),
                                github.repo, issue_number, comment_id)
        readback_comments = github.issue_comments(issue_number)
        listed = [row for row in readback_comments
                  if isinstance(row, dict) and row.get("id") == comment_id]
        after = _check_comment(github.issue_comment(issue_number, comment_id),
                               github.repo, issue_number, comment_id)
    except GitHubError as exc:
        raise ADCError(str(exc)) from exc
    if len(listed) != 1:
        raise ADCError("historical ADC comment is missing or duplicated")
    return _verify_adc_comment_triplet(github, issue_number, matching[0], direct, listed[0], after)


def _verify_adc_forward_generations_uncached(
    github: GitHub, issue_number: int, *, prior_comment_id: int, prior_sha256: str,
    current_comment_id: int, current_sha256: str, allow_historical_target: bool = False,
) -> tuple[VerifiedADC, ...]:
    """Verify an approved range in the current ADC chain.

    New state must end at the current pointer. Immutable history may validate an
    earlier edge of that same current chain by explicitly opting into a
    historical target.
    """
    if (type(prior_comment_id) is not int or prior_comment_id < 1
            or type(current_comment_id) is not int or current_comment_id <= prior_comment_id
            or not isinstance(prior_sha256, str) or not SHA256.fullmatch(prior_sha256)
            or not isinstance(current_sha256, str) or not SHA256.fullmatch(current_sha256)
            or type(allow_historical_target) is not bool):
        raise ADCError("ADC successor range is malformed, stale or backward")
    try:
        issue_before = _check_issue(github.issue(issue_number), github.repo, issue_number)
        initial_comments = github.issue_comments(issue_number)
        initial_records, current_pointer, current_operation, current_record_id = _pointer_snapshot(
            github, issue_number, issue_before.get("body") or "", initial_comments,
        )
        if current_pointer is None or current_pointer.state != "approved":
            raise ADCError("current ADC pointer is missing or not approved")
        if (not allow_historical_target
                and (current_pointer.comment_id != current_comment_id
                     or current_pointer.sha256 != current_sha256)):
            raise ADCError("PRBinding does not match the current approved ADC pointer")

        legacy = parse_pointer(issue_before.get("body") or "")
        pointers = ([legacy] if legacy is not None else []) + [row[3] for row in initial_records]
        pointer_ids = [row.comment_id for row in pointers]
        prior_matches = [index for index, row in enumerate(pointers)
                         if row.comment_id == prior_comment_id and row.sha256 == prior_sha256]
        target_matches = [index for index, row in enumerate(pointers)
                          if row.comment_id == current_comment_id and row.sha256 == current_sha256]
        if (len(pointer_ids) != len(set(pointer_ids))
                or len(prior_matches) != 1 or len(target_matches) != 1
                or prior_matches[0] >= target_matches[0]):
            raise ADCError("ADC successor journal has a gap, rollback, duplicate, or unknown generation")
        selected = pointers[prior_matches[0]:target_matches[0] + 1]
        if any(pointer.state != "approved" for pointer in selected):
            raise ADCError("ADC successor range contains a non-approved generation")

        targets = list(selected)
        if current_pointer not in targets:
            targets.append(current_pointer)
        initial_adc_rows = _adc_snapshot_rows(github, issue_number, initial_comments, targets)
        def direct_read_batch(label: str) -> tuple[dict[int, dict[str, Any] | None], str | None]:
            rows: dict[int, dict[str, Any] | None] = {}
            failures: list[str] = []

            def read(pointer: ADCPointer) -> dict[str, Any]:
                return _check_comment(
                    github.issue_comment(issue_number, pointer.comment_id), github.repo,
                    issue_number, pointer.comment_id,
                )

            if not targets:
                return rows, None
            with ThreadPoolExecutor(
                    max_workers=min(ADC_DIRECT_READ_MAX_WORKERS, len(targets)),
                    thread_name_prefix="pases-adc-read") as executor:
                futures = [(pointer, executor.submit(read, pointer)) for pointer in targets]
                for pointer, future in futures:
                    try:
                        rows[pointer.comment_id] = future.result()
                    except Exception as exc:
                        rows[pointer.comment_id] = None
                        if not failures:
                            if isinstance(exc, (ADCError, GitHubError)):
                                failures.append(str(exc))
                            else:
                                failures.append(f"unexpected {type(exc).__name__}")
            if failures:
                return rows, f"{label}: {failures[0]}"
            return rows, None

        direct_before, direct_before_error = direct_read_batch("direct-before read failed")

        issue_after_snapshot = _check_issue(github.issue(issue_number), github.repo, issue_number)
        final_comments = github.issue_comments(issue_number)
        final_records, final_pointer, final_operation, final_record_id = _pointer_snapshot(
            github, issue_number, issue_after_snapshot.get("body") or "", final_comments,
        )
        if (issue_after_snapshot.get("body") != issue_before.get("body")
                or issue_after_snapshot.get("number") != issue_before.get("number")
                or issue_after_snapshot.get("repository_url") != issue_before.get("repository_url")
                or issue_after_snapshot.get("pull_request") != issue_before.get("pull_request")
                or issue_after_snapshot.get("state") != issue_before.get("state")):
            raise ADCError("Issue identity or body changed during ADC range validation")
        if (initial_records != final_records or final_pointer != current_pointer
                or final_operation != current_operation or final_record_id != current_record_id):
            raise ADCError("ADC pointer journal changed during the complete snapshot readback")
        final_adc_rows = _adc_snapshot_rows(github, issue_number, final_comments, targets)
        direct_after, direct_after_error = direct_read_batch("direct-after read failed")
        if direct_before_error is not None:
            raise ADCError(f"ADC generation direct read failed during the snapshot window: {direct_before_error}")
        if direct_after_error is not None:
            raise ADCError(f"ADC generation final direct read failed: {direct_after_error}")
    except GitHubError as exc:
        raise ADCError(str(exc)) from exc

    def fingerprint(row: dict[str, Any], comment_id: int) -> tuple[Any, ...]:
        _check_comment(row, github.repo, issue_number, comment_id)
        author = row.get("user")
        if not isinstance(author, dict):
            raise ADCError("ADC generation comment has no stable human author")
        return (
            row.get("id"), row.get("body"), row.get("created_at"), row.get("updated_at"),
            author.get("id"), author.get("login"), author.get("type"),
            row.get("issue_url"), row.get("html_url"), row.get("url"),
        )

    verified_by_id: dict[int, VerifiedADC] = {}
    for pointer in targets:
        comment_id = pointer.comment_id
        before = direct_before.get(comment_id)
        after = direct_after.get(comment_id)
        if before is None or after is None:
            raise ADCError("ADC generation direct read is missing")
        if (fingerprint(initial_adc_rows[comment_id], comment_id)
                != fingerprint(final_adc_rows[comment_id], comment_id)):
            raise ADCError("ADC generation list entry changed between complete snapshots")
        verified_by_id[comment_id] = _verify_adc_comment_triplet(
            github, issue_number, pointer, before,
            initial_adc_rows[comment_id], after,
        )
    if verified_by_id[current_pointer.comment_id].pointer != current_pointer:
        raise ADCError("current ADC body differs from its approved pointer")
    return tuple(verified_by_id[pointer.comment_id] for pointer in selected)


@contextmanager
def adc_forward_generation_scope(
    github: Any,
    issue_number: int,
    *,
    prior_comment_id: int,
    prior_sha256: str,
    current_comment_id: int,
    current_sha256: str,
) -> Iterator[None]:
    """Share one validated ADC range across a single immutable history read."""
    if not isinstance(github, GitHub):
        yield
        return
    if (type(issue_number) is not int or issue_number < 1
            or type(prior_comment_id) is not int or prior_comment_id < 1
            or type(current_comment_id) is not int or current_comment_id <= prior_comment_id
            or not isinstance(prior_sha256, str) or not SHA256.fullmatch(prior_sha256)
            or not isinstance(current_sha256, str) or not SHA256.fullmatch(current_sha256)):
        raise ADCError("ADC successor scope is malformed, stale or backward")
    scope = _ADCForwardGenerationScope(
        github, issue_number, github.repo.casefold(), prior_comment_id, prior_sha256,
        current_comment_id, current_sha256,
    )
    token: Token[_ADCForwardGenerationScope | None] = _ADC_FORWARD_GENERATION_SCOPE.set(scope)
    try:
        yield
    finally:
        _ADC_FORWARD_GENERATION_SCOPE.reset(token)


@contextmanager
def adc_forward_generation_session(github: Any, issue_number: int) -> Iterator[None]:
    """Reuse exact verified ADC ranges during one read-only lifecycle command."""
    if not isinstance(github, GitHub):
        yield
        return
    if type(issue_number) is not int or issue_number < 1:
        raise ADCError("ADC successor session Issue is malformed")
    repository = github.repo.casefold()
    existing = _ADC_FORWARD_GENERATION_SESSION.get()
    if (existing is not None and existing.github is github
            and existing.issue_number == issue_number and existing.repository == repository):
        # Nested lifecycle readers share the outer command's immutable range.
        yield
        return
    session = _ADCForwardGenerationSession(github, issue_number, repository, [])
    token: Token[_ADCForwardGenerationSession | None] = _ADC_FORWARD_GENERATION_SESSION.set(session)
    try:
        yield
    finally:
        _ADC_FORWARD_GENERATION_SESSION.reset(token)


def refresh_adc_forward_generation_session(github: Any, issue_number: int) -> None:
    """Discard request-local history before a command's final live readback."""
    session = _ADC_FORWARD_GENERATION_SESSION.get()
    if (session is not None and session.github is github
            and session.issue_number == issue_number
            and session.repository == github.repo.casefold()):
        session.ranges.clear()


def _select_verified_adc_range(
    generations: tuple[VerifiedADC, ...],
    *,
    prior_comment_id: int,
    prior_sha256: str,
    current_comment_id: int,
    current_sha256: str,
) -> tuple[VerifiedADC, ...]:
    prior_matches = [index for index, row in enumerate(generations)
                     if row.pointer.comment_id == prior_comment_id and row.pointer.sha256 == prior_sha256]
    current_matches = [index for index, row in enumerate(generations)
                       if row.pointer.comment_id == current_comment_id and row.pointer.sha256 == current_sha256]
    if (len(prior_matches) != 1 or len(current_matches) != 1
            or prior_matches[0] >= current_matches[0]):
        raise ADCError("ADC successor journal has a gap, rollback or unknown generation")
    return generations[prior_matches[0]:current_matches[0] + 1]


def _cached_session_range(
    session: _ADCForwardGenerationSession,
    *,
    prior_comment_id: int,
    prior_sha256: str,
    current_comment_id: int,
    current_sha256: str,
    require_current: bool,
) -> tuple[VerifiedADC, ...] | None:
    if session.repository != session.github.repo.casefold():
        return None
    for generations, current_verified in reversed(session.ranges):
        if (not generations or any(row.pointer.state != "approved" for row in generations)
                or (require_current and (not current_verified
                                         or generations[-1].pointer.comment_id != current_comment_id
                                         or generations[-1].pointer.sha256 != current_sha256))):
            continue
        try:
            return _select_verified_adc_range(
                generations, prior_comment_id=prior_comment_id, prior_sha256=prior_sha256,
                current_comment_id=current_comment_id, current_sha256=current_sha256,
            )
        except ADCError:
            continue
    return None


def verify_adc_forward_generations(
    github: GitHub,
    issue_number: int,
    *,
    prior_comment_id: int,
    prior_sha256: str,
    current_comment_id: int,
    current_sha256: str,
    allow_historical_target: bool = False,
) -> tuple[VerifiedADC, ...]:
    """Verify an approved ADC range, reusing a request-scoped immutable history check."""
    if (type(prior_comment_id) is not int or prior_comment_id < 1
            or type(current_comment_id) is not int or current_comment_id <= prior_comment_id
            or not isinstance(prior_sha256, str) or not SHA256.fullmatch(prior_sha256)
            or not isinstance(current_sha256, str) or not SHA256.fullmatch(current_sha256)
            or type(allow_historical_target) is not bool):
        raise ADCError("ADC successor range is malformed, stale or backward")
    scope = _ADC_FORWARD_GENERATION_SCOPE.get()
    session = _ADC_FORWARD_GENERATION_SESSION.get()
    if (session is not None
            and (session.github is not github or session.issue_number != issue_number
                 or session.repository != github.repo.casefold())):
        session = None
    if (scope is not None and scope.github is github and scope.issue_number == issue_number
            and scope.repository == github.repo.casefold()
            and allow_historical_target):
        if scope.verified is None:
            scope.verified = (_cached_session_range(
                session, prior_comment_id=scope.prior_comment_id,
                prior_sha256=scope.prior_sha256, current_comment_id=scope.current_comment_id,
                current_sha256=scope.current_sha256, require_current=False,
            ) if session is not None else None)
            if scope.verified is None:
                scope.verified = _verify_adc_forward_generations_uncached(
                    github, issue_number,
                    prior_comment_id=scope.prior_comment_id, prior_sha256=scope.prior_sha256,
                    current_comment_id=scope.current_comment_id, current_sha256=scope.current_sha256,
                    allow_historical_target=True,
                )
                if session is not None:
                    session.ranges.append((scope.verified, False))
        return _select_verified_adc_range(
            scope.verified, prior_comment_id=prior_comment_id, prior_sha256=prior_sha256,
            current_comment_id=current_comment_id, current_sha256=current_sha256,
        )
    if session is not None:
        cached = _cached_session_range(
            session, prior_comment_id=prior_comment_id, prior_sha256=prior_sha256,
            current_comment_id=current_comment_id, current_sha256=current_sha256,
            require_current=not allow_historical_target,
        )
        if cached is not None:
            return cached
        verified = _verify_adc_forward_generations_uncached(
            github, issue_number,
            prior_comment_id=prior_comment_id, prior_sha256=prior_sha256,
            current_comment_id=current_comment_id, current_sha256=current_sha256,
            allow_historical_target=allow_historical_target,
        )
        session.ranges.append((verified, not allow_historical_target))
        return verified
    return _verify_adc_forward_generations_uncached(
        github, issue_number,
        prior_comment_id=prior_comment_id, prior_sha256=prior_sha256,
        current_comment_id=current_comment_id, current_sha256=current_sha256,
        allow_historical_target=allow_historical_target,
    )


@dataclass(frozen=True)
class ADCRestore:
    verified: VerifiedADC
    changed: bool
    backup: Path | None


def _local_bytes(path: Path) -> bytes | None:
    """Read a regular file, or return None when nothing exists there."""
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ADCError(f"{path} is a symbolic link or not a regular file")
    return path.read_bytes()


def _verified_temporary(path: Path, data: bytes) -> Path:
    """Write the bytes to a private file next to the path and read them back."""
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            if hasattr(os, "fchmod"):
                os.fchmod(stream.fileno(), 0o600)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if temporary.read_bytes() != data:
            raise ADCError(f"the written bytes for {path} differ on readback")
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return temporary


def _create_exact(path: Path, data: bytes) -> None:
    """Create a complete new file. An existing file is never overwritten."""
    temporary = _verified_temporary(path, data)
    try:
        os.link(temporary, path)
    except FileExistsError as exc:
        raise ADCError(f"{path} appeared during the restore; nothing was overwritten") from exc
    finally:
        temporary.unlink(missing_ok=True)


def restore_adc(github: GitHub, issue_number: int, destination: Path, *, replace: bool = False) -> ADCRestore:
    """Write the verified contract without loss of a different local file."""
    verified = verify_adc(github, issue_number)
    data = verified.contract.content
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    existing = _local_bytes(destination)
    if existing is None:
        _create_exact(destination, data)
        return ADCRestore(verified, True, None)
    if existing == data:
        return ADCRestore(verified, False, None)
    if not replace:
        raise ADCError(f"{destination} has other bytes than the contract; nothing was changed. "
                       "Use --replace to save a backup and replace it")
    backup = destination.with_name(f"{destination.name}.{hashlib.sha256(existing).hexdigest()[:12]}.bak")
    saved = _local_bytes(backup)
    if saved is None:
        _create_exact(backup, existing)
        saved = _local_bytes(backup)
    if saved != existing:
        raise ADCError(f"{backup} has other bytes than the file to save; nothing was replaced")
    temporary = _verified_temporary(destination, data)
    try:
        if _local_bytes(destination) != existing:
            raise ADCError(f"{destination} changed during the restore; nothing was replaced")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return ADCRestore(verified, True, backup)


# No PASES_ marker: the phase check reads a comment with such a marker as a record of started work.
PROPOSAL_HEADER = ("> **承認前の契約案です。** まだ承認されていません。"
                   "承認された契約は、別のコメントで公開します。\n\n")


def _proposal(github: GitHub, issue_number: int, data: bytes) -> tuple[int, str] | None:
    """Find the newest comment that shows exactly this contract before its approval."""
    body = PROPOSAL_HEADER + data.decode("utf-8", errors="strict")
    owner_id = _repository_owner_id(github)
    roles: dict[str, tuple[int, str | None]] = {}
    for row in reversed(github.issue_comments(issue_number)):
        if (isinstance(row, dict) and row.get("body") == body and type(row.get("id")) is int
                and _comment_carrier_role(github, row, owner_id, roles) is not None):
            return row["id"], f"https://github.com/{github.repo}/issues/{issue_number}#issuecomment-{row['id']}"
    return None


def find_proposal(github: GitHub, issue_number: int, data: bytes) -> tuple[int, str] | None:
    """Return the comment ID and the link of the proposal, or None when no comment has the exact text."""
    try:
        return _proposal(github, issue_number, data)
    except (GitHubError, UnicodeError) as exc:
        raise ADCError(f"the comment of the proposed contract could not be read: {exc}") from exc


def propose_adc(github: GitHub, issue_number: int, data: bytes) -> tuple[int, str]:
    """Show the complete contract on its Issue before the approval. The same text is written only once.

    The comment is no contract carrier: it changes no pointer, and no reader accepts it as an approval.
    """
    parse_adc(data, github.repo, issue_number)
    try:
        issue = _check_issue(github.issue(issue_number), github.repo, issue_number)
        if issue.get("state") != "open":
            raise ADCError("a contract can only be proposed on an open Issue")
        _require_current_publisher(github, "draft")
        found = _proposal(github, issue_number, data)
        if found is None:
            try:
                github.create_issue_comment(issue_number, PROPOSAL_HEADER + data.decode("utf-8", errors="strict"))
            except GitHubError as exc:
                found = _proposal(github, issue_number, data)
                if found is None:
                    raise ADCError(f"the comment of the proposed contract was not confirmed; no retry: {exc}") from exc
            else:
                found = _proposal(github, issue_number, data)
    except (GitHubError, UnicodeError) as exc:
        raise ADCError(f"the contract could not be proposed: {exc}") from exc
    if found is None:
        raise ADCError("the comment of the proposed contract differs from the file")
    return found
