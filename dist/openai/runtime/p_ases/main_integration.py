"""Typed evidence for the one ADC-authorized main-base integration."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adc import ADCError, VerifiedADC, verify_adc
from .checkpoint import (
    CheckpointError, PRBinding, WorkCheckpoint, checkpoint_path, read_checkpoint,
    read_pr_binding, write_checkpoint, write_pr_binding,
)
from .current_epoch import CurrentEpochError, read_current_epoch
from .execution import ExecutionEpochIdentity, execution_identity_base, is_execution_epoch
from .git import (
    GitError, changed_paths_between, commit_parents_sha40, current_branch, head_sha40,
    is_ancestor, remote_branch_sha, run_git, verify_remote_repository, worktree_clean,
)
from .github import GitHub, GitHubError
from .issue_association import IssueAssociationError, parse_issue_association
from .phases import Attention, IssueKind, Phase, PhaseError, parse_attention_labels, parse_phase_labels


class MainIntegrationError(ValueError):
    pass


SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
EVIDENCE_SCHEMA = "PASES_MAIN_INTEGRATION_EVIDENCE_V1"
AUTH_SCHEMA = "PASES_MAIN_INTEGRATION_AUTH_V1"
EVIDENCE_PREFIX = f"<!-- {EVIDENCE_SCHEMA}\n"
EVIDENCE_SUFFIX = "\n-->"
AUTH_FIELDS = {
    "authorized_edit_paths_count", "authorized_edit_paths_sha256", "base_ref",
    "branch_ref", "current_pr_base_to_merge_paths_count", "current_pr_base_to_merge_paths_sha256",
    "execution_epoch_id", "execution_epoch_sha256", "expected_final_frozen_base_paths_count",
    "expected_final_frozen_base_paths_sha256", "expected_final_pr_base_paths_count",
    "expected_final_pr_base_paths_sha256", "frozen_base_sha40",
    "frozen_base_to_merge_paths_count", "frozen_base_to_merge_paths_sha256",
    "integrated_result_paths_count", "integrated_result_paths_sha256", "issue_number",
    "merge_head_sha40", "merge_pre_head_sha40", "merge_tree_sha40",
    "new_effective_base_sha40", "old_effective_base_sha40", "ordered_merge_parents_sha40",
    "pr_association", "pr_database_id", "pr_number", "predecessor_adc_byte_length",
    "predecessor_adc_comment_id", "predecessor_adc_sha256", "prior_pr_binding_head_sha40",
    "prior_pr_binding_sha256", "repository_full_name", "repository_id", "schema",
    "upstream_paths_count", "upstream_paths_sha256",
}
EVIDENCE_FIELDS = {
    "adc_comment_id", "adc_sha256", "base_ref", "branch_ref", "execution_epoch_id",
    "execution_epoch_sha256", "frozen_base_sha40", "integrated_result_paths",
    "integrated_result_paths_count", "integrated_result_paths_sha256", "issue_number",
    "marker_sha256", "merge_head_sha40", "merge_pre_head_sha40", "merge_tree_sha40",
    "new_effective_base_sha40", "old_effective_base_sha40",
    "ordered_merge_parents_sha40", "pr_database_id", "pr_number",
    "prior_pr_binding_head_sha40", "prior_pr_binding_sha256",
    "repository_full_name", "repository_id", "schema", "upstream_paths",
    "upstream_paths_count", "upstream_paths_sha256",
}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _unique_pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise MainIntegrationError("main-integration JSON contains a duplicate field")
        result[key] = value
    return result


def _digest(value: Any, label: str, pattern: re.Pattern[str] = SHA256) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise MainIntegrationError(f"{label} is malformed")
    return value


def _positive(value: Any, label: str) -> int:
    if type(value) is not int or value < 1:
        raise MainIntegrationError(f"{label} must be a positive integer")
    return value


def _path_digest(paths: tuple[str, ...]) -> str:
    return hashlib.sha256(_canonical(list(paths))).hexdigest()


def _path_set(root: Path, base: str, head: str) -> tuple[str, ...]:
    try:
        paths = tuple(sorted(set(changed_paths_between(root, base, head))))
    except GitError as exc:
        raise MainIntegrationError(f"main-integration Git path readback failed: {exc}") from exc
    if any(not isinstance(path, str) or not path or path.startswith("/") for path in paths):
        raise MainIntegrationError("main-integration path set contains an invalid path")
    return paths


def _authorized_edit_paths(verified_adc: VerifiedADC, marker: dict[str, Any]) -> tuple[str, ...]:
    try:
        section = verified_adc.contract.section("artifact_impact")
    except (KeyError, ValueError) as exc:
        raise MainIntegrationError("current ADC has no explicit artifact-impact allowlist") from exc
    blocks = list(re.finditer(
        r"(?m)^- Exact post-HEAD edit target paths \(([0-9]+)\):[ \t]*\r?\n((?:  - `[^`\r\n]+`[ \t]*\r?\n?)+)",
        section,
    ))
    if len(blocks) != 1:
        raise MainIntegrationError("current ADC must declare exactly one explicit post-HEAD path allowlist")
    count = int(blocks[0].group(1))
    paths = tuple(re.findall(r"(?m)^  - `([^`\r\n]+)`[ \t]*$", blocks[0].group(2)))
    if (count != marker["authorized_edit_paths_count"] or len(paths) != count
            or paths != tuple(sorted(set(paths)))
            or _path_digest(paths) != marker["authorized_edit_paths_sha256"]
            or any(path.startswith("/") or "\\" in path or any(part in {"", ".", ".."} for part in path.split("/"))
                   for path in paths)):
        raise MainIntegrationError("current ADC path allowlist differs from the exact authorized marker")
    return paths


def _tree_sha40(root: Path, commit: str) -> str:
    try:
        value = run_git(root, "rev-parse", "--verify", f"{commit}^{{tree}}")
    except GitError as exc:
        raise MainIntegrationError(f"main-integration tree readback failed: {exc}") from exc
    return _digest(value, "main-integration tree SHA", SHA40)


def _auth_marker(verified: VerifiedADC) -> tuple[dict[str, Any], str]:
    try:
        text = verified.contract.content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise MainIntegrationError("current ADC is not valid UTF-8") from exc
    rows = list(re.finditer(r"(?ms)^<!-- PASES_MAIN_INTEGRATION_AUTH_V1\n(.*?)\n-->[ \t]*$", text))
    if len(rows) != 1:
        raise MainIntegrationError("current ADC must contain exactly one main-integration authorization marker")
    raw = rows[0].group(1).encode("utf-8")
    try:
        marker = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MainIntegrationError("main-integration authorization marker is not valid JSON") from exc
    if not isinstance(marker, dict) or set(marker) != AUTH_FIELDS or marker.get("schema") != AUTH_SCHEMA:
        raise MainIntegrationError("main-integration authorization marker has unknown or missing fields")
    canonical = _canonical(marker)
    if canonical != raw:
        raise MainIntegrationError("main-integration authorization marker is not canonical JSON")
    _validate_marker_types(marker)
    return marker, hashlib.sha256(canonical).hexdigest()


def _validate_marker_types(marker: dict[str, Any]) -> None:
    for name in (
        "authorized_edit_paths_sha256", "current_pr_base_to_merge_paths_sha256",
        "expected_final_frozen_base_paths_sha256", "expected_final_pr_base_paths_sha256",
        "frozen_base_to_merge_paths_sha256", "integrated_result_paths_sha256",
        "predecessor_adc_sha256", "prior_pr_binding_sha256", "upstream_paths_sha256",
    ):
        _digest(marker[name], f"authorization {name}")
    for name in (
        "frozen_base_sha40", "merge_head_sha40", "merge_pre_head_sha40", "merge_tree_sha40",
        "new_effective_base_sha40", "old_effective_base_sha40", "prior_pr_binding_head_sha40",
    ):
        _digest(marker[name], f"authorization {name}", SHA40)
    for name in (
        "authorized_edit_paths_count", "current_pr_base_to_merge_paths_count",
        "expected_final_frozen_base_paths_count", "expected_final_pr_base_paths_count",
        "frozen_base_to_merge_paths_count", "integrated_result_paths_count", "issue_number",
        "pr_database_id", "pr_number", "predecessor_adc_byte_length",
        "predecessor_adc_comment_id", "repository_id", "upstream_paths_count",
    ):
        _positive(marker[name], f"authorization {name}")
    for name in ("repository_full_name", "base_ref", "branch_ref", "execution_epoch_id"):
        if not isinstance(marker[name], str) or not marker[name].strip():
            raise MainIntegrationError(f"authorization {name} is missing")
    _digest(marker["execution_epoch_sha256"], "authorization execution epoch digest")
    if marker["old_effective_base_sha40"] != marker["frozen_base_sha40"]:
        raise MainIntegrationError("authorization initial effective base differs from the frozen origin")
    if marker["old_effective_base_sha40"] == marker["new_effective_base_sha40"]:
        raise MainIntegrationError("authorization does not advance the effective base")
    if (not isinstance(marker["ordered_merge_parents_sha40"], list)
            or len(marker["ordered_merge_parents_sha40"]) != 2
            or any(not isinstance(item, str) or not SHA40.fullmatch(item)
                   for item in marker["ordered_merge_parents_sha40"])):
        raise MainIntegrationError("authorization merge parent list is malformed")
    association = marker["pr_association"]
    if (not isinstance(association, dict)
            or set(association) != {"closing_references_count", "deferred_close", "standalone_refs_count"}
            or association.get("closing_references_count") != 0
            or association.get("standalone_refs_count") != 1
            or association.get("deferred_close") != "Refs #" + str(marker["issue_number"])):
        raise MainIntegrationError("authorization PR association shape is invalid")


@dataclass(frozen=True)
class MainIntegrationEvidence:
    repository_full_name: str
    repository_id: int
    issue_number: int
    execution_epoch_id: str
    execution_epoch_sha256: str
    base_ref: str
    frozen_base_sha40: str
    old_effective_base_sha40: str
    new_effective_base_sha40: str
    pr_number: int
    pr_database_id: int
    branch_ref: str
    prior_pr_binding_sha256: str
    prior_pr_binding_head_sha40: str
    merge_pre_head_sha40: str
    merge_head_sha40: str
    merge_tree_sha40: str
    ordered_merge_parents_sha40: tuple[str, str]
    upstream_paths: tuple[str, ...]
    upstream_paths_count: int
    upstream_paths_sha256: str
    integrated_result_paths: tuple[str, ...]
    integrated_result_paths_count: int
    integrated_result_paths_sha256: str
    adc_comment_id: int
    adc_sha256: str
    marker_sha256: str
    comment_id: int | None = None
    schema: str = EVIDENCE_SCHEMA

    def validate(self) -> "MainIntegrationEvidence":
        if self.schema != EVIDENCE_SCHEMA:
            raise MainIntegrationError("main-integration evidence schema is unsupported")
        if (not isinstance(self.repository_full_name, str) or not re.fullmatch(
                r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository_full_name)):
            raise MainIntegrationError("main-integration repository identity is malformed")
        _positive(self.repository_id, "main-integration repository ID")
        _positive(self.issue_number, "main-integration Issue number")
        _positive(self.pr_number, "main-integration PR number")
        _positive(self.pr_database_id, "main-integration PR database ID")
        _positive(self.adc_comment_id, "main-integration ADC comment ID")
        if self.comment_id is not None:
            _positive(self.comment_id, "main-integration evidence comment ID")
        for name, value in (
            ("epoch", self.execution_epoch_sha256), ("prior PRBinding", self.prior_pr_binding_sha256),
            ("ADC", self.adc_sha256), ("marker", self.marker_sha256),
            ("upstream paths", self.upstream_paths_sha256),
            ("integrated result paths", self.integrated_result_paths_sha256),
        ):
            _digest(value, f"main-integration {name} SHA-256")
        for name, value in (
            ("frozen base", self.frozen_base_sha40), ("old effective base", self.old_effective_base_sha40),
            ("new effective base", self.new_effective_base_sha40),
            ("prior PRBinding HEAD", self.prior_pr_binding_head_sha40),
            ("merge pre-HEAD", self.merge_pre_head_sha40), ("merge HEAD", self.merge_head_sha40),
            ("merge tree", self.merge_tree_sha40),
        ):
            _digest(value, f"main-integration {name} SHA", SHA40)
        if (not isinstance(self.execution_epoch_id, str) or not self.execution_epoch_id
                or not isinstance(self.base_ref, str) or not self.base_ref
                or not isinstance(self.branch_ref, str) or not self.branch_ref):
            raise MainIntegrationError("main-integration ref or epoch identity is missing")
        if (self.old_effective_base_sha40 != self.frozen_base_sha40
                or self.old_effective_base_sha40 == self.new_effective_base_sha40):
            raise MainIntegrationError("main-integration effective-base transition is invalid")
        if (type(self.ordered_merge_parents_sha40) is not tuple
                or len(self.ordered_merge_parents_sha40) != 2
                or any(not SHA40.fullmatch(item) for item in self.ordered_merge_parents_sha40)):
            raise MainIntegrationError("main-integration merge parents are malformed")
        for paths, count, digest, label in (
            (self.upstream_paths, self.upstream_paths_count, self.upstream_paths_sha256, "upstream"),
            (self.integrated_result_paths, self.integrated_result_paths_count,
             self.integrated_result_paths_sha256, "integrated result"),
        ):
            if (type(paths) is not tuple or any(not isinstance(path, str) or not path for path in paths)
                    or paths != tuple(sorted(set(paths))) or type(count) is not int or count != len(paths)
                    or _path_digest(paths) != digest):
                raise MainIntegrationError(f"main-integration {label} path array or digest is invalid")
        return self

    def payload(self) -> dict[str, Any]:
        self.validate()
        return {
            "adc_comment_id": self.adc_comment_id,
            "adc_sha256": self.adc_sha256,
            "base_ref": self.base_ref,
            "branch_ref": self.branch_ref,
            "execution_epoch_id": self.execution_epoch_id,
            "execution_epoch_sha256": self.execution_epoch_sha256,
            "frozen_base_sha40": self.frozen_base_sha40,
            "integrated_result_paths": list(self.integrated_result_paths),
            "integrated_result_paths_count": self.integrated_result_paths_count,
            "integrated_result_paths_sha256": self.integrated_result_paths_sha256,
            "issue_number": self.issue_number,
            "marker_sha256": self.marker_sha256,
            "merge_head_sha40": self.merge_head_sha40,
            "merge_pre_head_sha40": self.merge_pre_head_sha40,
            "merge_tree_sha40": self.merge_tree_sha40,
            "new_effective_base_sha40": self.new_effective_base_sha40,
            "old_effective_base_sha40": self.old_effective_base_sha40,
            "ordered_merge_parents_sha40": list(self.ordered_merge_parents_sha40),
            "pr_database_id": self.pr_database_id,
            "pr_number": self.pr_number,
            "prior_pr_binding_head_sha40": self.prior_pr_binding_head_sha40,
            "prior_pr_binding_sha256": self.prior_pr_binding_sha256,
            "repository_full_name": self.repository_full_name,
            "repository_id": self.repository_id,
            "schema": self.schema,
            "upstream_paths": list(self.upstream_paths),
            "upstream_paths_count": self.upstream_paths_count,
            "upstream_paths_sha256": self.upstream_paths_sha256,
        }

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.payload())).hexdigest()

    def to_comment(self) -> str:
        return EVIDENCE_PREFIX + _canonical(self.payload()).decode("utf-8") + EVIDENCE_SUFFIX

    @classmethod
    def from_comment(cls, body: str, *, comment_id: int | None = None) -> "MainIntegrationEvidence":
        lines = body.split("\n") if isinstance(body, str) else []
        if (len(lines) != 3 or lines[0] != f"<!-- {EVIDENCE_SCHEMA}"
                or lines[2] != "-->"):
            raise MainIntegrationError("main-integration evidence comment framing is invalid")
        raw = lines[1].encode("utf-8")
        try:
            value = json.loads(lines[1], object_pairs_hook=_unique_pairs)
        except json.JSONDecodeError as exc:
            raise MainIntegrationError("main-integration evidence JSON is invalid") from exc
        if not isinstance(value, dict) or set(value) != EVIDENCE_FIELDS:
            raise MainIntegrationError("main-integration evidence has unknown or missing fields")
        if _canonical(value) != raw:
            raise MainIntegrationError("main-integration evidence JSON is not canonical")
        parents, upstream, integrated = (
            value.get("ordered_merge_parents_sha40"), value.get("upstream_paths"),
            value.get("integrated_result_paths"),
        )
        if not isinstance(parents, list) or len(parents) != 2:
            raise MainIntegrationError("main-integration evidence merge parents are malformed")
        if (not isinstance(upstream, list) or not isinstance(integrated, list)
                or any(not isinstance(item, str) for item in (*upstream, *integrated))):
            raise MainIntegrationError("main-integration evidence path arrays are malformed")
        evidence = cls(
            repository_full_name=value["repository_full_name"], repository_id=value["repository_id"],
            issue_number=value["issue_number"], execution_epoch_id=value["execution_epoch_id"],
            execution_epoch_sha256=value["execution_epoch_sha256"], base_ref=value["base_ref"],
            frozen_base_sha40=value["frozen_base_sha40"],
            old_effective_base_sha40=value["old_effective_base_sha40"],
            new_effective_base_sha40=value["new_effective_base_sha40"],
            pr_number=value["pr_number"], pr_database_id=value["pr_database_id"],
            branch_ref=value["branch_ref"], prior_pr_binding_sha256=value["prior_pr_binding_sha256"],
            prior_pr_binding_head_sha40=value["prior_pr_binding_head_sha40"],
            merge_pre_head_sha40=value["merge_pre_head_sha40"], merge_head_sha40=value["merge_head_sha40"],
            merge_tree_sha40=value["merge_tree_sha40"], ordered_merge_parents_sha40=tuple(parents),
            upstream_paths=tuple(upstream), upstream_paths_count=value["upstream_paths_count"],
            upstream_paths_sha256=value["upstream_paths_sha256"],
            integrated_result_paths=tuple(integrated),
            integrated_result_paths_count=value["integrated_result_paths_count"],
            integrated_result_paths_sha256=value["integrated_result_paths_sha256"],
            adc_comment_id=value["adc_comment_id"], adc_sha256=value["adc_sha256"],
            marker_sha256=value["marker_sha256"], comment_id=comment_id, schema=value["schema"],
        ).validate()
        if evidence.payload() != value or evidence.to_comment() != body:
            raise MainIntegrationError("main-integration evidence canonical bytes do not match")
        return evidence


def _comment_fingerprint(row: Any, github: GitHub, issue_number: int) -> tuple[Any, ...]:
    if not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] < 1:
        raise MainIntegrationError("main-integration Issue comment identity is malformed")
    body, created, updated = row.get("body"), row.get("created_at"), row.get("updated_at")
    user = row.get("user")
    if (not isinstance(body, str) or not isinstance(created, str) or not isinstance(updated, str)
            or created != updated or not isinstance(user, dict)
            or type(user.get("id")) is not int or user["id"] < 1
            or not isinstance(user.get("login"), str) or not user["login"]
            or not isinstance(user.get("type"), str) or not user["type"]):
        raise MainIntegrationError("main-integration Issue comment was edited or has incomplete provenance")
    expected_urls = (
        f"https://api.github.com/repos/{github.repo}/issues/{issue_number}",
        f"https://github.com/{github.repo}/issues/{issue_number}#issuecomment-{row['id']}",
        f"https://api.github.com/repos/{github.repo}/issues/comments/{row['id']}",
    )
    actual_urls = tuple(row.get(name) for name in ("issue_url", "html_url", "url"))
    if any(not isinstance(actual, str) or actual.casefold() != expected.casefold()
           for actual, expected in zip(actual_urls, expected_urls)):
        raise MainIntegrationError("main-integration Issue comment URL does not match the exact Issue")
    return (
        row["id"], body, created, updated, user["id"], user["login"].casefold(), user["type"],
        *tuple(value.casefold() for value in actual_urls),
    )


def _list_comments(github: GitHub, issue_number: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        before = github.issue(issue_number)
        count = before.get("comments")
        rows = github.issue_comments(issue_number)
        after = github.issue(issue_number)
    except GitHubError as exc:
        raise MainIntegrationError(f"main-integration Issue comment listing failed: {exc}") from exc
    if (type(count) is not int or count < 0 or len(rows) != count
            or after.get("comments") != count or before.get("state") != after.get("state")
            or before.get("body") != after.get("body")):
        raise MainIntegrationError("Issue comment listing changed or is incomplete")
    ids = [row.get("id") if isinstance(row, dict) else None for row in rows]
    if any(type(identifier) is not int or identifier < 1 for identifier in ids) or ids != sorted(set(ids)):
        raise MainIntegrationError("Issue comment listing is malformed or unordered")
    return after, rows


def _direct_list_direct(github: GitHub, issue_number: int, comment_id: int,
                        listed_first: dict[str, Any] | None = None) -> tuple[str, int]:
    try:
        before = github.issue_comment(issue_number, comment_id)
        issue, rows = _list_comments(github, issue_number)
        after = github.issue_comment(issue_number, comment_id)
    except GitHubError as exc:
        raise MainIntegrationError(f"main-integration comment direct/list/direct readback failed: {exc}") from exc
    listed = [row for row in rows if row.get("id") == comment_id]
    if len(listed) != 1:
        raise MainIntegrationError("main-integration evidence comment is missing or duplicated in the Issue list")
    fingerprints = (
        _comment_fingerprint(before, github, issue_number),
        _comment_fingerprint(listed[0], github, issue_number),
        _comment_fingerprint(after, github, issue_number),
    )
    if fingerprints[0] != fingerprints[1] or fingerprints[1] != fingerprints[2]:
        raise MainIntegrationError("main-integration evidence comment changed during readback")
    if listed_first is not None and _comment_fingerprint(listed_first, github, issue_number) != fingerprints[1]:
        raise MainIntegrationError("main-integration evidence comment changed since the initial list")
    return fingerprints[1][1], issue.get("comments")


def _matching_evidence_comments(github: GitHub, issue_number: int) -> tuple[dict[str, Any], ...]:
    _issue, rows = _list_comments(github, issue_number)
    return tuple(row for row in rows
                 if isinstance(row.get("body"), str) and row["body"].startswith(EVIDENCE_PREFIX))


def _read_evidence_comment(github: GitHub, issue_number: int) -> MainIntegrationEvidence:
    matches = _matching_evidence_comments(github, issue_number)
    if len(matches) != 1:
        raise MainIntegrationError("Issue must contain exactly one main-integration evidence comment")
    row = matches[0]
    body, _count = _direct_list_direct(github, issue_number, row["id"], row)
    return MainIntegrationEvidence.from_comment(body, comment_id=row["id"])


def _issue_phase(issue: dict[str, Any], issue_number: int) -> tuple[IssueKind, Phase, frozenset[Attention]]:
    if issue.get("number") != issue_number or issue.get("pull_request") is not None:
        raise MainIntegrationError("main-integration Issue readback has the wrong identity")
    rows = issue.get("labels")
    if not isinstance(rows, list) or any(not isinstance(item, dict) for item in rows):
        raise MainIntegrationError("main-integration Issue labels are malformed")
    labels = [item.get("name") for item in rows]
    if any(not isinstance(label, str) for label in labels) or len(labels) != len(set(labels)):
        raise MainIntegrationError("main-integration Issue labels are duplicate or malformed")
    kinds = [name.removeprefix("kind:") for name in labels if name.startswith("kind:")]
    if len(kinds) != 1:
        raise MainIntegrationError("main-integration Issue must have one kind label")
    try:
        return IssueKind(kinds[0]), parse_phase_labels(labels), parse_attention_labels(labels)
    except (ValueError, PhaseError) as exc:
        raise MainIntegrationError(f"main-integration Issue phase labels are invalid: {exc}") from exc


def _build_expected_payload(
    root: Path,
    github: GitHub,
    repository: str,
    issue_number: int,
    execution_epoch: ExecutionEpochIdentity,
    prior_binding: PRBinding,
    current_pr: dict[str, Any] | None = None,
    *,
    require_writer_phase: bool = False,
) -> tuple[dict[str, Any], VerifiedADC, dict[str, Any]]:
    root = Path(root).resolve()
    if repository.casefold() != github.repo.casefold():
        raise MainIntegrationError("main-integration repository differs from the GitHub client")
    try:
        verify_remote_repository(root, repository)
        live_issue = github.issue(issue_number)
        live_pr = github.pull_request(prior_binding.pr_number)
        metadata = github.repository_metadata()
        verified_adc = verify_adc(github, issue_number)
        active_epoch = read_current_epoch(github, root, issue_number, verified_adc)
    except (GitError, GitHubError, ADCError, CurrentEpochError) as exc:
        raise MainIntegrationError(f"main-integration live identity readback failed: {exc}") from exc
    if current_pr is not None and _pr_identity(current_pr) != _pr_identity(live_pr):
        raise MainIntegrationError("PR changed between main-integration readbacks")
    marker, marker_sha = _auth_marker(verified_adc)
    if (live_issue.get("state") != "open" or live_pr.get("state") != "open"
            or live_pr.get("draft") is not False):
        raise MainIntegrationError("main-integration requires the same open Issue and open non-draft PR")
    kind, phase, attention = _issue_phase(live_issue, issue_number)
    if kind not in {IssueKind.SINGLE, IssueKind.CHILD} or attention:
        raise MainIntegrationError("main-integration requires an unblocked single or child Issue")
    if require_writer_phase and phase not in {Phase.EXECUTION, Phase.VERIFICATION}:
        raise MainIntegrationError("main-integration writer requires execution or verification phase")
    if (not is_execution_epoch(execution_epoch) or active_epoch != execution_epoch
            or execution_epoch.repository.casefold() != repository.casefold()
            or execution_epoch.issue_number != issue_number):
        raise MainIntegrationError("main-integration active execution epoch differs from the requested identity")
    base_ref, frozen_base = execution_identity_base(execution_epoch)
    expected_marker_identity = (
        marker["repository_full_name"].casefold() == repository.casefold()
        and marker["issue_number"] == issue_number
        and marker["base_ref"] == base_ref
        and marker["frozen_base_sha40"] == frozen_base
        and marker["execution_epoch_id"] == execution_epoch.epoch_id
        and marker["execution_epoch_sha256"] == execution_epoch.sha256
        and marker["prior_pr_binding_sha256"] == prior_binding.sha256
        and marker["prior_pr_binding_head_sha40"] == prior_binding.pr_head_sha40
    )
    if not expected_marker_identity:
        raise MainIntegrationError("current ADC marker does not authorize this exact epoch and prior PRBinding")
    if (marker["predecessor_adc_comment_id"] != prior_binding.adc_comment_id
            or marker["predecessor_adc_sha256"] != prior_binding.adc_sha256):
        raise MainIntegrationError("current ADC predecessor differs from the exact immutable PRBinding ADC")
    try:
        predecessor_comment = github.issue_comment(issue_number, marker["predecessor_adc_comment_id"])
    except GitHubError as exc:
        raise MainIntegrationError(f"current ADC predecessor direct readback failed: {exc}") from exc
    if not isinstance(predecessor_comment, dict):
        raise MainIntegrationError("current ADC predecessor comment response is malformed")
    predecessor_body = predecessor_comment.get("body")
    if (predecessor_comment.get("id") != marker["predecessor_adc_comment_id"]
            or not isinstance(predecessor_body, str)
            or len(predecessor_body.encode("utf-8")) != marker["predecessor_adc_byte_length"]
            or hashlib.sha256(predecessor_body.encode("utf-8")).hexdigest() != marker["predecessor_adc_sha256"]):
        raise MainIntegrationError("direct predecessor ADC comment differs from the approved marker bytes")
    repo_id = metadata.get("id")
    if (metadata.get("full_name", "").casefold() != repository.casefold()
            or repo_id != marker["repository_id"]):
        raise MainIntegrationError("GitHub repository ID differs from the typed authorization")
    if (prior_binding.payload().get("schema") != "PASES_PR_BINDING_V4"
            or prior_binding.repository.casefold() != repository.casefold()
            or prior_binding.issue_number != issue_number
            or prior_binding.base_sha40 != frozen_base
            or prior_binding.execution_epoch_sha256 != execution_epoch.sha256
            or prior_binding.current_base_sha40 is not None
            or prior_binding.current_base_advance_sha256 is not None
            or prior_binding.main_integration_sha256 is not None
            or prior_binding.pr_number != marker["pr_number"]
            or prior_binding.pr_head_sha40 != marker["prior_pr_binding_head_sha40"]
            or prior_binding.sha256 != marker["prior_pr_binding_sha256"]):
        raise MainIntegrationError("prior PRBinding does not match the exact authorized V4 predecessor")
    try:
        if not is_ancestor(root, prior_binding.pr_head_sha40, marker["merge_pre_head_sha40"]):
            raise MainIntegrationError("prior PRBinding HEAD is not an ancestor of the authorized merge parent")
        if (commit_parents_sha40(root, marker["merge_head_sha40"])
                != tuple(marker["ordered_merge_parents_sha40"])):
            raise MainIntegrationError("authorized merge parent order differs from direct Git readback")
        if (marker["ordered_merge_parents_sha40"][0] != marker["merge_pre_head_sha40"]
                or marker["ordered_merge_parents_sha40"][1] != marker["new_effective_base_sha40"]
                or not is_ancestor(root, marker["merge_pre_head_sha40"], marker["merge_head_sha40"])
                or not is_ancestor(root, marker["new_effective_base_sha40"], marker["merge_head_sha40"])
                or not is_ancestor(root, frozen_base, marker["new_effective_base_sha40"])):
            raise MainIntegrationError("authorized main merge ancestry does not match the pinned A to B transition")
    except GitError as exc:
        raise MainIntegrationError(f"main-integration ancestry validation failed: {exc}") from exc
    if _tree_sha40(root, marker["merge_head_sha40"]) != marker["merge_tree_sha40"]:
        raise MainIntegrationError("authorized merge tree differs from direct Git readback")
    upstream = _path_set(root, frozen_base, marker["new_effective_base_sha40"])
    integrated = _path_set(root, marker["merge_pre_head_sha40"], marker["merge_head_sha40"])
    frozen_to_merge = _path_set(root, frozen_base, marker["merge_head_sha40"])
    current_base_to_merge = _path_set(root, marker["new_effective_base_sha40"], marker["merge_head_sha40"])
    for paths, count_key, digest_key in (
        (upstream, "upstream_paths_count", "upstream_paths_sha256"),
        (integrated, "integrated_result_paths_count", "integrated_result_paths_sha256"),
        (frozen_to_merge, "frozen_base_to_merge_paths_count", "frozen_base_to_merge_paths_sha256"),
        (current_base_to_merge, "current_pr_base_to_merge_paths_count", "current_pr_base_to_merge_paths_sha256"),
    ):
        if len(paths) != marker[count_key] or _path_digest(paths) != marker[digest_key]:
            raise MainIntegrationError(f"authorized {count_key} or path digest differs from Git readback")
    if (len(frozen_to_merge) + 5 != marker["expected_final_frozen_base_paths_count"]
            or len(current_base_to_merge) + 5 != marker["expected_final_pr_base_paths_count"]):
        raise MainIntegrationError("initial merge path counts do not match the approved five-new-path extension")
    try:
        live_base_sha = remote_branch_sha(root, base_ref)
        live_branch_sha = remote_branch_sha(root, execution_epoch.branch_ref)
    except GitError as exc:
        raise MainIntegrationError(f"main-integration remote ref readback failed: {exc}") from exc
    if (live_base_sha != marker["new_effective_base_sha40"]
            or live_branch_sha != head_sha40(root)
            or current_branch(root) != execution_epoch.branch_ref
            or not worktree_clean(root)):
        raise MainIntegrationError("main-integration requires exact clean local and remote branch/base refs")
    try:
        if not is_ancestor(root, marker["merge_head_sha40"], live_branch_sha):
            raise MainIntegrationError("authorized merge HEAD is not an ancestor of the current PR branch")
    except GitError as exc:
        raise MainIntegrationError(f"main-integration merge ancestry readback failed: {exc}") from exc
    allowlist = _authorized_edit_paths(verified_adc, marker)
    post_merge_paths = _path_set(root, marker["merge_head_sha40"], live_branch_sha)
    if not set(post_merge_paths).issubset(allowlist):
        raise MainIntegrationError("post-merge edits contain a path outside the exact ADC allowlist")
    for path in post_merge_paths:
        try:
            run_git(root, "cat-file", "-e", f"{live_branch_sha}:{path}")
        except GitError as exc:
            raise MainIntegrationError("post-merge changes include a deleted or renamed path") from exc
    final_frozen_paths = _path_set(root, frozen_base, live_branch_sha)
    final_pr_paths = _path_set(root, marker["new_effective_base_sha40"], live_branch_sha)
    if (len(final_frozen_paths) != marker["expected_final_frozen_base_paths_count"]
            or _path_digest(final_frozen_paths) != marker["expected_final_frozen_base_paths_sha256"]
            or len(final_pr_paths) != marker["expected_final_pr_base_paths_count"]
            or _path_digest(final_pr_paths) != marker["expected_final_pr_base_paths_sha256"]):
        raise MainIntegrationError("final frozen-base or effective-base path set differs from the approved exact subject")
    base, head = live_pr.get("base"), live_pr.get("head")
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    if (live_pr.get("number") != marker["pr_number"] or live_pr.get("id") != marker["pr_database_id"]
            or not isinstance(base, dict) or base.get("ref") != base_ref
            or base.get("sha") != marker["new_effective_base_sha40"]
            or not isinstance(head, dict) or head.get("ref") != execution_epoch.branch_ref
            or head.get("sha") != live_branch_sha
            or not isinstance(base_repo, dict) or base_repo.get("full_name", "").casefold() != repository.casefold()
            or not isinstance(head_repo, dict) or head_repo.get("full_name", "").casefold() != repository.casefold()):
        raise MainIntegrationError("live PR repository, base, branch, or HEAD differs from the authorization")
    try:
        if parse_issue_association(live_pr.get("body"), issue_number) != "deferred_close":
            raise MainIntegrationError("PR must retain its single deferred-close association")
    except IssueAssociationError as exc:
        raise MainIntegrationError(f"live PR Issue association is invalid: {exc}") from exc
    payload = {
        "adc_comment_id": verified_adc.pointer.comment_id,
        "adc_sha256": verified_adc.pointer.sha256,
        "base_ref": base_ref,
        "execution_epoch_id": execution_epoch.epoch_id,
        "execution_epoch_sha256": execution_epoch.sha256,
        "frozen_base_sha40": frozen_base,
        "integrated_result_paths": list(integrated),
        "integrated_result_paths_count": len(integrated),
        "integrated_result_paths_sha256": _path_digest(integrated),
        "issue_number": issue_number,
        "marker_sha256": marker_sha,
        "merge_head_sha40": marker["merge_head_sha40"],
        "merge_pre_head_sha40": marker["merge_pre_head_sha40"],
        "merge_tree_sha40": marker["merge_tree_sha40"],
        "new_effective_base_sha40": marker["new_effective_base_sha40"],
        "old_effective_base_sha40": marker["old_effective_base_sha40"],
        "ordered_merge_parents_sha40": marker["ordered_merge_parents_sha40"],
        "pr_database_id": marker["pr_database_id"],
        "pr_number": marker["pr_number"],
        "prior_pr_binding_head_sha40": prior_binding.pr_head_sha40,
        "prior_pr_binding_sha256": prior_binding.sha256,
        "repository_full_name": repository,
        "repository_id": repo_id,
        "schema": EVIDENCE_SCHEMA,
        "upstream_paths": list(upstream),
        "upstream_paths_count": len(upstream),
        "upstream_paths_sha256": _path_digest(upstream),
    }
    return payload, verified_adc, live_pr


def _pr_identity(pr: dict[str, Any]) -> tuple[Any, ...]:
    base, head = pr.get("base"), pr.get("head")
    if not isinstance(base, dict) or not isinstance(head, dict):
        return (pr.get("number"), pr.get("state"), pr.get("draft"), None, None, None, None, pr.get("body"))
    return (
        pr.get("number"), pr.get("id"), pr.get("state"), pr.get("draft"),
        base.get("ref"), base.get("sha"), head.get("ref"), head.get("sha"), pr.get("body"),
    )


def _evidence_from_payload(payload: dict[str, Any], *, comment_id: int | None = None
                           ) -> MainIntegrationEvidence:
    candidate = MainIntegrationEvidence.from_comment(
        EVIDENCE_PREFIX + _canonical(payload).decode("utf-8") + EVIDENCE_SUFFIX,
        comment_id=comment_id,
    )
    return candidate


def _find_binding_by_digest(root: Path, issue_number: int, digest: str) -> PRBinding:
    directory = Path(root) / ".p_ases" / "state" / str(issue_number)
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise MainIntegrationError("PRBinding history directory is unsafe")
    candidates = [directory / "pr-binding.json", *directory.glob("pr-binding-*.json")]
    matches: list[PRBinding] = []
    for path in candidates:
        if not path.exists():
            continue
        if path.is_symlink():
            raise MainIntegrationError("PRBinding history must not contain symbolic links")
        try:
            binding = read_pr_binding(path)
        except (CheckpointError, OSError) as exc:
            raise MainIntegrationError(f"PRBinding history contains an invalid record: {exc}") from exc
        if binding.sha256 == digest:
            matches.append(binding)
    if len(matches) != 1:
        raise MainIntegrationError("exact predecessor PRBinding is missing or duplicated")
    return matches[0]


def verify_main_integration_evidence(
    repository_root: Path,
    github: GitHub,
    *,
    repository: str,
    issue_number: int,
    execution_epoch: ExecutionEpochIdentity,
    pr_binding: PRBinding,
    current_pr: dict[str, Any] | None = None,
    allow_forward_binding_head: bool = False,
) -> MainIntegrationEvidence:
    """Read-only exact validator for the current ADC-authorized A-to-B transition."""
    root = Path(repository_root).resolve()
    evidence = _read_evidence_comment(github, issue_number)
    prior = _find_binding_by_digest(root, issue_number, evidence.prior_pr_binding_sha256)
    payload, verified_adc, live_pr = _build_expected_payload(
        root, github, repository, issue_number, execution_epoch, prior, current_pr,
    )
    if evidence.payload() != payload:
        raise MainIntegrationError("immutable main-integration evidence differs from current exact facts")
    if current_pr is not None and _pr_identity(current_pr) != _pr_identity(live_pr):
        raise MainIntegrationError("PR changed during main-integration evidence validation")
    current_head = head_sha40(root)
    live_head = live_pr.get("head", {}).get("sha") if isinstance(live_pr.get("head"), dict) else None
    if live_head != current_head:
        raise MainIntegrationError("live PR HEAD differs from the local exact current HEAD")
    try:
        if not is_ancestor(root, pr_binding.pr_head_sha40, current_head):
            raise MainIntegrationError("current PRBinding HEAD is not an ancestor of the exact current HEAD")
    except GitError as exc:
        raise MainIntegrationError(f"current PRBinding ancestry check failed: {exc}") from exc
    if not allow_forward_binding_head and pr_binding.pr_head_sha40 != current_head:
        raise MainIntegrationError("current PRBinding HEAD is not the exact current PR HEAD")
    if (pr_binding.repository.casefold() != repository.casefold()
            or pr_binding.issue_number != issue_number
            or pr_binding.pr_number != evidence.pr_number
            or pr_binding.adc_comment_id != verified_adc.pointer.comment_id
            or pr_binding.adc_sha256 != verified_adc.pointer.sha256
            or pr_binding.base_sha40 != evidence.frozen_base_sha40
            or pr_binding.current_base_sha40 != evidence.new_effective_base_sha40
            or pr_binding.current_base_advance_sha256 is not None
            or pr_binding.main_integration_sha256 != evidence.sha256
            or pr_binding.execution_epoch_sha256 != execution_epoch.sha256
            or pr_binding.branch_ref != evidence.branch_ref):
        raise MainIntegrationError("current PRBinding does not reference the exact main-integration evidence")
    return evidence


@dataclass(frozen=True)
class MainIntegrationWriteResult:
    evidence: MainIntegrationEvidence
    binding: PRBinding
    checkpoint_path: Path
    checkpoint_sha256: str
    reused_evidence: bool
    reused_binding: bool
    reused_checkpoint: bool


def _validate_preintegration_checkpoint(root: Path, issue_number: int,
                                       execution_epoch: ExecutionEpochIdentity,
                                       history: list[tuple[Path, PRBinding]]) -> tuple[Path, WorkCheckpoint]:
    from .work import latest_checkpoint

    previous = latest_checkpoint(root, issue_number)
    if previous is None:
        raise MainIntegrationError("main-integration requires the exact prior PR checkpoint before its first write")
    _path, checkpoint = previous
    if (checkpoint.completed_stage != "pr" or not checkpoint.worktree_clean
            or checkpoint.execution_epoch_sha256 != execution_epoch.sha256):
        raise MainIntegrationError("pre-integration checkpoint is not a clean PR checkpoint for the active epoch")
    artifacts = dict(checkpoint.artifact_digests)
    matches = [index for index, (_binding_path, binding) in enumerate(history)
               if binding.sha256 == artifacts.get("pr-binding")]
    if len(matches) != 1:
        raise MainIntegrationError("pre-integration checkpoint does not identify exactly one immutable PRBinding")
    index = matches[0]
    binding = history[index][1]
    expected = {"execution-epoch": execution_epoch.sha256, "pr-binding": binding.sha256}
    if binding.main_integration_sha256 is not None:
        expected["main-integration"] = binding.main_integration_sha256
    if (checkpoint.current_head_sha40 != binding.pr_head_sha40
            or artifacts != expected):
        raise MainIntegrationError("pre-integration checkpoint artifacts do not match the exact PRBinding")
    if index == len(history) - 1:
        return previous
    if (index != len(history) - 2 or len(history) != index + 2
            or history[-1][1].main_integration_sha256 is None
            or history[-1][1].current_base_sha40 is None
            or history[-1][1].base_sha40 != binding.base_sha40
            or history[-1][1].execution_epoch_sha256 != execution_epoch.sha256):
        raise MainIntegrationError("checkpoint and PRBinding history contain an unsupported partial integration")
    return previous


def ensure_main_integration(
    repository_root: Path,
    github: GitHub,
    *,
    repository: str,
    issue_number: int,
    execution_epoch: ExecutionEpochIdentity,
    current_pr: dict[str, Any],
) -> MainIntegrationWriteResult:
    """Create the exact evidence, PRBinding V5 and Checkpoint V3 once, in that order."""
    root = Path(repository_root).resolve()
    from .work import _pr_binding_version_path, latest_checkpoint, read_pr_binding_history

    try:
        history = read_pr_binding_history(root, issue_number, github=github)
    except (CheckpointError, GitError, GitHubError, OSError, ValueError) as exc:
        raise MainIntegrationError(f"PRBinding history readback failed: {exc}") from exc
    if not history:
        raise MainIntegrationError("main-integration requires the immutable prior PRBinding history")
    _validate_preintegration_checkpoint(root, issue_number, execution_epoch, history)
    latest = history[-1][1]
    if latest.main_integration_sha256 is not None:
        evidence = verify_main_integration_evidence(
            root, github, repository=repository, issue_number=issue_number,
            execution_epoch=execution_epoch, pr_binding=latest, current_pr=current_pr,
            allow_forward_binding_head=True,
        )
        prior = _find_binding_by_digest(root, issue_number, evidence.prior_pr_binding_sha256)
        payload, _verified, _live_pr = _build_expected_payload(
            root, github, repository, issue_number, execution_epoch, prior, current_pr,
            require_writer_phase=True,
        )
        if payload != evidence.payload():
            raise MainIntegrationError("existing integration evidence is stale for the current writer subject")
        reused_evidence = True
    else:
        payload, _verified, live_pr = _build_expected_payload(
            root, github, repository, issue_number, execution_epoch, latest, current_pr,
            require_writer_phase=True,
        )
        marker, _marker_sha = _auth_marker(verify_adc(github, issue_number))
        if (marker["predecessor_adc_comment_id"] != latest.adc_comment_id
                or marker["predecessor_adc_sha256"] != latest.adc_sha256
                or marker["predecessor_adc_byte_length"] <= 0):
            raise MainIntegrationError("current ADC predecessor does not match the immutable PRBinding generation")
        if _comment_candidates(github, issue_number):
            evidence = _read_evidence_comment(github, issue_number)
            if evidence.payload() != payload:
                raise MainIntegrationError("existing main-integration evidence conflicts with this exact operation")
            reused_evidence = True
        else:
            candidate = _evidence_from_payload(payload)
            body = candidate.to_comment()
            try:
                created = github.create_issue_comment(issue_number, body)
            except GitHubError as exc:
                matches = _comment_candidates(github, issue_number)
                if len(matches) != 1:
                    raise MainIntegrationError(
                        f"main-integration evidence POST was ambiguous and exact recovery found {len(matches)} records"
                    ) from exc
                recovered_body, _count = _direct_list_direct(github, issue_number, matches[0]["id"], matches[0])
                evidence = MainIntegrationEvidence.from_comment(
                    recovered_body, comment_id=matches[0]["id"],
                )
                if evidence.payload() != payload:
                    raise MainIntegrationError("ambiguous evidence POST recovery found a different subject") from exc
                reused_evidence = True
            else:
                comment_id = created.get("id") if isinstance(created, dict) else None
                if type(comment_id) is not int or comment_id < 1:
                    raise MainIntegrationError("main-integration evidence POST returned no valid comment ID")
                body_readback, _count = _direct_list_direct(github, issue_number, comment_id)
                evidence = MainIntegrationEvidence.from_comment(body_readback, comment_id=comment_id)
                if evidence.payload() != payload:
                    raise MainIntegrationError("created main-integration evidence differs from its exact subject")
                reused_evidence = False
        if _pr_identity(live_pr) != _pr_identity(github.pull_request(latest.pr_number)):
            raise MainIntegrationError("PR changed after main-integration evidence publication")
    if evidence.repository_full_name.casefold() != repository.casefold():
        raise MainIntegrationError("main-integration evidence belongs to another repository")
    expected_binding = PRBinding(
        repository=repository, issue_number=issue_number,
        adc_comment_id=evidence.adc_comment_id, adc_sha256=evidence.adc_sha256,
        base_sha40=evidence.frozen_base_sha40, branch_ref=evidence.branch_ref,
        pr_number=evidence.pr_number, pr_head_sha40=head_sha40(root),
        current_base_sha40=evidence.new_effective_base_sha40,
        execution_epoch_sha256=execution_epoch.sha256,
        main_integration_sha256=evidence.sha256,
    ).validate()
    if latest != expected_binding:
        if (latest.repository.casefold() != repository.casefold()
                or latest.issue_number != issue_number or latest.pr_number != expected_binding.pr_number
                or latest.base_sha40 != expected_binding.base_sha40
                or latest.branch_ref != expected_binding.branch_ref
                or latest.execution_epoch_sha256 != execution_epoch.sha256
                or (latest.main_integration_sha256 is None
                    and (latest.sha256 != evidence.prior_pr_binding_sha256
                         or latest.pr_head_sha40 != evidence.prior_pr_binding_head_sha40))
                or (latest.main_integration_sha256 is not None
                    and latest.main_integration_sha256 != evidence.sha256)
                or not is_ancestor(root, latest.pr_head_sha40, expected_binding.pr_head_sha40)):
            raise MainIntegrationError("current PRBinding cannot advance to the exact V5 subject")
    reused_binding = latest == expected_binding
    if not reused_binding:
        prior_for_evidence = _find_binding_by_digest(root, issue_number, evidence.prior_pr_binding_sha256)
        before_binding, _adc, _pr = _build_expected_payload(
            root, github, repository, issue_number, execution_epoch, prior_for_evidence, current_pr,
            require_writer_phase=True,
        )
        if before_binding != evidence.payload():
            raise MainIntegrationError("main-integration subject changed before PRBinding V5 write")
        binding_path = _pr_binding_version_path(root, issue_number, len(history) + 1)
        try:
            write_pr_binding(binding_path, expected_binding)
            binding_readback = read_pr_binding(binding_path)
        except (CheckpointError, OSError) as exc:
            raise MainIntegrationError(f"PRBinding V5 write/readback failed: {exc}") from exc
        if binding_readback != expected_binding:
            raise MainIntegrationError("PRBinding V5 direct readback differs from the requested immutable record")
        latest = binding_readback
    else:
        binding_readback = latest
    after_binding = verify_main_integration_evidence(
        root, github, repository=repository, issue_number=issue_number,
        execution_epoch=execution_epoch, pr_binding=binding_readback, current_pr=current_pr,
    )
    if after_binding != evidence:
        raise MainIntegrationError("main-integration evidence changed after PRBinding V5 readback")
    artifacts = tuple(sorted((
        ("execution-epoch", execution_epoch.sha256),
        ("main-integration", evidence.sha256),
        ("pr-binding", binding_readback.sha256),
    )))
    previous = latest_checkpoint(root, issue_number)
    candidate_step = 1 if previous is None else previous[1].step
    checkpoint = WorkCheckpoint(
        None, expected_binding.pr_head_sha40, True, "pr", artifacts, candidate_step,
        execution_epoch_sha256=execution_epoch.sha256,
    ).validate()
    reused_checkpoint = previous is not None and previous[1] == checkpoint
    if not reused_checkpoint:
        step = 1 if previous is None else previous[1].step + 1
        checkpoint = WorkCheckpoint(
            None, expected_binding.pr_head_sha40, True, "pr", artifacts, step,
            execution_epoch_sha256=execution_epoch.sha256,
        ).validate()
        path = checkpoint_path(root, issue_number, step)
        try:
            write_checkpoint(path, checkpoint)
            checkpoint_readback = read_checkpoint(path)
        except (CheckpointError, OSError) as exc:
            raise MainIntegrationError(f"WorkCheckpoint V3 write/readback failed: {exc}") from exc
        if checkpoint_readback != checkpoint:
            raise MainIntegrationError("WorkCheckpoint V3 readback differs from the exact integration binding")
        reused_checkpoint = False
    else:
        path, checkpoint_readback = previous
    validated = verify_main_integration_evidence(
        root, github, repository=repository, issue_number=issue_number,
        execution_epoch=execution_epoch, pr_binding=binding_readback, current_pr=current_pr,
    )
    if validated != evidence:
        raise MainIntegrationError("main-integration final readback changed")
    return MainIntegrationWriteResult(
        evidence, binding_readback, path, checkpoint_readback.sha256,
        reused_evidence, reused_binding, reused_checkpoint,
    )


def _comment_candidates(github: GitHub, issue_number: int) -> tuple[dict[str, Any], ...]:
    _issue, rows = _list_comments(github, issue_number)
    return tuple(row for row in rows
                 if isinstance(row.get("body"), str) and row["body"].startswith(EVIDENCE_PREFIX))
