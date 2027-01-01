"""Append-only, ADC-bounded implementation path records."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping

from .adc import (
    ADCError, VerifiedADC, adc_forward_generation_session, _check_comment,
    _comment_carrier_role, _repository_owner_id, _require_carrier_role,
    _require_current_publisher,
)
from .adc_preflight import (
    ARTIFACT_ROLES, DOC_LINK, TRACEABILITY_PATH, ADCPreflightError, PROTECTED_RECORD_PATHS,
    _anchor_section, _extract_inline_paths, _links_in_cell, _markdown_anchors, _matches_family,
    _normalize_matrix_link, _parse_implementation_boundaries, _parse_tables,
    _validate_traceability, effective_requirement_scope,
    artifact_role_matches_path,
    _path_base, _path_class, _safe_repo_path, boundary_allows, module_declarations,
)
from .execution import (
    ExecutionBinding, ExecutionError, ExecutionIdentity, execution_identity_digest, is_execution_epoch,
    read_binding, read_binding_history,
)
from .immutable_object_reads import scoped_reads
from .operation_metrics import current_metrics
from .github import GitHub, GitHubError
from .git import (
    GitError, changed_paths_between, head_sha40, is_ancestor, run_git, worktree_clean,
)
from .work import execution_binding_path
from .verification_reads import verified_reads


class ScopeRecordError(ValueError):
    pass


PLAN_SCHEMA = "PASES_IMPLEMENTATION_SCOPE_PLAN_V1"
APPLIED_SCHEMA = "PASES_IMPLEMENTATION_SCOPE_APPLIED_V1"
PLAN_SCHEMA_V2 = "PASES_IMPLEMENTATION_SCOPE_PLAN_V2"
APPLIED_SCHEMA_V2 = "PASES_IMPLEMENTATION_SCOPE_APPLIED_V2"
INPUT_SCHEMA = "PASES_IMPLEMENTATION_SCOPE_INPUT_V1"
EMPTY_CHAIN_SHA256 = hashlib.sha256(b"PASES_IMPLEMENTATION_SCOPE_EMPTY_V1").hexdigest()
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
PLAN_FIELDS = {
    "schema", "repository", "repository_id", "issue_number", "issue_id",
    "adc_comment_id", "adc_sha256", "binding_generation", "binding_sha256",
    "branch_ref", "basis_head_sha40", "predecessor_comment_id",
    "predecessor_chain_sha256", "entries",
}
PLAN_FIELDS_V2 = PLAN_FIELDS | {"plan_nonce"}
APPLIED_FIELDS = {
    "schema", "repository", "repository_id", "issue_number", "issue_id",
    "adc_comment_id", "adc_sha256", "binding_generation", "binding_sha256",
    "branch_ref", "plan_comment_id", "plan_sha256", "evidence_head_sha40",
    "changed_paths", "read_only_paths", "predecessor_comment_id",
    "predecessor_chain_sha256", "generated_provenance", "chain_sha256",
}
ENTRY_FIELDS = {"requirement", "artifact_role", "path", "classification", "reason"}


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ScopeRecordError("scope-record JSON contains duplicate fields")
        result[key] = value
    return result


def _parse_body(body: Any, schema: str, fields: set[str]) -> dict[str, Any]:
    if not isinstance(body, str):
        raise ScopeRecordError("scope-record comment body is not text")
    lines = body.splitlines()
    if len(lines) != 2 or lines[0] != schema:
        raise ScopeRecordError("scope-record comment marker or canonical body is malformed")
    try:
        payload = json.loads(lines[1], object_pairs_hook=_strict_object)
    except (json.JSONDecodeError, ScopeRecordError) as exc:
        raise ScopeRecordError("scope-record comment JSON is malformed") from exc
    if not isinstance(payload, dict) or set(payload) != fields or payload.get("schema") != schema:
        raise ScopeRecordError("scope-record comment has unknown or missing fields")
    if _canonical(payload) != lines[1]:
        raise ScopeRecordError("scope-record JSON is not canonical")
    _validate_payload_types(schema, payload)
    return payload


def _validate_payload_types(schema: str, payload: Mapping[str, Any]) -> None:
    if (not isinstance(payload.get("repository"), str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", payload["repository"])):
        raise ScopeRecordError("scope-record repository is invalid")
    for key in ("repository_id", "issue_number", "issue_id", "adc_comment_id", "binding_generation"):
        if type(payload.get(key)) is not int or payload[key] < 1:
            raise ScopeRecordError(f"scope-record {key} must be a positive integer")
    for key in ("adc_sha256", "binding_sha256"):
        if not isinstance(payload.get(key), str) or not SHA256.fullmatch(payload[key]):
            raise ScopeRecordError(f"scope-record {key} is invalid")
    branch = payload.get("branch_ref")
    if (not isinstance(branch, str) or not branch or len(branch) > 255
            or any(char in branch for char in "\x00\r\n")):
        raise ScopeRecordError("scope-record branch ref is invalid")
    predecessor_id = payload.get("predecessor_comment_id")
    if predecessor_id is not None and (type(predecessor_id) is not int or predecessor_id < 1):
        raise ScopeRecordError("scope-record predecessor Comment ID is invalid")
    predecessor_digest = payload.get("predecessor_chain_sha256")
    if not isinstance(predecessor_digest, str) or not SHA256.fullmatch(predecessor_digest):
        raise ScopeRecordError("scope-record predecessor chain digest is invalid")
    if schema in {PLAN_SCHEMA, PLAN_SCHEMA_V2}:
        basis = payload.get("basis_head_sha40")
        if not isinstance(basis, str) or not SHA40.fullmatch(basis):
            raise ScopeRecordError("scope-record basis HEAD is invalid")
        if schema == PLAN_SCHEMA_V2 and (
                not isinstance(payload.get("plan_nonce"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", payload["plan_nonce"])):
            raise ScopeRecordError("scope-record V2 plan nonce is invalid")
        entries = payload.get("entries")
        if not isinstance(entries, list) or not entries:
            raise ScopeRecordError("scope-record plan entries must be a non-empty array")
        return
    for key in ("plan_comment_id",):
        if type(payload.get(key)) is not int or payload[key] < 1:
            raise ScopeRecordError(f"scope-record {key} must be a positive integer")
    for key in ("plan_sha256", "chain_sha256"):
        if not isinstance(payload.get(key), str) or not SHA256.fullmatch(payload[key]):
            raise ScopeRecordError(f"scope-record {key} is invalid")
    evidence = payload.get("evidence_head_sha40")
    if not isinstance(evidence, str) or not SHA40.fullmatch(evidence):
        raise ScopeRecordError("scope-record evidence HEAD is invalid")
    for key in ("changed_paths", "read_only_paths"):
        paths = payload.get(key)
        if not isinstance(paths, list) or any(not isinstance(path, str) for path in paths):
            raise ScopeRecordError(f"scope-record {key} must be a path array")
        try:
            normalized = [_safe_repo_path(path) for path in paths]
        except ADCPreflightError as exc:
            raise ScopeRecordError(str(exc)) from exc
        if normalized != sorted(set(normalized)):
            raise ScopeRecordError(f"scope-record {key} must be sorted and unique")
    provenance = payload.get("generated_provenance")
    if provenance is not None and (
            not isinstance(provenance, dict)
            or set(provenance) != {"command", "status", "dist_tree_sha40"}
            or provenance.get("command") != "python tools/build_dist.py --check"
            or provenance.get("status") != "PASS"
            or not isinstance(provenance.get("dist_tree_sha40"), str)
            or not SHA40.fullmatch(provenance["dist_tree_sha40"])):
        raise ScopeRecordError("scope-record generated provenance is invalid")


def _fingerprint(row: Mapping[str, Any]) -> tuple[Any, ...]:
    author = row.get("user") if isinstance(row.get("user"), dict) else {}
    return tuple(row.get(key) for key in (
        "id", "body", "created_at", "updated_at", "html_url", "issue_url",
    )) + (author.get("id"), author.get("login"), author.get("type"))


def _read_record_comments(github: GitHub, issue_number: int) -> list[tuple[int, str, dict[str, Any], str]]:
    try:
        owner_id = _repository_owner_id(github)
        permission_cache: dict[str, tuple[int, str | None]] = {}

        def candidates_from(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            candidates: list[dict[str, Any]] = []
            for row in rows:
                body = row.get("body") if isinstance(row, dict) else None
                if not isinstance(body, str) or body.split("\n", 1)[0] not in {
                        PLAN_SCHEMA, APPLIED_SCHEMA, PLAN_SCHEMA_V2, APPLIED_SCHEMA_V2}:
                    continue
                role = _comment_carrier_role(github, row, owner_id, permission_cache)
                if role is None:
                    # Public comments remain visible, but an authenticated outsider
                    # cannot create or invalidate P-ASES scope history.
                    continue
                comment_id = row.get("id")
                if type(comment_id) is not int or comment_id < 1:
                    raise ScopeRecordError("trusted scope-record comment has no valid Comment ID")
                _require_carrier_role(role, "proposal", "scope-record")
                _check_comment(row, github.repo, issue_number, comment_id)
                candidates.append(row)
            return candidates

        first = github.issue_comments(issue_number)
        candidates = candidates_from(first)
        ids = [row.get("id") for row in candidates]
        if (any(type(value) is not int or value < 1 for value in ids)
                or ids != sorted(ids) or len(ids) != len(set(ids))):
            raise ScopeRecordError("scope-record comment history is duplicated or unordered")

        def direct() -> dict[int, dict[str, Any]]:
            if not ids:
                return {}
            with ThreadPoolExecutor(max_workers=min(8, len(ids))) as executor:
                rows = list(executor.map(lambda value: github.issue_comment(issue_number, value), ids))
            return dict(zip(ids, rows, strict=True))

        before = direct()
        second = github.issue_comments(issue_number)
        second_rows = candidates_from(second)
        second_ids = [row.get("id") for row in second_rows]
        if second_ids != ids:
            raise ScopeRecordError("scope-record history changed during direct/list/direct readback")
        after = direct()
    except (ADCError, GitHubError) as exc:
        raise ScopeRecordError(f"scope-record history readback failed: {exc}") from exc

    parsed: list[tuple[int, str, dict[str, Any]]] = []
    for first_row, second_row in zip(candidates, second_rows, strict=True):
        comment_id = first_row["id"]
        direct_before, direct_after = before[comment_id], after[comment_id]
        for observed in (first_row, direct_before, second_row, direct_after):
            _check_comment(observed, github.repo, issue_number, comment_id)
            if (not isinstance(observed.get("created_at"), str)
                    or not isinstance(observed.get("updated_at"), str)
                    or observed["created_at"] != observed["updated_at"]):
                raise ScopeRecordError("scope-record comment is edited or lacks immutable timestamps")
        if not (
            _fingerprint(first_row) == _fingerprint(direct_before)
            == _fingerprint(second_row) == _fingerprint(direct_after)
        ):
            raise ScopeRecordError("scope-record identity changed during direct/list/direct readback")
        body = second_row["body"]
        schema = body.split("\n", 1)[0]
        fields = (PLAN_FIELDS_V2 if schema == PLAN_SCHEMA_V2 else
                  PLAN_FIELDS if schema == PLAN_SCHEMA else APPLIED_FIELDS)
        payload = _parse_body(body, schema, fields)
        parsed.append((comment_id, schema, payload, second_row["created_at"]))
    return parsed


def _current_subject(github: GitHub, root: Path, issue_number: int,
                     verified_adc: VerifiedADC | None = None) -> tuple[dict[str, Any], ExecutionIdentity, Any]:
    from .phase_evidence import PhaseEvidenceError, verify_ordinary_issue_context
    from .current_epoch import CurrentEpochError, epoch_paths, read_current_epoch

    try:
        context = verify_ordinary_issue_context(github, root, issue_number, require_binding=True)
        if verified_adc is not None and context.verified_adc.pointer != verified_adc.pointer:
            raise ScopeRecordError("current ADC changed during scope-record operation")
        metadata = github.repository_metadata()
        epoch_file, attachment = epoch_paths(root.resolve(), issue_number)
        if any(path.exists() or path.is_symlink() for path in (epoch_file, attachment)):
            binding = read_current_epoch(github, root, issue_number, context.verified_adc)
            generation = 1
        else:
            binding_file = execution_binding_path(root.resolve(), issue_number)
            binding = read_binding(binding_file)
            history = read_binding_history(binding_file)
            if not history or history[-1] != binding:
                raise ScopeRecordError("current ExecutionBinding history is inconsistent")
            generation = len(history)
        issue = context.issue
        repository_id, issue_id = metadata.get("id"), issue.get("id")
        full_name = metadata.get("full_name") if isinstance(metadata, dict) else None
        if (not isinstance(full_name, str) or type(repository_id) is not int or repository_id < 1
                or full_name.casefold() != github.repo.casefold()
                or type(issue_id) is not int or issue_id < 1
                or binding.repository.casefold() != github.repo.casefold()
                or binding.issue_number != issue_number or binding.adc_comment_id != context.verified_adc.pointer.comment_id
                or binding.adc_sha256 != context.verified_adc.contract.sha256
                or binding.branch_ref != context.branch_ref
                or (isinstance(binding, ExecutionBinding)
                    and Path(binding.work_directory).resolve() != root.resolve())
                or context.commit_sha40 != head_sha40(root)):
            raise ScopeRecordError("current ADC, Binding, branch, or source HEAD is inconsistent")
        if not worktree_clean(root):
            raise ScopeRecordError("scope-record operations require a clean worktree")
        subject = {
            "repository": github.repo,
            "repository_id": repository_id,
            "issue_number": issue_number,
            "issue_id": issue_id,
            "adc_comment_id": context.verified_adc.pointer.comment_id,
            "adc_sha256": context.verified_adc.contract.sha256,
            "binding_generation": generation,
            "binding_sha256": execution_identity_digest(binding),
            "branch_ref": context.branch_ref,
        }
        return subject, binding, context
    except (PhaseEvidenceError, CurrentEpochError, ADCError, ExecutionError, GitError, GitHubError) as exc:
        if isinstance(exc, ScopeRecordError):
            raise
        raise ScopeRecordError(f"scope-record subject verification failed: {exc}") from exc


def _validate_entries(contract: Any, entries: Any,
                      prior_paths: set[str] | None = None, *,
                      strict_scope: bool = False) -> tuple[dict[str, str], ...]:
    if not isinstance(entries, list) or not entries:
        raise ScopeRecordError("scope-record plan requires at least one entry")
    try:
        _parse_implementation_boundaries(contract, required=True)
        maps, classifications = _parse_tables(contract)
    except ADCPreflightError as exc:
        raise ScopeRecordError(str(exc)) from exc
    requirements = set(contract.requirement_ids)
    normalized: list[dict[str, str]] = []
    paths: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != ENTRY_FIELDS:
            raise ScopeRecordError("each scope-record entry must have exactly requirement, artifact_role, path, classification, and reason")
        requirement = entry.get("requirement")
        role = entry.get("artifact_role")
        classification = entry.get("classification")
        reason = entry.get("reason")
        path = entry.get("path")
        if not isinstance(requirement, str) or requirement not in requirements:
            raise ScopeRecordError("scope-record entry references an unapproved REQ")
        if not isinstance(role, str) or role not in ARTIFACT_ROLES:
            raise ScopeRecordError("scope-record entry has an unsupported artifact role")
        if not isinstance(classification, str) or classification not in {"edit", "read-only"}:
            raise ScopeRecordError("scope-record entry class must be edit or read-only")
        if (not isinstance(reason, str) or not reason.strip() or len(reason) > 2000
                or "\n" in reason or "\r" in reason):
            raise ScopeRecordError("scope-record entry needs one concise reason")
        try:
            path = _safe_repo_path(path)
        except ADCPreflightError as exc:
            raise ScopeRecordError(str(exc)) from exc
        if not artifact_role_matches_path(role, path):
            raise ScopeRecordError(f"scope-record artifact role {role} does not match path type: {path}")
        if path in paths:
            raise ScopeRecordError(f"scope-record path is duplicated: {path}")
        paths.add(path)
        if prior_paths and path in prior_paths:
            raise ScopeRecordError(f"scope-record path was already classified by an earlier record: {path}")
        if not boundary_allows(contract, path, classification):
            raise ScopeRecordError(f"scope-record path is outside its permitted boundary/class: {path}")
        existing_class = _path_class(path, classifications)
        if (strict_scope and existing_class is not None
                and existing_class["classification"] != classification):
            raise ScopeRecordError(
                f"scope-record path cannot change its immutable ADC classification: {path}"
            )
        if path.startswith("dist/") and role != "distribution":
            raise ScopeRecordError("dist/** scope records must use the distribution artifact role")
        if classification == "edit":
            if any(_matches_family(path, initial) for initial in _extract_inline_paths(
                    contract.section("exact_changes"))):
                raise ScopeRecordError(f"initial Exact changes path does not need a scope record: {path}")
            if path in PROTECTED_RECORD_PATHS:
                raise ScopeRecordError(f"scope-record path is protected: {path}")
        # The REQ must map to the supplied artifact role's existing owner path.
        role_key = {"specification": "specification", "design": "design", "test-oracle": "oracle",
                    "test-source": "sources", "runtime-module": "modules"}.get(role)
        if role_key is not None and not maps[requirement][role_key]:
            raise ScopeRecordError(f"{requirement} has no ADC path map for artifact role {role}")
        normalized.append({"requirement": requirement, "artifact_role": role, "path": path,
                           "classification": classification, "reason": reason.strip()})
    return tuple(sorted(normalized, key=lambda row: (row["path"], row["requirement"], row["artifact_role"])))


def _validate_effective_entries_at_commit(github: GitHub, root: Path, contract: Any,
                                          entries: Any, commit_sha40: str, *,
                                          allow_missing_edit_modules: bool = False,
                                          allow_missing_edit_paths: bool = False) -> None:
    """Require new scope entries to resolve through committed traceability at their basis."""
    if not SHA40.fullmatch(commit_sha40):
        raise ScopeRecordError("scope-record traceability basis commit is invalid")
    reader = getattr(github, "regular_content_at_ref", None)
    if not callable(reader):
        raise ScopeRecordError("scope-record requires exact GitHub commit-content readback")
    maps_from_adc, classes_from_adc = _parse_tables(contract)
    editable_modules = {
        path for requirement_map in maps_from_adc.values() for path in requirement_map["modules"]
        if (_path_class(path, classes_from_adc) or {}).get("classification") == "edit"
    }
    editable_modules.update(
        entry["path"] for entry in entries
        if entry["artifact_role"] == "runtime-module" and entry["classification"] == "edit"
    )
    planned_edit_paths = {
        entry["path"] for entry in entries if entry["classification"] == "edit"
    }

    def content_reader(path: str) -> bytes:
        try:
            return reader(path, commit_sha40)
        except Exception:
            if (allow_missing_edit_paths and path in planned_edit_paths
                    and not run_git(root, "ls-tree", "-r", "--name-only", commit_sha40, "--", path)):
                return b""
            if (allow_missing_edit_modules and path in editable_modules
                    and not run_git(root, "ls-tree", "-r", "--name-only", commit_sha40, "--", path)):
                return b""
            raise
    _validate_effective_entries(root, contract, entries, content_reader, commit_sha40)


def _validate_effective_entries(root: Path, contract: Any, entries: Any,
                                content_reader: Callable[[str], bytes], commit: str) -> None:
    """Require the complete map of the entries in the content that the reader returns."""
    try:
        maps, classifications = effective_requirement_scope(root, contract, entries, content_reader=content_reader)
        requirements = sorted({entry["requirement"] for entry in entries})
        for requirement in requirements:
            _planned, blockers = _validate_traceability(
                root, requirement, maps[requirement], classifications,
                content_reader=content_reader,
            )
            if blockers:
                raise ScopeRecordError(
                    f"scope-record REQ {requirement} is not fully mapped at {commit}: "
                    + "; ".join(blockers)
                )
    except ADCPreflightError as exc:
        raise ScopeRecordError(f"scope-record entry does not resolve through effective traceability: {exc}") from exc


EXAMPLE_ANCHOR = "scope-plan-example"
DOCUMENT_ROLES = {"specification": ("specification",), "design": ("design",), "test-oracle": ("oracle", "test")}


class _PlanExample:
    """The best commit that a plan can produce: planned edits changed, every other file as at the basis.

    Finalize accepts changes of the planned paths only. Its own validation of
    this commit therefore shows whether any evidence commit can pass.
    """

    def __init__(self, contract: Any, entries: Any, edits: set[str], basis: Callable[[str], bytes]) -> None:
        self.maps, _classes = _parse_tables(contract)
        self.entries, self.edits, self.basis = entries, edits, basis

    def reader(self, rows: list[str]) -> Callable[[str], bytes]:
        matrix = (f'<a id="{EXAMPLE_ANCHOR}"></a>\n# Example\n\n' + "\n".join(rows) + "\n"
                  if TRACEABILITY_PATH in self.edits else None)

        def read(path: str) -> bytes:
            if path not in self.edits:
                return self.basis(path)
            if path == TRACEABILITY_PATH:
                return matrix.encode("utf-8")
            return self._document(path, matrix or self.basis(TRACEABILITY_PATH).decode("utf-8"))
        return read

    def _document(self, path: str, matrix: str) -> bytes:
        """Give a planned document every linked anchor and every approved module."""
        links = {_normalize_matrix_link(destination, "design") for _label, destination in _links_in_cell(matrix)}
        lines = []
        for requirement in sorted({entry["requirement"] for entry in self.entries}):
            modules = {*self.maps[requirement]["modules"],
                       *(entry["path"] for entry in self._own(requirement, "runtime-module"))}
            lines.append(f"- Implementation modules for {requirement}: "
                         + ("; ".join(f"`{module}`" for module in sorted(modules)) or "none"))
        return "\n\n".join(
            f'<a id="{link.split("#", 1)[1]}"></a>\n# Example\n\n' + "\n".join(lines)
            for link in sorted(links) if link.startswith(path + "#")
        ).encode("utf-8")

    def _own(self, requirement: str, role: str) -> list[Any]:
        return [entry for entry in self.entries
                if entry["requirement"] == requirement and entry["artifact_role"] == role]

    def rows(self, requirement: str) -> Iterator[list[str]]:
        """Yield each distinct set of trace rows that the plan can commit for a requirement."""
        if TRACEABILITY_PATH not in self.edits:
            yield []  # The rows of the basis stay in force.
            return
        targets = {role: set(self.maps[requirement][role])
                   for role in ("specification", "design", "oracle", "test", "sources")}
        targets["sources"].update(entry["path"] for entry in self._own(requirement, "test-source"))
        choices: list[list[tuple[str, str]]] = []
        for artifact_role, roles in DOCUMENT_ROLES.items():
            for entry in self._own(requirement, artifact_role):
                path = entry["path"]
                if any(_path_base(target) == path for role in roles for target in targets[role]):
                    continue
                anchors = [EXAMPLE_ANCHOR] if path in self.edits else self._anchors(requirement, path)
                choices.append([(roles[0], f"{path}#{anchor}") for anchor in anchors])
        for choice in product(*choices):
            linked = {role: sorted({*values, *(target for name, target in choice if name == role)})
                      for role, values in targets.items()}
            yield self._matrix_rows(requirement, linked)
        if not self._basis_has_rows(requirement):
            yield []

    def _basis_has_rows(self, requirement: str) -> bool:
        try:
            return f"[{requirement}](" in self.basis(TRACEABILITY_PATH).decode("utf-8")
        except (ScopeRecordError, UnicodeError):
            return False

    def _anchors(self, requirement: str, path: str) -> list[str]:
        """Return one anchor of an unchanged document for each different module declaration."""
        try:
            text = self.basis(path).decode("utf-8")
        except (ScopeRecordError, UnicodeError):
            return [EXAMPLE_ANCHOR]  # The validation names the missing file.
        found: dict[Any, str] = {}
        for anchor in sorted(_markdown_anchors(text)):
            if DOC_LINK.fullmatch(f"{path}#{anchor}"):
                section = _anchor_section(text, anchor) if path.startswith("docs/design/") else None
                found.setdefault(None if section is None else tuple(module_declarations(section, requirement)), anchor)
        return list(found.values()) or [EXAMPLE_ANCHOR]

    @staticmethod
    def _matrix_rows(requirement: str, linked: Mapping[str, list[str]]) -> list[str]:
        def cell(label: str, values: list[str]) -> str:
            return " ".join(f"[{label}]({value})" for value in values)

        oracles, tests = linked["oracle"], linked["test"]
        count = max(len(oracles), len(tests)) if oracles and tests else 0
        return ["| " + " | ".join((
            cell(requirement, linked["specification"]), cell("DES-EXAMPLE", linked["design"]),
            cell("ORA-EXAMPLE", [oracles[index % len(oracles)]]), cell("TST-EXAMPLE", [tests[index % len(tests)]]),
            cell("test source", [f"../../{path}" for path in linked["sources"]]),
        )) + " |" for index in range(count)]


def _require_completable_plan(github: GitHub, root: Path, contract: Any, entries: Any, planned_entries: Any,
                              basis_sha40: str) -> None:
    """Refuse a plan when even its best possible evidence commit would fail finalize."""
    edits = {entry["path"] for entry in planned_entries if entry["classification"] == "edit"}
    contents: dict[str, bytes] = {}
    unreadable: set[str] = set()

    def basis(path: str) -> bytes:
        if path not in contents:
            try:
                contents[path] = github.regular_content_at_ref(path, basis_sha40)
            except Exception as exc:
                if run_git(root, "ls-tree", "-r", "--name-only", basis_sha40, "--", path):
                    unreadable.add(path)
                raise ScopeRecordError(f"basis file is missing or unreadable: {path}") from exc
        return contents[path]

    example = _PlanExample(contract, entries, edits, basis)
    chosen: list[str] = []
    failure: ScopeRecordError | None = None
    for requirement in sorted({entry["requirement"] for entry in entries}):
        own = [entry for entry in entries if entry["requirement"] == requirement]
        first: ScopeRecordError | None = None
        for rows in example.rows(requirement):
            try:
                _validate_effective_entries(root, contract, own, example.reader(rows), "every possible evidence commit")
            except ScopeRecordError as exc:
                first = first or exc
            else:
                chosen.extend(rows)
                break
        else:
            failure = first
            break
    if failure is None:
        try:
            _validate_effective_entries(root, contract, entries, example.reader(chosen), "every possible evidence commit")
            _require_completable_distribution(root, edits, basis_sha40)
            return
        except ScopeRecordError as exc:
            failure = exc
    if unreadable:
        raise ScopeRecordError("scope-record plan could not be checked, because these basis files are not readable: "
                               + ", ".join(sorted(unreadable))) from failure
    if isinstance(failure, _GeneratedFilesError):
        raise ScopeRecordError(f"finalize could never complete this scope-record plan: {failure}") from failure
    owners = sorted({TRACEABILITY_PATH, *(_path_base(target) for entry in planned_entries
                                          for target in example.maps[entry["requirement"]]["design"])} - edits)
    raise ScopeRecordError(
        f"finalize could never complete this scope-record plan: {failure}. First commit and push what is missing "
        f"(trace links and module lines belong in {' or '.join(owners) or 'the planned documents'}), then prepare "
        "the plan at that commit"
    ) from failure


GENERATOR = "tools/build_dist.py"
# The generator does not read these files.
NO_INPUT = ("tests/", "docs/status/", "docs/testing/")


class _GeneratedFilesError(ScopeRecordError):
    """The planned generated files do not fit. The message names the correction of the plan."""


def _require_completable_distribution(root: Path, edits: set[str], basis_sha40: str) -> None:
    """Refuse planned generated files that finalize can never accept with the other planned edits."""
    planned = {path for path in edits if path.startswith("dist/")}
    if not planned:
        return
    if GENERATOR in edits:
        return  # A new generator can give any result.
    if not run_git(root, "ls-tree", "-r", "--name-only", basis_sha40, "--", GENERATOR):
        raise _GeneratedFilesError(f"planned dist/** files need {GENERATOR}, which the repository does not have; "
                                   "remove these files from the plan, or first commit and push the generator")
    if all(path.startswith(("dist/", *NO_INPUT)) for path in edits):
        try:
            verify_generated_distribution(root)
        except ScopeRecordError:
            return  # The committed tree is outdated, so generating it changes files.
        raise _GeneratedFilesError("the planned dist/** files are already up to date and no planned edit changes them; "
                                   "remove them from the plan")
    if missing := sorted(_missing_copies(root, edits, basis_sha40)):
        raise _GeneratedFilesError("these generated files change with the planned edits, but the plan does not contain "
                                   "them; add them to the plan: " + ", ".join(missing))


def _missing_copies(root: Path, edits: set[str], basis_sha40: str) -> set[str]:
    """Return the generated files that change with the planned edits and are not in the plan.

    The generator of the basis runs in temporary copies of the basis. Each planned input has its own number of empty
    lines before its text and one after it. A generated file that gets exactly these lines is a copy of that input.
    A planned new input has its own text. Other generated files, and a generator that refuses these inputs, decide
    nothing. The function assumes that each planned edit changes what the generator copies.
    """
    with tempfile.TemporaryDirectory(prefix="pases-scope-plan-") as temporary:
        archive = Path(temporary) / "basis.tar"
        run_git(root, "archive", "--format=tar", f"--output={archive}", basis_sha40)
        with tarfile.open(archive) as rows:
            files = {row.name: rows.extractfile(row).read() for row in rows if row.isreg()}  # type: ignore[union-attr]
    sources = {path: content for path, content in files.items() if not path.startswith("dist/")}

    def generate(inputs: Mapping[str, bytes | None]) -> dict[str, bytes]:
        """Return the generated files for these changed, new, or deleted inputs, or nothing when it is not possible."""
        with tempfile.TemporaryDirectory(prefix="pases-scope-plan-") as temporary:
            tree = Path(temporary)
            try:
                for path, content in {**sources, **inputs}.items():
                    if content is not None:
                        _write_bytes(tree / path, content)
                if subprocess.run([sys.executable, str(tree / GENERATOR)], cwd=tree, check=False,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
                    return {}
                return {path.relative_to(tree).as_posix(): path.read_bytes()
                        for path in (tree / "dist").rglob("*") if path.is_file()}
            except OSError:  # For example, a planned file has the name of a folder of the basis.
                return {}

    inputs = {path for path in edits if not path.startswith("dist/")}
    existing = sorted(inputs & set(sources))
    lines = {path: b"\n" * number for number, path in enumerate(existing, 1)}
    copies = {name: path for name, content in generate(
        {path: lines[path] + files[path] + b"\n" for path in existing}).items() if name in files
        for path in existing if content == lines[path] + files[name] + b"\n"}
    missing = {name: path for name, path in copies.items() if name not in edits}
    new = {path: (f'{{"planned": {number}}}\n' if path.endswith(".json") else f"# Planned file {number}\n").encode()
           for number, path in enumerate(sorted(inputs - set(sources)), 1)}
    if not new:
        return set(missing)
    # A planned file can need a folder where the basis has a planned file.
    replaced = dict.fromkeys(path for path in existing if any(name.startswith(path + "/") for name in new))
    added = generate({**new, **replaced})
    if not added:
        return set()
    if any(path not in {*copies.values(), *replaced} and not path.startswith(NO_INPUT) for path in existing):
        missing = {}  # An input without a copy can be a list that gives a moved file its new place.

    def without(source: str) -> dict[str, bytes]:
        """Generate without this file. Each new file of its type has its text, because the file can move there."""
        return generate({**{path: files[source] if Path(path).suffix == Path(source).suffix else content
                            for path, content in new.items()}, **replaced, source: None})

    # A file that moves can keep its copy. Then the copy also exists without the old file.
    sources_of_missing = sorted(set(missing.values()))
    with ThreadPoolExecutor(max_workers=4) as pool:
        moved = dict(zip(sources_of_missing, pool.map(without, sources_of_missing)))
    missing = {name: path for name, path in missing.items() if name not in moved[path]}
    return {*missing, *(name for name, content in added.items()
                        if name not in files and name not in edits and content in new.values())}


def _write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _validate_plan_entries_at_basis(github: GitHub, root: Path, contract: Any,
                                    completed_entries: Any, planned_entries: Any,
                                    basis_sha40: str, *, new_plan: bool = False) -> None:
    """Validate completed history and any planned additions already represented at the basis.

    ``new_plan`` also refuses a plan that no evidence commit could complete.
    Published plans keep the former rule, so valid chains stay valid.
    """
    if new_plan:
        _require_completable_plan(github, root, contract, [*completed_entries, *planned_entries],
                                  planned_entries, basis_sha40)
    try:
        _validate_effective_entries_at_commit(
            github, root, contract, [*completed_entries, *planned_entries], basis_sha40,
            allow_missing_edit_modules=True, allow_missing_edit_paths=True,
        )
    except ScopeRecordError:
        # New core links may be supplied by the planned evidence commit. Keep the
        # earlier completed map valid at the basis, then require the full map at evidence.
        _validate_effective_entries_at_commit(
            github, root, contract, completed_entries, basis_sha40,
            allow_missing_edit_modules=True,
        )


def _commit_times_after_plan(root: Path, basis: str, evidence: str, plan_created_at: str) -> None:
    """Require every commit between the immutable plan and evidence to postdate its GitHub comment."""
    try:
        plan_time = datetime.fromisoformat(plan_created_at.replace("Z", "+00:00"))
        commits = run_git(root, "rev-list", "--reverse", f"{basis}..{evidence}").splitlines()
        for commit in commits:
            if not SHA40.fullmatch(commit):
                raise ScopeRecordError("scope-record evidence commit history is malformed")
            value = run_git(root, "show", "-s", "--format=%cI", commit)
            commit_time = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if commit_time <= plan_time:
                raise ScopeRecordError(
                    "scope-record plan comment does not precede every evidence commit"
                )
    except ScopeRecordError:
        raise
    except ValueError as exc:
        raise ScopeRecordError("scope-record plan or commit timestamp is invalid") from exc
    except GitError as exc:
        raise ScopeRecordError(f"scope-record evidence commit timestamps cannot be verified: {exc}") from exc


def _commit_plan_binding(root: Path, basis: str, evidence: str,
                         plan_comment_id: int, plan_nonce: str) -> None:
    """Bind every V2 evidence commit to the plan ID and nonce unavailable before publication."""
    try:
        commits = run_git(root, "rev-list", "--reverse", f"{basis}..{evidence}").splitlines()
        plan_trailer = f"PASES-Scope-Plan: {plan_comment_id}"
        nonce_trailer = f"PASES-Scope-Nonce: {plan_nonce}"
        for commit in commits:
            message = run_git(root, "show", "-s", "--format=%B", commit)
            lines = [line.strip() for line in message.splitlines() if line.strip()]
            if len(lines) < 2 or lines[-2:] != [plan_trailer, nonce_trailer]:
                raise ScopeRecordError(
                    "scope-record V2 evidence commit lacks the exact plan ID and nonce trailers"
                )
    except ScopeRecordError:
        raise
    except GitError as exc:
        raise ScopeRecordError(f"scope-record V2 commit-to-plan binding cannot be verified: {exc}") from exc


@dataclass(frozen=True)
class ScopeRecordHistory:
    chain_sha256: str
    edit_paths: tuple[str, ...]
    readonly_paths: tuple[str, ...]
    entries: tuple[dict[str, str], ...]
    records: tuple[dict[str, Any], ...]
    plan_comment_ids: tuple[int, ...]
    applied_comment_ids: tuple[int, ...]
    pending_plan: tuple[int, dict[str, Any]] | None = None


ScopeObserver = Callable[[VerifiedADC, ExecutionIdentity, ScopeRecordHistory], None]


@verified_reads
def verified_epoch_for_adc(github: GitHub, root: Path, issue_number: int,
                           verified_adc: VerifiedADC) -> ExecutionIdentity:
    """Project a verified live epoch onto an authenticated successor-chain generation."""
    from .adc import verify_adc_forward_generations
    from .current_epoch import CurrentEpochError, read_current_epoch

    try:
        current = read_current_epoch(github, root, issue_number)
        pointer = verified_adc.pointer
        if (pointer.comment_id == current.adc_comment_id and pointer.sha256 == current.adc_sha256):
            return current
        origin_id = current.origin["adc_comment_id"]
        if pointer.comment_id < origin_id or pointer.comment_id >= current.adc_comment_id:
            raise ScopeRecordError("historical ADC does not belong to the current execution epoch")
        verify_adc_forward_generations(
            github, issue_number, prior_comment_id=pointer.comment_id, prior_sha256=pointer.sha256,
            current_comment_id=current.adc_comment_id, current_sha256=current.adc_sha256,
        )
        if pointer.comment_id == origin_id and pointer.sha256 != current.origin["adc_sha256"]:
            raise ScopeRecordError("historical ADC differs from the epoch origin")
        return replace(current, adc_comment_id=pointer.comment_id, adc_sha256=pointer.sha256).validate()
    except (CurrentEpochError, ADCError, GitHubError, OSError) as exc:
        raise ScopeRecordError(f"scope-record execution epoch is invalid: {exc}") from exc


def _record_history(github: GitHub, root: Path, verified_adc: VerifiedADC,
                    binding: ExecutionIdentity, *, allow_pending: bool) -> ScopeRecordHistory:
    contract = verified_adc.contract
    try:
        boundaries = _parse_implementation_boundaries(contract, required=False)
        if not boundaries:
            return ScopeRecordHistory(EMPTY_CHAIN_SHA256, (), (), (), (), (), ())
        rows = _read_record_comments(github, contract.issue_number)
        if (metrics := current_metrics()) is not None:
            metrics.add("scope_history_records", len(rows))
            metrics.stage("scope_record_history", len(rows))
        metadata = github.repository_metadata()
        live_issue = github.issue(contract.issue_number)
        repository_id = metadata.get("id") if isinstance(metadata, dict) else None
        issue_id = live_issue.get("id") if isinstance(live_issue, dict) else None
        if type(repository_id) is not int or repository_id < 1 or type(issue_id) is not int or issue_id < 1:
            raise ScopeRecordError("stable repository and Issue identities are unavailable")
        binding_hash = execution_identity_digest(binding)
        if is_execution_epoch(binding):
            current = verified_epoch_for_adc(github, root, contract.issue_number, verified_adc)
            if (current != binding or binding.repository.casefold() != contract.repository.casefold()
                    or binding.issue_number != contract.issue_number
                    or binding.adc_comment_id != verified_adc.pointer.comment_id
                    or binding.adc_sha256 != contract.sha256):
                raise ScopeRecordError("scope-record execution epoch does not match the current subject")
            binding_generation = 1
            initial_head = binding.base_sha40
        else:
            if not isinstance(binding, ExecutionBinding):
                raise ScopeRecordError("scope-record execution identity is unsupported")
            binding_history = read_binding_history(execution_binding_path(root.resolve(), contract.issue_number))
            matching_binding_generations = [index for index, row in enumerate(binding_history, start=1)
                                            if execution_identity_digest(row) == binding_hash]
            if len(matching_binding_generations) != 1:
                raise ScopeRecordError("scope-record Binding is not one unique immutable history generation")
            binding_generation = matching_binding_generations[0]
            initial_head = binding.initial_head_sha
        subject = (contract.repository.casefold(), verified_adc.pointer.comment_id,
                   contract.sha256, binding_hash)
        relevant: list[tuple[int, str, dict[str, Any], str]] = []
        for row in rows:
            payload = row[2]
            key = (str(payload.get("repository", "")).casefold(), payload.get("adc_comment_id"),
                   payload.get("adc_sha256"), payload.get("binding_sha256"))
            if key == subject:
                relevant.append(row)
        if not relevant:
            return ScopeRecordHistory(EMPTY_CHAIN_SHA256, (), (), (), (), (), ())

        current_head = head_sha40(root)
        if (not SHA40.fullmatch(current_head) or not SHA40.fullmatch(initial_head)
                or not is_ancestor(root, initial_head, current_head)):
            raise ScopeRecordError("current audit HEAD does not descend from the immutable Binding start")

        previous_comment_id: int | None = None
        previous_evidence_head = initial_head
        previous_digest = EMPTY_CHAIN_SHA256
        pending: tuple[int, dict[str, Any], str, str] | None = None
        plans: list[int] = []
        applied_ids: list[int] = []
        records: list[dict[str, Any]] = []
        all_entries: list[dict[str, str]] = []
        used_paths: set[str] = set()
        for comment_id, schema, payload, created_at in relevant:
            if payload.get("repository_id") != repository_id or payload.get("issue_id") != issue_id:
                raise ScopeRecordError("scope-record repository or Issue identity is inconsistent")
            if (payload.get("issue_number") != contract.issue_number
                    or payload.get("adc_comment_id") != verified_adc.pointer.comment_id
                    or payload.get("adc_sha256") != contract.sha256
                    or payload.get("binding_sha256") != binding_hash
                    or payload.get("branch_ref") != binding.branch_ref
                    or payload.get("binding_generation") != binding_generation):
                raise ScopeRecordError("scope-record comment does not bind the current ADC and Binding")
            if schema in {PLAN_SCHEMA, PLAN_SCHEMA_V2}:
                if pending is not None:
                    raise ScopeRecordError("scope-record history has overlapping pending plans")
                basis = payload.get("basis_head_sha40")
                if (payload.get("predecessor_comment_id") != previous_comment_id
                        or payload.get("predecessor_chain_sha256") != previous_digest
                        or not isinstance(basis, str) or not SHA40.fullmatch(basis)
                        or not is_ancestor(root, initial_head, basis)
                        or not is_ancestor(root, previous_evidence_head, basis)
                        or not is_ancestor(root, basis, current_head)):
                    raise ScopeRecordError("scope-record plan predecessor or basis is invalid")
                try:
                    entries = _validate_entries(
                        contract, payload.get("entries"), used_paths,
                        strict_scope=schema == PLAN_SCHEMA_V2,
                    )
                except ScopeRecordError:
                    raise
                if schema == PLAN_SCHEMA_V2:
                    _validate_plan_entries_at_basis(
                        github, root, contract, all_entries, entries, basis,
                    )
                pending = (comment_id, payload, created_at, schema)
                plans.append(comment_id)
                if tuple(payload["entries"]) != entries:
                    raise ScopeRecordError("scope-record plan entries are not canonical or sorted")
            else:
                if pending is None:
                    raise ScopeRecordError("scope-record applied record has no preceding plan")
                plan_id, plan, plan_created_at, plan_schema = pending
                plan_sha = hashlib.sha256(_canonical(plan).encode("utf-8")).hexdigest()
                if (payload.get("plan_comment_id") != plan_id
                        or payload.get("plan_sha256") != plan_sha
                        or payload.get("predecessor_comment_id") != previous_comment_id
                        or payload.get("predecessor_chain_sha256") != previous_digest
                        or (plan_schema == PLAN_SCHEMA_V2 and schema != APPLIED_SCHEMA_V2)
                        or (plan_schema == PLAN_SCHEMA and schema != APPLIED_SCHEMA)
                        or comment_id <= plan_id):
                    raise ScopeRecordError("scope-record applied record does not match its exact plan")
                evidence = payload.get("evidence_head_sha40")
                basis = plan.get("basis_head_sha40")
                if (not isinstance(evidence, str) or not SHA40.fullmatch(evidence)
                        or not is_ancestor(root, initial_head, basis)
                        or not is_ancestor(root, previous_evidence_head, basis)
                        or not is_ancestor(root, basis, evidence)
                        or not is_ancestor(root, evidence, current_head)):
                    raise ScopeRecordError(
                        "scope-record basis/evidence is discontinuous or evidence is outside the current audit HEAD"
                    )
                changed = _changed_set(root, basis, evidence)
                _commit_times_after_plan(root, basis, evidence, plan_created_at)
                if plan_schema == PLAN_SCHEMA_V2 and changed:
                    _commit_plan_binding(
                        root, basis, evidence, plan_id, plan["plan_nonce"],
                    )
                expected = {entry["path"] for entry in plan["entries"] if entry["classification"] == "edit"}
                readonly = {entry["path"] for entry in plan["entries"] if entry["classification"] == "read-only"}
                if changed != expected or changed & readonly or payload.get("changed_paths") != sorted(changed):
                    raise ScopeRecordError("scope-record applied paths differ from the exact committed Git diff")
                if payload.get("read_only_paths") != sorted(readonly):
                    raise ScopeRecordError("scope-record applied read-only path set differs from its plan")
                generated = payload.get("generated_provenance")
                expected_generated = _generated_tree_provenance(root, evidence) if any(
                    path.startswith("dist/") for path in changed
                ) else None
                if generated != expected_generated:
                    raise ScopeRecordError("scope-record generated-output provenance is missing or stale")
                applied_without_digest = {key: value for key, value in payload.items() if key != "chain_sha256"}
                expected_digest = hashlib.sha256(
                    (previous_digest + "\n" + _canonical(applied_without_digest)).encode("utf-8")
                ).hexdigest()
                if payload.get("chain_sha256") != expected_digest:
                    raise ScopeRecordError("scope-record chain digest is invalid")
                entries = tuple(plan["entries"])
                if plan_schema == PLAN_SCHEMA_V2:
                    _validate_effective_entries_at_commit(
                        github, root, contract, [*all_entries, *entries], evidence,
                    )
                records.append({"plan_comment_id": plan_id, "applied_comment_id": comment_id,
                                "basis_head_sha40": basis, "evidence_head_sha40": evidence,
                                "entries": entries, "chain_sha256": expected_digest})
                for entry in entries:
                    if entry["path"] in used_paths:
                        raise ScopeRecordError("scope-record history reclassifies a previously recorded path")
                    used_paths.add(entry["path"])
                    all_entries.append(entry)
                pending = None
                previous_comment_id = comment_id
                previous_digest = expected_digest
                previous_evidence_head = evidence
                applied_ids.append(comment_id)
        if pending is not None and not allow_pending:
            raise ScopeRecordError("scope-record history ends with an unapplied plan")
        edit_paths = tuple(sorted(entry["path"] for entry in all_entries
                                  if entry["classification"] == "edit"))
        readonly_paths = tuple(sorted(entry["path"] for entry in all_entries
                                       if entry["classification"] == "read-only"))
        public_pending = None if pending is None else (pending[0], pending[1])
        return ScopeRecordHistory(previous_digest, edit_paths, readonly_paths, tuple(all_entries),
                                  tuple(records), tuple(plans), tuple(applied_ids), public_pending)
    except (ADCError, ADCPreflightError, ExecutionError, GitError, GitHubError, OSError) as exc:
        if isinstance(exc, ScopeRecordError):
            raise
        raise ScopeRecordError(f"scope-record history validation failed: {exc}") from exc


def _changed_set(root: Path, basis: str, evidence: str) -> set[str]:
    return set(changed_paths_between(root, basis, evidence)) | set(changed_paths_between(root, evidence, basis))


def _generated_tree_provenance(root: Path, evidence: str) -> dict[str, str]:
    if evidence == head_sha40(root):
        verify_generated_distribution(root)
    tree = run_git(root, "rev-parse", f"{evidence}:dist")
    if not SHA40.fullmatch(tree):
        raise ScopeRecordError("generated distribution tree is not present at the evidence commit")
    return {"command": "python tools/build_dist.py --check", "status": "PASS", "dist_tree_sha40": tree}


def verify_generated_distribution(root: Path) -> None:
    script = Path(root) / "tools" / "build_dist.py"
    if script.is_symlink() or not script.is_file():
        raise ScopeRecordError("generated distribution provenance requires tools/build_dist.py")
    try:
        result = subprocess.run([sys.executable, str(script), "--check"], cwd=root,
                                check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ScopeRecordError("generated distribution check could not be started") from exc
    if result.returncode != 0:
        raise ScopeRecordError("generated distribution differs from python tools/build_dist.py output")


@verified_reads
@scoped_reads
def verify_scope_record_history(github: GitHub, root: Path, verified_adc: VerifiedADC,
                                binding: ExecutionIdentity, *, allow_pending: bool = False) -> ScopeRecordHistory:
    if not isinstance(binding, ExecutionBinding) and not is_execution_epoch(binding):
        raise ScopeRecordError("scope-record history requires a verified execution identity")
    return _record_history(github, Path(root).resolve(), verified_adc, binding,
                           allow_pending=allow_pending)


def scope_records_for_commit(root: Path, history: ScopeRecordHistory, commit_sha40: str,
                             before_comment_id: int | None = None) -> tuple[dict[str, Any], ...]:
    """Return only completed scope records effective at one exact commit/receipt cutoff."""
    if not SHA40.fullmatch(commit_sha40):
        raise ScopeRecordError("scope-record target commit is invalid")
    if before_comment_id is not None and (type(before_comment_id) is not int or before_comment_id < 1):
        raise ScopeRecordError("scope-record cutoff comment ID is invalid")
    try:
        return tuple(
            record for record in history.records
            if (before_comment_id is None or record["applied_comment_id"] < before_comment_id)
            and is_ancestor(root, record["evidence_head_sha40"], commit_sha40)
        )
    except (GitError, KeyError, TypeError) as exc:
        raise ScopeRecordError(f"scope-record commit filter could not be verified: {exc}") from exc


def scope_entries_for_commit(root: Path, history: ScopeRecordHistory, commit_sha40: str,
                             before_comment_id: int | None = None) -> tuple[dict[str, str], ...]:
    return tuple(
        entry
        for record in scope_records_for_commit(root, history, commit_sha40, before_comment_id)
        for entry in record["entries"]
    )


def _current_history(github: GitHub, root: Path, issue_number: int,
                     *, allow_pending: bool) -> tuple[dict[str, Any], ExecutionIdentity, ScopeRecordHistory, Any]:
    subject, binding, context = _current_subject(github, root, issue_number)
    history = _record_history(github, root, context.verified_adc, binding, allow_pending=allow_pending)
    return subject, binding, history, context


def _compare_subject(before: Any, after: Any) -> None:
    if (before.verified_adc.pointer != after.verified_adc.pointer
            or before.branch_ref != after.branch_ref or before.commit_sha40 != after.commit_sha40
            or before.issue.get("labels") != after.issue.get("labels")
            or before.issue.get("body") != after.issue.get("body")):
        raise ScopeRecordError("ADC, Binding, branch, HEAD, or Phase labels changed during scope-record write")


def _append_exact(github: GitHub, issue_number: int, body: str,
                  schema: str, fields: set[str]) -> int:
    _require_current_publisher(github, "proposal")
    try:
        created = github.create_issue_comment(issue_number, body)
        comment_id = created.get("id")
    except GitHubError as exc:
        rows = _read_record_comments(github, issue_number)
        matches = [comment_id for comment_id, marker, payload, _created_at in rows
                   if marker == schema and _record_body(schema, payload) == body]
        if len(matches) == 1:
            return matches[0]
        raise ScopeRecordError("scope-record write outcome is ambiguous; reconcile the exact comment before retry") from exc
    if type(comment_id) is not int or comment_id < 1:
        raise ScopeRecordError("scope-record comment response has no exact ID")
    rows = _read_record_comments(github, issue_number)
    matches = [row for row in rows if row[0] == comment_id and row[1] == schema
               and _record_body(schema, row[2]) == body]
    if len(matches) != 1:
        raise ScopeRecordError("scope-record comment did not pass direct/list/direct readback")
    return comment_id


def _record_body(schema: str, payload: Mapping[str, Any]) -> str:
    return schema + "\n" + _canonical(dict(payload))


def _plan_input(path: Path) -> tuple[str, Any]:
    source = Path(path)
    if source.is_symlink() or not source.is_file():
        raise ScopeRecordError("scope-record plan must be a regular non-symlink file")
    try:
        raw = source.read_bytes()
        value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_strict_object)
    except (OSError, UnicodeError, json.JSONDecodeError, ScopeRecordError) as exc:
        raise ScopeRecordError("scope-record plan input is unreadable or malformed") from exc
    if (not isinstance(value, dict) or set(value) != {"schema", "basis_head_sha40", "entries"}
            or value.get("schema") != INPUT_SCHEMA or _canonical(value).encode("utf-8") != raw):
        raise ScopeRecordError("scope-record plan input must use the canonical input schema")
    basis = value.get("basis_head_sha40")
    if not isinstance(basis, str) or not SHA40.fullmatch(basis):
        raise ScopeRecordError("scope-record plan basis must be a full commit SHA")
    return basis, value["entries"]


def _prepare_payload(schema: str, subject: Mapping[str, Any], basis: str, entries: tuple[dict[str, str], ...],
                     history: ScopeRecordHistory, *, plan_nonce: str | None = None) -> dict[str, Any]:
    payload = {
        "schema": schema,
        **subject,
        "basis_head_sha40": basis,
        "predecessor_comment_id": (history.applied_comment_ids[-1] if history.applied_comment_ids else None),
        "predecessor_chain_sha256": history.chain_sha256,
        "entries": list(entries),
    }
    if schema == PLAN_SCHEMA_V2:
        payload["plan_nonce"] = plan_nonce or secrets.token_hex(32)
    return payload


@scoped_reads
def prepare_scope_record(github: GitHub, root: Path, issue_number: int,
                         plan_path: Path, *, observer: ScopeObserver | None = None) -> dict[str, Any]:
    """Append one plan. ``observer`` receives the verified ADC, identity, and history."""
    root = Path(root).resolve()
    try:
        basis, raw_entries = _plan_input(plan_path)
        with adc_forward_generation_session(github, issue_number):
            subject, binding, history, context = _current_history(
                github, root, issue_number, allow_pending=True,
            )
            if not _parse_implementation_boundaries(context.verified_adc.contract, required=True):
                raise ScopeRecordError("scope-record requires an approved Implementation change boundaries table")
            if basis != context.commit_sha40:
                raise ScopeRecordError("scope-record basis SHA differs from the exact current HEAD")
            prior_paths = set(history.edit_paths) | set(history.readonly_paths)
            entries = _validate_entries(
                context.verified_adc.contract, raw_entries, prior_paths, strict_scope=True,
            )
            _validate_plan_entries_at_basis(
                github, root, context.verified_adc.contract,
                history.entries, entries, basis, new_plan=True,
            )
            if history.pending_plan is not None:
                existing_id, existing = history.pending_plan
                payload = _prepare_payload(
                    PLAN_SCHEMA_V2, subject, basis, entries, history,
                    plan_nonce=existing.get("plan_nonce"),
                )
                if existing == payload:
                    if observer is not None:
                        observer(context.verified_adc, binding, history)
                    return {"status": "PREPARED", "issue": issue_number, "comment_id": existing_id,
                            "plan_nonce": payload["plan_nonce"],
                            "scope_record_sha256": history.chain_sha256, "writes_performed": 0}
                raise ScopeRecordError("an earlier scope-record plan is pending finalization")
            payload = _prepare_payload(PLAN_SCHEMA_V2, subject, basis, entries, history)
            body = _record_body(PLAN_SCHEMA_V2, payload)
            existing = [row for row in _read_record_comments(github, issue_number)
                        if row[1] == PLAN_SCHEMA_V2 and row[2] == payload]
            if existing:
                if len(existing) != 1:
                    raise ScopeRecordError("exact scope-record plan comment is duplicated")
                return {"status": "PREPARED", "issue": issue_number, "comment_id": existing[0][0],
                        "plan_nonce": payload["plan_nonce"],
                        "scope_record_sha256": history.chain_sha256, "writes_performed": 0}
            latest = _current_subject(github, root, issue_number, context.verified_adc)[2]
            _compare_subject(context, latest)
            comment_id = _append_exact(github, issue_number, body, PLAN_SCHEMA_V2, PLAN_FIELDS_V2)
            _, after_binding, verified, after = _current_history(
                github, root, issue_number, allow_pending=True,
            )
            _compare_subject(context, after)
            if execution_identity_digest(after_binding) != subject["binding_sha256"]:
                raise ScopeRecordError("Binding changed after scope-record plan append")
            if verified.pending_plan is None or verified.pending_plan[0] != comment_id:
                raise ScopeRecordError("scope-record plan append did not become the unique pending record")
            if observer is not None:
                observer(after.verified_adc, after_binding, verified)
            return {"status": "PREPARED", "issue": issue_number, "comment_id": comment_id,
                    "plan_nonce": payload["plan_nonce"],
                    "scope_record_sha256": verified.chain_sha256, "writes_performed": 1}
    except (ADCError, ADCPreflightError, ExecutionError, GitError, GitHubError, OSError, ValueError) as exc:
        if isinstance(exc, ScopeRecordError):
            raise
        raise ScopeRecordError(f"scope-record prepare failed: {exc}") from exc


@scoped_reads
def newest_scope_plan_id(github: GitHub, issue_number: int) -> int:
    """Return the newest scope plan of the Issue. ``finalize_scope_record`` still decides whether it is current."""
    found = [row[0] for row in _read_record_comments(github, issue_number) if row[1] in {PLAN_SCHEMA, PLAN_SCHEMA_V2}]
    if not found:
        raise ScopeRecordError("the Issue has no scope plan; run `issue scope-record prepare`")
    return max(found)


@scoped_reads
def finalize_scope_record(github: GitHub, root: Path, issue_number: int,
                          plan_comment_id: int, *, observer: ScopeObserver | None = None) -> dict[str, Any]:
    root = Path(root).resolve()
    try:
        with adc_forward_generation_session(github, issue_number):
            subject, binding, history, context = _current_history(
                github, root, issue_number, allow_pending=True,
            )
            if type(plan_comment_id) is not int or plan_comment_id < 1:
                raise ScopeRecordError("plan-comment-id must be a positive comment ID")
            if history.pending_plan is None or history.pending_plan[0] != plan_comment_id:
                applied = [row for row in _read_record_comments(github, issue_number)
                           if row[1] in {APPLIED_SCHEMA, APPLIED_SCHEMA_V2}
                           and row[2].get("plan_comment_id") == plan_comment_id]
                if len(applied) == 1:
                    if observer is not None:
                        observer(context.verified_adc, binding, history)
                    return {"status": "FINALIZED", "issue": issue_number,
                            "comment_id": applied[0][0], "scope_record_sha256": history.chain_sha256,
                            "writes_performed": 0}
                raise ScopeRecordError("plan-comment-id is not the unique pending current scope plan")
            plan_id, plan = history.pending_plan
            applied_schema = (APPLIED_SCHEMA_V2 if plan["schema"] == PLAN_SCHEMA_V2 else APPLIED_SCHEMA)
            current_head = context.commit_sha40
            if not isinstance(current_head, str) or not SHA40.fullmatch(current_head):
                raise ScopeRecordError("scope-record current HEAD must be a full commit SHA")
            evidence_head = current_head
            basis = plan["basis_head_sha40"]
            if not is_ancestor(root, basis, current_head):
                raise ScopeRecordError("scope-record basis must be an ancestor of current HEAD")
            changed = _changed_set(root, basis, current_head)
            if plan["schema"] == PLAN_SCHEMA_V2 and changed:
                created = next((row[3] for row in _read_record_comments(github, issue_number)
                                if row[0] == plan_id and row[1] == PLAN_SCHEMA_V2), None)
                if not isinstance(created, str):
                    raise ScopeRecordError("scope-record V2 plan creation timestamp is unavailable")
                _commit_times_after_plan(root, basis, evidence_head, created)
                _commit_plan_binding(root, basis, evidence_head, plan_id, plan["plan_nonce"])
            if plan["schema"] == PLAN_SCHEMA_V2:
                _validate_effective_entries_at_commit(
                    github, root, context.verified_adc.contract,
                    [*history.entries, *plan["entries"]], evidence_head,
                )
            expected = {entry["path"] for entry in plan["entries"] if entry["classification"] == "edit"}
            readonly = {entry["path"] for entry in plan["entries"] if entry["classification"] == "read-only"}
            if changed != expected or changed & readonly:
                raise ScopeRecordError("committed changed paths do not exactly match the planned edit entries")
            generated = _generated_tree_provenance(root, current_head) if any(
                path.startswith("dist/") for path in changed
            ) else None
            plan_sha = hashlib.sha256(_canonical(plan).encode("utf-8")).hexdigest()
            applied_base = {
                "schema": applied_schema,
                **subject,
                "plan_comment_id": plan_id,
                "plan_sha256": plan_sha,
                "evidence_head_sha40": evidence_head,
                "changed_paths": sorted(changed),
                "read_only_paths": sorted(readonly),
                "predecessor_comment_id": plan.get("predecessor_comment_id"),
                "predecessor_chain_sha256": history.chain_sha256,
                "generated_provenance": generated,
            }
            next_chain = hashlib.sha256(
                (history.chain_sha256 + "\n" + _canonical(applied_base)).encode("utf-8")
            ).hexdigest()
            payload = {**applied_base, "chain_sha256": next_chain}
            body = _record_body(applied_schema, payload)
            latest = _current_subject(github, root, issue_number, context.verified_adc)[2]
            _compare_subject(context, latest)
            comment_id = _append_exact(github, issue_number, body, applied_schema, APPLIED_FIELDS)
            _, after_binding, verified, after = _current_history(
                github, root, issue_number, allow_pending=False,
            )
            _compare_subject(context, after)
            if (execution_identity_digest(after_binding) != subject["binding_sha256"]
                    or verified.applied_comment_ids[-1:] != (comment_id,)
                    or verified.chain_sha256 != next_chain):
                raise ScopeRecordError("applied scope-record append failed full-chain verification")
            if observer is not None:
                observer(after.verified_adc, after_binding, verified)
            return {"status": "FINALIZED", "issue": issue_number, "comment_id": comment_id,
                    "evidence_head_sha40": evidence_head, "scope_record_sha256": next_chain,
                    "changed_paths": sorted(changed), "writes_performed": 1}
    except (ADCError, ADCPreflightError, ExecutionError, GitError, GitHubError, OSError, ValueError) as exc:
        if isinstance(exc, ScopeRecordError):
            raise
        raise ScopeRecordError(f"scope-record finalize failed: {exc}") from exc


@scoped_reads
def verify_scope_records(github: GitHub, root: Path, issue_number: int) -> dict[str, Any]:
    try:
        subject, _binding, history, _context = _current_history(
            github, Path(root).resolve(), issue_number, allow_pending=False,
        )
        return {"status": "VERIFIED", "issue": issue_number,
                "adc_comment_id": subject["adc_comment_id"], "adc_sha256": subject["adc_sha256"],
                "binding_generation": subject["binding_generation"],
                "scope_record_sha256": history.chain_sha256,
                "plan_comment_ids": list(history.plan_comment_ids),
                "applied_comment_ids": list(history.applied_comment_ids),
                "edit_paths": list(history.edit_paths), "read_only_paths": list(history.readonly_paths),
                "writes_performed": 0}
    except (ADCError, ADCPreflightError, ExecutionError, GitError, GitHubError, OSError, ValueError) as exc:
        if isinstance(exc, ScopeRecordError):
            raise
        raise ScopeRecordError(f"scope-record verify failed: {exc}") from exc


def phase_scope_digest(history: ScopeRecordHistory, requirements: set[str],
                       paths: set[str], artifact_roles: set[str]) -> str:
    relevant: list[dict[str, Any]] = []
    for record in history.records:
        for entry in record["entries"]:
            if (entry["artifact_role"] in artifact_roles
                    and (entry["requirement"] in requirements or entry["path"] in paths)):
                relevant.append({"entry": entry,
                                 "basis_head_sha40": record["basis_head_sha40"],
                                 "evidence_head_sha40": record["evidence_head_sha40"],
                                 "applied_comment_id": record["applied_comment_id"]})
    relevant.sort(key=lambda row: (row["entry"]["path"], row["entry"]["requirement"],
                                   row["applied_comment_id"]))
    return hashlib.sha256(_canonical({"records": relevant}).encode("utf-8")).hexdigest()


def phase_scope_digest_for_edge(history: ScopeRecordHistory, contract: Any,
                                source: str, target: str, *, legacy: bool = False) -> str:
    if target == "specification":
        map_roles = {"specification"}
        record_roles = {"specification"}
    elif target == "design" and source == "requirements":
        map_roles = {"design"}
        record_roles = {"design", "runtime-module"}
    elif target == "design":
        map_roles = {"specification", "design"}
        record_roles = {"specification", "design", "runtime-module"}
    else:
        map_roles = {"specification", "design", "oracle", "test", "sources", "modules"}
        record_roles = ({"specification", "design", "test-oracle", "test-source", "runtime-module"}
                        if legacy else set(ARTIFACT_ROLES))
    try:
        maps, _classifications = _parse_tables(contract)
    except ADCPreflightError as exc:
        raise ScopeRecordError(str(exc)) from exc
    requirements: set[str] = set()
    paths: set[str] = set()
    for requirement, mapping in maps.items():
        mapped_paths = {
            _path_base(value)
            for role in map_roles
            for value in mapping.get(role, ())
        }
        if mapped_paths:
            requirements.add(requirement)
            paths.update(mapped_paths)
    return phase_scope_digest(history, requirements, paths, record_roles)
