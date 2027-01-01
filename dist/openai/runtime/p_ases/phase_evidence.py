"""ADC-bound phase decision receipts for the ordinary Issue lifecycle."""

from __future__ import annotations

import contextlib
import hashlib
import json
import posixpath
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping, NamedTuple
from urllib.parse import urlsplit

from . import verification_reads
from .adc import (
    ADCError, VerifiedADC, adc_forward_generation_session,
    refresh_adc_forward_generation_session, verify_adc, verify_adc_generation, parse_pointer,
    _pointer_snapshot,
)
from .gate_policy import BOOTSTRAP_REPOSITORY, GatePolicyError, read_gate_selection, select_gate
from .consumer_activation import ConsumerActivationError, read_consumer_activation_history
from .immutable_object_reads import scoped_reads
from .operation_metrics import current_metrics
from .github import GitHub, GitHubError
from .execution import (
    ExecutionError, ExecutionIdentity, binding_digest, execution_identity_digest,
    read_binding, read_binding_history,
)
from .git import GitError, current_branch, head_sha40, is_ancestor
from .path_safety import path_has_symlink
from .phases import (
    IssueKind, Phase, PhaseError, current_phase, has_phase_label, issue_label_names, parse_phase_labels,
    resolve_issue_kind,
)
from .verification_reads import verified_reads
from .work import execution_binding_path


class PhaseEvidenceError(ValueError):
    pass


@contextlib.contextmanager
def verification_read_pass(github: GitHub, known_reads: set[str] | None = None, *,
                           check: str | None = None, issue_number: int | None = None):
    """Run one shared read pass and report its failures as Phase evidence errors."""
    try:
        with verification_reads.verification_read_pass(
                github, known_reads, check=check, issue_number=issue_number):
            yield
    except verification_reads.VerificationReadError as exc:
        raise PhaseEvidenceError(str(exc)) from exc


class VerifiedOrdinaryIssueContext(NamedTuple):
    """One exact read of the live facts needed to validate a phase receipt.

    Callers may reuse this value only within one command invocation. Mutation
    boundaries must acquire a fresh context; immutable history validation is
    therefore shared within a boundary without weakening before/after checks.
    """

    issue: dict[str, Any]
    verified_adc: VerifiedADC
    kind: IssueKind
    branch_ref: str
    commit_sha40: str
    binding_verified: bool


class _ImmutableCommitContentReadCache:
    """Cache exact Git commit file bytes during one historical receipt walk.

    Commit objects are immutable. Dynamic Issue, PR, comment, and permission
    reads continue through the underlying client without caching.
    """

    _MAX_ENTRIES = 512

    def __init__(self, github: Any) -> None:
        self._github = github
        self._content: dict[tuple[str, str], bytes] = {}

    def regular_content_at_ref(self, path: str, ref: str) -> bytes:
        if not isinstance(ref, str) or not SHA40.fullmatch(ref):
            return self._github.regular_content_at_ref(path, ref)
        key = (path, ref)
        cached = self._content.get(key)
        if cached is not None:
            return cached
        content = self._github.regular_content_at_ref(path, ref)
        if len(self._content) < self._MAX_ENTRIES:
            self._content[key] = content
        return content

    def __getattr__(self, name: str) -> Any:
        return getattr(self._github, name)


SENTINEL = "PASES_PHASE_DECISION_V1"
SENTINEL_V2 = "PASES_PHASE_DECISION_V2"
SENTINEL_V3 = "PASES_PHASE_DECISION_V3"
PHASE_DECISION_SENTINELS = (SENTINEL, SENTINEL_V2, SENTINEL_V3)
READY_REFRESH_SCHEMA = "PASES_PHASE_READY_REFRESH_V1"
READY_REFRESH_START = f"<!-- {READY_REFRESH_SCHEMA}\n"
FIELDS = {
    "schema", "repository", "issue_number", "issue_kind", "from_phase", "to_phase",
    "adc_comment_id", "adc_sha256", "branch_ref", "commit_sha40", "documents", "skip_reasons",
}
V2_FIELDS = FIELDS | {"phase_generation_comment_id", "phase_generation_sha256"}
V3_FIELDS = V2_FIELDS | {"binding_sha256", "scope_record_sha256"}
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
DOCUMENT_ROLES = {"specification", "design", "test-oracle"}
DOCUMENT_ROOTS = {
    "specification": "docs/specs/",
    "design": "docs/design/",
    "test-oracle": "docs/testing/",
}
BOOTSTRAP_ISSUES = {26, 27, 28, 29, 30, 31, 32}
IMPACT_LINE = re.compile(
    r"(?im)^\s*[-*]\s*(Specification|Design|Testing|Test Oracles and traceability):\s*(.*?)\s*$"
)
CANONICAL_IMPACT_LINE = re.compile(r"(?im)^\s*Canonical:\s*(.*?)\s*$")
BRACED_DOC_PATH = re.compile(
    r"(docs/(?:specs|design|testing)/[A-Za-z0-9._/-]*?)\{([^{}]+)\}([A-Za-z0-9._/-]*)"
)
DOC_PATH = re.compile(r"(?<![A-Za-z0-9_.-])docs/(?:specs|design|testing)/[A-Za-z0-9._/-]+")
DOCUMENTS_IMPACT_LINE = re.compile(r"(?im)^ *[-*] *Documents: *(.*?) *$")
ALL_DOC_PATH = re.compile(r"docs/[A-Za-z0-9._/-]+")
READY_MATRIX = "docs/testing/traceability.md"


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise PhaseEvidenceError("phase decision JSON contains duplicate fields")
        result[key] = value
    return result


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _validate_payload(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("schema") not in PHASE_DECISION_SENTINELS:
        raise PhaseEvidenceError("phase decision has an unsupported schema")
    expected_fields = (V3_FIELDS if value["schema"] == SENTINEL_V3 else
                       V2_FIELDS if value["schema"] == SENTINEL_V2 else FIELDS)
    if set(value) != expected_fields:
        raise PhaseEvidenceError("phase decision has unknown or missing fields")
    if value["schema"] in {SENTINEL_V2, SENTINEL_V3}:
        generation_id, generation_sha = (value["phase_generation_comment_id"],
                                         value["phase_generation_sha256"])
        if value["schema"] == SENTINEL_V2:
            if (type(generation_id) is not int or generation_id < 1
                    or not isinstance(generation_sha, str) or not SHA256.fullmatch(generation_sha)):
                raise PhaseEvidenceError("Phase Decision V2 generation identity is invalid")
        elif ((generation_id is None) != (generation_sha is None)
              or (generation_id is not None and (
                  type(generation_id) is not int or generation_id < 1
                  or not isinstance(generation_sha, str) or not SHA256.fullmatch(generation_sha)))):
            raise PhaseEvidenceError("Phase Decision V3 generation identity is invalid")
    if value["schema"] == SENTINEL_V3:
        if any(not isinstance(value[key], str) or not SHA256.fullmatch(value[key])
               for key in ("binding_sha256", "scope_record_sha256")):
            raise PhaseEvidenceError("Phase Decision V3 Binding or scope-record digest is invalid")
    if not isinstance(value["repository"], str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value["repository"]):
        raise PhaseEvidenceError("phase decision repository is invalid")
    if type(value["issue_number"]) is not int or value["issue_number"] < 1:
        raise PhaseEvidenceError("phase decision Issue number is invalid")
    if not isinstance(value["issue_kind"], str) or value["issue_kind"] not in {
            IssueKind.SINGLE.value, IssueKind.CHILD.value}:
        raise PhaseEvidenceError("phase evidence is only for single and child Issues")
    try:
        source, target = Phase(value["from_phase"]), Phase(value["to_phase"])
    except (ValueError, TypeError) as exc:
        raise PhaseEvidenceError("phase decision phase pair is invalid") from exc
    allowed = {
        (Phase.REQUIREMENTS, Phase.SPECIFICATION),
        (Phase.REQUIREMENTS, Phase.DESIGN),
        (Phase.REQUIREMENTS, Phase.READY),
        (Phase.SPECIFICATION, Phase.DESIGN),
        (Phase.SPECIFICATION, Phase.READY),
        (Phase.DESIGN, Phase.READY),
    }
    if (source, target) not in allowed:
        raise PhaseEvidenceError("phase decision does not describe a specification, design, or ready boundary")
    if type(value["adc_comment_id"]) is not int or value["adc_comment_id"] < 1:
        raise PhaseEvidenceError("phase decision ADC Comment ID is invalid")
    if not isinstance(value["adc_sha256"], str) or not SHA256.fullmatch(value["adc_sha256"]):
        raise PhaseEvidenceError("phase decision ADC digest is invalid")
    if not isinstance(value["branch_ref"], str) or not value["branch_ref"].strip() or any(
            char in value["branch_ref"] for char in "\x00\r\n"):
        raise PhaseEvidenceError("phase decision branch ref is invalid")
    if not isinstance(value["commit_sha40"], str) or not SHA40.fullmatch(value["commit_sha40"]):
        raise PhaseEvidenceError("phase decision commit SHA is invalid")
    rows = value["documents"]
    if not isinstance(rows, list):
        raise PhaseEvidenceError("phase decision documents must be an array")
    paths: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"role", "path", "sha256"}:
            raise PhaseEvidenceError("phase decision document entry has unknown or missing fields")
        role, path, digest = row["role"], row["path"], row["sha256"]
        if (not isinstance(role, str) or role not in DOCUMENT_ROLES
                or not isinstance(path, str) or not path.startswith(DOCUMENT_ROOTS[role])):
            raise PhaseEvidenceError("phase decision document role and path do not match")
        if (path.startswith("/") or "\\" in path or any(part in {"", ".", ".."} for part in path.split("/"))
                or any(char in path for char in "\x00\r\n?#:")):
            raise PhaseEvidenceError("phase decision document path is unsafe")
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise PhaseEvidenceError("phase decision document SHA-256 is invalid")
        paths.append(path)
    if paths != sorted(paths) or len(paths) != len(set(paths)):
        raise PhaseEvidenceError("phase decision documents must be path-sorted and unique")
    skips = value["skip_reasons"]
    if not isinstance(skips, dict) or set(skips) - {"specification", "design"}:
        raise PhaseEvidenceError("phase decision skip reasons are invalid")
    if any(not isinstance(reason, str) or not reason.strip() or "\x00" in reason for reason in skips.values()):
        raise PhaseEvidenceError("phase decision skip reasons must be non-empty text")
    expected_skips = ({"specification"} if source is Phase.REQUIREMENTS and target is Phase.DESIGN else
                      {"specification", "design"} if source is Phase.REQUIREMENTS and target is Phase.READY else
                      {"design"} if source is Phase.SPECIFICATION and target is Phase.READY else set())
    if set(skips) != expected_skips:
        raise PhaseEvidenceError("phase decision skip reasons do not match its transition")
    if target is Phase.SPECIFICATION and not any(row["role"] == "specification" for row in rows):
        raise PhaseEvidenceError("specification decision has no committed specification artifact")
    if target is Phase.DESIGN and not any(row["role"] == "design" for row in rows):
        raise PhaseEvidenceError("design decision has no committed design artifact")
    if target is Phase.READY and not any(row["role"] == "test-oracle" for row in rows):
        raise PhaseEvidenceError("ready decision has no committed test/Oracle artifact")
    return value


@dataclass(frozen=True)
class PhaseDecision:
    payload: dict[str, Any]

    def body(self) -> str:
        payload = _validate_payload(self.payload)
        return payload["schema"] + "\n" + _canonical(payload) + "\n"

    @classmethod
    def from_body(cls, body: Any) -> "PhaseDecision":
        if not isinstance(body, str) or not body.endswith("\n"):
            raise PhaseEvidenceError("phase decision comment must end with LF")
        lines = body.splitlines()
        if len(lines) != 2 or lines[0] not in PHASE_DECISION_SENTINELS:
            raise PhaseEvidenceError("phase decision comment format is invalid")
        try:
            payload = json.loads(lines[1], object_pairs_hook=_unique_pairs)
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise PhaseEvidenceError("phase decision JSON is malformed") from exc
        checked = _validate_payload(payload)
        if _canonical(checked) != lines[1]:
            raise PhaseEvidenceError("phase decision JSON is not canonical")
        return cls(checked)


READY_REFRESH_FIELDS = {
    "schema", "repository", "issue_number", "issue_kind", "phase", "adc_comment_id", "adc_sha256",
    "ready_decision_comment_id", "ready_decision_sha256", "branch_ref", "commit_sha40", "documents",
    "issue_body_sha256", "labels", "predecessor_comment_id", "predecessor_body_sha256",
}


def _validate_ready_refresh_payload(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != READY_REFRESH_FIELDS:
        raise PhaseEvidenceError("ready refresh record has unknown or missing fields")
    if value["schema"] != READY_REFRESH_SCHEMA or value["phase"] != Phase.READY.value:
        raise PhaseEvidenceError("ready refresh record schema or phase is unsupported")
    if not isinstance(value["repository"], str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value["repository"]):
        raise PhaseEvidenceError("ready refresh repository is invalid")
    if type(value["issue_number"]) is not int or value["issue_number"] < 1:
        raise PhaseEvidenceError("ready refresh Issue number is invalid")
    if (not isinstance(value["issue_kind"], str)
            or value["issue_kind"] not in {IssueKind.SINGLE.value, IssueKind.CHILD.value}):
        raise PhaseEvidenceError("ready refresh Issue kind is invalid")
    for key in ("adc_comment_id", "ready_decision_comment_id", "predecessor_comment_id"):
        if type(value[key]) is not int or value[key] < 1:
            raise PhaseEvidenceError(f"ready refresh {key} is invalid")
    for key in ("adc_sha256", "ready_decision_sha256", "issue_body_sha256", "predecessor_body_sha256"):
        if not isinstance(value[key], str) or not SHA256.fullmatch(value[key]):
            raise PhaseEvidenceError(f"ready refresh {key} is invalid")
    if not isinstance(value["branch_ref"], str) or not value["branch_ref"].strip() or any(
            char in value["branch_ref"] for char in "\x00\r\n"):
        raise PhaseEvidenceError("ready refresh branch ref is invalid")
    if not isinstance(value["commit_sha40"], str) or not SHA40.fullmatch(value["commit_sha40"]):
        raise PhaseEvidenceError("ready refresh commit SHA is invalid")
    rows = value["documents"]
    if not isinstance(rows, list):
        raise PhaseEvidenceError("ready refresh documents must be an array")
    paths: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"role", "path", "sha256"}:
            raise PhaseEvidenceError("ready refresh document entry has unknown or missing fields")
        role, path, digest = row["role"], row["path"], row["sha256"]
        if (not isinstance(role, str) or role not in DOCUMENT_ROLES
                or not isinstance(path, str) or not path.startswith(DOCUMENT_ROOTS[role])
                or not isinstance(digest, str) or not SHA256.fullmatch(digest)):
            raise PhaseEvidenceError("ready refresh document identity is invalid")
        if (path.startswith("/") or "\\" in path
                or any(part in {"", ".", ".."} for part in path.split("/"))
                or any(char in path for char in "\x00\r\n?#:")):
            raise PhaseEvidenceError("ready refresh document path is unsafe")
        paths.append(path)
    if paths != sorted(paths) or len(paths) != len(set(paths)):
        raise PhaseEvidenceError("ready refresh documents must be path-sorted and unique")
    labels = value["labels"]
    if (not isinstance(labels, list) or any(not isinstance(label, str) or not label for label in labels)
            or labels != sorted(set(labels)) or f"phase:{Phase.READY.value}" not in labels
            or any(label.startswith("kind:") and label != f"kind:{value['issue_kind']}" for label in labels)):
        raise PhaseEvidenceError("ready refresh labels must be a complete sorted ready-phase label set")
    if not any(row["role"] == "test-oracle" for row in rows):
        raise PhaseEvidenceError("ready refresh has no committed test/Oracle artifact")
    return value


