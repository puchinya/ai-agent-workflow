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
    is_ancestor, run_git, verify_remote_repository, worktree_clean,
)
from .github import GitHub, GitHubError
from .issue_association import IssueAssociationError, parse_issue_association
from .phases import Attention, IssueKind, Phase, PhaseError, parse_attention_labels, parse_phase_labels
from .verification_reads import shared_remote_branch_sha as remote_branch_sha, verified_reads


class MainIntegrationError(ValueError):
    pass


SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
EVIDENCE_SCHEMA_V1 = "PASES_MAIN_INTEGRATION_EVIDENCE_V1"
EVIDENCE_SCHEMA = "PASES_MAIN_INTEGRATION_EVIDENCE_V2"
AUTH_SCHEMA_V1 = "PASES_MAIN_INTEGRATION_AUTH_V1"
AUTH_SCHEMA = "PASES_MAIN_INTEGRATION_AUTH_V3"
CONTINUATION_SCHEMA = "PASES_MAIN_INTEGRATION_CONTINUATION_AUTH_V1"
EVIDENCE_PREFIX_V1 = f"<!-- {EVIDENCE_SCHEMA_V1}\n"
EVIDENCE_PREFIX = f"<!-- {EVIDENCE_SCHEMA}\n"
EVIDENCE_SUFFIX = "\n-->"
CONTINUATION_FIELDS = {
    "authorized_edit_paths_count", "authorized_edit_paths_sha256", "base_ref",
    "effective_base_sha40", "execution_epoch_id", "execution_epoch_sha256",
    "historical_auth_marker_sha256", "historical_operation_id", "issue_number",
    "main_integration_comment_id", "main_integration_sha256",
    "observed_descendant_paths_count", "observed_descendant_paths_sha256",
    "observed_pr_head_sha40", "operation", "operation_id", "path_policy",
    "pr_association", "pr_database_id", "pr_number", "predecessor_adc_byte_length",
    "predecessor_adc_comment_id", "predecessor_adc_sha256",
    "predecessor_binding_head_sha40", "predecessor_binding_sha256",
    "repository_full_name", "repository_id", "schema",
}
AUTH_FIELDS_V1 = {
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
AUTH_FIELDS = {
    "authorized_edit_paths_count", "authorized_edit_paths_sha256", "authorized_path_policy",
    "authorized_start_pr_head_sha40", "base_ref", "binding_schema", "branch_ref",
    "current_pr_base_to_merge_paths_count", "current_pr_base_to_merge_paths_sha256",
    "descendant_commit_policy", "evidence_schema", "execution_epoch_id", "execution_epoch_sha256",
    "expected_final_frozen_base_paths_count", "expected_final_frozen_base_paths_sha256",
    "expected_final_pr_base_paths_count", "expected_final_pr_base_paths_sha256", "frozen_base_sha40",
    "frozen_base_to_merge_paths_count", "frozen_base_to_merge_paths_sha256",
    "integrated_result_paths_count", "integrated_result_paths_sha256", "issue_number",
    "merge_head_sha40", "merge_pre_head_sha40", "merge_tree_sha40", "new_effective_base_sha40",
    "old_effective_base_sha40", "operation_id", "ordered_merge_parents_sha40", "pr_association",
    "pr_database_id", "pr_number", "predecessor_adc_byte_length", "predecessor_adc_comment_id",
    "predecessor_adc_sha256", "predecessor_main_integration_comment_id",
    "predecessor_main_integration_sha256", "prior_pr_binding_head_sha40", "prior_pr_binding_sha256",
    "repository_full_name", "repository_id", "schema", "upstream_paths_count", "upstream_paths_sha256",
}
EVIDENCE_FIELDS_V1 = {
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
EVIDENCE_FIELDS = EVIDENCE_FIELDS_V1 | {
    "operation_id", "predecessor_main_integration_comment_id", "predecessor_main_integration_sha256",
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


def _post_start_path_set(root: Path, base: str, head: str) -> tuple[str, ...]:
    try:
        output = run_git(
            root, "diff", "--name-status", "--no-renames", "--diff-filter=ACDMRTUXB",
            base, head, "--",
        )
    except GitError as exc:
        raise MainIntegrationError(f"main-integration Git path readback failed: {exc}") from exc
    paths: list[str] = []
    for row in output.splitlines():
        fields = row.split("\t", 1)
        if len(fields) != 2 or fields[0] not in {"A", "M", "T", "D"} or not fields[1]:
            raise MainIntegrationError("main-integration Git name-status readback is malformed")
        if fields[0] == "D":
            raise MainIntegrationError("post-merge changes include a deleted or renamed path")
        paths.append(fields[1])
    result = tuple(sorted(set(paths)))
    if any(not path or path.startswith("/") for path in result):
        raise MainIntegrationError("main-integration path set contains an invalid path")
    return result


def _first_parent_descendant_paths(root: Path, base: str, head: str
                                   ) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return first-parent commits and every changed path, rejecting deletes/renames."""
    try:
        if not is_ancestor(root, base, head):
            raise MainIntegrationError("continuation HEAD is not a descendant of the predecessor Binding HEAD")
        commits = tuple(run_git(
            root, "rev-list", "--first-parent", "--reverse", f"{base}..{head}",
        ).splitlines())
        parent = base
        paths: set[str] = set()
        for commit in commits:
            parents = commit_parents_sha40(root, commit)
            if not parents or parents[0] != parent:
                raise MainIntegrationError("continuation commits do not follow the exact first-parent chain")
            output = run_git(
                root, "diff", "--name-status", "--no-renames", "--diff-filter=ACDMRTUXB",
                parent, commit, "--",
            )
            for row in output.splitlines():
                fields = row.split("\t", 1)
                if len(fields) != 2 or fields[0] not in {"A", "M", "T"} or not fields[1]:
                    raise MainIntegrationError("continuation includes a deleted, renamed, or malformed path")
                path = fields[1]
                if path.startswith("/") or "\\" in path or any(
                    part in {"", ".", ".."} for part in path.split("/")
                ):
                    raise MainIntegrationError("continuation path set contains an invalid path")
                paths.add(path)
            parent = commit
        if parent != head:
            raise MainIntegrationError("first-parent descendants do not reach the exact current HEAD")
    except GitError as exc:
        raise MainIntegrationError(f"continuation first-parent path readback failed: {exc}") from exc
    return commits, tuple(sorted(paths))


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
    marker, digest = _auth_marker_any(verified, allow_legacy=False)
    return marker, digest


def _auth_marker_any(verified: VerifiedADC, *, allow_legacy: bool = True) -> tuple[dict[str, Any], str]:
    try:
        text = verified.contract.content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise MainIntegrationError("current ADC is not valid UTF-8") from exc
    schemas = (AUTH_SCHEMA, AUTH_SCHEMA_V1) if allow_legacy else (AUTH_SCHEMA,)
    marker_rows = []
    for schema in schemas:
        marker_rows.extend((schema, row) for row in re.finditer(
            rf"(?ms)^<!-- {re.escape(schema)}\n(.*?)\n-->[ \t]*$", text,
        ))
    rows = marker_rows
    if len(rows) != 1:
        raise MainIntegrationError("ADC generation must contain exactly one main-integration authorization marker")
    schema, match = rows[0]
    raw = match.group(1).encode("utf-8")
    try:
        marker = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MainIntegrationError("main-integration authorization marker is not valid JSON") from exc
    expected = AUTH_FIELDS if schema == AUTH_SCHEMA else AUTH_FIELDS_V1
    if not isinstance(marker, dict) or set(marker) != expected or marker.get("schema") != schema:
        raise MainIntegrationError("main-integration authorization marker has unknown or missing fields")
    canonical = _canonical(marker)
    if canonical != raw:
        raise MainIntegrationError("main-integration authorization marker is not canonical JSON")
    if schema == AUTH_SCHEMA:
        _validate_marker_types(marker)
    else:
        for name in ("repository_full_name", "base_ref", "branch_ref", "execution_epoch_id"):
            if not isinstance(marker.get(name), str) or not marker[name].strip():
                raise MainIntegrationError(f"historical authorization {name} is missing")
        for name in ("execution_epoch_sha256", "prior_pr_binding_sha256", "predecessor_adc_sha256",
                     "authorized_edit_paths_sha256"):
            _digest(marker.get(name), f"historical authorization {name}")
        for name in ("frozen_base_sha40", "old_effective_base_sha40", "new_effective_base_sha40",
                     "prior_pr_binding_head_sha40", "merge_pre_head_sha40", "merge_head_sha40",
                     "merge_tree_sha40"):
            _digest(marker.get(name), f"historical authorization {name}", SHA40)
    return marker, hashlib.sha256(canonical).hexdigest()


def _continuation_marker(verified: VerifiedADC, *, required: bool = False
                         ) -> tuple[dict[str, Any], str] | None:
    try:
        text = verified.contract.content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise MainIntegrationError("current ADC is not valid UTF-8") from exc
    token = f"<!-- {CONTINUATION_SCHEMA}"
    rows = list(re.finditer(
        rf"(?ms)^<!-- {re.escape(CONTINUATION_SCHEMA)}\n(.*?)\n-->[ \t]*$", text,
    ))
    if token not in text:
        if required:
            raise MainIntegrationError("current ADC has no main-integration continuation authorization marker")
        return None
    if len(rows) != 1 or text.count(token) != 1:
        raise MainIntegrationError("ADC generation must contain exactly one continuation authorization marker")
    raw = rows[0].group(1).encode("utf-8")
    try:
        marker = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MainIntegrationError("main-integration continuation marker is not valid JSON") from exc
    if (not isinstance(marker, dict) or set(marker) != CONTINUATION_FIELDS
            or marker.get("schema") != CONTINUATION_SCHEMA):
        raise MainIntegrationError("main-integration continuation marker has unknown or missing fields")
    canonical = _canonical(marker)
    if canonical != raw:
        raise MainIntegrationError("main-integration continuation marker is not canonical JSON")
    for name in (
        "authorized_edit_paths_sha256", "execution_epoch_sha256", "historical_auth_marker_sha256",
        "historical_operation_id", "main_integration_sha256", "observed_descendant_paths_sha256",
        "predecessor_adc_sha256", "predecessor_binding_sha256",
    ):
        _digest(marker.get(name), f"continuation authorization {name}")
    for name in ("effective_base_sha40", "observed_pr_head_sha40", "predecessor_binding_head_sha40"):
        _digest(marker.get(name), f"continuation authorization {name}", SHA40)
    for name in (
        "authorized_edit_paths_count", "issue_number", "main_integration_comment_id",
        "observed_descendant_paths_count", "pr_database_id", "pr_number",
        "predecessor_adc_byte_length", "predecessor_adc_comment_id", "repository_id",
    ):
        _positive(marker.get(name), f"continuation authorization {name}")
    for name in ("base_ref", "execution_epoch_id", "repository_full_name"):
        if not isinstance(marker.get(name), str) or not marker[name].strip():
            raise MainIntegrationError(f"continuation authorization {name} is missing")
    if (marker.get("operation") != "CURRENT_ADC_BINDING_CONTINUATION"
            or marker.get("path_policy")
            != "first_parent_from_predecessor_binding; changed_paths_subset_current_adc_allowlist; no_rename_or_delete"):
        raise MainIntegrationError("continuation authorization operation or path policy is unsupported")
    association = marker.get("pr_association")
    if (not isinstance(association, dict)
            or set(association) != {"closing_references_count", "deferred_close", "standalone_refs_count"}
            or type(association.get("closing_references_count")) is not int
            or association["closing_references_count"] != 0
            or type(association.get("standalone_refs_count")) is not int
            or association["standalone_refs_count"] != 1
            or association.get("deferred_close") != "Refs #" + str(marker["issue_number"])):
        raise MainIntegrationError("continuation authorization PR association shape is invalid")
    operation_input = dict(marker)
    operation_id = operation_input.pop("operation_id")
    expected_operation_id = hashlib.sha256(
        CONTINUATION_SCHEMA.encode("ascii") + b"\0" + _canonical(operation_input)
    ).hexdigest()
    if operation_id != expected_operation_id:
        raise MainIntegrationError("continuation authorization operation ID differs from its canonical subject")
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
        "authorized_start_pr_head_sha40",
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
    if not isinstance(marker.get("operation_id"), str) or SHA256.fullmatch(marker["operation_id"]) is None:
        raise MainIntegrationError("authorization operation ID is malformed")
    if ((marker["predecessor_main_integration_comment_id"] is None)
            != (marker["predecessor_main_integration_sha256"] is None)):
        raise MainIntegrationError("authorization predecessor main-integration evidence is incomplete")
    if marker["predecessor_main_integration_comment_id"] is not None:
        _positive(marker["predecessor_main_integration_comment_id"],
                  "authorization predecessor main-integration Comment ID")
        _digest(marker["predecessor_main_integration_sha256"],
                "authorization predecessor main-integration evidence digest")
    if (marker.get("authorized_path_policy") != "changed_paths_subset_exact_adc_allowlist; no_rename_or_delete"
            or marker.get("descendant_commit_policy") != "first_parent_chain_from_authorized_start_only"
            or marker.get("binding_schema") != "PASES_PR_BINDING_V6"
            or marker.get("evidence_schema") != EVIDENCE_SCHEMA):
        raise MainIntegrationError("authorization schema policies differ from the current operation contract")
    for name in ("repository_full_name", "base_ref", "branch_ref", "execution_epoch_id"):
        if not isinstance(marker[name], str) or not marker[name].strip():
            raise MainIntegrationError(f"authorization {name} is missing")
    _digest(marker["execution_epoch_sha256"], "authorization execution epoch digest")
    if marker["old_effective_base_sha40"] == marker["new_effective_base_sha40"]:
        raise MainIntegrationError("authorization does not advance the effective base")
    has_predecessor = marker["predecessor_main_integration_comment_id"] is not None
    if not has_predecessor:
        if marker["old_effective_base_sha40"] != marker["frozen_base_sha40"]:
            raise MainIntegrationError("first main integration must start at the frozen effective base")
    elif (marker["old_effective_base_sha40"] == marker["frozen_base_sha40"]
          or marker["authorized_start_pr_head_sha40"] != marker["prior_pr_binding_head_sha40"]):
        raise MainIntegrationError("successor integration must advance its prior effective base and Binding HEAD")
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
    operation_id: str | None = None
    predecessor_main_integration_comment_id: int | None = None
    predecessor_main_integration_sha256: str | None = None
    schema: str = EVIDENCE_SCHEMA

    def validate(self) -> "MainIntegrationEvidence":
        if self.schema not in {EVIDENCE_SCHEMA_V1, EVIDENCE_SCHEMA}:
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
        if self.schema == EVIDENCE_SCHEMA:
            if not isinstance(self.operation_id, str):
                raise MainIntegrationError("main-integration operation ID is missing")
            _digest(self.operation_id, "main-integration operation ID")
            if ((self.predecessor_main_integration_comment_id is None)
                    != (self.predecessor_main_integration_sha256 is None)):
                raise MainIntegrationError("predecessor main-integration evidence reference is incomplete")
            if self.predecessor_main_integration_comment_id is not None:
                _positive(self.predecessor_main_integration_comment_id,
                          "predecessor main-integration evidence Comment ID")
                _digest(self.predecessor_main_integration_sha256,
                        "predecessor main-integration evidence digest")
        elif (self.operation_id is not None or self.predecessor_main_integration_comment_id is not None
              or self.predecessor_main_integration_sha256 is not None):
            raise MainIntegrationError("V1 historical evidence cannot carry V2 operation fields")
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
        if self.old_effective_base_sha40 == self.new_effective_base_sha40:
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
        value = {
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
        if self.schema == EVIDENCE_SCHEMA:
            value.update({
                "operation_id": self.operation_id,
                "predecessor_main_integration_comment_id": self.predecessor_main_integration_comment_id,
                "predecessor_main_integration_sha256": self.predecessor_main_integration_sha256,
            })
        return value

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.payload())).hexdigest()

    def to_comment(self) -> str:
        prefix = EVIDENCE_PREFIX if self.schema == EVIDENCE_SCHEMA else EVIDENCE_PREFIX_V1
        return prefix + _canonical(self.payload()).decode("utf-8") + EVIDENCE_SUFFIX

    @classmethod
    def from_comment(cls, body: str, *, comment_id: int | None = None) -> "MainIntegrationEvidence":
        lines = body.split("\n") if isinstance(body, str) else []
        schema = lines[0][5:] if len(lines) == 3 and lines[0].startswith("<!-- ") else None
        if (len(lines) != 3 or schema not in {EVIDENCE_SCHEMA_V1, EVIDENCE_SCHEMA}
                or lines[2] != "-->"):
            raise MainIntegrationError("main-integration evidence comment framing is invalid")
        raw = lines[1].encode("utf-8")
        try:
            value = json.loads(lines[1], object_pairs_hook=_unique_pairs)
        except json.JSONDecodeError as exc:
            raise MainIntegrationError("main-integration evidence JSON is invalid") from exc
        expected_fields = EVIDENCE_FIELDS if schema == EVIDENCE_SCHEMA else EVIDENCE_FIELDS_V1
        if not isinstance(value, dict) or set(value) != expected_fields:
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
            marker_sha256=value["marker_sha256"], comment_id=comment_id,
            operation_id=value.get("operation_id"),
            predecessor_main_integration_comment_id=value.get("predecessor_main_integration_comment_id"),
            predecessor_main_integration_sha256=value.get("predecessor_main_integration_sha256"),
            schema=value["schema"],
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


def _direct_list_direct_record(github: GitHub, issue_number: int, comment_id: int,
                               listed_first: dict[str, Any] | None = None
                               ) -> tuple[dict[str, Any], int]:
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
    return after, issue.get("comments")


def _direct_list_direct(github: GitHub, issue_number: int, comment_id: int,
                        listed_first: dict[str, Any] | None = None) -> tuple[str, int]:
    row, count = _direct_list_direct_record(github, issue_number, comment_id, listed_first)
    body = row.get("body")
    if not isinstance(body, str):
        raise MainIntegrationError("main-integration comment body is malformed")
    return body, count


def _matching_evidence_comments(github: GitHub, issue_number: int) -> tuple[dict[str, Any], ...]:
    _issue, rows = _list_comments(github, issue_number)
    return tuple(row for row in rows
                 if isinstance(row.get("body"), str)
                 and row["body"].startswith((EVIDENCE_PREFIX_V1, EVIDENCE_PREFIX)))


def _read_evidence_comment(github: GitHub, issue_number: int,
                           comment_id: int | None = None,
                           expected_sha256: str | None = None) -> MainIntegrationEvidence:
    matches = _matching_evidence_comments(github, issue_number)
    selected = [row for row in matches if row.get("id") == comment_id] if comment_id is not None else matches
    candidates: list[tuple[dict[str, Any], MainIntegrationEvidence]] = []
    for row in selected:
        body = row.get("body")
        if not isinstance(body, str):
            raise MainIntegrationError("main-integration evidence body is malformed")
        evidence = MainIntegrationEvidence.from_comment(body, comment_id=row.get("id"))
        if expected_sha256 is None or evidence.sha256 == expected_sha256:
            candidates.append((row, evidence))
    if len(candidates) != 1:
        raise MainIntegrationError("PRBinding does not identify exactly one main-integration evidence comment")
    row, candidate = candidates[0]
    body, _count = _direct_list_direct(github, issue_number, row["id"], row)
    readback = MainIntegrationEvidence.from_comment(body, comment_id=row["id"])
    if readback.sha256 != candidate.sha256:
        raise MainIntegrationError("main-integration evidence changed after digest selection")
    return readback


def _read_evidence_for_operation(github: GitHub, issue_number: int,
                                 operation_id: str) -> MainIntegrationEvidence | None:
    matches: list[tuple[dict[str, Any], MainIntegrationEvidence]] = []
    for row in _matching_evidence_comments(github, issue_number):
        body = row.get("body")
        if not isinstance(body, str):
            raise MainIntegrationError("main-integration evidence body is malformed")
        candidate = MainIntegrationEvidence.from_comment(body, comment_id=row.get("id"))
        if candidate.schema == EVIDENCE_SCHEMA and candidate.operation_id == operation_id:
            matches.append((row, candidate))
    if len(matches) > 1:
        raise MainIntegrationError("main-integration operation has duplicate evidence comments")
    if not matches:
        return None
    row, candidate = matches[0]
    return _read_evidence_comment(
        github, issue_number, row["id"], candidate.sha256,
    )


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


def _reject_active_user_review_session(root: Path, repository: str,
                                       issue_number: int, pr_number: int,
                                       pr_head_sha40: str) -> None:
    """Reject a persisted review session for the exact PR HEAD before writer-side reads proceed."""
    from .user_review import UserReviewError, read_review_session

    issue_directory = Path(root) / ".p_ases" / "user-review" / str(issue_number)
    if issue_directory.is_symlink():
        raise MainIntegrationError("User Review session history path is a symlink")
    if not issue_directory.exists():
        return
    if not issue_directory.is_dir():
        raise MainIntegrationError("User Review session history path is not a directory")
    try:
        subject_directories = sorted(issue_directory.iterdir())
    except OSError as exc:
        raise MainIntegrationError("User Review session history cannot be enumerated") from exc
    for subject_directory in subject_directories:
        if subject_directory.is_symlink() or not subject_directory.is_dir():
            raise MainIntegrationError("User Review session history contains an unsafe subject path")
        session_path = subject_directory / "session.json"
        if not session_path.exists():
            continue
        try:
            session = read_review_session(session_path)
        except (UserReviewError, OSError) as exc:
            raise MainIntegrationError(f"User Review session history is invalid: {exc}") from exc
        subject = session.subject.verification_subject
        if (subject.repository.casefold() == repository.casefold()
                and subject.issue_number == issue_number
                and subject.pr_number == pr_number
                and subject.pr_head_sha40 == pr_head_sha40):
            raise MainIntegrationError(
                "an active User Review session already exists for the exact PR HEAD"
            )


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
    if verified_adc.pointer.state != "approved":
        raise MainIntegrationError("main-integration requires the current approved ADC")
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
    if require_writer_phase:
        _reject_active_user_review_session(
            root, repository, issue_number, prior_binding.pr_number,
            live_pr.get("head", {}).get("sha") if isinstance(live_pr.get("head"), dict) else "",
        )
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
    predecessor_evidence: MainIntegrationEvidence | None = None
    if marker["predecessor_main_integration_comment_id"] is not None:
        predecessor_evidence = _read_evidence_comment(
            github, issue_number, marker["predecessor_main_integration_comment_id"],
            marker["predecessor_main_integration_sha256"],
        )
        try:
            historical = validate_main_integration_history(
                root, github, repository=repository, issue_number=issue_number,
                execution_epoch=execution_epoch, pr_binding=prior_binding,
            )
        except MainIntegrationError as exc:
            raise MainIntegrationError(f"prior main-integration evidence is invalid: {exc}") from exc
        if historical.sha256 != predecessor_evidence.sha256:
            raise MainIntegrationError("prior PRBinding and ADC name different predecessor integration evidence")
        if (marker["predecessor_adc_comment_id"] != predecessor_evidence.adc_comment_id
                or marker["predecessor_adc_sha256"] != predecessor_evidence.adc_sha256):
            raise MainIntegrationError("current ADC predecessor reference differs from its predecessor evidence")
        old_effective_base = predecessor_evidence.new_effective_base_sha40
        if (prior_binding.payload().get("schema") != "PASES_PR_BINDING_V6"
                or prior_binding.current_base_sha40 != old_effective_base
                or prior_binding.main_integration_comment_id != predecessor_evidence.comment_id
                or prior_binding.main_integration_sha256 != predecessor_evidence.sha256):
            raise MainIntegrationError("successor integration does not directly follow the exact V6 Binding")
    else:
        old_effective_base = frozen_base
    repo_id = metadata.get("id")
    if (metadata.get("full_name", "").casefold() != repository.casefold()
            or repo_id != marker["repository_id"]):
        raise MainIntegrationError("GitHub repository ID differs from the typed authorization")
    prior_schema = prior_binding.payload().get("schema")
    if ((prior_schema != "PASES_PR_BINDING_V4" if predecessor_evidence is None
         else prior_schema != "PASES_PR_BINDING_V6")
            or prior_binding.repository.casefold() != repository.casefold()
            or prior_binding.issue_number != issue_number
            or prior_binding.base_sha40 != frozen_base
            or prior_binding.execution_epoch_sha256 != execution_epoch.sha256
            or (predecessor_evidence is None and prior_binding.current_base_sha40 is not None)
            or (predecessor_evidence is not None and prior_binding.current_base_sha40 != old_effective_base)
            or prior_binding.current_base_advance_sha256 is not None
            or (predecessor_evidence is None and prior_binding.main_integration_sha256 is not None)
            or (predecessor_evidence is not None
                and prior_binding.main_integration_sha256 != predecessor_evidence.sha256)
            or prior_binding.pr_number != marker["pr_number"]
            or prior_binding.pr_head_sha40 != marker["prior_pr_binding_head_sha40"]
            or prior_binding.sha256 != marker["prior_pr_binding_sha256"]):
        raise MainIntegrationError("prior PRBinding does not match the exact authorized integration predecessor")
    if marker["old_effective_base_sha40"] != old_effective_base:
        raise MainIntegrationError("current ADC old effective base differs from its exact predecessor proof")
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
                or not is_ancestor(root, old_effective_base, marker["new_effective_base_sha40"])):
            raise MainIntegrationError("authorized main merge ancestry does not match the pinned effective-base edge")
        if predecessor_evidence is None:
            if not is_ancestor(root, marker["merge_head_sha40"], marker["authorized_start_pr_head_sha40"]):
                raise MainIntegrationError("first integration start HEAD must descend from the authorized A-to-B merge")
        elif marker["authorized_start_pr_head_sha40"] != prior_binding.pr_head_sha40:
            raise MainIntegrationError("successor integration start HEAD differs from its exact prior Binding")
    except GitError as exc:
        raise MainIntegrationError(f"main-integration ancestry validation failed: {exc}") from exc
    if _tree_sha40(root, marker["merge_head_sha40"]) != marker["merge_tree_sha40"]:
        raise MainIntegrationError("authorized merge tree differs from direct Git readback")
    upstream = _path_set(root, old_effective_base, marker["new_effective_base_sha40"])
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
    authorized_start = marker["authorized_start_pr_head_sha40"]
    try:
        if not is_ancestor(root, authorized_start, live_branch_sha):
            raise MainIntegrationError("current PR HEAD is not a descendant of the exact authorized starting HEAD")
        descendants = run_git(root, "rev-list", "--first-parent", f"{authorized_start}..{live_branch_sha}").splitlines()
        parent = authorized_start
        merge_seen = False
        for commit in reversed(descendants):
            parents = commit_parents_sha40(root, commit)
            if commit == marker["merge_head_sha40"]:
                if merge_seen or parents != tuple(marker["ordered_merge_parents_sha40"]):
                    raise MainIntegrationError("authorized merge commit has unexpected first-parent position or parents")
                merge_seen = True
            elif parents != (parent,):
                raise MainIntegrationError("post-authorization commits must form a single first-parent chain")
            parent = commit
        if parent != live_branch_sha:
            raise MainIntegrationError("authorized descendant chain does not reach the live PR HEAD")
        if (not merge_seen and not is_ancestor(root, marker["merge_head_sha40"], authorized_start)):
            raise MainIntegrationError("authorized merge is neither in the descendant chain nor before its start HEAD")
    except GitError as exc:
        raise MainIntegrationError(f"authorized descendant chain readback failed: {exc}") from exc
    post_start_paths = _post_start_path_set(root, authorized_start, live_branch_sha)
    if not set(post_start_paths).issubset(allowlist):
        raise MainIntegrationError("post-authorization edits contain a path outside the exact ADC allowlist")
    for path in post_start_paths:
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
        "branch_ref": execution_epoch.branch_ref,
        "execution_epoch_id": execution_epoch.epoch_id,
        "execution_epoch_sha256": execution_epoch.sha256,
        "frozen_base_sha40": frozen_base,
        "integrated_result_paths": list(integrated),
        "integrated_result_paths_count": len(integrated),
        "integrated_result_paths_sha256": _path_digest(integrated),
        "issue_number": issue_number,
        "marker_sha256": marker_sha,
        "operation_id": marker["operation_id"],
        "predecessor_main_integration_comment_id": marker["predecessor_main_integration_comment_id"],
        "predecessor_main_integration_sha256": marker["predecessor_main_integration_sha256"],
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


def _payload_matches_historical_evidence(
    payload: dict[str, Any], evidence: MainIntegrationEvidence,
) -> bool:
    """Allow a current-ADC Binding successor to reuse immutable historical proof."""
    expected = evidence.payload()
    current = dict(payload)
    for key in ("adc_comment_id", "adc_sha256"):
        expected.pop(key, None)
        current.pop(key, None)
    return current == expected


def _evidence_from_payload(payload: dict[str, Any], *, comment_id: int | None = None
                           ) -> MainIntegrationEvidence:
    schema = payload.get("schema")
    prefix = EVIDENCE_PREFIX if schema == EVIDENCE_SCHEMA else EVIDENCE_PREFIX_V1
    candidate = MainIntegrationEvidence.from_comment(
        prefix + _canonical(payload).decode("utf-8") + EVIDENCE_SUFFIX,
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


def _integration_binding_for_evidence(root: Path, issue_number: int,
                                      evidence: MainIntegrationEvidence) -> PRBinding:
    directory = Path(root) / ".p_ases" / "state" / str(issue_number)
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise MainIntegrationError("PRBinding history directory is unsafe")
    candidates = sorted(directory.glob("pr-binding-[0-9][0-9][0-9][0-9][0-9][0-9].json"))
    candidates.append(directory / "pr-binding.json")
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
        if (binding.main_integration_sha256 == evidence.sha256
                and (evidence.schema == EVIDENCE_SCHEMA_V1 or evidence.comment_id is None
                     or binding.main_integration_comment_id == evidence.comment_id)):
            matches.append(binding)
    if not matches:
        raise MainIntegrationError("main-integration evidence has no immutable successor PRBinding")
    # The earliest binding is the exact writer-time HEAD. Later V6 records may
    # advance the PR HEAD while preserving the same immutable proof.
    return matches[0]


@dataclass(frozen=True)
class _ContinuationContext:
    marker: dict[str, Any]
    marker_sha256: str
    historical_marker: dict[str, Any]
    evidence: MainIntegrationEvidence
    predecessor_binding: PRBinding
    allowlist: tuple[str, ...]
    current_head_sha40: str
    live_pr: dict[str, Any]


def _historical_auth_marker_from_body(body: str) -> tuple[dict[str, Any], str]:
    rows = list(re.finditer(rf"(?ms)^<!-- {re.escape(AUTH_SCHEMA)}\n(.*?)\n-->[ \t]*$", body))
    if len(rows) != 1 or body.count(f"<!-- {AUTH_SCHEMA}") != 1:
        raise MainIntegrationError("direct predecessor ADC must preserve exactly one historical AUTH_V3 marker")
    raw = rows[0].group(1).encode("utf-8")
    try:
        marker = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MainIntegrationError("direct predecessor AUTH_V3 marker is not valid JSON") from exc
    if not isinstance(marker, dict) or set(marker) != AUTH_FIELDS or marker.get("schema") != AUTH_SCHEMA:
        raise MainIntegrationError("direct predecessor AUTH_V3 marker has unknown or missing fields")
    if _canonical(marker) != raw:
        raise MainIntegrationError("direct predecessor AUTH_V3 marker is not canonical JSON")
    _validate_marker_types(marker)
    return marker, hashlib.sha256(raw).hexdigest()


def _validate_continuation_context(
    root: Path,
    github: GitHub,
    *,
    repository: str,
    issue_number: int,
    execution_epoch: ExecutionEpochIdentity,
    current_adc: VerifiedADC,
    current_pr: dict[str, Any] | None = None,
    current_binding: PRBinding | None = None,
    require_writer_phase: bool = False,
) -> _ContinuationContext:
    """Validate the approved current-ADC bridge without changing historical proof."""
    continuation = _continuation_marker(current_adc, required=True)
    assert continuation is not None
    marker, marker_sha = continuation
    if current_adc.pointer.state != "approved":
        raise MainIntegrationError("main-integration continuation requires the current approved ADC")
    historical_marker, historical_sha = _auth_marker(current_adc)
    if (marker["issue_number"] != issue_number
            or marker["repository_full_name"].casefold() != repository.casefold()
            or marker["historical_auth_marker_sha256"] != historical_sha
            or marker["historical_operation_id"] != historical_marker["operation_id"]):
        raise MainIntegrationError("continuation marker differs from the exact Issue, repository, or historical authorization")
    allowlist = _authorized_edit_paths(current_adc, marker)
    if (not is_execution_epoch(execution_epoch)
            or execution_epoch.repository.casefold() != repository.casefold()
            or execution_epoch.issue_number != issue_number
            or marker["execution_epoch_id"] != execution_epoch.epoch_id
            or marker["execution_epoch_sha256"] != execution_epoch.sha256):
        raise MainIntegrationError("continuation marker differs from the active execution epoch")
    try:
        base_ref, frozen_base = execution_identity_base(execution_epoch)
        metadata = github.repository_metadata()
        owner = metadata.get("owner") if isinstance(metadata, dict) else None
        if (not isinstance(metadata, dict)
                or metadata.get("full_name", "").casefold() != repository.casefold()
                or metadata.get("id") != marker["repository_id"]
                or not isinstance(owner, dict) or type(owner.get("id")) is not int
                or owner.get("type") != "User" or not isinstance(owner.get("login"), str)
                or owner["login"].casefold() != repository.split("/", 1)[0].casefold()):
            raise MainIntegrationError("continuation repository or owner identity differs from the approved subject")
        predecessor_row, _comment_count = _direct_list_direct_record(
            github, issue_number, marker["predecessor_adc_comment_id"],
        )
        predecessor_body = predecessor_row.get("body")
        author = predecessor_row.get("user")
        if (not isinstance(predecessor_body, str) or not isinstance(author, dict)
                or author.get("id") != owner["id"] or author.get("type") != "User"
                or not isinstance(author.get("login"), str)
                or author["login"].casefold() != owner["login"].casefold()
                or len(predecessor_body.encode("utf-8")) != marker["predecessor_adc_byte_length"]
                or hashlib.sha256(predecessor_body.encode("utf-8")).hexdigest()
                != marker["predecessor_adc_sha256"]):
            raise MainIntegrationError("direct predecessor ADC body, owner, or byte fingerprint differs from the exact pin")
        predecessor_historical, predecessor_historical_sha = _historical_auth_marker_from_body(predecessor_body)
        if (predecessor_historical_sha != historical_sha
                or predecessor_historical != historical_marker):
            raise MainIntegrationError("direct predecessor ADC does not preserve the immutable historical AUTH_V3 marker")
        predecessor_binding = _find_binding_by_digest(
            root, issue_number, marker["predecessor_binding_sha256"],
        )
        evidence = _read_evidence_comment(
            github, issue_number, marker["main_integration_comment_id"],
            marker["main_integration_sha256"],
        )
        validated_evidence = validate_main_integration_history(
            root, github, repository=repository, issue_number=issue_number,
            execution_epoch=execution_epoch, pr_binding=predecessor_binding,
        )
        live_issue = github.issue(issue_number)
        live_pr = github.pull_request(marker["pr_number"])
        active_epoch = read_current_epoch(github, root, issue_number, current_adc)
    except (GitError, GitHubError, ADCError, CurrentEpochError, CheckpointError, OSError, ValueError) as exc:
        if isinstance(exc, MainIntegrationError):
            raise
        raise MainIntegrationError(f"current-ADC continuation readback failed: {exc}") from exc
    if evidence != validated_evidence or evidence.schema != EVIDENCE_SCHEMA:
        raise MainIntegrationError("continuation does not resolve to its exact immutable Evidence V2")
    evidence_marker_pairs = {
        "repository_full_name": evidence.repository_full_name,
        "repository_id": evidence.repository_id,
        "issue_number": evidence.issue_number,
        "execution_epoch_id": evidence.execution_epoch_id,
        "execution_epoch_sha256": evidence.execution_epoch_sha256,
        "base_ref": evidence.base_ref,
        "frozen_base_sha40": evidence.frozen_base_sha40,
        "old_effective_base_sha40": evidence.old_effective_base_sha40,
        "new_effective_base_sha40": evidence.new_effective_base_sha40,
        "pr_number": evidence.pr_number,
        "pr_database_id": evidence.pr_database_id,
        "branch_ref": evidence.branch_ref,
        "merge_pre_head_sha40": evidence.merge_pre_head_sha40,
        "merge_head_sha40": evidence.merge_head_sha40,
        "merge_tree_sha40": evidence.merge_tree_sha40,
        "ordered_merge_parents_sha40": list(evidence.ordered_merge_parents_sha40),
        "prior_pr_binding_sha256": evidence.prior_pr_binding_sha256,
        "prior_pr_binding_head_sha40": evidence.prior_pr_binding_head_sha40,
        "predecessor_main_integration_comment_id": evidence.predecessor_main_integration_comment_id,
        "predecessor_main_integration_sha256": evidence.predecessor_main_integration_sha256,
        "upstream_paths_count": evidence.upstream_paths_count,
        "upstream_paths_sha256": evidence.upstream_paths_sha256,
        "integrated_result_paths_count": evidence.integrated_result_paths_count,
        "integrated_result_paths_sha256": evidence.integrated_result_paths_sha256,
    }
    if evidence.adc_comment_id == marker["predecessor_adc_comment_id"]:
        if evidence.adc_sha256 != marker["predecessor_adc_sha256"]:
            raise MainIntegrationError(
                "historical Evidence V2 source ADC digest differs from the direct predecessor pin"
            )
    else:
        try:
            evidence_source_row, _source_comment_count = _direct_list_direct_record(
                github, issue_number, evidence.adc_comment_id,
            )
        except (GitError, GitHubError, OSError, ValueError) as exc:
            raise MainIntegrationError(f"historical Evidence V2 source ADC readback failed: {exc}") from exc
        evidence_source_body = evidence_source_row.get("body")
        evidence_source_author = evidence_source_row.get("user")
        if (not isinstance(evidence_source_body, str) or not isinstance(evidence_source_author, dict)
                or evidence_source_author.get("id") != owner["id"]
                or evidence_source_author.get("type") != "User"
                or not isinstance(evidence_source_author.get("login"), str)
                or evidence_source_author["login"].casefold() != owner["login"].casefold()
                or hashlib.sha256(evidence_source_body.encode("utf-8")).hexdigest() != evidence.adc_sha256):
            raise MainIntegrationError(
                "historical Evidence V2 source ADC body, owner, or digest differs from its immutable pin"
            )
        source_historical_marker, source_historical_sha = _historical_auth_marker_from_body(
            evidence_source_body,
        )
        if source_historical_marker != historical_marker or source_historical_sha != historical_sha:
            raise MainIntegrationError(
                "historical Evidence V2 source ADC does not preserve the immutable AUTH_V3 marker"
            )
    if (any(historical_marker.get(key) != value for key, value in evidence_marker_pairs.items())
            or evidence.marker_sha256 != historical_sha
            or evidence.operation_id != marker["historical_operation_id"]
            or evidence.comment_id != marker["main_integration_comment_id"]
            or evidence.sha256 != marker["main_integration_sha256"]):
        raise MainIntegrationError("historical AUTH_V3 marker and immutable Evidence V2 do not match")
    if (active_epoch != execution_epoch or base_ref != marker["base_ref"]
            or frozen_base != evidence.frozen_base_sha40
            or marker["effective_base_sha40"] != evidence.new_effective_base_sha40
            or marker["pr_number"] != evidence.pr_number
            or marker["pr_database_id"] != evidence.pr_database_id
            or marker["predecessor_binding_head_sha40"] != predecessor_binding.pr_head_sha40
            or marker["predecessor_binding_sha256"] != predecessor_binding.sha256
            or predecessor_binding.payload().get("schema") != "PASES_PR_BINDING_V6"
            or predecessor_binding.repository.casefold() != repository.casefold()
            or predecessor_binding.issue_number != issue_number
            or predecessor_binding.pr_number != evidence.pr_number
            or predecessor_binding.base_sha40 != evidence.frozen_base_sha40
            or predecessor_binding.current_base_sha40 != evidence.new_effective_base_sha40
            or predecessor_binding.branch_ref != evidence.branch_ref
            or predecessor_binding.execution_epoch_sha256 != execution_epoch.sha256
            or predecessor_binding.main_integration_comment_id != evidence.comment_id
            or predecessor_binding.main_integration_sha256 != evidence.sha256):
        raise MainIntegrationError("continuation marker differs from the exact predecessor Binding or integration subject")
    if current_pr is not None and _pr_identity(current_pr) != _pr_identity(live_pr):
        raise MainIntegrationError("PR changed between continuation subject readbacks")
    if (live_issue.get("state") != "open" or live_pr.get("state") != "open"
            or live_pr.get("draft") is not False):
        raise MainIntegrationError("continuation requires the same open Issue and open non-draft PR")
    kind, phase, attention = _issue_phase(live_issue, issue_number)
    if kind not in {IssueKind.SINGLE, IssueKind.CHILD} or attention:
        raise MainIntegrationError("continuation requires an unblocked single or child Issue")
    if require_writer_phase:
        if phase not in {Phase.EXECUTION, Phase.VERIFICATION}:
            raise MainIntegrationError("continuation writer requires execution or verification phase")
    try:
        if (parse_issue_association(live_pr.get("body"), issue_number) != "deferred_close"
                or marker["pr_association"] != {
                    "closing_references_count": 0,
                    "deferred_close": "Refs #" + str(issue_number),
                    "standalone_refs_count": 1,
                }):
            raise MainIntegrationError("continuation PR must retain its exact deferred-close association")
    except IssueAssociationError as exc:
        raise MainIntegrationError(f"continuation PR Issue association is invalid: {exc}") from exc
    try:
        verify_remote_repository(root, repository)
        live_base_sha = remote_branch_sha(root, base_ref)
        live_branch_sha = remote_branch_sha(root, execution_epoch.branch_ref)
        current_head = head_sha40(root)
        if (live_base_sha != evidence.new_effective_base_sha40
                or live_branch_sha != current_head
                or current_branch(root) != execution_epoch.branch_ref
                or not worktree_clean(root)):
            raise MainIntegrationError("continuation requires exact clean local and remote base/branch refs")
        base, head = live_pr.get("base"), live_pr.get("head")
        if (live_pr.get("number") != marker["pr_number"] or live_pr.get("id") != marker["pr_database_id"]
                or not isinstance(base, dict) or base.get("ref") != base_ref
                or base.get("sha") != evidence.new_effective_base_sha40
                or not isinstance(head, dict) or head.get("ref") != execution_epoch.branch_ref
                or head.get("sha") != current_head
                or not isinstance(base.get("repo"), dict)
                or base["repo"].get("full_name", "").casefold() != repository.casefold()
                or not isinstance(head.get("repo"), dict)
                or head["repo"].get("full_name", "").casefold() != repository.casefold()):
            raise MainIntegrationError("continuation live PR repository, base, branch, or HEAD differs from the approved subject")
        commits_to_observed, _observed_union = _first_parent_descendant_paths(
            root, predecessor_binding.pr_head_sha40, marker["observed_pr_head_sha40"],
        )
        if marker["observed_pr_head_sha40"] != predecessor_binding.pr_head_sha40 and (
            marker["observed_pr_head_sha40"] not in commits_to_observed
        ):
            raise MainIntegrationError("pinned observed PR HEAD is not on the predecessor Binding first-parent chain")
        observed_paths = _path_set(root, predecessor_binding.pr_head_sha40, marker["observed_pr_head_sha40"])
        if (len(observed_paths) != marker["observed_descendant_paths_count"]
                or _path_digest(observed_paths) != marker["observed_descendant_paths_sha256"]):
            raise MainIntegrationError("pinned observed descendant path digest differs from exact Git readback")
        commits_to_current, all_changed_paths = _first_parent_descendant_paths(
            root, predecessor_binding.pr_head_sha40, current_head,
        )
        if (marker["observed_pr_head_sha40"] != current_head
                and marker["observed_pr_head_sha40"] not in commits_to_current):
            raise MainIntegrationError("current PR HEAD does not descend from the pinned observed PR HEAD")
        if not set(all_changed_paths).issubset(allowlist):
            raise MainIntegrationError("continuation descendant edits contain a path outside the exact current ADC allowlist")
    except GitError as exc:
        raise MainIntegrationError(f"continuation live Git readback failed: {exc}") from exc
    if current_binding is not None:
        try:
            binding_head_is_ancestor = is_ancestor(root, current_binding.pr_head_sha40, current_head)
        except GitError as exc:
            raise MainIntegrationError(f"current continuation Binding ancestry readback failed: {exc}") from exc
        if (current_binding.adc_comment_id != current_adc.pointer.comment_id
                or current_binding.adc_sha256 != current_adc.pointer.sha256
                or current_binding.payload().get("schema") != "PASES_PR_BINDING_V6"
                or current_binding.repository.casefold() != repository.casefold()
                or current_binding.issue_number != issue_number
                or current_binding.pr_number != evidence.pr_number
                or current_binding.base_sha40 != evidence.frozen_base_sha40
                or current_binding.current_base_sha40 != evidence.new_effective_base_sha40
                or current_binding.branch_ref != evidence.branch_ref
                or current_binding.execution_epoch_sha256 != execution_epoch.sha256
                or current_binding.main_integration_comment_id != evidence.comment_id
                or current_binding.main_integration_sha256 != evidence.sha256
                or not binding_head_is_ancestor):
            raise MainIntegrationError("current PRBinding does not exactly bridge the approved ADC to its immutable Evidence V2")
    try:
        current_adc_after = verify_adc(github, issue_number)
    except (ADCError, GitHubError) as exc:
        raise MainIntegrationError(f"current continuation ADC readback failed: {exc}") from exc
    if current_adc_after.pointer != current_adc.pointer or current_adc_after.pointer.state != "approved":
        raise MainIntegrationError("current approved ADC changed during continuation validation")
    if require_writer_phase:
        _reject_active_user_review_session(
            root, repository, issue_number, marker["pr_number"], current_head,
        )
    return _ContinuationContext(
        marker, marker_sha, historical_marker, evidence, predecessor_binding,
        allowlist, current_head, live_pr,
    )


@verified_reads
def validate_main_integration_history(
    repository_root: Path,
    github: GitHub,
    *,
    repository: str,
    issue_number: int,
    execution_epoch: ExecutionEpochIdentity,
    pr_binding: PRBinding,
    _seen: frozenset[str] = frozenset(),
) -> MainIntegrationEvidence:
    # Historical ADC IDs, hashes, and marker digests remain provenance fields.
    # Current operation authorization is checked against the current approved ADC.
    root = Path(repository_root).resolve()
    evidence = _read_evidence_comment(
        github, issue_number, pr_binding.main_integration_comment_id,
        pr_binding.main_integration_sha256,
    )
    if evidence.sha256 in _seen or len(_seen) >= 256:
        raise MainIntegrationError("main-integration predecessor chain is cyclic or exceeds the safe history depth")
    if (evidence.sha256 != pr_binding.main_integration_sha256
            or evidence.repository_full_name.casefold() != repository.casefold()
            or evidence.issue_number != issue_number
            or evidence.execution_epoch_sha256 != execution_epoch.sha256
            or evidence.pr_number != pr_binding.pr_number
            or evidence.frozen_base_sha40 != pr_binding.base_sha40
            or evidence.new_effective_base_sha40 != pr_binding.current_base_sha40
            or evidence.branch_ref != pr_binding.branch_ref
            or pr_binding.execution_epoch_sha256 != execution_epoch.sha256
            or (evidence.schema == EVIDENCE_SCHEMA
                and pr_binding.main_integration_comment_id != evidence.comment_id)):
        raise MainIntegrationError("PRBinding does not reference this immutable integration evidence")
    try:
        epoch_base_ref, epoch_frozen_base = execution_identity_base(execution_epoch)
    except (TypeError, ValueError) as exc:
        raise MainIntegrationError(f"historical evidence execution epoch is invalid: {exc}") from exc
    if evidence.base_ref != epoch_base_ref or evidence.frozen_base_sha40 != epoch_frozen_base:
        raise MainIntegrationError("historical evidence differs from the execution epoch frozen base")
    prior = _find_binding_by_digest(root, issue_number, evidence.prior_pr_binding_sha256)
    if (prior.pr_head_sha40 != evidence.prior_pr_binding_head_sha40
            or prior.repository.casefold() != repository.casefold()
            or prior.issue_number != issue_number or prior.pr_number != evidence.pr_number
            or prior.base_sha40 != evidence.frozen_base_sha40
            or prior.execution_epoch_sha256 != execution_epoch.sha256
            or prior.branch_ref != evidence.branch_ref
            or prior.adoption_id is not None or prior.current_base_advance_sha256 is not None):
        raise MainIntegrationError("historical integration edge does not directly name its immutable prior Binding")

    if evidence.schema == EVIDENCE_SCHEMA:
        predecessor_id = evidence.predecessor_main_integration_comment_id
        predecessor_sha = evidence.predecessor_main_integration_sha256
        if predecessor_id is not None:
            if (prior.payload().get("schema") != "PASES_PR_BINDING_V6"
                    or prior.main_integration_comment_id != predecessor_id
                    or prior.main_integration_sha256 != predecessor_sha):
                raise MainIntegrationError("successor evidence does not bind its exact prior V6 Binding proof")
            predecessor_evidence = _read_evidence_comment(
                github, issue_number, predecessor_id, predecessor_sha,
            )
            validated_predecessor = validate_main_integration_history(
                root, github, repository=repository, issue_number=issue_number,
                execution_epoch=execution_epoch, pr_binding=prior,
                _seen=_seen | {evidence.sha256},
            )
            if validated_predecessor.sha256 != predecessor_evidence.sha256:
                raise MainIntegrationError("successor predecessor proof changed during historical validation")
            if predecessor_evidence.new_effective_base_sha40 != evidence.old_effective_base_sha40:
                raise MainIntegrationError("successor edge old base differs from its predecessor proof")
        elif (prior.payload().get("schema") != "PASES_PR_BINDING_V4"
              or prior.current_base_sha40 is not None
              or prior.main_integration_sha256 is not None
              or prior.main_integration_comment_id is not None
              or evidence.old_effective_base_sha40 != evidence.frozen_base_sha40):
            raise MainIntegrationError("first integration edge must directly succeed the frozen-base V4 Binding")
    elif (evidence.old_effective_base_sha40 != evidence.frozen_base_sha40
          or prior.payload().get("schema") != "PASES_PR_BINDING_V4"
          or prior.current_base_sha40 is not None
          or prior.main_integration_sha256 is not None
          or prior.main_integration_comment_id is not None):
        raise MainIntegrationError("legacy V1 integration evidence must be the original V4 A-to-B edge")

    try:
        parents = commit_parents_sha40(root, evidence.merge_head_sha40)
        upstream = _path_set(root, evidence.old_effective_base_sha40, evidence.new_effective_base_sha40)
        integrated = _path_set(root, evidence.merge_pre_head_sha40, evidence.merge_head_sha40)
        if (parents != evidence.ordered_merge_parents_sha40
                or parents[0] != evidence.merge_pre_head_sha40
                or parents[1] != evidence.new_effective_base_sha40
                or _tree_sha40(root, evidence.merge_head_sha40) != evidence.merge_tree_sha40
                or not is_ancestor(root, prior.pr_head_sha40, evidence.merge_pre_head_sha40)
                or not is_ancestor(root, evidence.merge_pre_head_sha40, evidence.merge_head_sha40)
                or not is_ancestor(root, evidence.new_effective_base_sha40, evidence.merge_head_sha40)
                or not is_ancestor(root, evidence.frozen_base_sha40, evidence.new_effective_base_sha40)):
            raise MainIntegrationError("historical integration Git ancestry or tree facts differ")
        if upstream != evidence.upstream_paths or integrated != evidence.integrated_result_paths:
            raise MainIntegrationError("historical integration path evidence differs from exact Git readback")
        integration_binding = _integration_binding_for_evidence(root, issue_number, evidence)
        if (integration_binding.repository.casefold() != repository.casefold()
                or integration_binding.issue_number != issue_number
                or integration_binding.pr_number != evidence.pr_number
                or integration_binding.branch_ref != evidence.branch_ref
                or integration_binding.base_sha40 != evidence.frozen_base_sha40
                or integration_binding.current_base_sha40 != evidence.new_effective_base_sha40
                or integration_binding.execution_epoch_sha256 != execution_epoch.sha256
                or integration_binding.adc_comment_id != evidence.adc_comment_id
                or integration_binding.adc_sha256 != evidence.adc_sha256
                or integration_binding.main_integration_sha256 != evidence.sha256
                or (evidence.schema == EVIDENCE_SCHEMA
                    and integration_binding.main_integration_comment_id != evidence.comment_id)):
            raise MainIntegrationError("historical integration evidence differs from its immutable successor Binding")
        if not is_ancestor(root, evidence.merge_head_sha40, integration_binding.pr_head_sha40):
            raise MainIntegrationError("historical integration merge is not an ancestor of its immutable successor Binding")
    except GitError as exc:
        raise MainIntegrationError(f"historical integration Git facts are unavailable: {exc}") from exc
    return evidence


@verified_reads
def resolve_main_integration(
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
    """Resolve the latest immutable proof, then check only its live PR subject."""
    root = Path(repository_root).resolve()
    evidence = validate_main_integration_history(
        root, github, repository=repository, issue_number=issue_number,
        execution_epoch=execution_epoch, pr_binding=pr_binding,
    )
    try:
        current_adc = verify_adc(github, issue_number)
    except (ADCError, GitHubError) as exc:
        raise MainIntegrationError(f"current main-integration ADC readback failed: {exc}") from exc
    if current_adc.pointer.state != "approved":
        raise MainIntegrationError("current main-integration ADC is not approved")
    if (pr_binding.adc_comment_id != current_adc.pointer.comment_id
            or pr_binding.adc_sha256 != current_adc.pointer.sha256):
        raise MainIntegrationError("latest PRBinding does not reference the current approved ADC")
    try:
        live_pr = github.pull_request(evidence.pr_number)
        verify_remote_repository(root, repository)
        live_base_sha = remote_branch_sha(root, execution_epoch.base_ref)
        live_branch_sha = remote_branch_sha(root, execution_epoch.branch_ref)
        current_head = head_sha40(root)
    except (GitError, GitHubError) as exc:
        raise MainIntegrationError(f"live main-integration subject readback failed: {exc}") from exc
    if current_pr is not None and _pr_identity(current_pr) != _pr_identity(live_pr):
        raise MainIntegrationError("PR changed during main-integration evidence validation")
    base, head = live_pr.get("base"), live_pr.get("head")
    live_head = head.get("sha") if isinstance(head, dict) else None
    mismatches = []
    if live_pr.get("state") != "open":
        mismatches.append("PR state")
    if live_pr.get("draft") is not False:
        mismatches.append("PR draft")
    if live_head != current_head or live_branch_sha != current_head:
        mismatches.append("PR/local/remote HEAD")
    if live_base_sha != evidence.new_effective_base_sha40:
        mismatches.append("remote base SHA")
    if (not isinstance(base, dict) or base.get("ref") != evidence.base_ref
            or base.get("sha") != evidence.new_effective_base_sha40):
        mismatches.append("PR base")
    if live_pr.get("number") != evidence.pr_number or live_pr.get("id") != evidence.pr_database_id:
        mismatches.append("PR identity")
    if (not isinstance(base, dict) or not isinstance(base.get("repo"), dict)
            or base["repo"].get("full_name", "").casefold() != repository.casefold()):
        mismatches.append("base repository")
    if (not isinstance(head, dict) or head.get("ref") != evidence.branch_ref
            or not isinstance(head.get("repo"), dict)
            or head["repo"].get("full_name", "").casefold() != repository.casefold()):
        mismatches.append("head branch/repository")
    if current_branch(root) != execution_epoch.branch_ref:
        mismatches.append("local branch")
    if not worktree_clean(root):
        mismatches.append("dirty worktree")
    if mismatches:
        raise MainIntegrationError(
            "latest integration proof does not match the live clean PR base and HEAD: "
            + ", ".join(mismatches)
        )
    try:
        if parse_issue_association(live_pr.get("body"), issue_number) != "deferred_close":
            raise MainIntegrationError("live PR must retain its single deferred-close association")
    except IssueAssociationError as exc:
        raise MainIntegrationError(f"live PR Issue association is invalid: {exc}") from exc
    if _continuation_marker(current_adc) is not None:
        continuation = _validate_continuation_context(
            root, github, repository=repository, issue_number=issue_number,
            execution_epoch=execution_epoch, current_adc=current_adc,
            current_pr=live_pr, current_binding=pr_binding,
        )
        if continuation.evidence != evidence:
            raise MainIntegrationError("current continuation authorization resolves to different historical evidence")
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
            or pr_binding.base_sha40 != evidence.frozen_base_sha40
            or pr_binding.current_base_sha40 != evidence.new_effective_base_sha40
            or pr_binding.current_base_advance_sha256 is not None
            or pr_binding.main_integration_sha256 != evidence.sha256
            or (evidence.schema == EVIDENCE_SCHEMA and
                pr_binding.main_integration_comment_id != evidence.comment_id)
            or pr_binding.execution_epoch_sha256 != execution_epoch.sha256
            or pr_binding.branch_ref != evidence.branch_ref):
        raise MainIntegrationError("current PRBinding does not reference the exact main-integration evidence")
    try:
        current_adc_after = verify_adc(github, issue_number)
    except (ADCError, GitHubError) as exc:
        raise MainIntegrationError(f"current main-integration ADC readback failed: {exc}") from exc
    if (current_adc_after.pointer.state != "approved"
            or current_adc_after.pointer != current_adc.pointer):
        raise MainIntegrationError("current ADC changed during main-integration subject validation")
    return evidence


@verified_reads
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
    """Compatibility name for the shared current-subject proof resolver."""
    return resolve_main_integration(
        repository_root, github, repository=repository, issue_number=issue_number,
        execution_epoch=execution_epoch, pr_binding=pr_binding, current_pr=current_pr,
        allow_forward_binding_head=allow_forward_binding_head,
    )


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


def _ensure_current_adc_binding_continuation(
    root: Path,
    github: GitHub,
    *,
    repository: str,
    issue_number: int,
    execution_epoch: ExecutionEpochIdentity,
    current_pr: dict[str, Any],
    history: list[tuple[Path, PRBinding]],
    current_adc: VerifiedADC,
) -> MainIntegrationWriteResult:
    """Reuse historic merge evidence and append only the current ADC V6 Binding and checkpoint."""
    from .work import _pr_binding_version_path, latest_checkpoint

    if not history:
        raise MainIntegrationError("continuation requires immutable PRBinding history")
    context = _validate_continuation_context(
        root, github, repository=repository, issue_number=issue_number,
        execution_epoch=execution_epoch, current_adc=current_adc,
        current_pr=current_pr, require_writer_phase=True,
    )
    latest = history[-1][1]
    predecessor_rows = [index for index, (_path, row) in enumerate(history)
                        if row.sha256 == context.predecessor_binding.sha256]
    if len(predecessor_rows) != 1:
        raise MainIntegrationError("continuation predecessor PRBinding is missing or duplicated in local history")
    predecessor_index = predecessor_rows[0]
    continuation_rows = history[predecessor_index + 1:]
    previous_head = context.predecessor_binding.pr_head_sha40
    seen_continuation_heads: set[str] = set()
    for row_index, (_path, binding) in enumerate(continuation_rows):
        if (binding.payload().get("schema") != "PASES_PR_BINDING_V6"
                or binding.adc_comment_id != current_adc.pointer.comment_id
                or binding.adc_sha256 != current_adc.pointer.sha256
                or binding.repository.casefold() != repository.casefold()
                or binding.issue_number != issue_number
                or binding.pr_number != context.evidence.pr_number
                or binding.base_sha40 != context.evidence.frozen_base_sha40
                or binding.current_base_sha40 != context.evidence.new_effective_base_sha40
                or binding.branch_ref != context.evidence.branch_ref
                or binding.execution_epoch_sha256 != execution_epoch.sha256
                or binding.main_integration_comment_id != context.evidence.comment_id
                or binding.main_integration_sha256 != context.evidence.sha256
                or binding.adoption_id is not None
                or binding.current_base_advance_sha256 is not None):
            raise MainIntegrationError(
                "continuation history contains a Binding outside the exact current ADC and Evidence V2 subject"
            )
        if binding.pr_head_sha40 in seen_continuation_heads:
            raise MainIntegrationError("continuation history contains a duplicate current-ADC Binding HEAD")
        if binding.pr_head_sha40 == previous_head:
            if row_index != 0:
                raise MainIntegrationError("continuation Binding history does not advance beyond its prior Binding HEAD")
        else:
            try:
                commits_to_binding, _binding_paths = _first_parent_descendant_paths(
                    root, previous_head, binding.pr_head_sha40,
                )
            except GitError as exc:
                raise MainIntegrationError(f"continuation Binding ancestry readback failed: {exc}") from exc
            if binding.pr_head_sha40 not in commits_to_binding:
                raise MainIntegrationError("continuation Binding history is not a first-parent descendant chain")
        seen_continuation_heads.add(binding.pr_head_sha40)
        previous_head = binding.pr_head_sha40
    if continuation_rows:
        try:
            latest_evidence = validate_main_integration_history(
                root, github, repository=repository, issue_number=issue_number,
                execution_epoch=execution_epoch, pr_binding=latest,
            )
        except MainIntegrationError as exc:
            raise MainIntegrationError(f"partial continuation Binding history is invalid: {exc}") from exc
        if latest_evidence != context.evidence:
            raise MainIntegrationError("partial continuation Binding references different historical evidence")
        if latest.pr_head_sha40 != context.current_head_sha40:
            try:
                commits_to_current, _current_paths = _first_parent_descendant_paths(
                    root, latest.pr_head_sha40, context.current_head_sha40,
                )
            except GitError as exc:
                raise MainIntegrationError(f"latest continuation Binding ancestry readback failed: {exc}") from exc
            if context.current_head_sha40 not in commits_to_current:
                raise MainIntegrationError("live HEAD does not advance from the latest current-ADC Binding")

    expected_binding = PRBinding(
        repository=repository, issue_number=issue_number,
        adc_comment_id=current_adc.pointer.comment_id, adc_sha256=current_adc.pointer.sha256,
        base_sha40=context.evidence.frozen_base_sha40,
        branch_ref=context.evidence.branch_ref, pr_number=context.evidence.pr_number,
        pr_head_sha40=context.current_head_sha40,
        current_base_sha40=context.evidence.new_effective_base_sha40,
        execution_epoch_sha256=execution_epoch.sha256,
        main_integration_sha256=context.evidence.sha256,
        main_integration_comment_id=context.evidence.comment_id,
    ).validate()
    if (continuation_rows and latest.pr_head_sha40 == context.current_head_sha40
            and latest != expected_binding):
        raise MainIntegrationError(
            "existing current-ADC continuation Binding at the live HEAD differs from the exact subject"
        )
    reused_binding = latest == expected_binding
    if not reused_binding:
        # Re-read the complete approval-bound subject immediately before the only local Binding write.
        before_write = _validate_continuation_context(
            root, github, repository=repository, issue_number=issue_number,
            execution_epoch=execution_epoch, current_adc=current_adc,
            current_pr=current_pr, require_writer_phase=True,
        )
        if (before_write.marker != context.marker
                or before_write.marker_sha256 != context.marker_sha256
                or before_write.evidence != context.evidence
                or before_write.predecessor_binding != context.predecessor_binding
                or before_write.current_head_sha40 != context.current_head_sha40
                or _pr_identity(before_write.live_pr) != _pr_identity(context.live_pr)):
            raise MainIntegrationError("continuation subject changed before current-ADC PRBinding write")
        binding_path = _pr_binding_version_path(root, issue_number, len(history) + 1)
        try:
            write_pr_binding(binding_path, expected_binding)
            binding_readback = read_pr_binding(binding_path)
        except (CheckpointError, OSError) as exc:
            raise MainIntegrationError(f"current-ADC PRBinding V6 write/readback failed: {exc}") from exc
        if binding_readback != expected_binding:
            raise MainIntegrationError("current-ADC PRBinding V6 readback differs from the exact continuation subject")
    else:
        binding_readback = latest
    try:
        resolved = resolve_main_integration(
            root, github, repository=repository, issue_number=issue_number,
            execution_epoch=execution_epoch, pr_binding=binding_readback,
            current_pr=current_pr,
        )
    except MainIntegrationError as exc:
        raise MainIntegrationError(f"current-ADC continuation PRBinding readback failed: {exc}") from exc
    if resolved != context.evidence:
        raise MainIntegrationError("continuation final readback changed the immutable Evidence V2")
    artifacts = tuple(sorted((
        ("execution-epoch", execution_epoch.sha256),
        ("main-integration", context.evidence.sha256),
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
            raise MainIntegrationError(f"continuation WorkCheckpoint V3 write/readback failed: {exc}") from exc
        if checkpoint_readback != checkpoint:
            raise MainIntegrationError("continuation WorkCheckpoint V3 readback differs from its exact Binding")
        reused_checkpoint = False
    else:
        path, checkpoint_readback = previous
    final = resolve_main_integration(
        root, github, repository=repository, issue_number=issue_number,
        execution_epoch=execution_epoch, pr_binding=binding_readback,
        current_pr=current_pr,
    )
    if final != context.evidence:
        raise MainIntegrationError("continuation final resolver changed the immutable Evidence V2")
    return MainIntegrationWriteResult(
        context.evidence, binding_readback, path, checkpoint_readback.sha256,
        True, reused_binding, reused_checkpoint,
    )


def ensure_main_integration(
    repository_root: Path,
    github: GitHub,
    *,
    repository: str,
    issue_number: int,
    execution_epoch: ExecutionEpochIdentity,
    current_pr: dict[str, Any],
) -> MainIntegrationWriteResult:
    """Create or recover the exact evidence, PRBinding V6 and Checkpoint V3 in order."""
    root = Path(repository_root).resolve()
    from .work import (
        _pr_binding_version_path, _read_pr_binding_history_for_main_integration_writer,
        latest_checkpoint,
    )

    try:
        history = _read_pr_binding_history_for_main_integration_writer(
            root, issue_number, github=github,
        )
    except (CheckpointError, GitError, GitHubError, OSError, ValueError) as exc:
        raise MainIntegrationError(f"PRBinding history readback failed: {exc}") from exc
    if not history:
        raise MainIntegrationError("main-integration requires the immutable prior PRBinding history")
    _validate_preintegration_checkpoint(root, issue_number, execution_epoch, history)
    latest = history[-1][1]
    try:
        current_adc = verify_adc(github, issue_number)
    except (ADCError, GitHubError) as exc:
        raise MainIntegrationError(f"current main-integration ADC readback failed: {exc}") from exc
    if current_adc.pointer.state != "approved":
        raise MainIntegrationError("main-integration requires the current approved ADC")
    if _continuation_marker(current_adc) is not None:
        return _ensure_current_adc_binding_continuation(
            root, github, repository=repository, issue_number=issue_number,
            execution_epoch=execution_epoch, current_pr=current_pr,
            history=history, current_adc=current_adc,
        )
    marker, marker_sha = _auth_marker(current_adc)
    previous_evidence: MainIntegrationEvidence | None = None
    reused_existing_operation = False
    if latest.main_integration_sha256 is not None:
        try:
            previous_evidence = validate_main_integration_history(
                root, github, repository=repository, issue_number=issue_number,
                execution_epoch=execution_epoch, pr_binding=latest,
            )
        except MainIntegrationError as exc:
            raise MainIntegrationError(f"latest immutable integration history is invalid: {exc}") from exc
        if marker["operation_id"] == previous_evidence.operation_id:
            # Keep the evidence immutable under its creation ADC. The writer
            # below verifies the current marker and appends a current-ADC V6
            # Binding successor before the resolver accepts it as current.
            evidence = previous_evidence
            writer_prior = _find_binding_by_digest(root, issue_number, evidence.prior_pr_binding_sha256)
            reused_existing_operation = True
        else:
            if (marker["predecessor_main_integration_comment_id"] != previous_evidence.comment_id
                    or marker["predecessor_main_integration_sha256"] != previous_evidence.sha256
                    or marker["prior_pr_binding_sha256"] != latest.sha256
                    or marker["prior_pr_binding_head_sha40"] != latest.pr_head_sha40
                    or marker["old_effective_base_sha40"] != previous_evidence.new_effective_base_sha40):
                raise MainIntegrationError("new ADC does not authorize the exact next integration edge")
            writer_prior = latest
    else:
        if (marker["predecessor_main_integration_comment_id"] is not None
                or marker["predecessor_main_integration_sha256"] is not None):
            raise MainIntegrationError("first integration marker cannot name a missing predecessor proof")
        writer_prior = latest

    payload, verified_adc, live_pr = _build_expected_payload(
        root, github, repository, issue_number, execution_epoch, writer_prior, current_pr,
        require_writer_phase=True,
    )
    current_adc_after = verify_adc(github, issue_number)
    marker_after, marker_sha_after = _auth_marker(current_adc_after)
    if (current_adc.pointer != verified_adc.pointer or current_adc_after.pointer != verified_adc.pointer
            or marker_sha != payload.get("marker_sha256") or marker_after != marker
            or marker_sha_after != marker_sha):
        raise MainIntegrationError("current ADC changed after main-integration subject validation")

    if reused_existing_operation:
        if (previous_evidence is None
                or not _payload_matches_historical_evidence(payload, evidence)):
            raise MainIntegrationError("existing integration evidence is stale for the current writer subject")
        reused_evidence = True
    else:
        evidence = _read_evidence_for_operation(github, issue_number, marker["operation_id"])
        if evidence is not None:
            if evidence.payload() != payload:
                raise MainIntegrationError("existing operation evidence conflicts with this exact subject")
            reused_evidence = True
        else:
            candidate = _evidence_from_payload(payload)
            try:
                created = github.create_issue_comment(issue_number, candidate.to_comment())
            except GitHubError as exc:
                evidence = _read_evidence_for_operation(github, issue_number, marker["operation_id"])
                if evidence is None:
                    raise MainIntegrationError(
                        "main-integration evidence POST was ambiguous and exact operation recovery found no record"
                    ) from exc
                if evidence.payload() != payload:
                    raise MainIntegrationError(
                        "ambiguous evidence POST recovery found a different exact operation subject"
                    ) from exc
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
        adc_comment_id=current_adc.pointer.comment_id, adc_sha256=current_adc.pointer.sha256,
        base_sha40=evidence.frozen_base_sha40, branch_ref=evidence.branch_ref,
        pr_number=evidence.pr_number, pr_head_sha40=head_sha40(root),
        current_base_sha40=evidence.new_effective_base_sha40,
        execution_epoch_sha256=execution_epoch.sha256,
        main_integration_sha256=evidence.sha256,
        main_integration_comment_id=evidence.comment_id,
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
                    and (latest.main_integration_sha256 != (
                             evidence.sha256 if reused_existing_operation
                             else marker["predecessor_main_integration_sha256"]
                         )
                         or latest.main_integration_comment_id != (
                             evidence.comment_id if reused_existing_operation
                             else marker["predecessor_main_integration_comment_id"]
                         )))
                or not is_ancestor(root, latest.pr_head_sha40, expected_binding.pr_head_sha40)):
            raise MainIntegrationError("current PRBinding cannot advance to the exact V6 subject")
    reused_binding = latest == expected_binding
    if not reused_binding:
        prior_for_evidence = _find_binding_by_digest(root, issue_number, evidence.prior_pr_binding_sha256)
        before_binding, _adc, _pr = _build_expected_payload(
            root, github, repository, issue_number, execution_epoch, prior_for_evidence, current_pr,
            require_writer_phase=True,
        )
        if not _payload_matches_historical_evidence(before_binding, evidence):
            raise MainIntegrationError("main-integration subject changed before PRBinding V6 write")
        binding_path = _pr_binding_version_path(root, issue_number, len(history) + 1)
        try:
            write_pr_binding(binding_path, expected_binding)
            binding_readback = read_pr_binding(binding_path)
        except (CheckpointError, OSError) as exc:
            raise MainIntegrationError(f"PRBinding V6 write/readback failed: {exc}") from exc
        if binding_readback != expected_binding:
            raise MainIntegrationError("PRBinding V6 direct readback differs from the requested immutable record")
        latest = binding_readback
    else:
        binding_readback = latest
    after_binding = resolve_main_integration(
        root, github, repository=repository, issue_number=issue_number,
        execution_epoch=execution_epoch, pr_binding=binding_readback, current_pr=current_pr,
    )
    if after_binding != evidence:
        raise MainIntegrationError("main-integration evidence changed after PRBinding V6 readback")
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
    validated = resolve_main_integration(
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
                 if isinstance(row.get("body"), str)
                 and row["body"].startswith((EVIDENCE_PREFIX_V1, EVIDENCE_PREFIX)))
