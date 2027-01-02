"""Namespace-based command-line interface for P-ASES."""

from __future__ import annotations

import argparse
import contextlib
import functools
import hashlib
import io
import json
import os
import re
import stat
import sys
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Any, Callable, NoReturn

from .adc import (
    ADCError, adc_forward_generation_session, find_proposal, inspect_adc_pointer_repair,
    inspect_adc_supersede_repair, is_ordinary_issue_target, parse_adc, propose_adc, publish_adc,
    refresh_adc_forward_generation_session, restore_adc, validate_approval_ready_adc,
    verify_adc, verify_adc_generation, verify_adc_forward_generations,
    ADCPointer, POINTER_RECORD_SENTINEL, PUBLISH_TXN_FIELDS, PUBLISH_TXN_SENTINEL,
    _latest_pointer_record, _parse_pointer_record_body, _publication_operation_id,
)
from .adc_preflight import (
    ADCPreflightError, add_request_findings, approved_path_scope, candidate_preflight,
)
from .approval_order import (
    approval_question, confirm_in_terminal, covering_review, hooks_observed, merge_scope_sha256, register_plan, request_number,
    require_recorded_approval, save_attachment,
)
from .approval_request import (
    ApprovalRequestError, check_length, contract_file, contract_link, contract_request, longest_contract_request,
    longest_review_request, other_request, plain_fact, read_summary, review_request,
)
from .admin_auth import AdminAuthError, temporary_admin_client
from .local_execution import (
    LocalExecutionError, require_isolated_device_admin_client, require_local_activation_execution,
)
from .owner_authorization import (
    BOOTSTRAP_REWORK, BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK,
    BOOTSTRAP_REWORK_RECOVERY, BOOTSTRAP_REWORK_TARGETS,
    OwnerAuthorizationError, authorize_chat_confirmed_plan, authorize_operator_reported_plan,
    authorize_plan, bind_adc_candidate_preflight, verify_adc_candidate_preflight,
    create_authorization_plan, deferred_merge_details,
    issue63_deferred_merge_details, ordinary_merge_details, pr_merge_subject_sha256, read_authorization_plan,
    refuse_chat_only_exception, resume_authorization, write_authorization_plan,
    _validate_ordinary_adc_authorization_subject, recovery_scope_sha256,
    recovery_subject_sha256, rework_scope_sha256, validate_bootstrap_rework_source,
    _check_owner_local_tty, _read_history as _verified_owner_history,
)
from .owner_authorization import capture_direct_chat_confirmation
from .delivery_run import DeliveryRun, Saved as SavedResult, Tools as RunTools
from .next_action import (
    Readers as NextReaders, State as NextState, newest_record, next_conditions, review_refusal,
)
from .plan_form import build_plan_input, check_option, command_words
from .record_refs import (
    AUTO, FOUND, RUNS, RecordError, RecordReaders, Records, argument, expand_auto, fill_arguments, fill_options,
    filled_text,
)
from .consumer_activation import (
    ConsumerActivationError, activation_checkpoint_path, activation_setup_requires_admin, activation_skip_requires_admin,
    activation_pr_requires_admin, activation_setting_inventory, read_activation_checkpoint,
    read_consumer_activation_history, verify_setup_pr_ready_to_merge, write_activation_checkpoint,
    setup_consumer_activation, verify_and_record_activation, observe_ruleset_write_denials,
    record_ruleset_write_denial,
)
from .ruleset_management import (
    RulesetManagementError, apply_ruleset_plan, build_ruleset_plan, preflight as ruleset_preflight,
    read_plan as read_ruleset_plan, read_verified_managed_policy, verify_exact_approval,
    write_plan as write_ruleset_plan,
)
from .git import (
    GitError, current_branch, discover_repository, head_sha40, worktree_clean, push_bootstrap_commit_exact,
)
from .document_format import DocumentFormatError, format_tree
from .documents import DocumentError, validate_documents
from .github import GitHub, GitHubError, ReadOnlyGitHub, conditional_reads
from .immutable_object_reads import operation_client, read_operation, use_local_objects
from .operation_metrics import current_metrics
from .execution import (
    AdoptedExecutionEpoch, ExecutionBinding, ExecutionError, ExecutionIdentity, binding_digest,
    execution_identity_base, execution_identity_context_id, execution_identity_digest,
    is_execution_epoch, read_binding,
)
from .execution_adoption import (
    ExecutionAdoptionError, adoption_path, attachment_path as adoption_attachment_path,
    append_adopted_pr_binding, apply_adoption, build_adoption_plan,
    read_execution_identity, refresh_adopted_pr_binding, verify_adopted_execution,
    read_adoption_plan, write_adoption_plan,
)
from .commit_guard import guard_status, install_guard, refresh_snapshot, uninstall_guard, write_snapshot
from .checkpoint import CheckpointError, InitialPRBaseProof, PRBinding, read_pr_binding
from .current_base import (
    CurrentBaseAdvanceEvidence, CurrentBaseError, current_base_advance_path,
    verify_current_base_advance,
)
from .main_integration import MainIntegrationError, MainIntegrationEvidence, resolve_main_integration
from .context import WorkContext
from .profile import ProfileError, canonical_project_profile_sha256, load_profile
from .gate_policy import (
    BOOTSTRAP_COHORT, BOOTSTRAP_ISSUES, BOOTSTRAP_POLICY, BOOTSTRAP_REPOSITORY,
    BootstrapResult, BootstrapSubject, GateSelection,
    GatePolicyError, bootstrap_policy_digest, choose_gate_for_new_issue, current_checkout_subject,
    evaluate_bootstrap,
    pin_gate_selection, publish_immutable_record, read_bootstrap_adc, read_bootstrap_evidence,
    read_gate_selection, read_latest_bootstrap_evidence,
    run_local_bootstrap_checks_bound,
    validate_bootstrap_pr_identity,
)
from .work import (
    WorkError, bind_work, ensure_branch, ensure_epoch_pull_request, ensure_pull_request, execution_binding_path,
    closing_issue_references, parse_issue_association,
    pr_binding_path, recover_work, verify_initial_pr_base,
)
from .audits import (
    AuditError, AuditItem, IndependentReview, IndependentReviewV2, IndependentReviewV3,
    ReviewFindingV3, ReviewUnitResult, SelfAudit, UNFIXABLE_REASON,
    provenance_limits, published_digests, read_independent_review, read_self_audit, review_comment,
    unexplained_findings, write_independent_review,
    write_self_audit,
)
from .delivery import (
    FinalDeliveryResult, PRReadback, ReadinessError, evaluate_final_delivery,
    evaluate_readiness, read_readiness, readiness_path, write_readiness,
)
from .acceptance import (
    ACCEPTANCE_POLICY_VERSION, ARTIFACT_TYPES, OBSERVATION_KINDS, AcceptanceError,
    AcceptanceObservation, AcceptanceResult, acceptance_result_path, evaluate_acceptance,
    read_acceptance_result, write_acceptance_result,
)
from .evidence_store import (
    EvidenceError, EvidenceRecord, VerificationSubject, evidence_path,
    read_evidence, read_evidence_set, write_evidence,
)
from .issue_graph import (
    IssueGraphError,
    load_split_plan,
    split_issue,
    validate_native_issue_graph,
    validate_split,
)
from .phase_evidence import (
    BOOTSTRAP_ISSUES as PHASE_EVIDENCE_BOOTSTRAP_ISSUES,
    PhaseEvidenceError,
    _check_activation,
    newest_phase_evidence_id,
    publish_phase_evidence,
    reissue_phase_receipts,
    refresh_ready_phase_evidence,
    require_unstarted_issue,
    verification_read_pass,
    verify_ordinary_issue_context,
    verify_ready_preparation,
    verify_phase_evidence,
)
from .implementation_scope import (
    ScopeRecordError, finalize_scope_record, newest_scope_plan_id, prepare_scope_record, verify_scope_records,
)
from .phase_restart import PhaseRestartError, restart_issue_phase
from .epoch_lifecycle import EpochLifecycleError, reset_execution_epoch, restore_execution_epoch
from .current_epoch import (
    _exception_candidate_kind, CurrentEpochError, epoch_paths as current_epoch_paths, read_current_epoch,
)
from .phase_rework_lifecycle import PhaseReworkLifecycleError, apply_phase_rework

from .verification_rework import (
    VerificationReworkError, verification_rework, require_rework_progress,
)
from .oracle_trace import (
    OracleDefinition, OracleTraceError, TestDefinition, validate_plan_oracles,
    validate_plan_tests,
)
from .phases import (
    Attention, IssueKind, Phase, PhaseError, PhaseState, advance, current_phase, has_phase_label,
    issue_label_names, parse_attention_labels, parse_phase_labels, resolve_issue_kind,
)
from .verification import (
    GateResult, RequiredCheckPolicy, VerificationError, VerificationResult,
    build_verification_result, evaluate_required_checks, read_verification_result,
    required_check_fork_status, verification_result_path, write_verification_result,
)
from .verification_reads import (
    command_reader,
    command_reads, saved_read_names, shared_remote_branch_sha as remote_branch_sha,
    get_only_read_pass, renew_verification_reads, shared_read_client,
    verification_read_pass as shared_read_pass, verified_reads,
)


def _validate_issue_advance_readback(issue: Any, *, original_issue: dict[str, Any],
                                    repository: str, issue_number: int,
                                    expected_labels: list[str], kind: IssueKind,
                                    target: Phase, attention: set[Any], ordinary: bool) -> None:
    """Require the post-write Issue to retain its identity and exact intended labels."""
    if not isinstance(issue, dict):
        raise CLIError("post-write Issue readback is not an object")
    expected_repository_url = f"https://api.github.com/repos/{repository}"
    repository_url = issue.get("repository_url")
    if (issue.get("number") != issue_number or issue.get("state") != "open"
            or issue.get("pull_request") is not None
            or not isinstance(repository_url, str)
            or repository_url.casefold() != expected_repository_url.casefold()
            or repository_url != original_issue.get("repository_url")
            or issue.get("body") != original_issue.get("body")):
        raise CLIError("Issue number, repository, PR identity, open state, or body changed after the label write")

    rows = issue.get("labels")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise CLIError("post-write Issue labels are malformed")
    names = [row.get("name") for row in rows]
    if (any(not isinstance(name, str) for name in names)
            or len(names) != len(set(names)) or set(names) != set(expected_labels)):
        raise CLIError("post-write Issue labels differ from the complete intended label set")
    if names.count(f"phase:{target.value}") != 1 or any(
            name.startswith("phase:") and name != f"phase:{target.value}" for name in names):
        raise CLIError("post-write Issue phase label does not match the requested transition")
    if ordinary and resolve_issue_kind(issue) is not kind:
        raise CLIError("post-write Issue kind changed during the phase transition")
    actual_attention = {name for name in names if name.startswith("attention:")}
    expected_attention = {f"attention:{item.value}" for item in attention}
    if actual_attention != expected_attention:
        raise CLIError("post-write Issue attention labels differ from the intended state")
from .verification_plan import (
    REQ_ID_PATTERN, PlanEntry, PlanError, VerificationPlan, create_plan, read_plan,
    verify_plan_sources,
)
from .path_safety import path_has_symlink
from .test_evidence import (
    MATRIX_PATH, TEST_MAP_KIND, TEST_MAP_PATH, TEST_RESULTS_TYPE, TestEvidence, TestEvidenceError, TestMap, judge_record, linked_requirements,
    parse_test_map, parse_test_results, plan_problems, results_match, state_report,
)
from .user_review import (
    COMMENT_NOTICE, FeedbackEvent, FeedbackSnapshot, ParentFeedbackSnapshot, ParentReviewSubject,
    ParentUserReviewSession, UserReviewError, UserReviewResult, UserReviewSession, UserReviewSubject,
    capture_authenticated_chat_event, evaluate_parent_user_review, feedback_digest,
    feedback_snapshot_path, merge_feedback_history, merge_parent_feedback_history,
    normalize_github_feedback, parent_feedback_snapshot_path, parent_review_session_path,
    read_feedback_snapshot, read_parent_feedback_snapshot, read_parent_review_session,
    read_review_session, reject_unattested_chat_event, evaluate_user_review,
    review_session_path, write_feedback_snapshot, write_parent_feedback_snapshot,
    write_parent_review_session, write_review_session,
    _evaluate_typed_rework_review,
)
from .owner_consent import (
    OwnerDecisionError, _comment_fingerprint, read_verified_owner_decision,
    _has_owner_decision_marker, OWNER_ID as _TRUSTED_OWNER_ID,
    REPOSITORY_ID as _TRUSTED_REPOSITORY_ID,
)

from .phase_rebaseline import PhaseRebaselineError, rebaseline_issue_phase

_ISSUE63_OWNER_ID = _TRUSTED_OWNER_ID
_ISSUE63_REPOSITORY_ID = _TRUSTED_REPOSITORY_ID
from .user_review_relay import (
    UserReviewDecisionHistory, UserReviewRelayApproval, UserReviewRelayChangeRequest,
    UserReviewRelayError, has_user_review_decision_marker,
    has_user_review_rework_recovery_marker,
    publish_operator_reported_user_review_rework_recovery, _read_user_review_history, _history_rows,
    verify_user_review_decision_history, verify_user_review_rework_history,
    verify_user_review_rework_recovery_history,
)
from .integration import (
    IntegrationError, IntegrationGateEvidence, ParentGateEvidenceComment, evaluate_parent_integration,
)
from .parent_gate import (
    PARENT_ACCEPTANCE_STEPS, PARENT_ACCEPTANCE_WORKFLOW, PARENT_CI_WORKFLOW,
    PARENT_ISSUE_CONTRACT_COMMIT, PARENT_ISSUE_CONTRACT_SOURCE, PARENT_REQUIRED_CI_JOBS,
    PARENT_TRUSTED_ACTIONS_APP_ID, PARENT_VERIFICATION_STEPS,
    _check_run_id, _load_parent_gate_evidence_from_github, _parent_adc_authority,
    _parent_contract_declaration, _parent_current_main_sha, _parent_gate_bundle_from_actions,
    _parent_gate_comment_security_fingerprint, _repository_file_reference, _validate_parent_gate_bundle,
)


class CLIError(RuntimeError):
    pass


CLI_ADVANCE_TARGETS = tuple(
    phase.value for phase in Phase if phase not in {Phase.USER_REVIEW, Phase.CLOSED}
)

def _json(value: Any) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=2)
    try:
        text.encode(getattr(sys.stdout, "encoding", None) or "utf-8")
    except UnicodeEncodeError:  # For example, a pipe on Windows. The escaped JSON has the same value.
        text = json.dumps(value, ensure_ascii=True, indent=2)
    print(text)


def _repo_root(value: str | None) -> Path:
    start = Path(value or Path.cwd()).resolve()
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    raise CLIError("could not find repository root (.git)")


def _gh(root: Path) -> GitHub:
    return GitHub(discover_repository(root))


def _read_only_github(github: GitHub | ReadOnlyGitHub) -> ReadOnlyGitHub:
    """Create or verify the GET-only transport used by independent User Review reads."""
    if type(github) is ReadOnlyGitHub:
        github.verify_read_only_scope()
        return github
    if type(github) is not GitHub:
        raise CLIError("read-only GitHub verifier route cannot be positively verified")
    reader = command_reader(github.repo)
    reader.verify_read_only_scope()
    if reader is github:
        raise CLIError("read-only GitHub verifier must be a separate client instance")
    return reader


def _positive_number(value: str) -> int:
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError("Issue number must be a positive integer")
    return int(value)


def _number_or_auto(value: str) -> int | str:
    return value if value in {AUTO, FOUND} else _positive_number(value)


def _phase_skip_reasons(values: list[str]) -> dict[str, str]:
    reasons: dict[str, str] = {}
    for raw in values:
        name, separator, reason = raw.partition("=")
        if not separator or not reason.strip() or name in reasons or name not in {"specification", "design"}:
            raise CLIError("--skip-phase must be a unique specification=reason or design=reason")
        reasons[name] = reason.strip()
    return reasons


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CLIError(f"JSON contains duplicate object key: {key}")
        result[key] = value
    return result


def _path_components_without_symlinks(path: Path, root: Path | None = None) -> bool:
    location = Path(os.path.abspath(path))
    if root is not None:
        anchor = Path(os.path.abspath(root))
        if anchor.is_symlink():
            return False
        try:
            relative = location.relative_to(anchor)
        except ValueError:
            return not location.is_symlink() and not location.parent.is_symlink()
        candidates = [anchor]
        current = anchor
        for part in relative.parts:
            current = current / part
            candidates.append(current)
        return not any(candidate.is_symlink() for candidate in candidates)
    return not location.is_symlink() and not location.parent.is_symlink()


def _read_json(path: Path, label: str, *, root: Path | None = None) -> Any:
    location = Path(path)
    if not _path_components_without_symlinks(location, root) or not location.is_file():
        raise CLIError(f"{label} must be a regular non-symlink file")
    try:
        raw = location.read_bytes()
    except OSError as exc:
        raise CLIError(f"{label} is not readable UTF-8 JSON") from exc
    return _decode_json(raw, label)


def _decode_json(raw: bytes, label: str) -> Any:
    try:
        return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise CLIError(f"{label} is not readable UTF-8 JSON") from exc


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _write_immutable(path: Path, data: bytes, *, root: Path | None = None) -> str:
    destination = Path(path)
    if not _path_components_without_symlinks(destination, root):
        raise CLIError("immutable artifact path must not traverse a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not _path_components_without_symlinks(destination, root):
        raise CLIError("immutable artifact path must not traverse a symbolic link")
    descriptor, name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
    temporary = Path(name)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, destination)
        except FileExistsError:
            if destination.is_symlink() or destination.read_bytes() != data:
                raise CLIError("immutable artifact identity exists with different bytes")
            os.utime(destination)  # The same result was recorded again, so it is the newest one.
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise CLIError("could not atomically store immutable artifact") from exc
    if destination.read_bytes() != data:
        raise CLIError("immutable artifact readback changed")
    return hashlib.sha256(data).hexdigest()


@contextlib.contextmanager
def _newest_result(path: Path) -> Iterator[None]:
    """Save one result. A result that is recorded again becomes the newest one, also with the same bytes."""
    again = os.path.lexists(path)
    yield
    if again:
        os.utime(path)


def _source_path(root: Path, name: Any) -> Path:
    if not isinstance(name, str) or not name or "\\" in name:
        raise PlanError("source name must be a canonical repository-relative path")
    windows = PureWindowsPath(name)
    if windows.is_absolute() or Path(name).is_absolute() or any(part in {"", ".", ".."} for part in name.split("/")):
        raise PlanError("source name must be a canonical repository-relative path")
    path = root
    for part in name.split("/"):
        path = path / part
        if path.is_symlink():
            raise PlanError(f"source path must not traverse a symbolic link: {name}")
    if not path.is_file():
        raise PlanError(f"frozen source file is missing: {name}")
    return path


_DECLARED_REQ = re.compile(
    rf"^\s*(?:\|\s*)?(?:#{{1,6}}\s+)?(?:[0-9]+(?:\.[0-9]+)*\s+)?"
    rf"(?:[-*+]\s*)?\[?({REQ_ID_PATTERN})\]?(?=\s|:|\||\(|$)",
    re.MULTILINE,
)
_ISSUE_REF = re.compile(r"(?:#|issues/)([1-9][0-9]*)\b", re.IGNORECASE)


def _matrix_bytes(root: Path, names: str) -> bytes:
    """Read the frozen matrix. An error names it and the test specifications of the Plan."""
    try:
        return _source_path(root, MATRIX_PATH).read_bytes()
    except (OSError, PlanError) as exc:
        raise PlanError(f"{MATRIX_PATH} is missing or unreadable, so the Plan cannot use it with the test specifications "
                        f"({names}); restore it as a readable regular file") from exc


def _require_linked_test_specification(required: set[str], test_specs: dict[str, str],
                                       source_digests: tuple[tuple[str, str, str], ...], root: Path) -> None:
    """Without a declared REQ-ID, the frozen matrix must link each test specification, and one to a required REQ-ID."""
    names = ", ".join(sorted(test_specs)) or "none"
    if MATRIX_PATH not in {name for _kind, name, _digest in source_digests}:
        raise PlanError(f"the frozen test specifications ({names}) declare no normative REQ-ID; "
                        f"freeze {MATRIX_PATH} as an oracle source, or start a line with the REQ-ID")
    matrix = _matrix_bytes(root, names)
    try:
        linked = {name: linked_requirements(text, matrix) for name, text in test_specs.items()}
    except TestEvidenceError as exc:
        raise PlanError(f"{MATRIX_PATH} is not valid UTF-8 text, so it cannot link the test specifications ({names}) "
                        "to a REQ-ID; correct the file") from exc
    unlinked = ", ".join(sorted(name for name, requirements in linked.items() if not requirements))
    if unlinked:
        raise PlanError(f"{MATRIX_PATH} links no test item of {unlinked} to a REQ-ID; add the links to the matrix, "
                        "or remove the test specification from the sources")
    if not any(requirements & required for requirements in linked.values()):
        raise PlanError(f"{MATRIX_PATH} links no test item of the frozen test specifications ({names}) to a required "
                        "REQ-ID; freeze the test specification that defines the linked test items")


def _normative_req_ids(contract: Any, source_digests: tuple[tuple[str, str, str], ...], root: Path) -> tuple[str, ...]:
    """Return the requirements of the contract and the sources. One test specification must cover one of them."""
    found: set[str] = set(contract.requirement_ids)
    test_spec_ids: set[str] = set()
    test_specs: dict[str, str] = {}
    for kind, name, _digest in source_digests:
        if kind not in {"specification", "test_specification"}:
            continue
        try:
            text = _source_path(root, name).read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise PlanError(f"normative source is unreadable: {name}") from exc
        declared = set(_DECLARED_REQ.findall(text))
        found.update(declared)
        if kind == "test_specification":
            test_spec_ids.update(declared)
            test_specs[name] = text
    if not test_spec_ids:
        _require_linked_test_specification(found, test_specs, source_digests, root)
    return tuple(sorted(found))


def _plans_root(root: Path, issue_number: int) -> Path:
    return root / ".p_ases" / "plans" / str(issue_number)


def _trace_path(root: Path, plan: VerificationPlan) -> Path:
    return _plans_root(root, plan.issue_number) / f"{plan.sha256}.trace.json"


def _trace_payload(plan: VerificationPlan, oracles: tuple[OracleDefinition, ...],
                   tests: tuple[TestDefinition, ...]) -> bytes:
    value = {
        "oracles": [item.as_dict() for item in sorted(oracles, key=lambda item: item.oracle_id)],
        "plan_sha256": plan.sha256,
        "schema": "PASES_VERIFICATION_TRACE_V1",
        "trace_sha256": plan.oracle_test_trace_sha256,
        "tests": [item.as_dict() for item in sorted(tests, key=lambda item: (item.req_id, item.test_id, item.target))],
    }
    return _canonical(value) + b"\n"


def _trace_digest(oracles: tuple[OracleDefinition, ...], tests: tuple[TestDefinition, ...]) -> str:
    value = {
        "oracles": [item.as_dict() for item in sorted(oracles, key=lambda item: item.oracle_id)],
        "schema": "PASES_VERIFICATION_TRACE_V1",
        "tests": [item.as_dict() for item in sorted(tests, key=lambda item: (item.req_id, item.test_id, item.target))],
    }
    return hashlib.sha256(_canonical(value)).hexdigest()


def _load_plan(root: Path, repository: str, issue_number: int, plan_path: Path, verified_adc: Any
               ) -> tuple[VerificationPlan, tuple[str, ...], tuple[OracleDefinition, ...], tuple[TestDefinition, ...]]:
    try:
        plan = read_plan(_safe_file_bytes(Path(plan_path), "frozen Verification Plan", root=root))
    except (AttributeError, KeyError, OSError, PlanError, RecursionError, TypeError, ValueError) as exc:
        raise PlanError(f"frozen Verification Plan is missing or invalid: {exc}") from exc
    pointer = verified_adc.pointer
    if (plan.repository != repository or plan.issue_number != issue_number
            or plan.adc_comment_id != pointer.comment_id or plan.adc_sha256 != pointer.sha256):
        raise PlanError("frozen Plan belongs to a different repository, Issue, or current approved ADC")
    source_digests = verify_plan_sources(root, plan)
    trace_path = _trace_path(root, plan)
    trace_bytes = _safe_file_bytes(trace_path, "frozen Oracle/Test trace", root=root)
    raw = _read_json(trace_path, "frozen Oracle/Test trace", root=root)
    if (not isinstance(raw, dict) or set(raw) != {"oracles", "plan_sha256", "schema", "tests", "trace_sha256"}
            or raw.get("schema") != "PASES_VERIFICATION_TRACE_V1" or raw.get("plan_sha256") != plan.sha256
            or raw.get("trace_sha256") != plan.oracle_test_trace_sha256
            or not isinstance(raw.get("oracles"), list) or not isinstance(raw.get("tests"), list)):
        raise PlanError("frozen Oracle/Test trace does not match the Verification Plan")
    if _canonical(raw) + b"\n" != trace_bytes:
        raise PlanError("frozen Oracle/Test trace bytes changed or became noncanonical after Plan creation")
    oracles = tuple(OracleDefinition.from_dict(item) for item in raw["oracles"])
    tests = tuple(TestDefinition.from_dict(item) for item in raw["tests"])
    if _trace_digest(oracles, tests) != plan.oracle_test_trace_sha256:
        raise PlanError("frozen Oracle/Test definitions changed after Plan creation")
    required = _normative_req_ids(verified_adc.contract, source_digests, root)
    validate_plan_oracles(plan, required, {item.oracle_id: item for item in oracles})
    validate_plan_tests(plan, tests, source_digests)
    return plan, required, oracles, tests


def _safe_file_bytes(path: Path, label: str, *, root: Path | None = None) -> bytes:
    if not _path_components_without_symlinks(path, root) or not path.is_file():
        raise CLIError(f"{label} must be a regular non-symlink file")
    return path.read_bytes()


def _subject(repository: str, issue_number: int, pr_number: int, head_sha40: str,
             verified_adc: Any, plan: VerificationPlan) -> VerificationSubject:
    pointer = verified_adc.pointer
    if plan.repository != repository or plan.issue_number != issue_number:
        raise PlanError("Plan and requested Verification subject identify different repository/Issue")
    return VerificationSubject(repository, issue_number, pr_number, pointer.comment_id,
                                pointer.sha256, plan.sha256, head_sha40).validate()


def _readback_current_pr(github: GitHub, subject: VerificationSubject) -> dict[str, Any]:
    """Fail closed unless GitHub's current PR is the exact open same-repository subject."""
    try:
        row = github.pull_request(subject.pr_number)
    except GitHubError as exc:
        raise CLIError(f"current GitHub PR readback failed: {exc}") from exc
    base = row.get("base") if isinstance(row, dict) else None
    head = row.get("head") if isinstance(row, dict) else None
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    base_name = base_repo.get("full_name") if isinstance(base_repo, dict) else None
    head_name = head_repo.get("full_name") if isinstance(head_repo, dict) else None
    base_ref = base.get("ref") if isinstance(base, dict) else None
    head_ref = head.get("ref") if isinstance(head, dict) else None
    base_sha = base.get("sha") if isinstance(base, dict) else None
    head_sha = head.get("sha") if isinstance(head, dict) else None
    body = row.get("body") if isinstance(row, dict) else None
    if (not isinstance(row, dict) or row.get("number") != subject.pr_number
            or row.get("state") != "open" or row.get("draft") is not False
            or not isinstance(base_ref, str) or not base_ref.strip()
            or not isinstance(head_ref, str) or not head_ref.strip()
            or not isinstance(base_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", base_sha)
            or not isinstance(head_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", head_sha)
            or not isinstance(base_name, str) or base_name.casefold() != subject.repository.casefold()
            or not isinstance(head_name, str) or head_name.casefold() != subject.repository.casefold()):
        raise CLIError("current PR is closed, draft, forked, cross-repository, or has incomplete base/head identity")
    if head_sha != subject.pr_head_sha40:
        raise CLIError("Verification subject HEAD differs from the current GitHub PR HEAD")
    if not isinstance(body, str):
        raise CLIError("current PR body is missing; Issue closing association cannot be verified")
    try:
        association_mode = parse_issue_association(body, subject.issue_number)
    except WorkError as exc:
        raise CLIError(f"current PR Issue association is invalid: {exc}") from exc
    return {
        "number": subject.pr_number,
        "state": "open",
        "draft": False,
        "repository": subject.repository.casefold(),
        "base_ref": base_ref,
        "base_sha": base_sha,
        "head_ref": head_ref,
        "head_sha": head_sha,
        "body": body,
        "association_mode": association_mode,
        "close_on_merge": association_mode == "auto_close",
    }


def _require_same_pr_readback(github: GitHub, subject: VerificationSubject,
                              initial: dict[str, Any]) -> None:
    current = _readback_current_pr(github, subject)
    if current != initial:
        raise CLIError("GitHub PR identity/base/head changed during Verification; result is stale")


def _result_comment(kind: str, value: dict[str, Any]) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    marker = "PASES_VERIFICATION_RESULT_V1" if kind == "verification" else "PASES_ACCEPTANCE_RESULT_V1"
    return f"<!-- {marker} -->\n\n```json\n{payload}\n```"


def _matching_immutable_evidence_comments(
        github: GitHub, issue_number: int, body: str) -> tuple[list[dict[str, Any]], int]:
    """Check immutable evidence uniqueness without materializing Issue history.

    Before publishing there is no trusted direct comment ID, so the complete
    Issue comment range is required to prove that no identical body exists.
    A moving or incomplete snapshot must never authorize another POST.
    """
    issue = github.issue(issue_number)
    count = issue.get("comments") if isinstance(issue, dict) and issue.get("number") == issue_number else None
    if type(count) is not int or count < 0:
        raise CLIError("immutable evidence scan requires a valid current Issue comment count")
    matches: list[dict[str, Any]] = []
    seen = 0
    for page in github.issue_comment_pages_newest(issue_number, count):
        if not isinstance(page, list):
            raise CLIError("immutable evidence comment page is malformed")
        for row in page:
            if (not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] < 1
                    or not isinstance(row.get("body"), str)):
                raise CLIError("immutable evidence comment is malformed")
            seen += 1
            if row["body"] == body:
                matches.append(row)
                if len(matches) > 1:
                    raise CLIError("identical immutable evidence comments are duplicated")
    if seen != count:
        raise CLIError("immutable evidence comment page count differs from Issue snapshot")
    latest = github.issue(issue_number)
    if (not isinstance(latest, dict) or latest.get("number") != issue_number
            or latest.get("comments") != count):
        raise CLIError("Issue comment count changed during immutable evidence scan")
    return matches, count


def _publish_once(github: GitHub, issue_number: int, body: str) -> int:
    existing, count = _matching_immutable_evidence_comments(github, issue_number, body)
    if existing:
        comment_id = existing[0]["id"]
    else:
        # A concurrent comment after the completed scan cannot be treated as
        # proof that the original no-match result still holds.
        if github.issue(issue_number).get("comments") != count:
            raise CLIError("Issue comments changed before immutable evidence publication")
        try:
            created = github.create_issue_comment(issue_number, body)
            comment_id = created["id"]
        except GitHubError:
            recovered, _ = _matching_immutable_evidence_comments(github, issue_number, body)
            if len(recovered) != 1:
                raise
            comment_id = recovered[0]["id"]
    if type(comment_id) is not int or comment_id < 1:
        raise CLIError("GitHub comment readback has an invalid Comment ID")
    readback = github.issue_comment(issue_number, comment_id)
    expected_issue_url = f"https://api.github.com/repos/{github.repo}/issues/{issue_number}"
    if readback.get("body") != body or readback.get("issue_url") != expected_issue_url:
        raise CLIError("published evidence comment did not match exact issue/body readback")
    return comment_id


def _exact_published(github: GitHub, issue_number: int, body: str) -> int | None:
    matches, _ = _matching_immutable_evidence_comments(github, issue_number, body)
    if not matches:
        return None
    comment_id = matches[0]["id"]
    readback = github.issue_comment(issue_number, comment_id)
    if readback.get("body") != body:
        raise CLIError("published evidence comment changed during readback")
    return comment_id

def _blocked_result(reasons: list[str] | tuple[str, ...], subject: VerificationSubject | None = None,
                    *, comment_notice: str | None = None, record_problem: dict[str, Any] | None = None) -> int:
    _json({"status": "BLOCKED", "subject": None if subject is None else subject.as_dict(),
           "subject_sha256": None if subject is None else subject.sha256,
           "reasons": list(reasons) or ["required evidence is unavailable"],
           **({} if comment_notice is None else {"comment_notice": comment_notice}),
           **({} if record_problem is None else {"record_problem": record_problem}), "evidence_refs": []})
    return 2


def _frozen_test_map(root: Path, plan: VerificationPlan) -> TestMap | None:
    """Read the frozen test map. A repository that has one must freeze it."""
    names = [name for kind, name, _digest in plan.source_digests if kind == TEST_MAP_KIND]
    if names not in ([], [TEST_MAP_PATH]):
        raise PlanError(f"the test map must be {TEST_MAP_PATH}")
    if not names:
        if os.path.lexists(root / TEST_MAP_PATH):
            raise PlanError(f"{TEST_MAP_PATH} exists, so the Plan must freeze it as the source kind {TEST_MAP_KIND}")
        return None
    if MATRIX_PATH not in {name for _kind, name, _digest in plan.source_digests}:
        raise PlanError(f"a Plan with the test map must also freeze {MATRIX_PATH}")
    return parse_test_map(_source_path(root, TEST_MAP_PATH).read_bytes(), _source_path(root, MATRIX_PATH).read_bytes())


def _test_results_path(root: Path, issue_number: int, digest: str) -> Path:
    return root / ".p_ases" / "test-results" / str(issue_number) / f"{digest}.json"


def _test_evidence(root: Path, plan: VerificationPlan, records: tuple[EvidenceRecord, ...]) -> TestEvidence:
    stored: dict[str, bytes] = {}
    for digest in {record.output_sha256 for record in records if record.evidence_type == TEST_RESULTS_TYPE}:
        path = _test_results_path(root, plan.issue_number, digest)
        if os.path.lexists(path):
            stored[digest] = _safe_file_bytes(path, "stored test results", root=root)
    return TestEvidence(_frozen_test_map(root, plan), stored)


def _with_source_digest(item: Any, source_rows: tuple[tuple[str, str, str], ...]) -> Any:
    """Add the digest of a frozen source to an Oracle or a test that names only the source."""
    if not isinstance(item, dict) or "source_sha256" in item:
        return item
    digests = {digest for _kind, name, digest in source_rows if name == item.get("source_ref")}
    if len(digests) != 1:
        raise PlanError(f"source_ref is not a source of this Plan, so its digest is unknown: {item.get('source_ref')}")
    return {**item, "source_sha256": digests.pop()}


def _verification_plan(args: argparse.Namespace, repository: str, root: Path, github: GitHub,
                       *, check: bool = False) -> int:
    """Create the immutable Plan. With ``check``, every check runs and nothing is saved."""
    verified_adc = verify_adc(github, args.issue)
    if verified_adc.pointer.state != "approved":
        raise CLIError("Verification Plan requires the current approved ADC")
    value = _read_json(args.input, "Verification Plan input", root=root)
    if not isinstance(value, dict) or set(value) != {"entries", "oracles", "sources", "tests"}:
        raise CLIError("Plan input must contain exactly sources, entries, oracles, and tests")
    if any(not isinstance(value[key], list) for key in ("sources", "entries", "oracles", "tests")):
        raise CLIError("Plan input sources, entries, oracles, and tests must be arrays")
    sources: list[tuple[str, str, str]] = []
    test_specs = ", ".join(sorted(str(item.get("name")) for item in value["sources"] if isinstance(item, dict)
                                  and item.get("kind") == "test_specification")) or "none"
    for item in value["sources"]:
        if not isinstance(item, dict) or set(item) != {"kind", "name"}:
            raise CLIError("Plan source entries must contain exactly kind and name")
        kind, name = item["kind"], item["name"]
        data = _matrix_bytes(root, test_specs) if name == MATRIX_PATH else _source_path(root, name).read_bytes()
        sources.append((kind, name, hashlib.sha256(data).hexdigest()))
    source_rows = tuple(sorted(sources))
    entries = tuple(PlanEntry.from_dict(item) for item in value["entries"])
    oracles = tuple(OracleDefinition.from_dict(_with_source_digest(item, source_rows)) for item in value["oracles"])
    tests = tuple(TestDefinition.from_dict(_with_source_digest(item, source_rows)) for item in value["tests"])
    trace_sha256 = _trace_digest(oracles, tests)
    required = _normative_req_ids(verified_adc.contract, source_rows, root)
    plan = create_plan(
        repository=repository, issue_number=args.issue, adc_comment_id=verified_adc.pointer.comment_id,
        adc_sha256=verified_adc.pointer.sha256, source_digests=source_rows, entries=entries,
        required_req_ids=required, oracle_test_trace_sha256=trace_sha256,
    )
    validate_plan_oracles(plan, required, {item.oracle_id: item for item in oracles})
    validate_plan_tests(plan, tests, source_rows)
    test_map = _frozen_test_map(root, plan)
    if problems := plan_problems(plan, test_map):
        raise PlanError("the Plan does not match the test map: " + "; ".join(problems))
    plan_path = _plans_root(root, args.issue) / f"{plan.sha256}.json"
    trace_path = _trace_path(root, plan)
    if not check:
        _write_immutable(plan_path, plan.to_bytes(), root=root)
        _write_immutable(trace_path, _trace_payload(plan, oracles, tests), root=root)
    _json({"status": "READY_FOR_EVIDENCE", "issue": args.issue, "adc_comment_id": plan.adc_comment_id,
           "adc_sha256": plan.adc_sha256, "plan_sha256": plan.sha256,
           "plan_path": str(plan_path), "required_req_ids": list(required),
           "source_digests": [{"kind": k, "name": n, "sha256": d} for k, n, d in plan.source_digests],
           "test_evidence": state_report(plan, test_map),
           "evidence_refs": [str(plan_path), str(trace_path)], "reasons": []})
    return 0


def _verification_plan_form(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    """Write the input of a Plan from the traceability matrix. The author checks it before the Plan is frozen."""
    verified_adc = verify_adc(github, args.issue)
    if verified_adc.pointer.state != "approved":
        raise CLIError("the input of a Plan requires the current approved ADC")

    @functools.cache
    def read(name: str) -> str:
        if name == MATRIX_PATH:
            return _matrix_bytes(root, "not read yet").decode("utf-8", errors="strict")
        return _source_path(root, name).read_text(encoding="utf-8", errors="strict")

    test_map = (parse_test_map(_source_path(root, TEST_MAP_PATH).read_bytes(), read(MATRIX_PATH).encode("utf-8"))
                if os.path.lexists(root / TEST_MAP_PATH) else None)
    value = build_plan_input(
        verified_adc.contract.requirement_ids, read, _DECLARED_REQ.findall, test_map, environment=args.environment,
        target=args.target or args.environment, test_command=command_words(args.test_command),
        checks=args.check, manual_checks=args.manual_check, check_tests=args.check_tests)
    _write_immutable(args.output, json.dumps(value, ensure_ascii=False, indent=1).encode("utf-8") + b"\n", root=root)
    _json({"status": "FORM", "issue": args.issue, "path": str(args.output), "sources": value["sources"],
           "entries": len(value["entries"]), "contract_requirements": sorted(verified_adc.contract.requirement_ids),
           "reasons": [], "evidence_refs": [str(args.output)]})
    return 0


def _verification_collect(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    verified_adc = verify_adc(github, args.issue)
    _require_current_adopted_generation(github, root, repository, args.issue, verified_adc)
    plan, _required, _oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified_adc)
    subject = _subject(repository, args.issue, args.pr, args.head, verified_adc, plan)
    pr_readback = _readback_current_pr(github, subject)
    value = _read_json(args.observation, "external execution observation", root=root)
    output_file = args.test_results if args.test_results is not None else args.output_file
    if args.output_file is not None:
        if args.test_results is not None:
            raise CLIError("give --output-file or --test-results, not both")
        digest = hashlib.sha256(_safe_file_bytes(args.output_file, "output of the run", root=root)).hexdigest()
        if isinstance(value, dict) and value.get("output_sha256", digest) != digest:
            raise CLIError("output_sha256 must be the digest of the output file")
    if isinstance(value, dict) and "output_sha256" not in value and output_file is not None:
        value = {**value, "output_sha256": hashlib.sha256(
            _safe_file_bytes(output_file, "output of the run", root=root)).hexdigest()}
    record, digest, refs = _store_observation(root, plan, subject, value, args.test_results)
    _require_same_pr_readback(github, subject, pr_readback)
    _json({"status": "EVIDENCE_RECORDED", "subject": subject.as_dict(), "subject_sha256": subject.sha256,
           "outcome": record.outcome, "evidence_sha256": digest, "evidence_refs": refs, "reasons": []})
    return 0 if record.outcome == "PASS" else 2


def _store_observation(root: Path, plan: VerificationPlan, subject: VerificationSubject, value: Any,
                       test_results: Path | None) -> tuple[EvidenceRecord, str, list[str]]:
    """Check one observation against the Plan and its test results, and save it as Evidence."""
    expected = {
        "command", "entry_key", "environment", "evidence_type", "exit_status", "manual_procedure",
        "observed_at", "outcome", "output_sha256", "runner_source",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise CLIError("external execution observation has unknown or missing fields")
    record = EvidenceRecord(
        subject=subject, entry_key=value["entry_key"], evidence_type=value["evidence_type"],
        command=tuple(value["command"]) if isinstance(value["command"], list) else value["command"],
        manual_procedure=value["manual_procedure"], environment=value["environment"],
        runner_source=value["runner_source"], observed_at=value["observed_at"], outcome=value["outcome"],
        exit_status=value["exit_status"], output_sha256=value["output_sha256"],
    ).validate()
    entry = next((item for item in plan.entries if "|".join((item.req_id, item.oracle_id, item.test_id, item.target)) == record.entry_key), None)
    if (entry is None or record.environment != entry.environment or record.command != entry.command
            or record.manual_procedure != entry.manual_procedure or record.evidence_type not in entry.evidence_required):
        raise CLIError("external observation identity does not match the frozen Plan entry")
    if (record.evidence_type == TEST_RESULTS_TYPE) != (test_results is not None):
        raise CLIError(f"--test-results is required for {TEST_RESULTS_TYPE} evidence and for no other type")
    refs = []
    if test_results is not None:
        data = _safe_file_bytes(test_results, "test results", root=root)
        if hashlib.sha256(data).hexdigest() != record.output_sha256:
            raise CLIError("output_sha256 must be the digest of the test results")
        if not results_match(record, parse_test_results(data)):
            raise CLIError("the test results belong to another run or another HEAD")
        failed, unproven = judge_record(
            record, entry.test_id, TestEvidence(_frozen_test_map(root, plan), {record.output_sha256: data}))
        if record.outcome == "PASS" and (failed or unproven):
            raise CLIError("the test results do not support PASS: " + "; ".join(failed + unproven))
        results_path = _test_results_path(root, plan.issue_number, record.output_sha256)
        _write_immutable(results_path, data, root=root)
        refs.append(str(results_path))
    path = evidence_path(root / ".p_ases" / "evidence", record)
    digest = write_evidence(path, record)
    readback = read_evidence(path)
    if readback != record:
        raise CLIError("Evidence readback changed")
    return record, digest, [str(path), *refs]


@verified_reads
def _calculate_verification(args: argparse.Namespace, repository: str, root: Path, github: GitHub
                             ) -> tuple[VerificationResult, list[str]]:
    if (metrics := current_metrics()) is not None:
        metrics.stage("verification", 1)
    verified_adc = verify_adc(github, args.issue)
    _require_current_adopted_generation(github, root, repository, args.issue, verified_adc)
    plan, _required, _oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified_adc)
    subject = _subject(repository, args.issue, args.pr, args.head, verified_adc, plan)
    pr_readback = _readback_current_pr(github, subject)
    execution_identity = _read_execution_identity(github, root, repository, args.issue, verified_adc)
    scope_report = approved_path_scope(root, verified_adc, execution_identity, github)
    if scope_report["status"] != "PASS":
        raise CLIError("approved ADC scope audit blocked Verification: "
                       + "; ".join(scope_report.get("blockers", ())))
    binding_path = pr_binding_path(root, args.issue, github=github)
    pr_binding = read_pr_binding(binding_path)
    if pr_binding.pr_head_sha40 != args.head:
        raise CLIError("PRBinding HEAD differs from the exact Verification subject")
    raw_pr = github.pull_request(args.pr)
    current_base_evidence = _current_base_evidence_for_pr(
        root, github, repository, args.issue, execution_identity, pr_binding, raw_pr,
    )
    records = read_evidence_set(root / ".p_ases" / "evidence", subject)
    try:
        config_value = _read_json(root / ".agent" / "project.json", "project Required Check configuration", root=root)
        policy = RequiredCheckPolicy.from_project_config(config_value)
        check_runs = github.check_runs_for_ref(args.head)
        forked = required_check_fork_status(policy, check_runs, subject=subject, expected_repository=repository)
        if forked is None:
            check_result = GateResult("BLOCKED", ("exact PR/fork provenance is missing from Check Run readback",), subject).validate()
        else:
            check_result = evaluate_required_checks(
                policy, check_runs, subject=subject, expected_repository=repository,
                response_repository=repository, head_sha40=args.head, is_fork=forked,
            )
    except (CLIError, VerificationError, GitHubError) as exc:
        policy = None
        check_result = GateResult("BLOCKED", (f"Required Checks could not be verified: {exc}",), subject).validate()
    # Detect source edits that raced the GitHub read before freezing the result.
    verify_plan_sources(root, plan)
    test_evidence = _test_evidence(root, plan, records)
    if (report := getattr(args, "test_state_report", None)) is not None:
        report.update(state_report(plan, test_evidence.test_map))
    result = build_verification_result(plan, subject, records, check_result, policy, test_evidence)
    if isinstance(current_base_evidence, (MainIntegrationEvidence, InitialPRBaseProof)):
        result = replace(
            result,
            evidence_sha256s=tuple(sorted(set((*result.evidence_sha256s, current_base_evidence.sha256)))),
        ).validate()
    _require_same_pr_readback(github, subject, pr_readback)
    final_execution_identity = _read_execution_identity(github, root, repository, args.issue, verified_adc)
    final_pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
    final_base_evidence = _current_base_evidence_for_pr(
        root, github, repository, args.issue, final_execution_identity, final_pr_binding,
        github.pull_request(args.pr),
    )
    if (final_execution_identity != execution_identity or final_pr_binding != pr_binding
            or final_base_evidence != current_base_evidence):
        raise CLIError("execution identity, PRBinding, or current-base evidence changed during Verification")
    evidence_root = root / ".p_ases" / "evidence"
    evidence_refs = [str(evidence_path(evidence_root, record)) for record in records]
    if isinstance(current_base_evidence, MainIntegrationEvidence) and current_base_evidence.comment_id is not None:
        evidence_refs.append(f"issue-comment:{current_base_evidence.comment_id}")
    elif isinstance(current_base_evidence, CurrentBaseAdvanceEvidence):
        evidence_refs.append(str(current_base_advance_path(root, args.issue)))
    return result, evidence_refs


def _verification_gate(args: argparse.Namespace, repository: str, root: Path, github: GitHub,
                       *, persist: bool, only_pass: bool = False) -> int:
    args.test_state_report = {}
    result, evidence_refs = _calculate_verification(args, repository, root, github)
    subject = result.subject
    result_path = verification_result_path(root / ".p_ases" / "verification", result)
    if persist and not (only_pass and result.status != "PASS"):
        _readback_current_pr(github, subject)
        with _newest_result(result_path):
            write_verification_result(result_path, result)
        body = _result_comment("verification", result.as_json())
        pr_before_publish = _readback_current_pr(github, subject)
        comment_id = _publish_once(github, args.issue, body)
        _require_same_pr_readback(github, subject, pr_before_publish)
        evidence_refs.extend((str(result_path), f"issue-comment:{comment_id}"))
    output = result.as_json()
    output["evidence_refs"] = evidence_refs
    output["test_evidence"] = args.test_state_report
    output["reasons"] = list(result.reasons)
    _json(output)
    return 0 if result.status == "PASS" else 2


def _verification_published(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    result = read_verification_result(args.result)
    if result.subject.repository != repository or result.subject.issue_number != args.issue:
        raise CLIError("Verification result belongs to a different repository or Issue")
    plan_path = _plans_root(root, args.issue) / f"{result.subject.plan_sha256}.json"
    current_args = argparse.Namespace(issue=args.issue, pr=result.subject.pr_number,
                                      head=result.subject.pr_head_sha40, plan=plan_path)
    current, _ = _calculate_verification(current_args, repository, root, github)
    if current != result:
        raise CLIError("Verification result is stale relative to current ADC, Plan, Evidence, Check policy, or Check Runs")
    body = _result_comment("verification", result.as_json())
    pr_before_readback = _readback_current_pr(github, result.subject)
    comment_id = _exact_published(github, args.issue, body)
    if comment_id is None:
        return _blocked_result(("exact Verification result comment is not present on the Issue",), result.subject)
    _require_same_pr_readback(github, result.subject, pr_before_readback)
    _json({"status": "PUBLISHED", "subject": result.subject.as_dict(), "subject_sha256": result.subject.sha256,
           "result_sha256": result.sha256, "comment_id": comment_id,
           "evidence_refs": [str(args.result), f"issue-comment:{comment_id}"], "reasons": []})
    return 0


def _acceptance_template(args: argparse.Namespace, repository: str, root: Path, github: GitHub,
                         *, folder: Path | None = None) -> int:
    """Write the Acceptance input from the stored Evidence. With ``folder``, its digest names the file."""
    verified_adc = verify_adc(github, args.issue)
    _require_current_adopted_generation(github, root, repository, args.issue, verified_adc)
    plan, _required, _oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified_adc)
    subject = _subject(repository, args.issue, args.pr, args.head, verified_adc, plan)
    pr_readback = _readback_current_pr(github, subject)
    try:
        identity = _read_execution_identity(github, root, repository, args.issue, verified_adc)
        baseline = execution_identity_base(identity)[1]
    except (CLIError, ExecutionError, OSError):
        baseline = None
    observations, missing = _observations_from_evidence(
        root, subject, _acceptance_kinds(args.artifact_type), baseline)
    template = _acceptance_template_value(
        args.artifact_type, subject, [row.as_dict() for row in observations],
        baseline if args.artifact_type == "bug_fix" else None)
    data = _canonical(template) + b"\n"
    if folder is not None:
        args.output = folder / f"acceptance-{hashlib.sha256(data).hexdigest()}.json"
    _write_immutable(args.output, data, root=root)
    _require_same_pr_readback(github, subject, pr_readback)
    _json({"status": "PREPARED", "subject": subject.as_dict(), "subject_sha256": subject.sha256,
           "artifact_type": args.artifact_type, "policy_version": ACCEPTANCE_POLICY_VERSION,
           "missing_observations": missing, "evidence_refs": [str(args.output)], "reasons": []})
    return 0


def _observations_from_evidence(root: Path, subject: VerificationSubject, kinds: list[str],
                                baseline_sha40: str | None
                                ) -> tuple[list[AcceptanceObservation], list[dict[str, str]]]:
    """Select one clear stored observation for each kind; report every other kind.

    The newest record counts for each Plan entry, as in Verification. Entries
    that disagree about one kind are ambiguous, so no outcome is preferred.
    """
    evidence_root = (root / ".p_ases" / "evidence").absolute()
    records = read_evidence_set(evidence_root, subject)
    observations: list[AcceptanceObservation] = []
    missing: list[dict[str, str]] = []

    def observed(record: EvidenceRecord) -> datetime:
        return datetime.fromisoformat(record.observed_at.replace("Z", "+00:00"))

    for kind in kinds:
        entries: dict[str, list[EvidenceRecord]] = {}
        for record in records:
            if record.evidence_type == kind:
                entries.setdefault(record.entry_key, []).append(record)
        latest = [record for rows in entries.values() for record in rows
                  if observed(record) == max(observed(row) for row in rows)]
        revision = baseline_sha40 if kind == "red_before" else subject.pr_head_sha40
        if not latest:
            reason = "no stored evidence for the exact subject"
        elif len(latest) != len(entries) or len({record.outcome for record in latest}) != 1:
            reason = "the newest evidence is ambiguous"
        elif latest[0].outcome not in {"PASS", "FAIL", "BLOCKED"}:
            reason = f"the newest evidence is {latest[0].outcome}"
        elif revision is None:
            reason = "the start commit of the work is unavailable"
        else:
            record = max(sorted(latest, key=lambda row: row.entry_key), key=observed)
            observations.append(AcceptanceObservation(
                kind, subject, revision, record.outcome, record.evidence_sha256,
                evidence_path(evidence_root, record).relative_to(root.absolute()).as_posix()))
            continue
        missing.append({"kind": kind, "reason": reason})
    return observations, missing


def _acceptance_kinds(artifact_type: str) -> list[str]:
    return {
        "spec_change": ["acceptance_criteria"],
        "design_change": ["acceptance_criteria"],
        "bug_fix": ["red_before", "green_after"],
        "documentation_only": ["link_validation", "acceptance_criteria"],
        "formatting_only": ["link_validation", "semantic_unchanged"],
        "test_improvement": ["oracle_validation"],
        "feature_gui": ["gui_verification"],
        "feature_e2e": ["e2e_verification"],
        "feature_manual": ["manual_verification"],
    }[artifact_type]


def _acceptance_template_value(artifact_type: str, subject: VerificationSubject,
                               observations: list[dict[str, Any]], baseline_sha40: str | None) -> dict[str, Any]:
    return {
        "artifact_type": artifact_type,
        "baseline_sha40": baseline_sha40,
        "observations": observations,
        "policy_version": ACCEPTANCE_POLICY_VERSION,
        "required_observation_kinds": _acceptance_kinds(artifact_type),
        "schema": "PASES_ACCEPTANCE_INPUT_V1",
        "subject": subject.as_dict(),
    }


def _unaccepted_dependencies(github: GitHub, contract: Any) -> tuple[str, ...]:
    section = getattr(contract, "section", None)
    if not callable(section):
        return ()
    try:
        text = section("Dependencies")
    except (KeyError, ValueError):
        text = ""
    numbers = sorted({int(value) for value in _ISSUE_REF.findall(text)})
    pending: list[str] = []
    for number in numbers:
        try:
            issue = github.issue(number)
        except GitHubError as exc:
            pending.append(f"WAITING_DEPENDENCY #{number}: GitHub readback failed ({exc})")
            continue
        if not isinstance(issue, dict) or issue.get("number") != number or issue.get("state") != "closed":
            pending.append(f"WAITING_DEPENDENCY #{number}: dependency Issue is not accepted/closed")
    return tuple(pending)


@verified_reads
def _calculate_acceptance(args: argparse.Namespace, repository: str, root: Path, github: GitHub,
                          template: dict[str, Any]) -> tuple[AcceptanceResult, list[str]]:
    if (metrics := current_metrics()) is not None:
        metrics.stage("acceptance", 1)
    verified_adc = verify_adc(github, args.issue)
    plan, required, oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified_adc)
    subject = _subject(repository, args.issue, args.pr, args.head, verified_adc, plan)
    pr_readback = _readback_current_pr(github, subject)
    expected = {"artifact_type", "baseline_sha40", "observations", "policy_version", "required_observation_kinds", "schema", "subject"}
    if not isinstance(template, dict) or set(template) != expected or template.get("schema") != "PASES_ACCEPTANCE_INPUT_V1":
        raise CLIError("Acceptance input has unknown/missing fields or schema")
    if (template["artifact_type"] != args.artifact_type or template["policy_version"] != ACCEPTANCE_POLICY_VERSION
            or template["required_observation_kinds"] != _acceptance_kinds(args.artifact_type)
            or VerificationSubject.from_dict(template["subject"]) != subject
            or not isinstance(template["observations"], list)):
        raise CLIError("Acceptance input is stale or does not match the selected artifact/subject")
    observations = tuple(AcceptanceObservation.from_dict(item) for item in template["observations"])
    evidence_root = (root / ".p_ases" / "evidence").absolute()
    verification_records = read_evidence_set(evidence_root, subject)
    evidence_paths = {evidence_path(evidence_root, record).absolute() for record in verification_records}
    evidence_by_digest = {record.evidence_sha256: record for record in verification_records}
    for observation in observations:
        reference = Path(observation.reference)
        if not reference.is_absolute():
            reference = root / reference
        absolute_reference = Path(os.path.abspath(reference))
        try:
            if os.path.commonpath((str(evidence_root), str(absolute_reference))) != str(evidence_root):
                raise CLIError("Acceptance Evidence reference must stay inside the exact-subject Evidence store")
        except ValueError as exc:
            raise CLIError("Acceptance Evidence reference is outside the exact-subject Evidence store") from exc
        record = read_evidence(absolute_reference)
        if (record.subject != subject or record.evidence_sha256 != observation.evidence_sha256
                or record.evidence_type != observation.kind or record.outcome != observation.outcome
                or record.evidence_sha256 not in evidence_by_digest or absolute_reference not in evidence_paths):
            raise CLIError("Acceptance observation does not match read-back exact-subject Evidence")
    verification = read_verification_result(args.verification)
    current_verification, _ = _calculate_verification(args, repository, root, github)
    if verification != current_verification:
        raise CLIError("Verification result is stale relative to current source, Evidence, Check policy, or Check Runs")
    verification_gate = GateResult(verification.status, verification.reasons, verification.subject).validate()
    try:
        validate_plan_oracles(plan, required, {item.oracle_id: item for item in oracles})
        dependency_reasons = _unaccepted_dependencies(github, verified_adc.contract)
        if dependency_reasons:
            oracle_gate = GateResult("BLOCKED", dependency_reasons, subject).validate()
        else:
            oracle_gate = GateResult("PASS", (), subject).validate()
    except OracleTraceError as exc:
        oracle_gate = GateResult("BLOCKED", (str(exc),), subject).validate()
    result = evaluate_acceptance(
        artifact_type=args.artifact_type, subject=subject, required_req_ids=required,
        mapped_req_ids=tuple(sorted({entry.req_id for entry in plan.entries})),
        verification=verification_gate, oracle_trace=oracle_gate, observations=observations,
        baseline_sha40=template["baseline_sha40"],
        verification_result_sha256=current_verification.sha256,
    )
    _require_same_pr_readback(github, subject, pr_readback)
    refs = [str(evidence_path(evidence_root, evidence_by_digest[row.evidence_sha256])) for row in observations]
    return result, refs


def _acceptance_validate(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    template = _read_json(args.observations, "Acceptance input", root=root)
    result, evidence_refs = _calculate_acceptance(args, repository, root, github, template)
    _readback_current_pr(github, result.subject)
    path = acceptance_result_path(root / ".p_ases" / "acceptance", result)
    with _newest_result(path):
        write_acceptance_result(path, result)
    _readback_current_pr(github, result.subject)
    output = result.as_json()
    output["evidence_refs"] = [str(path), str(args.observations), str(args.verification), *evidence_refs]
    output["reasons"] = list(result.reasons)
    _json(output)
    return 0 if result.status == "PASS" else 2


@verified_reads
def _acceptance_recompute_saved(args: argparse.Namespace, repository: str, root: Path, github: GitHub,
                                result: AcceptanceResult, *,
                                verification_result: VerificationResult | None = None) -> AcceptanceResult:
    if result.subject.repository != repository or result.subject.issue_number != args.issue:
        raise CLIError("Acceptance result belongs to a different repository or Issue")
    _readback_current_pr(github, result.subject)
    plan_path = _plans_root(root, args.issue) / f"{result.subject.plan_sha256}.json"
    recompute_args = argparse.Namespace(
        issue=result.subject.issue_number, pr=result.subject.pr_number, head=result.subject.pr_head_sha40,
        plan=plan_path, artifact_type=result.artifact_type,
        verification=Path("__p_ases_recompute_current_verification__"),
    )
    verified_adc = verify_adc(github, args.issue)
    plan, _required, _oracles, _tests = _load_plan(root, repository, args.issue, plan_path, verified_adc)
    current_subject = _subject(repository, args.issue, result.subject.pr_number,
                               result.subject.pr_head_sha40, verified_adc, plan)
    template = _acceptance_template_value(
        result.artifact_type, current_subject, [row.as_dict() for row in result.observations], result.baseline_sha40,
    )
    # Recompute current Verification and use its immutable local readback as the input gate.
    if verification_result is None:
        current_verification, _ = _calculate_verification(recompute_args, repository, root, github)
    else:
        current_verification = verification_result
        if current_verification.subject != current_subject:
            raise CLIError("precomputed Verification does not match the current Acceptance subject")
    verification_path = verification_result_path(root / ".p_ases" / "verification", current_verification)
    with _newest_result(verification_path):
        write_verification_result(verification_path, current_verification)
    recompute_args.verification = verification_path
    fresh, _refs = _calculate_acceptance(recompute_args, repository, root, github, template)
    if fresh != result:
        raise CLIError("Acceptance result is stale relative to current Verification, Evidence, Oracle, or policy")
    return fresh


def _acceptance_publish(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    result = read_acceptance_result(args.result)
    _acceptance_recompute_saved(args, repository, root, github, result)
    body = _result_comment("acceptance", result.as_json())
    pr_before_publish = _readback_current_pr(github, result.subject)
    comment_id = _publish_once(github, args.issue, body)
    _require_same_pr_readback(github, result.subject, pr_before_publish)
    _json({"status": "PUBLISHED", "subject": result.subject.as_dict(), "subject_sha256": result.subject.sha256,
           "result_sha256": result.sha256, "comment_id": comment_id,
           "evidence_refs": [str(args.result), f"issue-comment:{comment_id}"], "reasons": []})
    return 0


def _acceptance_verify(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    result = read_acceptance_result(args.result)
    _acceptance_recompute_saved(args, repository, root, github, result)
    body = _result_comment("acceptance", result.as_json())
    pr_before_readback = _readback_current_pr(github, result.subject)
    comment_id = _exact_published(github, args.issue, body)
    if comment_id is None:
        return _blocked_result(("exact Acceptance result comment is not present on the Issue",), result.subject)
    _require_same_pr_readback(github, result.subject, pr_before_readback)
    _json({"status": "PUBLISHED", "subject": result.subject.as_dict(), "subject_sha256": result.subject.sha256,
           "result_sha256": result.sha256, "comment_id": comment_id,
           "evidence_refs": [str(args.result), f"issue-comment:{comment_id}"], "reasons": []})
    return 0


CHECKLIST_LINE = re.compile(r"^\s*[-*+]\s+\[[ xX]\]\s+(.+?)\s*$")
FILE_EVIDENCE_REF = re.compile(r"^(.+)#sha256=([0-9a-f]{64})$")
STANDALONE_CLOSE = re.compile(r"(?im)^Closes #([1-9][0-9]*)\s*$")
ANY_CLOSE = re.compile(r"(?i)\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#([1-9][0-9]*)\b")


def _runtime_root(args: argparse.Namespace) -> Path:
    root_arg = getattr(args, "root", None)
    root = _repo_root(None) if root_arg is None else Path(root_arg)
    if root.is_symlink() or not root.is_dir():
        raise CLIError("repository root must be a regular directory")
    return root.resolve()


def _project_status(root: Path) -> int:
    """Read the project profile without creating or changing repository state."""
    try:
        profile = load_profile(root)
    except ProfileError as exc:
        _json({"status": "UNAVAILABLE", "root": str(root), "reason": str(exc)})
        return 2
    _json({
        "status": "READY",
        "root": str(profile.root),
        "project_name": profile.project_name,
        "branch_prefix": profile.branch_prefix,
        "activation_issue_number": profile.activation_issue_number,
        "required_checks": [
            {"name": name, "trusted_app_id": app_id}
            for name, app_id in profile.required_checks
        ],
    })
    return 0


def _without_workspace_path(text: str, root: Path) -> str:
    """Hide the local root. An OSError on Windows shows its path with doubled backslashes."""
    if root == Path(root.anchor):
        return text
    plain = str(root)
    for form in (plain.replace("\\", "\\\\"), plain, root.as_posix()):
        text = text.replace(form, "<workspace>")
    return text


def _context_show(issue_number: int, repository: str, root: Path, github: GitHub) -> int:
    """Read Issue, approved ADC, and an existing frozen binding without resolving a base."""
    def reply(value: dict[str, Any]) -> None:
        reason = value.get("reason")
        _json({**value, "reason": _without_workspace_path(reason, root)} if isinstance(reason, str) else value)

    try:
        issue = github.issue(issue_number)
    except GitHubError as exc:
        reply({"status": "ISSUE_UNAVAILABLE", "issue": issue_number,
               "repository": repository, "binding_status": "NOT_EVALUATED", "reason": str(exc)})
        return 2
    if issue.get("number") != issue_number or issue.get("pull_request") is not None:
        reply({"status": "ISSUE_INVALID", "issue": issue_number, "repository": repository,
               "binding_status": "NOT_EVALUATED", "reason": "GitHub readback is not the requested Issue"})
        return 2
    if issue.get("state") != "open":
        reply({"status": "ISSUE_CLOSED", "issue": issue_number, "repository": repository,
               "issue_state": issue.get("state"), "binding_status": "NOT_EVALUATED",
               "reason": "context is available only for an open Issue"})
        return 2
    try:
        verified = verify_adc(github, issue_number)
    except ADCError as exc:
        reply({"status": "ADC_UNAVAILABLE", "issue": issue_number, "repository": repository,
               "issue_state": "open", "binding_status": "NOT_EVALUATED", "reason": str(exc)})
        return 2
    if (verified.pointer.state != "approved"
            or verified.contract.repository.casefold() != repository.casefold()):
        reply({"status": "ADC_NOT_APPROVED", "issue": issue_number, "repository": repository,
               "issue_state": "open", "adc_status": verified.pointer.state.upper(),
               "adc_comment_id": verified.pointer.comment_id,
               "adc_sha256": verified.pointer.sha256,
               "binding_status": "NOT_EVALUATED",
               "reason": "current ADC is not approved for this repository"})
        return 2

    binding_path = execution_binding_path(root, issue_number)
    epoch_file, attachment_file = current_epoch_paths(root, issue_number)
    if (epoch_file.exists() or epoch_file.is_symlink()
            or attachment_file.exists() or attachment_file.is_symlink()):
        try:
            epoch = read_current_epoch(github, root, issue_number, verified)
        except (CurrentEpochError, GitHubError, GitError, OSError, ValueError) as exc:
            reply({"status": "EPOCH_INVALID", "issue": issue_number, "repository": repository,
                   "binding_status": "INVALID", "reason": str(exc)})
            return 2
        reply({"status": "ACTIVE_EPOCH", "issue": issue_number, "repository": repository,
               "issue_state": "open", "adc_status": "APPROVED",
               "adc_comment_id": epoch.adc_comment_id, "adc_sha256": epoch.adc_sha256,
               "binding_status": "ACTIVE_EXECUTION_EPOCH",
               "execution_identity_sha256": epoch.sha256, "epoch_id": epoch.epoch_id,
               "historical_binding_provenance": epoch.historical_binding_provenance,
               "frozen_context": {"base_ref": epoch.base_ref, "base_sha": epoch.base_sha40,
                                  "branch_ref": epoch.branch_ref}})
        return 0
    if path_has_symlink(binding_path):
        reply({"status": "BINDING_INVALID", "issue": issue_number, "repository": repository,
               "issue_state": "open", "adc_status": "APPROVED", "binding_status": "INVALID",
               "reason": "ExecutionBinding path traverses a symbolic link"})
        return 2
    if not binding_path.is_file():
        adopted_file = adoption_path(root, issue_number)
        attached_file = adoption_attachment_path(root, issue_number)
        if (adopted_file.exists() or adopted_file.is_symlink()
                or attached_file.exists() or attached_file.is_symlink()):
            try:
                identity = read_execution_identity(
                    github, root, adc_comment_id=verified.pointer.comment_id,
                    adc_sha256=verified.pointer.sha256,
                )
                if (not isinstance(identity, AdoptedExecutionEpoch)
                        or identity.repository.casefold() != repository.casefold()
                        or identity.issue_number != issue_number):
                    raise ExecutionAdoptionError("adoption artifacts do not bind the current repository/Issue")
            except (ExecutionAdoptionError, ExecutionError, OSError, ValueError) as exc:
                reply({"status": "ADOPTION_INVALID", "issue": issue_number, "repository": repository,
                       "issue_state": "open", "adc_status": "APPROVED", "binding_status": "INVALID",
                       "reason": str(exc)})
                return 2
            reply({"status": "ADOPTED", "issue": issue_number, "repository": repository,
                   "issue_state": "open", "adc_status": "APPROVED",
                   "adc_comment_id": verified.pointer.comment_id, "adc_sha256": verified.pointer.sha256,
                   "binding_status": "ADOPTED_EPOCH", "execution_identity_sha256": identity.sha256,
                   "adoption_id": identity.adoption_id, "historical_binding_provenance": "UNVERIFIED",
                   "frozen_context": {"base_ref": identity.selected_base_ref,
                                      "base_sha": identity.selected_base_sha40,
                                      "branch_ref": identity.branch_ref,
                                      "observed_start_head_sha40": identity.observed_start_head_sha40}})
            return 0
    if not binding_path.is_file():
        reply({"status": "NOT_BOUND", "issue": issue_number, "repository": repository,
               "issue_state": "open", "adc_status": "APPROVED",
               "adc_comment_id": verified.pointer.comment_id,
               "adc_sha256": verified.pointer.sha256,
               "binding_status": "NOT_BOUND"})
        return 2
    try:
        binding = read_binding(binding_path)
    except (ExecutionError, OSError, ValueError) as exc:
        reply({"status": "BINDING_INVALID", "issue": issue_number, "repository": repository,
               "issue_state": "open", "adc_status": "APPROVED", "binding_status": "INVALID",
               "reason": str(exc)})
        return 2
    if (binding.repository.casefold() != repository.casefold() or binding.issue_number != issue_number
            or binding.adc_comment_id != verified.pointer.comment_id
            or binding.adc_sha256 != verified.pointer.sha256):
        reply({"status": "STALE_BINDING", "issue": issue_number, "repository": repository,
               "issue_state": "open", "adc_status": "APPROVED",
               "adc_comment_id": verified.pointer.comment_id,
               "adc_sha256": verified.pointer.sha256, "binding_status": "STALE_ADC",
               "binding_adc_comment_id": binding.adc_comment_id,
               "binding_adc_sha256": binding.adc_sha256,
               "frozen_context": {"base_ref": binding.base_ref, "base_sha": binding.base_sha,
                                  "branch_ref": binding.branch_ref,
                                  "workspace_matches": Path(binding.work_directory) == root,
                                  "initial_head_sha": binding.initial_head_sha}})
        return 2
    if Path(binding.work_directory) != root:
        reply({"status": "NOT_BOUND_HERE", "issue": issue_number, "repository": repository,
               "issue_state": "open", "adc_status": "APPROVED",
               "adc_comment_id": verified.pointer.comment_id,
               "adc_sha256": verified.pointer.sha256, "binding_status": "BOUND_ELSEWHERE"})
        return 2
    reply({"status": "BOUND", "issue": issue_number, "repository": repository,
           "issue_state": "open", "adc_status": "APPROVED",
           "adc_comment_id": verified.pointer.comment_id,
           "adc_sha256": verified.pointer.sha256, "binding_status": "BOUND",
           "frozen_context": {"base_ref": binding.base_ref, "base_sha": binding.base_sha,
                              "branch_ref": binding.branch_ref,
                              "initial_head_sha": binding.initial_head_sha}})
    return 0


def _approved_issue_adc(github: GitHub, issue_number: int, repository: str) -> tuple[dict[str, Any], Any]:
    issue = github.issue(issue_number)
    if (issue.get("number") != issue_number or issue.get("state") != "open"
            or issue.get("pull_request") is not None):
        raise CLIError("work management requires the exact Issue to remain open")
    verified = verify_adc(github, issue_number)
    if verified.contract.repository != repository or verified.pointer.state != "approved":
        raise CLIError("work management requires the current approved ADC for this repository")
    return issue, verified


def _read_execution_identity(github: GitHub, root: Path, repository: str,
                             issue_number: int, verified_adc: Any) -> ExecutionIdentity:
    """Select a validated execution identity from persisted state, not Issue numbers."""
    epoch_file, attachment_file = current_epoch_paths(root, issue_number)
    if (epoch_file.exists() or epoch_file.is_symlink()
            or attachment_file.exists() or attachment_file.is_symlink()):
        try:
            return read_current_epoch(github, root, issue_number, verified_adc)
        except (CurrentEpochError, GitHubError, OSError, ValueError) as exc:
            raise CLIError(f"current execution epoch readback failed: {exc}") from exc
    adoption_file, adoption_attachment = adoption_path(root, issue_number), adoption_attachment_path(root, issue_number)
    if (adoption_file.exists() or adoption_file.is_symlink()
            or adoption_attachment.exists() or adoption_attachment.is_symlink()):
        try:
            return read_execution_identity(
                github, root, adc_comment_id=verified_adc.pointer.comment_id,
                adc_sha256=verified_adc.pointer.sha256,
            )
        except ExecutionAdoptionError as exc:
            raise CLIError(str(exc)) from exc
    try:
        return read_binding(execution_binding_path(root, issue_number))
    except ExecutionError as exc:
        raise CLIError(f"immutable ExecutionBinding readback failed: {exc}") from exc


def _identity_evidence_paths(root: Path, issue_number: int, identity: ExecutionIdentity) -> tuple[Path, ...]:
    """Cite exactly the currently validated identity files, regardless of Issue ID."""
    if is_execution_epoch(identity):
        identity.validate()
        paths = current_epoch_paths(root, issue_number)
        retired_binding = execution_binding_path(root, issue_number)
        if retired_binding.exists() or retired_binding.is_symlink():
            raise CLIError("active epoch must not coexist with an ordinary V1 ExecutionBinding")
    elif isinstance(identity, AdoptedExecutionEpoch):
        identity.validate()
        paths = (adoption_path(root, issue_number), adoption_attachment_path(root, issue_number))
    elif isinstance(identity, ExecutionBinding):
        identity.validate()
        paths = (execution_binding_path(root, issue_number),)
    else:
        raise CLIError("Readiness cannot cite an unsupported execution identity")
    if identity.issue_number != issue_number:
        raise CLIError("execution identity evidence belongs to a different Issue")
    for path in paths:
        if path_has_symlink(path) or not path.is_file():
            raise CLIError("validated execution identity evidence file is missing or unsafe")
    return tuple(paths)


def _require_current_adopted_generation(github: GitHub, root: Path, repository: str,
                                        issue_number: int, verified_adc: Any) -> None:
    """Guard a legacy adopted identity by its persisted subject, not Issue number.

    New Issues use the generic typed ExecutionEpoch lifecycle. A historical V1
    adoption is inspected only if its immutable state is present, and it must
    resolve to this exact repository/Issue and an ADC/HEAD-bound PRBinding.
    """
    adopted = adoption_path(root, issue_number)
    attachment = adoption_attachment_path(root, issue_number)
    if not (adopted.exists() or adopted.is_symlink()
            or attachment.exists() or attachment.is_symlink()):
        return
    identity = _read_execution_identity(github, root, repository, issue_number, verified_adc)
    if (not isinstance(identity, AdoptedExecutionEpoch)
            or identity.repository.casefold() != repository.casefold()
            or identity.issue_number != issue_number):
        raise CLIError("adopted execution state does not resolve to its exact repository/Issue")
    try:
        current_binding = read_pr_binding(pr_binding_path(root, issue_number, github=github))
    except (CheckpointError, WorkError, OSError) as exc:
        raise CLIError(f"current adopted PRBinding readback failed: {exc}") from exc
    if (current_binding.repository.casefold() != repository.casefold()
            or current_binding.issue_number != issue_number
            or current_binding.adoption_id != identity.adoption_id
            or current_binding.adc_comment_id != verified_adc.pointer.comment_id
            or current_binding.adc_sha256 != verified_adc.pointer.sha256
            or current_binding.pr_number != identity.pr_number
            or current_binding.pr_head_sha40 != head_sha40(root)):
        raise CLIError("current adopted PRBinding does not bridge the approved ADC and exact PR HEAD")


class _ScopeSnapshot:
    """Store the scope for the Git hooks after a command that verified it.

    The command already succeeded, so a failure is reported and changes no
    result. The hooks stop a bound branch that has no current snapshot.
    """

    def __init__(self, github: GitHub, root: Path) -> None:
        self.github, self.root = github, root
        self.output: dict[str, Any] = {"scope_snapshot": {"status": "NOT_WRITTEN"}}

    def _write(self, writer: Any, *values: Any) -> None:
        try:
            writer(*values)
            self.output = {"scope_snapshot": {"status": "WRITTEN"}}
        except (ValueError, GitError, GitHubError, OSError) as exc:
            self.output = {"scope_snapshot": {"status": "NOT_WRITTEN", "reason": str(exc)}}

    def refresh(self, verified_adc: Any, binding: Any, history: Any = None) -> None:
        self._write(refresh_snapshot, self.github, self.root, verified_adc, binding, history)

    def store(self, verified_adc: Any, binding: Any, scope: Any) -> None:
        self._write(write_snapshot, self.root, verified_adc, binding, scope)


def _work_json(result: Any, issue_number: int, repository: str, *, extra: dict[str, Any] | None = None) -> int:
    binding = result.binding
    context = result.context
    value = {
        "status": result.status,
        "repository": repository,
        "issue": issue_number,
        "binding": None if binding is None else binding.__dict__,
        "binding_sha256": None if binding is None else binding_digest(binding),
        "context": None if context is None else {
            "branch_ref": context.branch_ref,
            "current_head_sha40": context.current_head_sha40,
            "worktree_clean": context.worktree_clean,
        },
        "remote_base_sha40": result.remote_base_sha40,
        "checkpoint_path": None if result.checkpoint_path is None else str(result.checkpoint_path),
        "checkpoint_sha256": result.checkpoint_sha256,
        "reasons": list(result.reasons),
        "evidence_refs": [] if result.checkpoint_path is None else [str(result.checkpoint_path)],
    }
    if extra:
        value.update(extra)
    _json(value)
    return 0 if result.status not in {"BLOCKED", "FAIL", "CONCERNS"} else 2


def _work_command(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    if args.verb == "adoption-refresh" and (
            args.issue != 63 or repository.casefold() != "puchinya/ai-agent-workflow"):
        raise CLIError("adoption refresh is restricted to puchinya/ai-agent-workflow Issue #63")
    _issue, verified = _approved_issue_adc(github, args.issue, repository)
    epoch_file, epoch_attachment = current_epoch_paths(root, args.issue)
    if ((epoch_file.exists() or epoch_file.is_symlink()
            or epoch_attachment.exists() or epoch_attachment.is_symlink())
            and args.verb in {"base", "branch", "bind", "recover"}):
        raise CLIError("ordinary work commands cannot replace an existing execution epoch")
    if args.verb == "adoption-refresh":
        result = refresh_adopted_pr_binding(
            github, root, expected_adc_comment_id=verified.pointer.comment_id,
            expected_adc_sha256=verified.pointer.sha256,
        )
        binding = result["pr_binding"]
        _json({"status": result["status"], "repository": repository, "issue": 63,
               "adoption_id": result["epoch"].adoption_id, "epoch_sha256": result["epoch"].sha256,
               "adc_comment_id": binding.adc_comment_id, "adc_sha256": binding.adc_sha256,
               "pr": binding.pr_number, "pr_head_sha40": binding.pr_head_sha40,
               "pr_binding_sha256": binding.sha256,
               "writes_performed": result["writes_performed"],
               "evidence_refs": [str(adoption_path(root)), str(pr_binding_path(root, 63, github=github))]})
        return 0 if result["status"] in {"REFRESHED", "RECOVERED", "NOOP"} else 2
    if args.verb == "adoption-plan":
        if args.issue != 63 or repository.casefold() != "puchinya/ai-agent-workflow":
            raise CLIError("execution adoption is restricted to puchinya/ai-agent-workflow Issue #63 / PR #64")
        plan = build_adoption_plan(github, root)
        write_adoption_plan(args.output, plan)
        _json({"status": "PLAN_READY", "output": str(args.output), "plan_sha256": plan["plan_sha256"],
               "adoption_id": plan["adoption_id"], "adoption_plan": plan,
               "approval_required": "EXECUTION_ADOPTION", "writes_performed": 0})
        return 0
    if args.verb == "adoption-apply":
        if args.issue != 63 or repository.casefold() != "puchinya/ai-agent-workflow":
            raise CLIError("execution adoption is restricted to puchinya/ai-agent-workflow Issue #63 / PR #64")
        plan = read_adoption_plan(args.plan)
        owner_plan = read_authorization_plan(args.authorization_plan)
        result = apply_adoption(github, root, plan, owner_plan)
        _json(result)
        return 0 if result.get("status") == "ADOPTED" else 2
    if (args.issue == 63 and repository.casefold() == "puchinya/ai-agent-workflow"
            and not execution_binding_path(root, args.issue).exists()
            and (adoption_path(root).exists() or adoption_path(root).is_symlink()
                 or (root / ".p_ases" / "state" / "63" / "workspace-attachment.json").exists()
                 or (root / ".p_ases" / "state" / "63" / "workspace-attachment.json").is_symlink())):
        if args.verb in {"branch", "bind"}:
            raise CLIError("Issue #63 already uses an adopted epoch; do not create a normal branch or V1 binding")
        if args.verb == "recover":
            verified_epoch = verify_adopted_execution(
                github, root, expected_adc_comment_id=verified.pointer.comment_id,
                expected_adc_sha256=verified.pointer.sha256,
            )
            epoch = verified_epoch["epoch"]
            _json({"status": "ADOPTED_EPOCH_VERIFIED", "repository": repository,
                   "issue": 63, "adoption_id": epoch.adoption_id,
                   "execution_identity_sha256": epoch.sha256,
                   "historical_binding_provenance": "UNVERIFIED",
                   "observed_start_head_sha40": epoch.observed_start_head_sha40,
                   "current_head_sha40": verified_epoch["current_head_sha40"],
                   "writes_performed": 0,
                   "evidence_refs": [str(adoption_path(root)),
                                     str(root / ".p_ases" / "state" / "63" / "workspace-attachment.json")]})
            return 0
    if (args.verb == "branch" and args.issue == 63
            and repository.casefold() == "puchinya/ai-agent-workflow"
            and not execution_binding_path(root, args.issue).exists()):
        raise CLIError("Issue #63 is already an open-PR continuation; work branch cannot replace its exact PR branch")
    if (args.verb == "bind" and args.issue == 63
            and repository.casefold() == "puchinya/ai-agent-workflow"
            and not execution_binding_path(root, args.issue).exists()):
        raise CLIError(
            "Issue #63 has no authenticated original ExecutionBinding; normal work bind cannot reconstruct it. "
            "Use the post-CI exact EXECUTION_ADOPTION plan and separate Owner approval."
        )
    if args.verb == "base":
        binding_path = execution_binding_path(root, args.issue)
        if binding_path.exists():
            binding = read_binding(binding_path)
            if (binding.repository != repository or binding.adc_comment_id != verified.pointer.comment_id
                    or binding.adc_sha256 != verified.pointer.sha256 or Path(binding.work_directory) != root):
                raise CLIError("existing ExecutionBinding conflicts with the current Issue/ADC/worktree")
            current_remote = remote_branch_sha(root, binding.base_ref)
            status = "BLOCKED" if current_remote != binding.base_sha else "FROZEN"
            _json({"status": status, "repository": repository, "issue": args.issue,
                   "base_ref": binding.base_ref, "base_sha40": binding.base_sha,
                   "remote_base_sha40": current_remote, "binding_sha256": binding_digest(binding),
                   "reasons": [] if current_remote == binding.base_sha else [
                       "remote base advanced; the immutable base remains frozen and must not be re-resolved"],
                   "evidence_refs": [str(binding_path)]})
            return 0 if status == "FROZEN" else 2
        if args.issue == 63 and (root / ".p_ases" / "state" / "63" / "execution-adoption.json").exists():
            identity = read_execution_identity(
                github, root, adc_comment_id=verified.pointer.comment_id,
                adc_sha256=verified.pointer.sha256,
            )
            if not isinstance(identity, AdoptedExecutionEpoch):
                raise CLIError("adoption state did not resolve to its typed adopted epoch")
            remote = remote_branch_sha(root, identity.selected_base_ref)
            status = "ADOPTED" if remote == identity.selected_base_sha40 else "FORWARD_BASE_ADVANCE_PENDING_EVIDENCE"
            _json({"status": status, "repository": repository, "issue": args.issue,
                   "base_ref": identity.selected_base_ref, "base_sha40": identity.selected_base_sha40,
                   "remote_base_sha40": remote, "execution_identity_sha256": identity.sha256,
                   "adoption_id": identity.adoption_id, "reasons": [],
                   "evidence_refs": [str(root / ".p_ases" / "state" / "63" / "execution-adoption.json")]})
            return 0 if status == "ADOPTED" else 2
        if not worktree_clean(root):
            raise CLIError("base selection requires a clean worktree")
        base_ref = args.base_ref or github.repository_metadata().get("default_branch")
        if not isinstance(base_ref, str) or not base_ref:
            raise CLIError("GitHub repository default branch is invalid")
        selected = remote_branch_sha(root, base_ref)
        _json({"status": "BASE_SELECTED", "repository": repository, "issue": args.issue,
               "adc_comment_id": verified.pointer.comment_id, "adc_sha256": verified.pointer.sha256,
               "base_ref": base_ref, "base_sha40": selected, "reasons": [], "evidence_refs": []})
        return 0
    if args.verb in {"branch", "bind"} and args.base_sha == AUTO:
        # A frozen base stays. Without a binding, the remote branch names the base.
        frozen = execution_binding_path(root, args.issue)
        args.base_sha = (read_binding(frozen).base_sha if frozen.exists()
                         else remote_branch_sha(root, args.base_ref))
        print(filled_text({"base_sha": args.base_sha}), file=sys.stderr)
    if args.verb == "branch":
        result = ensure_branch(root, args.base_ref, args.base_sha, args.branch_ref)
        return _work_json(result, args.issue, repository)
    if args.verb == "bind":
        result = bind_work(root, repository=repository, issue_number=args.issue,
                           adc_comment_id=verified.pointer.comment_id, adc_sha256=verified.pointer.sha256,
                           base_ref=args.base_ref, branch_ref=args.branch_ref,
                           expected_base_sha40=args.base_sha)
        snapshot = _ScopeSnapshot(github, root)
        if result.binding is not None:
            snapshot.refresh(verified, result.binding)
        return _work_json(result, args.issue, repository, extra=snapshot.output)
    result = recover_work(root, repository=repository, issue_number=args.issue,
                          adc_comment_id=verified.pointer.comment_id, adc_sha256=verified.pointer.sha256,
                          expected_branch_ref=args.branch_ref)
    return _work_json(result, args.issue, repository)


def _checkout_head(root: Path | str | None) -> str | None:
    return None if root is None else head_sha40(_repo_root(str(root)).resolve())


def _advance_issue_with_adc_session(
    args: argparse.Namespace, repository: str, github: GitHub,
) -> int:
    issue = github.issue(args.issue)
    if issue.get("state") != "open" or issue.get("pull_request") is not None:
        raise CLIError("Issue advance requires an open Issue, not a pull request")
    label_rows = issue.get("labels")
    if not isinstance(label_rows, list) or any(not isinstance(item, dict) for item in label_rows):
        raise CLIError("Issue label readback is invalid")
    labels = [item.get("name") for item in label_rows]
    if any(not isinstance(label, str) for label in labels):
        raise CLIError("Issue label readback contains an invalid name")
    bootstrap = (repository.casefold() == BOOTSTRAP_REPOSITORY.casefold()
                 and args.issue in PHASE_EVIDENCE_BOOTSTRAP_ISSUES)
    phase = parse_phase_labels(labels) if bootstrap else current_phase(labels)
    attention = parse_attention_labels(labels)
    skip_reasons = _phase_skip_reasons(args.skip_phase)
    if bootstrap:
        if args.kind is None:
            raise CLIError("a Bootstrap Issue requires --kind")
        kind = IssueKind(args.kind)
        kind_labels = [label.removeprefix("kind:") for label in labels if label.startswith("kind:")]
        if kind_labels and (len(kind_labels) != 1 or kind_labels[0] != kind.value):
            raise CLIError("Bootstrap Issue kind label conflicts with --kind")
    else:
        kind = resolve_issue_kind(issue)
        if args.kind is not None and IssueKind(args.kind) is not kind:
            raise CLIError(f"--kind {args.kind} differs from the Issue kind {kind.value}")
    target = Phase(args.target)
    evidence_required = (not bootstrap and kind in {IssueKind.SINGLE, IssueKind.CHILD}
                         and target in {Phase.SPECIFICATION, Phase.DESIGN, Phase.READY})
    ordinary_issue = (not bootstrap and kind in {IssueKind.SINGLE, IssueKind.CHILD})
    root: Path | None = None
    approved_adc = None
    ordinary_context = None
    known_reads: set[str] = set()
    with verification_read_pass(github, known_reads, check="cli.issue_advance", issue_number=args.issue):
        if not has_phase_label(labels):
            require_unstarted_issue(github, args.issue, _checkout_head(args.root))
        if ordinary_issue:
            if args.root is None:
                raise CLIError("ordinary Issue phase transitions require --root for Activation and ADC verification")
            root = _repo_root(str(args.root)).resolve()
            ordinary_context = verify_ordinary_issue_context(
                github, root, args.issue, kind,
                require_binding=target in {Phase.EXECUTION, Phase.VERIFICATION},
            )
            approved_adc = ordinary_context.verified_adc
            if phase is Phase.EXECUTION and target is Phase.VERIFICATION:
                scope_report = approved_path_scope(
                    root, approved_adc,
                    _read_execution_identity(github, root, repository, args.issue, approved_adc),
                    github,
                )
                if scope_report["status"] != "PASS":
                    return _blocked_result(("approved ADC scope audit blocked phase:verification: "
                                            + "; ".join(scope_report.get("blockers", ())),))
                try:
                    require_rework_progress(
                        github, root, args.issue, current_head=ordinary_context.commit_sha40,
                        adc_comment_id=approved_adc.pointer.comment_id,
                    )
                except VerificationReworkError as exc:
                    return _blocked_result((str(exc),))
            if target is Phase.EXECUTION:
                verify_ready_preparation(
                    github, root, args.issue, kind, verified_context=ordinary_context,
                )
        if evidence_required:
            if args.phase_evidence_comment_id == AUTO:
                args.phase_evidence_comment_id = newest_phase_evidence_id(
                    github, args.issue, phase, target, approved_adc.pointer)
                print(filled_text({"phase_evidence_comment_id": args.phase_evidence_comment_id}), file=sys.stderr)
            if args.phase_evidence_comment_id is None:
                raise CLIError("specification, design, and ready transitions require --phase-evidence-comment-id")
            verify_phase_evidence(github, root, args.issue, args.phase_evidence_comment_id,
                                  phase, target, skip_reasons)
    graph_validated = False
    if kind is IssueKind.PARENT and phase is Phase.REQUIREMENTS and target is Phase.READY:
        validate_native_issue_graph(github, args.issue)
        graph_validated = True
    next_state = advance(PhaseState(args.issue, kind, phase, attention), target,
                         skip_reasons=skip_reasons, issue_graph_validated=graph_validated)
    kept = [label for label in labels if not label.startswith(("phase:", "attention:"))]
    kept.append(f"phase:{next_state.phase.value}")
    kept.extend(f"attention:{item.value}" for item in sorted(next_state.attention, key=lambda x: x.value))
    # Every read is repeated here; only endpoint names come from the first pass.
    with verification_read_pass(github, known_reads):
        if not has_phase_label(labels):
            require_unstarted_issue(github, args.issue, _checkout_head(args.root))
        if ordinary_issue and root is not None:
            latest_context = verify_ordinary_issue_context(
                github, root, args.issue, kind,
                require_binding=target in {Phase.EXECUTION, Phase.VERIFICATION},
            )
            latest_adc = latest_context.verified_adc
            if (approved_adc is None or latest_adc.pointer != approved_adc.pointer
                    or latest_adc.contract.sha256 != approved_adc.contract.sha256):
                raise CLIError("approved ADC pointer or generation changed before the phase label write")
            if target is Phase.VERIFICATION:
                scope_report = approved_path_scope(
                    root, latest_adc,
                    _read_execution_identity(github, root, repository, args.issue, latest_adc),
                    github,
                )
                if scope_report["status"] != "PASS":
                    return _blocked_result(("approved ADC scope audit blocked phase:verification: "
                                            + "; ".join(scope_report.get("blockers", ())),))
            if target is Phase.EXECUTION:
                verify_ready_preparation(
                    github, root, args.issue, kind, verified_context=latest_context,
                )
        if evidence_required and root is not None:
            verify_phase_evidence(github, root, args.issue, args.phase_evidence_comment_id,
                                  phase, target, skip_reasons)
    latest = github.issue(args.issue)
    if (latest.get("number") != args.issue or latest.get("state") != "open"
            or latest.get("pull_request") is not None or latest.get("labels") != label_rows
            or latest.get("body") != issue.get("body")
            or latest.get("repository_url") != issue.get("repository_url")):
        raise CLIError("Issue state changed before the phase label write")
    if not bootstrap and resolve_issue_kind(latest) is not kind:
        raise CLIError("Issue kind changed before the phase label write")
    write_error: GitHubError | None = None
    refresh_adc_forward_generation_session(github, args.issue)
    try:
        github.replace_issue_labels(args.issue, kept)
    except GitHubError as exc:
        # The same complete readback is required after both a normal response
        # and a lost/failed response; the exception alone cannot establish whether
        # GitHub applied the PUT.
        write_error = exc
    refresh_adc_forward_generation_session(github, args.issue)
    try:
        final_issue = github.issue(args.issue)
        _validate_issue_advance_readback(
            final_issue, original_issue=issue, repository=repository,
            issue_number=args.issue, expected_labels=kept, kind=kind,
            target=next_state.phase, attention=next_state.attention,
            ordinary=ordinary_issue,
        )
        if ordinary_issue and root is not None:
            with verification_read_pass(github, check="cli.issue_advance_readback",
                                        issue_number=args.issue):
                final_context = verify_ordinary_issue_context(
                    github, root, args.issue, kind,
                    require_binding=target in {Phase.EXECUTION, Phase.VERIFICATION},
                )
            final_adc = final_context.verified_adc
            _validate_issue_advance_readback(
                final_context.issue, original_issue=issue, repository=repository,
                issue_number=args.issue, expected_labels=kept, kind=kind,
                target=next_state.phase, attention=next_state.attention,
                ordinary=True,
            )
            if (approved_adc is None or final_adc.pointer != approved_adc.pointer
                    or final_adc.contract.sha256 != approved_adc.contract.sha256):
                raise CLIError("approved ADC pointer or generation changed after the phase label write")
    except (ADCError, GitHubError, PhaseEvidenceError, CLIError, OSError, UnicodeError, ValueError) as exc:
        raise CLIError(
            f"BLOCKED after phase label write: {exc}; the label PUT may already have applied; "
            "no automatic rollback or retry was attempted"
        ) from (write_error or exc)
    _json({"status": "ADVANCED", "issue": args.issue, "from": phase.value,
           "to": next_state.phase.value, "attention": sorted(x.value for x in next_state.attention)})
    return 0

def _review_started(root: Path, issue: int, phase: Any, pull: Any) -> bool:
    """Tell whether User Review of this pull request HEAD began. A session of it stays after a rework."""
    # The session is saved before the phase label, so a start that stopped between them also counts.
    return phase is Phase.USER_REVIEW or (phase is Phase.VERIFICATION and _review_session_exists(root, issue, pull))


def _pr_text_result(args: argparse.Namespace, repository: str, root: Path, issue: dict[str, Any],
                    pull: dict[str, Any], body: str | None) -> tuple[str, list[str]]:
    """Compare the pull request text with the requested one, and check its approval summary. Write nothing.

    Without ``body``, the pull request is new or was compared before.
    """
    def plain(value: Any) -> str:
        return "" if value is None else str(value).replace("\r\n", "\n").strip()

    different = [] if body is None else [name for name, live, wanted in (
        ("title", pull.get("title"), args.title), ("body", pull.get("body"), body)) if plain(live) != plain(wanted)]
    notes: list[str] = []
    problem = None
    try:
        problem = _review_request_problem(root, repository, args.issue, issue.get("title"), pull)
    except ProfileError as exc:
        notes.append(f"the approval summary was not checked, because the project profile cannot be read: {exc}")
    try:
        started = bool(different or problem) and _review_started(
            root, args.issue, current_phase(issue_label_names(issue)), pull)
    except PhaseError as exc:
        raise CLIError(str(exc)) from exc
    number, reasons = pull.get("number"), []
    if different:
        text = f"the {' and the '.join(different)} of pull request {number} differ{'' if len(different) > 1 else 's'} from "\
                "the requested text; "
        reasons.append(text + (
            "User Review started, so do not change the pull request: give the title and the body that it has now. A "
            "necessary change needs an approved rework (USER_REVIEW_REWORK)" if started else
            f"nothing was written. Change the pull request with `gh pr edit {number}` and "
            f"{' and '.join({'title': '`--title TITLE`', 'body': '`--body-file FILE`'}[name] for name in different)}, "
            "or correct the requested text, then run the same command again"))
    if problem and not started:
        reasons.append(f"{problem}; correct the pull request text with `gh pr edit {number} --body-file FILE`, then run "
                       "the same command again")
    return ("PR_TEXT_NEEDS_CHANGE" if reasons else "PR_READY"), reasons + notes


def _pr_ensure(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    return _pr_ensure_with_history_session(args, repository, root, github)


def _pr_ensure_with_history_session(
    args: argparse.Namespace, repository: str, root: Path, github: GitHub,
) -> int:
    issue, verified = _approved_issue_adc(github, args.issue, repository)
    binding_path = execution_binding_path(root, args.issue)
    epoch_file, epoch_attachment = current_epoch_paths(root, args.issue)
    if (epoch_file.exists() or epoch_file.is_symlink()
            or epoch_attachment.exists() or epoch_attachment.is_symlink()):
        try:
            epoch = read_current_epoch(github, root, args.issue, verified)
        except (CurrentEpochError, GitHubError, OSError, ValueError) as exc:
            raise CLIError(f"active execution epoch readback failed: {exc}") from exc
        if (epoch.adc_comment_id != verified.pointer.comment_id
                or epoch.adc_sha256 != verified.pointer.sha256):
            raise CLIError("active execution epoch differs from the current approved ADC")
        body = _safe_file_bytes(args.body_file, "PR body file", root=root).decode("utf-8", errors="strict")
        result = ensure_epoch_pull_request(
            root, github, repository=repository, issue_number=args.issue, execution_epoch=epoch,
            branch_ref=args.branch_ref, base_ref=args.base_ref, title=args.title, body=body,
        )
        binding_history_path = pr_binding_path(root, args.issue, github=github)
        refresh_adc_forward_generation_session(github, args.issue)
        current = verify_adc(github, args.issue)
        if current.pointer != verified.pointer:
            raise CLIError("ADC pointer changed during epoch PR ensure; no newer binding was written")
        if (not worktree_clean(root) or current_branch(root) != args.branch_ref
                or head_sha40(root) != result.binding.pr_head_sha40
                or remote_branch_sha(root, args.branch_ref) != result.binding.pr_head_sha40):
            raise CLIError("worktree or remote branch changed during final epoch PR readback")
        pull = result.pull_request
        status, reasons = _pr_text_result(args, repository, root, issue, pull, None)
        _json({"status": status, "repository": repository, "issue": args.issue,
               "pr": pull.get("number"), "url": pull.get("html_url"), "state": pull.get("state"),
               "draft": pull.get("draft"), "base_ref": args.base_ref,
               "base_sha40": pull.get("base", {}).get("sha"), "frozen_base_sha40": epoch.base_sha40,
               "head_ref": args.branch_ref, "head_sha40": result.binding.pr_head_sha40,
               "execution_epoch_sha256": epoch.sha256, "pr_binding_sha256": result.binding.sha256,
               "main_integration_sha256": result.binding.main_integration_sha256,
               "checkpoint_path": str(result.checkpoint_path), "checkpoint_sha256": result.checkpoint_sha256,
               "reused": result.reused, "reasons": reasons,
               "evidence_refs": [*(str(path) for path in current_epoch_paths(root, args.issue)),
                                 str(binding_history_path), str(result.checkpoint_path),
                                 *([f"issue-comment:{result.binding.main_integration_sha256}"]
                                   if result.binding.main_integration_sha256 else [])]})
        return 0 if status == "PR_READY" else 2
    if (args.issue == 63 and repository.casefold() == "puchinya/ai-agent-workflow"
            and not binding_path.exists()
            and (adoption_path(root).exists() or adoption_path(root).is_symlink())):
        adopted_readback = verify_adopted_execution(
            github, root, expected_adc_comment_id=verified.pointer.comment_id,
            expected_adc_sha256=verified.pointer.sha256, allow_pr_head_advance=True,
        )
        identity = adopted_readback["epoch"]
        if not isinstance(identity, AdoptedExecutionEpoch):
            raise CLIError("Issue #63 adoption artifacts did not resolve to an adopted execution epoch")
        if args.branch_ref != identity.branch_ref or args.base_ref != identity.selected_base_ref:
            raise CLIError("PR ensure refs differ from the immutable adopted PR identity")
        body = _safe_file_bytes(args.body_file, "PR body file", root=root).decode("utf-8", errors="strict")
        pull = github.pull_request(identity.pr_number)
        if pull.get("title") != args.title or pull.get("body") != body:
            raise CLIError("adopted PR ensure is readback-only and cannot alter PR title or body")
        result = append_adopted_pr_binding(
            github, root, expected_adc_comment_id=verified.pointer.comment_id,
            expected_adc_sha256=verified.pointer.sha256,
        )
        current = result["pr"]
        pr_binding = result["pr_binding"]
        _json({"status": result["status"], "repository": repository, "issue": 63,
               "pr": identity.pr_number, "url": current.get("html_url"), "state": current.get("state"),
               "draft": current.get("draft"), "base_ref": identity.selected_base_ref,
               "base_sha40": result["current_base_sha40"],
               "frozen_base_sha40": identity.selected_base_sha40,
               "head_ref": identity.branch_ref, "head_sha40": result["current_head_sha40"],
               "adoption_id": identity.adoption_id, "pr_binding_sha256": pr_binding.sha256,
               "reasons": [], "evidence_refs": [str(adoption_path(root)), str(binding_path.with_name(
                   "pr-binding-000001.json")), str(pr_binding_path(root, 63, github=github))]})
        return 0
    binding = read_binding(binding_path)
    body = _safe_file_bytes(args.body_file, "PR body file", root=root).decode("utf-8", errors="strict")
    result = ensure_pull_request(
        root, github, repository=repository, issue_number=args.issue, binding=binding,
        branch_ref=args.branch_ref, base_ref=args.base_ref, title=args.title, body=body,
    )
    issue, current_verified = _approved_issue_adc(github, args.issue, repository)
    if current_verified.pointer != verified.pointer:
        raise CLIError("ADC pointer changed during PR ensure; the PR remains open but no newer binding was written")
    if (not worktree_clean(root) or current_branch(root) != args.branch_ref
            or head_sha40(root) != result.binding.pr_head_sha40
            or remote_branch_sha(root, args.branch_ref) != result.binding.pr_head_sha40):
        raise CLIError("worktree or remote branch changed during final PR/ADC readback")
    pull = result.pull_request
    status, reasons = _pr_text_result(args, repository, root, issue, pull, body if result.reused else None)
    _json({"status": status, "repository": repository, "issue": args.issue,
           "pr": pull.get("number"), "url": pull.get("html_url"), "state": pull.get("state"),
           "draft": pull.get("draft"), "base_ref": args.base_ref,
           "base_sha40": result.pull_request.get("base", {}).get("sha"),
           "frozen_base_sha40": result.binding.base_sha40,
           "current_base_advance_sha256": result.binding.current_base_advance_sha256,
           "head_ref": args.branch_ref,
           "head_sha40": result.binding.pr_head_sha40, "reused": result.reused,
           "pr_binding_sha256": result.binding.sha256,
           "checkpoint_path": str(result.checkpoint_path),
           "checkpoint_sha256": result.checkpoint_sha256,
           "reasons": reasons,
           "evidence_refs": [str(binding_path), str(pr_binding_path(root, args.issue, github=github)),
                             str(result.checkpoint_path)]})
    return 0 if status == "PR_READY" else 2


def _audit_subject(args: argparse.Namespace, repository: str, root: Path,
                   github: GitHub) -> tuple[Any, VerificationSubject, tuple[str, ...], dict[str, str]]:
    _issue, verified = _approved_issue_adc(github, args.issue, repository)
    _require_current_adopted_generation(github, root, repository, args.issue, verified)
    plan, _required, _oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified)
    subject = _subject(repository, args.issue, args.pr, args.head, verified, plan)
    checklist_labels = _checklist_labels(verified.contract)
    required = tuple(sorted((*verified.contract.requirement_ids, *checklist_labels)))
    if len(set(required)) != len(required):
        raise CLIError("ADC requirement and checklist identifiers are not unique")
    return verified, subject, required, checklist_labels


def _checklist_labels(contract: Any) -> dict[str, str]:
    """Return the text of each item of the reviewer checklist by its identifier."""
    try:
        checklist_text = contract.section("reviewer_checklist")
    except (KeyError, ValueError) as exc:
        raise CLIError("ADC reviewer checklist is missing") from exc
    checklist_rows = [match.group(1) for line in checklist_text.splitlines()
                      if line.strip() and (match := CHECKLIST_LINE.fullmatch(line))]
    if not checklist_rows:
        raise CLIError("ADC reviewer checklist has no valid checklist entries")
    return {f"checklist:{index:02d}": label for index, label in enumerate(checklist_rows, start=1)}


def _verified_file_evidence(root: Path, reference: Any) -> tuple[str, str]:
    if not isinstance(reference, str):
        raise CLIError("evidence reference must be text")
    match = FILE_EVIDENCE_REF.fullmatch(reference)
    if match is None:
        raise CLIError("evidence reference must use path#sha256=<64 lowercase hex>")
    name, expected = match.groups()
    if Path(name).is_absolute() or "\\" in name or any(part in {"", ".", ".."} for part in name.split("/")):
        raise CLIError("evidence reference path must be a canonical repository-relative path")
    path = root
    for part in name.split("/"):
        path = path / part
        if path.is_symlink():
            raise CLIError("evidence reference must not traverse a symbolic link")
    if not path.is_file():
        raise CLIError(f"evidence reference file is missing: {name}")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise CLIError(f"evidence reference digest changed: {name}")
    return f"{name}#sha256={actual}", actual


def _audit_self(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    verified, subject, required, checklist_labels = _audit_subject(args, repository, root, github)
    value = _read_json(args.input, "self-audit input", root=root)
    if (not isinstance(value, dict) or set(value) != {"items", "schema", "subject"}
            or value.get("schema") != "PASES_SELF_AUDIT_INPUT_V1"
            or VerificationSubject.from_dict(value.get("subject")) != subject
            or not isinstance(value.get("items"), list)):
        raise CLIError("self-audit input is stale or has unknown/missing fields")
    rows: list[AuditItem] = []
    for row in value["items"]:
        if not isinstance(row, dict) or set(row) != {"evidence_refs", "item_id", "status"}:
            raise CLIError("self-audit item has unknown/missing fields")
        if not isinstance(row["evidence_refs"], list):
            raise CLIError("self-audit evidence_refs must be an array")
        refs = tuple(_verified_file_evidence(root, ref)[0] for ref in row["evidence_refs"])
        rows.append(AuditItem(row["item_id"], row["status"], refs).validate())
    audit = SelfAudit(subject, tuple(sorted(rows, key=lambda row: row.item_id))).validate(required)
    path = root / ".p_ases" / "audits" / str(args.issue) / subject.sha256 / f"self-{audit.sha256}.json"
    with _newest_result(path):
        write_self_audit(path, audit, required)
    _json({"status": audit.status, "subject": subject.as_dict(), "subject_sha256": subject.sha256,
           "audit_sha256": audit.sha256, "path": str(path), "required_items": list(required),
           "checklist_labels": checklist_labels, "adc_comment_id": verified.pointer.comment_id,
           "reasons": [] if audit.status == "PASS" else ["self-audit contains non-PASS items"],
           "evidence_refs": [str(path), *[ref for row in audit.items for ref in row.evidence_refs]]})
    return 0 if audit.status == "PASS" else 2


def _self_form(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    """Write the self-audit input with the subject and every required item, without a result."""
    _verified, subject, required, checklist_labels = _audit_subject(args, repository, root, github)
    _readback_current_pr(github, subject)
    form = {"schema": "PASES_SELF_AUDIT_INPUT_V1", "subject": subject.as_dict(),
            "items": [{"item_id": item, "status": "", "evidence_refs": []} for item in required]}
    _write_immutable(args.output, json.dumps(form, ensure_ascii=False, indent=2).encode("utf-8") + b"\n", root=root)
    _json({"status": "FORM", "subject": subject.as_dict(), "subject_sha256": subject.sha256,
           "path": str(args.output), "required_items": list(required), "checklist_labels": checklist_labels,
           "reasons": [], "evidence_refs": [str(args.output)]})
    return 0


def _fill_digests(args: argparse.Namespace, root: Path) -> int:
    """Complete ``path`` to ``path#sha256=digest`` for its author. A digest that exists is checked and kept."""
    value = _read_json(args.input, "audit file", root=root)
    rows = {"PASES_SELF_AUDIT_INPUT_V1": "items", "PASES_INDEPENDENT_REVIEW_CONTEXT_V2": "review_units"}
    name = rows.get(str(value.get("schema"))) if isinstance(value, dict) else None
    mode = stat.S_IMODE(args.input.stat().st_mode)
    if name is None or not isinstance(value.get(name), list) or not isinstance(value.get("findings", []), list):
        raise CLIError("the file is neither a self-audit input nor the output of a reviewer")
    filled: list[str] = []

    def complete(reference: Any) -> Any:
        if isinstance(reference, str) and "#sha256=" not in reference:
            path = root / reference
            if path.exists() and path.samefile(args.input):
                raise CLIError("the audit file cannot be its own evidence")
            digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "0" * 64
            filled.append(reference)
            reference = f"{reference}#sha256={digest}"
        return _verified_file_evidence(root, reference)[0]

    for row in value[name]:
        if not isinstance(row, dict) or not isinstance(row.get("evidence_refs"), list):
            raise CLIError("an item of the audit file has no list of evidence")
        row["evidence_refs"] = [complete(reference) for reference in row["evidence_refs"]]
    for finding in value.get("findings", []):
        if not isinstance(finding, dict) or "evidence_ref" not in finding:
            raise CLIError("a finding of the audit file has no evidence")
        finding["evidence_ref"] = complete(finding["evidence_ref"])
    if filled:
        temporary = args.input.with_name(f"{args.input.name}.{os.getpid()}.tmp")
        try:
            with temporary.open("xb") as stream:
                os.chmod(temporary, mode)
                stream.write(json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8") + b"\n")
            os.replace(temporary, args.input)
        finally:
            temporary.unlink(missing_ok=True)
    _json({"status": "FILLED" if filled else "UNCHANGED", "path": str(args.input), "filled": filled,
           "output_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(), "reasons": [], "evidence_refs": []})
    return 0


def _review_form(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    """Write the file that the reviewer completes: the subject and every required item, without a result."""
    verified, subject, required, checklist_labels = _audit_subject(args, repository, root, github)
    _readback_current_pr(github, subject)
    binding_id = execution_identity_context_id(
        _read_execution_identity(github, root, repository, args.issue, verified))
    form = {
        "schema": "PASES_INDEPENDENT_REVIEW_CONTEXT_V2", "subject": subject.as_dict(),
        "reviewed_head_sha40": subject.pr_head_sha40, "context_id": "", "session_description": "",
        "verdict": "", "findings": [],
        "review_units": [{"item_id": item, "status": "", "evidence_refs": []} for item in required],
        "provenance": _canonical({"implementation_binding_id": binding_id, "reviewer_id": None,
                                  "spawn_session_id": None}).decode("utf-8"),
    }
    raw = json.dumps(form, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    _write_immutable(args.output, raw, root=root)
    _json({"status": "FORM", "subject": subject.as_dict(), "subject_sha256": subject.sha256,
           "path": str(args.output), "required_items": list(required), "checklist_labels": checklist_labels,
           "reasons": [], "evidence_refs": [str(args.output)]})
    return 0


UNSUPPORTED_CHARACTER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]")


def _has_unsupported_character(value: Any) -> bool:
    """Find a character that a pull request comment or a UTF-8 record cannot keep, in any text of the output."""
    if isinstance(value, dict):
        return any(map(_has_unsupported_character, (*value, *value.values())))
    if isinstance(value, list):
        return any(map(_has_unsupported_character, value))
    return isinstance(value, str) and UNSUPPORTED_CHARACTER.search(value) is not None


def _unfit_results(data: bytes, head_sha40: str) -> str | None:
    """Say why saved test results cannot support a passing item of a review. A file of another kind gives None."""
    try:
        value = json.loads(data)
    except (ValueError, RecursionError):
        # The name of the schema is the last field of the file, so a file that was cut off can miss it.
        fields = data.lstrip().startswith(b"{") and b'"head_sha40"' in data and b'"exit_status"' in data
        return "the file is cut off or damaged" if fields else None
    if not isinstance(value, dict) or value.get("schema") != "PASES_TEST_RESULTS_V1":
        return None
    try:
        run = parse_test_results(data)
    except TestEvidenceError as exc:
        return str(exc)
    if run.head_sha40 != head_sha40:
        return f"they belong to the commit {run.head_sha40}"
    failed = sorted(name for name, outcome in run.results.items() if outcome == "FAIL")
    if failed or run.exit_status:
        return f"the run did not pass (exit status {run.exit_status}): {', '.join(failed) or 'it names no failed test'}"
    return None


def _read_child_review(args: argparse.Namespace, repository: str, root: Path, github: GitHub,
                       expected_sha256: str | None = None) -> tuple[bytes, str, IndependentReviewV3, Path]:
    """Read the unchanged output of the reviewer and check it against the current subject. Nothing is written."""
    label = "independent-review context artifact"
    _verified, subject, required, _checklist_labels = _audit_subject(args, repository, root, github)
    raw = _safe_file_bytes(args.input, label, root=root)
    output_sha256 = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and output_sha256 != expected_sha256:
        raise CLIError(
            f"independent-review output changed: the reviewer reported {expected_sha256}, but the file has "
            f"{output_sha256}; get the unchanged file from the reviewer"
        )
    value = _decode_json(raw, label)
    if _has_unsupported_character(value):
        raise CLIError("independent-review output contains a control character or an incomplete Unicode character; "
                       "let the reviewer remove it")
    expected = {"context_id", "findings", "provenance", "reviewed_head_sha40", "schema",
                "review_units", "session_description", "subject", "verdict"}
    if (not isinstance(value, dict) or set(value) != expected
            or value.get("schema") != "PASES_INDEPENDENT_REVIEW_CONTEXT_V2"
            or not isinstance(value.get("findings"), list)
            or not isinstance(value.get("review_units"), list)):
        raise CLIError("independent-review artifact has unknown/missing fields or schema")
    reviewed = VerificationSubject.from_dict(value["subject"]).as_dict()
    different = [name for name, current in subject.as_dict().items() if reviewed[name] != current]
    if value["reviewed_head_sha40"] != subject.pr_head_sha40:
        different.append("reviewed_head_sha40")
    if different:
        raise CLIError(f"independent-review artifact is stale or for another subject: {', '.join(different)}")
    _readback_current_pr(github, subject)
    if any(not isinstance(value.get(field), str) or not value[field].strip()
           for field in ("context_id", "session_description", "verdict")):
        raise CLIError("independent-review child result is incomplete")
    binding = _read_execution_identity(github, root, repository, args.issue, _verified)
    implementation_context = execution_identity_context_id(binding)
    provenance_text = value.get("provenance")
    if not isinstance(provenance_text, str):
        raise CLIError("independent-review provenance must be text")
    provenance: dict[str, Any] = {}
    if provenance_text.strip():
        try:
            decoded_provenance = json.loads(provenance_text, object_pairs_hook=_unique_object)
        except json.JSONDecodeError as exc:
            raise CLIError("independent-review provenance is not valid JSON") from exc
        if (not isinstance(decoded_provenance, dict)
                or set(decoded_provenance) - {"spawn_session_id", "reviewer_id", "implementation_binding_id"}
                or _canonical(decoded_provenance).decode("utf-8") != provenance_text):
            raise CLIError("independent-review provenance is not a canonical host-identity object")
        provenance = decoded_provenance
    host_ids: dict[str, str | int | None] = {
        name: provenance.get(name)
        for name in ("spawn_session_id", "reviewer_id", "implementation_binding_id")
    }
    for name, identity in host_ids.items():
        if identity is None:
            continue
        if (isinstance(identity, bool) or not isinstance(identity, (str, int))
                or isinstance(identity, str) and (not identity.strip() or identity != identity.strip())
                or isinstance(identity, int) and identity < 1):
            raise CLIError(f"independent-review {name} is malformed")
    reported_binding_id = host_ids["implementation_binding_id"]
    if reported_binding_id is not None and reported_binding_id != implementation_context:
        raise CLIError("independent-review host binding identity does not match the current execution")
    if any(str(host_ids[name]) == implementation_context
           for name in ("spawn_session_id", "reviewer_id") if host_ids[name] is not None):
        raise CLIError("independent-review provenance identifies the implementation context")
    findings: list[ReviewFindingV3] = []
    for row in value["findings"]:
        if not isinstance(row, dict) or set(row) != {
            "blocks_readiness", "description", "evidence_ref", "finding_id", "resolved", "severity",
        }:
            raise CLIError("independent-review finding has unknown/missing fields")
        evidence_ref, _digest = _verified_file_evidence(root, row["evidence_ref"])
        findings.append(ReviewFindingV3(row["finding_id"], row["severity"], row["resolved"],
                                         row["description"], evidence_ref,
                                         row["blocks_readiness"]).validate())
    if tuple(item.finding_id for item in findings) != tuple(sorted(item.finding_id for item in findings)):
        raise CLIError("independent-review findings must be in canonical ID order")
    review_units: list[ReviewUnitResult] = []
    for row in value["review_units"]:
        if not isinstance(row, dict) or set(row) != {"evidence_refs", "item_id", "status"}:
            raise CLIError("independent-review unit has unknown/missing fields")
        if not isinstance(row["evidence_refs"], list):
            raise CLIError("independent-review unit evidence_refs must be an array")
        refs = tuple(_verified_file_evidence(root, ref)[0] for ref in row["evidence_refs"])
        review_units.append(ReviewUnitResult(row["item_id"], row["status"], refs).validate())
        for name in (ref.partition("#sha256=")[0] for ref in refs if row["status"] == "PASS"):
            problem = _unfit_results((root / name).read_bytes(), subject.pr_head_sha40)
            if problem is not None:
                raise CLIError(f"independent-review unit {row['item_id']} is PASS, but the test results in {name} "
                               f"do not support it: {problem}")
    if tuple(item.item_id for item in review_units) != tuple(sorted(item.item_id for item in review_units)):
        raise CLIError("independent-review units must be in canonical ID order")
    context_dir = root / ".p_ases" / "audits" / str(args.issue) / subject.sha256
    context_path = context_dir / f"review-context-{output_sha256}.json"
    context_ref = context_path.relative_to(root).as_posix()
    confidence = "HIGH" if all(identity is not None for identity in host_ids.values()) else "LIMITED"
    review = IndependentReviewV3(
        subject=subject, reviewer_context_id=value["context_id"],
        implementation_context_id=implementation_context, context_artifact_ref=context_ref,
        context_artifact_sha256=output_sha256, review_units=tuple(review_units),
        findings=tuple(findings), verdict=value["verdict"],
        provenance_confidence=confidence, spawn_session_id=host_ids["spawn_session_id"],
        reviewer_id=host_ids["reviewer_id"], implementation_binding_id=host_ids["implementation_binding_id"],
    ).validate(required)
    return raw, value["session_description"], review, context_path


TRUSTED_COMMENT_ROLES = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})
MAX_COMMENT_CHARACTERS = 65536


def _published_results(github: GitHub, review: IndependentReviewV3, body: str) -> list[tuple[int, str]]:
    """Compare each published result for this subject with the output, newest first. Outsiders do not count."""
    rows = github.pull_conversation_comments(review.subject.pr_number)
    if any(not isinstance(row, dict) or type(row.get("id")) is not int for row in rows):
        raise CLIError("pull request comment readback is malformed")
    results = []
    for row in sorted(rows, key=lambda item: item["id"], reverse=True):
        text = row.get("body")
        if not isinstance(text, str) or row.get("author_association") not in TRUSTED_COMMENT_ROLES:
            continue
        try:
            digests = published_digests(text)
        except AuditError:
            results.append((row["id"], "UNREADABLE"))
            continue
        if digests is not None and digests[1] == review.subject.sha256:
            results.append((row["id"], "MATCH" if text.replace("\r\n", "\n").rstrip() == body else "DIFFERENT"))
    return results


def _published_review(github: GitHub, review: IndependentReviewV3, body: str) -> int | None:
    """Return the newest published result for this subject. Stop when it is not the one of this output."""
    results = _published_results(github, review, body)
    if not results:
        return None
    comment_id, state = results[0]
    if state == "UNREADABLE":
        raise CLIError(f"pull request comment {comment_id}: the first line of a published Independent Review cannot "
                       "be read; let the reviewer publish the result again")
    if state == "DIFFERENT":
        raise CLIError(
            f"independent-review output differs from the newest result on the pull request (comment {comment_id}); "
            "use the output that the reviewer published, or let the reviewer publish the new result"
        )
    return comment_id


def _publish_review_comment(github: GitHub, review: IndependentReviewV3, body: str) -> int:
    """Publish the output unless it is already the newest result. A replaced output is refused."""
    results = _published_results(github, review, body)
    if results and results[0][1] == "MATCH":
        return results[0][0]
    readable = [state for _comment_id, state in results if state != "UNREADABLE"]
    if readable and readable[0] == "DIFFERENT" and "MATCH" in readable:
        raise CLIError("a newer result replaced this independent-review output; let the reviewer write a new result")
    failure: GitHubError | None = None
    try:
        github.create_issue_comment(review.subject.pr_number, body)
    except GitHubError as exc:
        # The comment can exist although the answer was lost.
        failure = exc
    results = _published_results(github, review, body)
    if results and results[0][1] == "MATCH":
        return results[0][0]
    if failure is not None:
        raise failure
    raise CLIError("the independent review was posted, but it is not the newest result of a repository member on "
                   "the pull request; check the comments before you publish again")


def _review_publish(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    _raw, description, review, _path = _read_child_review(args, repository, root, github)
    body = review_comment(review, description)
    if len(body) > MAX_COMMENT_CHARACTERS:
        raise CLIError(f"independent-review comment has {len(body)} characters, but GitHub accepts at most "
                       f"{MAX_COMMENT_CHARACTERS}; let the reviewer shorten the descriptions")
    comment_id = _publish_review_comment(github, review, body)
    _json({"status": "PUBLISHED", "verdict": review.verdict, "subject": review.subject.as_dict(),
           "subject_sha256": review.subject.sha256, "output_sha256": review.context_artifact_sha256,
           "comment_id": comment_id, "provenance_confidence": review.provenance_confidence,
           "provenance_limits": list(provenance_limits(review)), "reasons": [],
           "evidence_refs": [str(args.input), f"issue-comment:{comment_id}"]})
    return 0


def _audit_independent(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    raw, description, review, context_path = _read_child_review(
        args, repository, root, github, args.output_sha256)
    unexplained = unexplained_findings(review.findings) if review.verdict == "PASS" else ()
    if unexplained:
        raise CLIError(
            f"independent-review PASS has unresolved findings without a reason: {', '.join(unexplained)}; fix each "
            "finding and review the new HEAD, or let the reviewer write "
            f"{UNFIXABLE_REASON + '<reason>'!r} on a line of its own in the description"
        )
    subject = review.subject
    comment_id = _published_review(github, review, review_comment(review, description))
    _write_immutable(context_path, raw, root=root)
    path = root / ".p_ases" / "audits" / str(args.issue) / subject.sha256 / f"independent-{review.sha256}.json"
    with _newest_result(path):
        write_independent_review(path, review)
    _json({"status": review.verdict, "subject": subject.as_dict(), "subject_sha256": subject.sha256,
           "review_sha256": review.sha256, "review_schema": "PASES_INDEPENDENT_REVIEW_V3",
           "reviewer_context_id": review.reviewer_context_id,
           "implementation_context_id": review.implementation_context_id,
           "provenance_confidence": review.provenance_confidence,
           "provenance_limits": list(provenance_limits(review)),
           "output_sha256": review.context_artifact_sha256,
           "publication": "NOT_PUBLISHED" if comment_id is None else "MATCH", "publication_comment_id": comment_id,
           "review_unit_count": len(review.review_units),
           "spawn_session_id": review.spawn_session_id, "reviewer_id": review.reviewer_id,
           "implementation_binding_id": review.implementation_binding_id,
           "path": str(path), "context_artifact": str(context_path),
           "reasons": [] if review.verdict == "PASS" else ["independent review did not PASS"],
           "evidence_refs": [str(path), str(args.input), str(context_path), *[row.evidence_ref for row in review.findings]]})
    return 0 if review.verdict == "PASS" and not review.blocking_findings else 2


def _readback_readiness_pr(github: GitHub, repository: str, issue_number: int,
                           pr_number: int) -> PRReadback:
    row = github.pull_request(pr_number)
    base, head = row.get("base"), row.get("head")
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    body = row.get("body")
    try:
        association_mode = parse_issue_association(body, issue_number)
    except WorkError as exc:
        raise CLIError(f"PR Issue association is invalid: {exc}") from exc
    if (not isinstance(base, dict) or not isinstance(head, dict)
            or not isinstance(base_repo, dict) or not isinstance(head_repo, dict)
            or not isinstance(base_repo.get("full_name"), str)
            or base_repo["full_name"].lower() != repository.lower()
            or not isinstance(head_repo.get("full_name"), str)
            or not isinstance(body, str)):
        raise CLIError("PR readback lacks exact same-repository identity or a valid Issue association")
    return PRReadback(
        repository=repository, issue_number=issue_number, pr_number=pr_number,
        state=row.get("state"), draft=row.get("draft"),
        base_ref=base.get("ref"), base_sha40=base.get("sha"),
        head_ref=head.get("ref"), head_sha40=head.get("sha"),
        head_repository=head_repo["full_name"], closing_issue_number=issue_number,
        close_on_merge=association_mode == "auto_close",
    ).validate()


def _current_base_evidence_for_pr(root: Path, github: GitHub, repository: str,
                                  issue_number: int, execution_binding: Any,
                                  pr_binding: PRBinding, raw_pr: dict[str, Any]
                                  ) -> CurrentBaseAdvanceEvidence | MainIntegrationEvidence | InitialPRBaseProof | None:
    base_ref, frozen_base_sha = execution_identity_base(execution_binding)
    base = raw_pr.get("base") if isinstance(raw_pr, dict) else None
    current_base = base.get("sha") if isinstance(base, dict) else None
    current_base_ref = base.get("ref") if isinstance(base, dict) else None
    if pr_binding.initial_base_proof is not None:
        if (not isinstance(execution_binding, ExecutionBinding)
                or execution_binding.repository != repository or execution_binding.issue_number != issue_number
                or pr_binding.repository != repository or pr_binding.issue_number != issue_number
                or pr_binding.adc_comment_id != execution_binding.adc_comment_id
                or pr_binding.adc_sha256 != execution_binding.adc_sha256
                or pr_binding.base_sha40 != frozen_base_sha or pr_binding.branch_ref != execution_binding.branch_ref
                or current_base_ref != base_ref):
            raise CLIError("initial PR base proof differs from the current execution subject")
        try:
            return verify_initial_pr_base(root, pr_binding, raw_pr)
        except (WorkError, GitError, CheckpointError) as exc:
            raise CLIError(f"initial PR base proof is invalid: {exc}") from exc
    if is_execution_epoch(execution_binding):
        if (pr_binding.execution_epoch_sha256 != execution_binding.sha256
                or pr_binding.base_sha40 != frozen_base_sha or current_base_ref != base_ref):
            raise CLIError("PR is not anchored to its active execution epoch and base ref")
        if current_base == frozen_base_sha:
            if (pr_binding.current_base_sha40 is not None
                    or pr_binding.current_base_advance_sha256 is not None
                    or pr_binding.main_integration_sha256 is not None):
                raise CLIError("frozen-base PRBinding contains stale current-base proof fields")
            return None
        if (not isinstance(current_base, str) or pr_binding.current_base_sha40 != current_base
                or pr_binding.main_integration_sha256 is None
                or pr_binding.current_base_advance_sha256 is not None):
            raise CLIError("changed execution-epoch base lacks its exact typed main-integration proof")
        try:
            proof = resolve_main_integration(
                root, github, repository=repository, issue_number=issue_number,
                execution_epoch=execution_binding, pr_binding=pr_binding,
                current_pr=raw_pr,
            )
        except (MainIntegrationError, GitHubError, OSError, ValueError) as exc:
            raise CLIError(f"execution-epoch main-integration evidence is invalid: {exc}") from exc
        if proof.new_effective_base_sha40 != current_base:
            raise CLIError("main-integration effective base differs from the live PR base")
        return proof
    if (current_base == frozen_base_sha and pr_binding.current_base_sha40 is None
            and pr_binding.current_base_advance_sha256 is None
            and pr_binding.main_integration_sha256 is None):
        return None
    profile = load_profile(root)
    if profile.activation_issue_number is None:
        raise CLIError("Activation-owned base advance has no configured Activation Issue")
    try:
        return verify_current_base_advance(
            root, github, repository=repository, issue_number=issue_number,
            execution_binding=execution_binding, prior_pr_binding=pr_binding,
            current_pr=raw_pr, activation_issue_number=profile.activation_issue_number,
        )
    except CurrentBaseError as exc:
        raise CLIError(f"current base is not the exact verified Activation transition: {exc}") from exc


def _read_audit_references(
    root: Path, audit: SelfAudit | IndependentReview | IndependentReviewV2 | IndependentReviewV3,
) -> tuple[str, ...]:
    references: list[str] = []
    if isinstance(audit, SelfAudit):
        refs = [ref for item in audit.items for ref in item.evidence_refs]
    else:
        refs = [audit.context_artifact_ref, *(item.evidence_ref for item in audit.findings)]
        if isinstance(audit, IndependentReviewV3):
            refs.extend(ref for item in audit.review_units for ref in item.evidence_refs)
    for ref in refs:
        if isinstance(audit, (IndependentReview, IndependentReviewV2, IndependentReviewV3)) \
                and ref == audit.context_artifact_ref:
            if (not isinstance(ref, str) or Path(ref).is_absolute() or "\\" in ref
                    or any(part in {"", ".", ".."} for part in ref.split("/"))):
                raise CLIError("independent-review context reference is not a canonical workspace-relative path")
            path = root / ref
            try:
                raw = _safe_file_bytes(path, "independent-review context artifact", root=root)
            except (CLIError, OSError) as exc:
                raise CLIError(f"independent-review context artifact cannot be read back: {exc}") from exc
            if hashlib.sha256(raw).hexdigest() != audit.context_artifact_sha256:
                raise CLIError("independent-review context artifact digest changed")
            references.append(str(path))
            continue
        _canonical_ref, _digest = _verified_file_evidence(root, ref)
        references.append(ref)
    return tuple(references)


def _delivery_gate_policy(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    selected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        fixed_migration = (repository.casefold() == BOOTSTRAP_REPOSITORY.casefold()
                           and args.issue in BOOTSTRAP_COHORT)
        activation_issue_number = None
        if not fixed_migration:
            try:
                profile = load_profile(root)
            except ProfileError as exc:
                raise GatePolicyError(f"consumer gate selection requires a valid project.json: {exc}") from exc
            try:
                if discover_repository(root).casefold() != repository.casefold():
                    raise GatePolicyError("GitHub repository does not match the active workspace origin")
            except GitError as exc:
                raise GatePolicyError(f"could not resolve the active repository from this workspace: {exc}") from exc
            activation_issue_number = profile.activation_issue_number
        issue = github.issue(args.issue)
        if issue.get("state") != "open" or issue.get("pull_request") is not None:
            raise GatePolicyError("gate policy selection requires an open Issue")
        selection = choose_gate_for_new_issue(
            github, repository, args.issue, selected_at,
            activation_issue_number=activation_issue_number,
        )
        if selection is None:
            _json({"status": "UNDETERMINED", "repository": repository, "issue": args.issue,
                   "policy": None, "reasons": ["no valid post-activation gate selection is available; activation may be absent/invalid or this Issue may predate activation"]})
            return 2
        comment_id, _body = pin_gate_selection(github, selection)
        if selection.policy_version == BOOTSTRAP_POLICY:
            status = "BOOTSTRAP_BLOCKED"
            reason = "Bootstrap quality checks have not been evaluated for this exact PR subject"
        else:
            status = "PASES_GATE_REQUIRED"
            reason = "normal P-ASES Review Readiness is required for work started after activation"
        _json({"status": status, "repository": repository, "issue": args.issue,
               "policy": selection.policy_version, "gate_selection_comment_id": comment_id,
               "reasons": [reason]})
        return 2 if status == "BOOTSTRAP_BLOCKED" else 0
    except (GatePolicyError, GitHubError) as exc:
        _json({"status": "UNDETERMINED", "repository": repository, "issue": args.issue,
               "policy": None, "reasons": [str(exc)]})
        return 2


def _bootstrap_pr_identity(pr: dict[str, Any]) -> tuple[Any, ...]:
    """Return all PR fields that identify the Bootstrap subject and Issue association."""
    def repo_identity(value: Any) -> tuple[Any, Any]:
        if not isinstance(value, dict):
            return None, None
        full_name = value.get("full_name")
        return (full_name.casefold() if isinstance(full_name, str) else None,
                value.get("id") if type(value.get("id")) is int else None)

    base, head = pr.get("base"), pr.get("head")
    base = base if isinstance(base, dict) else {}
    head = head if isinstance(head, dict) else {}
    return (pr.get("number"), pr.get("state"), pr.get("draft"),
            repo_identity(base.get("repo")), base.get("ref"), base.get("sha"),
            repo_identity(head.get("repo")), head.get("ref"), head.get("sha"),
            pr.get("body"))


def _verify_live_bootstrap_subject(github: GitHub, issue_number: int, pr_number: int,
                                   repository: str, root: Path, subject: BootstrapSubject,
                                   initial_adc: Any, initial_pr: dict[str, Any],
                                   gate_comment_id: int, gate_selection: GateSelection,
                                   gate_selection_body: str) -> None:
    """Re-read the complete PR/ADC/gate identity and require it to match the initial snapshot."""
    current_checkout_subject(root, subject)
    current_adc = read_bootstrap_adc(github, issue_number)
    if current_adc.pointer != initial_adc.pointer:
        raise GatePolicyError("current ADC pointer changed during Bootstrap verification")
    current_pr = github.pull_request(pr_number)
    validate_bootstrap_pr_identity(subject, current_pr, repository)
    if _bootstrap_pr_identity(current_pr) != _bootstrap_pr_identity(initial_pr):
        raise GatePolicyError("current PR identity or Issue-closing body changed during Bootstrap verification")
    current_selection = choose_gate_for_new_issue(
        github, repository, issue_number, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if (current_selection is None or current_selection.issue_number != issue_number
            or current_selection.repository.casefold() != repository.casefold()
            or current_selection.policy_version != gate_selection.policy_version):
        raise GatePolicyError("current fixed gate selection changed during Bootstrap verification")
    current_gate_id, pinned_selection, current_gate_body = read_gate_selection(github, issue_number)
    if (current_gate_id != gate_comment_id or pinned_selection.payload() != gate_selection.payload()
            or current_gate_body != gate_selection_body):
        raise GatePolicyError("pinned gate selection identity changed during Bootstrap verification")


def _publish_bootstrap_observation(github: GitHub, issue_number: int,
                                   result: BootstrapResult) -> int:
    """Publish and verify that this exact append-only observation is the latest one."""
    expected = result.payload()
    last_error: Exception | None = None
    for _attempt in range(2):
        try:
            comment_id, _body = publish_immutable_record(
                github, issue_number, "PASES_BOOTSTRAP_REVIEW_V1", expected)
            if read_bootstrap_evidence(github, issue_number, comment_id) != expected:
                raise GatePolicyError("Bootstrap evidence payload readback does not match the current result")
        except (GatePolicyError, GitHubError) as exc:
            last_error = exc
        else:
            last_error = None
        try:
            latest = read_latest_bootstrap_evidence(github, issue_number)
            if latest is not None and latest[1] == expected:
                return latest[0]
            last_error = GatePolicyError("published Bootstrap result is not the latest append-only observation")
        except (GatePolicyError, GitHubError) as exc:
            last_error = exc
    detail = f": {last_error}" if last_error is not None else ""
    raise GatePolicyError(f"Bootstrap evidence publish/readback did not become current{detail}")


def _append_blocked_bootstrap_observation(github: GitHub, issue_number: int,
                                          result: BootstrapResult,
                                          reasons: tuple[str, ...]) -> tuple[BootstrapResult, int]:
    blocked = replace(result, status="BOOTSTRAP_BLOCKED",
                      reasons=tuple(dict.fromkeys(result.reasons + reasons))).validate()
    return blocked, _publish_bootstrap_observation(github, issue_number, blocked)


def _delivery_bootstrap_check(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    reasons: list[str] = []
    try:
        bootstrap_adc = read_bootstrap_adc(github, args.issue)
        pr = github.pull_request(args.pr)
        base, head = pr.get("base"), pr.get("head")
        if not isinstance(base, dict) or not isinstance(head, dict):
            raise GatePolicyError("current PR base/head readback is incomplete")
        base_sha, head_sha = base.get("sha"), head.get("sha")
        if not isinstance(base.get("ref"), str) or not isinstance(base_sha, str):
            raise GatePolicyError("current PR base ref/SHA readback is incomplete")
        if not isinstance(head.get("ref"), str) or not isinstance(head_sha, str):
            raise GatePolicyError("current PR head ref/SHA readback is incomplete")
        subject = BootstrapSubject(repository, args.issue, args.pr, bootstrap_adc.pointer.comment_id,
                                  bootstrap_adc.pointer.sha256, base["ref"], base_sha,
                                  head["ref"], head_sha).validate()
        selection = choose_gate_for_new_issue(
            github, repository, args.issue, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        if selection is None or selection.policy_version != BOOTSTRAP_POLICY:
            raise GatePolicyError("Issue does not resolve to the fixed Bootstrap policy")
        gate_comment_id, gate_selection_body = pin_gate_selection(github, selection)
        read_gate_id, gate_selection, read_gate_body = read_gate_selection(github, args.issue)
        if (read_gate_id != gate_comment_id or read_gate_body != gate_selection_body
                or gate_selection.issue_number != args.issue
                or gate_selection.repository.casefold() != repository.casefold()
                or gate_selection.policy_version != BOOTSTRAP_POLICY):
            raise GatePolicyError("pinned gate selection does not match the current Bootstrap subject")
    except (ADCError, GatePolicyError, GitHubError, KeyError, TypeError) as exc:
        _json({"status": "BOOTSTRAP_BLOCKED", "subject": None,
               "reasons": [f"current ADC/PR/gate selection readback failed: {exc}"],
               "evidence_refs": []})
        return 2

    if bootstrap_adc.pointer.state != "approved":
        reasons.append(f"current child ADC approval state is {bootstrap_adc.pointer.state}; explicit approved state is required")

    try:
        local_checks = run_local_bootstrap_checks_bound(root, subject)
    except (GatePolicyError, OSError) as exc:
        local_checks = ()
        reasons.append(f"local exact-head verification failed: {exc}")

    try:
        profile = load_profile(root)
        check_runs = github.check_runs_for_ref(subject.head_sha40)
        workflow_runs = github.workflow_runs_for_ref(subject.head_sha40)
        response_repository = repository
    except (ProfileError, GitHubError) as exc:
        reasons.append(f"current-head CI/profile readback failed: {exc}")
        check_runs, workflow_runs = [], []
        try:
            profile = load_profile(root)
        except ProfileError:
            profile = None

    # Recheck after local and GitHub verification; a checkout change invalidates every result.
    try:
        current_checkout_subject(root, subject)
    except GatePolicyError as exc:
        reasons.append(f"local checkout changed during Bootstrap verification: {exc}")
    required_names = tuple(name for name, _app_id in profile.required_checks) if profile else ()
    unverified_hosts = tuple(args.unverified_host)
    try:
        policy_sha256 = bootstrap_policy_digest()
    except GatePolicyError as exc:
        policy_sha256 = None
        reasons.append(f"Bootstrap policy fingerprint failed: {exc}")
    result = evaluate_bootstrap(
        subject, pr=pr, response_repository=repository, workflow_runs=workflow_runs, check_runs=check_runs,
        required_check_names=required_names, local_checks=local_checks,
        adc_requirement_ids=(), adc_checklist_ids=(),
        self_review=None, independent_review=None, unverified_hosts=unverified_hosts,
        bootstrap_policy_sha256=policy_sha256)
    if reasons:
        result = replace(result, status="BOOTSTRAP_BLOCKED",
                         reasons=tuple(dict.fromkeys(result.reasons + tuple(reasons)))).validate()

    # Re-read the complete immutable ADC, PR, and fixed gate selection before publishing.
    snapshot_stable = True
    try:
        _verify_live_bootstrap_subject(
            github, args.issue, args.pr, repository, root, subject, bootstrap_adc, pr,
            gate_comment_id, gate_selection, gate_selection_body)
    except (ADCError, GatePolicyError, GitHubError, AttributeError) as exc:
        snapshot_stable = False
        result = replace(result, status="BOOTSTRAP_BLOCKED",
                         reasons=tuple(dict.fromkeys(result.reasons + (str(exc),)))).validate()

    evidence_comment_id = None
    if snapshot_stable:
        try:
            # This final clean-checkout read is immediately before publication.
            current_checkout_subject(root, subject)
            evidence_comment_id = _publish_bootstrap_observation(github, args.issue, result)
            post_publish_failures: list[str] = []
            try:
                _verify_live_bootstrap_subject(
                    github, args.issue, args.pr, repository, root, subject, bootstrap_adc, pr,
                    gate_comment_id, gate_selection, gate_selection_body)
            except (ADCError, GatePolicyError, GitHubError, AttributeError) as exc:
                post_publish_failures.append(f"PR/ADC/gate selection changed during evidence publication: {exc}")
            try:
                current_checkout_subject(root, subject)
            except GatePolicyError as exc:
                post_publish_failures.append(f"local checkout changed during evidence publication: {exc}")
            if post_publish_failures:
                # A published READY must not remain the latest observation after any subject drift.
                result, evidence_comment_id = _append_blocked_bootstrap_observation(
                    github, args.issue, result, tuple(post_publish_failures))
        except (ADCError, GatePolicyError, GitHubError, AttributeError) as exc:
            reasons = tuple(dict.fromkeys(result.reasons + (str(exc),)))
            _json({"status": "BOOTSTRAP_BLOCKED", "subject": subject.as_dict(), "reasons": list(reasons),
                   "gate_selection_comment_id": gate_comment_id, "evidence_comment_id": evidence_comment_id,
                   "evidence_refs": ([f"Issue #{args.issue} comment {evidence_comment_id}"]
                                     if evidence_comment_id else [])})
            return 2
    _json({"status": result.status, "subject": subject.as_dict(), "reasons": list(result.reasons),
           "gate_selection_comment_id": gate_comment_id, "evidence_comment_id": evidence_comment_id,
           "evidence_sha256": result.sha256 if evidence_comment_id else None,
           "evidence_refs": ([f"Issue #{args.issue} comment {evidence_comment_id}"] if evidence_comment_id else [])})
    return 0 if result.status == "BOOTSTRAP_TECHNICAL_READY" else 2


def _issue_kind_phase(issue: Any, issue_number: int) -> tuple[IssueKind, Phase, frozenset[Attention]]:
    """Read the kind, phase, and attention state for lifecycle gates."""
    if (not isinstance(issue, dict) or issue.get("number") != issue_number
            or issue.get("state") != "open" or issue.get("pull_request") is not None):
        raise CLIError("workflow phase check requires the same open non-PR Issue")
    rows = issue.get("labels")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise CLIError("Issue workflow labels are invalid")
    labels = [row.get("name") for row in rows]
    if any(not isinstance(label, str) for label in labels):
        raise CLIError("Issue workflow labels contain a malformed name")
    try:
        kind = resolve_issue_kind(issue)
        phase = current_phase(labels)
        attention = parse_attention_labels(labels)
    except PhaseError as exc:
        raise CLIError(str(exc)) from exc
    return kind, phase, attention


def _readiness_phase_blocker(kind: IssueKind, phase: Phase, attention: frozenset[Attention], subject: Any,
                             result: Any, root: Path) -> str | None:
    """Allow new readiness only during verification or an exact active review session."""
    if attention:
        return ("Review Readiness cannot pass while Issue has an attention:* state; "
                "clear attention through the existing attention workflow before continuing")
    if kind not in {IssueKind.SINGLE, IssueKind.CHILD}:
        return None
    if phase is Phase.VERIFICATION:
        return None
    if phase is not Phase.USER_REVIEW:
        return (f"Review Readiness cannot pass while Issue phase is {phase.value}; "
                "single/child readiness is permitted only in verification or an exact active User Review")
    if getattr(result, "status", None) != "PASS":
        return "phase:user-review readiness may only be recomputed for the immutable active User Review session"
    try:
        review_subject = UserReviewSubject(subject, result.sha256).validate()
        session = read_review_session(review_session_path(root, review_subject))
    except (UserReviewError, OSError, AttributeError, ValueError) as exc:
        return ("phase:user-review cannot create a new Readiness PASS; an immutable session for the exact "
                f"subject and Readiness SHA is required ({exc})")
    if session.subject != review_subject:
        return "phase:user-review User Review session differs from the exact subject and Readiness SHA"
    return None


def _result_after_reads(function: Any) -> Any:
    """Print the result only after the reads behind it were confirmed at the end of the pass."""
    @functools.wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> int:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exit_code = function(*args, **kwargs)
        sys.stdout.write(output.getvalue())
        return exit_code
    return wrapped


@_result_after_reads
@verified_reads
def _delivery_readiness(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    if (metrics := current_metrics()) is not None:
        metrics.stage("readiness", 1)
    blockers: list[str] = []
    published_refs: list[str] = []
    verified_adc = None
    issue_kind: IssueKind | None = None
    issue_phase: Phase | None = None
    issue_attention: frozenset[Attention] = frozenset()
    try:
        issue_row, verified_adc = _approved_issue_adc(github, args.issue, repository)
        issue_kind, issue_phase, issue_attention = _issue_kind_phase(issue_row, args.issue)
        if issue_attention:
            blockers.append(
                "Review Readiness cannot pass while Issue has an attention:* state; "
                "clear attention through the existing attention workflow before continuing"
            )
        if (issue_kind in {IssueKind.SINGLE, IssueKind.CHILD}
                and issue_phase not in {Phase.VERIFICATION, Phase.USER_REVIEW}):
            blockers.append(
                f"Review Readiness cannot pass while Issue phase is {issue_phase.value}; "
                "single/child readiness is permitted only in verification or an exact active User Review"
            )
    except (ADCError, CLIError, GitHubError) as exc:
        blockers.append(f"current open Issue/approved ADC readback failed: {exc}")

    plan = None
    required_item_ids: tuple[str, ...] = ()
    if verified_adc is not None:
        try:
            plan, _reqs, _oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified_adc)
        except (PlanError, OracleTraceError, CLIError, OSError) as exc:
            blockers.append(f"current Verification Plan readback failed: {exc}")

    subject = None
    if verified_adc is not None and plan is not None:
        try:
            subject = _subject(repository, args.issue, args.pr, args.head, verified_adc, plan)
        except (CLIError, EvidenceError) as exc:
            blockers.append(f"exact readiness subject is invalid: {exc}")

    pr_readback = None
    try:
        pr_readback = _readback_readiness_pr(github, repository, args.issue, args.pr)
    except (GitHubError, CLIError, ReadinessError) as exc:
        blockers.append(f"current GitHub PR readback failed: {exc}")

    pr_binding = None
    binding: ExecutionIdentity | None = None
    identity_evidence_paths: tuple[Path, ...] = ()
    binding_path = execution_binding_path(root, args.issue)
    try:
        binding = _read_execution_identity(github, root, repository, args.issue, verified_adc)
        pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
        if binding.repository != repository or binding.issue_number != args.issue:
            raise CLIError("execution identity repository/Issue does not match")
        identity_evidence_paths = _identity_evidence_paths(root, args.issue, binding)
        if isinstance(binding, AdoptedExecutionEpoch):
            if (pr_binding.adoption_id != binding.adoption_id
                    or pr_binding.adc_comment_id != (None if verified_adc is None else verified_adc.pointer.comment_id)
                    or pr_binding.adc_sha256 != (None if verified_adc is None else verified_adc.pointer.sha256)):
                blockers.append("adopted epoch lacks a current-generation PRBinding bridge")
        elif is_execution_epoch(binding):
            if (pr_binding.execution_epoch_sha256 != binding.sha256
                    or pr_binding.adoption_id is not None
                    or pr_binding.adc_comment_id != (None if verified_adc is None else verified_adc.pointer.comment_id)
                    or pr_binding.adc_sha256 != (None if verified_adc is None else verified_adc.pointer.sha256)):
                blockers.append("PRBinding does not bridge the active execution epoch identity")
        elif (pr_binding.execution_epoch_sha256 is not None
              or binding.adc_comment_id != (None if verified_adc is None else verified_adc.pointer.comment_id)
              or binding.adc_sha256 != (None if verified_adc is None else verified_adc.pointer.sha256)):
            blockers.append("ExecutionBinding belongs to a stale ADC pointer")
    except (ExecutionError, CheckpointError, CLIError, OSError) as exc:
        blockers.append(f"current immutable work/PR binding readback failed: {exc}")

    if (verified_adc is not None and issue_kind in {IssueKind.SINGLE, IssueKind.CHILD}
            and binding is not None):
        scope_report = approved_path_scope(root, verified_adc, binding, github)
        if scope_report["status"] != "PASS":
            blockers.extend("approved ADC scope audit failed: " + item
                            for item in scope_report.get("blockers", ()))

    current_base_evidence = None
    if binding is not None and pr_binding is not None and pr_readback is not None:
        try:
            current_base_evidence = _current_base_evidence_for_pr(
                root, github, repository, args.issue, binding, pr_binding, github.pull_request(args.pr),
            )
        except (CLIError, CurrentBaseError, MainIntegrationError, ProfileError, GitHubError, OSError, ValueError) as exc:
            blockers.append(f"current-base transition readback failed: {exc}")

    work_context = None
    if binding is not None:
        try:
            work_context = WorkContext(
                binding, head_sha40(root), current_branch(root), worktree_clean(root),
                execution_identity_digest(binding),
            ).validate()
        except (GitError, ValueError) as exc:
            blockers.append(f"current local work context readback failed: {exc}")

    verification = None
    verification_args = argparse.Namespace(issue=args.issue, pr=args.pr, head=args.head, plan=args.plan)
    try:
        saved_verification = read_verification_result(args.verification)
        current_verification, _evidence_refs = _calculate_verification(
            verification_args, repository, root, github,
        )
        if saved_verification != current_verification:
            blockers.append("saved #29 Verification is stale relative to current ADC/Plan/Evidence/Checks")
        elif subject is None or saved_verification.subject != subject:
            blockers.append("saved #29 Verification does not match the current exact subject")
        else:
            verification = current_verification
            comment_id = _exact_published(github, args.issue,
                                          _result_comment("verification", current_verification.as_json()))
            if comment_id is None:
                blockers.append("exact current #29 Verification result comment is not published on the Issue")
            else:
                published_refs.append(f"issue-comment:{comment_id}")
    except (VerificationError, ADCError, PlanError, OracleTraceError, EvidenceError,
            MainIntegrationError, GitHubError, CLIError, OSError, ValueError) as exc:
        blockers.append(f"#29 Verification readback/recomputation failed: {exc}")

    acceptance = None
    try:
        saved_acceptance = read_acceptance_result(args.acceptance)
        current_acceptance = _acceptance_recompute_saved(
            argparse.Namespace(issue=args.issue), repository, root, github, saved_acceptance,
            verification_result=verification,
        )
        if subject is None or saved_acceptance.subject != subject or current_acceptance != saved_acceptance:
            blockers.append("saved #29 Acceptance is stale or does not match the current exact subject")
        else:
            acceptance = current_acceptance
            comment_id = _exact_published(github, args.issue,
                                          _result_comment("acceptance", current_acceptance.as_json()))
            if comment_id is None:
                blockers.append("exact current #29 Acceptance result comment is not published on the Issue")
            else:
                published_refs.append(f"issue-comment:{comment_id}")
    except (AcceptanceError, ADCError, PlanError, OracleTraceError, EvidenceError,
            VerificationError, GitHubError, CLIError, OSError) as exc:
        blockers.append(f"#29 Acceptance readback/recomputation failed: {exc}")

    self_audit = None
    independent_review = None
    if verified_adc is not None:
        try:
            checklist_text = verified_adc.contract.section("reviewer_checklist")
            checklist_rows = [match.group(1) for line in checklist_text.splitlines()
                              if line.strip() and (match := CHECKLIST_LINE.fullmatch(line))]
            required_item_ids = tuple(sorted((*verified_adc.contract.requirement_ids,
                                              *(f"checklist:{index:02d}" for index in range(1, len(checklist_rows) + 1)))))
        except (KeyError, ValueError) as exc:
            blockers.append(f"ADC self-audit checklist cannot be reconstructed: {exc}")
        try:
            self_audit = read_self_audit(args.self_audit)
            self_audit.validate(required_item_ids)
            if subject is None or self_audit.subject != subject:
                blockers.append("self-audit is stale or does not match the current exact subject")
            _read_audit_references(root, self_audit)
        except (AuditError, CLIError, OSError) as exc:
            blockers.append(f"self-audit readback/evidence validation failed: {exc}")
            self_audit = None
        try:
            independent_review = read_independent_review(args.independent_review)
            if isinstance(independent_review, IndependentReviewV3):
                independent_review.validate(required_item_ids)
            else:
                independent_review.validate()
                blockers.append("independent review lacks child-authored complete review-unit coverage")
            if subject is None or independent_review.subject != subject:
                blockers.append("independent review is stale or does not match the current exact subject")
            if (binding is not None and independent_review.implementation_context_id
                    != execution_identity_context_id(binding)):
                blockers.append("independent-review implementation context does not match the current work binding")
            _read_audit_references(root, independent_review)
        except (AuditError, CLIError, OSError) as exc:
            blockers.append(f"independent-review readback/evidence validation failed: {exc}")
            independent_review = None

    dependency_reasons: tuple[str, ...] = ()
    if verified_adc is not None:
        dependency_reasons = _unaccepted_dependencies(github, verified_adc.contract)
        blockers.extend(dependency_reasons)

    check_sha = None if verification is None else verification.check_result_sha256
    try:
        profile = load_profile(root)
        policy = profile.required_check_policy()
        if verification is None or verification.required_check_policy_sha256 != policy.sha256:
            blockers.append("current Required Check policy has no matching trusted #29 Verification")
    except (ProfileError, VerificationError) as exc:
        blockers.append(f"Required Check policy cannot be trusted: {exc}")

    merge_details = None
    if subject is not None and verified_adc is not None:
        # Earlier read-only checks may share immutable ADC history within this
        # command. Start the final gate with a fresh journal read before using
        # any cached generation evidence for persistence.
        renew_verification_reads()
        refresh_adc_forward_generation_session(github, args.issue)
        try:
            final_issue = github.issue(args.issue)
            if final_issue.get("number") != args.issue or final_issue.get("state") != "open":
                blockers.append("Issue changed from open before Review Readiness persistence")
            elif issue_kind is not None and issue_phase is not None:
                final_kind, final_phase, final_attention = _issue_kind_phase(final_issue, args.issue)
                if (final_kind, final_phase, final_attention) != (issue_kind, issue_phase, issue_attention):
                    blockers.append("Issue kind/phase/attention changed before Review Readiness persistence")
        except (GitHubError, CLIError) as exc:
            blockers.append(f"Issue final readback failed before Readiness persistence: {exc}")
        try:
            last_adc = verify_adc(github, args.issue)
            if last_adc.pointer != verified_adc.pointer:
                blockers.append("ADC pointer changed before Review Readiness persistence")
        except (ADCError, GitHubError) as exc:
            blockers.append(f"ADC final readback failed before Readiness persistence: {exc}")
        try:
            last_pr = _readback_readiness_pr(github, repository, args.issue, args.pr)
            if last_pr != pr_readback:
                blockers.append("PR identity/base/head changed before Review Readiness persistence")
        except (GitHubError, CLIError, ReadinessError) as exc:
            blockers.append(f"PR final readback failed before Readiness persistence: {exc}")
        if pr_readback is not None and pr_readback.close_on_merge:
            # The merge plan repeats this check, so a wrong PR is found before User Review.
            try:
                merge_details = ordinary_merge_details(
                    github, issue_number=args.issue, pr_number=args.pr, pr_head_sha40=subject.pr_head_sha40,
                )
            except (OwnerAuthorizationError, OwnerDecisionError, GitHubError, OSError, ValueError) as exc:
                blockers.append(f"a merge plan could not be created for this PR: {exc}")
        if current_base_evidence is not None and binding is not None and pr_binding is not None:
            try:
                final_pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
                final_base_evidence = _current_base_evidence_for_pr(
                    root, github, repository, args.issue, binding, final_pr_binding, github.pull_request(args.pr),
                )
                if final_base_evidence != current_base_evidence:
                    blockers.append("current-base evidence changed before Readiness persistence")
            except (CheckpointError, CLIError, CurrentBaseError, MainIntegrationError, ProfileError,
                    GitHubError, OSError, ValueError) as exc:
                blockers.append(f"current-base final readback failed before Readiness persistence: {exc}")
        try:
            if (current_branch(root) != (None if pr_readback is None else pr_readback.head_ref)
                    or head_sha40(root) != subject.pr_head_sha40 or not worktree_clean(root)
                    or (pr_readback is not None
                        and remote_branch_sha(root, pr_readback.head_ref) != subject.pr_head_sha40)):
                blockers.append("local worktree or remote branch changed before Readiness persistence")
        except GitError as exc:
            blockers.append(f"local/remote branch final readback failed before Readiness persistence: {exc}")
        last_verification = None
        if verification is not None:
            try:
                last_verification, _last_refs = _calculate_verification(
                    verification_args, repository, root, github,
                )
                if last_verification != verification:
                    blockers.append("#29 Verification/Required Checks changed before Readiness persistence")
            except (VerificationError, ADCError, PlanError, OracleTraceError, EvidenceError,
                    GitHubError, CLIError, OSError) as exc:
                blockers.append(f"#29 final Verification/Check Runs readback failed: {exc}")
        if acceptance is not None:
            try:
                last_acceptance = _acceptance_recompute_saved(
                    argparse.Namespace(issue=args.issue), repository, root, github, acceptance,
                    verification_result=last_verification,
                )
                if last_acceptance != acceptance:
                    blockers.append("#29 Acceptance changed before Readiness persistence")
            except (AcceptanceError, ADCError, PlanError, OracleTraceError, EvidenceError,
                    VerificationError, MainIntegrationError, GitHubError, CLIError, OSError, ValueError) as exc:
                blockers.append(f"#29 final Acceptance readback failed: {exc}")
        if binding is not None:
            try:
                final_binding = _read_execution_identity(github, root, repository, args.issue, verified_adc)
                final_pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
                if final_binding != binding or final_pr_binding != pr_binding:
                    blockers.append("immutable execution identity or PRBinding changed before Readiness persistence")
            except (ExecutionError, CheckpointError, OSError) as exc:
                blockers.append(f"work binding final readback failed before Readiness persistence: {exc}")
        if self_audit is not None:
            try:
                final_audit = read_self_audit(args.self_audit)
                final_audit.validate(required_item_ids)
                if final_audit != self_audit:
                    blockers.append("self-audit changed before Readiness persistence")
                _read_audit_references(root, final_audit)
            except (AuditError, CLIError, OSError) as exc:
                blockers.append(f"self-audit final readback failed before Readiness persistence: {exc}")
        if independent_review is not None:
            try:
                final_review = read_independent_review(args.independent_review)
                if isinstance(final_review, IndependentReviewV3):
                    final_review.validate(required_item_ids)
                else:
                    final_review.validate()
                if final_review != independent_review:
                    blockers.append("independent review changed before Readiness persistence")
                _read_audit_references(root, final_review)
            except (AuditError, CLIError, OSError) as exc:
                blockers.append(f"independent-review final readback failed before Readiness persistence: {exc}")

    # Re-read the lifecycle labels immediately before evaluating/persisting Readiness.
    # In particular, attention must not change between the earlier gate checks and a new PASS.
    if subject is not None and issue_kind is not None and issue_phase is not None:
        try:
            latest_issue = github.issue(args.issue)
            latest_kind, latest_phase, latest_attention = _issue_kind_phase(latest_issue, args.issue)
            if (latest_kind, latest_phase, latest_attention) != (issue_kind, issue_phase, issue_attention):
                blockers.append("Issue kind/phase/attention changed immediately before Readiness evaluation")
            if latest_attention:
                blocker = (
                    "Review Readiness cannot pass while Issue has an attention:* state; "
                    "clear attention through the existing attention workflow before continuing"
                )
                if blocker not in blockers:
                    blockers.append(blocker)
        except (GitHubError, CLIError) as exc:
            blockers.append(f"Issue phase/attention final readback failed before Readiness evaluation: {exc}")

    if subject is None:
        _json({"status": "BLOCKED", "subject": None, "subject_sha256": None,
               "reasons": blockers or ["exact readiness subject is unavailable"], "evidence_refs": []})
        return 2

    # A complete evaluator result is still emitted when external inputs are missing.
    result = evaluate_readiness(
        subject=subject, pr=pr_readback, pr_binding=pr_binding, work_context=work_context,
        verification=verification, acceptance=acceptance, self_audit=self_audit,
        required_item_ids=required_item_ids, independent_review=independent_review,
        required_checks_sha256=check_sha, blocker_reasons=blockers,
        current_base_advance=(current_base_evidence
                              if isinstance(current_base_evidence, CurrentBaseAdvanceEvidence) else None),
        main_integration=(current_base_evidence
                          if isinstance(current_base_evidence, MainIntegrationEvidence) else None),
        initial_base_proof=(current_base_evidence
                            if isinstance(current_base_evidence, InitialPRBaseProof) else None),
        merge_details=merge_details,
    )
    if issue_kind is not None and issue_phase is not None:
        phase_blocker = _readiness_phase_blocker(
            issue_kind, issue_phase, issue_attention, subject, result, root,
        )
        if phase_blocker is not None and phase_blocker not in blockers:
            blockers.append(phase_blocker)
            result = evaluate_readiness(
                subject=subject, pr=pr_readback, pr_binding=pr_binding, work_context=work_context,
                verification=verification, acceptance=acceptance, self_audit=self_audit,
                required_item_ids=required_item_ids, independent_review=independent_review,
                required_checks_sha256=check_sha, blocker_reasons=blockers,
                current_base_advance=(current_base_evidence
                                      if isinstance(current_base_evidence, CurrentBaseAdvanceEvidence) else None),
                main_integration=(current_base_evidence
                                  if isinstance(current_base_evidence, MainIntegrationEvidence) else None),
                initial_base_proof=(current_base_evidence
                                    if isinstance(current_base_evidence, InitialPRBaseProof) else None),
                merge_details=merge_details,
            )
    # The local result is saved only after the last reads were confirmed.
    renew_verification_reads()
    path = readiness_path(root, result)
    with _newest_result(path):
        write_readiness(path, result)
    review_schema = ("PASES_INDEPENDENT_REVIEW_V3" if isinstance(independent_review, IndependentReviewV3)
                     else "PASES_INDEPENDENT_REVIEW_V2" if isinstance(independent_review, IndependentReviewV2)
                     else "PASES_INDEPENDENT_REVIEW_V1" if isinstance(independent_review, IndependentReview)
                     else None)
    review_confidence = (independent_review.provenance_confidence
                         if isinstance(independent_review, (IndependentReviewV2, IndependentReviewV3))
                         else "LEGACY_UNSPECIFIED" if isinstance(independent_review, IndependentReview)
                         else None)
    missing_host_ids = ([name for name in ("spawn_session_id", "reviewer_id", "implementation_binding_id")
                         if getattr(independent_review, name) is None]
                        if isinstance(independent_review, (IndependentReviewV2, IndependentReviewV3)) else [])
    _json({"status": result.status, "subject": result.subject.as_dict(),
           "subject_sha256": result.subject.sha256, "readiness_sha256": result.sha256,
           "independent_review_schema": review_schema,
           "independent_review_provenance_confidence": review_confidence,
           "independent_review_missing_host_ids": missing_host_ids,
           "independent_review_unit_ids": ([item.item_id for item in independent_review.review_units]
                                           if isinstance(independent_review, IndependentReviewV3) else []),
           "ready_for_user_review": result.ready_for_user_review, "path": str(path),
           "reasons": list(result.reasons),
           "evidence_refs": [str(path), str(args.plan), str(args.verification), str(args.acceptance),
                             str(args.self_audit), str(args.independent_review),
                             *(str(identity_path) for identity_path in identity_evidence_paths),
                             str(pr_binding_path(root, args.issue, github=github)),
                             *([str(current_base_advance_path(root, args.issue))]
                               if isinstance(current_base_evidence, CurrentBaseAdvanceEvidence) else []),
                             *([f"issue-comment:{current_base_evidence.comment_id}"]
                               if isinstance(current_base_evidence, MainIntegrationEvidence)
                               and current_base_evidence.comment_id is not None else []), *published_refs]})
    return 0 if result.status == "PASS" else 2


def _review_payload_from_github(github: GitHub, subject: UserReviewSubject,
                                *, observed_at: str, verify_participants: bool = False,
                                reviewer_ids: Iterable[int] = (),
                                historical: FeedbackSnapshot | None = None) -> FeedbackSnapshot:
    if historical is not None and historical.validate().subject != subject:
        raise UserReviewError("historical feedback belongs to another exact User Review subject")
    historical_keys = {(event.channel, event.event_id) for event in historical.events
                       if event.channel != "chat"} if historical is not None else set()
    verification_subject = subject.verification_subject
    issue_comments = github.issue_comments(verification_subject.issue_number)
    # Verified PR_MERGE operation comments are machine authorization records,
    # not new human questions about the reviewed PR. Exclude *only* these
    # authenticated, direct/list/direct-verified owner carriers. Ordinary
    # feedback is projected to the verified participants below.
    marked = [row for row in issue_comments
              if isinstance(row, dict)
              and _has_owner_decision_marker(row.get("body"))
              and isinstance(row.get("user"), dict)
              and row["user"].get("type") == "User"]
    carrier_owner_id = (_TRUSTED_OWNER_ID
                        if verification_subject.repository.casefold() == "puchinya/ai-agent-workflow"
                        else _review_repository_owner_id(github) if marked else None)
    if carrier_owner_id is not None and any(
            row["user"].get("id") == carrier_owner_id for row in marked):
        history = _verified_owner_history(github, verification_subject.issue_number)
        excluded = {comment_id for comment_id, decision in history
                    if decision.operation == "PR_MERGE"
                    and decision.pr_number == verification_subject.pr_number}
        listed = {row.get("id") for row in issue_comments if isinstance(row, dict)}
        if not excluded.issubset(listed):
            raise GitHubError("verified PR_MERGE carrier changed during User Review feedback readback")
        issue_comments = [row for row in issue_comments if row.get("id") not in excluded]
    pr_comments = github.pull_conversation_comments(verification_subject.pr_number)
    pr_reviews = github.pull_reviews(verification_subject.pr_number)
    diff_comments = github.pull_diff_comments(verification_subject.pr_number)
    threads = github.pull_review_threads(verification_subject.pr_number)
    if any(not isinstance(thread, dict) for thread in threads):
        raise GitHubError("GitHub review thread readback is malformed")
    events = normalize_github_feedback(issue_comments=issue_comments, pr_comments=pr_comments,
                                       pr_reviews=pr_reviews, diff_comments=diff_comments)
    ordered = tuple(sorted(events, key=lambda row: (row.channel, row.event_id)))
    snapshot = FeedbackSnapshot(subject, ordered, (), observed_at).validate()
    if not verify_participants:
        unresolved = tuple(sorted(thread["id"] for thread in threads
                                  if thread.get("isResolved") is False and thread.get("isOutdated") is False))
        return replace(snapshot, unresolved_thread_ids=unresolved).validate()
    owner_id = _review_repository_owner_id(github) if ordered else None
    participants = (_review_participant_ids(github, snapshot, owner_id, events=ordered)
                    if owner_id is not None else frozenset())
    explicit_reviewers = frozenset(reviewer_ids)
    if any(type(user_id) is not int or user_id < 1 for user_id in explicit_reviewers):
        raise GitHubError("explicit reviewer identity is invalid")
    participants = participants | explicit_reviewers
    active = [thread for thread in threads if thread.get("isResolved") is False
              and thread.get("isOutdated") is False]
    unresolved: list[str] = []
    if active:
        by_id = {event.event_id: event for event in ordered if event.channel == "diff-comment"}
        for thread in active:
            comments = thread.get("comments")
            if (not isinstance(thread.get("id"), str) or not isinstance(comments, list) or not comments
                    or any(not isinstance(row, dict) or type(row.get("databaseId")) is not int
                           or str(row["databaseId"]) not in by_id for row in comments)):
                raise GitHubError("GitHub review thread author evidence is incomplete")
            thread_events = tuple(by_id[str(row["databaseId"])] for row in comments)
            if any(event.actor_type == "User" and event.actor_id in participants
                   for event in thread_events):
                unresolved.append(thread["id"])
    # Decision-like comments from verified nonparticipants have no review authority.
    authoritative = tuple(event for event in ordered
                          if (event.channel, event.event_id) in historical_keys
                          or (event.actor_type == "User" and event.actor_id in participants))
    return FeedbackSnapshot(subject, authoritative, tuple(sorted(unresolved)), observed_at).validate()


def _review_repository_owner_id(github: GitHub) -> int:
    """Resolve a human owner; organization owners grant no implicit human authority."""
    metadata = github.repository_metadata()
    owner = metadata.get("owner") if isinstance(metadata, dict) else None
    if (not isinstance(metadata, dict) or not isinstance(metadata.get("full_name"), str)
            or metadata["full_name"].casefold() != github.repo.casefold()
            or not isinstance(owner, dict) or type(owner.get("id")) is not int or owner["id"] < 1
            or owner.get("type") not in {"User", "Organization"}
            or not isinstance(owner.get("login"), str)
            or owner["login"].casefold() != github.repo.split("/", 1)[0].casefold()):
        raise ADCError("repository owner identity is incomplete or mismatched")
    return owner["id"] if owner["type"] == "User" else 0


def _review_participant_ids(github: GitHub, snapshot: FeedbackSnapshot, owner_id: int, *,
                            events: Iterable[FeedbackEvent] | None = None) -> frozenset[int]:
    """Verify current repository permission for feedback that could block approval."""
    from .adc import _comment_carrier_role

    cache: dict[str, tuple[int, str | None]] = {}
    participants: set[int] = set()
    for event in (snapshot.events if events is None else events):
        if events is None and (event.deleted or event.kind not in {"changes_requested", "blocked"}):
            continue
        role = _comment_carrier_role(github, {"user": {
            "id": event.actor_id, "login": event.actor_login, "type": event.actor_type,
        }}, owner_id, cache)
        if role is not None and event.actor_id is not None:
            participants.add(event.actor_id)
    return frozenset(participants)


def _approved_review_snapshot(root: Path, session: UserReviewSession,
                              feedback_sha256: str | None) -> FeedbackSnapshot:
    """Find the immutable snapshot whose events the preceding approval bound."""
    if not isinstance(feedback_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", feedback_sha256):
        raise OwnerAuthorizationError("preceding approval has no valid feedback digest")
    folder = review_session_path(root, session.subject).parent
    if path_has_symlink(folder) or not folder.is_dir():
        raise OwnerAuthorizationError("saved approved feedback directory is unavailable")
    for path in sorted(folder.iterdir()):
        if not re.fullmatch(r"[0-9a-f]{64}\.json", path.name):
            continue
        snapshot = read_feedback_snapshot(path)
        if snapshot.sha256 != path.stem or snapshot.subject != session.subject:
            raise OwnerAuthorizationError("saved feedback snapshot identity is invalid")
        if feedback_digest(snapshot.events) == feedback_sha256:
            return snapshot
    raise OwnerAuthorizationError("saved feedback for the preceding approval is missing")


def _latest_review_snapshot(root: Path, subject: UserReviewSubject) -> FeedbackSnapshot | None:
    folder = Path(root).absolute() / ".p_ases" / "user-review" / str(subject.verification_subject.issue_number) / subject.sha256
    if path_has_symlink(folder):
        raise UserReviewError("User Review history path must not traverse a symbolic link")
    if not folder.exists():
        return None
    if not folder.is_dir():
        raise UserReviewError("User Review history path is not a directory")
    snapshots: list[FeedbackSnapshot] = []
    for path in folder.iterdir():
        if path.name == "session.json":
            continue
        if re.fullmatch(r"[0-9a-f]{64}-[0-9a-f]{64}\.result\.json", path.name):
            continue
        match = re.fullmatch(r"([0-9a-f]{64})\.json", path.name)
        if match is None:
            raise UserReviewError(f"unexpected file in User Review history: {path.name}")
        item = read_feedback_snapshot(path)
        if item.sha256 != match.group(1):
            raise UserReviewError("User Review snapshot filename does not match its content digest")
        if item.subject == subject:
            snapshots.append(item)
    return max(snapshots, key=lambda item: item.observed_at) if snapshots else None


def _review_record_path(root: Path, issue_number: int, subject: UserReviewSubject,
                        result: UserReviewResult, snapshot_sha256: str) -> Path:
    return (Path(root).absolute() / ".p_ases" / "user-review" / str(issue_number)
            / subject.sha256 / f"{result.sha256}-{snapshot_sha256}.result.json")


def _read_review_record(path: Path) -> tuple[UserReviewSubject, UserReviewResult, str]:
    try:
        return _checked_review_record(path)
    except UserReviewError:
        raise
    except (AttributeError, KeyError, RecursionError, TypeError, ValueError) as exc:
        raise UserReviewError(f"User Review result record is damaged: {exc}") from exc


def _checked_review_record(path: Path) -> tuple[UserReviewSubject, UserReviewResult, str]:
    value = _read_json(path, "User Review result")
    expected = {"result", "result_sha256", "schema", "snapshot_sha256", "subject"}
    if (not isinstance(value, dict) or set(value) != expected
            or value.get("schema") not in {"PASES_USER_REVIEW_RESULT_V1", "PASES_USER_REVIEW_RESULT_V2"}):
        raise UserReviewError("User Review result record has unknown or missing fields")
    result = UserReviewResult.from_dict(value["result"])
    if ((value["schema"] == "PASES_USER_REVIEW_RESULT_V2") !=
            (result.selected_approval_evidence is not None
             or result.selected_change_request_evidence is not None)):
        raise UserReviewError("dedicated carrier requires V2 User Review result schema")
    if value["subject"] != result.subject.as_dict() or value["result_sha256"] != result.sha256:
        raise UserReviewError("User Review result record subject/digest does not match")
    if not isinstance(value["snapshot_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", value["snapshot_sha256"]):
        raise UserReviewError("User Review snapshot digest is invalid")
    return result.subject, result, value["snapshot_sha256"]


def _ruleset_operation_plan(
        github: GitHub, plan_path: Path, owner_decision_comment_id: int | None = None,
        approval_comment_id: int | None = None) -> tuple[dict[str, Any], int | None]:
    """Bind Ruleset apply to its exact plan, V3 owner decision, and two-line approval.

    Both comments must be on the Activation Issue of the plan. The order of the
    checks decides whether the result is a pending approval or a blocked one.
    """
    plan = read_ruleset_plan(plan_path)
    metadata = github.repository_metadata()
    owner = metadata.get("owner") if isinstance(metadata, dict) else None
    if (plan["repository"].casefold() != github.repo.casefold()
            or not isinstance(metadata, dict)
            or not isinstance(metadata.get("full_name"), str)
            or metadata["full_name"].casefold() != github.repo.casefold()
            or metadata.get("id") != plan["repository_id"]
            or not isinstance(owner, dict) or owner.get("type") != "User"
            or owner.get("id") != plan["owner_id"]):
        raise CLIError("Ruleset plan repository and owner differ from the live GitHub identity")
    if plan["diff"]["operation"] == "noop":
        return plan, None
    if any(type(value) is not int or value < 1 for value in (owner_decision_comment_id, approval_comment_id)):
        raise OwnerDecisionError(
            "missing exact owner operation/subject comment IDs: --owner-decision-comment-id and --approval-comment-id")
    issue_number = plan["activation_issue_number"]
    try:
        carrier = github.issue_comment(issue_number, owner_decision_comment_id)
        url = carrier.get("issue_url") if isinstance(carrier, dict) else None
        expected = f"https://api.github.com/repos/{github.repo}/issues/{issue_number}"
        if not isinstance(url, str) or url.casefold() != expected.casefold():
            raise OwnerDecisionError("Ruleset owner decision is not on the Activation Issue of the plan")
        verified = read_verified_owner_decision(
            github, issue_number=issue_number, owner_id=plan["owner_id"],
            operation="RULESET_PLAN_APPLY", subject_sha256=plan["plan_sha256"],
            repository_id=plan["repository_id"],
        )
        if verified.comment_id != owner_decision_comment_id:
            raise OwnerDecisionError("Ruleset owner decision differs from the given decision comment ID")
        if verified.decision.schema != "PASES_OWNER_DECISION_V3":
            raise OwnerDecisionError("a Ruleset write requires a V3 owner decision")
        if verified.decision.operation_plan_sha256 != plan["plan_sha256"]:
            raise OwnerDecisionError("RULESET_PLAN_APPLY decision is bound to another plan")
        verify_exact_approval(github, plan, approval_comment_id)
    except GitHubError as exc:
        raise OwnerDecisionError(f"Ruleset approval readback failed: {exc}") from exc
    return plan, verified.comment_id


def _verify_adc_control_comment_readback(
    github: ReadOnlyGitHub, issue_number: int, comment_id: int, expected_body: str,
) -> None:
    """Require stable exact carrier identity across direct/list/direct reads."""
    first = github.issue_comment(issue_number, comment_id)
    listed = [row for row in github.issue_comments(issue_number)
              if isinstance(row, dict) and row.get("id") == comment_id]
    after = github.issue_comment(issue_number, comment_id)
    if len(listed) != 1:
        raise OwnerAuthorizationError("ADC control carrier failed direct/list/direct readback")
    try:
        fingerprints = tuple(_comment_fingerprint(row, github.repo, issue_number)
                             for row in (first, listed[0], after))
    except OwnerDecisionError as exc:
        raise OwnerAuthorizationError("ADC control carrier failed direct/list/direct readback") from exc
    if (fingerprints[0] != fingerprints[1] or fingerprints[1] != fingerprints[2]
            or fingerprints[0][1] != expected_body):
        raise OwnerAuthorizationError("ADC control carrier failed direct/list/direct readback")


def _verified_rework_adc_control_ids(
    github: ReadOnlyGitHub, *, issue_number: int, prior_comment_id: int,
    prior_sha256: str, current_pointer: ADCPointer,
) -> set[int]:
    """Identify only fully verified ADC control comments added after the old session."""
    if type(github) is not ReadOnlyGitHub:
        raise OwnerAuthorizationError("ADC control reconciliation requires the dedicated read-only GitHub client")
    github = shared_read_client(github)
    issue = github.issue(issue_number)
    comments = github.issue_comments(issue_number)
    latest, _operation_id, _record_id = _latest_pointer_record(
        github, issue_number, issue_body=issue.get("body") or "", comments=comments,
    )
    if latest != current_pointer:
        raise OwnerAuthorizationError("ADC pointer changed while verifying bootstrap feedback controls")
    try:
        generations = verify_adc_forward_generations(
            github, issue_number, prior_comment_id=prior_comment_id, prior_sha256=prior_sha256,
            current_comment_id=current_pointer.comment_id, current_sha256=current_pointer.sha256,
            allow_historical_target=True,
        )
    except ADCError as exc:
        raise OwnerAuthorizationError("old-session ADC is not in the current approved pointer chain") from exc
    if not generations or generations[0].pointer.comment_id != prior_comment_id:
        raise OwnerAuthorizationError("old-session ADC generation is missing from the current pointer chain")
    if len(generations) == 1:
        return set()

    controlled: set[int] = set()
    prior_pointer = generations[0].pointer
    generation_by_key: dict[tuple[int, str], Any] = {}
    for generation in generations[1:]:
        generation_by_key[(generation.pointer.comment_id, generation.pointer.sha256)] = generation
        controlled.add(generation.pointer.comment_id)
        expected_operation = _publication_operation_id(
            github.repo, issue_number, str(prior_pointer.comment_id), generation.contract.sha256,
            generation.contract.byte_length, generation.pointer.state,
        )
        pointer_matches: list[tuple[int, str]] = []
        publication_matches: list[tuple[int, str]] = []
        for row in comments:
            body = row.get("body") if isinstance(row, dict) else None
            comment_id = row.get("id") if isinstance(row, dict) else None
            if type(comment_id) is not int or not isinstance(body, str):
                continue
            if body.startswith(POINTER_RECORD_SENTINEL):
                match = _parse_pointer_record_body(body, github.repo, issue_number)
                if match is None:
                    raise OwnerAuthorizationError("ADC pointer journal contains a malformed control record")
                operation_id, predecessor_id, adc_comment_text, digest, byte_length_text, state = match.groups()
                if ((int(adc_comment_text), digest) == (generation.pointer.comment_id, generation.pointer.sha256)
                        and operation_id == expected_operation
                        and predecessor_id == str(prior_pointer.comment_id)
                        and int(byte_length_text) == generation.pointer.byte_length
                        and state == generation.pointer.state):
                    pointer_matches.append((comment_id, body))
            elif body.startswith(PUBLISH_TXN_SENTINEL):
                match = PUBLISH_TXN_FIELDS.fullmatch(body)
                if match is None:
                    raise OwnerAuthorizationError("ADC publication history contains a malformed control record")
                op_id, predecessor_id, digest, byte_length_text, state = match.groups()
                if (op_id == expected_operation and predecessor_id == str(prior_pointer.comment_id)
                        and digest == generation.pointer.sha256
                        and int(byte_length_text) == generation.pointer.byte_length
                        and state == generation.pointer.state):
                    publication_matches.append((comment_id, body))
        if len(pointer_matches) != 1 or len(publication_matches) != 1:
            raise OwnerAuthorizationError("ADC publication lacks one exact pointer and transaction record")
        for comment_id, body in (*pointer_matches, *publication_matches):
            _verify_adc_control_comment_readback(github, issue_number, comment_id, body)
            controlled.add(comment_id)
        prior_pointer = generation.pointer

    owner_history = _verified_owner_history(github, issue_number, reject_foreign_markers=True)
    for generation in generations[1:]:
        matching = [(comment_id, decision) for comment_id, decision in owner_history
                    if decision.operation == "ADC_SUPERSEDE"
                    and decision.subject_sha256 == generation.contract.sha256
                    and decision.schema == "PASES_OWNER_DECISION_V4"
                    and decision.evidence_channel == "operator_reported_cli_v1"]
        if len(matching) != 1:
            raise OwnerAuthorizationError("ADC successor lacks one verified standard-host owner decision")
        controlled.add(matching[0][0])
    return controlled


def _user_review_rework_targets(
    snapshot: FeedbackSnapshot, *, owner_id: int, session_started_at: str,
    control_comment_ids: set[int], approved_snapshot: FeedbackSnapshot | None = None,
) -> tuple[str, ...]:
    try:
        session_start = datetime.fromisoformat(session_started_at.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise OwnerAuthorizationError("USER_REVIEW_REWORK session start time is invalid") from exc
    approved_keys = (None if approved_snapshot is None else
                     {(event.channel, event.event_id) for event in approved_snapshot.events})
    targets = tuple(sorted({f"{event.channel}:{event.event_id}" for event in snapshot.events
                            if event.actor_id == owner_id and event.actor_type == "User"
                            and event.kind in {"questions", "changes_requested", "blocked"}
                            and not event.deleted
                            and not (event.channel == "issue-comment"
                                     and event.event_id.isdigit()
                                     and int(event.event_id) in control_comment_ids)
                            and ((event.channel, event.event_id) not in approved_keys
                                 if approved_keys is not None else
                                 datetime.fromisoformat(event.updated_at.replace("Z", "+00:00"))
                                 > session_start)}))
    if not targets:
        raise OwnerAuthorizationError(
            "USER_REVIEW_REWORK requires owner feedback created or updated after the exact User Review session began"
        )
    return targets


def _verified_rework_feedback_scope(
    snapshot: FeedbackSnapshot, current: FeedbackSnapshot, *, control_comment_ids: set[int],
    bootstrap: bool, owner_id: int, pr_head_sha40: str,
    remediation_targets: tuple[str, ...] = (),
    additional_events: tuple[Any, ...] = (),
) -> tuple[tuple[Any, ...], str]:
    """Keep historical feedback immutable and separately digest approved rework targets."""
    if current.unresolved_thread_ids != snapshot.unresolved_thread_ids:
        raise OwnerAuthorizationError("complete pre-decision feedback changed or contains unapproved new comments")
    control_ids = {str(comment_id) for comment_id in control_comment_ids}
    snapshot_by_key = {(event.channel, event.event_id): event for event in snapshot.events}
    current_feedback = tuple(event for event in current.events
                             if not (event.channel == "issue-comment" and event.event_id in control_ids
                                     and (bootstrap or (event.channel, event.event_id) not in snapshot_by_key)))
    current_by_key = {(event.channel, event.event_id): event for event in current_feedback}
    if any(current_by_key.get(key) != event for key, event in snapshot_by_key.items()):
        raise OwnerAuthorizationError("historical pre-decision feedback differs from the immutable snapshot")
    remediation_events = tuple(event for key, event in current_by_key.items() if key not in snapshot_by_key)
    remediation_keys = {(event.channel, event.event_id) for event in remediation_events}
    if bootstrap:
        expected_target_keys = {tuple(target.split(":", 2)[:2]) for target in remediation_targets}
        additional_keys = {(event.channel, event.event_id) for event in additional_events}
        if (not expected_target_keys
                or len(additional_keys) != len(additional_events)
                or any(event.channel != "pr-comment" for event in additional_events)
                or remediation_keys != expected_target_keys | additional_keys
                or len(remediation_events) != len(expected_target_keys | additional_keys)):
            raise OwnerAuthorizationError("bootstrap feedback differs from its exact prior snapshot and remediation targets")
        target_events = tuple(current_by_key[key] for key in sorted(expected_target_keys)
                              if key in current_by_key)
        if (len(target_events) != len(expected_target_keys)
                or any(event.actor_id != owner_id or event.actor_type != "User"
                       or event.channel != "pr-review" or event.kind != "questions"
                       or event.deleted or event.edited or event.updated_at != event.created_at
                       or event.head_sha40 != pr_head_sha40
                       for event in target_events)
                or any(current_by_key.get(key) != event for key, event in
                       (((item.channel, item.event_id), item) for item in additional_events))):
            raise OwnerAuthorizationError("bootstrap feedback differs from its exact prior snapshot and remediation targets")
    elif remediation_events:
        raise OwnerAuthorizationError("complete pre-decision feedback changed or contains unapproved new comments")
    baseline_events = tuple(event for event in current_feedback
                            if (event.channel, event.event_id) in snapshot_by_key)
    if baseline_events != snapshot.events:
        raise OwnerAuthorizationError("historical pre-decision feedback differs from the immutable snapshot")
    if bootstrap:
        target_keys = {tuple(target.split(":", 2)[:2]) for target in remediation_targets}
        digest_events = tuple(current_by_key[key] for key in sorted(target_keys))
    else:
        digest_events = remediation_events
    return baseline_events, feedback_digest(digest_events)


def _verified_bootstrap_additional_post_v5_feedback_event(
    github: ReadOnlyGitHub, current: FeedbackSnapshot,
    original_v5: UserReviewRelayChangeRequest,
) -> Any:
    """Require the one ADC-bound post-V5 PR conversation comment by direct/list/direct reads."""
    if type(github) is not ReadOnlyGitHub:
        raise OwnerAuthorizationError("post-V5 bootstrap feedback requires the dedicated read-only GitHub client")
    github = shared_read_client(github)
    descriptor = BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK
    comment_id = int(descriptor["event_id"])
    before = github.issue_comment(82, comment_id)
    listed = [row for row in github.pull_conversation_comments(82)
              if isinstance(row, dict) and row.get("id") == comment_id]
    after = github.issue_comment(82, comment_id)
    if len(listed) != 1:
        raise OwnerAuthorizationError("ADC-bound post-V5 PR comment failed direct/list/direct readback")

    def event_from(row: dict[str, Any]) -> Any:
        events = normalize_github_feedback(
            issue_comments=(), pr_comments=(row,), pr_reviews=(), diff_comments=(),
        )
        if len(events) != 1:
            raise OwnerAuthorizationError("ADC-bound post-V5 PR comment is malformed or duplicated")
        return events[0]

    try:
        first_event, listed_event, final_event = (event_from(row) for row in (before, listed[0], after))
    except UserReviewError as exc:
        raise OwnerAuthorizationError("ADC-bound post-V5 PR comment failed direct/list/direct readback") from exc
    expected = descriptor
    observed = {
        "channel": final_event.channel,
        "event_id": final_event.event_id,
        "actor_id": final_event.actor_id,
        "actor_type": final_event.actor_type,
        "created_at": final_event.created_at,
        "updated_at": final_event.updated_at,
        "body_sha256": final_event.body_sha256,
        "source_url": final_event.source_url,
    }
    try:
        is_post_v5 = datetime.fromisoformat(final_event.created_at.replace("Z", "+00:00")) > datetime.fromisoformat(
            original_v5.created_at.replace("Z", "+00:00")
        )
    except (TypeError, ValueError):
        is_post_v5 = False
    if (first_event != listed_event or listed_event != final_event
            or observed != expected or final_event.deleted or final_event.edited
            or final_event.updated_at != final_event.created_at or not is_post_v5):
        raise OwnerAuthorizationError("ADC-bound post-V5 PR comment differs from its exact owner/body/time/URL")
    matches = [event for event in current.events
               if event.channel == expected["channel"] and event.event_id == expected["event_id"]]
    if len(matches) != 1 or matches[0] != final_event:
        raise OwnerAuthorizationError("complete feedback snapshot omits or changes the ADC-bound post-V5 PR comment")
    return final_event


def _verified_rework_decision_event(
    current: FeedbackSnapshot, decision: UserReviewRelayChangeRequest,
) -> Any:
    """Retain the authenticated V5 event for identity checks without digesting it as feedback."""
    if not isinstance(decision, UserReviewRelayChangeRequest):
        raise OwnerAuthorizationError("exact V5 decision is required to retain its feedback event")
    matches = [event for event in current.events
               if event.channel == "issue-comment" and event.event_id == str(decision.comment_id)]
    if (len(matches) != 1 or matches[0].actor_id != decision.owner_id
            or matches[0].actor_type != "User"
            or matches[0].body_sha256 != decision.body_sha256
            or matches[0].created_at != decision.created_at
            or matches[0].updated_at != decision.created_at
            or matches[0].edited or matches[0].deleted):
        raise OwnerAuthorizationError("V5 carrier differs from the complete feedback event")
    return matches[0]


def _verified_rework_feedback_events(
    baseline_events: tuple[Any, ...], current: FeedbackSnapshot,
    decision: UserReviewRelayChangeRequest | None,
) -> tuple[Any, ...]:
    """Combine immutable pre-decision feedback with only the verified V5 control event."""
    if decision is None:
        return baseline_events
    event = _verified_rework_decision_event(current, decision)
    return tuple(sorted((*baseline_events, event), key=lambda row: (row.channel, row.event_id)))


def _verify_rework_prior_approval(
    snapshot: FeedbackSnapshot, approved_snapshot: FeedbackSnapshot, approval: UserReviewRelayApproval,
) -> None:
    """Preserve the previously approved feedback while allowing new rework feedback."""
    if (snapshot.subject != approved_snapshot.subject or not approval.feedback_sha256
            or feedback_digest(approved_snapshot.events) != approval.feedback_sha256):
        raise OwnerAuthorizationError("prior rework approval does not bind the saved feedback")
    current = {(event.channel, event.event_id): event for event in snapshot.events}
    if any(current.get((event.channel, event.event_id)) != event or event.deleted
           for event in approved_snapshot.events):
        raise OwnerAuthorizationError("prior approved feedback was changed or deleted")
    carrier = current.get(("issue-comment", str(approval.comment_id)))
    if (carrier is None or carrier.actor_id != approval.owner_id or carrier.actor_type != "User"
            or carrier.body_sha256 != approval.body_sha256 or carrier.created_at != approval.created_at
            or carrier.updated_at != approval.created_at or carrier.edited or carrier.deleted):
        raise OwnerAuthorizationError("prior rework approval carrier is missing or changed")

def _user_review_rework_context(
    args: argparse.Namespace, repository: str, github: GitHub, root: Path,
    issue_number: int, *, expected_plan: dict[str, Any] | None = None,
    extra_decision: UserReviewRelayChangeRequest | None = None,
    allow_execution_phase: bool = False,
) -> dict[str, Any]:
    """Revalidate a current exact rework subject, including Issue #81 bootstrap exception."""
    reader = _read_only_github(github)
    with get_only_read_pass(reader, check="cli.user_review_rework_context", issue_number=issue_number) as shared:
        return _user_review_rework_facts(
            args, repository, shared, reader, root, issue_number, expected_plan=expected_plan,
            extra_decision=extra_decision, allow_execution_phase=allow_execution_phase,
        )


def _user_review_rework_facts(
    args: argparse.Namespace, repository: str, github: Any, reader: ReadOnlyGitHub, root: Path,
    issue_number: int, *, expected_plan: dict[str, Any] | None,
    extra_decision: UserReviewRelayChangeRequest | None, allow_execution_phase: bool,
) -> dict[str, Any]:
    """Read the rework subject; ``reader`` serves the checks that require the GET-only client."""
    if args.session is None or args.readiness is None or args.feedback_snapshot is None:
        raise OwnerAuthorizationError(
            "USER_REVIEW_REWORK requires --session, --readiness, and --feedback-snapshot"
        )
    session = read_review_session(args.session)
    readiness = read_readiness(args.readiness)
    snapshot = read_feedback_snapshot(args.feedback_snapshot)
    subject = session.subject
    verification_subject = subject.verification_subject
    if (verification_subject.repository != repository or verification_subject.issue_number != issue_number
            or verification_subject.pr_number != (expected_plan["pr_number"] if expected_plan else verification_subject.pr_number)
            or snapshot.subject != subject or readiness.status != "PASS"
            or readiness.subject != verification_subject or readiness.sha256 != subject.readiness_sha256
            or snapshot.unresolved_thread_ids):
        raise OwnerAuthorizationError("rework session, Readiness, feedback snapshot or Issue identity is stale")
    issue = github.issue(issue_number)
    kind, phase, attention = _issue_kind_phase(issue, issue_number)
    allowed_phases = {Phase.USER_REVIEW}
    if allow_execution_phase:
        allowed_phases.add(Phase.EXECUTION)
    if (issue.get("state") != "open" or kind not in {IssueKind.SINGLE, IssueKind.CHILD}
            or phase not in allowed_phases or attention):
        raise OwnerAuthorizationError("USER_REVIEW_REWORK requires an open ordinary Issue without attention")
    try:
        current_adc = verify_adc(github, issue_number).pointer
    except (ADCError, GitHubError) as exc:
        raise OwnerAuthorizationError("current approved ADC pointer is unavailable") from exc
    if current_adc.state != "approved":
        raise OwnerAuthorizationError("USER_REVIEW_REWORK requires the current approved ADC pointer")
    pr = github.pull_request(verification_subject.pr_number)
    head = pr.get("head") if isinstance(pr, dict) else None
    remote_head = head.get("sha") if isinstance(head, dict) else None
    source_head = head_sha40(root)
    ordinary_subject = (
        current_adc.comment_id == verification_subject.adc_comment_id
        and current_adc.sha256 == verification_subject.adc_sha256
        and remote_head == verification_subject.pr_head_sha40
        and source_head == remote_head
    )
    bootstrap = (
        issue_number == 81 and verification_subject.pr_number == 82
        and session.sha256 == BOOTSTRAP_REWORK["review_session_sha256"]
        and subject.readiness_sha256 == BOOTSTRAP_REWORK["readiness_sha256"]
        and verification_subject.adc_comment_id == 7249507024
        and verification_subject.adc_sha256 == BOOTSTRAP_REWORK["session_adc_sha256"]
        and verification_subject.pr_head_sha40 == BOOTSTRAP_REWORK["session_pr_head_sha40"]
        and feedback_digest(snapshot.events) == BOOTSTRAP_REWORK["feedback_sha256"]
        and current_adc.comment_id == BOOTSTRAP_REWORK["current_adc_comment_id"]
        and current_adc.sha256 == BOOTSTRAP_REWORK["current_adc_sha256"]
        and remote_head == BOOTSTRAP_REWORK["session_pr_head_sha40"]
        and current_branch(root) == "pases/issue-81-owner-authorization-cli"
    )
    if not ordinary_subject and not bootstrap:
        raise OwnerAuthorizationError("session, current ADC, remote PR HEAD and source HEAD do not form an allowed exact subject")
    if bootstrap:
        try:
            validate_bootstrap_rework_source(
                root, source_head_sha40=source_head, pr_head_sha40=remote_head,
            )
        except OwnerAuthorizationError:
            raise
    owner_id, pr_author_id, verifier_id = _solo_owner_identity(
        reader, repository, issue_number, verification_subject.pr_number,
        verification_subject.pr_head_sha40,
    )
    expected_prior_review_id = (expected_plan.get("details", {}).get("prior_review_decision_comment_id")
                                if expected_plan is not None else None)
    prior_review_approval: UserReviewRelayApproval | None = None
    if expected_plan is None or expected_prior_review_id is not None or extra_decision is None:
        prior_review_approval = _read_user_review_relay_approval(
            reader, session=session, readiness=readiness, owner_id=owner_id,
            verifier_id=verifier_id, through_comment_id=expected_prior_review_id,
        )
    if expected_plan is None:
        prior_review_id = None if prior_review_approval is None else prior_review_approval.comment_id
    else:
        prior_review_id = expected_prior_review_id
        if ((prior_review_approval is None) != (prior_review_id is None)
                or (prior_review_approval is not None
                    and prior_review_approval.comment_id != prior_review_id)):
            raise OwnerAuthorizationError("historical User Review carrier differs from the exact rework plan")
    approved_snapshot: FeedbackSnapshot | None = None
    if not bootstrap and prior_review_approval is not None:
        approved_snapshot = _approved_review_snapshot(root, session, prior_review_approval.feedback_sha256)
        _verify_rework_prior_approval(snapshot, approved_snapshot, prior_review_approval)
    if bootstrap and prior_review_id is None:
        raise OwnerAuthorizationError("Issue #81 bootstrap requires its exact prior User Review decision carrier")
    observed_at = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    current = _review_payload_from_github(github, subject, observed_at=observed_at,
                                          verify_participants=True, historical=snapshot)
    control_ids: set[int] = set()
    if bootstrap:
        control_ids = _verified_rework_adc_control_ids(
            reader, issue_number=issue_number, prior_comment_id=verification_subject.adc_comment_id,
            prior_sha256=verification_subject.adc_sha256, current_pointer=current_adc,
        )
    if prior_review_id is not None:
        control_ids.add(prior_review_id)
    if extra_decision is not None:
        if (not isinstance(extra_decision, UserReviewRelayChangeRequest)
                or type(extra_decision.comment_id) is not int or extra_decision.comment_id < 1):
            raise OwnerAuthorizationError("rework decision comment ID is invalid")
        control_ids.add(extra_decision.comment_id)
    baseline_events, remediation_feedback_sha256 = _verified_rework_feedback_scope(
        snapshot, current, control_comment_ids=control_ids, bootstrap=bootstrap,
        owner_id=owner_id, pr_head_sha40=verification_subject.pr_head_sha40,
        remediation_targets=BOOTSTRAP_REWORK_TARGETS if bootstrap else (),
    )
    rework_events = _verified_rework_feedback_events(baseline_events, current, extra_decision)
    rework_snapshot = FeedbackSnapshot(subject, rework_events,
                                       current.unresolved_thread_ids, current.observed_at).validate()
    targets = (list(BOOTSTRAP_REWORK_TARGETS) if bootstrap
               else list(_user_review_rework_targets(
                   snapshot, owner_id=owner_id,
                   session_started_at=(prior_review_approval.created_at
                                       if prior_review_approval is not None else session.started_at),
                   control_comment_ids=control_ids, approved_snapshot=approved_snapshot,
               )))
    details = {
        "review_session_sha256": session.sha256,
        "readiness_sha256": readiness.sha256,
        "adc_sha256": verification_subject.adc_sha256,
        "pr_head_sha40": verification_subject.pr_head_sha40,
        "session_adc_comment_id": verification_subject.adc_comment_id,
        "session_adc_sha256": verification_subject.adc_sha256,
        "session_pr_head_sha40": verification_subject.pr_head_sha40,
        "feedback_sha256": feedback_digest(snapshot.events),
        "current_adc_comment_id": current_adc.comment_id,
        "current_adc_sha256": current_adc.sha256,
        "source_head_sha40": source_head,
        "prior_review_decision_comment_id": prior_review_id,
        "remediation_targets": targets,
        "remediation_feedback_sha256": remediation_feedback_sha256,
        "remediation_scope_sha256": "",
        "bootstrap": bootstrap,
    }
    details["remediation_scope_sha256"] = rework_scope_sha256(
        issue_number, verification_subject.pr_number, details,
    )
    subject_sha256 = hashlib.sha256(_canonical({
        "repository": repository, "issue_number": issue_number,
        "pr_number": verification_subject.pr_number,
        "current_adc_comment_id": current_adc.comment_id,
        "current_adc_sha256": current_adc.sha256,
        "remote_pr_head_sha40": remote_head, "source_head_sha40": source_head,
        "details": details,
    })).hexdigest()
    context = {
        "session": session, "readiness": readiness, "snapshot": rework_snapshot,
        "predecision_snapshot": snapshot, "details": details,
        "subject_sha256": subject_sha256, "pr_number": verification_subject.pr_number,
        "pr_head_sha40": remote_head, "source_head_sha40": source_head,
        "pr_author_user_id": pr_author_id, "owner_id": owner_id, "verifier_id": verifier_id,
        "bootstrap": bootstrap,
    }
    if expected_plan is not None and (
            expected_plan.get("details") != details
            or expected_plan.get("subject_sha256") != subject_sha256
            or expected_plan.get("source_head_sha40") != source_head
            or expected_plan.get("pr_head_sha40") != remote_head):
        raise OwnerAuthorizationError("live rework session, ADC, feedback, PR or source differs from the exact plan")
    return context


def _user_review_rework_recovery_context(
    args: argparse.Namespace, repository: str, github: GitHub, root: Path,
    *, expected_plan: dict[str, Any] | None = None,
    allow_execution_phase: bool = False,
    recovery_comment_id: int | None = None,
) -> dict[str, Any]:
    """Revalidate the one fixed Issue #81 recovery subject without changing old evidence."""
    if repository.casefold() != "puchinya/ai-agent-workflow":
        raise OwnerAuthorizationError("USER_REVIEW_REWORK_RECOVERY is restricted to puchinya/ai-agent-workflow")
    if (args.session is None or args.readiness is None or args.feedback_snapshot is None
            or getattr(args, "original_rework_plan", None) is None):
        raise OwnerAuthorizationError(
            "recovery requires the original rework plan, exact session, Readiness, and feedback snapshot"
        )
    original_path = args.original_rework_plan
    if original_path.is_symlink() or not original_path.is_file():
        raise OwnerAuthorizationError("original USER_REVIEW_REWORK plan must be a regular file")
    original_plan = read_authorization_plan(original_path)
    if (original_plan["operation"] != "USER_REVIEW_REWORK"
            or original_plan["plan_sha256"] != BOOTSTRAP_REWORK_RECOVERY["original_plan_sha256"]
            or original_plan["approval_scope_sha256"] != BOOTSTRAP_REWORK_RECOVERY["original_approval_scope_sha256"]
            or original_plan["issue_number"] != 81 or original_plan["target_issue_number"] != 81
            or original_plan["pr_number"] != 82
            or original_plan["source_head_sha40"] != BOOTSTRAP_REWORK_RECOVERY["original_source_head_sha40"]
            or original_plan["details"].get("bootstrap") is not True):
        raise OwnerAuthorizationError("original plan differs from the fixed Issue #81 V5 recovery subject")

    reader = _read_only_github(github)
    with get_only_read_pass(reader, check="cli.user_review_rework_recovery_context",
                            issue_number=original_plan["issue_number"]) as shared:
        return _user_review_rework_recovery_facts(
            args, repository, shared, reader, root, original_plan=original_plan,
            expected_plan=expected_plan, allow_execution_phase=allow_execution_phase,
            recovery_comment_id=recovery_comment_id,
        )


def _user_review_rework_recovery_facts(
    args: argparse.Namespace, repository: str, github: Any, reader: ReadOnlyGitHub, root: Path,
    *, original_plan: dict[str, Any], expected_plan: dict[str, Any] | None,
    allow_execution_phase: bool, recovery_comment_id: int | None,
) -> dict[str, Any]:
    """Read the recovery subject; ``reader`` serves the checks that require the GET-only client."""
    session = read_review_session(args.session)
    readiness = read_readiness(args.readiness)
    predecision = read_feedback_snapshot(args.feedback_snapshot)
    subject = session.subject
    verification_subject = subject.verification_subject
    fixed = BOOTSTRAP_REWORK_RECOVERY
    if (verification_subject.repository != repository
            or verification_subject.issue_number != 81 or verification_subject.pr_number != 82
            or subject.readiness_sha256 != fixed["readiness_sha256"]
            or session.sha256 != fixed["review_session_sha256"]
            or verification_subject.adc_comment_id != fixed["session_adc_comment_id"]
            or verification_subject.adc_sha256 != fixed["session_adc_sha256"]
            or verification_subject.pr_head_sha40 != fixed["session_pr_head_sha40"]
            or readiness.status != "PASS" or readiness.sha256 != fixed["readiness_sha256"]
            or readiness.subject != verification_subject or predecision.subject != subject
            or predecision.unresolved_thread_ids):
        raise OwnerAuthorizationError("recovery session, Readiness, or pre-decision feedback differs from the fixed subject")

    issue = github.issue(81)
    kind, phase, attention = _issue_kind_phase(issue, 81)
    allowed_phases = {Phase.USER_REVIEW}
    if allow_execution_phase:
        allowed_phases.add(Phase.EXECUTION)
    if (issue.get("state") != "open" or kind is not IssueKind.SINGLE
            or phase not in allowed_phases or attention):
        raise OwnerAuthorizationError("recovery requires the open Issue #81 in its exact user-review/execution phase")
    try:
        current_adc = verify_adc(github, 81).pointer
    except (ADCError, GitHubError) as exc:
        raise OwnerAuthorizationError("current approved ADC pointer is unavailable") from exc
    if (current_adc.state != "approved"
            or current_adc.comment_id != fixed["current_adc_comment_id"]
            or current_adc.sha256 != fixed["current_adc_sha256"]):
        raise OwnerAuthorizationError("current approved ADC differs from the fixed recovery subject")
    pr = github.pull_request(82)
    head = pr.get("head") if isinstance(pr, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    remote_head = head.get("sha") if isinstance(head, dict) else None
    if (pr.get("number") != 82 or pr.get("state") != "open" or pr.get("merged") is True
            or remote_head != fixed["remote_pr_head_sha40"]
            or not isinstance(head_repo, dict) or head_repo.get("full_name") != repository):
        raise OwnerAuthorizationError("PR #82 no longer has the fixed unmerged recovery HEAD")
    source_head = head_sha40(root)
    if (current_branch(root) != "pases/issue-81-owner-authorization-cli"
            or (expected_plan is not None and source_head != expected_plan["source_head_sha40"])):
        raise OwnerAuthorizationError("recovery source is not the exact planned bootstrap branch and commit")
    paths = validate_bootstrap_rework_source(
        root, source_head_sha40=source_head, pr_head_sha40=fixed["remote_pr_head_sha40"],
    )
    if not worktree_clean(root):
        raise OwnerAuthorizationError("recovery requires the exact clean direct-child source commit")

    owner_id, pr_author_id, verifier_id = _solo_owner_identity(
        reader, repository, 81, 82, fixed["remote_pr_head_sha40"],
    )
    if owner_id != _ISSUE63_OWNER_ID or pr_author_id != owner_id:
        raise OwnerAuthorizationError("recovery requires the configured owner-authored PR")
    v5_context = {"session": session, "readiness": readiness, "verifier_id": verifier_id}
    original_v5 = _read_user_review_rework_decision(
        reader, context=v5_context, plan=original_plan,
    )
    if original_v5.comment_id != fixed["original_v5_comment_id"]:
        raise OwnerAuthorizationError("the exact original V5 comment is missing or has been replaced")

    observed_at = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    current = _review_payload_from_github(github, subject, observed_at=observed_at,
                                          verify_participants=True, historical=predecision)
    post_v5_feedback_event = _verified_bootstrap_additional_post_v5_feedback_event(
        reader, current, original_v5,
    )
    adc_control_ids = _verified_rework_adc_control_ids(
        reader, issue_number=81, prior_comment_id=fixed["session_adc_comment_id"],
        prior_sha256=fixed["session_adc_sha256"], current_pointer=current_adc,
    )
    control_ids = set(adc_control_ids)
    prior_review_id = original_plan["details"].get("prior_review_decision_comment_id")
    if not isinstance(prior_review_id, int) or prior_review_id < 1:
        raise OwnerAuthorizationError("original V5 plan does not bind its historical User Review carrier")
    control_ids.update({prior_review_id, original_v5.comment_id})
    recovery_rows = [row for row in github.issue_comments(81)
                     if isinstance(row, dict)
                     and has_user_review_rework_recovery_marker(row.get("body"))]
    if len(recovery_rows) > 1:
        raise OwnerAuthorizationError("Issue #81 has duplicate or malformed recovery carriers")
    if expected_plan is None and recovery_rows:
        raise OwnerAuthorizationError("a recovery carrier already exists; no second recovery plan is permitted")
    if recovery_comment_id is None and recovery_rows:
        recovery_comment_id = recovery_rows[0].get("id")
    if recovery_comment_id is not None:
        if type(recovery_comment_id) is not int or recovery_comment_id < 1:
            raise OwnerAuthorizationError("recovery carrier control ID is invalid")
        control_ids.add(recovery_comment_id)
    baseline_events, remediation_feedback_sha256 = _verified_rework_feedback_scope(
        predecision, current, control_comment_ids=control_ids, bootstrap=True,
        owner_id=owner_id, pr_head_sha40=fixed["session_pr_head_sha40"],
        remediation_targets=BOOTSTRAP_REWORK_TARGETS,
        additional_events=(post_v5_feedback_event,),
    )
    old_details = original_plan["details"]
    if (feedback_digest(predecision.events) != fixed["feedback_sha256"]
            or remediation_feedback_sha256 != old_details.get("remediation_feedback_sha256")):
        raise OwnerAuthorizationError("complete old feedback or its exact remediation event has changed")
    baseline_keys = {(event.channel, event.event_id) for event in baseline_events}
    control_keys = {("issue-comment", str(comment_id)) for comment_id in control_ids}
    separately_bound_feedback_events = tuple(
        event for event in current.events
        if (event.channel, event.event_id) not in baseline_keys
        and (event.channel, event.event_id) not in control_keys
    )
    v5_event = _verified_rework_decision_event(current, original_v5)
    recovery_snapshot = FeedbackSnapshot(
        subject, tuple(sorted((*baseline_events, *separately_bound_feedback_events, v5_event),
                              key=lambda row: (row.channel, row.event_id))),
        current.unresolved_thread_ids, current.observed_at,
    ).validate()
    source_paths = list(paths)
    source_paths_sha256 = hashlib.sha256(_canonical(source_paths)).hexdigest()
    details = {
        "original_plan_sha256": original_plan["plan_sha256"],
        "original_approval_scope_sha256": original_plan["approval_scope_sha256"],
        "original_source_head_sha40": original_plan["source_head_sha40"],
        "original_v5_comment_id": original_v5.comment_id,
        "original_v5_body_sha256": original_v5.body_sha256,
        "original_v5_owner_id": original_v5.owner_id,
        "original_v5_created_at": original_v5.created_at,
        "original_v5_updated_at": original_v5.created_at,
        "review_session_sha256": session.sha256,
        "readiness_sha256": readiness.sha256,
        "session_adc_comment_id": verification_subject.adc_comment_id,
        "session_adc_sha256": verification_subject.adc_sha256,
        "session_pr_head_sha40": verification_subject.pr_head_sha40,
        "feedback_sha256": feedback_digest(predecision.events),
        "current_adc_comment_id": current_adc.comment_id,
        "current_adc_sha256": current_adc.sha256,
        "remote_pr_head_sha40": remote_head,
        "source_head_sha40": source_head,
        "source_paths": source_paths,
        "source_paths_sha256": source_paths_sha256,
        "additional_post_v5_feedback_event": dict(BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK),
        "recovery_scope_sha256": "",
    }
    details["recovery_scope_sha256"] = recovery_scope_sha256(81, 82, details)
    subject_sha256 = recovery_subject_sha256(details)
    context = {
        "original_plan": original_plan, "original_v5": original_v5,
        "session": session, "readiness": readiness, "predecision_snapshot": predecision,
        "snapshot": recovery_snapshot, "details": details, "subject_sha256": subject_sha256,
        "separately_bound_feedback_events": separately_bound_feedback_events,
        "pr_number": 82, "pr_head_sha40": remote_head, "source_head_sha40": source_head,
        "owner_id": owner_id, "pr_author_user_id": pr_author_id, "verifier_id": verifier_id,
        "issue_kind": kind, "issue_phase": phase,
    }
    if expected_plan is not None and (
            expected_plan["details"] != details or expected_plan["subject_sha256"] != subject_sha256
            or expected_plan["source_head_sha40"] != source_head
            or expected_plan["pr_head_sha40"] != remote_head):
        raise OwnerAuthorizationError("live recovery source or original evidence differs from the exact approved plan")
    return context


def _user_review_owner_context(args: argparse.Namespace, repository: str,
                               root: Path, github: GitHub, *, issue_number: int = 63
                               ) -> dict[str, Any]:
    reader = _read_only_github(github)
    with get_only_read_pass(reader, check="cli.user_review_owner_context", issue_number=issue_number) as shared:
        return _user_review_owner_facts(args, repository, root, shared, reader, issue_number=issue_number)


def _user_review_owner_facts(args: argparse.Namespace, repository: str, root: Path,
                             github: Any, reader: ReadOnlyGitHub, *, issue_number: int) -> dict[str, Any]:
    if args.session is None or args.readiness is None or args.feedback_snapshot is None:
        raise OwnerAuthorizationError(
            "USER_REVIEW requires --session, --readiness, and --feedback-snapshot"
        )
    session = read_review_session(args.session)
    readiness = read_readiness(args.readiness)
    snapshot = read_feedback_snapshot(args.feedback_snapshot)
    subject = session.subject
    verification_subject = subject.verification_subject
    if (verification_subject.repository != repository
            or verification_subject.issue_number != issue_number or snapshot.subject != subject
            or readiness.status != "PASS" or readiness.subject != verification_subject
            or readiness.sha256 != subject.readiness_sha256
            or snapshot.unresolved_thread_ids):
        raise OwnerAuthorizationError("User Review session, Readiness, feedback snapshot, or Issue identity is stale")
    _require_current_user_review_authority(github, issue_number, verification_subject)
    owner_id, pr_author_id, verifier_id = _solo_owner_identity(
        reader, repository, issue_number, verification_subject.pr_number,
        verification_subject.pr_head_sha40, root=root,
    )
    observed_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    current = _review_payload_from_github(github, subject, observed_at=observed_at,
                                          verify_participants=True, historical=snapshot)
    current = merge_feedback_history(snapshot, current)
    if (current.events != snapshot.events
            or current.unresolved_thread_ids != snapshot.unresolved_thread_ids):
        raise OwnerAuthorizationError("current complete GitHub feedback differs from the User Review snapshot")
    from .user_review import validate_review_approval_feedback
    participants = _review_participant_ids(github, snapshot, owner_id, events=snapshot.events)
    validate_review_approval_feedback(snapshot, participants, session_started_at=session.started_at,
                                      pr_author_user_id=pr_author_id)
    prior = None
    if _production_legacy_target(repository, issue_number) is None:
        prior = _read_user_review_relay_approval(
            reader, session=session, readiness=readiness, owner_id=owner_id, verifier_id=verifier_id,
        )
        if prior is not None:
            from .user_review import validate_review_reconfirmation
            approved_snapshot = _approved_review_snapshot(root, session, prior.feedback_sha256)
            validate_review_reconfirmation(
                snapshot, prior, owner_id, approved_snapshot, participants,
            )
    details = {
        "review_session_sha256": session.sha256,
        "readiness_sha256": readiness.sha256,
        "adc_sha256": verification_subject.adc_sha256,
        "pr_head_sha40": verification_subject.pr_head_sha40,
        "feedback_sha256": feedback_digest(current.events),
    }
    subject_sha256 = hashlib.sha256(_canonical({
        "repository": repository, "issue_number": issue_number,
        "pr_number": verification_subject.pr_number, **details,
    })).hexdigest()
    details = {
        **details,
        "project_profile_sha256": canonical_project_profile_sha256(
            (root / ".agent" / "project.json").read_bytes()
        ),
        "verifier_user_id": verifier_id,
    }
    if (_production_legacy_target(repository, issue_number) is None
            and _names_the_merge(github, verification_subject.pr_number)):
        # The approval of this request also permits this exact merge.
        details["merge_scope_sha256"] = merge_scope_sha256(ordinary_merge_details(
            github, issue_number=issue_number, pr_number=verification_subject.pr_number,
            pr_head_sha40=verification_subject.pr_head_sha40))
    subject_sha256 = hashlib.sha256(_canonical({
        "repository": repository, "issue_number": issue_number,
        "pr_number": verification_subject.pr_number, **details,
    })).hexdigest()
    return {"session": session, "readiness": readiness, "snapshot": snapshot,
            "details": details, "subject_sha256": subject_sha256,
            "pr_number": verification_subject.pr_number,
            "pr_head_sha40": verification_subject.pr_head_sha40,
            "owner_id": owner_id, "pr_author_id": pr_author_id,
            "prior_review_comment_id": prior.comment_id if prior is not None else None,
            "verifier_id": verifier_id, "issue_number": issue_number}


def _require_current_user_review_authority(
    github: ReadOnlyGitHub, issue_number: int, verification_subject: VerificationSubject,
) -> None:
    """Require the live Issue phase and approved ADC pointer to match the review subject."""
    try:
        issue = github.issue(issue_number)
        kind, phase, attention = _issue_kind_phase(issue, issue_number)
    except (CLIError, GitHubError) as exc:
        raise OwnerAuthorizationError("current User Review Issue state is unavailable") from exc
    if kind not in {IssueKind.SINGLE, IssueKind.CHILD}:
        raise OwnerAuthorizationError("User Review requires an ordinary single or child Issue")
    if phase is not Phase.USER_REVIEW:
        raise OwnerAuthorizationError("User Review Issue phase changed after the exact session was created")
    if attention:
        raise OwnerAuthorizationError("User Review Issue has an active attention state")
    try:
        verified_adc = verify_adc(github, issue_number)
    except (ADCError, GitHubError) as exc:
        raise OwnerAuthorizationError("current approved ADC pointer is unavailable") from exc
    pointer = verified_adc.pointer
    if (pointer.state != "approved"
            or pointer.comment_id != verification_subject.adc_comment_id
            or pointer.sha256 != verification_subject.adc_sha256):
        raise OwnerAuthorizationError("current approved ADC pointer differs from the exact User Review session")


def _build_owner_authorization_plan(
    args: argparse.Namespace, repository: str, root: Path, github: GitHub,
) -> tuple[dict[str, Any], dict[str, Any] | None, str, int | None, int | None, str | None]:
    operation = args.operation
    details: dict[str, Any] = {}
    target_issue: int | None = None
    pr_number: int | None = None
    pr_head: str | None = None
    adc_scope_preflight: dict[str, Any] | None = None
    if getattr(args, "solo_owner_setup_review", False) and operation != "PR_MERGE":
        raise OwnerAuthorizationError("solo_owner setup review requires PR_MERGE")
    if operation in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}:
        if args.subject_file is None or args.ruleset_plan is not None:
            raise OwnerAuthorizationError(f"{operation} plan requires --subject-file")
        if args.target_issue == 57:
            raise OwnerAuthorizationError("ADC authorization cannot target the Activation Issue")
        if operation in {"ADC_APPROVE", "ADC_POINTER_REPAIR"} and args.target_issue in {None, 57, 63}:
            raise OwnerAuthorizationError("ADC_APPROVE requires an ordinary --target-issue")
        target_issue = None if args.target_issue in {None, 63} else args.target_issue
        adc_issue = target_issue or 63
        path = args.subject_file
        if path.is_symlink() or not path.is_file():
            raise OwnerAuthorizationError("ADC source must be a regular file")
        raw = path.read_bytes()
        adc = parse_adc(raw, repository, adc_issue)
        subject_sha256 = hashlib.sha256(raw).hexdigest()
        ordinary_target = target_issue not in {None, 57, 63}
        if ordinary_target:
            adc_scope_preflight = candidate_preflight(root, raw, repository, adc_issue)
            if adc_scope_preflight["status"] != "PASS":
                reasons = "; ".join(adc_scope_preflight.get("blockers", ()))
                raise OwnerAuthorizationError(f"ADC candidate scope preflight is blocked: {reasons}")
            for notice in adc_scope_preflight.get("notices", ()):
                print(f"notice: {notice}", file=sys.stderr)
        if operation == "ADC_APPROVE":
            try:
                verify_adc(github, adc_issue)
            except ADCError as exc:
                if str(exc) != "Issue has no Agent Development Contract pointer":
                    raise OwnerAuthorizationError("ADC_APPROVE could not verify an empty current pointer") from exc
            else:
                raise OwnerAuthorizationError("ADC_APPROVE requires that the Issue has no current ADC pointer")
            issue = github.issue(adc_issue)
            if not isinstance(issue, dict) or issue.get("state") != "open":
                raise OwnerAuthorizationError("ADC_APPROVE requires an open target Issue")
            try:
                validate_approval_ready_adc(
                    raw, repository, adc_issue, check_current_pointer=True,
                    require_path_tables=ordinary_target,
                )
            except ADCError as exc:
                raise OwnerAuthorizationError(f"ADC_APPROVE candidate is not approval-ready: {exc}") from exc
            details = {"publish_state": "approved"}
        elif operation == "ADC_SUPERSEDE":
            repair_observation = None
            try:
                predecessor = verify_adc(github, adc_issue).pointer
            except ADCError as exc:
                if target_issue is None:
                    raise OwnerAuthorizationError("ADC_SUPERSEDE requires the current approved predecessor") from exc
                try:
                    predecessor, repair_observation = inspect_adc_supersede_repair(github, adc_issue)
                except ADCError as repair_exc:
                    raise OwnerAuthorizationError(
                        "ADC_SUPERSEDE requires a verified predecessor or exact repairable predecessor observation"
                    ) from repair_exc
            if predecessor.state != "approved":
                raise OwnerAuthorizationError("ADC_SUPERSEDE requires the current approved predecessor")
            try:
                validate_approval_ready_adc(
                    raw, repository, adc_issue, current_pointer=predecessor, check_current_pointer=True,
                    require_path_tables=ordinary_target,
                )
            except ADCError as exc:
                raise OwnerAuthorizationError(f"ADC_SUPERSEDE candidate is not approval-ready: {exc}") from exc
            details = {
                "predecessor_comment_id": predecessor.comment_id,
                "predecessor_sha256": predecessor.sha256,
                "predecessor_byte_length": predecessor.byte_length,
                "predecessor_state": predecessor.state,
            }
            if repair_observation is not None:
                details["predecessor_repair"] = repair_observation
        else:
            if target_issue is None:
                raise OwnerAuthorizationError("ADC_POINTER_REPAIR requires an ordinary --target-issue")
            try:
                predecessor, repair_observation = inspect_adc_pointer_repair(github, adc_issue)
                validate_approval_ready_adc(
                    raw, repository, adc_issue, current_pointer=predecessor, check_current_pointer=True,
                )
            except ADCError as exc:
                raise OwnerAuthorizationError(f"ADC_POINTER_REPAIR candidate or observation is invalid: {exc}") from exc
            details = {
                "predecessor_comment_id": predecessor.comment_id,
                "predecessor_sha256": predecessor.sha256,
                "predecessor_byte_length": predecessor.byte_length,
                "predecessor_state": predecessor.state,
                "pointer_repair": repair_observation,
            }
        if adc_scope_preflight is not None:
            details = bind_adc_candidate_preflight(details, adc_scope_preflight)
        if ordinary_target and operation != "ADC_POINTER_REPAIR":
            read_summary(raw.decode("utf-8"), "the contract")
            proposal = None if getattr(args, "attach_contract", False) else find_proposal(github, adc_issue, raw)
            if proposal is not None:
                details = {**details, "proposal_comment_id": proposal[0]}
            elif not getattr(args, "attach_contract", False):
                raise OwnerAuthorizationError(
                    "the owner has no link to the complete contract; run `python -m p_ases adc propose "
                    f"{adc_issue} {path}` first, or, when it cannot write the comment, add --attach-contract and "
                    "attach the file to the request")
    elif operation == "RULESET_PLAN_APPLY":
        if args.ruleset_plan is None or args.subject_file is not None:
            raise OwnerAuthorizationError("RULESET_PLAN_APPLY plan requires --ruleset-plan")
        ruleset = read_ruleset_plan(args.ruleset_plan)
        if (ruleset.get("blockers") or ruleset.get("diff", {}).get("operation") == "noop"
                or type(ruleset.get("activation_issue_number")) is not int
                or ruleset["activation_issue_number"] < 1):
            raise OwnerAuthorizationError("Ruleset approval requires a blocker-free plan bound to an Activation Issue")
        subject_sha256 = ruleset.get("plan_sha256")
        if not isinstance(subject_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", subject_sha256):
            raise OwnerAuthorizationError("Ruleset plan digest is invalid")
        target_issue = ruleset["activation_issue_number"]
        details = {"activation_issue_number": target_issue}
    elif operation == "USER_REVIEW":
        if args.subject_file is not None or args.ruleset_plan is not None:
            raise OwnerAuthorizationError("USER_REVIEW plan does not accept ADC or Ruleset source files")
        if args.session is None:
            raise OwnerAuthorizationError("USER_REVIEW requires --session")
        subject_issue = read_review_session(args.session).subject.verification_subject.issue_number
        requested_issue = getattr(args, "target_issue", None)
        if requested_issue is not None and requested_issue != subject_issue:
            raise OwnerAuthorizationError("USER_REVIEW target differs from the session Issue")
        plan_issue = subject_issue
        context = _user_review_owner_context(
            args, repository, root, github, issue_number=plan_issue,
        )
        subject_sha256 = context["subject_sha256"]
        pr_number, pr_head = context["pr_number"], context["pr_head_sha40"]
        details = context["details"]
        target_issue = None if subject_issue == 63 else subject_issue
    elif operation == "USER_REVIEW_REWORK":
        if (args.subject_file is not None or args.ruleset_plan is not None
                or args.target_issue is None):
            raise OwnerAuthorizationError("USER_REVIEW_REWORK requires --target-issue and session evidence only")
        target_issue = args.target_issue
        context = _user_review_rework_context(args, repository, github, root, target_issue)
        subject_sha256 = context["subject_sha256"]
        pr_number, pr_head = context["pr_number"], context["pr_head_sha40"]
        details = context["details"]
    elif operation == "USER_REVIEW_REWORK_RECOVERY":
        if (args.subject_file is not None or args.ruleset_plan is not None
                or args.adoption_plan is not None or args.target_issue != 81):
            raise OwnerAuthorizationError("USER_REVIEW_REWORK_RECOVERY accepts only the fixed Issue #81 recovery subject")
        context = _user_review_rework_recovery_context(args, repository, github, root)
        subject_sha256 = context["subject_sha256"]
        target_issue = 81
        pr_number, pr_head = context["pr_number"], context["pr_head_sha40"]
        details = context["details"]
    elif operation == "PR_MERGE":
        if (args.subject_file is not None or args.ruleset_plan is not None
                or args.pr is None or args.head is None or args.target_issue is None):
            raise OwnerAuthorizationError("PR_MERGE plan requires --pr, --head, and --target-issue")
        pr_number, pr_head, target_issue = args.pr, args.head, args.target_issue
        from .consumer_activation import SETUP_MARKER_V3, skipped_setup_merge_details
        pr_body = github.pull_request(pr_number).get("body")
        skipped_setup = isinstance(pr_body, str) and pr_body.startswith(SETUP_MARKER_V3)
        if getattr(args, "exception_completion_id", None) is not None:
            from .owner_recovery import exception_merge_details
            details = exception_merge_details(
                github, issue_number=target_issue, pr_number=pr_number,
                pr_head_sha40=pr_head, completion_comment_id=args.exception_completion_id,
            )
        elif skipped_setup:
            details = skipped_setup_merge_details(
                github, issue_number=target_issue, pr_number=pr_number, pr_head_sha40=pr_head,
                solo_owner_review=getattr(args, "solo_owner_setup_review", False),
            )
            _owner_merge_gate(args, root, github, {"target_issue_number": target_issue,
                              "pr_number": pr_number, "pr_head_sha40": pr_head, "details": details})
        elif _production_legacy_target(repository, target_issue) is None:
            if getattr(args, "solo_owner_setup_review", False):
                raise OwnerAuthorizationError("solo_owner setup review is limited to Ruleset-skip V3 Setup")
            gate = _owner_merge_gate(
                args, root, github,
                {"repository": repository, "target_issue_number": target_issue, "pr_number": pr_number,
                 "pr_head_sha40": pr_head},
            )
            gate_sha = gate["final_delivery_sha256"]
            if not isinstance(gate_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", gate_sha):
                raise OwnerAuthorizationError("ordinary merge plan requires a complete Final Delivery digest")
            details = ordinary_merge_details(
                github, issue_number=target_issue, pr_number=pr_number, pr_head_sha40=pr_head,
                final_delivery_sha256=gate_sha,
                final_delivery_subject_sha256=hashlib.sha256(_canonical(gate["subject"])).hexdigest(),
            )
        else:
            details = (issue63_deferred_merge_details(github, pr_number=pr_number, pr_head_sha40=pr_head)
                       if _production_legacy_target(repository, target_issue) == 63
                       else {"target_issue_number": target_issue})
        subject_value = {"repository": repository, "target_issue_number": target_issue,
                         "pr_number": pr_number, "pr_head_sha40": pr_head}
        if (target_issue != 57 or repository.casefold() != "puchinya/ai-agent-workflow"
                or getattr(args, "exception_completion_id", None) is not None or skipped_setup):
            subject_value["details"] = details
        subject_sha256 = pr_merge_subject_sha256(subject_value)
    elif operation == "ISSUE_CLOSE":
        if (args.subject_file is not None or args.ruleset_plan is not None
                or args.pr is None or args.head is None or args.target_issue is None):
            raise OwnerAuthorizationError("ISSUE_CLOSE plan requires --pr, --head, and --target-issue")
        from .owner_recovery import exception_close_details
        pr_number, pr_head, target_issue = args.pr, args.head, args.target_issue
        details, subject_sha256 = exception_close_details(
            github, issue_number=target_issue, pr_number=pr_number,
            pr_head_sha40=pr_head,
        )
    elif operation == "EXECUTION_ADOPTION":
        if (args.adoption_plan is None or args.subject_file is not None or args.ruleset_plan is not None
                or args.session is not None or args.feedback_snapshot is not None):
            raise OwnerAuthorizationError("EXECUTION_ADOPTION plan requires only --adoption-plan")
        if repository.casefold() != "puchinya/ai-agent-workflow":
            raise OwnerAuthorizationError("EXECUTION_ADOPTION is restricted to puchinya/ai-agent-workflow")
        adoption = read_adoption_plan(args.adoption_plan)
        live = build_adoption_plan(github, root)
        if adoption != live:
            raise OwnerAuthorizationError("adoption plan is stale or differs from current exact-HEAD preflight")
        subject_sha256 = adoption["plan_sha256"]
        target_issue, pr_number, pr_head = 63, 64, adoption["observed_start_head_sha40"]
        details = {"adoption_plan": adoption}
    else:
        raise OwnerAuthorizationError("unsupported owner authorization operation")
    plan = create_authorization_plan(
        github, root, operation=operation, subject_sha256=subject_sha256,
        issue_number=(plan_issue if operation == "USER_REVIEW" else
                      adc_issue if operation in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"} else
                      target_issue if operation in {"RULESET_PLAN_APPLY", "PR_MERGE", "ISSUE_CLOSE",
                                                    "USER_REVIEW_REWORK", "USER_REVIEW_REWORK_RECOVERY"}
                      and target_issue is not None
                      and (repository.casefold() != "puchinya/ai-agent-workflow" or target_issue not in {57, 63})
                      else 63),
        target_issue_number=target_issue,
        pr_number=pr_number, pr_head_sha40=pr_head, details=details,
    )
    if (adc_scope_preflight is not None
            and plan["source_head_sha40"] != adc_scope_preflight["source_head_sha40"]):
        raise OwnerAuthorizationError("source HEAD changed while creating the exact ADC preflight plan")
    return plan, adc_scope_preflight, subject_sha256, target_issue, pr_number, pr_head


def _request_text(args: argparse.Namespace, repository: str, root: Path, github: Any,
                  plan: dict[str, Any]) -> tuple[str, tuple[str, bytes] | None, list[dict[str, str]]]:
    """Write the request for the owner from the subject and the records.

    Return it with a file to attach and with the open findings whose descriptions did not fit into the text.
    """
    operation, issue = plan["operation"], plan["target_issue_number"] or plan["issue_number"]
    details = plan["details"]
    title, number, pr = github.issue(issue).get("title"), request_number(root, plan), plan["pr_number"]
    ordinary = _production_legacy_target(repository, issue) is None
    if ordinary and operation in {"ADC_APPROVE", "ADC_SUPERSEDE"}:
        raw, comment = args.subject_file.read_bytes(), details.get("proposal_comment_id")
        name = contract_file(issue, number)
        link = None if comment is None else contract_link(repository, issue, comment)
        text = contract_request(operation, issue=issue, title=title, link=link, file_name=name, number=number,
                                summary=read_summary(raw.decode("utf-8"), "the contract"))
        return check_length(text, "the contract"), None if link is not None else (name, raw), []
    if operation == "USER_REVIEW" and "merge_scope_sha256" in details:
        pull = github.pull_request(pr)
        records = _record_search(issue, repository, root, github)
        review = read_independent_review(records.value("independent_review"))
        open_findings = [item for item in review.findings if not item.resolved]
        text, complete = review_request(
            issue=issue, title=title, pr=pr, base=pull["base"]["ref"], number=number,
            pr_url=f"https://github.com/{repository}/pull/{pr}",
            summary=read_summary(pull.get("body"), "the pull request"),
            checks=len(read_plan(records.value("plan").read_bytes()).entries),
            ci=[name for name, _app in load_profile(root).required_checks],
            review_limited=getattr(review, "reviewer_id", None) is None,
            explained=[f"{plain_fact(item.description)}（重大度 {item.severity}）" for item in open_findings])
        return text, None, [] if complete else [
            {"finding_id": item.finding_id, "severity": item.severity, "description": item.description}
            for item in open_findings]
    facts: list[str] = []
    effect = None
    if operation in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}:
        facts = [f"理由：{details['reason']}", f"通っていない検査：{'、'.join(sorted(details['gates']))}",
                 *(f"残る危険：{row}" for row in details["residual_risks"])]
    elif operation == "OWNER_RECOVERY":
        facts = [*(f"止まっている理由：{row}" for row in details["blockers"]),
                 f"戻る段階：{details['target_phase']}"]
    elif operation == "USER_REVIEW_REWORK":
        facts = [f"対象の指摘：{len(details['remediation_targets'])}件（PR と Issue にある、あなたのコメント）"]
    elif operation == "USER_REVIEW" and ordinary:
        facts = ["PR の本文に承認の要約がありません。変わることは、PR の本文で確かめてください。",
                 "取り込みの承認は、この後に別にお願いします。"]
    elif operation == "PR_MERGE" and details.get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1":
        facts = [f"通っていない検査：{'、'.join(sorted(details['unmet_gates']))}",
                 *(f"残る危険：{row}" for row in details["residual_risks"])]
    elif operation == "PR_MERGE" and details.get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1":
        facts = ["P-ASES の導入設定だけを変える PR です。"]
    elif operation == "PR_MERGE" and ordinary and covering_review(root, plan) is None:
        facts = ["この取り込みに使える承認が、手元の記録にありません。"]
    if operation == "PR_MERGE" and isinstance(details.get("pr_base_ref"), str):
        closes = details.get("association_mode") == "auto_close"
        effect = (f"PR #{pr} を {details['pr_base_ref']} に取り込み" + (f"、Issue #{issue} を閉じます。" if closes
                  else "ます。Issue は閉じません。"))
    return other_request(operation, issue=issue, title=title, pr=pr, number=number, facts=facts, effect=effect), None, []


def _names_the_merge(github: Any, pr: int) -> bool:
    """Return whether the pull request has the summary that a request for the result and its merge needs.

    A User Review that began before this rule can lack it. Its text cannot change without an invalid
    Readiness, so its request then asks only for the result, and the merge needs its own approval.
    """
    try:
        read_summary(github.pull_request(pr).get("body"), "the pull request")
    except ApprovalRequestError:
        return False
    return True


def _review_request_problem(root: Path, repository: str, issue: int, title: Any, pull: dict[str, Any]) -> str | None:
    """Return why the owner could not get a request with the current pull request text, before its results exist."""
    if _production_legacy_target(repository, issue) is not None:
        return None
    profile = load_profile(root)
    if profile.final_delivery_review_mode != "solo_owner":
        return None
    number = pull["number"]
    try:
        check_length(longest_review_request(
            issue=issue, title=title, pr=number, pr_url=f"https://github.com/{repository}/pull/{number}",
            base=pull["base"]["ref"], summary=read_summary(pull.get("body"), "the pull request"),
            ci=[name for name, _app in profile.required_checks]), "the pull request")
    except ApprovalRequestError as exc:
        return str(exc)
    return None


def _require_review_request(github: Any, repository: str, issue: int, pr: int, head: str, *, root: Path) -> None:
    """Stop before the review begins when its request could not be written.

    After the start, a change of the pull request text makes the Readiness invalid.
    """
    if _production_legacy_target(repository, issue) is None:
        problem = _review_request_problem(
            root, repository, issue, github.issue(issue).get("title"), github.pull_request(pr))
        if problem is not None:
            raise ApprovalRequestError(problem)
        ordinary_merge_details(github, issue_number=issue, pr_number=pr, pr_head_sha40=head)


def _approval_request(root: Path, plan: dict[str, Any], text: str,
                      attachment: tuple[str, bytes] | None = None,
                      findings: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Register the plan and return the text that the agent must present.

    No text is returned for a merge that the approved User Review already permits.
    """
    register_plan(root, plan, text)
    saved = None if attachment is None else save_attachment(root, *attachment)
    covered = covering_review(root, plan) is not None
    return {"approval_scope_sha256": plan["approval_scope_sha256"], "approval_required": not covered,
            "presentation": None if covered else text,
            "approval_question": None if covered else approval_question(text), "attachment": saved,
            "approval_hooks_observed": hooks_observed(root),
            **({"request_details": findings} if findings else {})}


def _owner_authorization_confirm_command(args: argparse.Namespace, root: Path) -> int:
    """Record the approval that the owner types in an interactive terminal."""
    plan = read_authorization_plan(args.plan)
    _check_owner_local_tty(None)
    confirmed = confirm_in_terminal(root, plan, stdin=sys.stdin, stdout=sys.stdout)
    _json({"status": "CONFIRMED" if confirmed else "NOT_CONFIRMED", "operation": plan["operation"],
           "issue": plan["issue_number"], "plan_sha256": plan["plan_sha256"],
           "approval_scope_sha256": plan["approval_scope_sha256"]})
    return 0 if confirmed else 2


def _owner_authorization_plan_command(args: argparse.Namespace, repository: str,
                                     root: Path, github: GitHub) -> int:
    operation = args.operation
    with shared_read_pass(github, check=f"cli.owner_authorize_plan.{operation}",
                          issue_number=args.target_issue):
        plan, adc_scope_preflight, subject_sha256, target_issue, pr_number, pr_head = (
            _build_owner_authorization_plan(args, repository, root, github))
        request = _request_text(args, repository, root, github, plan)
    write_authorization_plan(args.output, plan)
    _json({"status": "PLANNED", "operation": operation, "output": str(args.output),
           **_approval_request(root, plan, *request),
           "subject_sha256": subject_sha256, "plan_sha256": plan["plan_sha256"],
           "repository": repository, "issue": plan["issue_number"], "target_issue": target_issue,
           "preflight_report_sha256": (None if adc_scope_preflight is None
                                        else adc_scope_preflight["report_sha256"]),
           "preflight_source_head_sha40": (None if adc_scope_preflight is None
                                           else adc_scope_preflight["source_head_sha40"]),
           "pr": pr_number, "head": pr_head, "chat_signature": False})
    return 0


def _verify_adc_candidate_preflight_binding(args: argparse.Namespace, plan: dict[str, Any],
                                           repository: str, raw: bytes) -> dict[str, Any]:
    details = plan.get("details")
    if (not isinstance(details, dict)
            or not isinstance(details.get("preflight_report_sha256"), str)
            or not isinstance(details.get("preflight_source_head_sha40"), str)):
        raise OwnerAuthorizationError("ordinary ADC plan has no bound candidate scope preflight")
    root = _repo_root(str(args.root)).resolve() if getattr(args, "root", None) is not None else _runtime_root(args)
    report = candidate_preflight(root, raw, repository, plan["issue_number"])
    if report["status"] != "PASS":
        reasons = "; ".join(report.get("blockers", ()))
        raise OwnerAuthorizationError(f"ADC candidate scope preflight is blocked: {reasons}")
    verify_adc_candidate_preflight(plan, report)
    return report


def _validate_owner_authorization_source(args: argparse.Namespace, plan: dict[str, Any],
                                         repository: str, github: GitHub) -> dict[str, Any] | None:
    if plan["operation"] in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}:
        path = args.subject_file
        if path is None or path.is_symlink() or not path.is_file():
            raise OwnerAuthorizationError("ADC authorization commit requires the same regular --subject-file")
        raw = path.read_bytes()
        issue_number = plan["target_issue_number"] or 63
        parsed = parse_adc(raw, repository, issue_number)
        if parsed.issue_number != issue_number or hashlib.sha256(raw).hexdigest() != plan["subject_sha256"]:
            raise OwnerAuthorizationError("ADC source bytes differ from the exact authorization plan")
        if issue_number == 63:
            if plan["operation"] != "ADC_SUPERSEDE":
                raise OwnerAuthorizationError("Issue #63 requires its existing ADC_SUPERSEDE route")
            try:
                predecessor = verify_adc(github, issue_number).pointer
            except ADCError as exc:
                raise OwnerAuthorizationError("current approved ADC predecessor is unavailable") from exc
            expected_predecessor = plan["details"]
            if (predecessor.comment_id != expected_predecessor.get("predecessor_comment_id")
                    or predecessor.sha256 != expected_predecessor.get("predecessor_sha256")
                    or predecessor.byte_length != expected_predecessor.get("predecessor_byte_length")
                    or predecessor.state != expected_predecessor.get("predecessor_state")):
                raise OwnerAuthorizationError("current approved ADC predecessor changed after plan creation")
            try:
                validate_approval_ready_adc(
                    raw, repository, issue_number, current_pointer=predecessor, check_current_pointer=True,
                )
            except ADCError as exc:
                raise OwnerAuthorizationError(f"ADC_SUPERSEDE candidate is not approval-ready: {exc}") from exc
        else:
            _validate_ordinary_adc_authorization_subject(github, plan, raw)
            if "proposal_comment_id" in plan["details"]:
                proposal = find_proposal(github, issue_number, raw)
                if proposal is None or proposal[0] != plan["details"]["proposal_comment_id"]:
                    raise OwnerAuthorizationError("the comment with the proposed contract changed after the request")
            _verify_adc_candidate_preflight_binding(args, plan, repository, raw)
    elif plan["operation"] == "RULESET_PLAN_APPLY":
        if args.ruleset_plan is None or args.ruleset_plan.is_symlink() or not args.ruleset_plan.is_file():
            raise OwnerAuthorizationError("RULESET_PLAN_APPLY commit requires the same regular --ruleset-plan")
        ruleset = read_ruleset_plan(args.ruleset_plan)
        if (ruleset.get("plan_sha256") != plan["subject_sha256"]
                or ruleset.get("activation_issue_number") != plan["target_issue_number"]
                or ruleset.get("blockers") or ruleset.get("diff", {}).get("operation") == "noop"):
            raise OwnerAuthorizationError("Ruleset plan changed or no longer requires an approved write")
    elif plan["operation"] == "PR_MERGE":
        target = plan["target_issue_number"]
        if plan["details"].get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1":
            from .consumer_activation import skipped_setup_merge_details
            details = skipped_setup_merge_details(
                github, issue_number=target, pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"],
                solo_owner_review=plan["details"].get("review_authority") == "EXACT_OWNER_PR_MERGE_V1",
            )
            expected = pr_merge_subject_sha256({
                "repository": repository, "target_issue_number": target, "pr_number": plan["pr_number"],
                "pr_head_sha40": plan["pr_head_sha40"], "details": details,
            })
            if details != plan["details"] or expected != plan["subject_sha256"]:
                raise OwnerAuthorizationError("Activation PR_MERGE scope differs from the exact setup PR")
            _owner_merge_gate(args, _runtime_root(args), github, plan)
            return details
        if plan["details"].get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1":
            from .owner_recovery import exception_merge_details
            details = exception_merge_details(
                github, issue_number=target, pr_number=plan["pr_number"],
                pr_head_sha40=plan["pr_head_sha40"],
                completion_comment_id=plan["details"].get("exception_applied_comment_id"),
            )
            expected_value = {"repository": repository, "target_issue_number": target,
                              "pr_number": plan["pr_number"],
                              "pr_head_sha40": plan["pr_head_sha40"], "details": details}
            expected = pr_merge_subject_sha256(expected_value)
            if expected != plan["subject_sha256"] or details != plan["details"]:
                raise OwnerAuthorizationError("exception PR_MERGE scope differs from its exact completion record")
            return details
        legacy_issue = _production_legacy_target(repository, target)
        if legacy_issue is None:
            gate = _owner_merge_gate(args, _runtime_root(args), github, plan)
            if (gate["final_delivery_sha256"] != plan["details"].get("final_delivery_sha256")
                    or hashlib.sha256(_canonical(gate["subject"])).hexdigest()
                       != plan["details"].get("final_delivery_subject_sha256")):
                raise OwnerAuthorizationError("ordinary merge Final Delivery changed after exact-plan creation")
        details = (issue63_deferred_merge_details(
            github, pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"],
        ) if legacy_issue == 63 else {"target_issue_number": target}
                   if legacy_issue == 57 else ordinary_merge_details(
                       github, issue_number=target, pr_number=plan["pr_number"],
                       pr_head_sha40=plan["pr_head_sha40"],
                       final_delivery_sha256=plan["details"]["final_delivery_sha256"],
                       final_delivery_subject_sha256=plan["details"]["final_delivery_subject_sha256"]))
        expected_value = {"repository": repository, "target_issue_number": target,
                          "pr_number": plan["pr_number"], "pr_head_sha40": plan["pr_head_sha40"]}
        if legacy_issue != 57:
            expected_value["details"] = details
        expected = pr_merge_subject_sha256(expected_value)
        if expected != plan["subject_sha256"] or details != plan["details"]:
            raise OwnerAuthorizationError("PR merge subject digest differs from the exact target PR")
    elif plan["operation"] == "ISSUE_CLOSE":
        from .owner_recovery import exception_close_details
        details, subject = exception_close_details(
            github, issue_number=plan["target_issue_number"], pr_number=plan["pr_number"],
            pr_head_sha40=plan["pr_head_sha40"],
        )
        if subject != plan["subject_sha256"] or details != plan["details"]:
            raise OwnerAuthorizationError("ISSUE_CLOSE source differs from the exact merged exception PR")
        return details
    elif plan["operation"] == "USER_REVIEW":
        context = _user_review_owner_context(
            args, repository, args.root or _runtime_root(args), github,
            issue_number=plan["issue_number"],
        )
        if (context["subject_sha256"] != plan["subject_sha256"]
                or context["details"] != plan["details"]
                or context["pr_number"] != plan["pr_number"]
                or context["pr_head_sha40"] != plan["pr_head_sha40"]):
            raise OwnerAuthorizationError("live User Review session, Readiness, feedback, or PR differs from its plan")
        return context
    elif plan["operation"] == "USER_REVIEW_REWORK":
        context = _user_review_rework_context(
            args, repository, github, _runtime_root(args), plan["issue_number"],
            expected_plan=plan,
        )
        return context
    elif plan["operation"] == "USER_REVIEW_REWORK_RECOVERY":
        return _user_review_rework_recovery_context(
            args, repository, github, _runtime_root(args), expected_plan=plan,
        )
    elif plan["operation"] == "OWNER_RECOVERY":
        from .owner_recovery import validate_recovery_details
        return validate_recovery_details(
            github, _runtime_root(args), plan["details"],
        )
    elif plan["operation"] in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}:
        from .owner_recovery import validate_exception_details
        return validate_exception_details(
            github, _runtime_root(args), plan["details"], operation=plan["operation"],
        )
    elif plan["operation"] == "EXECUTION_ADOPTION":
        path = getattr(args, "adoption_plan", None)
        if path is None:
            raise OwnerAuthorizationError("EXECUTION_ADOPTION requires the same immutable --adoption-plan")
        adoption = read_adoption_plan(path)
        if (adoption != plan["details"].get("adoption_plan")
                or adoption["plan_sha256"] != plan["subject_sha256"]
                or adoption["observed_start_head_sha40"] != plan["pr_head_sha40"]):
            raise OwnerAuthorizationError("adoption bytes differ from the exact Owner authorization plan")
        live = build_adoption_plan(github, args.root or _runtime_root(args))
        if live != adoption:
            raise OwnerAuthorizationError("live adoption preflight differs from the exact approved plan")
        return live
    return None


def _owner_authorization_commit_command(args: argparse.Namespace, repository: str,
                                        root: Path, github: GitHub) -> int:
    plan = read_authorization_plan(args.plan)
    operation = plan["operation"]
    if (operation not in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR",
                          "USER_REVIEW", "USER_REVIEW_REWORK",
                          "USER_REVIEW_REWORK_RECOVERY", "PR_MERGE", "OWNER_RECOVERY",
                          "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"}
            or plan["target_issue_number"] is None
            or (repository.casefold() == "puchinya/ai-agent-workflow" and plan["target_issue_number"] in {57, 63})
            or plan["issue_number"] != plan["target_issue_number"]):
        raise OwnerAuthorizationError(
            "standard-host authorization is limited to ordinary Issue ADC, User Review/rework, and PR merge plans"
        )
    # The writer repeats this check, but it first reads the owner identity of a consumer repository.
    require_recorded_approval(root, plan)
    source_validator = lambda: _validate_owner_authorization_source(args, plan, repository, github)
    subject_bytes = None
    if operation in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}:
        if (args.subject_file is None or args.subject_file.is_symlink()
                or not args.subject_file.is_file()):
            raise OwnerAuthorizationError("ADC authorization commit requires the same regular --subject-file")
        subject_bytes = args.subject_file.read_bytes()
    result = authorize_operator_reported_plan(
        github, root, plan, approval_check=lambda checked: require_recorded_approval(root, checked),
        source_validator=source_validator, subject_bytes=subject_bytes,
    )
    if operation in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}:
        result = _publish_owner_approved_ordinary_adc(
            args, repository, github, plan, result, subject_bytes=subject_bytes, root=root,
        )
    elif operation == "PR_MERGE":
        result = _perform_authorized_merge(args, root, github, plan, result)
    _json(result)
    return 0 if result.get("status") in {
        "AUTHORIZED", "RECOVERY_AUTHORIZED", "PUBLISHED", "MERGED", "MERGED_READBACK",
    } else 2


def _owner_authorization_push_command(args: argparse.Namespace, repository: str,
                                      root: Path, github: GitHub) -> int:
    """Push only the approved Issue #81 rework or recovery bootstrap commit, once."""
    plan = read_authorization_plan(args.plan)
    details = plan["details"]
    recovery = plan["operation"] == "USER_REVIEW_REWORK_RECOVERY"
    if (plan["operation"] not in {"USER_REVIEW_REWORK", "USER_REVIEW_REWORK_RECOVERY"}
            or (not recovery and details.get("bootstrap") is not True)
            or repository.casefold() != "puchinya/ai-agent-workflow"
            or plan["issue_number"] != 81 or plan["target_issue_number"] != 81
            or plan["pr_number"] != 82
            or plan["pr_head_sha40"] != BOOTSTRAP_REWORK["session_pr_head_sha40"]):
        raise OwnerAuthorizationError("push is restricted to an exact approved Issue #81 bootstrap plan")
    if args.session is None or args.readiness is None or args.feedback_snapshot is None:
        raise OwnerAuthorizationError(
            "bootstrap push requires the exact session, Readiness, and pre-decision feedback snapshot"
        )
    if recovery and args.original_rework_plan is None:
        raise OwnerAuthorizationError("recovery push requires the exact original USER_REVIEW_REWORK plan")
    if head_sha40(root) != plan["source_head_sha40"] or not worktree_clean(root):
        raise OwnerAuthorizationError("bootstrap push requires the exact clean approved local source commit")
    try:
        paths = validate_bootstrap_rework_source(
            root, source_head_sha40=plan["source_head_sha40"],
            pr_head_sha40=plan["pr_head_sha40"],
        )
    except OwnerAuthorizationError:
        raise
    if not paths:
        raise OwnerAuthorizationError("approved bootstrap commit has no source changes")

    readonly = _read_only_github(github)
    session = read_review_session(args.session)
    readiness = read_readiness(args.readiness)
    owner_id, pr_author_id, verifier_id = _solo_owner_identity(
        readonly, repository, 81, 82, plan["pr_head_sha40"],
    )
    if owner_id != _ISSUE63_OWNER_ID or pr_author_id != owner_id:
        raise OwnerAuthorizationError("bootstrap push requires the configured owner-authored PR")
    if recovery:
        context = _user_review_rework_recovery_context(
            args, repository, github, root, expected_plan=plan, allow_execution_phase=True,
        )
        first_decision = _read_user_review_rework_recovery_decision(
            readonly, context=context, plan=plan,
        )
        context = _user_review_rework_recovery_context(
            args, repository, github, root, expected_plan=plan, allow_execution_phase=True,
            recovery_comment_id=first_decision.comment_id,
        )
        second_decision = _read_user_review_rework_recovery_decision(
            _read_only_github(github), context=context, plan=plan,
        )
    else:
        first_decision = _read_user_review_rework_decision(
            readonly, context={"session": session, "readiness": readiness,
                               "verifier_id": verifier_id}, plan=plan,
        )
        context = _user_review_rework_context(
            args, repository, github, root, 81, expected_plan=plan,
            extra_decision=first_decision, allow_execution_phase=True,
        )
        second_decision = _read_user_review_rework_decision(
            _read_only_github(github), context=context, plan=plan,
        )
    issue = github.issue(81)
    kind, phase, attention = _issue_kind_phase(issue, 81)
    if (first_decision != second_decision or issue.get("state") != "open"
            or kind is not IssueKind.SINGLE or phase is not Phase.EXECUTION or attention
            or context["details"] != details
            or context["source_head_sha40"] != plan["source_head_sha40"]):
        raise OwnerAuthorizationError("exact recovery/V5 decision, Issue execution phase, or bootstrap source is stale")

    branch = "pases/issue-81-owner-authorization-cli"
    push_performed = push_bootstrap_commit_exact(
        root, branch, plan["pr_head_sha40"], plan["source_head_sha40"],
    )
    pushed_pr = _read_only_github(github).pull_request(82)
    pushed_head = pushed_pr.get("head") if isinstance(pushed_pr, dict) else None
    head_repo = pushed_head.get("repo") if isinstance(pushed_head, dict) else None
    if (not isinstance(pushed_head, dict) or pushed_head.get("sha") != plan["source_head_sha40"]
            or not isinstance(head_repo, dict) or head_repo.get("full_name") != repository
            or pushed_pr.get("number") != 82 or pushed_pr.get("state") != "open"
            or pushed_pr.get("merged") is True):
        raise OwnerAuthorizationError("bootstrap push response is ambiguous; PR HEAD readback failed and no retry was attempted")
    _json({
        "status": "PUSHED", "operation": plan["operation"],
        "plan_sha256": plan["plan_sha256"], "issue": 81, "pr": 82,
        "previous_head_sha40": plan["pr_head_sha40"],
        "head_sha40": plan["source_head_sha40"], "paths": list(paths),
        "owner_decision_comment_id": second_decision.comment_id,
        "evidence_type": ("PASES_USER_REVIEW_REWORK_RECOVERY_V1" if recovery
                          else second_decision.evidence_type),
        "phase": "execution", "merge_authorized": False,
        "merge_request_repeated": False, "response_recovered": not push_performed,
    })
    return 0


def execute_chat_confirmed_authorization(
    args: argparse.Namespace, repository: str, root: Path, github: GitHub, grant: Any,
) -> dict[str, Any]:
    """In-process chat host hook for an exact current user-role confirmation.

    The command line intentionally cannot call this path. The chat integration
    must construct ``grant`` from a direct approval event in this conversation;
    the resulting V3 evidence remains operator-reported, not host-signed.
    """
    plan = read_authorization_plan(args.plan)
    refuse_chat_only_exception(plan)
    user_review_context = _validate_owner_authorization_source(args, plan, repository, github)
    result = authorize_chat_confirmed_plan(
        github, root, plan, grant, user_review_context=user_review_context,
        subject_bytes=(args.subject_file.read_bytes()
                       if plan["operation"] == "ADC_SUPERSEDE" and args.subject_file is not None else None),
        source_validator=lambda: _validate_owner_authorization_source(args, plan, repository, github),
    )
    if plan["operation"] == "ADC_SUPERSEDE":
        result = _publish_owner_approved_adc(args, repository, github, plan, result)
    elif plan["operation"] == "PR_MERGE":
        result = _perform_authorized_merge(args, root, github, plan, result)
    elif plan["operation"] == "EXECUTION_ADOPTION":
        adoption = read_adoption_plan(args.adoption_plan)
        result = apply_adoption(github, root, adoption, plan)
    return result


def execute_current_chat_confirmed_adoption(
    args: argparse.Namespace, repository: str, root: Path, github: GitHub, *,
    response: str, user_role: str, same_conversation: bool,
) -> dict[str, Any]:
    """Host adapter for the direct user-role approval of one exact adoption plan.

    This callable is not a CLI route. The chat host must provide the actual
    user-role event from this same conversation; it records no chat signature.
    """
    plan = read_authorization_plan(args.plan)
    grant = capture_direct_chat_confirmation(
        plan, response=response, user_role=user_role, same_conversation=same_conversation,
    )
    return execute_chat_confirmed_authorization(args, repository, root, github, grant)


def _publish_owner_approved_adc(args: argparse.Namespace, repository: str, github: GitHub,
                                plan: dict[str, Any], decision: dict[str, Any]) -> dict[str, Any]:
    """Publish an exact owner-approved ADC without implicit Phase mutations."""
    if args.subject_file is None or args.subject_file.is_symlink() or not args.subject_file.is_file():
        raise OwnerAuthorizationError("ADC_SUPERSEDE commit requires the same regular --subject-file")
    if repository.casefold() != "puchinya/ai-agent-workflow":
        raise OwnerAuthorizationError("ADC_SUPERSEDE dispatch requires the configured repository")
    data = args.subject_file.read_bytes()
    contract = parse_adc(data, repository, plan["issue_number"])
    if contract.sha256 != plan["subject_sha256"]:
        raise OwnerAuthorizationError("successor ADC bytes changed after owner authorization")
    with shared_read_pass(github):
        try:
            verified_decision = read_verified_owner_decision(
                github, issue_number=plan["issue_number"], owner_id=plan["owner_id"],
                operation="ADC_SUPERSEDE", subject_sha256=contract.sha256,
                expected_plan_sha256=plan["plan_sha256"], repository_id=plan["repository_id"],
                expected_approval_scope_sha256=plan["approval_scope_sha256"],
                expected_schema="PASES_OWNER_DECISION_V3",
            )
        except OwnerDecisionError as exc:
            raise OwnerAuthorizationError("exact ADC_SUPERSEDE V3 decision did not pass readback") from exc
        if (verified_decision.comment_id != decision.get("owner_decision_comment_id")
                or verified_decision.decision.schema != "PASES_OWNER_DECISION_V3"
                or verified_decision.decision.evidence_channel != "chat_confirmed_gh_v1"):
            raise OwnerAuthorizationError("ADC publication requires this exact chat-confirmed V3 decision")
        try:
            predecessor = plan["details"]
            repair_observation = predecessor.get("predecessor_repair")
            if repair_observation is not None:
                current_pointer, observed = inspect_adc_supersede_repair(github, plan["issue_number"])
                if observed != repair_observation:
                    raise ADCError("current ADC repair observation differs from the scope approved in chat")
            else:
                current_pointer = verify_adc(github, plan["issue_number"]).pointer
            if current_pointer.state != "approved":
                raise ADCError("ADC supersession requires the exact current approved predecessor")
            if (current_pointer.comment_id != predecessor.get("predecessor_comment_id")
                    or current_pointer.sha256 != predecessor.get("predecessor_sha256")
                    or current_pointer.byte_length != predecessor.get("predecessor_byte_length")
                    or current_pointer.state != predecessor.get("predecessor_state")):
                raise ADCError("current approved predecessor differs from the scope approved in chat")
        except ADCError as exc:
            raise OwnerAuthorizationError(f"approved successor ADC publication failed: {exc}") from exc
    try:
        validate_approval_ready_adc(
            data, repository, plan["issue_number"], current_pointer=current_pointer, check_current_pointer=True,
        )
        pointer = publish_adc(
            github, plan["issue_number"], data, state="approved", explicitly_approved=True,
            supersede=True, expected_current=current_pointer, repair_predecessor=repair_observation,
        )
        published = verify_adc(github, plan["issue_number"])
        if (published.pointer != pointer or published.pointer.sha256 != contract.sha256
                or published.pointer.state != "approved" or published.contract.content != data):
            raise ADCError("approved successor ADC did not pass exact pointer and byte readback")
    except ADCError as exc:
        raise OwnerAuthorizationError(f"approved successor ADC publication failed: {exc}") from exc
    return {"status": "PUBLISHED", "operation": "ADC_SUPERSEDE",
            "owner_decision_comment_id": verified_decision.comment_id,
            "adc_comment_id": published.pointer.comment_id,
            "adc_sha256": published.pointer.sha256,
            "state": published.pointer.state}


def _ordinary_adc_publication_facts(
    args: argparse.Namespace, repository: str, github: GitHub, plan: dict[str, Any],
    decision: dict[str, Any], *, subject_bytes: bytes,
) -> tuple[Any, Any, ADCPointer | None, Any]:
    """Read the owner, the exact decision, and the current ADC before its publication."""
    issue_number = plan["target_issue_number"]
    operation = plan["operation"]
    metadata = github.repository_metadata()
    owner = metadata.get("owner") if isinstance(metadata, dict) else None
    if (not isinstance(metadata, dict) or metadata.get("id") != plan.get("repository_id")
            or metadata.get("full_name") != repository or not isinstance(owner, dict)
            or owner.get("type") != "User" or owner.get("id") != plan.get("owner_id")):
        raise OwnerAuthorizationError("ADC publication repository owner differs from the exact plan")
    if (args.subject_file is None or args.subject_file.is_symlink() or not args.subject_file.is_file()
            or args.subject_file.read_bytes() != subject_bytes
            or hashlib.sha256(subject_bytes).hexdigest() != plan["subject_sha256"]):
        raise OwnerAuthorizationError("ADC publication source differs from the exact authorized bytes")
    if "preflight_report_sha256" in plan.get("details", {}):
        _verify_adc_candidate_preflight_binding(args, plan, repository, subject_bytes)
    try:
        contract = parse_adc(subject_bytes, repository, issue_number)
        verified_decision = read_verified_owner_decision(
            github, issue_number=issue_number, owner_id=plan["owner_id"],
            operation=operation, subject_sha256=contract.sha256,
            expected_plan_sha256=plan["plan_sha256"], repository_id=plan["repository_id"],
            expected_approval_scope_sha256=plan["approval_scope_sha256"],
            expected_schema="PASES_OWNER_DECISION_V4",
        )
    except (ADCError, OwnerDecisionError) as exc:
        raise OwnerAuthorizationError("exact ordinary-Issue V4 ADC decision did not pass readback") from exc
    if (verified_decision.comment_id != decision.get("owner_decision_comment_id")
            or decision.get("evidence_type") != "PASES_OWNER_DECISION_V4"
            or decision.get("evidence_channel") != "operator_reported_cli_v1"):
        raise OwnerAuthorizationError("ADC publication requires this exact operator-reported V4 decision")
    try:
        current = None
        repair_observation = None
        try:
            if operation == "ADC_POINTER_REPAIR":
                from .adc import _pointer_repair_attempt_tail
                repair_tail = _pointer_repair_attempt_tail(
                    github, issue_number,
                    observation=plan["details"].get("pointer_repair"),
                    owner_decision_comment_id=verified_decision.comment_id,
                    plan_sha256=plan["plan_sha256"],
                    approval_scope_sha256=plan["approval_scope_sha256"],
                    anchor=ADCPointer(
                        plan["details"].get("predecessor_comment_id"),
                        plan["details"].get("predecessor_sha256"),
                        plan["details"].get("predecessor_byte_length"),
                        plan["details"].get("predecessor_state"),
                    ),
                    contract=contract,
                )
                current, repair_observation = inspect_adc_pointer_repair(
                    github, issue_number,
                    expected_observation=plan["details"].get("pointer_repair"),
                    allowed_owner_decision_comment_id=verified_decision.comment_id,
                    allowed_additional_comment_ids=repair_tail["attempt_ids"],
                )
                if repair_observation != plan["details"].get("pointer_repair"):
                    raise ADCError("current ADC pointer repair observation differs from the exact plan")
            elif operation == "ADC_SUPERSEDE" and "predecessor_repair" in plan["details"]:
                current, repair_observation = inspect_adc_supersede_repair(github, issue_number)
                if repair_observation != plan["details"]["predecessor_repair"]:
                    raise ADCError("current ADC repair observation differs from the exact approved plan")
            else:
                current = verify_adc(github, issue_number).pointer
        except ADCError as exc:
            if (operation != "ADC_APPROVE"
                    or str(exc) != "Issue has no Agent Development Contract pointer"):
                raise
        if operation == "ADC_APPROVE" and current is not None:
            raise ADCError("ADC_APPROVE requires the Issue to have no current ADC pointer")
        if operation == "ADC_SUPERSEDE":
            predecessor = plan["details"]
            if (current is None or current.state != "approved"
                    or current.comment_id != predecessor.get("predecessor_comment_id")
                    or current.sha256 != predecessor.get("predecessor_sha256")
                    or current.byte_length != predecessor.get("predecessor_byte_length")):
                raise ADCError("current approved predecessor differs from the exact approved plan")
        if operation == "ADC_POINTER_REPAIR":
            predecessor = plan["details"]
            if (current is None or current.state != "approved"
                    or current.comment_id != predecessor.get("predecessor_comment_id")
                    or current.sha256 != predecessor.get("predecessor_sha256")
                    or current.byte_length != predecessor.get("predecessor_byte_length")):
                raise ADCError("ADC_POINTER_REPAIR anchor differs from the exact approved plan")
    except ADCError as exc:
        raise OwnerAuthorizationError(f"approved ordinary-Issue ADC publication failed: {exc}") from exc
    return contract, verified_decision, current, repair_observation


def _publish_owner_approved_ordinary_adc(
    args: argparse.Namespace, repository: str, github: GitHub, plan: dict[str, Any],
    decision: dict[str, Any], *, subject_bytes: bytes, root: Path | None = None,
) -> dict[str, Any]:
    """Publish the exact ordinary-Issue ADC named by a V4 owner decision."""
    issue_number = plan["target_issue_number"]
    operation = plan["operation"]
    if (operation not in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}
            or issue_number is None or plan["issue_number"] != issue_number
            or plan.get("repository") != repository or github.repo != repository
            or (repository.casefold() == "puchinya/ai-agent-workflow" and issue_number in {57, 63})):
        raise OwnerAuthorizationError("ordinary ADC publication requires a standard V4 Issue plan")
    with shared_read_pass(github):
        contract, verified_decision, current, repair_observation = _ordinary_adc_publication_facts(
            args, repository, github, plan, decision, subject_bytes=subject_bytes,
        )
    try:
        if "preflight_report_sha256" in plan.get("details", {}):
            validate_approval_ready_adc(
                subject_bytes, repository, issue_number, current_pointer=current,
                check_current_pointer=True, require_path_tables=True,
            )
        pointer = publish_adc(
            github, issue_number, subject_bytes, state="approved", explicitly_approved=True,
            supersede=operation in {"ADC_SUPERSEDE", "ADC_POINTER_REPAIR"},
            expected_current=current,
            repair_predecessor=(repair_observation if operation == "ADC_SUPERSEDE" else None),
            pointer_repair=(plan["details"].get("pointer_repair")
                            if operation == "ADC_POINTER_REPAIR" else None),
            pointer_repair_owner_decision_comment_id=(verified_decision.comment_id
                                                      if operation == "ADC_POINTER_REPAIR" else None),
            pointer_repair_plan_sha256=(plan["plan_sha256"]
                                        if operation == "ADC_POINTER_REPAIR" else None),
            pointer_repair_approval_scope_sha256=(plan["approval_scope_sha256"]
                                                  if operation == "ADC_POINTER_REPAIR" else None),
            attempt_root=(Path(root) if operation == "ADC_POINTER_REPAIR" and root is not None else None),
        )
        published = verify_adc(github, issue_number)
        if (published.pointer != pointer or published.pointer.sha256 != contract.sha256
                or published.pointer.state != "approved" or published.contract.content != subject_bytes):
            raise ADCError("approved ADC publication failed exact pointer and byte readback")
    except ADCError as exc:
        raise OwnerAuthorizationError(f"approved ordinary-Issue ADC publication failed: {exc}") from exc
    return {"status": "PUBLISHED", "operation": operation,
            "owner_decision_comment_id": verified_decision.comment_id,
            "adc_comment_id": published.pointer.comment_id,
            "adc_sha256": published.pointer.sha256,
            "state": published.pointer.state}


def _merge_attempt_path(root: Path, plan_sha256: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{64}", plan_sha256):
        raise OwnerAuthorizationError("merge plan digest is invalid")
    return root / ".p_ases" / "owner-authorization" / "merge-attempts" / f"{plan_sha256}.json"


def _create_merge_attempt(path: Path, payload: dict[str, Any], *, root: Path) -> None:
    """Exclusively persist the attempt marker so concurrent callers cannot both merge."""
    destination = Path(path)
    data = _canonical(payload) + b"\n"
    if not _path_components_without_symlinks(destination, root):
        raise OwnerAuthorizationError("merge attempt path traverses a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not _path_components_without_symlinks(destination, root):
        raise OwnerAuthorizationError("merge attempt path traverses a symbolic link")
    try:
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise OwnerAuthorizationError(
            "another invocation already claimed this merge attempt; only read-only recovery is allowed"
        ) from exc
    except OSError as exc:
        raise OwnerAuthorizationError("could not create the exclusive merge attempt record") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise OwnerAuthorizationError("merge attempt record write was interrupted; no retry is permitted") from exc
    try:
        if destination.is_symlink() or destination.read_bytes() != data:
            raise OwnerAuthorizationError("merge attempt record failed exact readback; no retry is permitted")
    except OSError as exc:
        raise OwnerAuthorizationError("merge attempt record readback failed; no retry is permitted") from exc


def _merge_readback(github: GitHub, plan: dict[str, Any]) -> dict[str, Any]:
    pr = github.pull_request(plan["pr_number"])
    head = pr.get("head") if isinstance(pr, dict) else None
    base = pr.get("base") if isinstance(pr, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    base_repo = base.get("repo") if isinstance(base, dict) else None
    merger = pr.get("merged_by") if isinstance(pr, dict) else None
    if (pr.get("number") != plan["pr_number"] or pr.get("merged") is not True
            or pr.get("state") != "closed" or not isinstance(head, dict)
            or head.get("sha") != plan["pr_head_sha40"]
            or not isinstance(head_repo, dict) or str(head_repo.get("full_name", "")).casefold() != plan["repository"].casefold()
            or not isinstance(base_repo, dict) or str(base_repo.get("full_name", "")).casefold() != plan["repository"].casefold()
            or not isinstance(pr.get("merge_commit_sha"), str)
            or not re.fullmatch(r"[0-9a-f]{40}", pr["merge_commit_sha"])
            or not isinstance(merger, dict) or merger.get("id") != plan["owner_id"]
            or merger.get("type") != "User"):
        raise OwnerAuthorizationError("PR merge readback does not prove the exact owner-merged HEAD")
    body = pr.get("body")
    exception_merge = plan["details"].get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1"
    activation_skip = plan["details"].get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1"
    legacy_issue = _production_legacy_target(plan["repository"], plan["target_issue_number"])
    if activation_skip:
        from .consumer_activation import skipped_setup_merge_details
        details = skipped_setup_merge_details(
            github, issue_number=plan["target_issue_number"], pr_number=plan["pr_number"],
            pr_head_sha40=plan["pr_head_sha40"], merged=True,
            frozen_base_sha40=plan["details"]["pr_base_sha40"],
            solo_owner_review=plan["details"].get("review_authority") == "EXACT_OWNER_PR_MERGE_V1",
        )
        message = github.commit_details(pr["merge_commit_sha"]).get("message")
        if details != plan["details"] or not isinstance(message, str) or closing_issue_references(message):
            raise OwnerAuthorizationError("Merged Activation Setup PR differs from the approved scope")
    elif exception_merge:
        from .owner_recovery import exception_merge_details
        details = exception_merge_details(
            github, issue_number=plan["target_issue_number"], pr_number=plan["pr_number"],
            pr_head_sha40=plan["pr_head_sha40"],
            completion_comment_id=plan["details"].get("exception_applied_comment_id"),
            allow_merged=True,
        )
        if details != plan["details"]:
            raise OwnerAuthorizationError("merged exception PR differs from its exact approved completion scope")
        target_issue = github.issue(plan["target_issue_number"])
        if (target_issue.get("number") != plan["target_issue_number"]
                or target_issue.get("state") != "open"
                or target_issue.get("repository_url") != f"https://api.github.com/repos/{plan['repository']}"):
            raise OwnerAuthorizationError("exception merge must leave the exact Issue open for separate authorization")
        merge_commit = github.commit_details(pr["merge_commit_sha"])
        merge_message = merge_commit.get("message") if isinstance(merge_commit, dict) else None
        if not isinstance(merge_message, str) or closing_issue_references(merge_message):
            raise OwnerAuthorizationError("exception merge commit is unreadable or contains an auto-close reference")
    elif legacy_issue == 63:
        details = (
            issue63_deferred_merge_details(
                github, pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"],
                allow_merged=True,
            ) if legacy_issue == 63 else
            deferred_merge_details(
                github, issue_number=plan["target_issue_number"],
                pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"],
                allow_merged=True,
            )
        )
        if details != plan["details"]:
            raise OwnerAuthorizationError("merged implementation PR association or merge plan differs from approval")
        issue = github.issue(plan["target_issue_number"])
        if (issue.get("number") != plan["target_issue_number"] or issue.get("state") != "open"
                or issue.get("repository_url") != f"https://api.github.com/repos/{plan['repository']}"):
            raise OwnerAuthorizationError("deferred-close Issue did not remain open after PR merge")
        merge_commit = github.commit_details(pr["merge_commit_sha"])
        merge_message = merge_commit.get("message")
        if not isinstance(merge_message, str) or closing_issue_references(merge_message):
            raise OwnerAuthorizationError("merged PR commit message contains an auto-close reference or is unreadable")
    elif legacy_issue == 57:
        from .consumer_activation import SETUP_MARKER_V2, SETUP_MARKER_V3, _decode
        try:
            marker = SETUP_MARKER_V3 if isinstance(body, str) and body.startswith(SETUP_MARKER_V3) else SETUP_MARKER_V2
            payload = _decode(body, marker, "Activation Setup PR", allow_trailer=True)
        except ConsumerActivationError as exc:
            raise OwnerAuthorizationError("merged PR is not the exact Activation Setup PR") from exc
        if payload.get("activation_issue_number") != 57:
            raise OwnerAuthorizationError("merged Activation Setup PR does not bind Issue #57")
    else:
        target = plan["target_issue_number"]
        if (not isinstance(body, str)
                or parse_issue_association(body, target) != "auto_close"
                or hashlib.sha256(body.encode("utf-8")).hexdigest() != plan["details"]["pr_body_sha256"]
                or hashlib.sha256(str(pr.get("title", "")).encode("utf-8")).hexdigest()
                   != plan["details"]["pr_title_sha256"]):
            raise OwnerAuthorizationError("ordinary merged PR does not match the exact approved association")
        if (not isinstance(base, dict)
                or base.get("ref") != plan["details"]["pr_base_ref"]):
            raise OwnerAuthorizationError("merged ordinary PR targets a different base branch")
        target_issue = github.issue(target)
        if (target_issue.get("number") != target
                or target_issue.get("repository_url") != f"https://api.github.com/repos/{plan['repository']}"
                or target_issue.get("state") != "closed"):
            raise OwnerAuthorizationError("ordinary merge did not close the exact target Issue; read-only recovery required")
    return {"pr_number": plan["pr_number"], "head_sha40": plan["pr_head_sha40"],
            "merge_commit_sha40": pr["merge_commit_sha"], "merged_by_id": merger["id"],
            "issue_state": ("open" if exception_merge or activation_skip or legacy_issue == 63 else
                            target_issue["state"] if legacy_issue is None else None)}


def _exception_merge_gate(github: GitHub, plan: dict[str, Any]) -> dict[str, Any]:
    """CLI boundary for the domain-owned exception merge policy readback."""
    from .delivery import ReadinessError, exception_merge_policy
    try:
        return exception_merge_policy(github, plan)
    except ReadinessError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc


def _owner_merge_gate(args: argparse.Namespace, root: Path, github: GitHub,
                      plan: dict[str, Any], *,
                      policy_github: GitHub | None = None) -> dict[str, Any]:
    if plan.get("details", {}).get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1":
        return verify_setup_pr_ready_to_merge(
            github, plan["pr_number"], policy_github=policy_github,
            solo_owner_review=plan["details"].get("review_authority") == "EXACT_OWNER_PR_MERGE_V1",
        )
    if plan.get("details", {}).get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1":
        from .owner_recovery import exception_merge_details
        current = exception_merge_details(
            github, issue_number=plan["target_issue_number"], pr_number=plan["pr_number"],
            pr_head_sha40=plan["pr_head_sha40"],
            completion_comment_id=plan["details"].get("exception_applied_comment_id"),
        )
        if current != plan["details"]:
            raise OwnerAuthorizationError("exception merge completion, risks, or PR metadata changed after approval")
        return _exception_merge_gate(github, plan)
    if _production_legacy_target(plan.get("repository") or github.repo, plan["target_issue_number"]) == 57:
        return verify_setup_pr_ready_to_merge(
            github, plan["pr_number"], policy_github=policy_github,
        )
    required = ("readiness", "delivery_plan", "verification", "acceptance", "self_audit",
                "independent_review", "user_review_record")
    missing = [f"--{name.replace('_', '-')}" for name in required if getattr(args, name, None) is None]
    if missing:
        raise OwnerAuthorizationError(f"PR #{plan['pr_number']} merge requires fresh Final Delivery evidence: "
                                      + ", ".join(missing))
    final_args = argparse.Namespace(
        issue=plan["target_issue_number"], pr=plan["pr_number"], head=plan["pr_head_sha40"],
        plan=args.delivery_plan, readiness=args.readiness, verification=args.verification,
        acceptance=args.acceptance, self_audit=args.self_audit,
        independent_review=args.independent_review, user_review_record=args.user_review_record,
    )
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exit_code = _delivery_final(final_args, plan["repository"], root, github)
    try:
        final = json.loads(output.getvalue())
    except json.JSONDecodeError as exc:
        raise OwnerAuthorizationError("Final Delivery did not return a readable gate result") from exc
    final_schema = final.get("schema") if isinstance(final, dict) else None
    final_policy_shape_ok = False
    if isinstance(final, dict):
        if final_schema == "PASES_FINAL_DELIVERY_V3":
            final_policy_shape_ok = (
                final.get("review_mode") == "solo_owner"
                and final.get("branch_protection_sha256") is None
                and re.fullmatch(r"[0-9a-f]{64}", str(final.get("user_review_sha256", ""))) is not None
                and re.fullmatch(r"[0-9a-f]{64}", str(final.get("required_check_result_sha256", ""))) is not None
            )
        elif final_schema in {"PASES_FINAL_DELIVERY_V4", "PASES_FINAL_DELIVERY_V5"}:
            proof_key = ("main_integration_sha256" if final_schema == "PASES_FINAL_DELIVERY_V4"
                         else "initial_base_proof_sha256")
            other_key = ("initial_base_proof_sha256" if final_schema == "PASES_FINAL_DELIVERY_V4"
                         else "main_integration_sha256")
            common_ok = (
                re.fullmatch(r"[0-9a-f]{40}", str(final.get("current_base_sha40", ""))) is not None
                and re.fullmatch(r"[0-9a-f]{64}", str(final.get(proof_key, ""))) is not None
                and other_key not in final and "current_base_advance_sha256" not in final
            )
            if final.get("review_mode") == "solo_owner":
                final_policy_shape_ok = (
                    common_ok and final.get("branch_protection_sha256") is None
                    and re.fullmatch(r"[0-9a-f]{64}", str(final.get("user_review_sha256", ""))) is not None
                    and re.fullmatch(r"[0-9a-f]{64}", str(final.get("required_check_result_sha256", ""))) is not None
                )
            else:
                protection_sha = final.get("branch_protection_sha256")
                final_policy_shape_ok = (
                    common_ok and "review_mode" not in final
                    and isinstance(protection_sha, str)
                    and re.fullmatch(r"[0-9a-f]{64}", protection_sha) is not None
                )
        elif final_schema in {"PASES_FINAL_DELIVERY_V1", "PASES_FINAL_DELIVERY_V2"}:
            protection_sha = final.get("branch_protection_sha256")
            final_policy_shape_ok = (
                isinstance(protection_sha, str)
                and re.fullmatch(r"[0-9a-f]{64}", protection_sha) is not None
                and "review_mode" not in final
                and (final_schema == "PASES_FINAL_DELIVERY_V1"
                     and "current_base_advance_sha256" not in final
                     or final_schema == "PASES_FINAL_DELIVERY_V2"
                     and re.fullmatch(r"[0-9a-f]{64}", str(final.get("current_base_advance_sha256", ""))) is not None)
            )
    if (exit_code != 0 or not isinstance(final, dict)
            or final.get("status") != "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION"
            or final.get("merge_authorized") is not False
            or not final_policy_shape_ok
            or not isinstance(final.get("subject"), dict)
            or final["subject"].get("repository") != plan["repository"]
            or final["subject"].get("issue_number") != plan["target_issue_number"]
            or final["subject"].get("pr_number") != plan["pr_number"]
            or final["subject"].get("pr_head_sha40") != plan["pr_head_sha40"]
            or final.get("blockers")):
        raise OwnerAuthorizationError("Final Delivery gates are not PASS for this exact merge plan")
    return {"status": final["status"], "final_delivery_sha256": final.get("final_delivery_sha256"),
            "final_delivery_schema": final_schema,
            "subject": final["subject"]}


def _perform_authorized_merge(args: argparse.Namespace, root: Path, github: GitHub,
                              plan: dict[str, Any], decision: dict[str, Any]) -> dict[str, Any]:
    """Revalidate target gates and make at most one exact-HEAD merge request."""
    exception_merge = plan["details"].get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1"
    activation_skip = plan["details"].get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1"
    legacy_target = (plan["repository"].casefold() == "puchinya/ai-agent-workflow"
                     and plan["target_issue_number"] in {57, 63} and not exception_merge and not activation_skip)
    if (decision.get("status") != "AUTHORIZED" or decision.get("operation") != "PR_MERGE"
            or (decision.get("evidence_type"), decision.get("evidence_channel")) not in {
                ("PASES_OWNER_DECISION_V3", "chat_confirmed_gh_v1"),
                ("PASES_OWNER_DECISION_V4", "operator_reported_cli_v1"),
            }
            or (decision.get("evidence_type") == "PASES_OWNER_DECISION_V4" and legacy_target)
            or (exception_merge and decision.get("evidence_type") != "PASES_OWNER_DECISION_V4")
            or decision.get("chat_signature") is not False
            or type(decision.get("owner_decision_comment_id")) is not int
            or decision["owner_decision_comment_id"] < 1):
        raise OwnerAuthorizationError("PR merge requires the exact owner-local V2 decision readback")
    path = _merge_attempt_path(root, plan["plan_sha256"])
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_file():
            raise OwnerAuthorizationError("merge attempt record is not a regular file")
        try:
            intent = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise OwnerAuthorizationError("merge attempt record is unreadable; no retry is permitted") from exc
        if (not isinstance(intent, dict) or intent.get("plan_sha256") != plan["plan_sha256"]
                or intent.get("pr_number") != plan["pr_number"]
                or intent.get("head_sha40") != plan["pr_head_sha40"]):
            raise OwnerAuthorizationError("merge attempt record conflicts with the exact authorization plan")
        try:
            merged = _merge_readback(github, plan)
        except OwnerAuthorizationError:
            current = github.pull_request(plan["pr_number"])
            if current.get("merged") is not True:
                raise OwnerAuthorizationError(
                    "merge attempt already has durable intent and remains unresolved; read-only recovery only"
                )
            raise
        return {**decision, "status": ("MERGED_AWAITING_ISSUE_CLOSE"
                                         if exception_merge else "MERGED_AWAITING_ISSUE_COMPLETION"
                                         if legacy_target and plan["target_issue_number"] == 63 else "MERGED_READBACK"), **merged,
                "merge_request_repeated": False, "recovered_from_intent": True}

    with shared_read_pass(github, check="cli.merge_gate", issue_number=plan["target_issue_number"]):
        if (legacy_target and plan["target_issue_number"] == 57
                and activation_pr_requires_admin(github, plan["pr_number"])):
            try:
                with temporary_admin_client(github.repo) as policy_github:
                    gates = _owner_merge_gate(args, root, github, plan, policy_github=policy_github)
            except AdminAuthError as exc:
                raise OwnerAuthorizationError(
                    f"Setup PR merge requires isolated device Admin policy read: {exc}"
                ) from exc
        else:
            gates = _owner_merge_gate(args, root, github, plan)
        if not legacy_target and not exception_merge and not activation_skip:
            if (gates["final_delivery_sha256"] != plan["details"]["final_delivery_sha256"]
                    or hashlib.sha256(_canonical(gates["subject"])).hexdigest()
                       != plan["details"]["final_delivery_subject_sha256"]):
                raise OwnerAuthorizationError("Final Delivery changed after explicit merge-plan approval")
        if not legacy_target or plan["target_issue_number"] != 57:
            target = plan["target_issue_number"]
            if activation_skip:
                from .consumer_activation import skipped_setup_merge_details
                live_details = skipped_setup_merge_details(
                    github, issue_number=target, pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"],
                    solo_owner_review=plan["details"].get("review_authority") == "EXACT_OWNER_PR_MERGE_V1",
                )
            elif exception_merge:
                from .owner_recovery import exception_merge_details
                live_details = exception_merge_details(
                    github, issue_number=target, pr_number=plan["pr_number"],
                    pr_head_sha40=plan["pr_head_sha40"],
                    completion_comment_id=plan["details"].get("exception_applied_comment_id"),
                )
            else:
                live_details = (issue63_deferred_merge_details(
                github, pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"])
                if legacy_target and target == 63 else ordinary_merge_details(
                    github, issue_number=target, pr_number=plan["pr_number"],
                    pr_head_sha40=plan["pr_head_sha40"],
                    final_delivery_sha256=plan["details"]["final_delivery_sha256"],
                    final_delivery_subject_sha256=plan["details"]["final_delivery_subject_sha256"]))
            if live_details != plan["details"]:
                raise OwnerAuthorizationError("PR association or metadata changed before merge")
        current = github.pull_request(plan["pr_number"])
        head = current.get("head") if isinstance(current, dict) else None
        base = current.get("base") if isinstance(current, dict) else None
        if (current.get("state") != "open" or current.get("merged") is True
                or not isinstance(head, dict) or head.get("sha") != plan["pr_head_sha40"]
                or (not legacy_target
                    and (not isinstance(base, dict)
                         or base.get("ref") != plan["details"]["pr_base_ref"]
                         or base.get("sha") != plan["details"]["pr_base_sha40"]))):
            raise OwnerAuthorizationError("PR HEAD or target base changed before the one permitted merge request")
    intent = {
        "schema": "PASES_PR_MERGE_ATTEMPT_V1", "plan_sha256": plan["plan_sha256"],
        "owner_decision_comment_id": decision.get("owner_decision_comment_id"),
        "target_issue_number": plan["target_issue_number"], "pr_number": plan["pr_number"],
        "head_sha40": plan["pr_head_sha40"], "merge_method": "merge",
        "source_head_sha40": plan["source_head_sha40"],
    }
    _create_merge_attempt(path, intent, root=root)
    response_error: GitHubError | None = None
    try:
        if exception_merge or activation_skip or (legacy_target and plan["target_issue_number"] == 63):
            github.merge_pull_request(
                plan["pr_number"], plan["pr_head_sha40"],
                commit_title=plan["details"]["merge_commit_title"],
                commit_message=plan["details"]["merge_commit_message"],
            )
        else:
            github.merge_pull_request(plan["pr_number"], plan["pr_head_sha40"])
    except GitHubError as exc:
        response_error = exc
    try:
        merged = _merge_readback(github, plan)
    except (GitHubError, OwnerAuthorizationError) as exc:
        if response_error is not None:
            raise OwnerAuthorizationError(
                "merge response was ambiguous and readback did not prove completion; no retry was attempted"
            ) from response_error
        raise OwnerAuthorizationError(
            "merge endpoint response was not confirmed by exact PR readback; no retry was attempted"
        ) from exc
    return {**decision, "status": ("MERGED_AWAITING_ISSUE_CLOSE"
                                    if exception_merge else "MERGED_AWAITING_ISSUE_COMPLETION"
                                    if legacy_target and plan["target_issue_number"] == 63 else "MERGED"), **merged,
            "merge_request_repeated": False, "merge_gate": gates,
            "response_recovered": response_error is not None}


def _owner_authorization_resume_command(args: argparse.Namespace, repository: str,
                                       root: Path, github: GitHub) -> int:
    plan = read_authorization_plan(args.plan)
    if plan["operation"] == "USER_REVIEW_REWORK_RECOVERY":
        if (args.session is None or args.readiness is None or args.feedback_snapshot is None
                or args.original_rework_plan is None):
            raise OwnerAuthorizationError(
                "recovery resume requires --original-rework-plan, --session, --readiness, and --feedback-snapshot"
            )
        context = _user_review_rework_recovery_context(
            args, repository, github, root, expected_plan=plan, allow_execution_phase=True,
        )
        first = _read_user_review_rework_recovery_decision(
            _read_only_github(github), context=context, plan=plan,
        )
        context_after = _user_review_rework_recovery_context(
            args, repository, github, root, expected_plan=plan, allow_execution_phase=True,
        )
        second = _read_user_review_rework_recovery_decision(
            _read_only_github(github), context=context_after, plan=plan,
        )
        if (first != second or context_after["details"] != context["details"]):
            raise OwnerAuthorizationError("recovery record or original V5 changed during read-only resume")
        _json({
            "status": "RECOVERY_AUTHORIZED", "operation": plan["operation"],
            "plan_sha256": plan["plan_sha256"], "subject_sha256": plan["subject_sha256"],
            "approval_scope_sha256": plan["approval_scope_sha256"],
            "owner_decision_comment_id": second.comment_id,
            "evidence_type": "PASES_USER_REVIEW_REWORK_RECOVERY_V1",
            "evidence_channel": "operator_reported_cli_v1",
            "decision": "RECOVERY_AUTHORIZED", "chat_signature": False,
            "phase": context_after["issue_phase"].value,
            "merge_authorized": False,
        })
        return 0
    if plan["operation"] == "USER_REVIEW_REWORK":
        if args.session is None or args.readiness is None or args.feedback_snapshot is None:
            raise OwnerAuthorizationError(
                "USER_REVIEW_REWORK resume requires --session, --readiness, and --feedback-snapshot"
            )
        session = read_review_session(args.session)
        readiness = read_readiness(args.readiness)
        owner_id, _author_id, verifier_id = _solo_owner_identity(
            _read_only_github(github), repository, plan["issue_number"],
            plan["pr_number"], plan["pr_head_sha40"],
        )
        minimal_context = {"session": session, "readiness": readiness, "verifier_id": verifier_id}
        first_decision = _read_user_review_rework_decision(
            _read_only_github(github), context=minimal_context, plan=plan,
        )
        context = _user_review_rework_context(
            args, repository, github, root, plan["issue_number"], expected_plan=plan,
            extra_decision=first_decision, allow_execution_phase=True,
        )
        second_decision = _read_user_review_rework_decision(
            _read_only_github(github), context=context, plan=plan,
        )
        if second_decision != first_decision:
            raise OwnerAuthorizationError("V5 decision changed during exact resume readback")
        _json({
            "status": "AUTHORIZED", "operation": plan["operation"],
            "plan_sha256": plan["plan_sha256"], "subject_sha256": plan["subject_sha256"],
            "approval_scope_sha256": plan["approval_scope_sha256"],
            "owner_decision_comment_id": second_decision.comment_id,
            "evidence_type": second_decision.evidence_type,
            "evidence_channel": second_decision.evidence_channel,
            "decision": "CHANGES_REQUESTED", "chat_signature": False,
        })
        return 0
    if plan["operation"] != "USER_REVIEW":
        merge_attempt_intent = None
        merge_attempt_path = None
        if plan["operation"] == "PR_MERGE":
            merge_attempt_path = _merge_attempt_path(root, plan["plan_sha256"])
            if merge_attempt_path.exists() or merge_attempt_path.is_symlink():
                if (merge_attempt_path.is_symlink() or not merge_attempt_path.is_file()
                        or not _path_components_without_symlinks(merge_attempt_path, root)):
                    raise OwnerAuthorizationError("merge attempt record is not a regular file")
                try:
                    raw_intent = merge_attempt_path.read_bytes()
                    merge_attempt_intent = json.loads(raw_intent.decode("utf-8", errors="strict"))
                    if raw_intent != _canonical(merge_attempt_intent) + b"\n":
                        raise OwnerAuthorizationError(
                            "merge attempt record is not in canonical byte form; no retry is permitted"
                        )
                except OwnerAuthorizationError:
                    raise
                except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                    raise OwnerAuthorizationError(
                        "merge attempt record is unreadable; no retry is permitted"
                    ) from exc
        result = resume_authorization(
            github, args.plan, merge_attempt_intent=merge_attempt_intent,
        )
        if (plan["operation"] in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}
                and result.get("status") == "AUTHORIZED"):
            if (plan["target_issue_number"] is None
                    or (repository.casefold() == "puchinya/ai-agent-workflow"
                        and plan["target_issue_number"] in {57, 63})
                    or result.get("evidence_type") != "PASES_OWNER_DECISION_V4"
                    or result.get("evidence_channel") != "operator_reported_cli_v1"):
                _json(result)
                return 0
            if plan["operation"] == "ADC_POINTER_REPAIR":
                path = getattr(args, "subject_file", None)
                if path is None or path.is_symlink() or not path.is_file():
                    raise OwnerAuthorizationError(
                        "ADC_POINTER_REPAIR resume requires the same regular --subject-file"
                    )
                result = _publish_owner_approved_ordinary_adc(
                    args, repository, github, plan, result, subject_bytes=path.read_bytes(), root=root,
                )
                _json(result)
                return 0
            try:
                current = verify_adc(github, plan["target_issue_number"]).pointer
            except ADCError as exc:
                if (plan["operation"] == "ADC_APPROVE"
                        and str(exc) == "Issue has no Agent Development Contract pointer"):
                    from .adc import PUBLISH_TXN_SENTINEL
                    comments = github.issue_comments(plan["target_issue_number"])
                    if not any(isinstance(row.get("body"), str) and row["body"].startswith(PUBLISH_TXN_SENTINEL)
                               for row in comments):
                        path = getattr(args, "subject_file", None)
                        if path is None or path.is_symlink() or not path.is_file():
                            raise OwnerAuthorizationError("ADC_APPROVE resume requires the same regular --subject-file")
                        result = _publish_owner_approved_ordinary_adc(
                            args, repository, github, plan, result, subject_bytes=path.read_bytes(), root=root,
                        )
                        _json(result)
                        return 0
                _json({**result, "status": "AUTHORIZED_PENDING_OPERATION",
                       "adc_readback": "UNAVAILABLE_OR_NOT_PUBLISHED", "reason": str(exc)})
                return 2
            if current.sha256 == plan["subject_sha256"] and current.state == "approved":
                _json({**result, "status": "PUBLISHED", "adc_comment_id": current.comment_id,
                       "adc_sha256": current.sha256, "state": current.state})
                return 0
            _json({**result, "status": "AUTHORIZED_PENDING_OPERATION",
                   "adc_readback": "CURRENT_POINTER_DIFFERS",
                   "current_adc_comment_id": current.comment_id,
                   "current_adc_sha256": current.sha256, "current_adc_state": current.state})
            return 2
        if (plan["operation"] == "PR_MERGE" and result.get("status") == "AUTHORIZED"
                and merge_attempt_intent is not None):
            try:
                result = {**result, "merge_attempt_intent": True,
                          "merge_readback": _merge_readback(github, plan)}
                result["merge_status"] = ("MERGED_AWAITING_ISSUE_CLOSE"
                                           if plan["details"].get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1"
                                           else "MERGED_AWAITING_ISSUE_COMPLETION"
                                           if _production_legacy_target(
                                               repository, plan["target_issue_number"]) == 63
                                           else "MERGED_READBACK")
            except OwnerAuthorizationError:
                current = github.pull_request(plan["pr_number"])
                result["merge_attempt_intent"] = True
                result["merge_status"] = ("MERGE_OUTCOME_UNKNOWN_NO_RETRY"
                                           if current.get("merged") is not True else "MERGE_READBACK_INVALID")
                result["merge_readback_error"] = "attempt intent exists; merge endpoint will not be retried"
        _json(result)
        return 0 if (result.get("status") == "AUTHORIZED"
                     and result.get("merge_status") not in {"MERGE_OUTCOME_UNKNOWN_NO_RETRY",
                                                             "MERGE_READBACK_INVALID"}) else 2
    if args.session is None or args.readiness is None:
        raise OwnerAuthorizationError("USER_REVIEW resume requires --session and --readiness")
    session = read_review_session(args.session)
    readiness = read_readiness(args.readiness)
    details = plan["details"]
    verification_subject = session.subject.verification_subject
    review_issue = plan["target_issue_number"] or 63
    if (session.sha256 != details["review_session_sha256"]
            or session.subject.readiness_sha256 != details["readiness_sha256"]
            or readiness.status != "PASS" or readiness.sha256 != details["readiness_sha256"]
            or verification_subject.repository != repository
            or verification_subject.issue_number != plan["issue_number"]
            or verification_subject.pr_number != plan["pr_number"]
            or verification_subject.pr_head_sha40 != details["pr_head_sha40"]
            or verification_subject.adc_sha256 != details["adc_sha256"]):
        raise OwnerAuthorizationError("User Review recovery session or Readiness differs from the plan")
    read_github = _read_only_github(github)
    owner_id, pr_author_id, verifier_id = _solo_owner_identity(
        read_github, repository, plan["issue_number"], plan["pr_number"],
        details["pr_head_sha40"], root=root,
    )
    if ("project_profile_sha256" in details and (
            details["project_profile_sha256"] != canonical_project_profile_sha256(
                (root / ".agent" / "project.json").read_bytes()
            )
            or details.get("verifier_user_id") != verifier_id)):
        raise OwnerAuthorizationError("User Review profile or independent verifier differs from the exact plan")
    approval = _read_user_review_relay_approval(
        read_github, session=session, readiness=readiness, owner_id=owner_id, verifier_id=verifier_id,
        feedback_sha256=details["feedback_sha256"], plan_sha256=plan["plan_sha256"],
        approval_scope_sha256=plan["approval_scope_sha256"],
    )
    if (approval is None or approval.evidence_type not in {
            "PASES_USER_REVIEW_DECISION_V2", "PASES_USER_REVIEW_DECISION_V3",
            "PASES_USER_REVIEW_DECISION_V4"}
            or approval.plan_sha256 != plan["plan_sha256"]):
        _json({"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
               "reasons": ["exact owner User Review carrier is missing or stale"]})
        return 2
    if (approval.evidence_type in {"PASES_USER_REVIEW_DECISION_V3", "PASES_USER_REVIEW_DECISION_V4"}
            and approval.approval_scope_sha256 != plan["approval_scope_sha256"]):
        _json({"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
               "reasons": ["exact owner User Review scope is missing or stale"]})
        return 2
    observed_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    baseline = _approved_review_snapshot(root, session, details["feedback_sha256"])
    fresh = _review_payload_from_github(read_github, session.subject, observed_at=observed_at,
                                        verify_participants=True, historical=baseline)
    prior_events = [event for event in fresh.events
                    if not (event.channel == "issue-comment" and event.event_id == str(approval.comment_id))]
    if (fresh.unresolved_thread_ids
            or feedback_digest(prior_events) != details["feedback_sha256"]
            or approval.feedback_sha256 != details["feedback_sha256"]
            or pr_author_id != owner_id):
        _json({"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
               "reasons": ["current feedback, threads, PR author, or carrier subject differs from the plan"]})
        return 2
    _json({"status": "AUTHORIZED", "operation": "USER_REVIEW",
           "plan_sha256": plan["plan_sha256"], "subject_sha256": plan["subject_sha256"],
           "owner_decision_comment_id": approval.comment_id,
           "evidence_type": approval.evidence_type,
           "evidence_channel": approval.evidence_channel,
           "approval_scope_sha256": approval.approval_scope_sha256,
           "chat_signature": False})
    return 0


def _verify_activation_plan_checkpoint(root: Path, repository: str, plan: dict[str, Any]) -> None:
    binding = plan.get("activation_binding")
    if binding is None:
        return
    issue_number = plan.get("activation_issue_number")
    checkpoint = read_activation_checkpoint(activation_checkpoint_path(root, issue_number))
    checks = tuple(sorted((row.get("context"), row.get("integration_id"))
                          for row in plan.get("required_checks", []) if isinstance(row, dict)))
    if (checkpoint.repository.casefold() != repository.casefold()
            or checkpoint.repository_id != plan.get("repository_id")
            or checkpoint.owner_id != plan.get("owner_id")
            or checkpoint.activation_issue_number != issue_number
            or checkpoint.adc_comment_id != binding.get("adc_comment_id")
            or checkpoint.adc_sha256 != binding.get("adc_sha256")
            or checkpoint.default_branch_sha40 != binding.get("base_sha40")
            or checkpoint.predecessor_record_id != binding.get("predecessor_record_id")
            or checkpoint.setup_branch != binding.get("setup_branch")
            or checkpoint.setup_commit_sha40 != binding.get("setup_commit_sha40")
            or checkpoint.profile_sha256 != plan.get("profile_sha256")
            or checkpoint.plan_sha256 != plan.get("plan_sha256")
            or tuple(sorted(checkpoint.required_checks)) != checks
            or checkpoint.stage not in {"POLICY_PLAN", "AWAIT_OWNER_POLICY_DECISION", "APPLY_AND_READBACK"}):
        raise CLIError("Activation Ruleset plan is stale or does not match the current resumable checkpoint")


def _verify_ruleset_noop(github: GitHub, plan: dict[str, Any]) -> dict[str, Any]:
    checks = tuple((row["context"], row["integration_id"]) for row in plan["required_checks"])
    first = read_verified_managed_policy(
        github, plan["default_branch"], checks, plan["profile_review_mode"], plan["activation_issue_number"],
    )
    second = read_verified_managed_policy(
        github, plan["default_branch"], checks, plan["profile_review_mode"], plan["activation_issue_number"],
    )
    if (first != second or first["ruleset_id"] != plan["existing_ruleset_id"]
            or first["applied_record_id"] != plan["predecessor_comment_id"]
            or first["ruleset_body_sha256"] != plan["existing_ruleset_sha256"]
            or not isinstance(plan.get("policy_proof"), dict)
            or first["policy"].as_dict() != plan["policy_proof"]):
        raise CLIError("no-op Ruleset plan changed or lacks matching ownership/effective-policy evidence")
    return first


def _production_legacy_target(repository: Any, issue_number: Any) -> int | None:
    """Return 57/63 only for the production Issues that own those legacy routes."""
    if (isinstance(repository, str) and repository.casefold() == "puchinya/ai-agent-workflow"
            and issue_number in {57, 63}):
        return issue_number
    return None


@verified_reads
def _require_consumer_solo_owner_activation(github: ReadOnlyGitHub, issue_number: int) -> None:
    """Require the Issue's pinned Activation to have selected solo_owner."""
    from .phase_evidence import PhaseEvidenceError, _check_activation
    try:
        _check_activation(github, issue_number)
        _comment_id, pinned, _body = read_gate_selection(github, issue_number)
        history = read_consumer_activation_history(
            github, github.repo, pinned.activation_issue_number,
            through_record_id=pinned.activation_comment_id,
        )
    except (PhaseEvidenceError, GatePolicyError, ConsumerActivationError, GitHubError) as exc:
        raise CLIError(f"solo_owner consumer Activation is not verified: {exc}") from exc
    record = next((item for item, comment_id in history if comment_id == pinned.activation_comment_id), None)
    if record is None or record.review_mode != "solo_owner":
        raise CLIError("solo_owner consumer Activation did not select solo_owner review")


def _solo_owner_identity(github: ReadOnlyGitHub, repository: str, issue_number: int,
                         pr_number: int, expected_head_sha40: str, *,
                         root: Path | None = None) -> tuple[int, int, int]:
    """Read current solo-owner identity from a generic Issue/PR subject."""
    if type(github) is not ReadOnlyGitHub:
        raise CLIError("User Review verifier must use the dedicated read-only GitHub client")
    try:
        github.verify_read_only_scope()
    except GitHubError as exc:
        raise CLIError("User Review read-only verifier route is not positively verified") from exc
    github = shared_read_client(github)
    production = isinstance(repository, str) and repository.casefold() == "puchinya/ai-agent-workflow"
    if (not isinstance(repository, str) or github.repo.casefold() != repository.casefold()
            or type(issue_number) is not int or issue_number < 1 or production and issue_number == 57
            or type(pr_number) is not int or pr_number < 1
            or not isinstance(expected_head_sha40, str)
            or re.fullmatch(r"[0-9a-f]{40}", expected_head_sha40) is None):
        raise CLIError("solo_owner Issue, PR or HEAD identity is malformed")
    if not production or issue_number != 63:
        from .phase_evidence import BOOTSTRAP_ISSUES
        issue = github.issue(issue_number)
        if (production and issue_number in BOOTSTRAP_ISSUES
                or not isinstance(issue, dict) or issue.get("number") != issue_number
                or issue.get("state") != "open" or issue.get("pull_request") is not None
                or issue.get("repository_url") != f"https://api.github.com/repos/{repository}"
                or resolve_issue_kind(issue) not in {IssueKind.SINGLE, IssueKind.CHILD}):
            raise CLIError("solo_owner User Review requires an open ordinary single or child Issue")
    metadata = github.repository_metadata()
    owner = metadata.get("owner") if isinstance(metadata, dict) else None
    name = metadata.get("full_name") if isinstance(metadata, dict) else None
    owner_id = owner.get("id") if isinstance(owner, dict) else None
    if (not isinstance(name, str) or name.casefold() != repository.casefold()
            or not isinstance(owner, dict) or owner.get("type") != "User"
            or type(owner_id) is not int or owner_id < 1):
        raise CLIError("solo_owner requires verified user-owned repository metadata")
    if production and (metadata.get("id") != _TRUSTED_REPOSITORY_ID or owner_id != _TRUSTED_OWNER_ID):
        raise CLIError("solo_owner production repository differs from its pinned identity")
    if not production:
        _require_consumer_solo_owner_activation(github, issue_number)
    pr = github.pull_request(pr_number)
    head = pr.get("head") if isinstance(pr, dict) else None
    author = pr.get("user") if isinstance(pr, dict) else None
    if (not isinstance(head, dict) or head.get("sha") != expected_head_sha40
            or not isinstance(author, dict) or author.get("type") != "User"
            or author.get("id") != owner_id):
        raise CLIError("solo_owner requires a current PR HEAD authored by its repository owner")
    if root is not None:
        root = Path(root)
        profile_path = root / ".agent" / "project.json"
        if (root.is_symlink() or not root.is_dir() or path_has_symlink(profile_path, root=root)
                or not profile_path.is_file()):
            raise CLIError("solo_owner project profile must be a regular file in the repository root")
        try:
            canonical_project_profile_sha256(profile_path.read_bytes())
            profile = load_profile(root)
        except (OSError, ProfileError) as exc:
            raise CLIError(f"solo_owner project profile is invalid: {exc}") from exc
        if profile.final_delivery_review_mode != "solo_owner":
            raise CLIError("solo_owner project profile does not enable solo_owner")
        try:
            current_adc = verify_adc(github, issue_number)
        except (ADCError, GitHubError) as exc:
            raise CLIError(f"solo_owner current ADC readback failed: {exc}") from exc
        if current_adc.pointer.state != "approved":
            raise CLIError("solo_owner requires the current approved ADC")
        issue = github.issue(issue_number)
        labels = issue.get("labels") if isinstance(issue, dict) else None
        names = [row.get("name") for row in labels] if isinstance(labels, list) else []
        if (not isinstance(issue, dict) or issue.get("number") != issue_number
                or issue.get("state") != "open" or issue.get("pull_request") is not None
                or issue.get("repository_url") != f"https://api.github.com/repos/{repository}"
                or not isinstance(labels, list) or not names
                or any(not isinstance(item, str) for item in names)
                or len(names) != len(set(names))
                or len([item for item in names if item.startswith("phase:")]) != 1
                or not any(item in {"phase:verification", "phase:user-review"} for item in names)):
            raise CLIError("solo_owner Issue identity or review phase is invalid")
        if resolve_issue_kind(issue) not in {IssueKind.SINGLE, IssueKind.CHILD}:
            raise CLIError("solo_owner Issue kind changed during the identity check")
        base = pr.get("base") if isinstance(pr, dict) else None
        head_repo = head.get("repo")
        base_repo = base.get("repo") if isinstance(base, dict) else None
        if (pr.get("number") != pr_number or pr.get("state") != "open"
                or pr.get("draft") is not False or pr.get("merged_at") is not None
                or pr.get("merged") is True or not isinstance(base, dict)
                or not isinstance(head_repo, dict) or head_repo.get("id") != metadata.get("id")
                or not isinstance(base_repo, dict) or base_repo.get("id") != metadata.get("id")):
            raise CLIError("solo_owner requires the exact current open same-repository PR")
        if parse_issue_association(pr.get("body"), issue_number) not in {"auto_close", "deferred_close"}:
            raise CLIError("solo_owner PR does not explicitly associate its Issue")
    verifier = github.authenticated_user()
    verifier_id = verifier.get("id") if isinstance(verifier, dict) else None
    if type(verifier_id) is not int or verifier_id < 1:
        raise CLIError("read-only GitHub verifier principal is unavailable")
    return owner_id, author["id"], verifier_id


def _read_user_review_relay_approval(
    github: ReadOnlyGitHub, *, session: UserReviewSession, readiness: Any,
    owner_id: int, verifier_id: int, feedback_sha256: str | None = None,
    plan_sha256: str | None = None, approval_scope_sha256: str | None = None,
    through_comment_id: int | None = None,
) -> UserReviewRelayApproval | None:
    """Read all dedicated carriers as complete direct/list/direct evidence."""
    if type(github) is not ReadOnlyGitHub:
        raise UserReviewRelayError("User Review carrier verification requires the dedicated read-only GitHub client")
    try:
        github.verify_read_only_scope()
    except GitHubError as exc:
        raise UserReviewRelayError("User Review carrier reads lack a verified read-only GitHub route") from exc
    github = shared_read_client(github)
    subject = session.subject.verification_subject

    history = _read_user_review_history(github, subject.issue_number, owner_id)
    _history_rows(history, subject.repository, subject.issue_number, subject.pr_number, owner_id)
    listed = history.listed_comments
    listed_ids = tuple(row["id"] for row in listed if has_user_review_decision_marker(row.get("body")))
    direct_before, direct_after = history.direct_before, history.direct_after
    if through_comment_id is not None and (
            type(through_comment_id) is not int or through_comment_id not in listed_ids):
        raise UserReviewRelayError("historical User Review carrier prefix is missing or malformed")
    selected_ids = (tuple(comment_id for comment_id in listed_ids if comment_id <= through_comment_id)
                    if through_comment_id is not None else listed_ids)
    if through_comment_id is not None and (not selected_ids or selected_ids[-1] != through_comment_id):
        raise UserReviewRelayError("historical User Review carrier prefix is incomplete")
    if not selected_ids:
        return None
    selected_set = set(selected_ids)
    selected_comments = tuple(row for row in listed
                              if isinstance(row, dict) and row.get("id") in selected_set)
    approval = verify_user_review_decision_history(
        UserReviewDecisionHistory(
            selected_comments,
            {comment_id: direct_before[comment_id] for comment_id in selected_ids},
            {comment_id: direct_after[comment_id] for comment_id in selected_ids}, True,
        ),
        repository=subject.repository, issue_number=subject.issue_number,
        pr_number=subject.pr_number, repository_owner_user_id=owner_id,
        authenticated_verifier_user_id=verifier_id, session=session,
        readiness_sha256=session.subject.readiness_sha256,
        adc_sha256=subject.adc_sha256, pr_head_sha40=subject.pr_head_sha40,
        feedback_sha256=feedback_sha256, plan_sha256=plan_sha256,
        approval_scope_sha256=approval_scope_sha256,
    )
    if readiness.status != "PASS" or readiness.sha256 != session.subject.readiness_sha256:
        raise UserReviewRelayError("typed carrier was read for stale Review Readiness")
    if through_comment_id is not None and (
            approval is None or approval.comment_id != through_comment_id):
        raise UserReviewRelayError("historical User Review carrier does not end at the exact plan predecessor")
    return approval


def _read_user_review_rework_decision(
    github: ReadOnlyGitHub, *, context: dict[str, Any], plan: dict[str, Any],
) -> UserReviewRelayChangeRequest:
    """Read the exact V5 carrier through complete direct/list/direct history."""
    if type(github) is not ReadOnlyGitHub:
        raise UserReviewRelayError("V5 verification requires the dedicated read-only GitHub client")
    github.verify_read_only_scope()
    issue_number = plan["issue_number"]
    history = _read_user_review_history(github, issue_number, plan["owner_id"])
    return verify_user_review_rework_history(
        history, repository=plan["repository"], owner_id=plan["owner_id"],
        verifier_id=context["verifier_id"], session=context["session"],
        readiness=context["readiness"], plan=plan,
    )


def _read_user_review_rework_recovery_decision(
    github: ReadOnlyGitHub, *, context: dict[str, Any], plan: dict[str, Any],
) -> Any:
    """Read the dedicated recovery carrier through complete direct/list/direct history."""
    if type(github) is not ReadOnlyGitHub:
        raise UserReviewRelayError("recovery verification requires the dedicated read-only GitHub client")
    github.verify_read_only_scope()
    issue_number = plan["issue_number"]
    history = _read_user_review_history(github, issue_number, plan["owner_id"])
    record = verify_user_review_rework_recovery_history(
        history, plan=plan, original_plan=context["original_plan"],
        session=context["session"], readiness=context["readiness"],
        verifier_id=context["verifier_id"], original_v5=context["original_v5"],
    )
    if record is None:
        raise UserReviewRelayError("exact recovery carrier is missing")
    return record


def _same_snapshot_payload(left: FeedbackSnapshot, right: FeedbackSnapshot) -> bool:
    """Compare the complete persisted payload while retaining its observation time."""
    if left.subject != right.subject or left.events != right.events or left.unresolved_thread_ids != right.unresolved_thread_ids:
        return False
    normalized = replace(right, observed_at=left.observed_at).validate()
    return normalized.sha256 == left.sha256


def _review_phase_transition(github: GitHub, issue_number: int, kind: IssueKind,
                             result: UserReviewResult, operation: str) -> None:
    issue = github.issue(issue_number)
    actual_kind, phase, attention = _issue_kind_phase(issue, issue_number)
    if actual_kind is not kind:
        raise CLIError("User Review phase update Issue kind differs from the requested kind")
    label_rows = issue.get("labels")
    labels = [row["name"] for row in label_rows]
    attention = parse_attention_labels(labels)
    if result.next_phase == "execution" and phase is Phase.USER_REVIEW:
        next_state = advance(PhaseState(issue_number, kind, phase, attention), Phase.EXECUTION,
                             changes_requested=True)
    elif result.next_phase == "requirements" and phase is Phase.USER_REVIEW:
        next_state = advance(PhaseState(issue_number, kind, phase, attention), Phase.REQUIREMENTS,
                             new_requirements=True)
    elif operation in {"start", "sync"} and phase is Phase.VERIFICATION:
        next_state = advance(PhaseState(issue_number, kind, phase, attention), Phase.USER_REVIEW,
                             readiness_passed=True)
    elif operation in {"start", "sync"} and phase is Phase.USER_REVIEW and not attention:
        return
    else:
        if operation in {"start", "sync"}:
            raise CLIError(f"User Review cannot enter from Issue phase {phase.value}")
        return
    current = github.issue(issue_number)
    current_labels = current.get("labels") if isinstance(current, dict) else None
    try:
        current_kind, current_phase, current_attention = _issue_kind_phase(current, issue_number)
    except CLIError as exc:
        raise CLIError("Issue kind/phase/attention changed during User Review; refusing a stale update") from exc
    if (current.get("state") != "open" or current.get("number") != issue_number
            or not isinstance(current_labels, list)
            or [row.get("name") for row in current_labels if isinstance(row, dict)] != labels
            or (current_kind, current_phase, current_attention) != (kind, phase, attention)):
        raise CLIError("Issue kind/phase/attention labels changed during User Review; refusing a stale update")
    kept = [label for label in labels if not label.startswith(("phase:", "attention:"))]
    kept.append(f"phase:{next_state.phase.value}")
    kept.extend(f"attention:{item.value}" for item in sorted(next_state.attention, key=lambda x: x.value))

    def verify_phase_readback(readback: Any) -> bool:
        if not isinstance(readback, dict) or readback.get("state") != "open":
            return False
        rows = readback.get("labels")
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            return False
        names = [row.get("name") for row in rows]
        if any(not isinstance(name, str) for name in names):
            return False
        try:
            readback_kind, readback_phase, readback_attention = _issue_kind_phase(readback, issue_number)
        except CLIError:
            return False
        return ((readback_kind, readback_phase, readback_attention)
                == (kind, next_state.phase, next_state.attention)
                and set(names) == set(kept))

    try:
        github.replace_issue_labels(issue_number, kept)
    except GitHubError as write_error:
        try:
            readback = github.issue(issue_number)
        except GitHubError as read_error:
            raise CLIError("User Review phase label write response was lost and exact label readback failed") from read_error
        if verify_phase_readback(readback):
            return
        raise CLIError("User Review phase label write response was lost; exact intended labels were not confirmed") from write_error
    readback = github.issue(issue_number)
    if not verify_phase_readback(readback):
        raise CLIError("GitHub did not confirm the exact requested User Review phase and attention labels")


def _user_review_rework_run(
    args: argparse.Namespace, repository: str, root: Path, broker: GitHub,
) -> int:
    try:
        if args.verb not in {"sync", "status"}:
            raise CLIError("V5 USER_REVIEW_REWORK is available only to user-review sync/status")
        if args.rework_plan is None:
            raise CLIError("USER_REVIEW_REWORK requires its exact authorization plan")
        owner_plan = read_authorization_plan(args.rework_plan)
        if (owner_plan["operation"] != "USER_REVIEW_REWORK"
                or owner_plan["issue_number"] != args.issue
                or owner_plan["pr_number"] != args.pr
                or owner_plan["pr_head_sha40"] != args.head):
            raise CLIError("USER_REVIEW_REWORK plan does not match the requested historical review subject")
        if args.session is None or args.feedback_snapshot is None:
            raise CLIError("USER_REVIEW_REWORK requires --session and --feedback-snapshot")
        verification_plan = read_plan(args.plan.read_bytes())
        session = read_review_session(args.session)
        readiness = read_readiness(args.readiness)
        verification_subject = session.subject.verification_subject
        if (verification_plan.repository != repository or verification_plan.issue_number != args.issue
                or verification_plan.adc_comment_id != verification_subject.adc_comment_id
                or verification_plan.adc_sha256 != verification_subject.adc_sha256
                or verification_plan.sha256 != verification_subject.plan_sha256):
            raise CLIError("historical Verification Plan differs from the immutable rework session")

        readonly = _read_only_github(broker)
        owner_id, pr_author_id, verifier_id = _solo_owner_identity(
            readonly, repository, args.issue, args.pr, args.head,
        )
        minimal_context = {"session": session, "readiness": readiness, "verifier_id": verifier_id}
        first_decision = _read_user_review_rework_decision(
            readonly, context=minimal_context, plan=owner_plan,
        )
        context = _user_review_rework_context(
            args, repository, broker, root, args.issue, expected_plan=owner_plan,
            extra_decision=first_decision, allow_execution_phase=True,
        )
        second_decision = _read_user_review_rework_decision(
            _read_only_github(broker), context=context, plan=owner_plan,
        )
        second_context = _user_review_rework_context(
            args, repository, broker, root, args.issue, expected_plan=owner_plan,
            extra_decision=second_decision, allow_execution_phase=True,
        )
        if (second_decision != first_decision or context["details"] != second_context["details"]
                or context["snapshot"].events != second_context["snapshot"].events
                or context["snapshot"].unresolved_thread_ids != second_context["snapshot"].unresolved_thread_ids):
            raise CLIError("V5 decision, feedback, ADC, source, or phase changed during rework readback")
        issue_row = broker.issue(args.issue)
        issue_kind, issue_phase, issue_attention = _issue_kind_phase(issue_row, args.issue)
        if (issue_phase not in {Phase.USER_REVIEW, Phase.EXECUTION} or issue_attention
                or issue_kind not in {IssueKind.SINGLE, IssueKind.CHILD}):
            raise CLIError("V5 rework decision is stale for the current Issue phase")
        result = evaluate_user_review(
            session, readiness, args.head, context["snapshot"],
            review_mode="solo_owner", pr_author_user_id=pr_author_id,
            repository_owner_user_id=owner_id, authenticated_verifier_user_id=verifier_id,
            allowed_human_user_ids=(owner_id,), relay_approval=second_decision,
            previous_feedback_sha256=owner_plan["details"]["feedback_sha256"],
            all_feedback_surfaces_read=True,
            new_scope_requested=bool(getattr(args, "new_scope", False)),
        )
        if (result.status == "CHANGES_REQUESTED"
                and (result.selected_change_request_evidence is None
                     or result.selected_change_request_evidence.get("plan_sha256") != owner_plan["plan_sha256"])):
            raise CLIError("User Review result did not select the exact V5 plan evidence")
        snapshot = context["snapshot"]
        snapshot_path = feedback_snapshot_path(root, snapshot)
        record_path = _review_record_path(root, args.issue, session.subject, result, snapshot.sha256)
        if args.verb == "sync":
            write_feedback_snapshot(snapshot_path, snapshot)
            saved_snapshot = read_feedback_snapshot(snapshot_path)
            if saved_snapshot != snapshot or saved_snapshot.sha256 != snapshot.sha256:
                raise UserReviewError("persisted V5 feedback snapshot changed on readback")
            result_schema = ("PASES_USER_REVIEW_RESULT_V2"
                             if result.selected_change_request_evidence is not None
                             else "PASES_USER_REVIEW_RESULT_V1")
            record = {"result": result.as_dict(), "result_sha256": result.sha256,
                      "schema": result_schema, "snapshot_sha256": snapshot.sha256,
                      "subject": session.subject.as_dict()}
            _write_immutable(record_path, _canonical(record) + b"\n", root=root)
            saved_subject, saved_result, saved_snapshot_sha256 = _read_review_record(record_path)
            if (saved_subject != session.subject or saved_result != result
                    or saved_snapshot_sha256 != snapshot.sha256):
                raise UserReviewError("persisted V5 User Review record differs from its exact re-evaluation")
            if result.status == "CHANGES_REQUESTED" and issue_phase is Phase.USER_REVIEW:
                _review_phase_transition(broker, args.issue, issue_kind, result, "sync")
            if result.status == "CHANGES_REQUESTED":
                final_issue = broker.issue(args.issue)
                _kind, final_phase, final_attention = _issue_kind_phase(final_issue, args.issue)
                if final_issue.get("state") != "open" or final_phase is not Phase.EXECUTION or final_attention:
                    raise CLIError("V5 phase transition did not read back as phase:execution")
        _json({
            "status": result.status, "subject": result.subject.as_dict(),
            "subject_sha256": result.subject.sha256, "result_sha256": result.sha256,
            "feedback_sha256": result.feedback_sha256, "next_phase": result.next_phase,
            "selected_approval_event": result.selected_approval_event,
            "selected_approval_evidence": result.selected_approval_evidence,
            "selected_change_request_evidence": result.selected_change_request_evidence,
            "unresolved_thread_ids": list(result.unresolved_thread_ids),
            "reasons": list(result.reasons),
            "evidence_refs": [str(args.session), str(snapshot_path), str(record_path),
                              str(args.rework_plan), f"pull/{args.pr}", f"issue/{args.issue}"],
        })
        return 0 if result.status == "CHANGES_REQUESTED" else 2
    except (ADCError, PlanError, EvidenceError, ReadinessError, UserReviewError,
            UserReviewRelayError, OwnerAuthorizationError, PhaseError, GitHubError,
            CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


def _user_review_rework_recovery_run(
    args: argparse.Namespace, repository: str, root: Path, broker: GitHub,
) -> int:
    try:
        if args.verb not in {"sync", "status"}:
            raise CLIError("USER_REVIEW_REWORK_RECOVERY is available only to user-review sync/status")
        if getattr(args, "new_scope", False):
            raise CLIError("recovery cannot authorize new scope")
        if args.recovery_plan is None or args.original_rework_plan is None:
            raise CLIError("recovery requires its exact plan and original USER_REVIEW_REWORK plan")
        if getattr(args, "rework_plan", None) is not None:
            raise CLIError("V5 rework and recovery plans cannot be combined")
        plan = read_authorization_plan(args.recovery_plan)
        if (plan["operation"] != "USER_REVIEW_REWORK_RECOVERY"
                or plan["issue_number"] != args.issue or plan["pr_number"] != args.pr
                or plan["pr_head_sha40"] != args.head):
            raise CLIError("recovery plan does not match the requested historical User Review subject")
        if args.session is None or args.feedback_snapshot is None:
            raise CLIError("recovery requires --session and --feedback-snapshot")
        verification_plan = read_plan(args.plan.read_bytes())
        session = read_review_session(args.session)
        readiness = read_readiness(args.readiness)
        verification_subject = session.subject.verification_subject
        if (verification_plan.repository != repository or verification_plan.issue_number != args.issue
                or verification_plan.adc_comment_id != verification_subject.adc_comment_id
                or verification_plan.adc_sha256 != verification_subject.adc_sha256
                or verification_plan.sha256 != verification_subject.plan_sha256):
            raise CLIError("historical Verification Plan differs from the immutable recovery session")

        context = _user_review_rework_recovery_context(
            args, repository, broker, root, expected_plan=plan, allow_execution_phase=True,
        )
        first = _read_user_review_rework_recovery_decision(
            _read_only_github(broker), context=context, plan=plan,
        )
        context = _user_review_rework_recovery_context(
            args, repository, broker, root, expected_plan=plan, allow_execution_phase=True,
            recovery_comment_id=first.comment_id,
        )
        second = _read_user_review_rework_recovery_decision(
            _read_only_github(broker), context=context, plan=plan,
        )
        if first != second:
            raise CLIError("recovery decision changed during complete readback")
        final_context = _user_review_rework_recovery_context(
            args, repository, broker, root, expected_plan=plan, allow_execution_phase=True,
            recovery_comment_id=second.comment_id,
        )
        if (final_context["details"] != context["details"]
                or final_context["snapshot"].events != context["snapshot"].events
                or final_context["snapshot"].unresolved_thread_ids != context["snapshot"].unresolved_thread_ids):
            raise CLIError("recovery feedback, V5, ADC, source, or Phase changed during re-evaluation")
        issue_kind, issue_phase = final_context["issue_kind"], final_context["issue_phase"]
        result = _evaluate_typed_rework_review(
            session, readiness, args.head, final_context["snapshot"],
            review_mode="solo_owner", pr_author_user_id=final_context["pr_author_user_id"],
            repository_owner_user_id=final_context["owner_id"],
            authenticated_verifier_user_id=final_context["verifier_id"],
            allowed_human_user_ids=(final_context["owner_id"],),
            change_request=final_context["original_v5"],
            previous_feedback_sha256=final_context["original_plan"]["details"]["feedback_sha256"],
            all_feedback_surfaces_read=True,
            new_scope_requested=False,
            separately_bound_feedback_events=final_context["separately_bound_feedback_events"],
        )
        if (result.status != "CHANGES_REQUESTED"
                or result.selected_change_request_evidence is None
                or result.selected_change_request_evidence.get("plan_sha256")
                   != final_context["original_plan"]["plan_sha256"]
                or result.selected_change_request_evidence.get("comment_id")
                   != final_context["original_v5"].comment_id):
            raise CLIError("recovery evaluation did not select the exact original V5 CHANGES_REQUESTED")

        snapshot = final_context["snapshot"]
        snapshot_path = feedback_snapshot_path(root, snapshot)
        record_path = _review_record_path(root, args.issue, session.subject, result, snapshot.sha256)
        if args.verb == "sync":
            write_feedback_snapshot(snapshot_path, snapshot)
            saved_snapshot = read_feedback_snapshot(snapshot_path)
            if saved_snapshot != snapshot or saved_snapshot.sha256 != snapshot.sha256:
                raise UserReviewError("persisted recovery feedback snapshot changed on readback")
            record = {"result": result.as_dict(), "result_sha256": result.sha256,
                      "schema": "PASES_USER_REVIEW_RESULT_V2", "snapshot_sha256": snapshot.sha256,
                      "subject": session.subject.as_dict()}
            _write_immutable(record_path, _canonical(record) + b"\n", root=root)
            saved_subject, saved_result, saved_snapshot_sha256 = _read_review_record(record_path)
            if (saved_subject != session.subject or saved_result != result
                    or saved_snapshot_sha256 != snapshot.sha256):
                raise UserReviewError("persisted recovery User Review record differs from its exact re-evaluation")
            if issue_phase is Phase.USER_REVIEW:
                _review_phase_transition(broker, args.issue, issue_kind, result, "sync")
            final_issue = broker.issue(args.issue)
            _kind, final_phase, final_attention = _issue_kind_phase(final_issue, args.issue)
            if (final_issue.get("state") != "open" or final_phase is not Phase.EXECUTION
                    or final_attention):
                raise CLIError("recovery Phase transition did not read back as phase:execution")
        _json({
            "status": result.status, "operation": "USER_REVIEW_REWORK_RECOVERY",
            "subject": result.subject.as_dict(), "subject_sha256": result.subject.sha256,
            "result_sha256": result.sha256, "feedback_sha256": result.feedback_sha256,
            "next_phase": result.next_phase,
            "selected_approval_event": result.selected_approval_event,
            "selected_approval_evidence": result.selected_approval_evidence,
            "selected_change_request_evidence": result.selected_change_request_evidence,
            "recovery_comment_id": second.comment_id,
            "unresolved_thread_ids": list(result.unresolved_thread_ids),
            "reasons": list(result.reasons),
            "evidence_refs": [str(args.session), str(snapshot_path), str(record_path),
                              str(args.recovery_plan), str(args.original_rework_plan),
                              f"pull/{args.pr}", f"issue/{args.issue}"],
            "merge_authorized": False,
        })
        return 0
    except (ADCError, PlanError, EvidenceError, ReadinessError, UserReviewError,
            UserReviewRelayError, OwnerAuthorizationError, PhaseError, GitHubError,
            CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


def _user_review_run(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    try:
        if getattr(args, "recovery_plan", None) is not None:
            return _user_review_rework_recovery_run(args, repository, root, github)
        if getattr(args, "rework_plan", None) is not None:
            return _user_review_rework_run(args, repository, root, github)
        broker = github
        reader = _read_only_github(github)
        # Every read ends, and is confirmed, before evidence is saved or a phase label changes.
        with get_only_read_pass(reader, check="cli.user_review_run", issue_number=args.issue) as shared:
            user_review_subject, session_path, snapshot, result, issue_kind = _user_review_evaluation(
                args, repository, root, shared, reader,
            )
        if args.verb != "status":
            snapshot_path = feedback_snapshot_path(root, snapshot)
            write_feedback_snapshot(snapshot_path, snapshot)
            saved_snapshot = read_feedback_snapshot(snapshot_path)
            if saved_snapshot != snapshot or saved_snapshot.sha256 != snapshot.sha256:
                raise UserReviewError("persisted full User Review feedback snapshot changed on readback")
            result_schema = ("PASES_USER_REVIEW_RESULT_V2"
                             if (result.selected_approval_evidence is not None
                                 or result.selected_change_request_evidence is not None)
                             else "PASES_USER_REVIEW_RESULT_V1")
            record = {"result": result.as_dict(), "result_sha256": result.sha256,
                      "schema": result_schema, "snapshot_sha256": snapshot.sha256,
                      "subject": user_review_subject.as_dict()}
            record_path = _review_record_path(root, args.issue, user_review_subject, result, snapshot.sha256)
            _write_immutable(record_path, _canonical(record) + b"\n", root=root)
            saved_subject, saved_result, saved_snapshot_sha256 = _read_review_record(record_path)
            if (saved_subject != user_review_subject or saved_result != result
                    or saved_snapshot_sha256 != snapshot.sha256):
                raise UserReviewError("persisted User Review result differs from its typed evaluation")
            if args.verb in {"start", "sync"}:
                _review_phase_transition(broker, args.issue, issue_kind, result, args.verb)
        else:
            snapshot_path = feedback_snapshot_path(root, snapshot)
            record_path = _review_record_path(root, args.issue, user_review_subject, result, snapshot.sha256)
        _json({"status": result.status, "subject": user_review_subject.as_dict(),
               "subject_sha256": user_review_subject.sha256, "result_sha256": result.sha256,
               "feedback_sha256": result.feedback_sha256, "next_phase": result.next_phase,
               "selected_approval_event": result.selected_approval_event,
               "selected_approval_evidence": result.selected_approval_evidence,
           "selected_change_request_evidence": result.selected_change_request_evidence,
               "unresolved_thread_ids": list(result.unresolved_thread_ids),
               "reasons": list(result.reasons),
               **({"comment_notice": COMMENT_NOTICE} if args.verb == "start" else {}),
               "evidence_refs": [str(session_path), str(snapshot_path), str(record_path),
                                 f"pull/{args.pr}", f"issue/{args.issue}"]})
        return 0 if result.status in {"APPROVED", "CHANGES_REQUESTED"} else 2
    except Exception as exc:
        # A damaged local record can raise any error type. The stopped command must still report its state.
        return _user_review_blocked(args, repository, exc)


def _stop_reason(exc: Exception) -> str:
    """Name the type of an error that no reader or command raises on purpose, such as one of a damaged record."""
    expected = isinstance(exc, (RuntimeError, OSError, ValueError)) and not isinstance(exc, RecursionError)
    return str(exc) if expected else f"unexpected {type(exc).__name__}: {exc}"


def _user_review_blocked(args: argparse.Namespace, repository: str | None, exc: Exception) -> int:
    """Report a stopped command, with the comment notice when a start stopped after its review began."""
    started = args.verb == "start" and _user_review_session_saved(args, repository)
    return _blocked_result((_stop_reason(exc),), comment_notice=COMMENT_NOTICE if started else None,
                           record_problem=exc.details if isinstance(exc, RecordError) else None)


def _user_review_session_saved(args: argparse.Namespace, repository: str | None) -> bool:
    """Tell from local files alone whether the review of the requested Readiness has begun.

    A start can stop at any point, also before it reaches a session that an earlier start saved, and before
    it knows the repository (``None``). The Readiness then names the repository.
    """
    try:
        root = _runtime_root(args)
        if str(args.readiness) == FOUND:
            # The search stopped, so the requested Readiness is unknown. Any begun review of the Issue counts.
            return any((root / ".p_ases/user-review" / str(args.issue)).glob("*/session.json"))
        readiness = read_readiness(args.readiness)
        subject = readiness.subject
        if ((subject.repository.casefold(), subject.issue_number, subject.pr_number, subject.pr_head_sha40)
                != ((repository or subject.repository).casefold(), args.issue, args.pr, args.head)):
            return False
        return review_session_path(root, UserReviewSubject(subject, readiness.sha256)).is_file()
    except (ReadinessError, EvidenceError, UserReviewError, CLIError, OSError, ValueError):
        return False


def _user_review_evaluation(
    args: argparse.Namespace, repository: str, root: Path, github: Any, reader: ReadOnlyGitHub,
) -> tuple[UserReviewSubject, Path, FeedbackSnapshot, UserReviewResult, IssueKind]:
    """Read and evaluate one exact User Review twice; ``reader`` is the required GET-only client."""
    issue_row, verified_adc = _approved_issue_adc(github, args.issue, repository)
    issue_kind, issue_phase, issue_attention = _issue_kind_phase(issue_row, args.issue)
    requested_kind = getattr(args, "kind", None)
    if requested_kind is not None and issue_kind is not IssueKind(requested_kind):
        raise CLIError("User Review --kind differs from the Issue kind")
    if issue_kind not in {IssueKind.SINGLE, IssueKind.CHILD}:
        raise CLIError("ordinary User Review requires a single or child Issue")
    if issue_attention:
        raise CLIError(
            "User Review cannot start while Issue has an attention:* state; "
            "clear attention through the existing attention workflow before continuing"
        )
    if issue_phase not in {Phase.VERIFICATION, Phase.USER_REVIEW}:
        raise CLIError(f"User Review cannot start while Issue phase is {issue_phase.value}")
    plan, _reqs, _oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified_adc)
    pr = github.pull_request(args.pr)
    head = pr.get("head") if isinstance(pr, dict) else None
    head_sha = head.get("sha") if isinstance(head, dict) else None
    if head_sha != args.head:
        raise CLIError("requested HEAD differs from the current GitHub PR HEAD")
    subject = _subject(repository, args.issue, args.pr, args.head, verified_adc, plan)
    pr_identity = _readback_current_pr(github, subject)
    review_execution_identity = _read_execution_identity(github, root, repository, args.issue, verified_adc)
    review_pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
    review_base_evidence = _current_base_evidence_for_pr(
        root, github, repository, args.issue, review_execution_identity, review_pr_binding, pr,
    )
    readiness = read_readiness(args.readiness)
    if (readiness.status != "PASS" or readiness.subject != subject):
        raise CLIError("User Review cannot start without current exact-subject Review Readiness PASS")
    user_review_subject = UserReviewSubject(subject, readiness.sha256).validate()
    profile = load_profile(root)
    review_mode = profile.final_delivery_review_mode
    if review_mode == "solo_owner":
        owner_id, pr_author_id, verifier_id = _solo_owner_identity(
            reader, repository, args.issue, args.pr, args.head, root=root,
        )
        allowed_user_ids = (owner_id,)
    else:
        identity = github.authenticated_user()
        owner_id = pr_author_id = verifier_id = None
        allowed_user_ids = (identity["id"],)
    pre_session_issue = github.issue(args.issue)
    pre_session_kind, pre_session_phase, pre_session_attention = _issue_kind_phase(
        pre_session_issue, args.issue,
    )
    if (pre_session_kind, pre_session_phase, pre_session_attention) != (
            issue_kind, issue_phase, issue_attention):
        raise CLIError("Issue kind/phase/attention changed before User Review session access")
    if pre_session_attention:
        raise CLIError(
            "User Review cannot start while Issue has an attention:* state; "
            "clear attention through the existing attention workflow before continuing"
        )
    if pre_session_phase is Phase.VERIFICATION:
        advance(
            PhaseState(args.issue, pre_session_kind, pre_session_phase, pre_session_attention),
            Phase.USER_REVIEW, readiness_passed=True,
        )
    session_path = review_session_path(root, user_review_subject)
    if session_path.exists():
        session = read_review_session(session_path)
        if session.subject != user_review_subject:
            raise UserReviewError("User Review session belongs to a stale or different exact subject")
    else:
        if issue_phase is Phase.USER_REVIEW:
            raise UserReviewError(
                "phase:user-review has no immutable session for this exact subject; refusing to create one"
            )
        if args.verb != "start":
            raise UserReviewError("User Review sync/status requires an existing immutable exact-subject session")
        if review_mode == "solo_owner":
            _require_review_request(github, repository, args.issue, args.pr, args.head, root=root)
        session_started_at = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        session = write_review_session(
            session_path, UserReviewSession(user_review_subject, session_started_at),
        )
    if session.subject != user_review_subject:
        raise UserReviewError("User Review session belongs to a stale or different exact subject")
    observed_at = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    previous = _latest_review_snapshot(root, user_review_subject)
    current = _review_payload_from_github(github, user_review_subject, observed_at=observed_at,
                                          verify_participants=True,
                                          reviewer_ids=allowed_user_ids if review_mode == "external_reviewer" else (),
                                          historical=previous)
    snapshot = merge_feedback_history(previous, current)
    if review_mode == "solo_owner":
        participants = _review_participant_ids(github, snapshot, owner_id)
        relay_approval = _read_user_review_relay_approval(
            reader, session=session, readiness=readiness,
            owner_id=owner_id, verifier_id=verifier_id,
        )
        result = evaluate_user_review(
            session, readiness, pr_identity["head_sha"], snapshot,
            review_mode=review_mode, pr_author_user_id=pr_author_id,
            repository_owner_user_id=owner_id, authenticated_verifier_user_id=verifier_id,
            allowed_human_user_ids=allowed_user_ids, relay_approval=relay_approval,
            participant_ids=participants,
            all_feedback_surfaces_read=True,
            new_scope_requested=bool(getattr(args, "new_scope", False)),
        )
    else:
        result = evaluate_user_review(
            user_review_subject, readiness, pr_identity["head_sha"], snapshot.events,
            allowed_human_user_ids=allowed_user_ids, all_feedback_surfaces_read=True,
            required_after=session.started_at,
            new_scope_requested=bool(getattr(args, "new_scope", False)),
            unresolved_thread_ids=snapshot.unresolved_thread_ids,
        )
    # The last complete check starts from fresh reads.
    renew_verification_reads()
    current_issue = github.issue(args.issue)
    current_kind, current_phase, current_attention = _issue_kind_phase(current_issue, args.issue)
    if (current_kind, current_phase, current_attention) != (issue_kind, issue_phase, issue_attention):
        raise CLIError("Issue kind/phase/attention changed during User Review; refusing stale session processing")
    if current_attention:
        raise CLIError("Issue attention changed during User Review; refusing to persist review evidence")
    current_adc = verify_adc(github, args.issue)
    current_pr_identity = _readback_current_pr(github, subject)
    current_execution_identity = _read_execution_identity(github, root, repository, args.issue, current_adc)
    current_pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
    current_base_proof = _current_base_evidence_for_pr(
        root, github, repository, args.issue, current_execution_identity, current_pr_binding,
        github.pull_request(args.pr),
    )
    current_readiness = read_readiness(args.readiness)
    if review_mode == "solo_owner":
        current_owner_id, current_author_id, current_verifier_id = _solo_owner_identity(
            reader, repository, args.issue, args.pr, args.head, root=root,
        )
        second_relay_approval = _read_user_review_relay_approval(
            reader, session=session, readiness=current_readiness,
            owner_id=current_owner_id, verifier_id=current_verifier_id,
        )
        identity_unchanged = ((current_owner_id, current_author_id, current_verifier_id)
                              == (owner_id, pr_author_id, verifier_id)
                              and second_relay_approval == relay_approval)
    else:
        current_identity = github.authenticated_user()
        identity_unchanged = current_identity.get("id") == identity.get("id")
    second_observed = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    second = _review_payload_from_github(github, user_review_subject, observed_at=second_observed,
                                         verify_participants=True,
                                          reviewer_ids=allowed_user_ids if review_mode == "external_reviewer" else (),
                                          historical=previous)
    second = merge_feedback_history(previous, second)
    if review_mode == "solo_owner" and _review_participant_ids(github, second, current_owner_id) != participants:
        raise CLIError("review participant permissions changed during User Review readback")
    if (current_issue.get("state") != "open" or current_adc.pointer != verified_adc.pointer
            or current_pr_identity != pr_identity or current_readiness != readiness
            or current_execution_identity != review_execution_identity
            or current_pr_binding != review_pr_binding or current_base_proof != review_base_evidence
            or not identity_unchanged or not _same_snapshot_payload(snapshot, second)):
        raise CLIError("Issue, ADC, PR, base proof, Readiness, identity, or feedback changed during User Review readback")
    if args.verb != "status":
        persistence_issue = github.issue(args.issue)
        persistence_kind, persistence_phase, persistence_attention = _issue_kind_phase(
            persistence_issue, args.issue,
        )
        if (persistence_issue.get("state") != "open"
                or (persistence_kind, persistence_phase, persistence_attention)
                != (issue_kind, issue_phase, issue_attention)):
            raise CLIError("Issue kind/phase/attention changed immediately before User Review evidence persistence")
        if persistence_attention:
            raise CLIError("Issue attention is present immediately before User Review evidence persistence")
        persist_adc = verify_adc(github, args.issue)
        persist_identity = _read_execution_identity(github, root, repository, args.issue, persist_adc)
        persist_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
        persist_proof = _current_base_evidence_for_pr(
            root, github, repository, args.issue, persist_identity, persist_binding,
            github.pull_request(args.pr),
        )
        if (persist_adc.pointer != verified_adc.pointer or persist_identity != review_execution_identity
                or persist_binding != review_pr_binding or persist_proof != review_base_evidence):
            raise CLIError("ADC, execution identity, PRBinding, or current-base evidence changed immediately before User Review persistence")
    return user_review_subject, session_path, snapshot, result, issue_kind


def _user_review_record(args: argparse.Namespace) -> int:
    # A JSON file cannot authenticate a chat author. This command is reserved for a host adapter.
    try:
        reject_unattested_chat_event(args.event_file)
    except UserReviewError as exc:
        return _blocked_result((str(exc),))
    return 2


def _fill_from_records(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> None:
    """Replace each `auto` with the value of its record, before the command makes its own checks."""
    runs = RUNS.get((args.namespace, getattr(args, "verb", "")), ())
    from_records = getattr(args, "from_records", False)
    if not from_records and not any(
            str(getattr(args, argument(args, name))) == FOUND for run in runs for name in run):
        return
    approved = None
    if from_records:
        approved = read_authorization_plan(args.plan) if args.verb == "owner-authorize-commit" else None
        operation = args.operation if approved is None else approved["operation"]
        issue = args.target_issue if approved is None else approved["target_issue_number"]
        if issue is None:
            raise CLIError("--from-records requires --target-issue" if approved is None
                           else "--from-records needs a plan that names its target Issue")
    else:
        issue = args.issue
    shared = shared_read_client(_read_only_github(github))
    with shared_read_pass(shared, get_only=True):
        records = _record_search(issue, repository, root, shared)
        filled = (fill_options(args, operation, records, approved=approved) if from_records
                  else fill_arguments(args, records))
    print(filled_text(filled), file=sys.stderr)


def _record_search(issue: int, repository: str, root: Path, shared: Any) -> Records:
    return Records(shared, repository, root, issue, RecordReaders(
        approved_adc=lambda: _approved_issue_adc(shared, issue, repository)[1],
        execution_identity=lambda adc: _read_execution_identity(shared, root, repository, issue, adc),
        pr_binding=lambda: read_pr_binding(pr_binding_path(root, issue, github=shared)),
        latest_snapshot=lambda subject: _latest_review_snapshot(root, subject),
        review_record=_read_review_record,
    ))


def _delivery_next(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    """List the missing conditions before the merge. This command writes nothing."""
    shared = shared_read_client(_read_only_github(github))
    with shared_read_pass(shared, get_only=True):
        result = next_conditions(_next_state(args, repository, root, shared))
    _json(result)
    return 2 if result["status"] == "UNKNOWN" else 0


def _next_state(args: argparse.Namespace, repository: str, root: Path, shared: Any) -> NextState:
    """Give the conditions of an ordinary Issue the read-only functions that they use."""

    def issue_state(row: Any) -> tuple[IssueKind, Phase, frozenset[Attention]]:
        state = _issue_kind_phase(row, args.issue)
        if not has_phase_label(issue_label_names(row)):
            require_unstarted_issue(shared, args.issue, head_sha40(root))
        return state

    return NextState(shared, root, args.issue, NextReaders(
        issue_state=issue_state,
        approved_adc=lambda: _approved_issue_adc(shared, args.issue, repository)[1],
        execution_identity=lambda adc: _read_execution_identity(shared, root, repository, args.issue, adc),
        path_scope=lambda adc, identity: approved_path_scope(root, adc, identity, shared),
        pr_binding=lambda: read_pr_binding(pr_binding_path(root, args.issue, github=shared)),
        merge_details=lambda pr, head: ordinary_merge_details(
            shared, issue_number=args.issue, pr_number=pr, pr_head_sha40=head),
        published=lambda kind, value: _exact_published(
            shared, args.issue, _result_comment(kind, value)) is not None,
        review_record=_read_review_record,
    ))


def _captured(command: Callable[[], int]) -> dict[str, Any]:
    """Run one command inside `delivery run` and return the result that it prints."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        command()
    return json.loads(output.getvalue())


def _delivery_run(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    """Run the mechanical steps up to Readiness with the functions of the separate commands (REQ-RUN-002)."""
    if (args.independent_review is None) != (args.output_sha256 is None):
        raise CLIError("give --independent-review and --output-sha256 together")
    shared = shared_read_client(_read_only_github(github))
    state = _next_state(args, repository, root, shared)
    records = _record_search(args.issue, repository, root, shared)
    evidence_root = root / ".p_ases" / "evidence"
    current: dict[str, Any] = {}

    def command(plan_path: Path | None = None, **values: Any) -> argparse.Namespace:
        """Return the arguments that the separate command gets for the same subject."""
        exact = {} if plan_path is None else {
            "pr": current["subject"].pr_number, "head": current["subject"].pr_head_sha40, "plan": plan_path}
        return argparse.Namespace(issue=args.issue, root=root, repo=repository, **exact, **values)

    def conditions() -> dict[str, Any]:
        with shared_read_pass(shared, get_only=True):
            report = next_conditions(state, until="closes")
            phase = state.values.get("phase")
            run.phase = "" if phase is None else phase.value
            run.review_started = _review_started(root, args.issue, phase, state.values.get("pr"))
        return report

    def request_problem() -> str | None:
        with shared_read_pass(shared, get_only=True):
            return _review_request_problem(
                root, repository, args.issue, shared.issue(args.issue).get("title"), state.values["pr"])

    def plan() -> tuple[Path, VerificationPlan] | None:
        with shared_read_pass(shared, get_only=True):
            try:
                path = records.value("plan")
            except RecordError as exc:
                if exc.details["state"] in {"MISSING", "STALE"}:
                    return None
                raise
            return path, read_plan(path.read_bytes())

    def subject(_path: Path, value: VerificationPlan) -> VerificationSubject:
        with shared_read_pass(shared, get_only=True):
            current["subject"] = _subject(repository, args.issue, records.value("pr"), records.value("head"),
                                          state.values["adc"], value)
        return current["subject"]

    def evidence(value: VerificationPlan, exact: VerificationSubject) -> tuple[tuple[EvidenceRecord, ...], TestEvidence]:
        rows = tuple(read_evidence_set(evidence_root, exact))
        return rows, _test_evidence(root, value, rows)

    def record(plan_path: Path, observations: tuple[tuple[dict[str, Any], Path | None], ...]) -> list[str]:
        # A planned command can run for minutes. This empty pass drops the values that were read before it, so a
        # comment that arrived in the meantime does not look like a change during the next check.
        with shared_read_pass(github, get_only=True):
            pass
        verified_adc = verify_adc(github, args.issue)
        _require_current_adopted_generation(github, root, repository, args.issue, verified_adc)
        value, *_rest = _load_plan(root, repository, args.issue, plan_path, verified_adc)
        exact = _subject(repository, args.issue, current["subject"].pr_number, current["subject"].pr_head_sha40,
                         verified_adc, value)
        readback = _readback_current_pr(github, exact)
        problems: list[str] = []
        for observation, results in observations:
            try:
                _store_observation(root, value, exact, observation, results)
            except (CLIError, PlanError) as exc:
                problems.append(f"{observation['entry_key']}: {exc}")
        _require_same_pr_readback(github, exact, readback)
        return problems

    def saved(name: str) -> SavedResult:
        """Return the newest result of the exact subject when it is PASS and its evidence files are unchanged."""
        pattern, reader, refusal = {
            "self_audit": ("self-*.json", read_self_audit, lambda value: "" if value.status == "PASS" else "it is not PASS"),
            "independent_review": ("independent-*.json", read_independent_review, review_refusal)}[name]
        found = newest_record(state, "audits", pattern, reader)
        if found is None:
            return SavedResult(None, "no result exists for the current pull request HEAD")
        path, value = found
        saved_ns = path.stat().st_mtime_ns
        if value.subject != current["subject"]:
            return SavedResult(None, "the newest result belongs to another Plan", saved_ns=saved_ns)
        if reason := refusal(value):
            return SavedResult(None, f"the newest result does not count: {reason}", True, saved_ns)
        try:
            _read_audit_references(root, value)
        except (AuditError, CLIError, OSError) as exc:
            return SavedResult(None, f"an evidence file of the newest result changed: {exc}", saved_ns=saved_ns)
        return SavedResult(path, saved_ns=saved_ns)

    def acceptance_input(plan_path: Path, folder: Path) -> tuple[Path, list[dict[str, str]]]:
        arguments = command(plan_path, artifact_type=args.artifact_type, output=None)
        result = _captured(lambda: _acceptance_template(arguments, repository, root, github, folder=folder))
        return arguments.output, result["missing_observations"]

    def self_audit(plan_path: Path, form: Path) -> dict[str, Any]:
        _captured(lambda: _fill_digests(command(input=form), root))
        return _captured(lambda: _audit_self(command(plan_path, input=form), repository, root, github))

    def write_form(path: Path, value: Any) -> None:
        if not os.path.lexists(path):  # A form that exists may already contain the work of its author.
            _write_immutable(path, json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8") + b"\n", root=root)

    def readiness(plan_path: Path, results: dict[str, Path]) -> dict[str, Any]:
        with adc_forward_generation_session(github, args.issue):
            return _captured(lambda: _delivery_readiness(command(plan_path, **results), repository, root, github))

    def requests(*names: str) -> int:
        metrics = current_metrics()
        counts = {} if metrics is None else metrics.report()["counts"]
        return sum(counts.get(name, 0) for name in names or ("remote_rest", "remote_graphql", "remote_write"))

    run = DeliveryRun(
        args.issue, root, RunTools(
            conditions=conditions, request_problem=request_problem, plan=plan, subject=subject, evidence=evidence, record=record, saved=saved,
            checklist=lambda: _checklist_labels(state.values["adc"].contract),
            create_plan=lambda check=False: _captured(lambda: _verification_plan(
                command(input=args.plan_input), repository, root, github, check=check)),
            unchanged=lambda head: head_sha40(root) == head and worktree_clean(root), write_form=write_form,
            verification=lambda path: _captured(lambda: _verification_gate(
                command(path), repository, root, github, persist=True, only_pass=True)),
            acceptance_input=acceptance_input,
            acceptance=lambda path, observations, verification: _captured(lambda: _acceptance_validate(
                command(path, artifact_type=args.artifact_type, observations=observations, verification=verification),
                repository, root, github)),
            publish_acceptance=lambda path: _captured(lambda: _acceptance_publish(
                command(result=path), repository, root, github)),
            self_form=lambda path, form: _captured(lambda: _self_form(
                command(path, output=form), repository, root, github)),
            self_audit=self_audit,
            import_review=lambda path: _captured(lambda: _audit_independent(
                command(path, input=args.independent_review, output_sha256=args.output_sha256), repository, root, github)),
            advance=lambda: _captured(lambda: _advance_issue_with_adc_session(
                command(target=Phase.VERIFICATION.value, kind=None, skip_phase=[], phase_evidence_comment_id=None),
                repository, github)),
            readiness=readiness),
        environments=tuple(args.environment), artifact_type=args.artifact_type, plan_input=args.plan_input,
        review_file=args.independent_review, dry_run=args.dry_run,
        announce=lambda text: print(f"p-ases: {text}", file=sys.stderr, flush=True), requests=requests,
        written=lambda: requests("remote_write"))
    result = run.run()
    _json(result)
    return 2 if result["status"] == "STOPPED" else 0


def _review_session_exists(root: Path, issue: int, pr: Any) -> bool:
    """Tell whether a User Review session of this pull request HEAD was saved."""
    folder = root / ".p_ases" / "user-review" / str(issue)
    return pr is not None and any(
        pr["head"]["sha"].encode("ascii") in path.read_bytes() for path in folder.glob("*/session.json"))


def _delivery_final(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    try:
        return _delivery_final_pass(args, repository, root, _read_only_github(github))
    except (GitHubError, CLIError) as exc:
        return _blocked_result((str(exc),))


@_result_after_reads
def _delivery_final_pass(args: argparse.Namespace, repository: str, root: Path, reader: ReadOnlyGitHub) -> int:
    with get_only_read_pass(reader, check="cli.delivery_final", issue_number=args.issue) as shared:
        return _delivery_final_checks(args, repository, root, shared, reader)


def _delivery_final_checks(args: argparse.Namespace, repository: str, root: Path,
                           github: Any, reader: ReadOnlyGitHub) -> int:
    """Evaluate Final Delivery; ``reader`` serves the checks that require the GET-only client."""
    blockers: list[str] = []
    try:
        _issue, verified_adc = _approved_issue_adc(github, args.issue, repository)
        plan, _reqs, _oracles, _tests = _load_plan(root, repository, args.issue, args.plan, verified_adc)
        subject = _subject(repository, args.issue, args.pr, args.head, verified_adc, plan)
        pr = _readback_current_pr(github, subject)
        profile = load_profile(root)
        delivery_binding = _read_execution_identity(github, root, repository, args.issue, verified_adc)
        delivery_pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
        _frozen_base_ref, frozen_base_sha = execution_identity_base(delivery_binding)
        raw_pr = github.pull_request(args.pr)
        current_base_evidence = _current_base_evidence_for_pr(
            root, github, repository, args.issue, delivery_binding, delivery_pr_binding, raw_pr,
        )
        review_mode = profile.final_delivery_review_mode
        if review_mode == "solo_owner":
            identity = _solo_owner_identity(
                reader, repository, args.issue, args.pr, args.head, root=root,
            )
            owner_id, pr_author_id, verifier_id = identity
            allowed_user_ids = (owner_id,)
        else:
            verifier = github.authenticated_user()
            owner_id = pr_author_id = verifier_id = None
            identity = (verifier.get("id"),)
            allowed_user_ids = identity
        saved_readiness = read_readiness(args.readiness)
        readiness_args = argparse.Namespace(
            issue=args.issue, pr=args.pr, head=args.head, plan=args.plan,
            verification=args.verification, acceptance=args.acceptance,
            self_audit=args.self_audit, independent_review=args.independent_review,
        )
        readiness_output = io.StringIO()
        with contextlib.redirect_stdout(readiness_output):
            _readiness_exit = _delivery_readiness(readiness_args, repository, root, github)
        readiness_record = json.loads(readiness_output.getvalue())
        readiness_path_value = readiness_record.get("path") if isinstance(readiness_record, dict) else None
        if not isinstance(readiness_path_value, str):
            raise CLIError("current Review Readiness could not be recomputed")
        readiness = read_readiness(Path(readiness_path_value))
        if readiness != saved_readiness:
            blockers.append("saved Review Readiness differs from the current full-gate re-evaluation")
        if readiness.subject != subject or readiness.status != "PASS":
            blockers.append("Review Readiness is not PASS for the exact current subject")
        user_subject, saved_review, snapshot_sha = _read_review_record(args.user_review_record)
        if (user_subject.verification_subject != subject or readiness.status != "PASS"
                or user_subject.readiness_sha256 != readiness.sha256):
            blockers.append("saved User Review record belongs to a stale or different exact subject")
        session_path = review_session_path(root, user_subject)
        session = read_review_session(session_path)
        if session.subject != user_subject:
            blockers.append("User Review session belongs to a stale or different exact subject")
        saved_snapshot_path = (root / ".p_ases" / "user-review" / str(args.issue)
                               / user_subject.sha256 / f"{snapshot_sha}.json")
        saved_snapshot = read_feedback_snapshot(saved_snapshot_path)
        if (saved_snapshot.sha256 != snapshot_sha or saved_snapshot.subject != user_subject
                or feedback_digest(saved_snapshot.events) != saved_review.feedback_sha256):
            blockers.append("saved User Review snapshot is missing or inconsistent")
        if (review_mode == "solo_owner" and saved_review.status == "APPROVED"
                and (not isinstance(saved_review.selected_approval_evidence, dict)
                     or saved_review.selected_approval_evidence.get("evidence_type")
                     not in {"PASES_USER_REVIEW_DECISION_V1", "PASES_USER_REVIEW_DECISION_V2",
                             "PASES_USER_REVIEW_DECISION_V3", "PASES_USER_REVIEW_DECISION_V4"})):
            blockers.append("solo_owner approved record is not backed by its dedicated carrier")
        fresh_subject = UserReviewSubject(subject, readiness.sha256).validate()
        observed_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        previous = _latest_review_snapshot(root, fresh_subject)
        fresh = _review_payload_from_github(github, fresh_subject, observed_at=observed_at,
                                            verify_participants=True,
                                              reviewer_ids=allowed_user_ids if review_mode == "external_reviewer" else (),
                                              historical=previous)
        fresh = merge_feedback_history(previous, fresh)
        if review_mode == "solo_owner":
            relay_approval = _read_user_review_relay_approval(
                reader, session=session, readiness=readiness,
                owner_id=owner_id, verifier_id=verifier_id,
            )
            current_review = evaluate_user_review(
                session, readiness, pr["head_sha"], fresh,
                review_mode=review_mode, pr_author_user_id=pr_author_id,
                repository_owner_user_id=owner_id, authenticated_verifier_user_id=verifier_id,
                allowed_human_user_ids=allowed_user_ids, relay_approval=relay_approval,
                participant_ids=_review_participant_ids(github, fresh, owner_id),
                all_feedback_surfaces_read=True,
            )
        else:
            relay_approval = None
            current_review = evaluate_user_review(
                fresh_subject, readiness, pr["head_sha"], fresh.events,
                allowed_human_user_ids=allowed_user_ids, required_after=session.started_at,
                unresolved_thread_ids=fresh.unresolved_thread_ids,
            )
        if (saved_review.status != "APPROVED" or current_review != saved_review
                or feedback_digest(fresh.events) != saved_review.feedback_sha256
                or not _same_snapshot_payload(saved_snapshot, fresh)):
            blockers.append("current GitHub feedback no longer matches the saved approved User Review")
        verification = read_verification_result(args.verification)
        calculated_verification, _refs = _calculate_verification(
            argparse.Namespace(issue=args.issue, pr=args.pr, head=args.head, plan=args.plan),
            repository, root, github)
        if verification != calculated_verification or verification.subject != subject or verification.status != "PASS":
            blockers.append("#29 Verification is stale or is not PASS for the exact subject")
        raw_pr = github.pull_request(args.pr)
        aggregate = github.pull_review_decision(args.pr)
        protection = github.branch_protection(pr["base_ref"]) if review_mode == "external_reviewer" else None
        required_names = tuple(name for name, _app_id in profile.required_checks)
        result = evaluate_final_delivery(
            subject=subject, user_review=current_review, verification=verification,
            current_pr_head_sha40=aggregate.get("headRefOid"), current_pr_state=pr["state"],
            current_pr_draft=raw_pr.get("draft"), github_review_decision=aggregate.get("reviewDecision"),
            github_review_head_sha40=aggregate.get("headRefOid"), branch_protection=protection,
            required_check_names=required_names, mergeable=raw_pr.get("mergeable"),
            review_mode=review_mode,
            current_base_advance=(current_base_evidence
                                  if isinstance(current_base_evidence, CurrentBaseAdvanceEvidence) else None),
            main_integration=(current_base_evidence
                              if isinstance(current_base_evidence, MainIntegrationEvidence) else None),
            initial_pr_binding=(delivery_pr_binding
                                if isinstance(current_base_evidence, InitialPRBaseProof) else None),
            current_pr_base_sha40=pr["base_sha"],
            frozen_base_sha40=frozen_base_sha,
        )
        # The last complete check starts from fresh reads.
        renew_verification_reads()
        if verify_adc(github, args.issue).pointer != verified_adc.pointer:
            blockers.append("approved ADC pointer changed during Final Delivery")
        if _readback_current_pr(github, subject) != pr:
            blockers.append("PR identity/base/head changed during Final Delivery")
        final_pr_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
        final_execution_identity = _read_execution_identity(github, root, repository, args.issue, verified_adc)
        if final_execution_identity != delivery_binding:
            blockers.append("immutable execution identity changed during Final Delivery")
        final_base_evidence = _current_base_evidence_for_pr(
            root, github, repository, args.issue, final_execution_identity, final_pr_binding,
            github.pull_request(args.pr),
        )
        if final_base_evidence != current_base_evidence:
            blockers.append("current-base evidence changed during Final Delivery")
        if github.pull_review_decision(args.pr) != aggregate:
            blockers.append("GitHub formal review decision or PR HEAD changed during Final Delivery")
        if review_mode == "external_reviewer" and github.branch_protection(pr["base_ref"]) != protection:
            blockers.append("branch protection changed during Final Delivery")
        final_readiness = read_readiness(args.readiness)
        final_session = read_review_session(session_path)
        final_observed = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        final_feedback = _review_payload_from_github(github, fresh_subject, observed_at=final_observed,
                                                     verify_participants=True,
                                              reviewer_ids=allowed_user_ids if review_mode == "external_reviewer" else (),
                                              historical=previous)
        final_feedback = merge_feedback_history(previous, final_feedback)
        if review_mode == "solo_owner":
            final_identity = _solo_owner_identity(
                reader, repository, args.issue, args.pr, args.head, root=root,
            )
            final_relay_approval = _read_user_review_relay_approval(
                reader, session=final_session, readiness=final_readiness,
                owner_id=final_identity[0], verifier_id=final_identity[2],
            )
            final_review = evaluate_user_review(
                final_session, final_readiness, pr["head_sha"], final_feedback,
                review_mode=review_mode, pr_author_user_id=final_identity[1],
                repository_owner_user_id=final_identity[0], authenticated_verifier_user_id=final_identity[2],
                allowed_human_user_ids=(final_identity[0],), relay_approval=final_relay_approval,
                participant_ids=_review_participant_ids(github, final_feedback, final_identity[0]),
                all_feedback_surfaces_read=True,
            )
            identity_unchanged = (final_identity == identity and final_relay_approval == relay_approval)
        else:
            final_identity_raw = github.authenticated_user()
            final_review = evaluate_user_review(
                fresh_subject, final_readiness, pr["head_sha"], final_feedback.events,
                allowed_human_user_ids=(final_identity_raw["id"],), required_after=final_session.started_at,
                unresolved_thread_ids=final_feedback.unresolved_thread_ids,
            )
            identity_unchanged = (final_identity_raw.get("id"),) == identity
        persisted_subject, persisted_review, persisted_snapshot_sha = _read_review_record(args.user_review_record)
        if (final_readiness != readiness or not identity_unchanged or final_session != session
                or persisted_subject != user_subject or persisted_review != saved_review
                or persisted_snapshot_sha != snapshot_sha or final_review != saved_review
                or feedback_digest(final_feedback.events) != feedback_digest(fresh.events)
                or not _same_snapshot_payload(saved_snapshot, final_feedback)):
            blockers.append("Readiness, identity, relay history, session, result, or full feedback snapshot changed during Final Delivery")
        final_verification, _final_refs = _calculate_verification(
            argparse.Namespace(issue=args.issue, pr=args.pr, head=args.head, plan=args.plan),
            repository, root, github)
        if final_verification != verification:
            blockers.append("#29 Verification/Required Check Runs changed during Final Delivery")
        if blockers:
            result = FinalDeliveryResult("BLOCKED", subject, result.user_review_sha256,
                                         result.required_check_result_sha256,
                                         result.branch_protection_sha256,
                                         tuple((*result.reasons, *blockers)),
                                         result.current_base_advance_sha256,
                                         result.review_mode,
                                         result.current_base_sha40,
                                         result.main_integration_sha256,
                                         result.initial_base_proof_sha256).validate()
        # The local result is saved only after the last reads were confirmed.
        renew_verification_reads()
        path = root / ".p_ases" / "final-delivery" / str(args.issue) / f"{result.sha256}.json"
        _write_immutable(path, _canonical(result.as_dict()) + b"\n", root=root)
        _json({**result.as_dict(), "subject_sha256": subject.sha256, "path": str(path),
               "merge_authorized": False,
               "independent_review_schema": readiness_record.get("independent_review_schema"),
               "independent_review_provenance_confidence": readiness_record.get(
                   "independent_review_provenance_confidence"),
               "independent_review_missing_host_ids": readiness_record.get(
                   "independent_review_missing_host_ids", []),
               "evidence_refs": [str(session_path), str(args.readiness), str(args.user_review_record), str(args.verification),
                                 str(args.acceptance), str(args.self_audit), str(args.independent_review),
                                 *([str(current_base_advance_path(root, args.issue))]
                                   if isinstance(current_base_evidence, CurrentBaseAdvanceEvidence) else []),
                                 *([f"issue-comment:{current_base_evidence.comment_id}"]
                                   if isinstance(current_base_evidence, MainIntegrationEvidence)
                                   and current_base_evidence.comment_id is not None else []), str(path)]})
        return 0 if result.status == "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION" else 2
    except (ADCError, PlanError, OracleTraceError, EvidenceError, ReadinessError, VerificationError,
            UserReviewError, UserReviewRelayError, OwnerDecisionError, ProfileError,
            RulesetManagementError, GitHubError, CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


def _issue_state_triplet(github: GitHub, issue_number: int, repository: str) -> tuple[dict[str, Any], ...]:
    """Bind Issue state and identity to direct/list/direct GitHub reads."""
    before = github.issue(issue_number)
    rows = github.issues_all()
    listed = [row for row in rows if row.get("number") == issue_number]
    after = github.issue(issue_number)
    if len(listed) != 1:
        raise CLIError("Issue is missing or duplicated in the complete GitHub Issue list")
    expected_repo = f"https://api.github.com/repos/{repository}"

    def identity(row: dict[str, Any]) -> tuple[Any, ...]:
        if (row.get("number") != issue_number or row.get("pull_request") is not None
                or row.get("repository_url") != expected_repo
                or row.get("state") not in {"open", "closed"}
                or not isinstance(row.get("closed_at"), (str, type(None)))):
            raise CLIError("Issue direct/list/direct identity readback is incomplete or mismatched")
        return row.get("number"), row.get("state"), row.get("repository_url"), row.get("closed_at")

    fingerprints = (identity(before), identity(listed[0]), identity(after))
    if fingerprints[0] != fingerprints[1] or fingerprints[1] != fingerprints[2]:
        raise CLIError("Issue state or identity changed during direct/list/direct readback")
    return before, listed[0], after


def _issue_close_intent_path(root: Path, issue_number: int, merge_sha40: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{40}", merge_sha40):
        raise CLIError("deferred Issue close requires the exact PR merge SHA")
    return root / ".p_ases" / "delivery" / "deferred-close" / str(issue_number) / f"{merge_sha40}.json"


def _create_issue_close_intent(path: Path, payload: dict[str, Any], *, root: Path) -> None:
    destination = Path(path)
    if not _path_components_without_symlinks(destination, root):
        raise CLIError("Issue close intent path traverses a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not _path_components_without_symlinks(destination, root):
        raise CLIError("Issue close intent path traverses a symbolic link")
    try:
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise CLIError("Issue close already has durable intent; only read-only recovery is allowed") from exc
    except OSError as exc:
        raise CLIError("could not create exclusive Issue close intent") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(_canonical(payload) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise CLIError("Issue close intent write was interrupted; no close retry is permitted") from exc
    actual = _read_json(destination, "Issue close intent", root=root)
    if actual != payload:
        raise CLIError("Issue close intent failed exact readback; no close retry is permitted")


def _apply_authorized_exception_issue_close(
    args: argparse.Namespace, repository: str, root: Path, github: GitHub,
    plan: dict[str, Any], approval_comment_id: int,
) -> dict[str, Any]:
    """CLI boundary for the domain-owned, exact-scope Issue close operation."""
    from .delivery import ReadinessError, apply_authorized_exception_issue_close
    try:
        return apply_authorized_exception_issue_close(
            root, repository, github, plan, approval_comment_id,
        )
    except ReadinessError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc


def _deferred_close_exclusion(github: GitHub, issue: dict[str, Any], pr: dict[str, Any], *,
                              activation_issue: int, merge_message: str) -> tuple[str, ...]:
    """Name why finalize must not close this Issue. A record is only recognized here, never validated."""
    number, pr_number = issue["number"], pr["number"]
    try:
        kind = resolve_issue_kind(issue)
    except PhaseError as exc:
        return (f"deferred close needs a decided Issue kind: {exc}",)
    if kind is IssueKind.PARENT:
        return (f"Issue #{number} is a parent Issue; its close needs the separate parent completion",)
    if number == activation_issue:
        return (f"Issue #{number} is the Activation Issue; it stays open",)
    comments = github.issue_comments(number)
    if (not isinstance(comments, list) or any(not isinstance(row, dict) for row in comments)
            or type(issue.get("comments")) is not int or len(comments) != issue["comments"]
            or any(type(row.get("id")) is not int or not isinstance(row.get("body"), str) for row in comments)
            or len({row["id"] for row in comments}) != len(comments)):
        return ("Issue comments cannot be read completely; an exception completion cannot be ruled out",)
    reason = None
    for row in comments:
        record = _exception_candidate_kind(row["body"])
        if record is None:
            continue
        subject = _exception_subject(row["body"]) if record in {"intent", "applied"} else None
        if subject is None:
            reason = f"exception record comment {row['id']} does not show its operation and pull request"
            break
        if subject == ("OWNER_EXCEPTION_COMPLETE", pr_number):
            reason = f"pull request #{pr_number} has an exception completion record (comment {row['id']})"
            break
    if reason is None and _EXCEPTION_MERGE_SENTENCE.search(merge_message):
        reason = f"the merge commit of pull request #{pr_number} has the message of an exception merge"
    if reason is None:
        return ()
    if issue.get("state") == "closed":
        return (reason, f"Issue #{number} is already closed")
    from .owner_recovery import exception_close_details
    try:
        exception_close_details(github, issue_number=number, pr_number=pr_number, pr_head_sha40=pr["head"]["sha"])
    except (ValueError, RuntimeError, LookupError, TypeError, AttributeError) as exc:
        return (reason, f"the ISSUE_CLOSE procedure is not available: {exc}",
                f"the owner decides whether to close Issue #{number} and closes it on GitHub")
    return (reason, f"use the separate ISSUE_CLOSE procedure to close Issue #{number}: "
                    "make the plan with delivery owner-authorize-plan ISSUE_CLOSE, record the approval of the "
                    "owner with delivery owner-authorize-commit, and give the comment ID of that decision to "
                    "recovery exception-close-apply --approval-comment-id")


_EXCEPTION_MERGE_SENTENCE = re.compile(
    r"Implementation delivered\. Issue #[0-9]+ remains open pending verified Consumer Activation V2\.")


def _exception_subject(body: str) -> tuple[str, int | None] | None:
    """Read the operation and the pull request of an exception record, or None when they are not clear."""
    def unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
        if len({key for key, _value in items}) != len(items):
            raise ValueError("duplicate key")
        return dict(items)

    lines = body.strip().split("\n")
    if len(lines) < 3 or lines[-1].strip() != "-->":
        return None
    try:
        value = json.loads("\n".join(lines[1:-1]), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or "pr_number" not in value:
        return None
    operation, number = value.get("operation"), value["pr_number"]
    valid_number = type(number) is int and number > 0
    if operation == "OWNER_EXCEPTION_COMPLETE" and valid_number:
        return operation, number
    if operation == "OWNER_EXCEPTION_CONTINUE" and (valid_number or number is None):
        return operation, number
    return None


def _clean_worktree_at_main(root: Path, github: GitHub) -> tuple[str, str]:
    default_branch = github.repository_metadata().get("default_branch")
    if not isinstance(default_branch, str) or not default_branch:
        raise CLIError("Activation default branch is unavailable")
    commit = github.branch(default_branch).get("commit")
    main_sha = commit.get("sha") if isinstance(commit, dict) else None
    if not isinstance(main_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", main_sha):
        raise CLIError("Activation current default branch SHA is invalid")
    if current_branch(root) != default_branch or not worktree_clean(root) or head_sha40(root) != main_sha:
        raise CLIError("post-merge Activation verification requires a clean local default worktree at current main")
    return default_branch, main_sha


def _activation_common_proof(root: Path, github: GitHub, repository: str, issue_number: int,
                             activation: tuple[Any, int]) -> tuple[dict[str, Any], tuple[tuple[str, int], ...]]:
    """Verify what V2 and V3 share: Gate Selection, repository, review mode, main profile, ADC, and worktree."""
    record, record_id = activation
    _check_activation(github, issue_number)
    profile = load_profile(root)
    activation_issue = profile.activation_issue_number
    if (repository.casefold() != github.repo.casefold()
            or profile.final_delivery_review_mode != "solo_owner" or record.review_mode != "solo_owner"
            or record.activation_issue_number != activation_issue
            or record.repository.casefold() != repository.casefold()):
        raise CLIError("latest Activation record is not the configured Consumer Activation")
    checks = tuple((name, app_id) for name, app_id in profile.required_checks if app_id is not None)
    if len(checks) != len(profile.required_checks):
        raise CLIError("Activation policy lacks trusted Required Check App IDs")
    default_branch, main_sha = _clean_worktree_at_main(root, github)
    profile_bytes = github.regular_content_at_ref(".agent/project.json", main_sha)
    if hashlib.sha256(profile_bytes).hexdigest() != record.activation_profile_sha256:
        raise CLIError("current main profile differs from the ACTIVE Activation record")
    current_adc = verify_adc(github, activation_issue)
    if (current_adc.pointer.state != "approved" or current_adc.pointer.sha256 != record.adc_sha256
            or current_adc.pointer.comment_id != record.adc_comment_id):
        raise CLIError("current approved Activation ADC differs from the ACTIVE record")
    return {
        "status": "ACTIVE", "activation_record_id": record_id,
        "activation_record_sha256": hashlib.sha256(_canonical(record.payload())).hexdigest(),
        "activated_at": record.activated_at, "activation_adc_sha256": record.adc_sha256,
        "activation_profile_sha256": record.activation_profile_sha256,
        "default_branch": default_branch, "default_branch_sha40": main_sha,
        "required_check_policy_sha256": profile.required_check_policy().sha256,
    }, checks


def _activation_v2_proof(root: Path, github: GitHub, repository: str, issue_number: int,
                         activation: tuple[Any, int]) -> dict[str, Any]:
    """Return fresh ACTIVE V2 and policy proof. The login opens only after every other check."""
    record, _record_id = activation
    common, checks = _activation_common_proof(root, github, repository, issue_number, activation)
    if (record.ruleset_id is None or record.branch_policy_sha256 is None
            or record.ruleset_applied_record_id is None):
        raise CLIError("latest Activation record is not the configured Consumer Activation V2")
    branch = common["default_branch"]
    try:
        require_local_activation_execution()
    except LocalExecutionError as exc:
        raise CLIError(str(exc)) from exc
    with temporary_admin_client(repository) as admin:
        try:
            require_isolated_device_admin_client(admin)
        except LocalExecutionError as exc:
            raise CLIError(str(exc)) from exc
        if admin.repo.casefold() != github.repo.casefold():
            raise CLIError("Activation policy reader targets a different repository")
        first, second = (read_verified_managed_policy(
            admin, branch, checks, "solo_owner", record.activation_issue_number) for _ in range(2))
    if (first != second or first.get("ruleset_id") != record.ruleset_id
            or first.get("effective_policy_sha256") != record.branch_policy_sha256
            or first.get("applied_record_id") != record.ruleset_applied_record_id):
        raise CLIError("current Ruleset/effective branch policy does not match ACTIVE V2 evidence")
    if _clean_worktree_at_main(root, github) != (branch, common["default_branch_sha40"]):
        raise CLIError("main changed during the Activation V2 verification")
    return {**common, "ruleset_id": record.ruleset_id,
            "ruleset_applied_record_id": record.ruleset_applied_record_id,
            "effective_policy_sha256": first["effective_policy_sha256"]}


def _activation_v3_proof(root: Path, github: GitHub, repository: str, issue_number: int,
                         activation: tuple[Any, int]) -> dict[str, Any]:
    """Return fresh ACTIVE V3 proof. It names the skipped Ruleset and never claims a verified policy."""
    record, _record_id = activation
    common, checks = _activation_common_proof(root, github, repository, issue_number, activation)
    owner, user = github.repository_metadata().get("owner"), github.authenticated_user()
    if (not isinstance(owner, dict) or not isinstance(user, dict) or type(owner.get("id")) is not int
            or owner.get("type") != "User" or user.get("type") != "User" or user.get("id") != owner["id"]):
        raise CLIError("Activation V3 close requires the human repository owner as the GitHub user")
    if sorted((item.name, item.app_id) for item in record.required_check_runs) != sorted(checks):
        raise CLIError("recorded Required Checks differ from the current profile")
    return {**common, "ruleset_status": "SKIPPED", "ruleset_skip_reason": record.ruleset_skip_reason}


_CLOSE_INTENT_FIELDS = {
    2: ("PASES_DEFERRED_ISSUE_CLOSE_INTENT_V1", ("ruleset_id", "effective_policy_sha256")),
    3: ("PASES_DEFERRED_ISSUE_CLOSE_INTENT_V2", ("ruleset_status", "ruleset_skip_reason")),
}


def _close_deferred_issue(args: argparse.Namespace, repository: str, root: Path, github: GitHub,
                          pr: dict[str, Any], merge_message: str
                          ) -> tuple[str, list[str], int | None, dict[str, Any] | None]:
    """Close the Issue of a merged Refs pull request one time: status, reasons, Activation version, proof."""
    activation_issue = load_profile(root).activation_issue_number
    if type(activation_issue) is not int or activation_issue < 1:
        raise CLIError("deferred-close requires a configured positive Activation Issue")
    merge_sha = pr["merge_commit_sha"]
    issue = _issue_state_triplet(github, args.issue, repository)[0]
    excluded = _deferred_close_exclusion(github, issue, pr, activation_issue=activation_issue,
                                         merge_message=merge_message)
    if excluded:
        return "BLOCKED", list(excluded), None, None
    intent_path = _issue_close_intent_path(root, args.issue, merge_sha)
    has_intent = intent_path.exists() or intent_path.is_symlink()
    closed = issue.get("state") == "closed"
    if closed and not isinstance(issue.get("closed_at"), str):
        return "BLOCKED", ["closed deferred-close Issue has no close time"], None, None
    if closed and not has_intent:
        return "BLOCKED", ["deferred-close Issue closed before this verified completion path"], None, None
    if has_intent and not closed:
        return "BLOCKED", ["Issue close intent exists but Issue remains open; "
                           "recovery is read-only and no retry is permitted"], None, None
    history = read_consumer_activation_history(github, repository, activation_issue)
    version = history[-1][0].schema_version if history else None
    if version not in _CLOSE_INTENT_FIELDS:
        if closed:
            return "BLOCKED", ["Issue closure exists without a current verified Activation V2 or V3 proof"], None, None
        return "MERGED_AWAITING_ISSUE_COMPLETION", [], None, None
    activation = history[-1]
    try:
        merged_at = datetime.fromisoformat(pr["merged_at"].replace("Z", "+00:00"))
        activated_at = datetime.fromisoformat(activation[0].activated_at.replace("Z", "+00:00"))
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise CLIError("PR merge or Activation effective timestamp is invalid") from exc
    if merged_at.tzinfo is None or activated_at.tzinfo is None or activated_at <= merged_at:
        return "BLOCKED", [f"Activation V{version} must become ACTIVE after the deferred-close PR merge"], None, None
    prove = _activation_v2_proof if version == 2 else _activation_v3_proof
    proof = prove(root, github, repository, args.issue, activation)
    schema, policy_fields = _CLOSE_INTENT_FIELDS[version]
    intent = {
        "schema": schema,
        "repository": repository, "issue_number": args.issue, "pr_number": args.pr,
        "pr_merge_sha40": merge_sha,
        **{field: proof[field] for field in (
            "activation_record_id", "activation_record_sha256", "activated_at", *policy_fields,
            "default_branch", "default_branch_sha40")},
    }
    if closed:
        existing = _read_json(intent_path, "Issue close intent", root=root)
        # main moves after the close; every other field still has to match.
        if (not isinstance(existing, dict)
                or {**existing, "default_branch_sha40": None} != {**intent, "default_branch_sha40": None}
                or not re.fullmatch(r"[0-9a-f]{40}", str(existing.get("default_branch_sha40")))):
            raise CLIError("existing Issue close intent does not match current Activation proof")
        return "FINALIZED", [], version, proof
    current = read_consumer_activation_history(github, repository, activation_issue)
    if not current or current[-1] != activation:
        raise CLIError("the latest Activation changed before the Issue close")
    if _issue_state_triplet(github, args.issue, repository)[0].get("state") != "open":
        raise CLIError("deferred-close Issue was not open immediately before the close attempt")
    _create_issue_close_intent(intent_path, intent, root=root)
    close_error: GitHubError | None = None
    try:
        github.close_issue(args.issue)
    except GitHubError as exc:
        close_error = exc
    issue_after = _issue_state_triplet(github, args.issue, repository)[0]
    if issue_after.get("state") == "closed" and isinstance(issue_after.get("closed_at"), str):
        return "FINALIZED", [], version, proof
    return "BLOCKED", ["Issue close did not read back as closed; durable intent prevents another PATCH"
                       + (f" ({close_error})" if close_error else "")], version, proof


_FINALIZE_NOTES = {
    "MERGED_AWAITING_ISSUE_COMPLETION":
        "deferred-close Issue remains open until an Activation V2 or V3 becomes effective after the merge",
    3: "deferred Issue closure uses one durable close intent and read-only recovery; "
       "the Ruleset was skipped and was not verified",
}


def _delivery_finalize(args: argparse.Namespace, repository: str, root: Path, github: GitHub) -> int:
    try:
        pr = github.pull_request(args.pr)
        issue = github.issue(args.issue)
        merge_sha = pr.get("merge_commit_sha") if isinstance(pr, dict) else None
        main = github.repository_metadata().get("default_branch")
        main_row = github.branch(main)
        main_sha = main_row["commit"]["sha"]
        reasons = []
        if pr.get("state") != "closed" or pr.get("merged_at") is None:
            reasons.append("PR has not been merged")
        try:
            association_mode = parse_issue_association(pr.get("body"), args.issue)
        except WorkError as exc:
            association_mode = None
            reasons.append(f"PR Issue association is invalid: {exc}")
        merge_message = None
        if association_mode == "deferred_close" and pr.get("merged") is True:
            raw_head = pr.get("head")
            current_pr_head = raw_head.get("sha") if isinstance(raw_head, dict) else None
            if not isinstance(current_pr_head, str):
                raise CLIError("merged deferred-close PR HEAD is unavailable")
            planned = deferred_merge_details(
                github, issue_number=args.issue,
                pr_number=args.pr, pr_head_sha40=current_pr_head,
                allow_merged=True,
            )
            if planned.get("association_mode") != "deferred_close":
                reasons.append("GitHub does not confirm deferred-close association metadata")
            if isinstance(merge_sha, str) and re.fullmatch(r"[0-9a-f]{40}", merge_sha):
                merge_message = github.commit_details(merge_sha).get("message")
                if not isinstance(merge_message, str) or closing_issue_references(merge_message):
                    reasons.append("merged PR commit message is unreadable or contains an auto-close reference")
        if not isinstance(merge_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", merge_sha):
            reasons.append("merged PR has no full merge commit SHA")
        else:
            comparison = github.compare_commits(merge_sha, main_sha)
            if comparison.get("status") not in {"ahead", "identical"}:
                reasons.append("merged PR commit is not contained in current main")
        version, activation_proof = None, None
        if association_mode == "auto_close" and issue.get("state") != "closed":
            reasons.append("GitHub has not auto-closed the Issue after merge")
        if association_mode == "deferred_close" and not isinstance(merge_message, str):
            reasons.append("deferred-close PR is not confirmed as merged")
        status = "BLOCKED" if reasons else "FINALIZED"
        if association_mode == "deferred_close" and not reasons:
            status, reasons, version, activation_proof = _close_deferred_issue(
                args, repository, root, github, pr, merge_message)
        value = {"status": status, "issue": args.issue, "pr": args.pr,
                 "merge_sha40": merge_sha, "main_sha40": main_sha,
                 "reasons": reasons, "issue_state": github.issue(args.issue).get("state"),
                 "association_mode": association_mode,
                 "activation_v2": activation_proof if version == 2 else None,
                 "activation_v3": activation_proof if version == 3 else None,
                 "note": _FINALIZE_NOTES.get(status) or _FINALIZE_NOTES.get(version) or
                         "deferred Issue closure uses one durable close intent and read-only recovery"}
        _json(value)
        return 0 if status == "FINALIZED" and not reasons else 2
    except (ADCError, ConsumerActivationError, RulesetManagementError,
            GitHubError, GitError, CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


PARENT_CHILD_ISSUES = (27, 28, 29, 30, 31, 32)
PARENT_CHILD_DAG = {
    27: (), 28: (27,), 29: (27, 28), 30: (27, 29),
    31: (29, 30), 32: (27, 28, 29, 30, 31),
}
def _publish_parent_gate_evidence(args: argparse.Namespace, repository: str, root: Path,
                                  github: GitHub) -> int:
    try:
        if args.issue != 26:
            raise CLIError("parent evidence publication is fixed to Issue #26")
        parent_issue = github.issue(26)
        expected_issue_url = f"https://api.github.com/repos/{repository}"
        if (not isinstance(parent_issue, dict) or parent_issue.get("number") != 26
                or parent_issue.get("state") != "open"
                or parent_issue.get("pull_request") is not None
                or not isinstance(parent_issue.get("repository_url"), str)
                or parent_issue["repository_url"].casefold() != expected_issue_url.casefold()):
            raise CLIError("parent evidence publication needs the same open Issue #26")
        parent_body = parent_issue.get("body")
        if not isinstance(parent_body, str):
            raise CLIError("parent evidence publication requires Issue #26 body readback")
        parent_body_sha = hashlib.sha256(parent_body.encode("utf-8")).hexdigest()
        adc_sha256, adc_pointer = _parent_adc_authority(github)
        main_sha40 = _parent_current_main_sha(github)
        bundle = _parent_gate_bundle_from_actions(
            github, args.run_id, args.kind, repository, adc_sha256, main_sha40)
        expected_body = bundle.to_body()
        identity = github.authenticated_user()
        if not isinstance(identity, dict) or identity.get("type") != "User" or type(identity.get("id")) is not int:
            raise CLIError("parent evidence publication requires a readback of the authenticated GitHub user")

        matching_ids: list[int] = []
        existing_comments = github.issue_comments(26)
        if (not isinstance(existing_comments, list)
                or any(not isinstance(row, dict) for row in existing_comments)):
            raise IntegrationError("parent Issue comment list is malformed")
        for row in existing_comments:
            body = row.get("body")
            if not isinstance(body, str) or not body.startswith("P-ASES-PARENT-EVIDENCE-V2\n"):
                continue
            if row.get("updated_at") != row.get("created_at"):
                raise IntegrationError("an existing parent evidence comment was edited")
            existing = ParentGateEvidenceComment.from_body(body)
            if (existing.kind == args.kind and existing.repository.casefold() == repository.casefold()
                    and existing.parent_issue_number == 26 and existing.parent_adc_sha256 == adc_sha256
                    and existing.main_sha40 == main_sha40
                    and existing.workflow_run_id == bundle.workflow_run_id
                    and existing.workflow_run_attempt == bundle.workflow_run_attempt):
                author = row.get("user")
                if (not isinstance(author, dict) or author.get("id") != identity["id"]
                        or author.get("type") != "User"):
                    raise IntegrationError("existing parent evidence comment author is not the authenticated user")
                matching_ids.append(row.get("id"))
                if body != expected_body:
                    raise IntegrationError("a different parent evidence comment already claims this exact subject")
        if len(matching_ids) > 1 or any(type(value) is not int or value < 1 for value in matching_ids):
            raise IntegrationError("parent evidence subject has duplicate or malformed Issue comments")
        if matching_ids:
            comment_id = matching_ids[0]
            evidence = _load_parent_gate_evidence_from_github(
                github, comment_id, main_sha40, args.kind, repository, adc_sha256)
            status = "REUSED"
        else:
            created = github.create_issue_comment(26, expected_body)
            comment_id = created.get("id")
            if type(comment_id) is not int or comment_id < 1:
                raise GitHubError("created parent evidence comment has no valid ID")
            evidence = _load_parent_gate_evidence_from_github(
                github, comment_id, main_sha40, args.kind, repository, adc_sha256)
            status = "PUBLISHED"
        if (_parent_current_main_sha(github) != main_sha40
                or _parent_adc_authority(github) != (adc_sha256, adc_pointer)):
            raise IntegrationError("main or parent ADC changed during evidence publication")
        final_issue = github.issue(26)
        if (not isinstance(final_issue, dict) or final_issue.get("number") != 26
                or final_issue.get("state") != "open"
                or final_issue.get("pull_request") is not None
                or final_issue.get("repository_url") != parent_issue.get("repository_url")
                or final_issue.get("body") != parent_body
                or hashlib.sha256(final_issue.get("body", "").encode("utf-8")).hexdigest() != parent_body_sha):
            raise IntegrationError("parent Issue changed during evidence publication")
        _json({"status": status, "kind": args.kind, "parent_issue": 26,
               "main_sha40": main_sha40, "comment_id": comment_id,
               "evidence_sha256": evidence.sha256,
               "comment_sha256": hashlib.sha256(expected_body.encode("utf-8")).hexdigest(),
               "evidence_refs": [f"issue-comment:{comment_id}"], "reasons": []})
        return 0
    except (ADCError, GitHubError, IntegrationError, CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


def _read_parent_integration(args: argparse.Namespace, repository: str, root: Path,
                             github: GitHub) -> tuple[Any, Path, Any, Any]:
    parent_number = getattr(args, "parent", getattr(args, "issue", None))
    if parent_number != 26:
        raise CLIError("native parent integration is fixed to Issue #26 for this migration")
    def snapshot() -> tuple[Any, str, Any, str, Any, Any, Any]:
        parent_issue = github.issue(parent_number)
        if (parent_issue.get("number") != parent_number or parent_issue.get("state") != "open"
                or parent_issue.get("pull_request") is not None
                or parent_issue.get("repository_url", "").casefold()
                != f"https://api.github.com/repos/{repository}".casefold()):
            raise CLIError("parent Integration requires the same open parent Issue")
        parent_body = parent_issue.get("body")
        if not isinstance(parent_body, str):
            raise CLIError("parent Integration requires the current parent Issue body readback")
        parent_body_sha256 = hashlib.sha256(parent_body.encode("utf-8")).hexdigest()
        parent_adc_sha256, child_adc_pointer = _parent_adc_authority(github)
        metadata = github.repository_metadata()
        main_ref = metadata.get("default_branch")
        if not isinstance(main_ref, str) or not main_ref:
            raise GitHubError("repository default branch is unavailable")
        main_row = github.branch(main_ref)
        main_commit = main_row.get("commit") if isinstance(main_row, dict) else None
        main_sha = main_commit.get("sha") if isinstance(main_commit, dict) else None
        if not isinstance(main_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", main_sha):
            raise GitHubError("current main branch SHA is invalid")
        verification_comment_id = getattr(args, "verification_comment_id", None)
        acceptance_comment_id = getattr(args, "acceptance_comment_id", None)
        verification_evidence = (None if verification_comment_id is None else
                                 _load_parent_gate_evidence_from_github(
                                     github, verification_comment_id, main_sha, "verification",
                                     repository, parent_adc_sha256))
        acceptance_evidence = (None if acceptance_comment_id is None else
                               _load_parent_gate_evidence_from_github(
                                   github, acceptance_comment_id, main_sha, "acceptance",
                                   repository, parent_adc_sha256))
        subs = github.sub_issues(parent_number)
        child_rows = [github.issue(number) for number in PARENT_CHILD_ISSUES]
        blockers: dict[int, tuple[int, ...]] = {}
        for number in PARENT_CHILD_ISSUES:
            rows = github.blocked_by(number)
            blockers[number] = tuple(sorted(row["id"] for row in rows
                                             if isinstance(row, dict) and type(row.get("id")) is int))
        prs = github.pull_requests_all()
        ancestry: dict[str, bool] = {}
        for pr in prs:
            body = pr.get("body") if isinstance(pr, dict) else None
            if not isinstance(body, str):
                continue
            own_closes = [int(value) for value in STANDALONE_CLOSE.findall(body)]
            if len(own_closes) != 1 or own_closes[0] not in PARENT_CHILD_ISSUES:
                continue
            merge_sha = pr.get("merge_commit_sha")
            if not isinstance(merge_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", merge_sha):
                continue
            try:
                comparison = github.compare_commits(merge_sha, main_sha)
                ancestry[merge_sha] = comparison.get("status") in {"ahead", "identical"}
            except GitHubError:
                ancestry[merge_sha] = False
        result = evaluate_parent_integration(
            repository=repository, parent_issue_number=parent_number,
            parent_adc_sha256=parent_adc_sha256, main_sha40=main_sha,
            expected_child_issue_numbers=PARENT_CHILD_ISSUES,
            native_sub_issues=subs, child_issue_rows=child_rows,
            actual_blockers_by_issue=blockers, declared_dependencies=PARENT_CHILD_DAG,
            merged_pr_rows=prs, merge_sha_ancestry=ancestry,
            integration_verification=verification_evidence,
            integration_acceptance=acceptance_evidence,
        )
        return (result, parent_adc_sha256, child_adc_pointer, parent_body_sha256,
                main_ref, verification_evidence, acceptance_evidence)

    first, first_adc_sha, first_source_pointer, first_body_sha, first_main_ref, verification_evidence, acceptance_evidence = snapshot()
    second, second_adc_sha, second_source_pointer, second_body_sha, second_main_ref, second_verification, second_acceptance = snapshot()
    if (first.sha256 != second.sha256 or first_adc_sha != second_adc_sha
            or first_source_pointer != second_source_pointer or first_body_sha != second_body_sha
            or first_main_ref != second_main_ref
            or verification_evidence != second_verification
            or acceptance_evidence != second_acceptance):
        raise CLIError("parent children, dependency graph, main SHA, or ADC changed during Integration readback")
    result_path = root / ".p_ases" / "integration" / str(parent_number) / f"{first.sha256}.json"
    value = {"integration_sha256": first.sha256, "reasons": list(first.reasons),
             "schema": "PASES_PARENT_INTEGRATION_RESULT_V1", "status": first.status,
             "subject": first.subject.as_dict()}
    _write_immutable(result_path, _canonical(value) + b"\n", root=root)
    return first, result_path, verification_evidence, acceptance_evidence


def _issue_integration_check(args: argparse.Namespace, repository: str, root: Path,
                             github: GitHub) -> int:
    try:
        result, path, verification, acceptance = _read_parent_integration(args, repository, root, github)
        _json({"status": result.status, "parent_issue": 26,
               "integration_sha256": result.sha256, "subject": result.subject.as_dict(),
               "reasons": list(result.reasons),
               "evidence_refs": [str(path), *(row.source_reference for row in (verification, acceptance)
                                   if row is not None)]})
        return 0 if result.status == "PASS" else 2
    except (ADCError, GitHubError, IntegrationError, CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


def _parent_review_subject_from_integration(result: Any) -> ParentReviewSubject:
    if getattr(result, "status", None) != "PASS":
        raise CLIError("parent User Review can start only after complete parent Integration PASS")
    integration_subject = result.subject
    subject = ParentReviewSubject(
        integration_subject.repository,
        integration_subject.parent_issue_number,
        integration_subject.parent_adc_sha256,
        tuple((row.issue_number, row.merge_sha40) for row in integration_subject.children),
        result.sha256,
    )
    return subject.validate()


def _latest_parent_feedback_snapshot(root: Path, subject: ParentReviewSubject) -> ParentFeedbackSnapshot | None:
    folder = (Path(root).absolute() / ".p_ases" / "user-review" / str(subject.parent_issue_number)
              / subject.sha256)
    if path_has_symlink(folder):
        raise UserReviewError("parent User Review history path must not traverse a symbolic link")
    if not folder.exists():
        return None
    if not folder.is_dir():
        raise UserReviewError("parent User Review history path is not a directory")
    snapshots: list[ParentFeedbackSnapshot] = []
    for path in folder.glob("*.json"):
        if path.name == "parent-session.json" or path.name.endswith(".result.json"):
            continue
        snapshot = read_parent_feedback_snapshot(path)
        if snapshot.subject == subject:
            snapshots.append(snapshot)
    return max(snapshots, key=lambda item: item.observed_at) if snapshots else None


PARENT_MIGRATION_LABEL_DEFINITIONS = {
    "kind:parent": ("c5def5", "P-ASES Issue kind: parent"),
    "phase:integration": ("0e8a16", "Workflow phase: integration"),
    "phase:user-review": ("d93f0b", "Workflow phase: user review"),
}


def _parent_label_migration_plan(github: GitHub, repository: str, issue_number: int
                                 ) -> tuple[dict[str, Any], list[str], list[str], list[dict[str, str]]]:
    if issue_number != 26:
        raise CLIError("legacy parent label migration is fixed to Issue #26")
    issue = github.issue(issue_number)
    expected_repo = f"https://api.github.com/repos/{repository}"
    if (not isinstance(issue, dict) or issue.get("number") != issue_number or issue.get("state") != "open"
            or issue.get("pull_request") is not None
            or not isinstance(issue.get("repository_url"), str)
            or issue["repository_url"].casefold() != expected_repo.casefold()):
        raise CLIError("parent label migration requires the same open Issue #26")
    rows = issue.get("labels")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise CLIError("parent label migration cannot read the current label set")
    current = [row.get("name") for row in rows]
    if (any(not isinstance(label, str) or not label for label in current)
            or len(current) != len(set(current))):
        raise CLIError("parent label migration found malformed or duplicate labels")
    kinds = [label for label in current if label.startswith("kind:")]
    phases = [label for label in current if label.startswith("phase:")]
    if kinds and kinds != ["kind:parent"]:
        raise CLIError("parent label migration conflicts with an existing Issue kind label")
    if phases and phases != ["phase:integration"]:
        raise CLIError("parent label migration conflicts with an existing phase label")
    repo_labels = github.repository_labels()
    if not isinstance(repo_labels, list):
        raise CLIError("repository label definition list is malformed")
    definitions: dict[str, dict[str, Any]] = {}
    for row in repo_labels:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not row["name"]:
            raise CLIError("repository label definitions are malformed")
        if row["name"] in definitions:
            raise CLIError("repository label definitions are duplicated")
        definitions[row["name"]] = row
    missing: list[dict[str, str]] = []
    for name, (color, description) in PARENT_MIGRATION_LABEL_DEFINITIONS.items():
        existing = definitions.get(name)
        if existing is None:
            missing.append({"name": name, "color": color, "description": description})
            continue
        if (not isinstance(existing.get("color"), str) or existing["color"].casefold() != color
                or existing.get("description") != description):
            raise CLIError(f"repository label definition {name} has conflicting metadata")
    if any(not isinstance(name, str) for name in definitions):
        raise CLIError("repository label definitions are malformed or duplicated")
    target = list(current)
    for name in ("kind:parent", "phase:integration"):
        if name not in target:
            target.append(name)
    return issue, current, target, missing


def _delivery_parent_label_migration(args: argparse.Namespace, repository: str,
                                     github: GitHub) -> int:
    try:
        issue, current, target, definitions_to_create = _parent_label_migration_plan(
            github, repository, args.issue)
        expected_repo = f"https://api.github.com/repos/{repository}".casefold()
        if current == target and not definitions_to_create:
            _json({"status": "ALREADY_MIGRATED", "parent_issue": 26,
                   "labels_before": current, "labels_after": target,
                   "label_definitions_created": [], "changed": False, "reasons": []})
            return 0
        if not args.apply:
            _json({"status": "PREFLIGHT_READY", "parent_issue": 26,
                   "labels_before": current, "labels_after": target,
                   "label_definitions_to_create": definitions_to_create,
                   "changed": False, "requires_apply": True,
                   "note": "no GitHub state was changed; rerun with --apply to apply this exact migration",
                   "reasons": []})
            return 0
        latest, latest_labels, latest_target, latest_definitions = _parent_label_migration_plan(
            github, repository, 26)
        if latest_labels != current or latest_target != target or latest_definitions != definitions_to_create:
            raise CLIError("parent labels or Issue identity changed after migration preflight")
        for definition in definitions_to_create:
            try:
                github.create_repository_label(
                    definition["name"], definition["color"], definition["description"])
            except GitHubError:
                # A lost response is safe to retry only when the exact named definition now exists.
                reread = {row.get("name"): row for row in github.repository_labels()
                          if isinstance(row, dict)}
                current_definition = reread.get(definition["name"])
                if (not isinstance(current_definition, dict)
                        or not isinstance(current_definition.get("color"), str)
                        or current_definition["color"].casefold() != definition["color"]
                        or current_definition.get("description") != definition["description"]):
                    raise
        verified_definitions = {row.get("name"): row for row in github.repository_labels()
                                if isinstance(row, dict)}
        if any((name not in verified_definitions
                or not isinstance(verified_definitions[name].get("color"), str)
                or verified_definitions[name]["color"].casefold() != color
                or verified_definitions[name].get("description") != description)
               for name, (color, description) in PARENT_MIGRATION_LABEL_DEFINITIONS.items()):
            raise CLIError("GitHub did not confirm all exact P-ASES label definitions")
        latest_issue = github.issue(26)
        latest_rows = latest_issue.get("labels") if isinstance(latest_issue, dict) else None
        latest_issue_labels = ([row.get("name") for row in latest_rows if isinstance(row, dict)]
                               if isinstance(latest_rows, list) else None)
        if (not isinstance(latest_issue, dict) or latest_issue.get("number") != 26 or latest_issue.get("state") != "open"
                or latest_issue.get("pull_request") is not None
                or not isinstance(latest_issue.get("repository_url"), str)
                or latest_issue["repository_url"].casefold() != expected_repo
                or latest_issue_labels != current):
            raise CLIError("parent labels changed during label-definition creation")
        if current != target:
            github.replace_issue_labels(26, target)
        readback = github.issue(26)
        readback_rows = readback.get("labels") if isinstance(readback, dict) else None
        readback_labels = ([row.get("name") for row in readback_rows if isinstance(row, dict)]
                           if isinstance(readback_rows, list) else None)
        if (not isinstance(readback, dict) or readback.get("number") != 26 or readback.get("state") != "open"
                or readback.get("pull_request") is not None
                or not isinstance(readback.get("repository_url"), str)
                or readback["repository_url"].casefold() != expected_repo
                or readback_labels is None or set(readback_labels) != set(target)
                or len(readback_labels) != len(target)):
            raise CLIError("GitHub did not confirm the complete parent label migration")
        _json({"status": "MIGRATED", "parent_issue": 26,
               "labels_before": current, "labels_after": target,
               "label_definitions_created": [row["name"] for row in definitions_to_create],
               "changed": current != target or bool(definitions_to_create), "reasons": []})
        return 0
    except (GitHubError, CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


def _require_parent_user_review_phase(issue: dict[str, Any], issue_number: int) -> None:
    if issue.get("number") != issue_number or issue.get("state") != "open":
        raise CLIError("parent User Review requires the same open parent Issue")
    rows = issue.get("labels")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise CLIError("parent Issue phase labels are malformed")
    labels = [row.get("name") for row in rows]
    if any(not isinstance(label, str) for label in labels):
        raise CLIError("parent Issue phase label is malformed")
    if resolve_issue_kind(issue) is not IssueKind.PARENT:
        raise CLIError("parent Issue kind changed during User Review")
    if parse_phase_labels(labels) is not Phase.USER_REVIEW or parse_attention_labels(labels):
        raise CLIError("parent Issue is no longer in unblocked User Review")


def _advance_parent_to_user_review(github: GitHub, issue_number: int) -> None:
    issue = github.issue(issue_number)
    if issue.get("number") != issue_number or issue.get("state") != "open":
        raise CLIError("parent User Review phase transition needs the same open parent Issue")
    rows = issue.get("labels")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise CLIError("parent Issue phase labels are malformed")
    labels = [row.get("name") for row in rows]
    if any(not isinstance(label, str) for label in labels):
        raise CLIError("parent Issue phase label is malformed")
    if resolve_issue_kind(issue) is not IssueKind.PARENT:
        raise CLIError("parent Issue kind is not parent")
    phase, attention = parse_phase_labels(labels), parse_attention_labels(labels)
    if attention:
        raise CLIError("clear parent waiting/blocked attention before starting User Review")
    if phase is Phase.USER_REVIEW:
        return
    if phase is not Phase.INTEGRATION:
        raise CLIError("parent User Review can start only from the Integration phase")
    next_state = advance(PhaseState(issue_number, IssueKind.PARENT, phase, attention),
                         Phase.USER_REVIEW, integration_passed=True)
    current = github.issue(issue_number)
    current_rows = current.get("labels") if isinstance(current, dict) else None
    current_labels = ([row.get("name") for row in current_rows if isinstance(row, dict)]
                      if isinstance(current_rows, list) else None)
    if (current.get("state") != "open" or current.get("number") != issue_number
            or current_labels != labels):
        raise CLIError("parent Issue phase changed during Integration readback")
    kept = [label for label in labels if not label.startswith(("phase:", "attention:"))]
    kept.append(f"phase:{next_state.phase.value}")
    github.replace_issue_labels(issue_number, kept)
    readback = github.issue(issue_number)
    _require_parent_user_review_phase(readback, issue_number)


def _delivery_parent(args: argparse.Namespace, repository: str, root: Path,
                     github: GitHub) -> int:
    try:
        result, path, verification, acceptance = _read_parent_integration(args, repository, root, github)
        evidence_refs = [str(path), *(row.source_reference for row in (verification, acceptance)
                                      if row is not None)]
        if result.status != "PASS":
            _json({"status": "BLOCKED", "parent_issue": 26,
                   "integration_status": result.status, "integration_sha256": result.sha256,
                   "parent_user_review": "NOT_EVALUATED", "merge_authorized": False,
                   "activation_issued": False, "reasons": list(result.reasons),
                   "remaining_gates": ["parent Integration must PASS before Parent User Review"],
                   "evidence_refs": evidence_refs})
            return 2

        subject = _parent_review_subject_from_integration(result)
        expected_repo_url = f"https://api.github.com/repos/{repository}".casefold()
        issue = github.issue(subject.parent_issue_number)
        if (not isinstance(issue, dict) or issue.get("number") != subject.parent_issue_number or issue.get("state") != "open"
                or issue.get("pull_request") is not None
                or not isinstance(issue.get("repository_url"), str)
                or issue["repository_url"].casefold() != expected_repo_url
                or not isinstance(issue.get("body"), str)):
            raise CLIError("Parent User Review requires the same open parent Issue body readback")
        _advance_parent_to_user_review(github, subject.parent_issue_number)
        issue = github.issue(subject.parent_issue_number)
        if (not isinstance(issue, dict) or issue.get("number") != subject.parent_issue_number or issue.get("state") != "open"
                or issue.get("pull_request") is not None
                or not isinstance(issue.get("repository_url"), str)
                or issue["repository_url"].casefold() != expected_repo_url
                or not isinstance(issue.get("body"), str)):
            raise CLIError("parent Issue changed during User Review phase transition")
        _require_parent_user_review_phase(issue, subject.parent_issue_number)
        parent_body_sha256 = hashlib.sha256(issue["body"].encode("utf-8")).hexdigest()
        parent_adc_sha256, parent_adc_pointer = _parent_adc_authority(github)
        if parent_adc_sha256 != subject.parent_adc_sha256:
            raise CLIError("parent ADC changed after Integration PASS")

        session_path = parent_review_session_path(root, subject)
        candidate = ParentUserReviewSession(
            subject, datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"))
        session = (write_parent_review_session(session_path, candidate) if not session_path.exists()
                   else read_parent_review_session(session_path))
        if session.subject != subject:
            raise UserReviewError("Parent User Review session belongs to stale child merges or Integration")

        def read_snapshot(observed_at: str) -> ParentFeedbackSnapshot:
            comments = github.issue_comments(subject.parent_issue_number)
            events = normalize_github_feedback(issue_comments=comments, pr_comments=(),
                                                pr_reviews=(), diff_comments=())
            ordered = tuple(sorted((row for row in events if row.channel == "issue-comment"),
                                   key=lambda row: (row.channel, row.event_id)))
            return ParentFeedbackSnapshot(subject, ordered, observed_at).validate()

        previous = _latest_parent_feedback_snapshot(root, subject)
        observed_at = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        current = merge_parent_feedback_history(previous, read_snapshot(observed_at))
        identity = github.authenticated_user()
        review = evaluate_parent_user_review(
            subject, session, current.events, allowed_human_user_ids=(identity["id"],))

        second_result, second_path, _second_verification, _second_acceptance = _read_parent_integration(
            args, repository, root, github)
        second_issue = github.issue(subject.parent_issue_number)
        second_adc_sha256, second_adc_pointer = _parent_adc_authority(github)
        second_identity = github.authenticated_user()
        second_observed = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        second_current = merge_parent_feedback_history(previous, read_snapshot(second_observed))
        if (second_result.status != "PASS" or second_result.sha256 != result.sha256
                or second_path != path or second_adc_sha256 != parent_adc_sha256
                or second_adc_pointer != parent_adc_pointer
                or not isinstance(second_issue, dict)
                or second_issue.get("number") != subject.parent_issue_number
                or second_issue.get("state") != "open"
                or second_issue.get("pull_request") is not None
                or not isinstance(second_issue.get("repository_url"), str)
                or second_issue["repository_url"].casefold() != expected_repo_url
                or not isinstance(second_issue.get("body"), str)
                or second_issue.get("labels") != issue.get("labels")
                or hashlib.sha256(second_issue["body"].encode("utf-8")).hexdigest()
                != parent_body_sha256
                or second_identity.get("id") != identity.get("id")
                or feedback_digest(second_current.events) != feedback_digest(current.events)
                or session != read_parent_review_session(session_path)):
            raise CLIError("Parent Issue, ADC, Integration, identity, or feedback changed during User Review")
        _require_parent_user_review_phase(second_issue, subject.parent_issue_number)

        snapshot_path = parent_feedback_snapshot_path(root, current)
        write_parent_feedback_snapshot(snapshot_path, current)
        review_record = {"schema": "PASES_PARENT_USER_REVIEW_RESULT_V1",
                         "subject": subject.as_dict(), "subject_sha256": subject.sha256,
                         "session_sha256": session.sha256, "snapshot_sha256": current.sha256,
                         "result": review.as_dict(), "result_sha256": review.sha256}
        review_path = (Path(root).absolute() / ".p_ases" / "user-review"
                       / str(subject.parent_issue_number) / subject.sha256
                       / f"{review.sha256}-{current.sha256}.result.json")
        _write_immutable(review_path, _canonical(review_record) + b"\n", root=root)
        result_status = ("READY_FOR_EXPLICIT_ACTIVATION_APPROVAL" if review.status == "APPROVED"
                         else "PARENT_USER_REVIEW_" + review.status)
        _json({"status": result_status, "parent_issue": subject.parent_issue_number,
               "integration_status": result.status, "integration_sha256": result.sha256,
               "parent_user_review": review.status, "parent_review_subject": subject.as_dict(),
               "parent_review_subject_sha256": subject.sha256,
               "parent_review_session_sha256": session.sha256,
               "parent_review_result_sha256": review.sha256,
               "merge_authorized": False, "activation_issued": False,
               "reasons": list(review.reasons),
               "remaining_gates": ["activation, merge, and release require separate explicit user authorization"],
               "evidence_refs": [*evidence_refs, str(session_path), str(snapshot_path), str(review_path)]})
        return 0 if review.status == "APPROVED" else 2
    except (ADCError, GitHubError, IntegrationError, UserReviewError, CLIError, OSError, ValueError) as exc:
        return _blocked_result((str(exc),))


def _sha256_argument(text: str) -> str:
    """Accept a complete SHA-256 in either case, because some tools print upper case."""
    if re.fullmatch(r"[0-9a-fA-F]{64}", text) is None:
        raise argparse.ArgumentTypeError("must be a complete SHA-256 with 64 hexadecimal digits")
    return text.lower()


BASE_SHA_HELP = "exact base SHA-40, or `auto` for the bound base or, without a binding, the remote base"


class _CommandParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        """Show an expanded argument with the word that the caller wrote."""
        super().error(message.replace(FOUND, AUTO).replace(repr(FOUND)[1:-1], AUTO))


def _parser() -> argparse.ArgumentParser:
    parser = _CommandParser(prog="python -m p_ases")
    namespaces = parser.add_subparsers(dest="namespace", required=True)

    project = namespaces.add_parser("project", help="read the local project profile")
    project_commands = project.add_subparsers(dest="verb", required=True)
    project_status = project_commands.add_parser("status", help="read profile status without mutation")
    project_status.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    guard = project_commands.add_parser("guard", help="manage the Git hooks that check the approved edit scope")
    guard_commands = guard.add_subparsers(dest="guard_verb", required=True)
    for verb, description in (("install", "add the two hooks; an existing foreign hook is never replaced"),
                              ("status", "read the hooks and the scope snapshot of the current branch"),
                              ("uninstall", "remove only the hooks that P-ASES wrote")):
        guard_verb = guard_commands.add_parser(verb, help=description)
        guard_verb.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    context = namespaces.add_parser("context", help="read Issue and frozen work-binding context")
    context_commands = context.add_subparsers(dest="verb", required=True)
    context_show = context_commands.add_parser("show", help="read current Issue, approved ADC, and binding")
    context_show.add_argument("issue", type=_positive_number)
    context_show.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    context_show.add_argument("--repo", help="repository owner/name; defaults to origin")

    adc = namespaces.add_parser("adc", help="validate and manage Agent Development Contracts")
    adc_commands = adc.add_subparsers(dest="verb", required=True)
    validate = adc_commands.add_parser("validate")
    validate.add_argument("issue", type=_positive_number)
    validate.add_argument("source", type=Path)
    validate.add_argument("--repo", help="repository owner/name; defaults to origin")
    propose = adc_commands.add_parser(
        "propose", help="show the complete contract on its Issue, so that the owner can open it before the approval")
    propose.add_argument("issue", type=_positive_number)
    propose.add_argument("source", type=Path)
    propose.add_argument("--repo", help="repository owner/name; defaults to origin")
    publish = adc_commands.add_parser("publish")
    publish.add_argument("issue", type=_positive_number)
    publish.add_argument("source", type=Path)
    publish.add_argument("--repo", help="repository owner/name; defaults to origin")
    publish.add_argument("--state", choices=("draft", "approved"), default="draft")
    publish.add_argument("--supersede", action="store_true")
    publish.add_argument("--approval-comment-id", type=_positive_number,
                         help="exact owner ADC_SUPERSEDE decision comment ID for the target Issue")
    verify = adc_commands.add_parser("verify")
    verify.add_argument("issue", type=_positive_number)
    verify.add_argument("--repo", help="repository owner/name; defaults to origin")
    restore = adc_commands.add_parser("restore")
    restore.add_argument("issue", type=_positive_number)
    restore.add_argument("destination", type=Path)
    restore.add_argument("--replace", action="store_true",
                         help="replace a different local file after a backup next to it")
    restore.add_argument("--repo", help="repository owner/name; defaults to origin")
    preflight = adc_commands.add_parser(
        "preflight", help="read-only candidate ADC path closure or current-worktree scope audit",
    )
    preflight.add_argument("issue", type=_positive_number)
    preflight_mode = preflight.add_mutually_exclusive_group(required=True)
    preflight_mode.add_argument("--candidate", type=Path, help="exact candidate ADC source file")
    preflight_mode.add_argument("--current-worktree", action="store_true",
                                help="audit committed changes from the current immutable execution start")
    preflight.add_argument("--root", type=Path, required=True, help="repository worktree root")
    preflight.add_argument("--repo", help="repository owner/name; defaults to origin")

    issue = namespaces.add_parser(
        "issue", help="validate Issue graphs and apply foundational phase labels"
    )
    issue_commands = issue.add_subparsers(dest="verb", required=True)
    phase_rebaseline = issue_commands.add_parser(
        "phase-rebaseline", help="compatibility alias for generic current-ADC phase restart"
    )
    phase_rebaseline.add_argument("issue", type=_positive_number)
    phase_rebaseline.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_restart = issue_commands.add_parser(
        "phase-restart", help="apply/recover an exact-ADC-authorized ordinary Issue phase restart"
    )
    phase_restart.add_argument("issue", type=_positive_number)
    phase_restart.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_restart.add_argument("--root", type=Path, required=True,
                                help="bound Issue worktree containing its current ExecutionBinding history")
    phase_epoch_rebaseline = issue_commands.add_parser(
        "phase-epoch-rebaseline", aliases=["epoch-reset"],
        help="apply/recover a current-ADC-authorized execution epoch reset"
    )
    phase_epoch_rebaseline.add_argument("issue", type=_positive_number)
    phase_epoch_rebaseline.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_epoch_rebaseline.add_argument("--root", type=Path, required=True,
                                        help="the exact authorized Issue worktree")
    phase_epoch_rebaseline.add_argument(
        "--restore-local", action="store_true",
        help="recreate both missing local epoch files from the published epoch; never writes to GitHub",
    )
    phase_rework = issue_commands.add_parser(
        "phase-rework", help="apply/recover a current-ADC-authorized verification rework"
    )
    phase_rework.add_argument("issue", type=_positive_number)
    phase_rework.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_rework.add_argument("--root", type=Path, required=True,
                              help="the exact authorized Issue worktree")
    phase_rework.add_argument("--plan", type=Path,
                              help="fresh current-subject Verification Plan input")
    phase_rework.add_argument("--verification", type=Path,
                              help="fresh current-subject Verification result")
    phase_rework.add_argument("--acceptance", type=Path,
                              help="fresh current-subject Acceptance result")
    phase_rework.add_argument("--self-audit", dest="self_audit", type=Path,
                              help="fresh current-subject Self-Audit")
    phase_rework.add_argument("--independent-review", dest="independent_review", type=Path,
                              help="fresh current-subject Independent Review")

    rework = issue_commands.add_parser(
        "verification-rework",
        help="append/recover a bounded exact-HEAD verification-to-execution correction",
    )
    rework.add_argument("issue", type=_positive_number)
    rework.add_argument("--repo", help="repository owner/name; defaults to origin")
    rework.add_argument("--root", type=Path, required=True)
    rework.add_argument("--pr", type=_positive_number, required=True)
    rework.add_argument("--plan", type=Path, required=True,
                        help="current frozen Verification Plan for the failing exact-HEAD evidence")
    rework.add_argument("--evidence", type=Path, required=True,
                        help="exact-HEAD failing V3 independent review or Verification JSON")
    rework.add_argument("--finding-id", required=True,
                        help="unresolved A finding ID or mandatory-check for failed Verification")
    rework.add_argument("--reason", required=True,
                        help="concrete in-scope correction, 1-500 characters")
    validate_plan = issue_commands.add_parser("validate-split")
    validate_plan.add_argument("plan", type=Path)
    validate_plan.add_argument("--repo", help="repository owner/name; defaults to origin")
    split = issue_commands.add_parser("split")
    split.add_argument("plan", type=Path)
    split.add_argument("--repo", help="repository owner/name; defaults to origin")
    split.add_argument("--dry-run", action="store_true")
    advance_issue = issue_commands.add_parser(
        "advance",
        description=(
            "Apply foundational phase-label transitions through integration. This command cannot "
            "certify Review Readiness, User Review, merge, or GitHub Issue closure. Those evidence "
            "and readback steps are delivered by Issues #30 and #31; do not replace them with "
            "caller-supplied pass flags."
        ),
    )
    advance_issue.add_argument("issue", type=_positive_number)
    advance_issue.add_argument("target", choices=CLI_ADVANCE_TARGETS)
    advance_issue.add_argument("--repo", help="repository owner/name; defaults to origin")
    advance_issue.add_argument("--kind", choices=tuple(kind.value for kind in IssueKind), default=None,
                               help="assert the Issue kind; it is decided from the native GitHub relations")
    advance_issue.add_argument("--skip-phase", action="append", default=[], metavar="PHASE=REASON")
    advance_issue.add_argument("--root", type=Path,
                               help="repository root; required for ordinary Issue phase transitions")
    advance_issue.add_argument("--phase-evidence-comment-id", type=_number_or_auto,
                               help="exact PASES_PHASE_DECISION_V1 comment ID for specification/design/ready, or `auto` "
                                    "for the newest one of this transition")
    phase_evidence = issue_commands.add_parser(
        "phase-evidence", help="publish an ADC- and commit-bound specification/design/ready receipt"
    )
    phase_evidence.add_argument("issue", type=_positive_number)
    phase_evidence.add_argument("from_phase", choices=tuple(phase.value for phase in Phase))
    phase_evidence.add_argument("to_phase", choices=(Phase.SPECIFICATION.value, Phase.DESIGN.value, Phase.READY.value))
    phase_evidence.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_evidence.add_argument("--root", type=Path, required=True,
                                help="repository root containing the committed documents")
    phase_evidence.add_argument("--skip-phase", action="append", default=[], metavar="PHASE=REASON")
    phase_reissue = issue_commands.add_parser(
        "phase-reissue", help="append missing current-ADC receipts through the live Issue Phase",
    )
    phase_reissue.add_argument("issue", type=_positive_number)
    phase_reissue.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_reissue.add_argument("--root", type=Path, required=True,
                               help="bound Issue worktree containing its current execution binding")
    scope_record = issue_commands.add_parser(
        "scope-record", help="prepare, finalize, or verify bounded implementation-scope records",
    )
    scope_record_commands = scope_record.add_subparsers(dest="scope_record_verb", required=True)
    scope_prepare = scope_record_commands.add_parser("prepare", help="append a pre-edit scope plan")
    scope_prepare.add_argument("issue", type=_positive_number)
    scope_prepare.add_argument("--plan", type=Path, required=True, help="canonical scope-record input JSON")
    scope_prepare.add_argument("--root", type=Path, required=True, help="bound Issue worktree")
    scope_prepare.add_argument("--repo", help="repository owner/name; defaults to origin")
    scope_finalize = scope_record_commands.add_parser("finalize", help="append the exact post-commit applied record")
    scope_finalize.add_argument("issue", type=_positive_number)
    scope_finalize.add_argument("--plan-comment-id", type=_number_or_auto, required=True,
                                help="comment ID of the scope plan, or `auto` for the newest one")
    scope_finalize.add_argument("--root", type=Path, required=True, help="bound Issue worktree")
    scope_finalize.add_argument("--repo", help="repository owner/name; defaults to origin")
    scope_verify = scope_record_commands.add_parser("verify", help="read and validate the complete scope-record chain")
    scope_verify.add_argument("issue", type=_positive_number)
    scope_verify.add_argument("--root", type=Path, required=True, help="bound Issue worktree")
    scope_verify.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_refresh_ready = issue_commands.add_parser(
        "phase-refresh-ready",
        help="append an exact current-HEAD READY receipt refresh without changing Issue labels",
    )
    phase_refresh_ready.add_argument("issue", type=_positive_number)
    phase_refresh_ready.add_argument("--repo", help="repository owner/name; defaults to origin")
    phase_refresh_ready.add_argument("--root", type=Path, required=True,
                                     help="repository root containing the committed documents")
    integration_check = issue_commands.add_parser("integration-check", help="read back all child merges and parent evidence")
    integration_check.add_argument("parent", type=_positive_number)
    integration_check.add_argument("--verification-comment-id", type=_positive_number,
                                   help="exact Issue #26 comment ID containing Verification evidence")
    integration_check.add_argument("--acceptance-comment-id", type=_positive_number,
                                   help="exact Issue #26 comment ID containing Acceptance evidence")
    integration_check.add_argument("--repo", help="repository owner/name; defaults to origin")
    integration_check.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    verification = namespaces.add_parser("verification", help="freeze Plans and collect exact-subject verification")
    verification_commands = verification.add_subparsers(dest="verb", required=True)
    plan = verification_commands.add_parser("plan", help="validate source inputs and create an immutable Plan")
    plan.add_argument("issue", type=_positive_number)
    plan.add_argument("input", type=Path, help="JSON object with sources, entries, oracles, and tests")
    plan.add_argument("--repo", help="repository owner/name; defaults to origin")
    plan.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    plan_form = verification_commands.add_parser(
        "plan-form", help="write the input of a Plan from the traceability matrix")
    plan_form.add_argument("issue", type=_positive_number)
    plan_form.add_argument("output", type=Path)
    plan_form.add_argument("--environment", required=True, help="name of the environment that runs the commands")
    plan_form.add_argument("--target", help="name of the target; defaults to the environment")
    plan_form.add_argument("--test-command", required=True,
                           help="one command for all tests; a mapped test needs --output PATH in it")
    plan_form.add_argument("--check", type=check_option, action="append", default=[], metavar="KIND=COMMAND",
                           help="a command that gives evidence of this kind for each requirement of the contract")
    plan_form.add_argument("--check-tests", type=check_option, action="append", default=[], metavar="KIND=TEST[,TEST]",
                           help="mapped tests in the run of --test-command that give evidence of this kind")
    plan_form.add_argument("--manual-check", type=check_option, action="append", default=[], metavar="KIND=PROCEDURE",
                           help="a procedure that a person follows for each requirement of the contract")
    plan_form.add_argument("--repo", help="repository owner/name; defaults to origin")
    plan_form.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    collect = verification_commands.add_parser("collect", help="import a typed external execution observation")
    collect.add_argument("issue", type=_positive_number)
    collect.add_argument("pr", type=_number_or_auto)
    collect.add_argument("head", help="exact PR HEAD SHA-40")
    collect.add_argument("plan", type=Path)
    collect.add_argument("observation", type=Path)
    collect.add_argument("--test-results", type=Path,
                         help="PASES_TEST_RESULTS_V1 file; required for test_results evidence")
    collect.add_argument("--output-file", type=Path,
                         help="saved output of the run; an observation without output_sha256 gets its digest")
    collect.add_argument("--repo", help="repository owner/name; defaults to origin")
    collect.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    for verb in ("validate", "final"):
        command = verification_commands.add_parser(verb, help=f"re-evaluate exact-subject Verification ({verb})")
        command.add_argument("issue", type=_positive_number)
        command.add_argument("pr", type=_number_or_auto)
        command.add_argument("head", help="exact PR HEAD SHA-40")
        command.add_argument("plan", type=Path)
        command.add_argument("--repo", help="repository owner/name; defaults to origin")
        command.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    published = verification_commands.add_parser("published", help="read back an exact final-result comment")
    published.add_argument("issue", type=_positive_number)
    published.add_argument("result", type=Path)
    published.add_argument("--repo", help="repository owner/name; defaults to origin")
    published.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    acceptance = namespaces.add_parser("acceptance", help="prepare, validate, publish, and verify artifact Acceptance")
    acceptance_commands = acceptance.add_subparsers(dest="verb", required=True)
    prepare = acceptance_commands.add_parser("prepare", help="create a subject-bound Acceptance observation template")
    prepare.add_argument("issue", type=_positive_number)
    prepare.add_argument("pr", type=_number_or_auto)
    prepare.add_argument("head")
    prepare.add_argument("plan", type=Path)
    prepare.add_argument("artifact_type", choices=sorted(ARTIFACT_TYPES))
    prepare.add_argument("output", type=Path)
    prepare.add_argument("--repo", help="repository owner/name; defaults to origin")
    prepare.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    validate_acceptance = acceptance_commands.add_parser("validate", help="evaluate artifact-specific Acceptance evidence")
    validate_acceptance.add_argument("issue", type=_positive_number)
    validate_acceptance.add_argument("pr", type=_number_or_auto)
    validate_acceptance.add_argument("head")
    validate_acceptance.add_argument("plan", type=Path)
    validate_acceptance.add_argument("artifact_type", choices=sorted(ARTIFACT_TYPES))
    validate_acceptance.add_argument("observations", type=Path)
    validate_acceptance.add_argument("verification", type=Path)
    validate_acceptance.add_argument("--repo", help="repository owner/name; defaults to origin")
    validate_acceptance.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    for verb in ("publish", "verify"):
        command = acceptance_commands.add_parser(verb, help=f"{verb} the exact Acceptance result comment")
        command.add_argument("issue", type=_positive_number)
        command.add_argument("result", type=Path)
        command.add_argument("--repo", help="repository owner/name; defaults to origin")
        command.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    work = namespaces.add_parser("work", help="freeze and recover exact-base work contexts")
    work_commands = work.add_subparsers(dest="verb", required=True)
    base = work_commands.add_parser("base", help="resolve a clean worktree's exact remote base")
    base.add_argument("issue", type=_positive_number)
    base.add_argument("--base-ref", help="explicit base ref; defaults to GitHub repository default branch")
    branch = work_commands.add_parser("branch", help="create or reuse a branch from an exact base SHA")
    branch.add_argument("issue", type=_positive_number)
    branch.add_argument("--base-ref", required=True)
    branch.add_argument("--base-sha", required=True, help=BASE_SHA_HELP)
    branch.add_argument("--branch-ref", required=True)
    bind = work_commands.add_parser("bind", help="freeze the current clean worktree in ExecutionBinding")
    bind.add_argument("issue", type=_positive_number)
    bind.add_argument("--base-ref", required=True)
    bind.add_argument("--base-sha", required=True, help=BASE_SHA_HELP)
    bind.add_argument("--branch-ref", required=True)
    recover = work_commands.add_parser("recover", help="resume the same immutable work binding")
    recover.add_argument("issue", type=_positive_number)
    recover.add_argument("--branch-ref", required=True)
    adoption_plan = work_commands.add_parser(
        "adoption-plan", help="read-only exact-head plan for the one-time Issue #63 / PR #64 epoch adoption")
    adoption_plan.add_argument("issue", type=_positive_number)
    adoption_plan.add_argument("--output", required=True, type=Path,
                               help="create-only canonical prospective adoption plan")
    adoption_apply = work_commands.add_parser(
        "adoption-apply", help="apply/recover only the separately owner-approved exact adoption plan")
    adoption_apply.add_argument("issue", type=_positive_number)
    adoption_apply.add_argument("--plan", required=True, type=Path)
    adoption_apply.add_argument("--authorization-plan", required=True, type=Path)
    adoption_refresh = work_commands.add_parser(
        "adoption-refresh", help="append the exact approved ADC successor bridge for the existing #63 epoch")
    adoption_refresh.add_argument("issue", type=_positive_number)
    for command in (base, branch, bind, recover, adoption_plan, adoption_apply, adoption_refresh):
        command.add_argument("--repo", help="repository owner/name; defaults to origin")
        command.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    pr = namespaces.add_parser("pr", help="ensure an exact open PR and immutable PRBinding")
    pr_commands = pr.add_subparsers(dest="verb", required=True)
    ensure = pr_commands.add_parser("ensure", help="reuse or create one exact Issue PR")
    ensure.add_argument("issue", type=_positive_number)
    ensure.add_argument("--branch-ref", required=True)
    ensure.add_argument("--base-ref", required=True)
    ensure.add_argument("--title", required=True)
    ensure.add_argument("--body-file", type=Path, required=True,
                        help="UTF-8 PR body with one standalone Closes #N or deferred Refs #N line")
    ensure.add_argument("--repo", help="repository owner/name; defaults to origin")
    ensure.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    audit = namespaces.add_parser("audit", help="record subject-bound self-audit and separate review evidence")
    audit_commands = audit.add_subparsers(dest="verb", required=True)
    for verb, label in (("self", "evidence-backed requirement/checklist self-audit"),
                        ("independent", "ingest the unchanged output of the reviewer"),
                        ("self-form", "write the form for the self-audit"),
                        ("review-form", "write the form that the reviewer completes"),
                        ("review-publish", "publish the unchanged output of the reviewer on the pull request")):
        command = audit_commands.add_parser(verb, help=label)
        command.add_argument("issue", type=_positive_number)
        command.add_argument("pr", type=_number_or_auto)
        command.add_argument("head", help="exact PR HEAD SHA-40")
        command.add_argument("plan", type=Path)
        command.add_argument("output" if verb in {"self-form", "review-form"} else "input", type=Path)
        if verb == "independent":
            command.add_argument("--output-sha256", required=True, type=_sha256_argument,
                                 help="SHA-256 of the output file, as the reviewer reported it")
        command.add_argument("--repo", help="repository owner/name; defaults to origin")
        command.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    fill = audit_commands.add_parser(
        "fill-digests", help="add the missing SHA-256 to each evidence file that an audit file names")
    fill.add_argument("input", type=Path)
    fill.add_argument("--repo", help="repository owner/name; defaults to origin")
    fill.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    delivery = namespaces.add_parser("delivery", help="aggregate exact-subject Review Readiness")
    delivery_commands = delivery.add_subparsers(dest="verb", required=True)
    next_step = delivery_commands.add_parser(
        "next", help="list every missing condition before the merge, in order, without a write")
    next_step.add_argument("issue", type=_positive_number)
    next_step.add_argument("--repo", help="repository owner/name; defaults to origin")
    next_step.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    delivery_run = delivery_commands.add_parser(
        "run", help="run the mechanical steps from the Verification Plan to Readiness, and continue them")
    delivery_run.add_argument("issue", type=_positive_number)
    delivery_run.add_argument("--plan-input", type=Path, help="input of the Verification Plan when none is frozen yet")
    delivery_run.add_argument("--environment", action="append", default=[], metavar="NAME",
                              help="an environment of the Plan that this machine is; its commands run here")
    delivery_run.add_argument("--artifact-type", choices=sorted(ARTIFACT_TYPES), help="type of the produced artifact")
    delivery_run.add_argument("--independent-review", type=Path, help="unchanged output file of the reviewer")
    delivery_run.add_argument("--output-sha256", type=_sha256_argument,
                              help="SHA-256 of the output file, as the reviewer reported it")
    delivery_run.add_argument("--dry-run", action="store_true", help="show the steps and write nothing")
    delivery_run.add_argument("--repo", help="repository owner/name; defaults to origin")
    delivery_run.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    readiness = delivery_commands.add_parser("readiness", help="re-read every delivery gate and persist its result")
    readiness.add_argument("issue", type=_positive_number)
    readiness.add_argument("pr", type=_number_or_auto)
    readiness.add_argument("head", help="exact PR HEAD SHA-40")
    readiness.add_argument("plan", type=Path)
    readiness.add_argument("verification", type=Path)
    readiness.add_argument("acceptance", type=Path)
    readiness.add_argument("self_audit", type=Path)
    readiness.add_argument("independent_review", type=Path)
    readiness.add_argument("--repo", help="repository owner/name; defaults to origin")
    readiness.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    gate_policy = delivery_commands.add_parser("gate-policy", help="pin or read the versioned gate for an Issue")
    gate_policy.add_argument("issue", type=_positive_number)
    gate_policy.add_argument("--repo", help="repository owner/name; defaults to origin")
    gate_policy.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    activation_setup = delivery_commands.add_parser(
        "consumer-activation-setup", help="create the consumer Activation Issue and setup PR")
    activation_setup.add_argument("--skip-ruleset", action="store_true",
                                  help="resume after the user explicitly chose to skip an unavailable Ruleset")
    activation_setup.add_argument("--new-setup-pr", action="store_true",
                                  help="give up a merged V2 setup PR that cannot be verified and start a new setup")
    activation_setup.add_argument("--repo", help="repository owner/name; defaults to origin")
    activation_setup.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    activation_verify = delivery_commands.add_parser(
        "consumer-activation-verify", help="verify an admin-merged setup PR and record Activation")
    activation_verify.add_argument("pr", type=_positive_number)
    activation_verify.add_argument("--repo", help="repository owner/name; defaults to origin")
    activation_verify.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    activation_preflight = delivery_commands.add_parser(
        "consumer-activation-preflight", help="read-only Consumer Activation and Ruleset preflight")
    activation_preflight.add_argument("--repo", help="repository owner/name; defaults to origin")
    activation_preflight.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    ruleset_plan = delivery_commands.add_parser(
        "consumer-activation-ruleset-plan", help="write a canonical, read-only Ruleset plan")
    ruleset_plan.add_argument("--output", required=True, type=Path, help="path for the canonical plan JSON")
    ruleset_plan.add_argument("--repo", help="repository owner/name; defaults to origin")
    ruleset_plan.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    ruleset_apply = delivery_commands.add_parser(
        "consumer-activation-ruleset-apply", help="apply one exact owner-approved Ruleset plan")
    ruleset_apply.add_argument("--plan", required=True, type=Path, help="canonical Ruleset plan JSON")
    ruleset_apply.add_argument("--owner-decision-comment-id", type=_positive_number,
                       help="comment ID of the V3 owner decision for this plan")
    ruleset_apply.add_argument("--approval-comment-id", type=_positive_number,
                       help="comment ID of the two-line approval for this plan")
    ruleset_apply.add_argument("--repo", help="repository owner/name; defaults to origin")
    ruleset_apply.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    owner_plan = delivery_commands.add_parser(
        "owner-authorize-plan", help="read live GitHub subjects and write an immutable owner authorization plan")
    owner_plan.add_argument("operation", choices=(
        "ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR", "RULESET_PLAN_APPLY", "USER_REVIEW",
        "USER_REVIEW_REWORK", "USER_REVIEW_REWORK_RECOVERY", "PR_MERGE", "ISSUE_CLOSE",
        "EXECUTION_ADOPTION"))
    owner_plan.add_argument("--subject-file", type=Path,
                            help="exact candidate ADC bytes for ADC_APPROVE, ADC_SUPERSEDE, or ADC_POINTER_REPAIR")
    owner_plan.add_argument("--attach-contract", action="store_true",
                            help="request the approval of a contract without a link; the agent attaches the file")
    owner_plan.add_argument("--ruleset-plan", type=Path, help="canonical Ruleset plan for RULESET_PLAN_APPLY")
    owner_plan.add_argument("--adoption-plan", type=Path,
                            help="complete exact-HEAD Issue #63 / PR #64 adoption plan")
    owner_plan.add_argument("--session", type=Path, help="exact User Review session for USER_REVIEW")
    owner_plan.add_argument("--readiness", type=Path, help="exact PASS Readiness result for USER_REVIEW")
    owner_plan.add_argument("--feedback-snapshot", type=Path,
                            help="pre-decision feedback snapshot for USER_REVIEW")
    owner_plan.add_argument("--original-rework-plan", type=Path,
                            help="exact original USER_REVIEW_REWORK plan for Issue #81 recovery")
    owner_plan.add_argument("--solo-owner-setup-review", action="store_true",
                            help="select explicit owner review for a Ruleset-skip V3 Setup PR only")
    owner_plan.add_argument("--pr", type=_positive_number, help="exact PR number for PR_MERGE")
    owner_plan.add_argument("--head", help="exact current PR HEAD SHA-40 for PR_MERGE")
    owner_plan.add_argument("--exception-completion-id", type=_positive_number,
                            help="exact applied Owner Exception completion that selected merge")
    owner_plan.add_argument("--target-issue", type=_positive_number,
                            help="ordinary Issue for ADC/User Review, or Issue closed by PR_MERGE")
    owner_plan.add_argument("--delivery-plan", type=Path,
                            help="frozen Verification Plan for ordinary PR_MERGE")
    owner_plan.add_argument("--verification", type=Path,
                            help="current Verification for ordinary PR_MERGE")
    owner_plan.add_argument("--acceptance", type=Path,
                            help="current Acceptance for ordinary PR_MERGE")
    owner_plan.add_argument("--self-audit", type=Path,
                            help="current Self-Audit for ordinary PR_MERGE")
    owner_plan.add_argument("--independent-review", type=Path,
                            help="current Independent Review for ordinary PR_MERGE")
    owner_plan.add_argument("--user-review-record", type=Path,
                            help="approved User Review result for ordinary PR_MERGE")
    owner_plan.add_argument("--from-records", action="store_true",
                            help="read the identifiers of USER_REVIEW, USER_REVIEW_REWORK, or PR_MERGE from the "
                                 "records of --target-issue")
    owner_plan.add_argument("--output", required=True, type=Path, help="create-only canonical plan path")
    owner_plan.add_argument("--repo", help="repository owner/name; defaults to origin")
    owner_plan.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    owner_confirm = delivery_commands.add_parser(
        "owner-authorize-confirm", help="record the owner's approval of one exact plan in an interactive terminal")
    owner_confirm.add_argument("--plan", required=True, type=Path, help="exact canonical owner authorization plan")
    owner_confirm.add_argument("--repo", help="repository owner/name; defaults to origin")
    owner_confirm.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    owner_commit = delivery_commands.add_parser(
        "owner-authorize-commit", help="commit one exact ordinary-Issue plan after standard-host owner approval")
    owner_commit.add_argument("--plan", required=True, type=Path, help="exact canonical owner authorization plan")
    owner_commit.add_argument("--from-records", action="store_true",
                              help="read the other files of a User Review or merge plan from the saved records")
    owner_commit.add_argument("--subject-file", type=Path, help="same ADC source used by ADC_SUPERSEDE plan")
    owner_commit.add_argument("--ruleset-plan", type=Path, help="same canonical Ruleset plan used for approval")
    owner_commit.add_argument("--adoption-plan", type=Path,
                              help="same immutable exact-HEAD adoption plan")
    owner_commit.add_argument("--session", type=Path, help="same immutable User Review session")
    owner_commit.add_argument("--readiness", type=Path,
                              help="same User Review or fresh PR #64 Final Delivery Readiness")
    owner_commit.add_argument("--feedback-snapshot", type=Path,
                              help="same pre-decision complete feedback snapshot")
    owner_commit.add_argument("--original-rework-plan", type=Path,
                              help="same exact original USER_REVIEW_REWORK plan for recovery")
    owner_commit.add_argument("--delivery-plan", type=Path, help="frozen Verification Plan for PR #64 merge")
    owner_commit.add_argument("--verification", type=Path, help="PASS Verification result for PR #64 merge")
    owner_commit.add_argument("--acceptance", type=Path, help="completed Acceptance record for PR #64 merge")
    owner_commit.add_argument("--self-audit", type=Path, help="completed self-audit for PR #64 merge")
    owner_commit.add_argument("--independent-review", type=Path,
                              help="independent review evidence for PR #64 merge")
    owner_commit.add_argument("--user-review-record", type=Path,
                              help="approved User Review record for PR #64 merge")
    owner_commit.add_argument("--repo", help="repository owner/name; defaults to origin")
    owner_commit.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    owner_push = delivery_commands.add_parser(
        "owner-authorize-push", help="push the one approved Issue #81 bootstrap rework commit")
    owner_push.add_argument("--plan", required=True, type=Path,
                            help="exact approved USER_REVIEW_REWORK or recovery plan")
    owner_push.add_argument("--session", required=True, type=Path,
                            help="exact immutable User Review session")
    owner_push.add_argument("--readiness", required=True, type=Path,
                            help="exact PASS Readiness for the historical review subject")
    owner_push.add_argument("--feedback-snapshot", required=True, type=Path,
                            help="complete pre-decision feedback snapshot")
    owner_push.add_argument("--original-rework-plan", type=Path,
                             help="exact original USER_REVIEW_REWORK plan for recovery push")
    owner_push.add_argument("--repo", help="repository owner/name; defaults to origin")
    owner_push.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    owner_resume = delivery_commands.add_parser(
        "owner-authorize-resume", help="reconcile an owner decision and resume only its exact pending operation")
    owner_resume.add_argument("--plan", required=True, type=Path)
    owner_resume.add_argument("--subject-file", type=Path,
                              help="same candidate ADC bytes for ADC_POINTER_REPAIR resume")
    owner_resume.add_argument("--session", type=Path, help="exact User Review session for USER_REVIEW recovery")
    owner_resume.add_argument("--readiness", type=Path, help="current PASS Readiness for USER_REVIEW recovery")
    owner_resume.add_argument("--feedback-snapshot", type=Path,
                              help="exact complete feedback snapshot for USER_REVIEW_REWORK recovery")
    owner_resume.add_argument("--original-rework-plan", type=Path,
                              help="exact original USER_REVIEW_REWORK plan for recovery reconciliation")
    owner_resume.add_argument("--repo", help="repository owner/name; defaults to origin")
    owner_resume.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    admin_plan = delivery_commands.add_parser(
        "consumer-activation-admin-plan", help="create a Ruleset plan with local isolated device auth")
    admin_plan.add_argument("--output", required=True, type=Path)
    admin_plan.add_argument("--auth-mode", choices=("isolated-gh-device",), default="isolated-gh-device",
                             help="the only supported mode is isolated browser device authentication")
    admin_plan.add_argument("--repo", help="repository owner/name; defaults to origin")
    admin_plan.add_argument("--root", type=Path, help="repository root; defaults to current checkout")
    admin_apply = delivery_commands.add_parser(
        "consumer-activation-admin-apply", help="apply an exact-approved Ruleset plan with local isolated device auth")
    admin_apply.add_argument("--plan", required=True, type=Path)
    admin_apply.add_argument("--owner-decision-comment-id", type=_positive_number,
                       help="comment ID of the V3 owner decision for this plan")
    admin_apply.add_argument("--approval-comment-id", type=_positive_number,
                       help="comment ID of the two-line approval for this plan")
    admin_apply.add_argument("--auth-mode", choices=("isolated-gh-device",), default="isolated-gh-device",
                             help="the only supported mode is isolated browser device authentication")
    admin_apply.add_argument("--repo", help="repository owner/name; defaults to origin")
    admin_apply.add_argument("--root", type=Path, help="repository root; defaults to current checkout")
    bootstrap = delivery_commands.add_parser("bootstrap-check", help="evaluate the separate migration Bootstrap gate")
    bootstrap.add_argument("issue", type=_positive_number)
    bootstrap.add_argument("pr", type=_positive_number)
    bootstrap.add_argument("--self-review-comment", type=_positive_number,
                           help="legacy option, accepted and ignored by the Bootstrap technical gate")
    bootstrap.add_argument("--independent-review-comment", type=_positive_number,
                           help="legacy option, accepted and ignored by the Bootstrap technical gate")
    bootstrap.add_argument("--unverified-host", action="append", default=[],
                           help="host/environment not verified; use 'none' when no host remains unverified")
    bootstrap.add_argument("--repo", help="repository owner/name; defaults to origin")
    bootstrap.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    final = delivery_commands.add_parser("final", help="re-read User Review, GitHub review, checks, and branch protection")
    final.add_argument("issue", type=_positive_number)
    final.add_argument("pr", type=_number_or_auto)
    final.add_argument("head", help="exact current PR HEAD SHA-40")
    final.add_argument("plan", type=Path)
    final.add_argument("verification", type=Path)
    final.add_argument("acceptance", type=Path)
    final.add_argument("self_audit", type=Path)
    final.add_argument("independent_review", type=Path)
    final.add_argument("readiness", type=Path)
    final.add_argument("user_review_record", type=Path)
    final.add_argument("--repo", help="repository owner/name; defaults to origin")
    final.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    finalize = delivery_commands.add_parser("finalize", help="verify ordinary closure or complete a deferred Issue close")
    finalize.add_argument("issue", type=_positive_number)
    finalize.add_argument("pr", type=_number_or_auto)
    finalize.add_argument("--repo", help="repository owner/name; defaults to origin")
    finalize.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    parent_final = delivery_commands.add_parser("parent", help="evaluate parent integration and its User Review gates")
    parent_final.add_argument("issue", type=_positive_number)
    parent_final.add_argument("--verification-comment-id", type=_positive_number,
                              help="exact Issue #26 comment ID containing external typed Verification evidence")
    parent_final.add_argument("--acceptance-comment-id", type=_positive_number,
                              help="exact Issue #26 comment ID containing external typed Acceptance evidence")
    parent_final.add_argument("--repo", help="repository owner/name; defaults to origin")
    parent_final.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    parent_evidence = delivery_commands.add_parser(
        "parent-evidence", help="publish exact-main GitHub Actions provenance to Issue #26")
    parent_evidence.add_argument("issue", type=_positive_number)
    parent_evidence.add_argument("kind", choices=("verification", "acceptance"))
    parent_evidence.add_argument("run_id", type=_positive_number,
                                 help="completed trusted GitHub Actions run ID for the current main SHA")
    parent_evidence.add_argument("--repo", help="repository owner/name; defaults to origin")
    parent_evidence.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    parent_labels = delivery_commands.add_parser(
        "parent-migrate-labels", help="preflight the legacy parent #26 P-ASES labels")
    parent_labels.add_argument("issue", type=_positive_number)
    parent_labels.add_argument("--apply", action="store_true",
                               help="apply the exact preflighted labels after Issue and label readback")
    parent_labels.add_argument("--repo", help="repository owner/name; defaults to origin")
    parent_labels.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    user_review = namespaces.add_parser("user-review", help="start, synchronize, or inspect exact-subject human review")
    user_review_commands = user_review.add_subparsers(dest="verb", required=True)
    for verb in ("start", "sync", "status"):
        command = user_review_commands.add_parser(verb)
        command.add_argument("issue", type=_positive_number)
        command.add_argument("pr", type=_number_or_auto)
        command.add_argument("head", help="exact current PR HEAD SHA-40")
        command.add_argument("plan", type=Path)
        command.add_argument("readiness", type=Path)
        command.add_argument(
            "--kind", choices=tuple(kind.value for kind in IssueKind), default=None,
            help="assert the Issue kind; it is decided from the native GitHub relations",
        )
        if verb == "sync":
            command.add_argument("--new-scope", action="store_true",
                                 help="route explicitly triaged new scope back to requirements")
        if verb in {"sync", "status"}:
            command.add_argument("--rework-plan", type=Path,
                                 help="exact approved USER_REVIEW_REWORK plan for V5 CHANGES_REQUESTED sync")
            command.add_argument("--session", type=Path,
                                 help="exact immutable User Review session for USER_REVIEW_REWORK")
            command.add_argument("--feedback-snapshot", type=Path,
                                 help="full pre-decision feedback snapshot for USER_REVIEW_REWORK")
            command.add_argument("--recovery-plan", type=Path,
                                 help="exact approved USER_REVIEW_REWORK_RECOVERY plan")
            command.add_argument("--original-rework-plan", type=Path,
                                 help="exact original USER_REVIEW_REWORK plan for recovery")
        command.add_argument("--repo", help="repository owner/name; defaults to origin")
        command.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    record_chat = user_review_commands.add_parser("record", help="record a host-attested direct chat decision")
    record_chat.add_argument("issue", type=_positive_number)
    record_chat.add_argument("pr", type=_positive_number)
    record_chat.add_argument("event_file", type=Path,
                             help="host payload is not trusted by the CLI; use a verified host adapter")
    record_chat.add_argument("--repo", help="repository owner/name; defaults to origin")
    record_chat.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    recovery = namespaces.add_parser("recovery", help="plan or apply a separately owner-authorized recovery")
    recovery_commands = recovery.add_subparsers(dest="verb", required=True)
    recovery_diagnose = recovery_commands.add_parser(
        "diagnose", help="read independently available recovery evidence without writes")
    recovery_diagnose.add_argument("issue", type=_positive_number)
    recovery_diagnose.add_argument("--pr", type=_positive_number,
                                   help="exact PR number; defaults to the latest local PRBinding when available")
    recovery_diagnose.add_argument("--repo", help="repository owner/name; defaults to origin")
    recovery_diagnose.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    recovery_plan = recovery_commands.add_parser("plan", help="create a read-only exact-subject Recovery authorization plan")
    recovery_plan.add_argument("issue", type=_positive_number)
    recovery_plan.add_argument("pr", type=_positive_number)
    recovery_plan.add_argument("target_phase", choices=tuple(phase.value for phase in Phase if phase is not Phase.CLOSED))
    recovery_plan.add_argument("--allowed-path", action="append", default=[],
                               help="one repository-relative path permitted by the owner scope")
    recovery_plan.add_argument("--blocker", action="append", required=True,
                               help="observed blocker; repeat for each independently recorded fact")
    recovery_plan.add_argument("--expires-at", required=True, help="canonical UTC expiry timestamp")
    recovery_plan.add_argument("--output", required=True, type=Path, help="create-only canonical owner plan")
    recovery_plan.add_argument("--repo", help="repository owner/name; defaults to origin")
    recovery_plan.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    recovery_plan_exception = recovery_commands.add_parser(
        "exception-plan", help="create a read-only exact-subject Owner Exception authorization plan")
    recovery_plan_exception.add_argument("action", choices=("continue", "complete"))
    recovery_plan_exception.add_argument("issue", type=_positive_number)
    recovery_plan_exception.add_argument("pr", type=_positive_number, nargs="?")
    recovery_plan_exception.add_argument("--pre-pr-base", help="base ref for continuation before a PR exists")
    recovery_plan_exception.add_argument("--target-phase", choices=tuple(
        phase.value for phase in Phase if phase is not Phase.CLOSED))
    recovery_plan_exception.add_argument("--gate", action="append", default=[],
                                         help="one gate to observe; repeat for each gate")
    recovery_plan_exception.add_argument("--reason", required=True,
                                         help="why this exact exception is requested")
    recovery_plan_exception.add_argument("--residual-risk", action="append", required=True,
                                         help="remaining risk; repeat for each risk")
    recovery_plan_exception.add_argument("--allowed-path", action="append", default=[],
                                         help="one repository-relative follow-up path")
    recovery_plan_exception.add_argument("--expires-at", required=True,
                                         help="canonical UTC expiry timestamp")
    recovery_plan_exception.add_argument("--pr-disposition", choices=("merge", "no_merge"),
                                         help="explicit PR merge or no-merge choice for completion")
    recovery_plan_exception.add_argument("--follow-up",
                                         help="exact follow-up owner/action for completion")
    recovery_plan_exception.add_argument("--output", required=True, type=Path,
                                         help="create-only canonical owner plan")
    recovery_plan_exception.add_argument("--repo", help="repository owner/name; defaults to origin")
    recovery_plan_exception.add_argument("--root", type=Path,
                                         help="repository root; defaults to the current checkout")
    recovery_apply_exception = recovery_commands.add_parser(
        "exception-apply", help="apply one exact OWNER_EXCEPTION_* decision")
    recovery_apply_exception.add_argument("--plan", required=True, type=Path,
                                          help="exact canonical OWNER_EXCEPTION_* plan")
    recovery_apply_exception.add_argument("--approval-comment-id", required=True, type=_positive_number,
                                          help="directly read-back Owner Decision comment ID")
    recovery_apply_exception.add_argument("--repo", help="repository owner/name; defaults to origin")
    recovery_apply_exception.add_argument("--root", type=Path,
                                          help="repository root; defaults to the current checkout")
    recovery_apply_close = recovery_commands.add_parser(
        "exception-close-apply", help="apply one exact ISSUE_CLOSE decision after merged-PR readback")
    recovery_apply_close.add_argument("--plan", required=True, type=Path,
                                      help="exact canonical ISSUE_CLOSE authorization plan")
    recovery_apply_close.add_argument("--approval-comment-id", required=True, type=_positive_number,
                                      help="directly read-back V4 ISSUE_CLOSE decision comment ID")
    recovery_apply_close.add_argument("--repo", help="repository owner/name; defaults to origin")
    recovery_apply_close.add_argument("--root", type=Path,
                                      help="repository root; defaults to the current checkout")
    recovery_apply = recovery_commands.add_parser("apply", help="apply one exact OWNER_RECOVERY decision")
    recovery_apply.add_argument("--plan", required=True, type=Path, help="exact canonical OWNER_RECOVERY plan")
    recovery_apply.add_argument("--approval-comment-id", required=True, type=_positive_number,
                                help="directly read-back Owner Decision comment ID")
    recovery_apply.add_argument("--repo", help="repository owner/name; defaults to origin")
    recovery_apply.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")

    docs = namespaces.add_parser("docs", help="validate and deterministically format canonical Markdown docs")
    docs_commands = docs.add_subparsers(dest="verb", required=True)
    docs_validate = docs_commands.add_parser("validate", help="validate document structure, links, and traceability")
    docs_validate.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    docs_format = docs_commands.add_parser("format", help="number headings and refresh contents maps")
    mode = docs_format.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="atomically write deterministic formatting")
    mode.add_argument("--check", action="store_true", help="report formatting drift without writing")
    docs_format.add_argument("--root", type=Path, help="repository root; defaults to the current checkout")
    return parser


def main(argv: list[str] | None = None) -> int:
    with read_operation(), conditional_reads():
        return _main(argv)


def _main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(expand_auto(sys.argv[1:] if argv is None else list(argv)))
    checkout = Path(getattr(args, "root", None) or ".")
    use_local_objects(checkout)
    words = (args.namespace, getattr(args, "verb", None), getattr(args, "scope_record_verb", None))
    with command_reads("-".join(word for word in words if word)), saved_read_names(checkout):
        return _run(args)


def _run(args: argparse.Namespace) -> int:
    try:
        if args.namespace == "project":
            if args.verb == "guard":
                action = {"install": install_guard, "status": guard_status, "uninstall": uninstall_guard}
                result = action[args.guard_verb](_runtime_root(args))
                _json(result)
                return 0 if args.guard_verb != "install" or result["status"] == "INSTALLED" else 2
            return _project_status(_runtime_root(args))
        if args.namespace == "context":
            root = _runtime_root(args)
            repository = args.repo or discover_repository(root)
            try:
                return _context_show(args.issue, repository, root, operation_client(GitHub(repository)))
            except (OSError, ValueError) as exc:
                hidden = _without_workspace_path(str(exc), root)
                if hidden == str(exc):
                    raise
                raise CLIError(hidden) from None

        if args.namespace in {"work", "pr", "audit", "delivery", "user-review", "recovery"}:
            root = _runtime_root(args)
            repository = args.repo or discover_repository(root)
            github = operation_client(GitHub(repository))
            _fill_from_records(args, repository, root, github)
            if args.namespace == "recovery":
                from .owner_recovery import (
                    apply_exception, apply_recovery, diagnose_recovery, plan_exception, plan_recovery,
                )
                if args.verb == "diagnose":
                    _json(diagnose_recovery(
                        github, root, issue_number=args.issue, pr_number=args.pr,
                    ))
                    return 0
                if args.verb == "exception-plan":
                    operation = ("OWNER_EXCEPTION_CONTINUE" if args.action == "continue"
                                 else "OWNER_EXCEPTION_COMPLETE")
                    if operation == "OWNER_EXCEPTION_CONTINUE" and args.target_phase is None:
                        raise CLIError("exception continuation requires --target-phase")
                    if operation == "OWNER_EXCEPTION_COMPLETE" and args.target_phase is not None:
                        raise CLIError("exception completion does not accept --target-phase")
                    plan = plan_exception(
                        github, root, operation=operation, issue_number=args.issue, pr_number=args.pr,
                        gates=sorted(set(args.gate)), reason=args.reason,
                        residual_risks=sorted(set(args.residual_risk)), allowed_paths=sorted(set(args.allowed_path)),
                        expires_at=args.expires_at, output=args.output, target_phase=args.target_phase,
                        pre_pr_base_ref=args.pre_pr_base,
                        pr_disposition=args.pr_disposition, follow_up=args.follow_up,
                    )
                    details = plan["details"]
                    _json({"status": "PLANNED", "operation": operation, "output": str(args.output),
                           "repository": repository, "issue": args.issue, "pr": args.pr,
                           "head": plan["pr_head_sha40"], "plan_sha256": plan["plan_sha256"],
                           "subject_sha256": plan["subject_sha256"],
                           **_approval_request(root, plan, *_request_text(args, repository, root, github, plan)),
                           "target_phase": details["target_phase"], "gates": details["gates"],
                           "allowed_paths": details["allowed_paths"],
                           "residual_risks": details["residual_risks"],
                           "quality_status": "NOT_RUN", "exception_status": details["exception_status"],
                           "prohibited_operations": details["prohibited_operations"]})
                    return 0
                if args.verb == "exception-apply":
                    plan = read_authorization_plan(args.plan)
                    result = apply_exception(
                        github, root, plan, approval_comment_id=args.approval_comment_id,
                    )
                    _json({"issue": plan["target_issue_number"], "pr": plan["pr_number"],
                           "head": plan["pr_head_sha40"], **result,
                           "merge_authorized": False, "issue_close_authorized": False,
                           "activation_authorized": False})
                    return 0 if result["status"] in {
                        "EXCEPTION_CONTINUED", "EXCEPTION_COMPLETED", "NOOP",
                    } else 2
                if args.verb == "exception-close-apply":
                    plan = read_authorization_plan(args.plan)
                    result = _apply_authorized_exception_issue_close(
                        args, repository, root, github, plan, args.approval_comment_id,
                    )
                    _json(result)
                    return 0 if result["status"] in {"ISSUE_CLOSED", "NOOP"} else 2
                if args.verb == "plan":
                    plan = plan_recovery(
                        github, root, issue_number=args.issue, pr_number=args.pr,
                        target_phase=args.target_phase, allowed_paths=args.allowed_path,
                        blockers=args.blocker, expires_at=args.expires_at, output=args.output,
                    )
                    details = plan["details"]
                    _json({"status": "PLANNED", "operation": "OWNER_RECOVERY",
                           "output": str(args.output), "repository": repository,
                           "issue": args.issue, "pr": args.pr,
                           "head": plan["pr_head_sha40"], "plan_sha256": plan["plan_sha256"],
                           "subject_sha256": plan["subject_sha256"],
                           **_approval_request(root, plan, *_request_text(args, repository, root, github, plan)),
                           "target_phase": details["target_phase"],
                           "allowed_paths": details["allowed_paths"],
                           "blockers": details["blockers"],
                           "quality_status": "NOT_RUN", "prohibited_operations": details["prohibited_operations"]})
                    return 0
                plan = read_authorization_plan(args.plan)
                result = apply_recovery(
                    github, root, plan, approval_comment_id=args.approval_comment_id,
                )
                _json({"issue": plan["target_issue_number"], "pr": plan["pr_number"],
                       "head": plan["pr_head_sha40"], **result,
                       "merge_authorized": False, "issue_close_authorized": False,
                       "activation_authorized": False})
                return 0 if result["status"] in {"RECOVERY_AUTHORIZED", "NOOP"} else 2
            if args.namespace == "work":
                return _work_command(args, repository, root, github)
            if args.namespace == "pr":
                if args.verb != "ensure":
                    raise CLIError("unknown PR command")
                return _pr_ensure(args, repository, root, github)
            if args.namespace == "audit":
                if args.verb == "self":
                    return _audit_self(args, repository, root, github)
                if args.verb == "self-form":
                    return _self_form(args, repository, root, github)
                if args.verb == "fill-digests":
                    return _fill_digests(args, root)
                if args.verb == "review-form":
                    return _review_form(args, repository, root, github)
                if args.verb == "review-publish":
                    return _review_publish(args, repository, root, github)
                return _audit_independent(args, repository, root, github)
            if args.namespace == "delivery" and args.verb == "owner-authorize-plan":
                return _owner_authorization_plan_command(args, repository, root, github)
            if args.namespace == "delivery" and args.verb == "owner-authorize-confirm":
                return _owner_authorization_confirm_command(args, root)
            if args.namespace == "delivery" and args.verb == "owner-authorize-commit":
                return _owner_authorization_commit_command(args, repository, root, github)
            if args.namespace == "delivery" and args.verb == "owner-authorize-push":
                return _owner_authorization_push_command(args, repository, root, github)
            if args.namespace == "delivery" and args.verb == "owner-authorize-resume":
                return _owner_authorization_resume_command(args, repository, root, github)
            if args.namespace == "user-review":
                if args.verb == "record":
                    return _user_review_record(args)
                return _user_review_run(args, repository, root, github)
            if args.verb == "gate-policy":
                return _delivery_gate_policy(args, repository, root, github)
            if args.verb == "consumer-activation-setup":
                options = {"new_setup_pr": True} if args.new_setup_pr else {}
                try:
                    if args.skip_ruleset and args.new_setup_pr:
                        raise ConsumerActivationError("--new-setup-pr cannot be used with --skip-ruleset")
                    if args.skip_ruleset:
                        if activation_skip_requires_admin(root, github):
                            with temporary_admin_client(repository) as admin:
                                result = setup_consumer_activation(
                                    root, github, skip_ruleset=True, policy_github=admin, **options)
                        else:
                            result = setup_consumer_activation(root, github, skip_ruleset=True, **options)
                    elif activation_setup_requires_admin(root):
                        try:
                            with temporary_admin_client(repository) as admin:
                                result = setup_consumer_activation(root, github, policy_github=admin, **options)
                        except AdminAuthError:
                            result = setup_consumer_activation(root, github, probe_ruleset=True, **options)
                    else:
                        result = setup_consumer_activation(root, github, **options)
                    _json(result)
                    return 0 if result.get("status") == "ACTIVE" else 2
                except (ConsumerActivationError, AdminAuthError, ProfileError) as exc:
                    review_mode = "unknown"
                    checks_verified = False
                    try:
                        profile = load_profile(root)
                        review_mode = profile.final_delivery_review_mode
                        checks_verified = bool(profile.required_checks) and all(
                            app_id is not None for _name, app_id in profile.required_checks)
                    except ProfileError:
                        pass
                    _json({"status": "BLOCKED", "stage": "DISCOVER_AND_PREFLIGHT",
                           "repository": repository, "issue": getattr(args, "issue", None),
                           "required_setting_inventory": activation_setting_inventory(
                               review_mode, required_checks_verified=checks_verified, blocked=True),
                           "reasons": [str(exc)]})
                    return 2
            if args.verb == "consumer-activation-verify":
                try:
                    if discover_repository(root).casefold() != repository.casefold():
                        raise ConsumerActivationError("GitHub repository does not match the active workspace origin")
                    if activation_pr_requires_admin(github, args.pr):
                        with temporary_admin_client(repository) as admin:
                            record, comment_id = verify_and_record_activation(
                                github, args.pr, root=root, policy_github=admin,
                            )
                    else:
                        record, comment_id = verify_and_record_activation(github, args.pr, root=root)
                    _json({"status": "ACTIVATED", "repository": repository,
                           "issue": record.activation_issue_number, "pr": args.pr,
                           "activation_comment_id": comment_id, "activated_at": record.activated_at,
                           "activation_sha256": record.sha256,
                           "required_setting_inventory": activation_setting_inventory(
                               record.review_mode or "external_reviewer",
                               required_checks_verified=bool(record.required_check_runs),
                               policy_verified=record.schema_version == 2,
                               ruleset_skipped=record.schema_version == 3)})
                    return 0
                except ConsumerActivationError as exc:
                    return _blocked_result((str(exc),))
            if args.verb in {"consumer-activation-admin-plan", "consumer-activation-admin-apply"}:
                try:
                    authorized_plan_sha: str | None = None
                    if args.verb == "consumer-activation-admin-apply":
                        try:
                            plan, _decision_id = _ruleset_operation_plan(
                                github, args.plan, args.owner_decision_comment_id, args.approval_comment_id)
                        except OwnerDecisionError as exc:
                            if "missing exact owner operation/subject" in str(exc):
                                _json({"status": "PENDING_APPROVAL", "stage": "AWAIT_OWNER_POLICY_DECISION",
                                       "plan_path": str(args.plan), "reasons": [str(exc)]})
                                return 2
                            raise
                        _verify_activation_plan_checkpoint(root, repository, plan)
                        authorized_plan_sha = plan["plan_sha256"]
                    with temporary_admin_client(repository, auth_mode=args.auth_mode) as admin:
                        profile = load_profile(root)
                        if profile.activation_issue_number != 57:
                            raise CLIError("temporary Admin target must match configured Activation #57")
                        identity = admin.authenticated_user()
                        metadata = admin.repository_metadata()
                        owner = metadata.get("owner") if isinstance(metadata, dict) else None
                        owner_id = owner.get("id") if isinstance(owner, dict) else None
                        login = owner.get("login") if isinstance(owner, dict) else None
                        if (metadata.get("id") != 1401910271
                                or metadata.get("full_name") != repository
                                or not isinstance(owner, dict) or owner.get("type") != "User"
                                or owner_id != 3744776 or identity.get("id") != owner_id
                                or identity.get("type") != "User"
                                or identity.get("login", "").casefold() != login.casefold()
                                or metadata.get("permissions", {}).get("admin") is not True
                                or admin.collaborator_permission(login).get("permission") != "admin"):
                            raise CLIError("temporary administrator identity/permission mismatch")
                        branch = metadata.get("default_branch")
                        if not isinstance(branch, str):
                            raise CLIError("default branch is unavailable")
                        # Policy reads are centralized in build_ruleset_plan and
                        # apply_ruleset_plan via _read_policy -> assess_branch_policy.
                        # That path may accept a legacy-protection 404 only when
                        # branch, Ruleset inventory, effective rules and details
                        # independently prove NOT_CONFIGURED; 403/incomplete reads
                        # stay fail-closed. Do not make this probe successful-only.
                        if (args.verb == "consumer-activation-admin-apply"
                                and plan["diff"]["operation"] == "noop"):
                            current = build_ruleset_plan(
                                root, admin, profile_ref=plan.get("profile_ref"),
                                activation_binding=plan.get("activation_binding"),
                            )
                            if current["plan_sha256"] != authorized_plan_sha:
                                raise RulesetManagementError("Ruleset NOOP plan changed before verified readback")
                            if plan.get("activation_binding") is not None:
                                activation = setup_consumer_activation(root, github, policy_github=admin)
                                _json({"status": activation.get("status"), "operation": "NOOP",
                                       "plan_sha256": authorized_plan_sha, "activation": activation})
                                return 0 if activation.get("status") == "ACTIVE" else 2
                            policy = _verify_ruleset_noop(admin, plan)
                            _json({"status": "VERIFIED", "operation": "NOOP",
                                   "plan_sha256": authorized_plan_sha, "ruleset_id": policy["ruleset_id"],
                                   "applied_record_id": policy["applied_record_id"],
                                   "effective_policy_sha256": policy["effective_policy_sha256"]})
                            return 0
                        if args.verb == "consumer-activation-admin-plan":
                            activation_binding = None
                            profile_ref = None
                            checkpoint_path = activation_checkpoint_path(root, 57)
                            checkpoint = None
                            if checkpoint_path.exists():
                                checkpoint = read_activation_checkpoint(checkpoint_path)
                                if (checkpoint.repository.casefold() != repository.casefold()
                                        or checkpoint.repository_id != metadata.get("id")
                                        or checkpoint.owner_id != owner_id
                                        or checkpoint.stage not in {"POLICY_PLAN", "AWAIT_OWNER_POLICY_DECISION",
                                                                    "APPLY_AND_READBACK"}
                                        or checkpoint.setup_branch is None
                                        or checkpoint.setup_commit_sha40 is None):
                                    raise CLIError("Activation checkpoint is stale or not resumable at POLICY_PLAN")
                                current_base = admin.branch(checkpoint.default_branch).get("commit", {}).get("sha")
                                if current_base != checkpoint.default_branch_sha40:
                                    raise CLIError("Activation checkpoint base is stale; rerun setup to rebuild the exact branch and plan")
                                activation_binding = {
                                    "activation_issue_number": checkpoint.activation_issue_number,
                                    "adc_comment_id": checkpoint.adc_comment_id,
                                    "adc_sha256": checkpoint.adc_sha256,
                                    "base_sha40": checkpoint.default_branch_sha40,
                                    "predecessor_record_id": checkpoint.predecessor_record_id,
                                    "schema": "PASES_ACTIVATION_RULESET_BINDING_V1",
                                    "setup_branch": checkpoint.setup_branch,
                                    "setup_commit_sha40": checkpoint.setup_commit_sha40,
                                }
                                profile_ref = checkpoint.setup_commit_sha40
                            plan = build_ruleset_plan(
                                root, admin, profile_ref=profile_ref, activation_binding=activation_binding,
                            )
                            if plan["blockers"]:
                                return _blocked_result(tuple(plan["blockers"]))
                            write_ruleset_plan(args.output, plan)
                            if checkpoint is not None:
                                next_stage = ("APPLY_AND_READBACK" if plan["diff"]["operation"] == "noop"
                                              else "AWAIT_OWNER_POLICY_DECISION")
                                next_status = ("ADMIN_AUTH_REQUIRED" if next_stage == "APPLY_AND_READBACK"
                                               else "PENDING_APPROVAL")
                                checkpoint = replace(
                                    checkpoint, stage=next_stage, status=next_status,
                                    plan_sha256=plan["plan_sha256"],
                                    policy_status=(plan.get("policy_proof", {}).get("status")
                                                   if isinstance(plan.get("policy_proof"), dict) else None),
                                )
                                write_activation_checkpoint(checkpoint_path, checkpoint, root=root)
                            _json({"status": "PLANNED", "plan_sha256": plan["plan_sha256"],
                                   "output": str(args.output), "operation": plan["diff"]["operation"],
                                   "activation_stage": (checkpoint.stage if checkpoint is not None else None)})
                            return 0
                        observer = (observe_ruleset_write_denials(admin) if plan.get("activation_binding")
                                    else contextlib.nullcontext([]))
                        with observer as denials:
                            try:
                                result = apply_ruleset_plan(
                                    root, admin, args.plan, args.approval_comment_id,
                                    expected_plan_sha256=authorized_plan_sha,
                                )
                            except RulesetManagementError:
                                offer = record_ruleset_write_denial(root, admin, plan, denials)
                                if offer is None:
                                    raise
                                _json(offer)
                                return 2
                        if plan.get("activation_binding") is not None:
                            activation = setup_consumer_activation(root, github, policy_github=admin)
                            _json({"status": activation.get("status"), "ruleset": result,
                                   "activation": activation})
                            return 0 if activation.get("status") == "ACTIVE" else 2
                        _json(result)
                        return 0
                except (AdminAuthError, RulesetManagementError, ConsumerActivationError, ProfileError, GitHubError, CLIError,
                        OwnerDecisionError) as exc:
                    return _blocked_result((str(exc),))
            if args.verb == "consumer-activation-preflight":
                try:
                    with temporary_admin_client(repository) as admin:
                        result = ruleset_preflight(root, admin)
                    _json(result)
                    return 0 if not result["blockers"] else 2
                except RulesetManagementError as exc:
                    return _blocked_result((str(exc),))
            if args.verb == "consumer-activation-ruleset-plan":
                try:
                    with temporary_admin_client(repository) as admin:
                        plan = build_ruleset_plan(root, admin)
                    if plan["blockers"]:
                        _json({"status": "BLOCKED", "blockers": plan["blockers"],
                               "plan_sha256": plan["plan_sha256"], "plan": plan})
                        return 2
                    write_ruleset_plan(args.output, plan)
                    _json({"status": "PLANNED", "output": str(args.output),
                           "plan_sha256": plan["plan_sha256"], "operation": plan["diff"]["operation"]})
                    return 0
                except RulesetManagementError as exc:
                    return _blocked_result((str(exc),))
            if args.verb == "consumer-activation-ruleset-apply":
                try:
                    plan, _decision_id = _ruleset_operation_plan(
                        github, args.plan, args.owner_decision_comment_id, args.approval_comment_id)
                    if plan["diff"]["operation"] == "noop":
                        with temporary_admin_client(repository) as admin:
                            policy = _verify_ruleset_noop(admin, plan)
                        _json({"status": "VERIFIED", "operation": "NOOP", "plan_sha256": plan["plan_sha256"],
                               "ruleset_id": policy["ruleset_id"],
                               "applied_record_id": policy["applied_record_id"],
                               "effective_policy_sha256": policy["effective_policy_sha256"]})
                        return 0
                    _json({"status": "ADMIN_AUTH_REQUIRED", "stage": "APPLY_AND_READBACK",
                           "plan_sha256": plan["plan_sha256"],
                           "next_permitted_step": "Run consumer-activation-admin-apply from an owner-controlled local interactive terminal with isolated-gh-device after fresh Admin and policy readback."})
                    return 2
                except OwnerDecisionError as exc:
                    if "missing exact owner operation/subject" in str(exc):
                        _json({"status": "PENDING_APPROVAL", "stage": "AWAIT_OWNER_POLICY_DECISION",
                               "plan_path": str(args.plan), "reasons": [str(exc)]})
                        return 2
                    return _blocked_result((str(exc),))
                except (RulesetManagementError, CLIError) as exc:
                    return _blocked_result((str(exc),))
            if args.verb == "bootstrap-check":
                return _delivery_bootstrap_check(args, repository, root, github)
            if args.verb == "next":
                return _delivery_next(args, repository, root, github)
            if args.verb == "run":
                return _delivery_run(args, repository, root, github)
            if args.verb == "readiness":
                with adc_forward_generation_session(github, args.issue):
                    return _delivery_readiness(args, repository, root, github)
            if args.verb == "final":
                return _delivery_final(args, repository, root, github)
            if args.verb == "finalize":
                return _delivery_finalize(args, repository, root, github)
            if args.verb == "parent":
                return _delivery_parent(args, repository, root, github)
            if args.verb == "parent-evidence":
                return _publish_parent_gate_evidence(args, repository, root, github)
            if args.verb == "parent-migrate-labels":
                return _delivery_parent_label_migration(args, repository, github)
            raise CLIError("unknown Delivery command")

        if args.namespace in {"verification", "acceptance"}:
            root: Path | None = None
            if hasattr(args, "root"):
                root_arg = args.root
                root = _repo_root(None) if root_arg is None else Path(root_arg)
                if root.is_symlink() or not root.is_dir():
                    raise CLIError("repository root must be a regular directory")
                root = root.resolve()
            repository = args.repo or discover_repository(root or _repo_root(None))
            github = operation_client(GitHub(repository))
            _fill_from_records(args, repository, root or _repo_root(None), github)
            if args.namespace == "verification":
                if args.verb == "plan":
                    return _verification_plan(args, repository, root, github)
                if args.verb == "plan-form":
                    return _verification_plan_form(args, repository, root, github)
                if args.verb == "collect":
                    return _verification_collect(args, repository, root, github)
                if args.verb in {"validate", "final"}:
                    return _verification_gate(args, repository, root, github, persist=args.verb == "final")
                return _verification_published(args, repository, root or _repo_root(None), github)
            if args.verb == "prepare":
                return _acceptance_template(args, repository, root, github)
            if args.verb == "validate":
                return _acceptance_validate(args, repository, root, github)
            if args.verb == "publish":
                return _acceptance_publish(args, repository, root or _repo_root(None), github)
            return _acceptance_verify(args, repository, root or _repo_root(None), github)

        if args.namespace == "docs":
            root = (args.root or _repo_root(None)).resolve()
            if args.verb == "validate":
                errors = validate_documents(root)
                _json({"status": "VALID" if not errors else "INVALID", "root": str(root),
                       "errors": errors})
                return 0 if not errors else 2
            changed = format_tree(root, write=args.write)
            status = "FORMATTED" if args.write else ("CLEAN" if not changed else "DRIFT")
            _json({"status": status, "root": str(root), "changed_paths": list(changed)})
            return 0 if args.write or not changed else 2

        if args.repo:
            repository = args.repo
        else:
            root_arg = getattr(args, "root", None)
            repository = discover_repository(
                _repo_root(str(root_arg)) if root_arg is not None else _repo_root(None),
            )
        if args.namespace == "adc":
            if args.verb == "validate":
                contract = parse_adc(args.source.read_bytes(), repository, args.issue)
                _json({"status": "VALID", "issue": args.issue, "repository": repository,
                       "adc_sha256": contract.sha256, "byte_length": contract.byte_length,
                       "requirement_ids": contract.requirement_ids, "child_key": contract.child_key})
                return 0
            if args.verb == "propose":
                raw = args.source.read_bytes()
                validate_approval_ready_adc(raw, repository, args.issue)
                summary, github = read_summary(raw.decode("utf-8"), "the contract"), GitHub(repository)
                check_length(longest_contract_request(
                    repository=repository, issue=args.issue, title=github.issue(args.issue).get("title"),
                    summary=summary), "the contract")
                comment_id, link = propose_adc(github, args.issue, raw)
                _json({"status": "PROPOSED", "issue": args.issue, "comment_id": comment_id, "link": link,
                       "approved": False})
                return 0
            if args.verb == "preflight":
                root = _repo_root(str(args.root)).resolve()
                if args.candidate is not None:
                    if args.candidate.is_symlink() or not args.candidate.is_file():
                        report = {
                            "schema": "PASES_ADC_SCOPE_PREFLIGHT_V1", "status": "BLOCKED",
                            "repository": repository, "issue": args.issue, "candidate_sha256": None,
                            "source_head_sha40": None, "requirements": [], "path_classes": [],
                            "edit_paths": [], "read_only_paths": [],
                            "blockers": ["candidate ADC source must be a regular file"], "notices": [],
                            "writes_performed": 0,
                        }
                    else:
                        raw = args.candidate.read_bytes()
                        report = candidate_preflight(root, raw, repository, args.issue)
                        if _production_legacy_target(repository, args.issue) is None:
                            report = add_request_findings(report, raw, repository, args.issue)
                else:
                    try:
                        github = operation_client(GitHub(repository))
                        context = verify_ordinary_issue_context(
                            github, root, args.issue, require_binding=True,
                        )
                        identity = _read_execution_identity(
                            github, root, repository, args.issue, context.verified_adc,
                        )
                        snapshot = _ScopeSnapshot(github, root)
                        report = approved_path_scope(
                            root, context.verified_adc, identity, github,
                            observer=lambda scope: snapshot.store(context.verified_adc, identity, scope),
                        )
                        # The report carries its own digest, so the local result stays outside it.
                        if (reason := snapshot.output["scope_snapshot"].get("reason")) is not None:
                            print(f"scope snapshot was not written: {reason}", file=sys.stderr)
                    except (ADCError, ADCPreflightError, ExecutionError, GitError, GitHubError,
                            PhaseEvidenceError, OSError, ValueError) as exc:
                        report = {
                            "schema": "PASES_ADC_SCOPE_AUDIT_V1", "status": "BLOCKED",
                            "repository": repository, "issue": args.issue,
                            "candidate_sha256": None, "source_head_sha40": None,
                            "initial_head_sha40": None, "edit_paths": [], "read_only_paths": [],
                            "changed_paths": [], "outside_paths": [],
                            "blockers": [str(exc)], "writes_performed": 0,
                        }
                _json(report)
                return 0 if report["status"] == "PASS" else 2
            github = operation_client(GitHub(repository))
            if args.verb == "publish":
                data = args.source.read_bytes()
                if args.state == "approved" and args.issue not in {57, 63}:
                    report = candidate_preflight(_runtime_root(args), data, repository, args.issue)
                    if report["status"] != "PASS":
                        _json(report)
                        return 2
                expected_current = None
                operation = "ADC_SUPERSEDE" if args.supersede else "ADC_APPROVE"
                target = github.issue(args.issue) if args.state == "approved" and not args.supersede else None
                requires_owner_decision = args.state == "approved" and (
                    args.supersede or is_ordinary_issue_target(target, args.issue, repository=repository))
                if requires_owner_decision:
                    if args.supersede and args.approval_comment_id is None:
                        _json({"status": "PENDING_APPROVAL", "issue": args.issue,
                               "operation": operation,
                               "reasons": ["an exact ADC_SUPERSEDE decision comment ID is required"]})
                        return 2
                    contract = parse_adc(data, repository, args.issue)
                    decision = None
                    with shared_read_pass(github):
                        metadata = github.repository_metadata()
                        owner = metadata.get("owner") if isinstance(metadata, dict) else None
                        owner_id = owner.get("id") if isinstance(owner, dict) else None
                        repository_id = metadata.get("id") if isinstance(metadata, dict) else None
                        if (type(owner_id) is not int or owner_id < 1 or owner.get("type") != "User"
                                or type(repository_id) is not int or repository_id < 1
                                or metadata.get("full_name", "").casefold() != repository.casefold()):
                            raise CLIError(("ADC supersession" if args.supersede else "approved ADC publication")
                                           + " requires a verified user-owned repository")
                        try:
                            decision = read_verified_owner_decision(
                                github, issue_number=args.issue, owner_id=owner_id,
                                operation=operation, subject_sha256=contract.sha256,
                                repository_id=repository_id,
                            )
                        except OwnerDecisionError as exc:
                            if "missing exact owner operation/subject" not in str(exc):
                                raise CLIError(str(exc)) from exc
                            missing_decision = str(exc)
                        else:
                            if (args.approval_comment_id is not None or args.supersede) \
                                    and decision.comment_id != args.approval_comment_id:
                                raise CLIError(f"{operation} comment ID differs from the exact verified decision")
                            if args.supersede:
                                expected_current = verify_adc(github, args.issue).pointer
                                if expected_current.state != "approved":
                                    raise CLIError("ADC supersession requires the exact current approved predecessor")
                    if decision is None:
                        _json({"status": "PENDING_APPROVAL", "issue": args.issue,
                               "operation": operation, "adc_sha256": contract.sha256,
                               "reasons": [missing_decision]})
                        return 2
                pointer = publish_adc(github, args.issue, data,
                                      state=args.state,
                                      explicitly_approved=(args.state == "approved"),
                                      supersede=args.supersede,
                                      expected_current=expected_current)
                _json({"status": "PUBLISHED", "issue": args.issue, "comment_id": pointer.comment_id,
                       "adc_sha256": pointer.sha256, "byte_length": pointer.byte_length,
                       "state": pointer.state})
                return 0
            if args.verb == "verify":
                verified = verify_adc(github, args.issue)
                _json({"status": "VERIFIED", "issue": args.issue,
                       "comment_id": verified.pointer.comment_id,
                       "adc_sha256": verified.pointer.sha256,
                       "byte_length": verified.pointer.byte_length,
                       "state": verified.pointer.state,
                       "requirement_ids": verified.contract.requirement_ids})
                return 0
            restored = restore_adc(github, args.issue, args.destination, replace=args.replace)
            verified = restored.verified
            _json({"status": "RESTORED", "issue": args.issue, "destination": str(args.destination),
                   "changed": restored.changed,
                   "backup": None if restored.backup is None else str(restored.backup),
                   "comment_id": verified.pointer.comment_id, "adc_sha256": verified.pointer.sha256,
                   "byte_length": verified.pointer.byte_length})
            return 0

        if args.verb == "phase-reissue":
            root = _repo_root(str(args.root)).resolve()
            try:
                result = reissue_phase_receipts(operation_client(GitHub(repository)), root, args.issue)
                _json(result)
                return 0 if result.get("status") in {"REISSUED", "NOOP"} else 2
            except (PhaseEvidenceError, ADCError, GitError, GitHubError, OSError, ValueError) as exc:
                return _blocked_result((str(exc),))

        if args.verb == "scope-record":
            root = _repo_root(str(args.root)).resolve()
            github = operation_client(GitHub(repository))
            snapshot = _ScopeSnapshot(github, root)
            try:
                if args.scope_record_verb == "prepare":
                    result = prepare_scope_record(github, root, args.issue, args.plan, observer=snapshot.refresh)
                    result.update(snapshot.output)
                elif args.scope_record_verb == "finalize":
                    if args.plan_comment_id == AUTO:
                        args.plan_comment_id = newest_scope_plan_id(github, args.issue)
                        print(filled_text({"plan_comment_id": args.plan_comment_id}), file=sys.stderr)
                    result = finalize_scope_record(
                        github, root, args.issue, args.plan_comment_id, observer=snapshot.refresh,
                    )
                    result.update(snapshot.output)
                else:
                    result = verify_scope_records(github, root, args.issue)
                _json(result)
                return 0 if result.get("status") in {"PREPARED", "FINALIZED", "VERIFIED"} else 2
            except (ScopeRecordError, ADCError, GitError, GitHubError, OSError, ValueError) as exc:
                return _blocked_result((str(exc),))

        if args.verb in {"phase-rebaseline", "phase-restart"}:
            root = _runtime_root(args)
            try:
                result = restart_issue_phase(operation_client(GitHub(repository)), root, args.issue)
                _json(result)
                return 0
            except PhaseRestartError as exc:
                return _blocked_result((str(exc),))

        if args.verb in {"phase-epoch-rebaseline", "epoch-reset"}:
            root = _repo_root(str(args.root)).resolve()
            try:
                operation = restore_execution_epoch if args.restore_local else reset_execution_epoch
                result = operation(operation_client(GitHub(repository)), root, args.issue)
                _json(result)
                return 0
            except EpochLifecycleError as exc:
                return _blocked_result((str(exc),))

        if args.verb == "phase-rework":
            root = _repo_root(str(args.root)).resolve()
            github = operation_client(GitHub(repository))
            input_paths = (args.plan, args.verification, args.acceptance,
                           args.self_audit, args.independent_review)
            if any(path is not None for path in input_paths) and not all(
                    path is not None for path in input_paths):
                return _blocked_result(("provide all five fresh evidence inputs together",))

            def readiness_factory():
                if any(path is None for path in input_paths):
                    raise CLIError("first phase-rework application requires all five fresh evidence inputs")
                current_binding = read_pr_binding(pr_binding_path(root, args.issue, github=github))
                if (current_binding.repository.casefold() != repository.casefold()
                        or current_binding.issue_number != args.issue
                        or current_binding.pr_head_sha40 != head_sha40(root)):
                    raise CLIError("phase rework Readiness requires the exact current PRBinding")
                readiness_args = argparse.Namespace(
                    issue=args.issue, pr=current_binding.pr_number, head=head_sha40(root), plan=args.plan,
                    verification=args.verification, acceptance=args.acceptance,
                    self_audit=args.self_audit, independent_review=args.independent_review,
                )
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    exit_code = _delivery_readiness(readiness_args, repository, root, github)
                if exit_code != 0:
                    raise CLIError("fresh exact-subject Review Readiness did not PASS")
                report = json.loads(output.getvalue())
                if (not isinstance(report, dict) or report.get("status") != "PASS"
                        or not isinstance(report.get("path"), str)):
                    raise CLIError("fresh Review Readiness output is incomplete")
                path_value = report["path"]
                result = read_readiness(Path(path_value))
                if (report.get("readiness_sha256") != result.sha256
                        or report.get("subject_sha256") != result.subject.sha256):
                    raise CLIError("fresh Review Readiness output differs from its saved record")
                return result

            try:
                result = apply_phase_rework(
                    github, root, args.issue,
                    readiness_factory=(readiness_factory
                                       if all(path is not None for path in input_paths) else None),
                )
                _json(result)
                return 0
            except (PhaseReworkLifecycleError, CLIError, ADCError, GitError, GitHubError, OSError, ValueError) as exc:
                return _blocked_result((str(exc),))

        if args.verb == "verification-rework":
            root = _repo_root(str(args.root)).resolve()
            try:
                result = verification_rework(
                    operation_client(GitHub(repository)), root, args.issue, args.pr,
                    args.evidence, args.finding_id, args.reason, args.plan,
                )
                _json(result)
                return 0
            except VerificationReworkError as exc:
                return _blocked_result((str(exc),))

        if args.verb == "phase-evidence":
            root = _repo_root(str(args.root)).resolve()
            github = operation_client(GitHub(repository))
            source, target = Phase(args.from_phase), Phase(args.to_phase)
            skips = _phase_skip_reasons(args.skip_phase)
            comment_id, decision = publish_phase_evidence(
                github, root, args.issue, source, target, skips)
            _json({"status": "PUBLISHED", "issue": args.issue, "comment_id": comment_id,
                   "schema": decision.payload["schema"], "from": source.value, "to": target.value,
                   "adc_comment_id": decision.payload["adc_comment_id"],
                   "adc_sha256": decision.payload["adc_sha256"],
                   "branch_ref": decision.payload["branch_ref"],
                   "commit_sha40": decision.payload["commit_sha40"],
                   "documents": decision.payload["documents"]})
            return 0

        if args.verb == "phase-refresh-ready":
            root = _repo_root(str(args.root)).resolve()
            github = operation_client(GitHub(repository))
            comment_id, receipt, result = refresh_ready_phase_evidence(github, root, args.issue)
            _json({
                "status": result,
                "issue": args.issue,
                "comment_id": comment_id,
                "schema": receipt.payload["schema"],
                "phase": receipt.payload.get("phase", receipt.payload.get("to_phase")),
                "commit_sha40": receipt.payload["commit_sha40"],
                "ready_decision_comment_id": receipt.payload.get("ready_decision_comment_id", comment_id),
                "predecessor_comment_id": receipt.payload.get("predecessor_comment_id"),
            })
            return 0

        if args.verb == "advance":
            github = operation_client(GitHub(repository))
            return _advance_issue_with_adc_session(args, repository, github)

        if args.verb == "integration-check":
            root = _runtime_root(args)
            return _issue_integration_check(args, repository, root, operation_client(GitHub(repository)))

        parent_issue, parent_sha, requirement_ids, children = load_split_plan(args.plan, repository)
        order = validate_split(parent_issue, parent_sha, requirement_ids, children)
        if args.verb == "validate-split" or getattr(args, "dry_run", False):
            _json({"status": "VALID", "parent_issue": parent_issue, "parent_adc_sha256": parent_sha,
                   "requirement_ids": requirement_ids, "child_order": order,
                   "children": [{"key": child.key, "adc_sha256": child.adc_sha256,
                                 "assigned_requirement_ids": child.assigned_requirement_ids,
                                 "dependencies": child.dependencies} for child in children]})
            return 0
        created = split_issue(operation_client(GitHub(repository)), parent_issue, parent_sha, requirement_ids, children)
        _json({"status": "SPLIT", "parent_issue": parent_issue,
               "children": [{"key": child.key, "issue": child.number,
                             "issue_id": child.issue_id, "adc_sha256": child.adc_sha256}
                            for child in created]})
        return 0
    except (ADCError, AcceptanceError, AuditError, CheckpointError, ExecutionError,
            DocumentError, DocumentFormatError, EvidenceError, GitError, GitHubError,
            IntegrationError, IssueGraphError, OracleTraceError, PhaseError, PlanError, ProfileError,
            PhaseEvidenceError, ReadinessError, UserReviewError, VerificationError,
            PhaseRestartError, WorkError, CLIError, OSError, RecursionError, UnicodeError, ValueError,
            ArithmeticError, AttributeError, LookupError, TypeError) as exc:  # A damaged record raises the last four.
        if args.namespace == "user-review":
            return _user_review_blocked(args, args.repo, exc)
        if args.namespace in {"verification", "acceptance", "work", "pr", "audit", "delivery", "recovery"}:
            return _blocked_result((_stop_reason(exc),), record_problem=(
                exc.details if isinstance(exc, RecordError) else None))
        print(f"p-ases: {_stop_reason(exc)}", file=sys.stderr)
        return 2