@dataclass(frozen=True)
class ReadyPhaseRefresh:
    payload: dict[str, Any]

    def body(self) -> str:
        checked = _validate_ready_refresh_payload(self.payload)
        return READY_REFRESH_START + _canonical(checked) + "\n-->"

    @property
    def body_sha256(self) -> str:
        return hashlib.sha256(self.body().encode("utf-8")).hexdigest()

    @classmethod
    def from_body(cls, body: Any) -> "ReadyPhaseRefresh":
        if (not isinstance(body, str) or not body.startswith(READY_REFRESH_START)
                or not body.endswith("\n-->")):
            raise PhaseEvidenceError("ready refresh comment format is invalid")
        raw = body[len(READY_REFRESH_START):-len("\n-->")]
        try:
            payload = json.loads(raw, object_pairs_hook=_unique_pairs)
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise PhaseEvidenceError("ready refresh JSON is malformed") from exc
        checked = _validate_ready_refresh_payload(payload)
        if _canonical(checked) != raw:
            raise PhaseEvidenceError("ready refresh JSON is not canonical")
        return cls(checked)


def _artifact_impacts(verified: VerifiedADC) -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    text = verified.contract.section("artifact_impact")
    lines: dict[str, str] = {}
    for match in IMPACT_LINE.finditer(text):
        role = {
            "Specification": "specification",
            "Design": "design",
            "Testing": "test-oracle",
            "Test Oracles and traceability": "test-oracle",
        }[match.group(1)]
        if role in lines:
            raise PhaseEvidenceError(f"approved ADC duplicates its {match.group(1)} artifact impact")
        lines[role] = match.group(2).strip()
    if not lines:
        documents_matches = list(DOCUMENTS_IMPACT_LINE.finditer(text))
        if documents_matches:
            if len(documents_matches) != 1:
                raise PhaseEvidenceError("approved ADC duplicates its Documents artifact impact")
            declarations = {role: [] for role in DOCUMENT_ROLES}
            for path in ALL_DOC_PATH.findall(documents_matches[0].group(1)):
                if path.startswith(DOCUMENT_ROOTS["specification"]):
                    declarations["specification"].append(path)
                elif path.startswith(DOCUMENT_ROOTS["design"]):
                    declarations["design"].append(path)
                elif path.startswith(DOCUMENT_ROOTS["test-oracle"]):
                    declarations["test-oracle"].append(path)
                elif not path.startswith("docs/status/"):
                    raise PhaseEvidenceError(f"approved ADC Documents path is outside supported artifact roots: {path}")
            lines = {role: ", ".join(paths) for role, paths in declarations.items()}
    if set(lines) != DOCUMENT_ROLES:
        canonical_matches = list(CANONICAL_IMPACT_LINE.finditer(text))
        if len(canonical_matches) != 1:
            raise PhaseEvidenceError(
                "approved ADC must declare Specification, Design, and Testing impacts or one Canonical path list"
            )
        canonical = canonical_matches[0].group(1)
        while True:
            expanded, count = BRACED_DOC_PATH.subn(
                lambda match: ", ".join(
                    match.group(1) + item.strip() + match.group(3)
                    for item in match.group(2).split(",") if item.strip()
                ), canonical,
            )
            canonical = expanded
            if count == 0:
                break
        declarations = {role: [] for role in DOCUMENT_ROLES}
        for path in DOC_PATH.findall(canonical):
            if path.startswith(DOCUMENT_ROOTS["specification"]):
                declarations["specification"].append(path)
            elif path.startswith(DOCUMENT_ROOTS["design"]):
                declarations["design"].append(path)
            elif path.startswith(DOCUMENT_ROOTS["test-oracle"]):
                declarations["test-oracle"].append(path)
        if lines:
            for role, declaration in lines.items():
                declarations[role].extend(DOC_PATH.findall(declaration))
        lines = {role: ", ".join(paths) for role, paths in declarations.items()}
    if set(lines) != DOCUMENT_ROLES:
        raise PhaseEvidenceError("approved ADC must declare Specification, Design, and Testing artifact impact")
    paths: dict[str, tuple[str, ...]] = {}
    reasons: dict[str, str] = {}
    for role, declaration in lines.items():
        # Sentence punctuation can immediately follow a Markdown path.
        matched = tuple(sorted({path.rstrip(".") for path in DOC_PATH.findall(declaration)}))
        normalized = declaration.casefold()
        if "not applicable" in normalized or "unchanged" in normalized:
            if matched:
                raise PhaseEvidenceError(f"ADC {role} impact cannot be both unchanged and linked to artifacts")
            reason_match = re.search(r"(?:unchanged|not applicable)", declaration, re.IGNORECASE)
            reason = declaration[reason_match.end():] if reason_match else ""
            reason = re.sub(r"^\s*(?:with\s+(?:the\s+)?reason|reason)\s*[:=]?\s*", "", reason,
                            flags=re.IGNORECASE)
            reason = re.sub(r"^\s*(?:because|since|as)\s+", "", reason, flags=re.IGNORECASE)
            reason = reason.strip(" .;()—:-")
            if not reason or reason.startswith("<"):
                raise PhaseEvidenceError(f"approved ADC {role} impact needs an explicit skip reason")
            reasons[role] = reason
        elif not matched:
            raise PhaseEvidenceError(f"approved ADC {role} impact must name its committed document paths")
        for path in matched:
            if not path.startswith(DOCUMENT_ROOTS[role]):
                raise PhaseEvidenceError(f"approved ADC {role} path is outside {DOCUMENT_ROOTS[role]}")
        paths[role] = matched
    return paths, reasons


def has_ready_matrix(test_documents: Any) -> bool:
    """Decide the rule of the ready gate for the test documents of a contract."""
    return READY_MATRIX in test_documents


def contract_ready_findings(contract: Any) -> tuple[list[str], list[str]]:
    """Return the blockers and notices that the ready gate would raise for a contract candidate."""
    try:
        paths, reasons = _artifact_impacts(SimpleNamespace(contract=contract))
    except PhaseEvidenceError as exc:
        return [f"Artifact impact cannot be used by the phase gates: {exc}; correct the Specification, Design, or "
                "Testing (test-oracle) entry: name its documents, or write 'not applicable' with a reason and no path"], []
    if "test-oracle" in reasons:
        return [], [f"Testing is declared as skipped, so a single or child Issue cannot enter ready with this "
                    f"contract; such an Issue needs its test documents and {READY_MATRIX} in the Testing entry"]
    if not has_ready_matrix(paths["test-oracle"]):
        return [f"the Testing entry of Artifact impact does not name {READY_MATRIX}, so ready would stop after "
                "the approval; add this path, also when the work does not edit the file"], []
    return [], []


def _effective_artifact_impacts(root: Path, github: GitHub, verified: VerifiedADC,
                                scope_history: Any, commit_sha40: str,
                                before_comment_id: int | None = None
                                ) -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    """Resolve phase artifacts from the ADC plus scope records effective at a receipt subject."""
    declared, reasons = _artifact_impacts(verified)
    if not _has_implementation_boundaries(verified):
        return declared, reasons
    if scope_history is None:
        raise PhaseEvidenceError("bounded ADC artifact collection requires verified scope-record history")
    from .adc_preflight import ADCPreflightError, _validate_traceability, effective_requirement_scope
    from .implementation_scope import ScopeRecordError, scope_entries_for_commit

    try:
        entries = scope_entries_for_commit(root, scope_history, commit_sha40, before_comment_id)
        cache: dict[str, bytes] = {}

        def read_at_commit(path: str) -> bytes:
            if path not in cache:
                cache[path] = github.regular_content_at_ref(path, commit_sha40)
            return cache[path]

        maps, classifications = effective_requirement_scope(
            root, verified.contract, entries, content_reader=read_at_commit,
        )
        for requirement in verified.contract.requirement_ids:
            _planned, blockers = _validate_traceability(
                root, requirement, maps[requirement], classifications,
                content_reader=read_at_commit,
            )
            if blockers:
                raise PhaseEvidenceError(
                    f"effective traceability for {requirement} is invalid: {'; '.join(blockers)}"
                )
        for entry in entries:
            path = entry["path"]
            existing = classifications.get(path)
            if (existing is not None
                    and existing["classification"] != entry["classification"]):
                raise PhaseEvidenceError(
                    f"scope-record path conflicts with an immutable ADC classification: {path}"
                )
            classifications[path] = {
                "classification": entry["classification"],
                "reason": entry["reason"],
                "qualifier": "",
            }
            role = entry["artifact_role"]
            mapped_role = {
                "specification": "specification",
                "design": "design",
                "test-oracle": "test-oracle",
            }.get(role)
            if mapped_role is not None:
                if not path.startswith(DOCUMENT_ROOTS[mapped_role]):
                    raise PhaseEvidenceError(f"scope-record {role} artifact is outside its document root: {path}")
                declared[mapped_role] = tuple(sorted(set(declared[mapped_role]) | {path}))
                reasons.pop(mapped_role, None)
        return declared, reasons
    except (ADCPreflightError, ScopeRecordError, GitHubError, OSError, UnicodeError) as exc:
        raise PhaseEvidenceError(f"effective ADC/scope artifact map is invalid: {exc}") from exc


def _expected_skip_reasons(source: Phase, target: Phase, supplied: Mapping[str, str], adc_reasons: Mapping[str, str]) -> dict[str, str]:
    expected = ({"specification"} if source is Phase.REQUIREMENTS and target is Phase.DESIGN else
                {"specification", "design"} if source is Phase.REQUIREMENTS and target is Phase.READY else
                {"design"} if source is Phase.SPECIFICATION and target is Phase.READY else set())
    if set(supplied) != expected:
        raise PhaseEvidenceError("--skip-phase reasons must exactly match the skipped phases")
    for phase, reason in supplied.items():
        adc_key = "specification" if phase == "specification" else "design"
        expected_reason = adc_reasons.get(adc_key)
        if expected_reason is None or reason.strip().casefold() != expected_reason.casefold():
            raise PhaseEvidenceError(f"{phase} skip reason does not match the approved ADC artifact impact")
    return dict(sorted(supplied.items()))


def _kind_from_issue(issue: dict[str, Any]) -> tuple[IssueKind, list[str]]:
    try:
        kind, labels = resolve_issue_kind(issue), issue_label_names(issue)
    except PhaseError as exc:
        raise PhaseEvidenceError(str(exc)) from exc
    if kind not in {IssueKind.SINGLE, IssueKind.CHILD}:
        raise PhaseEvidenceError("phase evidence is only for single and child Issues")
    return kind, labels


# Records that exist before an Issue leaves requirements. Any other record shows progress.
_UNSTARTED_RECORDS = re.compile(
    r"PASES_(?:ADC_(?:PUBLISH|POINTER|POINTER_REPAIR|POINTER_REPAIR_INTENT)|GATE_SELECTION)_V[0-9]+")
_UNSTARTED_OPERATIONS = frozenset({"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"})
_RECORD_MARKER = re.compile(r"(?:<!-- )?(PASES_[A-Z0-9_]+)")


def _precedes_first_transition(marker: str, body: str, current_sha40: str | None) -> bool:
    from .owner_consent import SCHEMAS, OwnerDecisionError, parse_owner_decision
    try:
        if marker in SCHEMAS:
            return parse_owner_decision(body).operation in _UNSTARTED_OPERATIONS
        if marker in PHASE_DECISION_SENTINELS:
            receipt = PhaseDecision.from_body(body).payload
            # No receipt follows a transition to ready. Work after it is visible only as a new commit.
            return (receipt["from_phase"] == Phase.REQUIREMENTS.value
                    and (receipt["to_phase"] != Phase.READY.value or receipt["commit_sha40"] == current_sha40))
    except (OwnerDecisionError, PhaseEvidenceError):
        return False
    return _UNSTARTED_RECORDS.fullmatch(marker) is not None


def require_unstarted_issue(github: GitHub, issue_number: int, current_sha40: str | None) -> None:
    """Stop when an Issue without a phase:* label has already left requirements."""
    count, reader = github.issue(issue_number).get("comments"), getattr(github, "issue_comment_pages_newest", None)
    # The ADC verification reads the same pages, so one check sends no additional request for them. Only when the
    # count fills its last page exactly, these pages cannot show a later comment. The complete list shows it.
    full = type(count) is int and count > 0 and count % 100 == 0
    comments = ([row for page in reader(issue_number, count) for row in page]
                if callable(reader) and not full else github.issue_comments(issue_number))
    for comment in comments:
        body = comment.get("body") if isinstance(comment, dict) else None
        marker = _RECORD_MARKER.match(body) if isinstance(body, str) else None
        if marker is None or _precedes_first_transition(marker[1], body, current_sha40):
            continue
        raise PhaseEvidenceError(
            f"Issue #{issue_number} has no phase:* label, but its record {marker[1]} (comment {comment.get('id')}) "
            "shows that it already left requirements; add the phase:* label of its current phase")


def _verify_frozen_binding(github: GitHub, root: Path, issue_number: int, verified: VerifiedADC,
                           branch_ref: str, commit_sha: str) -> None:
    from .current_epoch import CurrentEpochError, epoch_paths, read_current_epoch
    epoch_file, attachment_file = epoch_paths(root, issue_number)
    if (epoch_file.exists() or epoch_file.is_symlink()
            or attachment_file.exists() or attachment_file.is_symlink()):
        try:
            epoch = read_current_epoch(github, root, issue_number, verified)
            if (epoch.repository.casefold() != github.repo.casefold()
                    or epoch.issue_number != issue_number or epoch.branch_ref != branch_ref
                    or not is_ancestor(root, epoch.base_sha40, commit_sha)):
                raise PhaseEvidenceError("execution epoch differs from the current Issue, branch, or HEAD")
            return
        except (CurrentEpochError, GitError, GitHubError, OSError) as exc:
            raise PhaseEvidenceError(f"a valid current execution epoch is required: {exc}") from exc
    path = execution_binding_path(root.resolve(), issue_number)
    if not path.exists():
        if not (
                (root / ".p_ases" / "state" / str(issue_number) / "execution-adoption.json").exists()
                or (root / ".p_ases" / "state" / str(issue_number) / "workspace-attachment.json").exists()):
            raise PhaseEvidenceError("a valid frozen Issue ExecutionBinding is required when no adopted epoch exists")
        try:
            from .execution_adoption import ExecutionAdoptionError, verify_adopted_execution
            adopted_readback = verify_adopted_execution(
                github, root, expected_adc_comment_id=verified.pointer.comment_id,
                expected_adc_sha256=verified.contract.sha256,
            )
            adopted = adopted_readback["epoch"]
            current_binding = adopted_readback["pr_binding"]
            if (adopted.repository.casefold() != github.repo.casefold()
                    or adopted.issue_number != issue_number
                    or current_binding.adoption_id != adopted.adoption_id
                    or current_binding.adc_comment_id != verified.pointer.comment_id
                    or current_binding.adc_sha256 != verified.contract.sha256
                    or adopted.branch_ref != branch_ref
                    or current_binding.branch_ref != branch_ref
                    or current_binding.pr_head_sha40 != commit_sha
                    or not is_ancestor(root, adopted.selected_base_sha40, commit_sha)
                    or not is_ancestor(root, adopted.observed_start_head_sha40, commit_sha)):
                raise PhaseEvidenceError("verified adopted epoch/PRBinding does not match this Issue/ADC/branch/HEAD")
            return
        except (ExecutionAdoptionError, GitError) as exc:
            raise PhaseEvidenceError(f"a valid authenticated adopted execution epoch is required: {exc}") from exc
    try:
        binding = read_binding(path)
        if (binding.repository.casefold() != github.repo.casefold()
                or binding.issue_number != issue_number
                or binding.adc_comment_id != verified.pointer.comment_id
                or binding.adc_sha256 != verified.contract.sha256
                or binding.branch_ref != branch_ref
                or binding.base_ref == branch_ref
                or Path(binding.work_directory).resolve() != root.resolve()):
            raise PhaseEvidenceError("frozen ExecutionBinding does not match this Issue, approved ADC, branch, and worktree")
        if not is_ancestor(root, binding.base_sha, commit_sha):
            raise PhaseEvidenceError("current Issue branch does not descend from its frozen ExecutionBinding base")
    except (ExecutionError, GitError) as exc:
        raise PhaseEvidenceError(f"a valid frozen Issue ExecutionBinding is required: {exc}") from exc


@scoped_reads
@verified_reads
def verify_ordinary_issue_context(github: GitHub, root: Path, issue_number: int,
                                 expected_kind: IssueKind | None = None, *, require_binding: bool = False
                                 ) -> VerifiedOrdinaryIssueContext:
    _check_activation(github, issue_number)
    try:
        issue = github.issue(issue_number)
        if issue.get("number") != issue_number or issue.get("state") != "open" or issue.get("pull_request") is not None:
            raise PhaseEvidenceError("ordinary phase transition requires the exact open GitHub Issue")
        repository_url = issue.get("repository_url")
        if (not isinstance(repository_url, str)
                or repository_url.casefold() != f"https://api.github.com/repos/{github.repo}".casefold()):
            raise PhaseEvidenceError("ordinary phase transition Issue belongs to a different repository")
        kind, _labels = _kind_from_issue(issue)
        if expected_kind is not None and kind is not expected_kind:
            raise PhaseEvidenceError("caller Issue kind differs from the actual Issue kind")
        verified = verify_adc(github, issue_number)
        if verified.pointer.state != "approved":
            raise PhaseEvidenceError("ordinary phase transitions require the current approved ADC")
        branch_ref = current_branch(root)
        local_sha = head_sha40(root)
        branch = github.branch(branch_ref)
        remote_sha = branch.get("commit", {}).get("sha") if isinstance(branch.get("commit"), dict) else None
        if branch.get("name") != branch_ref or remote_sha != local_sha:
            raise PhaseEvidenceError("local Git HEAD does not match the Issue branch commit on GitHub")
        if require_binding:
            _verify_frozen_binding(github, root, issue_number, verified, branch_ref, local_sha)
        return VerifiedOrdinaryIssueContext(
            issue, verified, kind, branch_ref, local_sha, require_binding,
        )
    except (ADCError, GitHubError, GitError) as exc:
        raise PhaseEvidenceError(str(exc)) from exc


def _reuse_verified_context(github: GitHub, root: Path, issue_number: int,
                            expected_kind: IssueKind | None,
                            context: VerifiedOrdinaryIssueContext) -> VerifiedOrdinaryIssueContext:
    """Validate an invocation-local proof before using it to avoid a duplicate full history read."""
    if (not isinstance(context, VerifiedOrdinaryIssueContext)
            or type(context.binding_verified) is not bool or not context.binding_verified):
        raise PhaseEvidenceError("phase receipt reuse requires a current binding-verified Issue context")
    issue = context.issue
    if not isinstance(issue, dict):
        raise PhaseEvidenceError("reused phase receipt context has a malformed Issue snapshot")
    repository_url = issue.get("repository_url")
    try:
        actual_kind, _labels = _kind_from_issue(issue)
    except PhaseEvidenceError:
        raise
    if (not isinstance(issue, dict) or issue.get("number") != issue_number
            or issue.get("state") != "open" or issue.get("pull_request") is not None
            or not isinstance(repository_url, str) or repository_url.casefold()
            != f"https://api.github.com/repos/{github.repo}".casefold()
            or not isinstance(context.verified_adc, VerifiedADC)
            or context.verified_adc.pointer.state != "approved"
            or context.kind not in {IssueKind.SINGLE, IssueKind.CHILD} or actual_kind is not context.kind
            or (expected_kind is not None and context.kind is not expected_kind)):
        raise PhaseEvidenceError("reused phase receipt context does not match the exact open Issue and approved ADC")
    try:
        if (current_branch(root) != context.branch_ref
                or head_sha40(root) != context.commit_sha40):
            raise PhaseEvidenceError("Issue worktree changed since its binding-verified context was read")
    except GitError as exc:
        raise PhaseEvidenceError(str(exc)) from exc
    return context


def _markdown_anchors(content: bytes) -> set[str]:
    try:
        text = content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise PhaseEvidenceError("traceability target must be valid UTF-8 Markdown") from exc
    visible_lines: list[str] = []
    in_fence = False
    fence_marker = ""
    for line in text.splitlines():
        marker = re.match(r"^\s{0,3}(```+|~~~+)", line)
        if marker:
            candidate = marker.group(1)[0]
            if not in_fence:
                in_fence, fence_marker = True, candidate
            elif candidate == fence_marker:
                in_fence, fence_marker = False, ""
            continue
        if not in_fence:
            visible_lines.append(line)
    visible = re.sub(r"<!--.*?-->", "", "\n".join(visible_lines), flags=re.DOTALL)
    anchors = {value.casefold() for value in re.findall(
        r"(?i)<a\b[^>]*\b(?:id|name)\s*=\s*['\"]([^'\"]+)['\"]", visible)}
    counts: dict[str, int] = {}
    for line in visible.splitlines():
        match = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not match:
            continue
        title = re.sub(r"`([^`]*)`", r"\1", match.group(1))
        title = re.sub(r"!?(?:\[([^]]*)\])\([^)]*\)", r"\1", title)
        slug = re.sub(r"[^\w -]", "", title.casefold(), flags=re.UNICODE)
        slug = re.sub(r"\s+", "-", slug.strip())
        if not slug:
            continue
        duplicate = counts.get(slug, 0)
        counts[slug] = duplicate + 1
        anchors.add(slug if duplicate == 0 else f"{slug}-{duplicate}")
    return anchors


def _traceability_target(root: Path, github: GitHub, commit_sha: str, source_path: str,
                         destination: str, expected_root: str, label: str,
                         allowed_paths: tuple[str, ...], skipped: bool,
                         cache: dict[str, bytes]) -> tuple[str, bytes]:
    if (not isinstance(destination, str) or not destination or "\\" in destination
            or any(char in destination for char in "\x00\r\n?:%")):
        raise PhaseEvidenceError(f"traceability link for {label} has an unsafe target")
    parts = urlsplit(destination)
    if parts.scheme or parts.netloc or parts.query or parts.path.startswith("/"):
        raise PhaseEvidenceError(f"traceability link for {label} must be a repository-relative Markdown link")
    linked_path, marker, fragment = destination.partition("#")
    if not marker or not fragment or parts.fragment != fragment:
        raise PhaseEvidenceError(f"traceability link for {label} must name an existing anchor")
    target = posixpath.normpath(posixpath.join(posixpath.dirname(source_path), linked_path))
    if (target.startswith("../") or target == ".." or not target.startswith(expected_root)
            or target not in allowed_paths and not skipped):
        raise PhaseEvidenceError(f"traceability link for {label} is outside its approved {expected_root} artifacts")
    if target not in cache:
        local = root / target
        if path_has_symlink(local, root=root) or not local.is_file():
            raise PhaseEvidenceError(f"traceability target is missing or unsafe: {target}")
        try:
            committed = github.regular_content_at_ref(target, commit_sha)
        except GitHubError as exc:
            raise PhaseEvidenceError(f"traceability target is absent from the branch commit: {target}: {exc}") from exc
        if local.read_bytes() != committed:
            raise PhaseEvidenceError(f"traceability target differs from the branch commit: {target}")
        cache[target] = committed
    if fragment.casefold() not in _markdown_anchors(cache[target]):
        raise PhaseEvidenceError(f"traceability anchor #{fragment} does not exist in {target}")
    if not (fragment.casefold() == label.casefold()
            or fragment.casefold().startswith(label.casefold() + "-")):
        raise PhaseEvidenceError(f"traceability anchor #{fragment} does not identify {label}")
    return target, cache[target]


def _historical_ready_inputs(matrix_text: str, requirements: tuple[str, ...]
                             ) -> tuple[tuple[str, str, str, str], tuple[str, ...]]:
    """Select the exact document/test links the ordinary READY validator will inspect."""
    rows = [line.strip() for line in matrix_text.splitlines() if line.lstrip().startswith("|")]
    identities = (
        ("specification", "docs/specs/", lambda label: label.startswith("REQ-")),
        ("design", "docs/design/", lambda label: re.fullmatch(r"DES-[A-Z0-9-]+", label) is not None),
        ("test-oracle", "docs/testing/",
         lambda label: re.fullmatch(r"(?:ORA|ORACLE|TST|TEST)-[A-Z0-9._-]+", label) is not None),
    )
    targets: list[tuple[str, str, str, str]] = []
    sources: list[str] = []
    for requirement in requirements:
        matches = [row for row in rows if re.search(rf"\[{re.escape(requirement)}\]", row)]
        for row in matches:
            links = re.findall(r"\[([^]]+)\]\(([^)]+)\)", row)
            for role, expected_root, accepts in identities:
                selected = [(label, destination) for label, destination in links if accepts(label)]
                if role == "specification":
                    selected = [(label, destination) for label, destination in selected if label == requirement]
                elif role == "test-oracle":
                    oracles = [(label, destination) for label, destination in selected
                               if label.startswith(("ORA-", "ORACLE-"))]
                    tests = [(label, destination) for label, destination in selected
                             if label.startswith(("TST-", "TEST-"))]
                    selected = [*oracles, *tests]
                targets.extend((role, expected_root, label, destination)
                               for label, destination in selected)
            sources.extend(destination for _label, destination in links
                           if destination.startswith("../../tests/"))
    return tuple(targets), tuple(sources)


def _validate_ready_traceability(root: Path, path: str, content: bytes, github: GitHub,
                                 commit_sha: str, requirements: tuple[str, ...],
                                 declared_paths: Mapping[str, tuple[str, ...]],
                                 skip_reasons: Mapping[str, str]) -> dict[str, tuple[str, bytes]]:
    if path != "docs/testing/traceability.md":
        return {}
    try:
        text = content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise PhaseEvidenceError("test/Oracle traceability matrix must be valid UTF-8") from exc
    rows = [line.strip() for line in text.splitlines() if line.lstrip().startswith("|")]
    cache: dict[str, bytes] = {path: content}
    verified_targets: dict[str, tuple[str, bytes]] = {}
    identities = (
        ("specification", "docs/specs/", lambda label: label.startswith("REQ-")),
        ("design", "docs/design/", lambda label: re.fullmatch(r"DES-[A-Z0-9-]+", label) is not None),
        ("test-oracle", "docs/testing/", lambda label: re.fullmatch(r"(?:ORA|ORACLE|TST|TEST)-[A-Z0-9._-]+", label) is not None),
    )
    for requirement in requirements:
        matches = [row for row in rows if re.search(rf"\[{re.escape(requirement)}\]", row)]
        if not matches:
            raise PhaseEvidenceError(f"ready traceability matrix does not cover {requirement}")
        for row in matches:
            links = re.findall(r"\[([^]]+)\]\(([^)]+)\)", row)
            for role, expected_root, accepts in identities:
                selected = [(label, destination) for label, destination in links if accepts(label)]
                if role == "specification":
                    selected = [(label, destination) for label, destination in selected if label == requirement]
                elif role == "test-oracle":
                    oracles = [(label, destination) for label, destination in selected if label.startswith(("ORA-", "ORACLE-"))]
                    tests = [(label, destination) for label, destination in selected if label.startswith(("TST-", "TEST-"))]
                    if len(oracles) != 1 or len(tests) != 1:
                        raise PhaseEvidenceError(f"ready traceability row for {requirement} needs one linked Oracle and Test")
                    selected = [*oracles, *tests]
                if len(selected) != 1 and role != "test-oracle":
                    raise PhaseEvidenceError(f"ready traceability row for {requirement} needs one linked {role}")
                for label, destination in selected:
                    target, target_content = _traceability_target(
                        root, github, commit_sha, path, destination, expected_root, label,
                        declared_paths.get(role, ()), role in skip_reasons, cache,
                    )
                    verified_targets[target] = (role, target_content)
            source_links = [destination for _label, destination in links
                            if destination.startswith("../../tests/")]
            if not source_links:
                raise PhaseEvidenceError(f"ready traceability row for {requirement} needs an executable test source")
            for source_link in source_links:
                if any(char in source_link for char in "\\\x00\r\n?#:%"):
                    raise PhaseEvidenceError(f"ready traceability test source path for {requirement} is unsafe")
                normalized = posixpath.normpath(posixpath.join("docs/testing", source_link))
                if not normalized.startswith("tests/") or normalized.startswith("../"):
                    raise PhaseEvidenceError(f"ready traceability test source for {requirement} is outside tests/")
                local = root / normalized
                if path_has_symlink(local, root=root) or not local.is_file():
                    raise PhaseEvidenceError(f"ready traceability source is missing or unsafe: {normalized}")
                try:
                    committed = github.regular_content_at_ref(normalized, commit_sha)
                except GitHubError as exc:
                    raise PhaseEvidenceError(f"ready traceability source is absent from the branch commit: {normalized}") from exc
                if local.read_bytes() != committed:
                    raise PhaseEvidenceError(f"ready traceability source differs from the branch commit: {normalized}")
    return verified_targets


def _check_activation(github: GitHub, issue_number: int) -> None:
    if github.repo.casefold() == BOOTSTRAP_REPOSITORY.casefold() and issue_number in BOOTSTRAP_ISSUES:
        raise PhaseEvidenceError("fixed Bootstrap and parent Issues do not use ordinary phase evidence")
    try:
        issue = github.issue(issue_number)
        if (issue.get("number") != issue_number or issue.get("pull_request") is not None
                or not isinstance(issue.get("created_at"), str)):
            raise PhaseEvidenceError("P-ASES gate selection requires the exact GitHub Issue resource")
        gate_comment_id, pinned, _body = read_gate_selection(github, issue_number)
        activation_issue_number = pinned.activation_issue_number
        if activation_issue_number is None:
            raise PhaseEvidenceError("Gate Selection does not name its consumer Activation Issue")
        history = read_consumer_activation_history(
            github, github.repo, activation_issue_number,
            through_record_id=pinned.activation_comment_id,
        )
        activation_row = next((row for row in history if row[1] == pinned.activation_comment_id), None)
        if activation_row is None:
            raise PhaseEvidenceError("Gate Selection does not point to a valid historical consumer Activation")
        activation, activation_comment_id = activation_row
        expected = select_gate(
            github.repo, issue_number, selected_at=pinned.selected_at, activation=activation,
            activation_comment_id=activation_comment_id, activation_sha256=activation.sha256,
            issue_created_at=issue["created_at"], activation_issue_number=activation_issue_number,
        )
        if (expected is None or expected.payload() != pinned.payload()
                or gate_comment_id < 1):
            raise PhaseEvidenceError("Issue does not have the exact P-ASES Gate Selection bound to current Activation")
    except (GitHubError, GatePolicyError, ConsumerActivationError) as exc:
        raise PhaseEvidenceError(f"ordinary Issue phase evidence requires verified P-ASES Activation: {exc}") from exc


def _receipt_subject(payload: Mapping[str, Any]) -> tuple[Any, ...]:
    return tuple(payload[key] for key in (
        "repository", "issue_number", "from_phase", "to_phase", "adc_comment_id", "adc_sha256",
    )) + (payload.get("phase_generation_comment_id"), payload.get("phase_generation_sha256"),
          payload.get("binding_sha256"), payload.get("scope_record_sha256"), payload["commit_sha40"])


def _find_receipt(github: GitHub, issue_number: int, *, source: Phase, target: Phase,
                  adc_comment_id: int, adc_sha256: str,
                  phase_generation: tuple[int, str] | None = None,
                  binding_sha256: str | None = None,
                  scope_record_sha256: str | None = None,
                  current_sha40: str | None = None) -> tuple[int, PhaseDecision]:
    try:
        comments = github.issue_comments(issue_number)
    except GitHubError as exc:
        raise PhaseEvidenceError(f"prior phase receipt history is unavailable: {exc}") from exc
    if (metrics := current_metrics()) is not None:
        metrics.add("phase_history_comments", len(comments))
        metrics.stage("phase_receipt_lookup", len(comments))
    matches: list[dict[str, Any]] = []
    for row in comments:
        body = row.get("body") if isinstance(row, dict) else None
        if isinstance(body, str) and body.startswith(tuple(f"{item}\n" for item in PHASE_DECISION_SENTINELS)):
            candidate = PhaseDecision.from_body(body)
            if _receipt_subject(candidate.payload)[:-1] == (
                    github.repo, issue_number, source.value, target.value, adc_comment_id, adc_sha256,
                    *(phase_generation if phase_generation is not None else (None, None)),
                    binding_sha256, scope_record_sha256):
                if current_sha40 is not None and candidate.payload["commit_sha40"] != current_sha40:
                    continue
                matches.append(row)
    if not matches:
        raise PhaseEvidenceError("required predecessor phase receipt is missing for this approved ADC generation")
    commits = [PhaseDecision.from_body(row.get("body")).payload["commit_sha40"] for row in matches]
    if len(commits) != len(set(commits)):
        raise PhaseEvidenceError("required predecessor phase receipt is duplicated for one subject and HEAD")
    # Keep the newest compatible append-only receipt when the same current scope
    # was previously recorded at an older ancestor HEAD.
    if any(type(row.get("id")) is not int or row["id"] < 1 for row in matches):
        raise PhaseEvidenceError("predecessor phase receipt has an invalid Comment ID")
    matches.sort(key=lambda row: row["id"], reverse=True)
    comment_id = matches[0].get("id")
    if type(comment_id) is not int or comment_id < 1:
        raise PhaseEvidenceError("predecessor phase receipt has an invalid comment ID")
    body = matches[0].get("body")
    parsed = _readback(github, issue_number, comment_id, body)
    return comment_id, parsed


def newest_phase_evidence_id(github: GitHub, issue_number: int, source: Phase, target: Phase, pointer: Any) -> int:
    """Return the newest record of one transition for the approved contract. The caller still verifies it."""
    found: list[int] = []
    for row in github.issue_comments(issue_number):
        body = row.get("body") if isinstance(row, dict) else None
        if not isinstance(body, str) or not body.startswith(tuple(f"{item}\n" for item in PHASE_DECISION_SENTINELS)):
            continue
        payload = PhaseDecision.from_body(body).payload
        if (payload["repository"].casefold(), payload["issue_number"], payload["from_phase"], payload["to_phase"],
                payload["adc_comment_id"], payload["adc_sha256"]) == (
                github.repo.casefold(), issue_number, source.value, target.value, pointer.comment_id, pointer.sha256):
            found.append(row["id"])
    if not found:
        raise PhaseEvidenceError(f"no phase evidence exists for {source.value} to {target.value} and the approved "
                                 "contract; run `issue phase-evidence`")
    return max(found)


def _decision_phase_generation(decision: PhaseDecision) -> tuple[int, str] | None:
    if decision.payload["schema"] not in {SENTINEL_V2, SENTINEL_V3}:
        return None
    if decision.payload["phase_generation_comment_id"] is None:
        return None
    return (decision.payload["phase_generation_comment_id"],
            decision.payload["phase_generation_sha256"])


def _predecessor_chain(source: Phase, target: Phase, adc_reasons: Mapping[str, str]
                       ) -> tuple[tuple[Phase, Phase], ...]:
    if source is Phase.SPECIFICATION and target is Phase.DESIGN:
        return ((Phase.REQUIREMENTS, Phase.SPECIFICATION),)
    if target is Phase.READY and source is Phase.SPECIFICATION:
        return ((Phase.REQUIREMENTS, Phase.SPECIFICATION),)
    if target is Phase.READY and source is Phase.DESIGN:
        if "specification" in adc_reasons:
            return ((Phase.REQUIREMENTS, Phase.DESIGN),)
        return (
            (Phase.REQUIREMENTS, Phase.SPECIFICATION),
            (Phase.SPECIFICATION, Phase.DESIGN),
        )
    return ()


def _verify_predecessor_receipt(github: GitHub, root: Path, issue_number: int,
                                edge: tuple[Phase, Phase], verified: VerifiedADC,
                                kind: IssueKind, branch_ref: str, current_sha: str,
                                declared_paths: Mapping[str, tuple[str, ...]],
                                adc_reasons: Mapping[str, str],
                                documents_by_path: Mapping[str, Mapping[str, str]],
                                previous_sha: str | None,
                                phase_generation: tuple[int, str] | None,
                                receipt_override: tuple[int, PhaseDecision] | None = None,
                                binding_sha256: str | None = None,
                                scope_record_sha256: str | None = None,
                                scope_history: Any = None,
                                ) -> tuple[PhaseDecision, str]:
    source, target = edge
    if receipt_override is None:
        _comment_id, prior = _find_receipt(
            github, issue_number, source=source, target=target,
            adc_comment_id=verified.pointer.comment_id, adc_sha256=verified.contract.sha256,
            phase_generation=phase_generation, binding_sha256=binding_sha256,
            scope_record_sha256=scope_record_sha256,
        )
    else:
        _comment_id, prior = receipt_override
        if (_receipt_subject(prior.payload) != (
                github.repo, issue_number, source.value, target.value,
                verified.pointer.comment_id, verified.contract.sha256,
                *(phase_generation if phase_generation is not None else (None, None)),
                binding_sha256, scope_record_sha256, current_sha)
                or prior.payload.get("commit_sha40") != current_sha):
            raise PhaseEvidenceError("precomputed predecessor receipt does not bind the current authorized subject")
    payload = prior.payload
    if (payload["branch_ref"] != branch_ref or payload["issue_kind"] != kind.value
            or payload["repository"].casefold() != github.repo.casefold()
            or payload["adc_comment_id"] != verified.pointer.comment_id
            or payload["adc_sha256"] != verified.contract.sha256
            or not is_ancestor(root, payload["commit_sha40"], current_sha)
            or (previous_sha is not None and not is_ancestor(root, previous_sha, payload["commit_sha40"]))):
        raise PhaseEvidenceError("predecessor receipt chain does not belong to this Issue branch history")
    if (payload.get("binding_sha256") != binding_sha256
            or payload.get("scope_record_sha256") != scope_record_sha256):
        raise PhaseEvidenceError("predecessor receipt does not bind the current work Binding and affected scope records")

    if binding_sha256 is None and scope_history is None:
        receipt_declared_paths, receipt_reasons = declared_paths, adc_reasons
    else:
        receipt_declared_paths, receipt_reasons = _effective_artifact_impacts(
            root, github, verified, scope_history, payload["commit_sha40"], _comment_id,
        )

    if target is Phase.SPECIFICATION:
        expected_roles = {"specification"}
    elif target is Phase.DESIGN and source is Phase.REQUIREMENTS:
        expected_roles = {"design"}
    elif target is Phase.DESIGN:
        expected_roles = {"specification", "design"}
    else:
        expected_roles = set()
    expected_paths = {
        path: role
        for role in expected_roles
        for path in receipt_declared_paths.get(role, ())
    }
    rows = {row["path"]: row for row in payload["documents"]}
    if set(rows) != set(expected_paths) or any(rows[path]["role"] != role for path, role in expected_paths.items()):
        raise PhaseEvidenceError("predecessor receipt artifact set does not match the approved ADC")

    expected_skips = ({"specification": receipt_reasons["specification"]}
                      if source is Phase.REQUIREMENTS and target is Phase.DESIGN
                      and "specification" in receipt_reasons else {})
    if payload["skip_reasons"] != expected_skips:
        raise PhaseEvidenceError("predecessor receipt skip reason does not match the approved ADC")
    for path, role in expected_paths.items():
        current = documents_by_path.get(path)
        if (current is None or current["role"] != role
                or current["sha256"] != rows[path]["sha256"]):
            raise PhaseEvidenceError(
                "a previously completed specification/design artifact changed; "
                "return to requirements and reapprove the ADC",
            )
    return prior, payload["commit_sha40"]


def _active_phase_generation_subject(github: GitHub, root: Path, issue_number: int,
                                    verified: VerifiedADC) -> tuple[int, str] | None:
    try:
        from .phase_restart import PhaseRestartError, current_phase_generation
        active_generation = current_phase_generation(github, root, issue_number, verified)
    except PhaseRestartError as exc:
        raise PhaseEvidenceError(f"active Phase generation is invalid: {exc}") from exc
    return ((active_generation.comment_id, active_generation.sha256) if active_generation else None)


def _has_implementation_boundaries(verified: VerifiedADC) -> bool:
    from .adc_preflight import ADCPreflightError, _parse_implementation_boundaries

    try:
        return bool(_parse_implementation_boundaries(verified.contract, required=False))
    except ADCPreflightError as exc:
        raise PhaseEvidenceError(f"approved ADC implementation boundaries are invalid: {exc}") from exc


def _phase_execution_identity(github: GitHub, root: Path, issue_number: int,
                              verified: VerifiedADC, branch_ref: str,
                              expected_digest: str | None = None) -> ExecutionIdentity:
    from .current_epoch import CurrentEpochError, epoch_paths, read_current_epoch

    epoch_file, attachment = epoch_paths(Path(root).resolve(), issue_number)
    try:
        binding_file = execution_binding_path(Path(root).resolve(), issue_number)
        epoch_present = any(path.exists() or path.is_symlink() for path in (epoch_file, attachment))
        # Historical V3 receipts may predate the epoch. Verify their exact
        # immutable legacy generation without using it as current authority.
        historical_bindings = (read_binding_history(binding_file)
                               if expected_digest is not None and binding_file.exists() else ())
        historical_matches = [row for row in historical_bindings if binding_digest(row) == expected_digest]
        if historical_matches:
            if len(historical_matches) != 1:
                raise PhaseEvidenceError("historical Phase Decision has duplicate ExecutionBindings")
            binding = historical_matches[0]
        elif epoch_present:
            if expected_digest is None:
                binding = read_current_epoch(github, root, issue_number, verified)
            else:
                from .implementation_scope import verified_epoch_for_adc
                binding = verified_epoch_for_adc(github, root, issue_number, verified)
        else:
            bindings = read_binding_history(binding_file)
            if expected_digest is None:
                binding = read_binding(binding_file)
                matches = [row for row in bindings if binding_digest(row) == binding_digest(binding)]
                if not bindings or bindings[-1] != binding or len(matches) != 1:
                    raise PhaseEvidenceError("Phase Decision V3 requires one current ExecutionBinding")
            else:
                matches = [row for row in bindings if binding_digest(row) == expected_digest]
                if len(matches) != 1:
                    raise PhaseEvidenceError("historical Phase Decision does not bind one ExecutionBinding")
                binding = matches[0]
            if not bindings:
                raise PhaseEvidenceError("Phase Decision V3 requires one current ExecutionBinding")
        if (binding.repository.casefold() != github.repo.casefold()
                or binding.issue_number != issue_number
                or binding.adc_comment_id != verified.pointer.comment_id
                or binding.adc_sha256 != verified.contract.sha256
                or binding.branch_ref != branch_ref
                or expected_digest is not None and execution_identity_digest(binding) != expected_digest):
            raise PhaseEvidenceError("Phase Decision V3 requires the exact current execution identity")
        return binding
    except (CurrentEpochError, ExecutionError, GitError, GitHubError, OSError) as exc:
        raise PhaseEvidenceError(f"current execution identity is invalid: {exc}") from exc


def _binding_and_scope_history(github: GitHub, root: Path, issue_number: int,
                               verified: VerifiedADC, branch_ref: str):
    from .implementation_scope import ScopeRecordError, verify_scope_record_history

    try:
        binding = _phase_execution_identity(github, root, issue_number, verified, branch_ref)
        scope_history = verify_scope_record_history(github, root, verified, binding, allow_pending=False)
        return execution_identity_digest(binding), scope_history
    except (ExecutionError, GitError, GitHubError, ScopeRecordError, OSError) as exc:
        raise PhaseEvidenceError(f"current Binding/scope-record history is invalid: {exc}") from exc


def _scope_digest_for_commit(root: Path, verified: VerifiedADC, source: Phase, target: Phase,
                             scope_history: Any, commit_sha40: str,
                             before_comment_id: int | None = None, *, legacy: bool = False) -> str:
    from .implementation_scope import ScopeRecordError, phase_scope_digest_for_edge
    from .implementation_scope import scope_records_for_commit

    try:
        records = scope_records_for_commit(root, scope_history, commit_sha40, before_comment_id)
        return phase_scope_digest_for_edge(
            SimpleNamespace(records=tuple(records)), verified.contract, source.value, target.value,
            legacy=legacy,
        )
    except (GitError, ScopeRecordError) as exc:
        raise PhaseEvidenceError(f"Phase Decision scope-record digest cannot be verified: {exc}") from exc


def _collect_payload(github: GitHub, root: Path, issue_number: int, source: Phase, target: Phase,
                     skips: Mapping[str, str], *, check_source_phase: bool = True,
                     verified_context: VerifiedOrdinaryIssueContext | None = None,
                     predecessor_receipts: Mapping[tuple[Phase, Phase], tuple[int, PhaseDecision]] | None = None,
                     known_reads: set[str] | None = None,
                     ) -> tuple[PhaseDecision, dict[str, Any], VerifiedADC, str, str]:
    with verification_read_pass(github, known_reads, check="phase_evidence.receipt",
                                issue_number=issue_number):
        return _collect_payload_once(
            github, root, issue_number, source, target, skips, check_source_phase=check_source_phase,
            verified_context=verified_context, predecessor_receipts=predecessor_receipts,
        )


def _collect_payload_once(github: GitHub, root: Path, issue_number: int, source: Phase, target: Phase,
                          skips: Mapping[str, str], *, check_source_phase: bool,
                          verified_context: VerifiedOrdinaryIssueContext | None,
                          predecessor_receipts: Mapping[tuple[Phase, Phase], tuple[int, PhaseDecision]] | None,
                          ) -> tuple[PhaseDecision, dict[str, Any], VerifiedADC, str, str]:
    if type(issue_number) is not int or issue_number < 1:
        raise PhaseEvidenceError("Issue number must be a positive integer")
    context = (verify_ordinary_issue_context(github, root, issue_number, require_binding=True)
               if verified_context is None else
               _reuse_verified_context(github, root, issue_number, None, verified_context))
    issue, verified, kind, branch_ref, local_sha, _binding_verified = context
    comment_count = issue.get("comments") if isinstance(issue, dict) else None
    if type(comment_count) is not int or comment_count < 0:
        raise PhaseEvidenceError("current Issue comment count is unavailable")
    labels = [row.get("name") for row in issue.get("labels", []) if isinstance(row, dict)]
    if check_source_phase:
        if current_phase(labels) is not source:
            raise PhaseEvidenceError("Issue phase label differs from the requested evidence source phase")
        if not has_phase_label(labels):
            require_unstarted_issue(github, issue_number, local_sha)
    generation_subject = _active_phase_generation_subject(github, root, issue_number, verified)
    boundary_adc = _has_implementation_boundaries(verified)
    binding_sha256: str | None = None
    scope_history = None
    if boundary_adc:
        binding_sha256, scope_history = _binding_and_scope_history(
            github, root, issue_number, verified, branch_ref,
        )
    declared_paths, adc_reasons = _effective_artifact_impacts(
        root, github, verified, scope_history, local_sha,
    )
    skip_reasons = _expected_skip_reasons(source, target, skips, adc_reasons)
    if source is Phase.REQUIREMENTS and target is Phase.DESIGN and "specification" not in skip_reasons:
        raise PhaseEvidenceError("requirements to design requires an approved specification skip reason")
    if source is Phase.REQUIREMENTS and target is Phase.READY and set(skip_reasons) != {"specification", "design"}:
        raise PhaseEvidenceError("requirements to ready requires independent specification and design skip reasons")

    required_roles: set[str] = set()
    if target is Phase.SPECIFICATION:
        required_roles.add("specification")
    elif target is Phase.DESIGN:
        required_roles.add("design")
        if source is Phase.SPECIFICATION:
            required_roles.add("specification")
    elif target is Phase.READY:
        required_roles.add("test-oracle")
        if source is Phase.SPECIFICATION:
            required_roles.add("specification")
        elif source is Phase.DESIGN:
            required_roles.add("design")
            if declared_paths.get("specification"):
                required_roles.add("specification")
    roles = {role: declared_paths[role] for role in required_roles if declared_paths.get(role)}
    if "specification" in required_roles and not roles.get("specification"):
        raise PhaseEvidenceError("approved ADC has no specification artifact for this phase")
    if "design" in required_roles and not roles.get("design"):
        raise PhaseEvidenceError("approved ADC has no design artifact for this phase")
    if "test-oracle" in required_roles:
        if not roles.get("test-oracle"):
            raise PhaseEvidenceError("approved ADC has no committed test/Oracle artifact for ready")
        if not has_ready_matrix(roles["test-oracle"]):
            raise PhaseEvidenceError("ready requires the committed canonical test/Oracle traceability matrix")

    documents_by_path: dict[str, dict[str, str]] = {}
    contents: dict[str, bytes] = {}
    for role, paths in roles.items():
        for path in paths:
            local_path = Path(root) / path
            if path_has_symlink(local_path, root=Path(root)) or not local_path.is_file():
                raise PhaseEvidenceError(f"phase artifact must be a regular file without symlinks: {path}")
            content = github.regular_content_at_ref(path, local_sha)
            if local_path.read_bytes() != content:
                raise PhaseEvidenceError(f"working-tree bytes differ from the committed phase artifact: {path}")
            contents[path] = content
            documents_by_path[path] = {"role": role, "path": path,
                                       "sha256": hashlib.sha256(content).hexdigest()}

    if target is Phase.READY:
        trace_targets = _validate_ready_traceability(
            Path(root), "docs/testing/traceability.md", contents["docs/testing/traceability.md"],
            github, local_sha, verified.contract.requirement_ids, declared_paths,
            {role: reason for role, reason in adc_reasons.items() if not declared_paths.get(role)},
        )
        for path, (role, content) in trace_targets.items():
            contents[path] = content
            documents_by_path[path] = {"role": role, "path": path,
                                       "sha256": hashlib.sha256(content).hexdigest()}

    previous_sha: str | None = None
    for edge in _predecessor_chain(source, target, adc_reasons):
        edge_scope_digest = (_scope_digest_for_commit(
            root, verified, edge[0], edge[1], scope_history, local_sha,
        ) if boundary_adc else None)
        _prior, previous_sha = _verify_predecessor_receipt(
            github, Path(root), issue_number, edge, verified, kind, branch_ref, local_sha,
            declared_paths, adc_reasons, documents_by_path, previous_sha, generation_subject,
            (predecessor_receipts or {}).get(edge), binding_sha256=binding_sha256,
            scope_record_sha256=edge_scope_digest, scope_history=scope_history,
        )

    documents = sorted(documents_by_path.values(), key=lambda row: row["path"])
    payload = {
        "schema": SENTINEL_V3 if boundary_adc else SENTINEL_V2 if generation_subject is not None else SENTINEL,
        "repository": github.repo,
        "issue_number": issue_number,
        "issue_kind": kind.value,
        "from_phase": source.value,
        "to_phase": target.value,
        "adc_comment_id": verified.pointer.comment_id,
        "adc_sha256": verified.contract.sha256,
        "branch_ref": branch_ref,
        "commit_sha40": local_sha,
        "documents": documents,
        "skip_reasons": skip_reasons,
    }
    if generation_subject is not None:
        payload["phase_generation_comment_id"], payload["phase_generation_sha256"] = generation_subject
    elif boundary_adc:
        payload["phase_generation_comment_id"] = None
        payload["phase_generation_sha256"] = None
    if boundary_adc:
        payload["binding_sha256"] = binding_sha256
        payload["scope_record_sha256"] = _scope_digest_for_commit(
            root, verified, source, target, scope_history, local_sha,
        )
    decision = PhaseDecision(_validate_payload(payload))
    return decision, issue, verified, branch_ref, local_sha


def verify_historical_phase_decision(github: GitHub, root: Path, issue_number: int,
                                     decision: PhaseDecision, *, verified_adc: VerifiedADC,
                                     issue_kind: IssueKind, branch_ref: str, current_sha40: str,
                                     phase_generation: tuple[int, str] | None,
                                     comment_id: int | None = None) -> None:
    """Validate an immutable historical receipt without relying on the Issue's current phase label.

    This deliberately rechecks the same ADC artifact allowlist, skip rules, committed blobs,
    and READY traceability accepted by _collect_payload. The historical commit is used for all
    blob reads so a later working-tree state cannot manufacture or invalidate past evidence.
    """
    payload = decision.payload
    source, target = Phase(payload["from_phase"]), Phase(payload["to_phase"])
    boundary_adc = _has_implementation_boundaries(verified_adc)
    schema = payload.get("schema")
    supported_schema = (schema in {SENTINEL, SENTINEL_V2, SENTINEL_V3} if boundary_adc else
                        schema == (SENTINEL_V2 if phase_generation is not None else SENTINEL))
    if (not supported_schema
            or _decision_phase_generation(decision) != phase_generation
            or payload.get("repository", "").casefold() != github.repo.casefold()
            or payload.get("issue_number") != issue_number
            or payload.get("issue_kind") != issue_kind.value
            or payload.get("adc_comment_id") != verified_adc.pointer.comment_id
            or payload.get("adc_sha256") != verified_adc.contract.sha256
            or payload.get("branch_ref") != branch_ref):
        raise PhaseEvidenceError("historical Phase Decision is outside the current ADC/Binding/Applied generation")
    try:
        if not is_ancestor(root, payload["commit_sha40"], current_sha40):
            raise PhaseEvidenceError("historical Phase Decision commit is not an ancestor of the current branch")
    except GitError as exc:
        raise PhaseEvidenceError(f"historical Phase Decision commit ancestry cannot be verified: {exc}") from exc

    scope_history = None
    if schema == SENTINEL_V3:
        try:
            binding = _phase_execution_identity(github, root, issue_number, verified_adc, branch_ref,
                                                payload["binding_sha256"])
            from .implementation_scope import ScopeRecordError, verify_scope_record_history
            scope_history = verify_scope_record_history(github, root, verified_adc, binding,
                                                        allow_pending=False)
            expected_scope = _scope_digest_for_commit(
                root, verified_adc, source, target, scope_history, payload["commit_sha40"], comment_id,
            )
            if payload["scope_record_sha256"] != expected_scope:
                legacy_scope = _scope_digest_for_commit(
                    root, verified_adc, source, target, scope_history, payload["commit_sha40"], comment_id,
                    legacy=True,
                )
                if payload["scope_record_sha256"] != legacy_scope:
                    raise PhaseEvidenceError("historical Phase Decision scope-record digest is stale or invalid")
        except (ExecutionError, GitHubError, OSError) as exc:
            raise PhaseEvidenceError(f"historical Phase Decision Binding cannot be verified: {exc}") from exc
        except ValueError as exc:
            if isinstance(exc, PhaseEvidenceError):
                raise
            raise PhaseEvidenceError(f"historical Phase Decision scope records are invalid: {exc}") from exc
    elif boundary_adc:
        try:
            binding_file = execution_binding_path(Path(root).resolve(), issue_number)
            binding = read_binding(binding_file)
            if (binding.repository.casefold() != github.repo.casefold()
                    or binding.issue_number != issue_number
                    or binding.adc_comment_id != verified_adc.pointer.comment_id
                    or binding.adc_sha256 != verified_adc.contract.sha256
                    or binding.branch_ref != branch_ref):
                raise PhaseEvidenceError("historical Phase Decision current Binding identity differs from its ADC/branch")
            from .implementation_scope import verify_scope_record_history
            scope_history = verify_scope_record_history(github, root, verified_adc, binding,
                                                        allow_pending=False)
        except (ExecutionError, GitHubError, OSError, ValueError) as exc:
            if isinstance(exc, PhaseEvidenceError):
                raise
            raise PhaseEvidenceError(f"historical Phase Decision Binding cannot be verified: {exc}") from exc
    elif schema == SENTINEL_V3 or (not boundary_adc and schema == SENTINEL_V3):
        raise PhaseEvidenceError("Phase Decision V3 is not supported by this ADC scope")

    declared_paths, adc_reasons = _effective_artifact_impacts(
        root, github, verified_adc, scope_history, payload["commit_sha40"], comment_id,
    )
    expected_skips = _expected_skip_reasons(source, target, payload["skip_reasons"], adc_reasons)
    if payload["skip_reasons"] != expected_skips:
        raise PhaseEvidenceError("historical Phase Decision skip reasons differ from the approved ADC")

    required_roles: set[str] = set()
    if target is Phase.SPECIFICATION:
        required_roles.add("specification")
    elif target is Phase.DESIGN:
        required_roles.add("design")
        if source is Phase.SPECIFICATION:
            required_roles.add("specification")
    elif target is Phase.READY:
        required_roles.add("test-oracle")
        if source is Phase.SPECIFICATION:
            required_roles.add("specification")
        elif source is Phase.DESIGN:
            required_roles.add("design")
            if declared_paths.get("specification"):
                required_roles.add("specification")

    roles = {role: declared_paths[role] for role in required_roles if declared_paths.get(role)}
    for role in required_roles:
        if not roles.get(role):
            raise PhaseEvidenceError(f"approved ADC has no {role} artifacts for historical {target.value} evidence")
    if target is Phase.READY and not has_ready_matrix(roles.get("test-oracle", ())):
        raise PhaseEvidenceError("historical READY evidence lacks the canonical ADC-bound traceability matrix")

    commit_sha = payload["commit_sha40"]
    documents_by_path: dict[str, dict[str, str]] = {}
    contents: dict[str, bytes] = {}
    try:
        for role, paths in roles.items():
            for path in paths:
                content = github.regular_content_at_ref(path, commit_sha)
                contents[path] = content
                documents_by_path[path] = {"role": role, "path": path,
                                           "sha256": hashlib.sha256(content).hexdigest()}
    except GitHubError as exc:
        raise PhaseEvidenceError(f"historical Phase Decision artifact is unavailable: {exc}") from exc

    if target is Phase.READY:
        matrix = contents["docs/testing/traceability.md"]
        with tempfile.TemporaryDirectory(prefix="pases-historical-phase-") as temporary:
            historical_root = Path(temporary)
            for path, content in contents.items():
                destination = historical_root / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(content)
            try:
                matrix_text = matrix.decode("utf-8", errors="strict")
            except UnicodeDecodeError as exc:
                raise PhaseEvidenceError("historical READY traceability matrix is not valid UTF-8") from exc
            target_links, source_links = _historical_ready_inputs(
                matrix_text, verified_adc.contract.requirement_ids,
            )
            for _role, expected_root, _label, destination in target_links:
                if (not isinstance(destination, str) or not destination or "\\" in destination
                        or any(char in destination for char in "\x00\r\n?:%")):
                    continue
                parts = urlsplit(destination)
                linked_path, marker, fragment = destination.partition("#")
                if (parts.scheme or parts.netloc or parts.query or parts.path.startswith("/")
                        or not marker or not fragment or parts.fragment != fragment):
                    continue
                normalized = posixpath.normpath(posixpath.join("docs/testing", linked_path))
                if (normalized.startswith("../") or normalized == ".."
                        or not normalized.startswith(expected_root)):
                    continue
                local_target = historical_root / normalized
                if local_target.exists():
                    continue
                try:
                    target_content = github.regular_content_at_ref(normalized, commit_sha)
                except GitHubError as exc:
                    raise PhaseEvidenceError(
                        f"historical READY traceability target is unavailable: {normalized}: {exc}"
                    ) from exc
                local_target.parent.mkdir(parents=True, exist_ok=True)
                local_target.write_bytes(target_content)
            for source_link in source_links:
                if any(char in source_link for char in "\\\x00\r\n?#:%"):
                    continue
                normalized = posixpath.normpath(posixpath.join("docs/testing", source_link))
                if not normalized.startswith("tests/") or normalized.startswith("../"):
                    continue
                local_test = historical_root / normalized
                if local_test.exists():
                    continue
                try:
                    test_content = github.regular_content_at_ref(normalized, commit_sha)
                except GitHubError as exc:
                    raise PhaseEvidenceError(
                        f"historical READY executable test is unavailable: {normalized}: {exc}"
                    ) from exc
                local_test.parent.mkdir(parents=True, exist_ok=True)
                local_test.write_bytes(test_content)
            try:
                trace_targets = _validate_ready_traceability(
                    historical_root, "docs/testing/traceability.md", matrix, github, commit_sha,
                    verified_adc.contract.requirement_ids, declared_paths,
                    {role: reason for role, reason in adc_reasons.items() if not declared_paths.get(role)},
                )
            except (GitHubError, OSError) as exc:
                raise PhaseEvidenceError(f"historical READY traceability validation failed: {exc}") from exc
            for path, (role, content) in trace_targets.items():
                documents_by_path[path] = {"role": role, "path": path,
                                           "sha256": hashlib.sha256(content).hexdigest()}

    expected_documents = sorted(documents_by_path.values(), key=lambda row: row["path"])
    if payload["documents"] != expected_documents:
        raise PhaseEvidenceError(
            "historical Phase Decision documents do not match the approved paths and committed blob SHA-256 values"
        )


def _ready_source_and_skips(verified: VerifiedADC,
                            declared_paths: Mapping[str, tuple[str, ...]] | None = None,
                            adc_reasons: Mapping[str, str] | None = None) -> tuple[Phase, dict[str, str]]:
    if declared_paths is None or adc_reasons is None:
        declared_paths, adc_reasons = _artifact_impacts(verified)
    if declared_paths.get("design"):
        return Phase.DESIGN, {}
    if declared_paths.get("specification"):
        return Phase.SPECIFICATION, {"design": adc_reasons.get("design", "")}
    return Phase.REQUIREMENTS, {
        key: adc_reasons.get(key, "") for key in ("specification", "design")
    }


def _ready_labels(issue: Mapping[str, Any], issue_kind: IssueKind) -> list[str]:
    rows = issue.get("labels")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise PhaseEvidenceError("ready refresh requires a complete Issue label set")
    labels = [row.get("name") for row in rows]
    if (any(not isinstance(label, str) or not label for label in labels)
            or len(labels) != len(set(labels)) or parse_phase_labels(labels) is not Phase.READY
            or resolve_issue_kind(issue) is not issue_kind):
        raise PhaseEvidenceError("ready refresh requires the exact open ready-phase Issue labels")
    return sorted(labels)


def _validate_ready_decision_continuation(root: Path, ready_decision: PhaseDecision,
                                         current_decision: PhaseDecision) -> None:
    immutable_fields = [
        "repository", "issue_number", "issue_kind", "from_phase", "to_phase",
        "adc_comment_id", "adc_sha256", "branch_ref", "documents", "skip_reasons",
    ]
    decision_schemas = {ready_decision.payload.get("schema"), current_decision.payload.get("schema")}
    if decision_schemas & {SENTINEL_V2, SENTINEL_V3}:
        immutable_fields.extend(("phase_generation_comment_id", "phase_generation_sha256"))
        if not decision_schemas <= {SENTINEL_V2, SENTINEL_V3}:
            raise PhaseEvidenceError("READY generation changed between Phase Decision versions")
    if SENTINEL_V3 in decision_schemas:
        immutable_fields.extend(("binding_sha256", "scope_record_sha256"))
        if decision_schemas != {SENTINEL_V3}:
            raise PhaseEvidenceError("READY Binding/scope subject changed between Phase Decision versions")
    if (any(ready_decision.payload[key] != current_decision.payload[key] for key in immutable_fields)
            or not is_ancestor(root, ready_decision.payload["commit_sha40"],
                               current_decision.payload["commit_sha40"])):
        raise PhaseEvidenceError(
            "ready preparation receipt changed a completed artifact, phase, or branch history"
        )


def _read_ready_refresh_history(github: GitHub, issue_number: int
                                ) -> tuple[tuple[int, ReadyPhaseRefresh, str], ...]:
    """Read complete Issue history and direct/list/direct verify every refresh marker."""
    try:
        first = github.issue_comments(issue_number)
        first_rows: list[dict[str, Any]] = []
        for row in first:
            body = row.get("body") if isinstance(row, dict) else None
            if isinstance(body, str) and body.startswith("<!-- PASES_PHASE_READY_REFRESH"):
                ReadyPhaseRefresh.from_body(body)
                first_rows.append(row)
        first_ids = [row.get("id") for row in first_rows]
        if (any(type(comment_id) is not int or comment_id < 1 for comment_id in first_ids)
                or first_ids != sorted(first_ids) or len(first_ids) != len(set(first_ids))):
            raise PhaseEvidenceError("ready refresh history is duplicated or not append-only")
        if not first_ids:
            return ()
        authenticated = github.authenticated_user()

        def direct_readback() -> dict[int, dict[str, Any]]:
            if not first_ids:
                return {}
            with ThreadPoolExecutor(max_workers=min(4, len(first_ids))) as executor:
                rows = list(executor.map(lambda comment_id: github.issue_comment(issue_number, comment_id), first_ids))
            return dict(zip(first_ids, rows, strict=True))

        direct_before = direct_readback()
        second = github.issue_comments(issue_number)
        second_rows = []
        for row in second:
            body = row.get("body") if isinstance(row, dict) else None
            if isinstance(body, str) and body.startswith("<!-- PASES_PHASE_READY_REFRESH"):
                ReadyPhaseRefresh.from_body(body)
                second_rows.append(row)
        second_ids = [row.get("id") if isinstance(row, dict) else None for row in second_rows]
        if second_ids != first_ids:
            raise PhaseEvidenceError("ready refresh history changed during direct/list/direct readback")
        direct_after = direct_readback()
    except GitHubError as exc:
        raise PhaseEvidenceError(f"ready refresh history readback failed: {exc}") from exc

    records: list[tuple[int, ReadyPhaseRefresh, str]] = []
    for listed, listed_again in zip(first_rows, second_rows, strict=True):
        comment_id = listed["id"]
        body = listed.get("body")
        if not isinstance(body, str):
            raise PhaseEvidenceError("ready refresh comment body is unavailable")
        fingerprints = tuple(
            _identity(row, repository=github.repo, issue_number=issue_number, authenticated=authenticated)
            for row in (direct_before[comment_id], listed_again, direct_after[comment_id])
        )
        if fingerprints[0] != fingerprints[1] or fingerprints[1] != fingerprints[2]:
            raise PhaseEvidenceError("ready refresh comment changed during direct/list/direct readback")
        record = ReadyPhaseRefresh.from_body(body)
        if (record.payload["repository"].casefold() != github.repo.casefold()
                or record.payload["issue_number"] != issue_number
                or record.payload["predecessor_comment_id"] >= comment_id):
            raise PhaseEvidenceError("ready refresh identity or predecessor order is invalid")
        records.append((comment_id, record, body))

    groups: dict[int, list[tuple[int, ReadyPhaseRefresh, str]]] = {}
    for row in records:
        groups.setdefault(row[1].payload["ready_decision_comment_id"], []).append(row)
    for decision_id, group in groups.items():
        first_record = group[0][1]
        prior_id = decision_id
        prior_digest = first_record.payload["ready_decision_sha256"]
        seen_heads: set[str] = set()
        for comment_id, record, _body in group:
            payload = record.payload
            if (payload["predecessor_comment_id"] != prior_id
                    or payload["predecessor_body_sha256"] != prior_digest
                    or payload["ready_decision_sha256"] != first_record.payload["ready_decision_sha256"]
                    or payload["commit_sha40"] in seen_heads
                    or comment_id <= prior_id):
                raise PhaseEvidenceError("ready refresh chain has a gap, duplicate, or wrong predecessor")
            invariant_keys = (
                "repository", "issue_number", "issue_kind", "phase", "adc_comment_id", "adc_sha256",
                "ready_decision_comment_id", "ready_decision_sha256", "branch_ref", "documents",
                "issue_body_sha256", "labels",
            )
            if any(payload[key] != first_record.payload[key] for key in invariant_keys):
                raise PhaseEvidenceError("ready refresh chain changed its ADC, branch, labels, or artifacts")
            seen_heads.add(payload["commit_sha40"])
            prior_id, prior_digest = comment_id, record.body_sha256
    return tuple(records)


def _ready_refresh_chain(root: Path, history: tuple[tuple[int, ReadyPhaseRefresh, str], ...],
                         *, ready_comment_id: int, ready_decision: PhaseDecision,
                         issue: Mapping[str, Any], current_decision: PhaseDecision,
                         current_labels: list[str]) -> tuple[int, ReadyPhaseRefresh, str] | None:
    selected = [row for row in history if row[1].payload["ready_decision_comment_id"] == ready_comment_id]
    if not selected:
        if ready_decision.payload["commit_sha40"] != current_decision.payload["commit_sha40"]:
            return None
        return None
    first = selected[0][1].payload
    issue_body = issue.get("body")
    if not isinstance(issue_body, str):
        raise PhaseEvidenceError("ready refresh requires the exact Issue body")
    expected_body_sha = hashlib.sha256(issue_body.encode("utf-8")).hexdigest()
    ready_body_sha = hashlib.sha256(ready_decision.body().encode("utf-8")).hexdigest()
    if (first["ready_decision_sha256"] != ready_body_sha
            or first["predecessor_comment_id"] != ready_comment_id
            or first["predecessor_body_sha256"] != ready_body_sha):
        raise PhaseEvidenceError("ready refresh chain does not start at the exact READY decision")
    prior_commit = ready_decision.payload["commit_sha40"]
    for comment_id, record, _body in selected:
        payload = record.payload
        if (payload["repository"].casefold() != current_decision.payload["repository"].casefold()
                or payload["issue_number"] != current_decision.payload["issue_number"]
                or payload["issue_kind"] != current_decision.payload["issue_kind"]
                or payload["phase"] != Phase.READY.value
                or payload["ready_decision_comment_id"] != ready_comment_id
                or payload["ready_decision_sha256"] != ready_body_sha
                or payload["issue_body_sha256"] != expected_body_sha or payload["labels"] != current_labels
                or payload["documents"] != current_decision.payload["documents"]
                or payload["adc_comment_id"] != current_decision.payload["adc_comment_id"]
                or payload["adc_sha256"] != current_decision.payload["adc_sha256"]
                or payload["branch_ref"] != current_decision.payload["branch_ref"]
                or not is_ancestor(root, prior_commit, payload["commit_sha40"])):
            raise PhaseEvidenceError("ready refresh is stale or changed a completed artifact, label, or Issue body")
        prior_commit = payload["commit_sha40"]
    latest = selected[-1]
    if not is_ancestor(root, prior_commit, current_decision.payload["commit_sha40"]):
        raise PhaseEvidenceError("current Issue HEAD no longer descends from its latest READY refresh")
    if latest[1].payload["commit_sha40"] != current_decision.payload["commit_sha40"]:
        return None
    if latest[1].payload["documents"] != current_decision.payload["documents"]:
        raise PhaseEvidenceError("current ready refresh document set differs from the exact READY decision")
    return latest


def _ready_refresh_payload(*, repository: str, issue_number: int, kind: IssueKind,
                           decision_comment_id: int, ready_decision: PhaseDecision,
                           current_decision: PhaseDecision,
                           issue_body: str, labels: list[str], predecessor_comment_id: int,
                           predecessor_body_sha256: str) -> ReadyPhaseRefresh:
    payload = {
        "schema": READY_REFRESH_SCHEMA,
        "repository": repository,
        "issue_number": issue_number,
        "issue_kind": kind.value,
        "phase": Phase.READY.value,
        "adc_comment_id": ready_decision.payload["adc_comment_id"],
        "adc_sha256": ready_decision.payload["adc_sha256"],
        "ready_decision_comment_id": decision_comment_id,
        "ready_decision_sha256": hashlib.sha256(ready_decision.body().encode("utf-8")).hexdigest(),
        "branch_ref": current_decision.payload["branch_ref"],
        "commit_sha40": current_decision.payload["commit_sha40"],
        "documents": current_decision.payload["documents"],
        "issue_body_sha256": hashlib.sha256(issue_body.encode("utf-8")).hexdigest(),
        "labels": labels,
        "predecessor_comment_id": predecessor_comment_id,
        "predecessor_body_sha256": predecessor_body_sha256,
    }
    return ReadyPhaseRefresh(_validate_ready_refresh_payload(payload))


def _ready_decision_for_context(github: GitHub, root: Path, issue_number: int,
                                context: VerifiedOrdinaryIssueContext) -> tuple[Phase, dict[str, str], PhaseDecision]:
    scope_history = None
    if _has_implementation_boundaries(context.verified_adc):
        _binding_sha256, scope_history = _binding_and_scope_history(
            github, root, issue_number, context.verified_adc, context.branch_ref,
        )
    declared_paths, adc_reasons = _effective_artifact_impacts(
        root, github, context.verified_adc, scope_history, context.commit_sha40,
    )
    source, skips = _ready_source_and_skips(context.verified_adc, declared_paths, adc_reasons)
    decision, _issue, _adc, _branch, _commit = _collect_payload(
        github, root, issue_number, source, Phase.READY, skips, check_source_phase=False,
        verified_context=context,
    )
    return source, skips, decision


@scoped_reads
def verify_ready_preparation(github: GitHub, root: Path, issue_number: int,
                             expected_kind: IssueKind, *,
                             verified_context: VerifiedOrdinaryIssueContext | None = None) -> PhaseDecision:
    """Rebuild exact READY evidence, including any current-HEAD refresh, before execution."""
    context = (verify_ordinary_issue_context(github, root, issue_number, expected_kind, require_binding=True)
               if verified_context is None else
               _reuse_verified_context(github, root, issue_number, expected_kind, verified_context))
    issue, verified, kind, _branch_ref, _local_sha, _binding_verified = context
    labels = _ready_labels(issue, kind)
    source, _skips, decision = _ready_decision_for_context(github, root, issue_number, context)
    decision_comment_id, stored = _find_receipt(
        github, issue_number, source=source, target=Phase.READY,
        adc_comment_id=verified.pointer.comment_id, adc_sha256=verified.contract.sha256,
        binding_sha256=decision.payload.get("binding_sha256"),
        scope_record_sha256=decision.payload.get("scope_record_sha256"),
        phase_generation=_decision_phase_generation(decision),
    )
    _validate_ready_decision_continuation(root, stored, decision)
    history = _read_ready_refresh_history(github, issue_number)
    latest = _ready_refresh_chain(
        root, history, ready_comment_id=decision_comment_id, ready_decision=stored,
        issue=issue, current_decision=decision, current_labels=labels,
    )
    if latest is not None:
        return decision
    if stored.body() != decision.body():
        raise PhaseEvidenceError("ready preparation receipt is stale for the current Issue branch HEAD")
    return stored


@scoped_reads
def refresh_ready_phase_evidence(github: GitHub, root: Path, issue_number: int
                                ) -> tuple[int, ReadyPhaseRefresh | PhaseDecision, str]:
    with adc_forward_generation_session(github, issue_number):
        return _refresh_ready_phase_evidence(github, root, issue_number)


def _refresh_ready_phase_evidence(github: GitHub, root: Path, issue_number: int
                                 ) -> tuple[int, ReadyPhaseRefresh | PhaseDecision, str]:
    """Append a current-HEAD READY attestation without changing Issue labels."""
    context = verify_ordinary_issue_context(github, root, issue_number, require_binding=True)
    issue, verified, kind, branch_ref, _commit_sha, _binding_verified = context
    labels = _ready_labels(issue, kind)
    if not isinstance(issue.get("body"), str):
        raise PhaseEvidenceError("ready refresh requires the exact Issue body")
    source, _skips, decision = _ready_decision_for_context(github, root, issue_number, context)
    decision_comment_id, ready_decision = _find_receipt(
        github, issue_number, source=source, target=Phase.READY,
        adc_comment_id=verified.pointer.comment_id, adc_sha256=verified.contract.sha256,
        binding_sha256=decision.payload.get("binding_sha256"),
        scope_record_sha256=decision.payload.get("scope_record_sha256"),
        phase_generation=_decision_phase_generation(decision),
    )
    _validate_ready_decision_continuation(root, ready_decision, decision)
    history = _read_ready_refresh_history(github, issue_number)
    latest = _ready_refresh_chain(
        root, history, ready_comment_id=decision_comment_id, ready_decision=ready_decision,
        issue=issue, current_decision=decision, current_labels=labels,
    )
    selected_history = [row for row in history
                        if row[1].payload["ready_decision_comment_id"] == decision_comment_id]
    if latest is not None:
        return latest[0], latest[1], "NOOP"
    if ready_decision.body() == decision.body():
        return decision_comment_id, ready_decision, "CURRENT"

    previous_id = decision_comment_id if not selected_history else selected_history[-1][0]
    previous_body = ready_decision.body() if not selected_history else selected_history[-1][2]
    record = _ready_refresh_payload(
        repository=github.repo, issue_number=issue_number, kind=kind,
        decision_comment_id=decision_comment_id, ready_decision=ready_decision,
        current_decision=decision,
        issue_body=issue["body"], labels=labels, predecessor_comment_id=previous_id,
        predecessor_body_sha256=hashlib.sha256(previous_body.encode("utf-8")).hexdigest(),
    )
    # Refresh the live subject immediately before the one permitted append.
    refresh_adc_forward_generation_session(github, issue_number)
    latest_context = verify_ordinary_issue_context(github, root, issue_number, kind, require_binding=True)
    latest_issue, latest_verified, _latest_kind, latest_branch, _latest_sha, _binding_verified = latest_context
    if (latest_verified.pointer != verified.pointer or latest_verified.contract.sha256 != verified.contract.sha256
            or latest_branch != branch_ref or latest_issue.get("body") != issue.get("body")
            or _ready_labels(latest_issue, kind) != labels):
        raise PhaseEvidenceError("Issue, ADC, binding, or labels changed before ready refresh publication")
    _latest_source, _latest_skips, latest_decision = _ready_decision_for_context(
        github, root, issue_number, latest_context,
    )
    if latest_decision.body() != decision.body():
        raise PhaseEvidenceError("READY artifacts or HEAD changed before ready refresh publication")
    latest_history = _read_ready_refresh_history(github, issue_number)
    latest_chain = _ready_refresh_chain(
        root, latest_history, ready_comment_id=decision_comment_id, ready_decision=ready_decision,
        issue=latest_issue, current_decision=latest_decision, current_labels=labels,
    )
    if latest_chain is not None:
        return latest_chain[0], latest_chain[1], "NOOP"
    latest_selected_history = [row for row in latest_history
                               if row[1].payload["ready_decision_comment_id"] == decision_comment_id]
    if (latest_selected_history != selected_history
            or (latest_selected_history and latest_selected_history[-1][0] != previous_id)):
        raise PhaseEvidenceError("ready refresh history changed before publication")

    def verify_published_subject() -> None:
        refresh_adc_forward_generation_session(github, issue_number)
        after_context = verify_ordinary_issue_context(
            github, root, issue_number, kind, require_binding=True,
        )
        after_issue, after_adc, _after_kind, after_branch, _after_sha, _after_binding = after_context
        if (after_adc.pointer != verified.pointer or after_adc.contract.sha256 != verified.contract.sha256
                or after_branch != branch_ref or after_issue.get("body") != issue.get("body")
                or _ready_labels(after_issue, kind) != labels):
            raise PhaseEvidenceError("ready refresh subject changed before final readback")
        _after_source, _after_skips, after_decision = _ready_decision_for_context(
            github, root, issue_number, after_context,
        )
        if after_decision.body() != decision.body():
            raise PhaseEvidenceError("READY artifacts or HEAD changed during ready refresh publication")

    try:
        created = github.create_issue_comment(issue_number, record.body())
        comment_id = created.get("id") if isinstance(created, dict) else None
    except GitHubError as exc:
        refresh_adc_forward_generation_session(github, issue_number)
        recovered = _read_ready_refresh_history(github, issue_number)
        matches = [(comment_id, item) for comment_id, item, body in recovered if body == record.body()]
        if len(matches) != 1:
            raise PhaseEvidenceError(f"ready refresh append failed or is ambiguous: {exc}") from exc
        comment_id, record = matches[0]
        verify_published_subject()
        return comment_id, record, "RECOVERED"
    if type(comment_id) is not int or comment_id < 1:
        raise PhaseEvidenceError("ready refresh returned an invalid Issue comment ID")
    refresh_adc_forward_generation_session(github, issue_number)
    refreshed_history = _read_ready_refresh_history(github, issue_number)
    matches = [(row_id, item, body) for row_id, item, body in refreshed_history if body == record.body()]
    if len(matches) != 1 or matches[0][0] != comment_id:
        raise PhaseEvidenceError("ready refresh append is missing or duplicated after readback")
    verify_published_subject()
    return comment_id, matches[0][1], "REFRESHED"


def _identity(comment: Any, *, repository: str, issue_number: int,
              authenticated: dict[str, Any]) -> tuple[Any, ...]:
    if not isinstance(comment, dict):
        raise PhaseEvidenceError("phase evidence comment readback is malformed")
    user = comment.get("user")
    author_id = user.get("id") if isinstance(user, dict) else None
    login = user.get("login") if isinstance(user, dict) else None
    author_type = user.get("type") if isinstance(user, dict) else None
    auth_id, auth_login = authenticated.get("id"), authenticated.get("login")
    if (type(author_id) is not int or author_id < 1 or type(auth_id) is not int or auth_id < 1
            or author_id != auth_id or not isinstance(login, str) or not isinstance(auth_login, str)
            or login.casefold() != auth_login.casefold() or author_type != "User"
            or authenticated.get("type") != "User"):
        raise PhaseEvidenceError("phase evidence author is not the authenticated GitHub user")
    if type(comment.get("id")) is not int or comment["id"] < 1:
        raise PhaseEvidenceError("phase evidence comment ID is invalid")
    expected_urls = {
        "issue_url": f"https://api.github.com/repos/{repository}/issues/{issue_number}",
        "html_url": f"https://github.com/{repository}/issues/{issue_number}#issuecomment-{comment['id']}",
        "url": f"https://api.github.com/repos/{repository}/issues/comments/{comment['id']}",
    }
    for key, expected in expected_urls.items():
        if comment.get(key) != expected:
            raise PhaseEvidenceError(f"phase evidence {key} does not identify this repository, Issue, and comment")
    created, updated = comment.get("created_at"), comment.get("updated_at")
    if not isinstance(created, str) or updated != created:
        raise PhaseEvidenceError("phase evidence comment was edited or has incomplete timestamps")
    for key in ("body", "issue_url", "html_url", "url"):
        if not isinstance(comment.get(key), str) or not comment[key]:
            raise PhaseEvidenceError("phase evidence comment identity fields are incomplete")
    return (comment["id"], comment["body"], created, updated, comment["issue_url"],
            comment["html_url"], comment["url"], author_id, login.casefold(), author_type)


def _readback(github: GitHub, issue_number: int, comment_id: int, expected_body: str) -> PhaseDecision:
    parsed = PhaseDecision.from_body(expected_body)
    if (parsed.payload["repository"].casefold() != github.repo.casefold()
            or parsed.payload["issue_number"] != issue_number):
        raise PhaseEvidenceError("phase evidence payload belongs to a different repository or Issue")
    try:
        with verification_read_pass(github, check="phase_evidence.readback", issue_number=issue_number):
            authenticated = github.authenticated_user()
            snapshots: list[tuple[Any, ...]] = []
            for _ in range(2):
                first = github.issue_comment(issue_number, comment_id)
                comments = github.issue_comments(issue_number)
                if not isinstance(comments, list):
                    raise PhaseEvidenceError("phase evidence Issue comment history is malformed")
                listed = [row for row in comments if isinstance(row, dict) and row.get("id") == comment_id]
                second = github.issue_comment(issue_number, comment_id)
                if len(listed) != 1:
                    raise PhaseEvidenceError("phase evidence comment is missing or duplicated in Issue history")
                identities = [_identity(row, repository=github.repo, issue_number=issue_number,
                                        authenticated=authenticated)
                              for row in (first, listed[0], second)]
                if identities[0] != identities[1] or identities[1] != identities[2]:
                    raise PhaseEvidenceError("phase evidence comment identity changed during readback")
                if identities[0][1] != expected_body:
                    raise PhaseEvidenceError("phase evidence comment body does not match its verified payload")
                subjects: list[int] = []
                for row in comments:
                    body = row.get("body") if isinstance(row, dict) else None
                    if isinstance(body, str) and body.startswith(tuple(f"{item}\n" for item in PHASE_DECISION_SENTINELS)):
                        candidate = PhaseDecision.from_body(body)
                        if _receipt_subject(candidate.payload) == _receipt_subject(parsed.payload):
                            subjects.append(row.get("id"))
                if subjects != [comment_id]:
                    raise PhaseEvidenceError("phase evidence subject is duplicated or stale in Issue history")
                snapshots.append(identities[1])
    except GitHubError as exc:
        raise PhaseEvidenceError(f"phase evidence GitHub readback failed: {exc}") from exc
    if snapshots[0] != snapshots[1]:
        raise PhaseEvidenceError("phase evidence changed between complete readback snapshots")
    return parsed


@scoped_reads
def publish_phase_evidence(github: GitHub, root: Path, issue_number: int,
                           source: Phase, target: Phase,
                           skip_reasons: Mapping[str, str] | None = None) -> tuple[int, PhaseDecision]:
    with adc_forward_generation_session(github, issue_number):
        return _publish_phase_evidence(github, root, issue_number, source, target, skip_reasons)


def _publish_phase_evidence(github: GitHub, root: Path, issue_number: int,
                            source: Phase, target: Phase,
                            skip_reasons: Mapping[str, str] | None = None, *,
                            check_source_phase: bool = True,
                            predecessor_receipts: Mapping[tuple[Phase, Phase], tuple[int, PhaseDecision]] | None = None
                            ) -> tuple[int, PhaseDecision]:
    skips = skip_reasons or {}
    known_reads: set[str] = set()
    decision, issue, verified, branch_ref, commit_sha = _collect_payload(
        github, root, issue_number, source, target, skips,
        check_source_phase=check_source_phase, predecessor_receipts=predecessor_receipts,
        known_reads=known_reads,
    )
    comment_count = issue.get("comments") if isinstance(issue, dict) else None
    if type(comment_count) is not int or comment_count < 0:
        raise PhaseEvidenceError("current Issue comment count is unavailable")
    body = decision.body()
    try:
        comments = github.issue_comments(issue_number)
    except GitHubError as exc:
        raise PhaseEvidenceError(f"phase evidence history read failed: {exc}") from exc
    matching: list[tuple[dict[str, Any], PhaseDecision]] = []
    for row in comments:
        text = row.get("body") if isinstance(row, dict) else None
        if isinstance(text, str) and text.startswith(tuple(f"{item}\n" for item in PHASE_DECISION_SENTINELS)):
            existing = PhaseDecision.from_body(text)
            if _receipt_subject(existing.payload) == _receipt_subject(decision.payload):
                matching.append((row, existing))
    if len(matching) > 1:
        raise PhaseEvidenceError("phase evidence transition record is duplicated")
    if matching:
        row, existing = matching[0]
        if existing.body() != body:
            raise PhaseEvidenceError("existing phase evidence is stale or conflicts with the current decision")
        comment_id = row.get("id")
    else:
        try:
            refresh_adc_forward_generation_session(github, issue_number)
            with verification_read_pass(github, known_reads, check="phase_evidence.publish",
                                        issue_number=issue_number):
                latest_decision, latest_issue, latest_adc, latest_branch, latest_sha = _collect_payload(
                    github, root, issue_number, source, target, skips,
                    check_source_phase=check_source_phase, predecessor_receipts=predecessor_receipts,
                    known_reads=known_reads,
                )
                live_issue = github.issue(issue_number)
            if (not isinstance(live_issue, dict)
                    or live_issue.get("number") != issue_number
                    or live_issue.get("state") != "open"
                    or live_issue.get("body") != issue.get("body")
                    or live_issue.get("labels") != issue.get("labels")
                    or live_issue.get("repository_url") != issue.get("repository_url")
                    or live_issue.get("comments") != comment_count):
                raise PhaseEvidenceError("Issue changed between Phase preflight and publication")
            if (latest_decision.body() != body or latest_issue.get("number") != issue_number
                    or latest_issue.get("state") != "open"
                    or latest_issue.get("labels") != issue.get("labels")
                    or latest_issue.get("body") != issue.get("body")
                    or latest_issue.get("repository_url") != issue.get("repository_url")
                    or latest_issue.get("comments") != comment_count
                    or latest_adc.pointer != verified.pointer
                    or latest_adc.contract.sha256 != verified.contract.sha256
                    or latest_branch != branch_ref or latest_sha != commit_sha):
                raise PhaseEvidenceError(
                    "Issue, PRBinding, ADC, branch, or HEAD changed before Phase evidence publication"
                )
            created = github.create_issue_comment(issue_number, body)
            comment_id = created.get("id") if isinstance(created, dict) else None
        except GitHubError as exc:
            refresh_adc_forward_generation_session(github, issue_number)
            # A lost POST response is recoverable only by finding this exact body once.
            try:
                matches = [row for row in github.issue_comments(issue_number)
                           if isinstance(row, dict) and row.get("body") == body]
            except GitHubError as read_exc:
                raise PhaseEvidenceError(f"phase evidence write failed and readback is unavailable: {read_exc}") from exc
            if len(matches) != 1:
                raise PhaseEvidenceError(f"phase evidence publication failed: {exc}") from exc
            comment_id = matches[0].get("id")
    if type(comment_id) is not int or comment_id < 1:
        raise PhaseEvidenceError("phase evidence publication returned an invalid Comment ID")
    refresh_adc_forward_generation_session(github, issue_number)
    result = _readback(github, issue_number, comment_id, body)
    return comment_id, result


def _completed_receipt_chains(phase: Phase) -> tuple[tuple[tuple[Phase, Phase], ...], ...]:
    if phase is Phase.REQUIREMENTS:
        return ()
    if phase is Phase.SPECIFICATION:
        return (((Phase.REQUIREMENTS, Phase.SPECIFICATION),),)
    if phase is Phase.DESIGN:
        return (
            ((Phase.REQUIREMENTS, Phase.SPECIFICATION),
             (Phase.SPECIFICATION, Phase.DESIGN)),
            ((Phase.REQUIREMENTS, Phase.DESIGN),),
        )
    if phase in {Phase.READY, Phase.EXECUTION, Phase.VERIFICATION,
                 Phase.INTEGRATION, Phase.USER_REVIEW}:
        return (
            ((Phase.REQUIREMENTS, Phase.SPECIFICATION),
             (Phase.SPECIFICATION, Phase.DESIGN),
             (Phase.DESIGN, Phase.READY)),
            ((Phase.REQUIREMENTS, Phase.DESIGN), (Phase.DESIGN, Phase.READY)),
            ((Phase.SPECIFICATION, Phase.READY),),
            ((Phase.REQUIREMENTS, Phase.READY),),
        )
    raise PhaseEvidenceError("phase-reissue requires an open Issue at a nonterminal Phase")


def _verified_adc_history(github: GitHub, issue_number: int,
                          current: VerifiedADC) -> tuple[VerifiedADC, ...]:
    try:
        before_issue = github.issue(issue_number)
        before_comments = github.issue_comments(issue_number)
        rows, pointer, _operation, _record = _pointer_snapshot(
            github, issue_number, before_issue.get("body") or "", before_comments,
        )
        pointers = []
        legacy = parse_pointer(before_issue.get("body") or "")
        if legacy is not None:
            pointers.append(legacy)
        pointers.extend(row[3] for row in rows)
        if pointer != current.pointer or not pointers:
            raise PhaseEvidenceError("current ADC pointer differs from the complete ADC history")
        verified = tuple(
            verify_adc_generation(github, issue_number, item.comment_id, item.sha256, state=item.state)
            for item in pointers
        )
        after_issue = github.issue(issue_number)
        after_comments = github.issue_comments(issue_number)
        after_rows, after_pointer, after_operation, after_record = _pointer_snapshot(
            github, issue_number, after_issue.get("body") or "", after_comments,
        )
        if (before_issue.get("body") != after_issue.get("body")
                or before_issue.get("state") != after_issue.get("state")
                or before_issue.get("comments") != after_issue.get("comments")
                or rows != after_rows or pointer != after_pointer
                or _operation != after_operation or _record != after_record
                or [row.get("id") for row in before_comments] != [row.get("id") for row in after_comments]):
            raise PhaseEvidenceError("ADC history changed during complete direct/list/direct verification")
        final = verify_adc(github, issue_number)
        if final.pointer != current.pointer or final.contract.content != current.contract.content:
            raise PhaseEvidenceError("current ADC changed during complete history verification")
        return verified
    except (ADCError, GitHubError) as exc:
        raise PhaseEvidenceError(f"complete ADC generation history is invalid: {exc}") from exc


def _phase_history(github: GitHub, issue_number: int):
    try:
        from .phase_restart import PhaseRestartError, _read_history
        history = _read_history(github, issue_number)
        if (metrics := current_metrics()) is not None:
            metrics.add("phase_history_decisions", len(history.decisions))
            metrics.add("phase_history_restarts", len(history.restarts))
            metrics.stage("phase_history_decisions", len(history.decisions))
            metrics.stage("phase_history_restarts", len(history.restarts))
        return history
    except PhaseRestartError as exc:
        raise PhaseEvidenceError(f"complete Phase history is invalid: {exc}") from exc


def _group_phase_decisions(decisions: tuple[tuple[int, PhaseDecision, str, int], ...],
                           verified_generations: tuple[VerifiedADC, ...]
                           ) -> dict[tuple[int, str, tuple[int, str] | None, str | None],
                                     dict[tuple[Phase, Phase],
                                          dict[str, dict[str | None, tuple[int, PhaseDecision]]]]]:
    known = {(row.pointer.comment_id, row.contract.sha256): row for row in verified_generations}
    result: dict[tuple[int, str, tuple[int, str] | None, str | None],
                 dict[tuple[Phase, Phase],
                      dict[str, dict[str | None, tuple[int, PhaseDecision]]]]] = {}
    for comment_id, decision, _body, _actor_id in decisions:
        payload = decision.payload
        identity = (payload["adc_comment_id"], payload["adc_sha256"])
        verified = known.get(identity)
        if verified is None or verified.pointer.state != "approved":
            raise PhaseEvidenceError("Phase history references an unknown or non-approved ADC generation")
        generation = _decision_phase_generation(decision)
        binding_sha = payload.get("binding_sha256")
        commit_sha = payload["commit_sha40"]
        key = (identity[0], identity[1], generation, binding_sha)
        edge = (Phase(payload["from_phase"]), Phase(payload["to_phase"]))
        scopes = result.setdefault(key, {}).setdefault(edge, {}).setdefault(commit_sha, {})
        scope_sha = payload.get("scope_record_sha256")
        if scope_sha in scopes:
            raise PhaseEvidenceError("Phase history duplicates a transition for one ADC/Binding/HEAD/scope subject")
        scopes[scope_sha] = (comment_id, decision)
    return result


def _partition_epoch_receipts(root: Path, decisions: tuple, epoch: Any, *, repository: str,
                              issue_number: int, kind: IssueKind, branch_ref: str,
                              current_sha40: str) -> tuple[tuple, list[int]]:
    """Retain unverified pre-epoch receipts as history, never as reissue authority."""
    if epoch is None or epoch.historical_binding_provenance != "UNVERIFIED":
        return decisions, []
    origin = epoch.origin
    eligible, archived = [], []
    for row in decisions:
        comment_id, decision, _body, _actor = row
        payload = decision.payload
        if (comment_id < origin["intent_comment_id"]
                and payload["adc_comment_id"] < origin["adc_comment_id"]):
            if (payload.get("repository", "").casefold() != repository.casefold()
                    or payload.get("issue_number") != issue_number
                    or payload.get("issue_kind") != kind.value or payload.get("branch_ref") != branch_ref):
                raise PhaseEvidenceError("pre-epoch Phase receipt identity differs from the current Issue")
            try:
                if not is_ancestor(root, payload["commit_sha40"], current_sha40):
                    raise PhaseEvidenceError("pre-epoch Phase receipt commit is not an ancestor")
            except GitError as exc:
                raise PhaseEvidenceError(f"pre-epoch Phase receipt ancestry cannot be verified: {exc}") from exc
            archived.append(comment_id)
        else:
            eligible.append(row)
    return tuple(eligible), archived


def _verify_receipt_chain(github: GitHub, root: Path, issue_number: int,
                          verified_adc: VerifiedADC, kind: IssueKind, branch_ref: str,
                          current_sha40: str, generation: tuple[int, str] | None,
                          receipts: Mapping[tuple[Phase, Phase], tuple[int, PhaseDecision]],
                          chain: tuple[tuple[Phase, Phase], ...], *, current_generation: bool = False
                          ) -> list[tuple[int, PhaseDecision]]:
    if set(receipts) != set(chain):
        raise PhaseEvidenceError("Phase receipt chain is incomplete or contains conflicting transitions")
    ordered = [receipts[edge] for edge in chain]
    if [row[0] for row in ordered] != sorted(row[0] for row in ordered):
        raise PhaseEvidenceError("Phase receipt chain is not append-only in predecessor order")
    previous_commit: str | None = None
    for _comment_id, decision in ordered:
        verify_historical_phase_decision(
            github, root, issue_number, decision, verified_adc=verified_adc,
            issue_kind=kind, branch_ref=branch_ref, current_sha40=current_sha40,
            phase_generation=generation, comment_id=_comment_id,
        )
        commit = decision.payload["commit_sha40"]
        if current_generation and commit != current_sha40:
            raise PhaseEvidenceError("current-generation Phase receipt is stale from a previous HEAD")
        if previous_commit is not None:
            try:
                if not is_ancestor(root, previous_commit, commit):
                    raise PhaseEvidenceError("Phase receipt commits are not in predecessor order")
            except GitError as exc:
                raise PhaseEvidenceError(f"Phase receipt ancestry cannot be verified: {exc}") from exc
        previous_commit = commit
    return ordered


def _skip_reasons_for_chain(verified: VerifiedADC,
                            chain: tuple[tuple[Phase, Phase], ...],
                            adc_reasons: Mapping[str, str] | None = None
                            ) -> dict[tuple[Phase, Phase], dict[str, str]]:
    if adc_reasons is None:
        _declared, adc_reasons = _artifact_impacts(verified)
    result: dict[tuple[Phase, Phase], dict[str, str]] = {}
    for source, target in chain:
        skips: dict[str, str] = {}
        if source is Phase.REQUIREMENTS and target is Phase.DESIGN:
            skips["specification"] = adc_reasons.get("specification", "")
        elif source is Phase.SPECIFICATION and target is Phase.READY:
            skips["design"] = adc_reasons.get("design", "")
        elif source is Phase.REQUIREMENTS and target is Phase.READY:
            skips = {name: adc_reasons.get(name, "") for name in ("specification", "design")}
        result[(source, target)] = skips
    return result


def _completed_artifacts_continue(previous: PhaseDecision, following: PhaseDecision) -> bool:
    prior = {row["path"]: (row["role"], row["sha256"])
             for row in previous.payload["documents"] if row["role"] in {"specification", "design"}}
    later = {row["path"]: (row["role"], row["sha256"]) for row in following.payload["documents"]}
    return all(later.get(path) == identity for path, identity in prior.items())


def _latest_complete_historical_chain(
        root: Path,
        grouped: Mapping[tuple[Phase, Phase], dict[str, dict[str | None, tuple[int, PhaseDecision]]]],
        chain_options: list[tuple[tuple[Phase, Phase], ...]],
        ) -> tuple[tuple[tuple[Phase, Phase], ...], dict[tuple[Phase, Phase], tuple[int, PhaseDecision]]] | None:
    complete: list[tuple[int, tuple[tuple[Phase, Phase], ...],
                          dict[tuple[Phase, Phase], tuple[int, PhaseDecision]]]] = []
    for chain in chain_options:
        candidates: list[list[tuple[int, PhaseDecision]]] = []
        for edge in chain:
            by_edge = grouped.get(edge, {})
            flattened = [row for scopes in by_edge.values() for row in scopes.values()]
            candidates.append(sorted(flattened, key=lambda row: row[0], reverse=True))
        if not candidates or any(not rows for rows in candidates):
            continue

        def prefix(index: int, following: tuple[int, PhaseDecision]
                   ) -> list[tuple[int, PhaseDecision]] | None:
            following_id, following_decision = following
            for candidate in candidates[index]:
                candidate_id, candidate_decision = candidate
                if candidate_id >= following_id:
                    continue
                if not _completed_artifacts_continue(candidate_decision, following_decision):
                    continue
                try:
                    if not is_ancestor(root, candidate_decision.payload["commit_sha40"],
                                       following_decision.payload["commit_sha40"]):
                        continue
                except GitError as exc:
                    raise PhaseEvidenceError(f"historical Phase chain ancestry cannot be verified: {exc}") from exc
                if index == 0:
                    return [candidate]
                earlier = prefix(index - 1, candidate)
                if earlier is not None:
                    return [*earlier, candidate]
            return None

        if len(chain) == 1:
            for only in candidates[0]:
                complete.append((only[0], chain, {chain[0]: only}))
            continue
        for last in candidates[-1]:
            earlier = prefix(len(chain) - 2, last)
            if earlier is not None:
                selected = [*earlier, last]
                complete.append((last[0], chain, dict(zip(chain, selected, strict=True))))
                break
    if not complete:
        return None
    _latest_id, chain, receipts = max(complete, key=lambda row: row[0])
    return chain, receipts


@verified_reads
def _reissue_sources(github: GitHub, root: Path, issue_number: int) -> dict[str, Any] | tuple[Any, ...]:
    """Verify every receipt a reissue depends on; return a NOOP result or the verified state."""
    context = verify_ordinary_issue_context(github, root, issue_number, require_binding=True)
    issue, current_adc, kind, branch_ref, current_sha, _binding_verified = context
    labels = [row.get("name") for row in issue.get("labels", []) if isinstance(row, dict)]
    phase = current_phase(labels)
    if not has_phase_label(labels):
        require_unstarted_issue(github, issue_number, current_sha)
    chains = _completed_receipt_chains(phase)
    if not chains:
        return {
            "status": "NOOP", "issue": issue_number, "phase": phase.value,
            "adc_comment_id": current_adc.pointer.comment_id,
            "adc_sha256": current_adc.contract.sha256,
            "phase_generation": None, "verified_comment_ids": [], "appended_comment_ids": [],
            "writes_performed": 0,
        }

    generations = _verified_adc_history(github, issue_number, current_adc)
    try:
        from .phase_restart import PhaseRestartError, current_phase_generation
        active_generation = current_phase_generation(github, root, issue_number, current_adc)
    except PhaseRestartError as exc:
        raise PhaseEvidenceError(f"current Phase generation is invalid: {exc}") from exc
    active_subject = ((active_generation.comment_id, active_generation.sha256)
                      if active_generation is not None else None)
    boundary_adc = _has_implementation_boundaries(current_adc)
    binding_sha256: str | None = None
    scope_history = None
    if boundary_adc:
        binding_sha256, scope_history = _binding_and_scope_history(
            github, root, issue_number, current_adc, branch_ref,
        )
    expected_scope_by_edge = {
        edge: _scope_digest_for_commit(root, current_adc, edge[0], edge[1],
                                       scope_history, current_sha)
        for edge in {edge for chain in chains for edge in chain}
    } if boundary_adc else {}
    history = _phase_history(github, issue_number)
    # Validate all ADC references, including archived receipts, before partitioning.
    _group_phase_decisions(history.decisions, generations)
    epoch = None
    if boundary_adc:
        from .current_epoch import epoch_paths, read_current_epoch
        epoch_file, attachment = epoch_paths(Path(root).resolve(), issue_number)
        if any(path.exists() or path.is_symlink() for path in (epoch_file, attachment)):
            epoch = read_current_epoch(github, root, issue_number, current_adc)
    eligible, archived_ids = _partition_epoch_receipts(
        root, history.decisions, epoch, repository=github.repo, issue_number=issue_number,
        kind=kind, branch_ref=branch_ref, current_sha40=current_sha,
    )
    groups = _group_phase_decisions(eligible, generations)

    if (metrics := current_metrics()) is not None:
        metrics.stage("phase_historical_decision_verification", len(history.decisions))
    for _comment_id, decision, _body, _actor_id in eligible:
        generation_adc = next(
            row for row in generations
            if row.pointer.comment_id == decision.payload["adc_comment_id"]
            and row.contract.sha256 == decision.payload["adc_sha256"]
        )
        verify_historical_phase_decision(
            github, root, issue_number, decision, verified_adc=generation_adc,
            issue_kind=kind, branch_ref=branch_ref, current_sha40=current_sha,
            phase_generation=_decision_phase_generation(decision), comment_id=_comment_id,
        )
        if metrics is not None:
            metrics.add("phase_history_decisions_verified")

    current_key = (current_adc.pointer.comment_id, current_adc.contract.sha256,
                   active_subject, binding_sha256)
    current_group = groups.get(current_key, {})
    current_receipts: dict[tuple[Phase, Phase], tuple[int, PhaseDecision]] = {}
    for edge, receipts_by_commit in current_group.items():
        expected_scope = expected_scope_by_edge.get(edge) if boundary_adc else None
        if expected_scope is None and edge not in expected_scope_by_edge and boundary_adc:
            continue
        receipt = receipts_by_commit.get(current_sha, {}).get(expected_scope)
        if receipt is not None:
            current_receipts[edge] = receipt
    matching_current = [chain for chain in chains if set(current_receipts) == set(chain)]
    if matching_current:
        if len(matching_current) != 1:
            raise PhaseEvidenceError("current ADC Phase history has ambiguous complete receipt chains")
        selected_chain = matching_current[0]
        ordered = _verify_receipt_chain(
            github, root, issue_number, current_adc, kind, branch_ref, current_sha,
            active_subject, current_receipts, selected_chain, current_generation=True,
        )
        return {
            "status": "NOOP", "issue": issue_number, "phase": phase.value,
            "adc_comment_id": current_adc.pointer.comment_id,
            "adc_sha256": current_adc.contract.sha256,
            "phase_generation": active_subject,
            "verified_comment_ids": [row[0] for row in ordered],
            "unverified_historical_comment_ids": archived_ids,
            "appended_comment_ids": [], "writes_performed": 0,
        }

    compatible_chains = [chain for chain in chains
                         if tuple(edge for edge in chain if edge in current_receipts)
                         == tuple(current_receipts.keys())]
    if not compatible_chains:
        raise PhaseEvidenceError("current ADC receipt history is not a resumable missing suffix")
    if len(current_receipts) > 0:
        current_options = compatible_chains
    else:
        current_options = list(chains)

    selected_adc: VerifiedADC | None = None
    selected_generation: tuple[int, str] | None = None
    selected_chain: tuple[tuple[Phase, Phase], ...] | None = None
    selected_old: list[tuple[int, PhaseDecision]] = []
    older = [row for row in generations
             if row.pointer.comment_id < current_adc.pointer.comment_id
             and row.pointer.state == "approved"] + [current_adc]
    for predecessor_adc in reversed(older):
        candidate_groups = [
            (key[2], value) for key, value in groups.items()
            if key[0] == predecessor_adc.pointer.comment_id
            and key[1] == predecessor_adc.contract.sha256
            and (predecessor_adc.pointer != current_adc.pointer
                 or (key[2] == active_subject and key[3] == binding_sha256))
        ]
        if not candidate_groups:
            continue
        candidate_groups.sort(
            key=lambda item: max((comment for commits in item[1].values()
                                  for scopes in commits.values()
                                  for comment, _decision in scopes.values()), default=0),
            reverse=True,
        )
        found_for_generation = False
        for old_generation, grouped_old_receipts in candidate_groups:
            selected_old_chain = _latest_complete_historical_chain(
                root, grouped_old_receipts, current_options,
            )
            if selected_old_chain is None:
                if predecessor_adc.pointer == current_adc.pointer:
                    # A partial current chain can still resume from its predecessor.
                    continue
                raise PhaseEvidenceError(
                    "an intermediate predecessor ADC generation contains an incomplete or conflicting Phase chain"
                )
            candidate_chain, old_receipts = selected_old_chain
            ordered = _verify_receipt_chain(
                github, root, issue_number, predecessor_adc, kind, branch_ref, current_sha,
                old_generation, old_receipts, candidate_chain,
            )
            selected_adc, selected_generation, selected_chain = predecessor_adc, old_generation, candidate_chain
            selected_old = ordered
            found_for_generation = True
            break
        if found_for_generation:
            break
    if selected_adc is None or selected_chain is None:
        raise PhaseEvidenceError("no earlier approved ADC generation proves the complete Phase chain through live Phase")

    if current_receipts and selected_chain not in current_options:
        raise PhaseEvidenceError("partial current-generation receipts conflict with the verified predecessor chain")
    current_prefix = tuple(edge for edge in selected_chain if edge in current_receipts)
    if current_prefix != tuple(current_receipts.keys()):
        raise PhaseEvidenceError("partial current-generation receipt chain is not a complete prefix")
    if current_receipts:
        _verify_receipt_chain(
            github, root, issue_number, current_adc, kind, branch_ref, current_sha,
            active_subject, current_receipts, current_prefix, current_generation=True,
        )
    return (
        current_adc, kind, branch_ref, current_sha, phase, active_subject, boundary_adc, binding_sha256,
        scope_history, expected_scope_by_edge, archived_ids, current_receipts,
        selected_adc, selected_generation, selected_chain,
    )


@scoped_reads
def reissue_phase_receipts(github: GitHub, root: Path, issue_number: int) -> dict[str, Any]:
    """Append missing current-ADC Phase receipts without changing Issue labels."""
    with adc_forward_generation_session(github, issue_number):
        # Historical receipt verification repeatedly reads the same immutable
        # artifact paths at the same commit. Cache only those exact Git objects;
        # live Issue/comment/permission results are shared only inside one pass.
        sources = _reissue_sources(github, root, issue_number)
        if isinstance(sources, dict):
            return sources
        (current_adc, kind, branch_ref, current_sha, phase, active_subject, boundary_adc, binding_sha256,
         scope_history, expected_scope_by_edge, archived_ids, current_receipts,
         selected_adc, selected_generation, selected_chain) = sources

        latest = verify_ordinary_issue_context(github, root, issue_number, require_binding=True)
        latest_labels = [row.get("name") for row in latest.issue.get("labels", []) if isinstance(row, dict)]
        if (latest.verified_adc.pointer != current_adc.pointer
                or latest.commit_sha40 != current_sha or latest.branch_ref != branch_ref
                or parse_phase_labels(latest_labels) is not phase):
            raise PhaseEvidenceError("current ADC, binding, branch, HEAD or Phase changed before receipt reissue")

        receipts: dict[tuple[Phase, Phase], tuple[int, PhaseDecision]] = dict(current_receipts)
        appended: list[int] = []
        _effective_paths, effective_reasons = _effective_artifact_impacts(
            root, github, current_adc, scope_history, current_sha,
        )
        skip_map = _skip_reasons_for_chain(current_adc, selected_chain, effective_reasons)
        for edge in selected_chain[len(current_receipts):]:
            before_append = verify_ordinary_issue_context(github, root, issue_number, require_binding=True)
            before_labels = [row.get("name") for row in before_append.issue.get("labels", [])
                             if isinstance(row, dict)]
            if (before_append.verified_adc.pointer != current_adc.pointer
                    or before_append.commit_sha40 != current_sha
                    or before_append.branch_ref != branch_ref
                    or parse_phase_labels(before_labels) is not phase):
                raise PhaseEvidenceError("current subject changed before a Phase receipt append")
            comment_id, decision = _publish_phase_evidence(
                github, root, issue_number, edge[0], edge[1], skip_map[edge],
                check_source_phase=False, predecessor_receipts=receipts,
            )
            if (decision.payload["adc_comment_id"] != current_adc.pointer.comment_id
                    or decision.payload["adc_sha256"] != current_adc.contract.sha256
                    or decision.payload["commit_sha40"] != current_sha
                    or _decision_phase_generation(decision) != active_subject
                    or decision.payload.get("binding_sha256") != binding_sha256
                    or (boundary_adc and decision.payload.get("scope_record_sha256")
                        != expected_scope_by_edge.get(edge))):
                raise PhaseEvidenceError("reissued Phase receipt does not bind the exact current generation/HEAD")
            receipts[edge] = (comment_id, decision)
            appended.append(comment_id)

        final_context = verify_ordinary_issue_context(github, root, issue_number, require_binding=True)
        final_labels = [row.get("name") for row in final_context.issue.get("labels", [])
                        if isinstance(row, dict)]
        if (final_context.verified_adc.pointer != current_adc.pointer
                or final_context.commit_sha40 != current_sha
                or final_context.branch_ref != branch_ref
                or parse_phase_labels(final_labels) is not phase):
            raise PhaseEvidenceError("current subject changed during Phase receipt reissue")
        ordered = _verify_receipt_chain(
            github, root, issue_number, current_adc, kind, branch_ref, current_sha,
            active_subject, receipts, selected_chain, current_generation=True,
        )
        return {
            "status": "REISSUED" if appended else "NOOP",
            "issue": issue_number, "phase": phase.value,
            "adc_comment_id": current_adc.pointer.comment_id,
            "adc_sha256": current_adc.contract.sha256,
            "phase_generation": active_subject,
            "predecessor_adc_comment_id": selected_adc.pointer.comment_id,
            "predecessor_adc_sha256": selected_adc.contract.sha256,
            "predecessor_phase_generation": selected_generation,
            "verified_comment_ids": [row[0] for row in ordered],
            "unverified_historical_comment_ids": archived_ids,
            "appended_comment_ids": appended,
            "writes_performed": len(appended),
        }


@scoped_reads
def verify_phase_evidence(github: GitHub, root: Path, issue_number: int, comment_id: int,
                          source: Phase, target: Phase,
                          skip_reasons: Mapping[str, str] | None = None) -> PhaseDecision:
    with adc_forward_generation_session(github, issue_number):
        decision, _issue, _verified, _branch_ref, _commit_sha = _collect_payload(
            github, root, issue_number, source, target, skip_reasons or {})
        return _readback(github, issue_number, comment_id, decision.body())
