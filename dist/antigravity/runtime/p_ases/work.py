"""Exact-base worktree lifecycle over the existing immutable ExecutionBinding."""

from __future__ import annotations

import re
import os
from dataclasses import dataclass
from pathlib import Path

from .adc import ADCError, verify_adc
from .checkpoint import (
    CheckpointError, InitialPRBaseProof, PRBinding, WorkCheckpoint, checkpoint_path, read_checkpoint,
    read_pr_binding, validate_ref, write_checkpoint, write_pr_binding,
)
from .current_base import (
    CurrentBaseAdvanceEvidence, CurrentBaseError, current_base_advance_path,
    read_current_base_advance, verify_current_base_advance,
)
from .context import WorkContext
from .execution import (ExecutionBinding, ExecutionError, ExecutionEpochIdentity,
                        binding_digest, is_execution_epoch, read_binding, read_binding_history, write_binding)
from .git import (
    GitError, branch_exists, create_branch, current_branch, fetch_remote_branch_exact,
    head_sha40, is_ancestor, switch_branch, worktree_clean,
)
from .github import GitHub, GitHubError
from .issue_association import (
    IssueAssociationError, closing_issue_references as _closing_issue_references,
    parse_issue_association as _parse_issue_association,
)
from .path_safety import path_has_symlink
from .profile import ProfileError, load_profile
from .verification_reads import shared_remote_branch_sha as remote_branch_sha


class WorkError(RuntimeError):
    pass


def _reject_symlink_path(path: Path, label: str) -> None:
    if path_has_symlink(path):
        raise WorkError(f"{label} must not traverse a symbolic link")


@dataclass(frozen=True)
class WorkResult:
    status: str
    binding: ExecutionBinding | None
    context: WorkContext | None
    remote_base_sha40: str
    checkpoint_path: Path | None = None
    checkpoint_sha256: str | None = None
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class PREnsureResult:
    pull_request: dict[str, object]
    binding: PRBinding
    checkpoint_path: Path
    checkpoint_sha256: str
    reused: bool


def closing_issue_references(body: str, repository: str | None = None) -> tuple[int, ...]:
    try:
        return _closing_issue_references(body, repository)
    except IssueAssociationError as exc:
        raise WorkError(str(exc)) from exc


def parse_issue_association(body: str, issue_number: int) -> str:
    """Return GitHub's auto-close or P-ASES deferred-close association mode.

    The default is a single standalone ``Closes #N`` line. ``Refs #N`` is
    reserved for deliveries with a separately verified post-merge lifecycle.
    Any other closing reference, multiple association, or mismatched Issue
    fails closed.
    """
    try:
        return _parse_issue_association(body, issue_number)
    except IssueAssociationError as exc:
        raise WorkError(str(exc)) from exc


def _validate_pr_body(body: str, issue_number: int) -> str:
    return parse_issue_association(body, issue_number)


def _readback_pull(github: GitHub, pull: dict[str, object], *, repository: str,
                   issue_number: int, base_ref: str, base_sha40: str,
                   head_ref: str, head_sha40: str,
                   expected_association_mode: str) -> dict[str, object]:
    number = pull.get("number")
    if type(number) is not int or number < 1:
        raise WorkError("PR search returned a candidate without a valid number")
    try:
        row = github.pull_request(number)
    except GitHubError as exc:
        raise WorkError(f"PR API readback failed: {exc}") from exc
    base, head = row.get("base"), row.get("head")
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    base_name = base_repo.get("full_name") if isinstance(base_repo, dict) else None
    head_name = head_repo.get("full_name") if isinstance(head_repo, dict) else None
    if (row.get("number") != number or row.get("state") != "open" or row.get("draft") is not False
            or not isinstance(base, dict) or base.get("ref") != base_ref or base.get("sha") != base_sha40
            or not isinstance(head, dict) or head.get("ref") != head_ref or head.get("sha") != head_sha40
            or not isinstance(base_name, str) or base_name.lower() != repository.lower()
            or not isinstance(head_name, str) or head_name.lower() != repository.lower()):
        raise WorkError("existing PR is closed, draft, forked, or mismatched in Issue/base/head/HEAD")
    association_mode = _validate_pr_body(row.get("body"), issue_number)
    if association_mode != expected_association_mode:
        raise WorkError("existing PR Issue association mode differs from the requested delivery mode")
    return row


def verify_initial_pr_base(root: Path, binding: PRBinding,
                           pull: dict | None = None) -> InitialPRBaseProof:
    """Verify an initial base observation without treating it as an integration proof."""
    proof = binding.initial_base_proof
    if proof is None or binding.current_base_sha40 != proof.current_base_sha40:
        raise WorkError("initial PR base proof is missing or inconsistent")
    try:
        proof.validate()
        history = read_binding_history(execution_binding_path(root, binding.issue_number))
        origins = [item for item in history if binding_digest(item) == proof.execution_binding_sha256]
        if len(origins) != 1:
            raise WorkError("initial PR base proof has no unique originating ExecutionBinding")
        origin = origins[0]
        if (origin.repository != binding.repository or origin.issue_number != binding.issue_number
                or origin.branch_ref != binding.branch_ref or origin.base_sha != binding.base_sha40
                or Path(origin.work_directory).resolve() != Path(root).resolve()
                or not is_ancestor(root, origin.base_sha, proof.current_base_sha40)
                or not is_ancestor(root, origin.base_sha, proof.initial_head_sha40)
                or not is_ancestor(root, proof.initial_head_sha40, binding.pr_head_sha40)):
            raise WorkError("initial PR base proof does not match the frozen binding or Git ancestry")
        if pull is not None:
            base, head = pull.get("base"), pull.get("head")
            if (not isinstance(base, dict) or not isinstance(head, dict)
                    or pull.get("number") != binding.pr_number
                    or base.get("ref") != origin.base_ref or base.get("sha") != proof.current_base_sha40
                    or head.get("ref") != binding.branch_ref or head.get("sha") != binding.pr_head_sha40
                    or any(not isinstance(side.get("repo"), dict)
                           or str(side["repo"].get("full_name", "")).casefold() != binding.repository.casefold()
                           for side in (base, head))
                    or remote_branch_sha(root, origin.base_ref) != proof.current_base_sha40
                    or remote_branch_sha(root, binding.branch_ref) != binding.pr_head_sha40):
                raise WorkError("initial PR base proof differs from the live PR or remote refs")
    except (CheckpointError, ExecutionError, GitError) as exc:
        raise WorkError(f"initial PR base proof cannot be verified: {exc}") from exc
    return proof


def ensure_pull_request(repository_root: Path, github: GitHub, *, repository: str,
                        issue_number: int, binding: ExecutionBinding,
                        branch_ref: str, base_ref: str, title: str, body: str) -> PREnsureResult:
    """Reuse one exact eligible PR or create once, then read it back before binding."""
    root = Path(repository_root).resolve()
    state = root / ".p_ases" / "state" / str(issue_number)
    for name in ("execution-epoch.json", "execution-adoption.json", "workspace-attachment.json"):
        existing = state / name
        if existing.exists() or existing.is_symlink():
            raise WorkError("ordinary PR ensure cannot replace an existing adopted or epoch execution identity")
    branch_ref, base_ref = validate_ref(branch_ref), validate_ref(base_ref)
    requested_association_mode = _validate_pr_body(body, issue_number)
    binding.validate()
    if (binding.repository != repository or binding.issue_number != issue_number
            or binding.base_ref != base_ref or binding.branch_ref != branch_ref
            or Path(binding.work_directory) != root):
        raise WorkError("ExecutionBinding does not match the requested PR repository, Issue, base, branch, or worktree")
    if not worktree_clean(root) or current_branch(root) != branch_ref or binding.branch_ref != branch_ref:
        raise WorkError("PR ensure requires a clean worktree on the exact bound branch")
    local_head = head_sha40(root)
    if not is_ancestor(root, binding.base_sha, local_head):
        raise WorkError("local PR HEAD does not descend from the frozen base")
    remote_head, remote_base = remote_branch_sha(root, branch_ref), remote_branch_sha(root, base_ref)
    if remote_head != local_head:
        raise WorkError("remote branch HEAD differs from the exact local worktree HEAD")
    binding_history = read_pr_binding_history(root, issue_number, github=github)
    current_base_evidence: CurrentBaseAdvanceEvidence | None = None
    initial_proof: InitialPRBaseProof | None = None
    if remote_base != binding.base_sha and (not binding_history or binding_history[-1][1].initial_base_proof is not None):
        try:
            fetch_remote_branch_exact(root, base_ref, remote_base)
            if not is_ancestor(root, binding.base_sha, remote_base):
                raise WorkError("advanced base does not descend from the frozen base")
            if binding_history:
                initial_proof = binding_history[-1][1].initial_base_proof
                if initial_proof.current_base_sha40 != remote_base:
                    raise WorkError("initial PR base changed again; separate continuation evidence is required")
            else:
                initial_proof = InitialPRBaseProof(binding_digest(binding), local_head, remote_base).validate()
        except (GitError, CheckpointError) as exc:
            raise WorkError(f"initial advanced PR base cannot be verified: {exc}") from exc
    elif remote_base != binding.base_sha:
        try:
            fetch_remote_branch_exact(root, base_ref, remote_base)
            candidates_for_transition = github.pull_requests_for_refs(base_ref=base_ref, head_ref=branch_ref)
            if len(candidates_for_transition) != 1:
                raise WorkError("Activation base advance requires one exact existing target PR")
            transition_pull = _readback_pull(
                github, candidates_for_transition[0], repository=repository, issue_number=issue_number,
                base_ref=base_ref, base_sha40=remote_base, head_ref=branch_ref, head_sha40=local_head,
                expected_association_mode=requested_association_mode,
            )
            if not binding_history:
                raise WorkError("Activation base advance requires the original immutable PRBinding")
            stored_for_transition = binding_history[-1][1]
            profile = load_profile(root)
            if profile.activation_issue_number is None:
                raise WorkError("Activation base advance has no configured Activation Issue")
            current_base_evidence = verify_current_base_advance(
                root, github, repository=repository, issue_number=issue_number,
                execution_binding=binding, prior_pr_binding=stored_for_transition,
                current_pr=transition_pull, activation_issue_number=profile.activation_issue_number,
            )
        except (CurrentBaseError, ProfileError, GitError, GitHubError) as exc:
            raise WorkError(f"remote base drift is not a verified Activation setup transition: {exc}") from exc
    if binding_history:
        history_identity = binding_history[0][1]
        prior_head: str | None = None
        prior_binding: PRBinding | None = None
        for _path, item in binding_history:
            if not _same_pr_execution_identity(history_identity, item):
                raise WorkError("immutable PRBinding history changes PR, base, Issue, branch or repository identity")
            if prior_head is not None:
                try:
                    descends = is_ancestor(root, prior_head, item.pr_head_sha40)
                except GitError as exc:
                    raise WorkError(f"could not verify immutable PRBinding HEAD history: {exc}") from exc
                if not descends:
                    raise WorkError("immutable PRBinding HEAD history is not a forward-only chain")
            if prior_binding is not None:
                _verify_pr_binding_successor(github, issue_number, prior_binding, item,
                                             current_base_evidence=current_base_evidence,
                                             allow_historical_adc_target=True, repository_root=root)
            prior_head = item.pr_head_sha40
            prior_binding = item
    stored_binding = binding_history[-1][1] if binding_history else None
    if stored_binding is not None:
        current_identity = PRBinding(
            repository, issue_number, binding.adc_comment_id, binding.adc_sha256,
            binding.base_sha, branch_ref, stored_binding.pr_number, local_head,
            initial_proof.current_base_sha40 if initial_proof is not None else
            (None if current_base_evidence is None else current_base_evidence.current_base_sha40),
            None if current_base_evidence is None else current_base_evidence.sha256,
            initial_base_proof=initial_proof,
        )
        if not _same_pr_execution_identity(stored_binding, current_identity):
            raise WorkError("current ExecutionBinding changes the immutable PR execution identity")
        _verify_pr_binding_successor(github, issue_number, stored_binding, current_identity,
                                     current_base_evidence=current_base_evidence, repository_root=root)
    try:
        candidates = github.pull_requests_for_refs(base_ref=base_ref, head_ref=branch_ref)
    except GitHubError as exc:
        raise WorkError(f"PR search failed: {exc}") from exc
    if len(candidates) > 1:
        raise WorkError("multiple PRs match the exact head/base refs; refusing ambiguous reuse")
    reused = bool(candidates)
    if candidates:
        pull = _readback_pull(github, candidates[0], repository=repository,
                              issue_number=issue_number, base_ref=base_ref, base_sha40=remote_base,
                              head_ref=branch_ref, head_sha40=local_head,
                              expected_association_mode=requested_association_mode)
    elif stored_binding is not None:
        try:
            prior = github.pull_request(stored_binding.pr_number)
        except GitHubError as exc:
            raise WorkError(f"bound PR readback failed; refusing replacement: {exc}") from exc
        if prior.get("state") != "open":
            raise WorkError("stored PRBinding refers to a non-open PR; refusing replacement")
        raise WorkError("stored PRBinding PR was not returned by exact branch/base search")
    else:
        try:
            created = github.create_pull_request(title=title, body=body,
                                                head_ref=branch_ref, base_ref=base_ref)
            pull = github.pull_request(created["number"])
        except GitHubError as exc:
            # A lost POST response is recovered only by exact re-search; never POST twice blindly.
            try:
                recovered = github.pull_requests_for_refs(base_ref=base_ref, head_ref=branch_ref)
            except GitHubError as search_exc:
                raise WorkError(f"PR create/readback failed and recovery search failed: {search_exc}") from exc
            if len(recovered) != 1:
                raise WorkError(f"PR create failed ({exc}); recovery found {len(recovered)} candidates") from exc
            reused = True
            pull = _readback_pull(github, recovered[0], repository=repository, issue_number=issue_number,
                                  base_ref=base_ref, base_sha40=remote_base,
                                  head_ref=branch_ref, head_sha40=local_head,
                                  expected_association_mode=requested_association_mode)
        else:
            pull = _readback_pull(github, pull, repository=repository, issue_number=issue_number,
                                  base_ref=base_ref, base_sha40=remote_base,
                                  head_ref=branch_ref, head_sha40=local_head,
                                  expected_association_mode=requested_association_mode)
    if candidates and stored_binding is not None:
        selected = pull.get("number")
        if stored_binding.pr_number != selected:
            raise WorkError("existing PRBinding conflicts with the exact-search PR identity")
    if (head_sha40(root) != local_head or not worktree_clean(root) or current_branch(root) != branch_ref
            or remote_branch_sha(root, branch_ref) != local_head
            or remote_branch_sha(root, base_ref) != remote_base):
        raise WorkError("worktree, branch, or remote changed during PR readback; PR exists but binding was not advanced")
    pr_number = pull.get("number")
    if type(pr_number) is not int or pr_number < 1:
        raise WorkError("PR readback has no valid number")
    pr_binding = PRBinding(repository, issue_number, binding.adc_comment_id, binding.adc_sha256,
                           binding.base_sha, branch_ref, pr_number, local_head,
                           initial_proof.current_base_sha40 if initial_proof is not None else
                           (None if current_base_evidence is None else current_base_evidence.current_base_sha40),
                           None if current_base_evidence is None else current_base_evidence.sha256,
                           initial_base_proof=initial_proof).validate()
    if initial_proof is not None:
        verify_initial_pr_base(root, pr_binding, pull)
    if stored_binding is not None and stored_binding != pr_binding:
        if not _same_pr_execution_identity(stored_binding, pr_binding):
            raise WorkError("existing immutable PRBinding history conflicts with the current PR identity")
        _verify_pr_binding_successor(github, issue_number, stored_binding, pr_binding,
                                     current_base_evidence=current_base_evidence, repository_root=root)
        if not is_ancestor(root, stored_binding.pr_head_sha40, local_head):
            raise WorkError("new PRBinding HEAD does not descend from the latest immutable PRBinding")
        version = len(binding_history) + 1
        write_pr_binding(_pr_binding_version_path(root, issue_number, version), pr_binding)
    elif stored_binding is None:
        write_pr_binding(_pr_binding_version_path(root, issue_number, 1), pr_binding)
    checkpoint_artifacts = [("execution-binding", binding_digest(binding)), ("pr-binding", pr_binding.sha256)]
    if current_base_evidence is not None:
        checkpoint_artifacts.append(("current-base-advance", current_base_evidence.sha256))
    if initial_proof is not None:
        checkpoint_artifacts.append(("initial-pr-base", initial_proof.sha256))
    checkpoint_file, checkpoint = _save_checkpoint(
        root, issue_number, binding, local_head, True, "pr", tuple(sorted(checkpoint_artifacts)),
    )
    return PREnsureResult(pull, pr_binding, checkpoint_file, checkpoint.sha256, reused)


def ensure_epoch_pull_request(repository_root: Path, github: GitHub, *, repository: str,
                              issue_number: int, execution_epoch: ExecutionEpochIdentity,
                              branch_ref: str, base_ref: str, title: str, body: str) -> PREnsureResult:
    """Create or resume a PR for an arbitrary validated execution epoch."""
    from .current_epoch import CurrentEpochError, read_current_epoch
    root = Path(repository_root).resolve()
    if (not is_execution_epoch(execution_epoch)
            or execution_epoch.repository.casefold() != repository.casefold()
            or execution_epoch.issue_number != issue_number
            or github.repo.casefold() != repository.casefold()):
        raise WorkError("execution epoch does not match the requested repository and Issue")
    try:
        current_epoch = read_current_epoch(github, root, issue_number)
    except (CurrentEpochError, GitHubError, GitError, OSError) as exc:
        raise WorkError(f"active execution epoch readback failed: {exc}") from exc
    if current_epoch != execution_epoch:
        raise WorkError("active execution epoch changed before PR creation")
    branch_ref, base_ref = validate_ref(branch_ref), validate_ref(base_ref)
    if (branch_ref != execution_epoch.branch_ref or base_ref != execution_epoch.base_ref
            or not worktree_clean(root) or current_branch(root) != branch_ref):
        raise WorkError("epoch PR ensure requires a clean worktree on the exact authorized branch and base")
    association_mode = _validate_pr_body(body, issue_number)
    local_head = head_sha40(root)
    if not is_ancestor(root, execution_epoch.base_sha40, local_head):
        raise WorkError("execution epoch PR HEAD does not descend from the epoch base")
    remote_head = remote_branch_sha(root, branch_ref)
    remote_base = remote_branch_sha(root, base_ref)
    if remote_head != local_head:
        raise WorkError("execution epoch PR branch differs from the exact remote SHA")

    if remote_base == execution_epoch.base_sha40:
        history = read_pr_binding_history(root, issue_number, github=github)
    else:
        # An advanced base is resolved by the writer below. Its history reader
        # validates every immutable proof and Binding edge, but defers requiring
        # the latest historical Binding to already match the current ADC. The
        # writer then verifies that exact current ADC and appends the successor
        # Binding before the strict resolver is used again.
        history = _read_pr_binding_history_for_main_integration_writer(
            root, issue_number, github=github,
        )
    if any(row.execution_epoch_sha256 != execution_epoch.sha256 for _path, row in history):
        raise WorkError("execution epoch PRBinding history is missing or mixes the active epoch identity")
    base_is_frozen = remote_base == execution_epoch.base_sha40
    if not base_is_frozen and not history:
        raise WorkError("a changed execution-epoch base requires its exact existing PRBinding and approved integration evidence")
    candidates = github.pull_requests_for_refs(base_ref=base_ref, head_ref=branch_ref)
    if len(candidates) > 1:
        raise WorkError("multiple exact branch/base PRs match the active execution epoch")
    reused = bool(candidates)
    if candidates:
        pull = _readback_pull(github, candidates[0], repository=repository, issue_number=issue_number,
                              base_ref=base_ref, base_sha40=remote_base, head_ref=branch_ref,
                              head_sha40=local_head, expected_association_mode=association_mode)
        if pull.get("title") != title or pull.get("body") != body:
            raise WorkError("existing execution epoch PR title/body differs from the authorized handoff")
    else:
        if history or not base_is_frozen:
            raise WorkError("active execution epoch already has a PRBinding or changed base but no exact PR was found")
        try:
            created = github.create_pull_request(title=title, body=body,
                                                 head_ref=branch_ref, base_ref=base_ref)
            pull = github.pull_request(created["number"])
        except GitHubError as exc:
            try:
                recovered = github.pull_requests_for_refs(base_ref=base_ref, head_ref=branch_ref)
            except GitHubError as read_error:
                raise WorkError(f"execution epoch PR create was ambiguous and read-only recovery failed: {read_error}") from exc
            if len(recovered) != 1:
                raise WorkError(f"execution epoch PR create was ambiguous; recovery found {len(recovered)} candidates") from exc
            reused = True
            pull = recovered[0]
        pull = _readback_pull(github, pull, repository=repository, issue_number=issue_number,
                              base_ref=base_ref, base_sha40=remote_base, head_ref=branch_ref,
                              head_sha40=local_head, expected_association_mode=association_mode)
        if pull.get("title") != title or pull.get("body") != body:
            raise WorkError("created execution epoch PR title/body differs from the authorized handoff")

    if (not worktree_clean(root) or current_branch(root) != branch_ref or head_sha40(root) != local_head
            or remote_branch_sha(root, branch_ref) != local_head
            or remote_branch_sha(root, base_ref) != remote_base):
        raise WorkError("execution epoch, local worktree, or remote refs changed during PR readback")
    pr_number = pull.get("number")
    if type(pr_number) is not int or pr_number < 1:
        raise WorkError("execution epoch PR readback has no valid number")

    if not base_is_frozen:
        from .main_integration import MainIntegrationError, ensure_main_integration
        try:
            integration = ensure_main_integration(
                root, github, repository=repository, issue_number=issue_number,
                execution_epoch=execution_epoch, current_pr=pull,
            )
        except (MainIntegrationError, CheckpointError, GitError, GitHubError, OSError, ValueError) as exc:
            raise WorkError(f"approved main-integration evidence/binding could not be read or written: {exc}") from exc
        return PREnsureResult(
            pull, integration.binding, integration.checkpoint_path,
            integration.checkpoint_sha256, True,
        )

    pr_binding = PRBinding(
        repository, issue_number, execution_epoch.adc_comment_id, execution_epoch.adc_sha256,
        execution_epoch.base_sha40, branch_ref, pr_number, local_head,
        execution_epoch_sha256=execution_epoch.sha256,
    ).validate()
    previous = latest_checkpoint(root, issue_number)
    if previous is not None and previous[1].execution_epoch_sha256 != execution_epoch.sha256:
        raise WorkError("execution epoch checkpoint history does not belong to the active epoch identity")
    checkpoint_artifacts = tuple(sorted((
        ("execution-epoch", execution_epoch.sha256), ("pr-binding", pr_binding.sha256),
    )))
    checkpoint_step = 1 if previous is None else previous[1].step + 1
    reuse_checkpoint = False
    same_head_history = [row for _path, row in history if row.pr_head_sha40 == local_head]
    if same_head_history:
        if history[-1][1].pr_head_sha40 != local_head or previous is None:
            raise WorkError("execution epoch same-HEAD PR history conflicts with its latest checkpoint")
        previous_checkpoint = previous[1]
        previous_artifacts = dict(previous_checkpoint.artifact_digests)
        latest_binding = history[-1][1]
        if (previous_checkpoint.completed_stage != "pr"
                or previous_checkpoint.current_head_sha40 != local_head
                or not previous_checkpoint.worktree_clean
                or set(previous_artifacts) != {"execution-epoch", "pr-binding"}
                or previous_artifacts.get("execution-epoch") != execution_epoch.sha256
                or previous_artifacts.get("pr-binding") != latest_binding.sha256):
            raise WorkError("execution epoch same-HEAD checkpoint conflicts with the latest immutable PRBinding")
        if (latest_binding.repository != pr_binding.repository
                or latest_binding.issue_number != pr_binding.issue_number
                or latest_binding.base_sha40 != pr_binding.base_sha40
                or latest_binding.branch_ref != pr_binding.branch_ref
                or latest_binding.pr_number != pr_binding.pr_number
                or latest_binding.pr_head_sha40 != pr_binding.pr_head_sha40
                or latest_binding.current_base_sha40 != pr_binding.current_base_sha40
                or latest_binding.current_base_advance_sha256 != pr_binding.current_base_advance_sha256
                or latest_binding.main_integration_sha256 != pr_binding.main_integration_sha256
                or latest_binding.adoption_id != pr_binding.adoption_id
                or latest_binding.execution_epoch_sha256 != pr_binding.execution_epoch_sha256):
            raise WorkError("execution epoch same-HEAD PRBinding successor changes its immutable execution identity")
        checkpoint_step = previous_checkpoint.step
        if previous_artifacts["pr-binding"] == pr_binding.sha256:
            reuse_checkpoint = True
        else:
            checkpoint_step += 1
    checkpoint = WorkCheckpoint(
        None, local_head, True, "pr", checkpoint_artifacts, checkpoint_step,
        execution_epoch_sha256=execution_epoch.sha256,
    ).validate()
    if reuse_checkpoint and checkpoint != previous[1]:
        raise WorkError("execution epoch PR checkpoint retry conflicts with its immutable epoch record")

    if history and history[-1][1] != pr_binding:
        if not _same_pr_execution_identity(history[-1][1], pr_binding):
            raise WorkError("existing execution epoch PRBinding changes the PR or execution epoch")
        if not is_ancestor(root, history[-1][1].pr_head_sha40, local_head):
            raise WorkError("new execution epoch PRBinding HEAD does not descend from its predecessor")
        write_pr_binding(_pr_binding_version_path(root, issue_number, len(history) + 1), pr_binding)
    elif not history:
        write_pr_binding(_pr_binding_version_path(root, issue_number, 1), pr_binding)
    if reuse_checkpoint:
        checkpoint_file = previous[0]
    else:
        checkpoint_file = checkpoint_path(root, issue_number, checkpoint_step)
        write_checkpoint(checkpoint_file, checkpoint)
    return PREnsureResult(pull, pr_binding, checkpoint_file, checkpoint.sha256, reused)

def execution_binding_path(work_directory: Path, issue_number: int) -> Path:
    if type(issue_number) is not int or issue_number < 1:
        raise WorkError("Issue number must be positive")
    root = Path(work_directory)
    if not root.is_absolute():
        raise WorkError("work directory must be absolute")
    return root / ".p_ases" / "state" / str(issue_number) / "execution-binding.json"


def pr_binding_path(work_directory: Path, issue_number: int, *,
                    github: GitHub | None = None) -> Path:
    history = read_pr_binding_history(work_directory, issue_number, github=github)
    if history:
        return history[-1][0]
    return execution_binding_path(work_directory, issue_number).with_name("pr-binding-000001.json")


def _pr_binding_version_path(work_directory: Path, issue_number: int, version: int) -> Path:
    if type(version) is not int or version < 1:
        raise WorkError("PRBinding version must be a positive integer")
    return execution_binding_path(work_directory, issue_number).with_name(f"pr-binding-{version:06d}.json")


def _same_pr_execution_identity(left: PRBinding, right: PRBinding) -> bool:
    return (left.repository == right.repository and left.issue_number == right.issue_number
            and left.base_sha40 == right.base_sha40 and left.branch_ref == right.branch_ref
            and left.pr_number == right.pr_number and left.adoption_id == right.adoption_id
            and left.execution_epoch_sha256 == right.execution_epoch_sha256)


def _verify_pr_binding_successor(github: GitHub, issue_number: int,
                                 old: PRBinding, new: PRBinding, *,
                                 current_base_evidence: CurrentBaseAdvanceEvidence | None = None,
                                 allow_historical_adc_target: bool = False,
                                 repository_root: Path | None = None,
                                 execution_epoch: ExecutionEpochIdentity | None = None) -> None:
    if not _same_pr_execution_identity(old, new):
        raise WorkError("PRBinding successor changes its frozen PR execution identity")
    if (old.adoption_id is not None or new.adoption_id is not None) and old.adoption_id != new.adoption_id:
        raise WorkError("PRBinding successor changes its immutable adopted-epoch identity")
    if old.initial_base_proof is not None or new.initial_base_proof is not None:
        if (old.initial_base_proof is None or old.initial_base_proof != new.initial_base_proof
                or old.current_base_sha40 != new.current_base_sha40):
            raise WorkError("PRBinding successor changes its initial base proof")
        verify_initial_pr_base(Path(repository_root or Path.cwd()).resolve(), new)
    elif new.main_integration_sha256 is not None:
        if current_base_evidence is not None or old.current_base_advance_sha256 is not None:
            raise WorkError("main-integration proof cannot reuse Activation current-base evidence")
        if new.current_base_sha40 is None:
            raise WorkError("main-integration PRBinding successor has no effective base")
        if old.main_integration_sha256 is None and old.current_base_sha40 is not None:
            raise WorkError("main-integration cannot succeed an Activation base advance")
        same_integration = (
            old.main_integration_sha256 is not None
            and old.main_integration_sha256 == new.main_integration_sha256
            and old.current_base_sha40 == new.current_base_sha40
            and old.main_integration_comment_id in {None, new.main_integration_comment_id}
        )
        if old.main_integration_sha256 is not None and not same_integration:
            if old.current_base_sha40 == new.current_base_sha40:
                raise WorkError("a new main-integration proof must advance the effective PR base")
        if github is None:
            raise WorkError("main-integration PRBinding history requires live GitHub verification")
        from .current_epoch import read_current_epoch
        from .main_integration import MainIntegrationError, validate_main_integration_history
        root = Path(repository_root or Path.cwd()).resolve()
        try:
            epoch = execution_epoch or read_current_epoch(github, root, issue_number)
            if (not is_execution_epoch(epoch) or epoch.repository.casefold() != new.repository.casefold()
                    or epoch.issue_number != issue_number or epoch.sha256 != new.execution_epoch_sha256):
                raise WorkError("PRBinding main-integration execution epoch differs from its successor")
            proof = validate_main_integration_history(
                root, github, repository=new.repository, issue_number=issue_number,
                execution_epoch=epoch, pr_binding=new,
            )
        except (MainIntegrationError, GitError, GitHubError, OSError, ValueError) as exc:
            raise WorkError(f"PRBinding main-integration evidence is invalid: {exc}") from exc
        if (proof.sha256 != new.main_integration_sha256
                or proof.new_effective_base_sha40 != new.current_base_sha40):
            raise WorkError("PRBinding current base differs from its verified main-integration evidence")
        if old.main_integration_sha256 is None and (
                proof.prior_pr_binding_sha256 != old.sha256
                or proof.prior_pr_binding_head_sha40 != old.pr_head_sha40):
            raise WorkError("PRBinding V5 does not directly succeed the exact authorized V4 predecessor")
        if old.main_integration_sha256 is not None and not same_integration and (
                proof.prior_pr_binding_sha256 != old.sha256
                or proof.prior_pr_binding_head_sha40 != old.pr_head_sha40
                or proof.old_effective_base_sha40 != old.current_base_sha40
                or proof.predecessor_main_integration_comment_id != old.main_integration_comment_id
                or proof.predecessor_main_integration_sha256 != old.main_integration_sha256):
            raise WorkError("new PRBinding integration proof does not directly succeed the exact prior V6 Binding")
    elif old.main_integration_sha256 is not None:
        raise WorkError("PRBinding successor drops its immutable main-integration evidence")
    elif old.current_base_sha40 is None and new.current_base_sha40 is not None:
        if (current_base_evidence is None
                or current_base_evidence.current_base_sha40 != new.current_base_sha40
                or current_base_evidence.sha256 != new.current_base_advance_sha256
                or current_base_evidence.original_pr_binding_sha256 != old.sha256
                or current_base_evidence.original_pr_head_sha40 != old.pr_head_sha40):
            raise WorkError("PRBinding base advance lacks its exact typed Activation evidence")
    elif old.current_base_sha40 is not None or new.current_base_sha40 is not None:
        if (old.current_base_sha40 != new.current_base_sha40
                or old.current_base_advance_sha256 != new.current_base_advance_sha256
                or new.current_base_sha40 is None):
            raise WorkError("PRBinding successor changes its verified Activation base evidence")
    if (old.adc_comment_id, old.adc_sha256) == (new.adc_comment_id, new.adc_sha256):
        return
    if new.adc_comment_id <= old.adc_comment_id:
        raise WorkError("PRBinding ADC comment IDs must increase monotonically")
    if allow_historical_adc_target:
        return
    if github is None:
        raise WorkError("PRBinding successor requires live current ADC verification")
    try:
        current = verify_adc(github, issue_number)
    except (ADCError, GitHubError) as exc:
        raise WorkError(f"PRBinding current ADC verification failed: {exc}") from exc
    if (current.pointer.state != "approved"
            or current.pointer.comment_id != new.adc_comment_id
            or current.pointer.sha256 != new.adc_sha256):
        raise WorkError("PRBinding successor does not match the current approved ADC")

def _read_pr_binding_history(work_directory: Path, issue_number: int, *,
                             github: GitHub | None, resolve_latest: bool,
                             execution_epoch: ExecutionEpochIdentity | None = None) -> list[tuple[Path, PRBinding]]:
    directory = execution_binding_path(work_directory, issue_number).parent
    _reject_symlink_path(directory, "PRBinding history directory")
    if not directory.exists():
        return []
    if not directory.is_dir():
        raise WorkError("PRBinding history path is not a directory")
    legacy = directory / "pr-binding.json"
    numbered: dict[int, Path] = {}
    for path in directory.glob("pr-binding-*.json"):
        if path.is_symlink():
            raise WorkError("PRBinding history must not contain symbolic links")
        match = re.fullmatch(r"pr-binding-([0-9]{6})\.json", path.name)
        if not match:
            raise WorkError("PRBinding history contains an unexpected filename")
        version = int(match.group(1))
        if version < 1 or version in numbered:
            raise WorkError("PRBinding history has an invalid or duplicate version")
        numbered[version] = path
    if legacy.is_symlink():
        raise WorkError("PRBinding history must not contain symbolic links")
    offset = 1 if legacy.exists() else 0
    expected = list(range(1 + offset, 1 + offset + len(numbered)))
    if sorted(numbered) != expected:
        raise WorkError("PRBinding versions must be contiguous and monotonic")
    rows = [(legacy, read_pr_binding(legacy))] if legacy.exists() else []
    rows.extend((numbered[version], read_pr_binding(numbered[version])) for version in sorted(numbered))
    if rows and rows[0][1].initial_base_proof is not None:
        first = rows[0][1]
        origin_history = read_binding_history(execution_binding_path(Path(work_directory), issue_number))
        origins = [item for item in origin_history
                   if binding_digest(item) == first.initial_base_proof.execution_binding_sha256]
        if (len(origins) != 1 or first.adc_comment_id != origins[0].adc_comment_id
                or first.adc_sha256 != origins[0].adc_sha256
                or first.pr_head_sha40 != first.initial_base_proof.initial_head_sha40):
            raise WorkError("initial PR base proof does not bind the first PR and execution identities")
        verify_initial_pr_base(Path(work_directory), first)
    elif any(item.initial_base_proof is not None for _path, item in rows):
        raise WorkError("initial PR base proof cannot be introduced by a successor")
    activation_rows = [(path, item) for path, item in rows if item.current_base_advance_sha256 is not None]
    current_base_evidence = None
    if activation_rows:
        try:
            current_base_evidence = read_current_base_advance(
                current_base_advance_path(Path(work_directory).resolve(), issue_number))
        except CurrentBaseError as exc:
            raise WorkError(f"PRBinding Activation current-base evidence is missing or invalid: {exc}") from exc
        for _path, item in activation_rows:
            if (item.current_base_sha40 != current_base_evidence.current_base_sha40
                    or item.current_base_advance_sha256 != current_base_evidence.sha256):
                raise WorkError("PRBinding Activation current-base reference differs from its immutable evidence")
    main_rows = [(path, item) for path, item in rows if item.main_integration_sha256 is not None]
    if main_rows:
        if github is None:
            raise WorkError("PRBinding main-integration history requires a GitHub client for exact readback")
        from .current_epoch import read_current_epoch
        from .main_integration import MainIntegrationError, resolve_main_integration, validate_main_integration_history
        root = Path(work_directory).resolve()
        try:
            epoch = execution_epoch or read_current_epoch(github, root, issue_number)
            seen_proofs: set[str] = set()
            for _path, item in main_rows:
                if item.main_integration_sha256 not in seen_proofs:
                    validate_main_integration_history(
                        root, github, repository=item.repository,
                        issue_number=issue_number, execution_epoch=epoch, pr_binding=item,
                    )
                    seen_proofs.add(item.main_integration_sha256)
            latest_binding = rows[-1][1]
            if resolve_latest and latest_binding.main_integration_sha256 is not None:
                try:
                    resolve_main_integration(
                        root, github, repository=latest_binding.repository,
                        issue_number=issue_number, execution_epoch=epoch,
                        pr_binding=latest_binding, allow_forward_binding_head=True,
                    )
                except MainIntegrationError as current_error:
                    # A later main-base integration temporarily makes the last
                    # proof historical. Permit history inspection only when the
                    # current approved marker fully validates the exact next
                    # edge against that latest immutable Binding.
                    from .main_integration import _build_expected_payload
                    try:
                        _build_expected_payload(
                            root, github, latest_binding.repository, issue_number,
                            epoch, latest_binding, require_writer_phase=False,
                        )
                    except (MainIntegrationError, GitError, GitHubError, OSError, ValueError) as next_error:
                        raise MainIntegrationError(
                            f"latest proof is not current and no exact ADC-authorized successor is ready: "
                            f"current={current_error}; successor={next_error}"
                        ) from next_error
        except (MainIntegrationError, GitError, GitHubError, OSError, ValueError) as exc:
            raise WorkError(f"PRBinding main-integration evidence is missing or invalid: {exc}") from exc
    prior: PRBinding | None = None
    for _path, current in rows:
        try:
            if not is_ancestor(work_directory, current.base_sha40, current.pr_head_sha40):
                raise WorkError("PRBinding HEAD does not descend from the frozen base SHA")
            if prior is not None and not is_ancestor(work_directory, prior.pr_head_sha40, current.pr_head_sha40):
                raise WorkError("PRBinding HEAD history is not a forward-only ancestry chain")
        except GitError as exc:
            raise WorkError(f"could not verify PRBinding Git ancestry: {exc}") from exc
        prior = current
    for (_previous_path, previous), (_current_path, current) in zip(rows, rows[1:]):
        _verify_pr_binding_successor(
            github, issue_number, previous, current,
            current_base_evidence=current_base_evidence,
            allow_historical_adc_target=True,
            repository_root=Path(work_directory).resolve(),
            execution_epoch=epoch if main_rows else execution_epoch,
        )
    return rows


def read_pr_binding_history(work_directory: Path, issue_number: int, *,
                            github: GitHub | None = None) -> list[tuple[Path, PRBinding]]:
    """Read PRBinding history and require the latest integration proof to be current."""
    return _read_pr_binding_history(
        work_directory, issue_number, github=github, resolve_latest=True,
    )


def _read_pr_binding_history_for_main_integration_writer(
    work_directory: Path, issue_number: int, *, github: GitHub,
) -> list[tuple[Path, PRBinding]]:
    """Read immutable history before the writer validates and bridges a new ADC Binding."""
    return _read_pr_binding_history(
        work_directory, issue_number, github=github, resolve_latest=False,
    )


def _checkpoint_files(work_directory: Path, issue_number: int) -> list[Path]:
    directory = Path(work_directory) / ".p_ases" / "state" / str(issue_number)
    _reject_symlink_path(directory, "checkpoint directory")
    if not directory.exists():
        return []
    if not directory.is_dir():
        raise WorkError("checkpoint directory path is not a directory")
    paths = sorted(directory.glob("checkpoint-*.json"))
    if any(path.is_symlink() for path in paths):
        raise WorkError("checkpoint history must not contain symbolic links")
    if any(not re.fullmatch(r"checkpoint-[0-9]{6}\.json", path.name) for path in paths):
        raise WorkError("checkpoint history contains an unexpected filename")
    return paths


def latest_checkpoint(work_directory: Path, issue_number: int) -> tuple[Path, WorkCheckpoint] | None:
    rows: list[tuple[Path, WorkCheckpoint]] = []
    for path in _checkpoint_files(work_directory, issue_number):
        rows.append((path, read_checkpoint(path)))
    if not rows:
        return None
    rows.sort(key=lambda item: item[1].step)
    if [checkpoint.step for _, checkpoint in rows] != list(range(1, len(rows) + 1)):
        raise WorkError("checkpoint steps must be contiguous and monotonic")
    return rows[-1]


def _save_checkpoint(work_directory: Path, issue_number: int, binding: ExecutionBinding,
                     current_head: str, clean: bool, stage: str,
                     artifact_digests: tuple[tuple[str, str], ...]) -> tuple[Path, WorkCheckpoint]:
    digest = binding_digest(binding)
    previous = latest_checkpoint(work_directory, issue_number)
    step = 1 if previous is None else previous[1].step + 1
    if previous is not None:
        old = previous[1]
        if old.completed_stage == stage and old.current_head_sha40 == current_head:
            candidate = WorkCheckpoint(digest, current_head, clean, stage, artifact_digests, old.step).validate()
            if candidate == old:
                return previous
            if stage != "bind" or old.execution_binding_sha256 == digest:
                raise WorkError("retry conflicts with the immutable checkpoint for this stage and HEAD")
    checkpoint = WorkCheckpoint(digest, current_head, clean, stage, artifact_digests, step).validate()
    path = checkpoint_path(work_directory, issue_number, step)
    write_checkpoint(path, checkpoint)
    return path, checkpoint


def resolve_base(repository_root: Path, base_ref: str, *, expected_sha40: str | None = None) -> str:
    ref = validate_ref(base_ref)
    try:
        selected = remote_branch_sha(repository_root, ref)
    except GitError as exc:
        raise WorkError(f"could not read exact remote base: {exc}") from exc
    if expected_sha40 is not None and selected != expected_sha40:
        raise WorkError("remote base SHA differs from the explicitly expected SHA")
    return selected


def ensure_branch(repository_root: Path, base_ref: str, base_sha40: str, branch_ref: str) -> WorkResult:
    root = Path(repository_root)
    base_ref, branch_ref = validate_ref(base_ref), validate_ref(branch_ref)
    if not worktree_clean(root):
        raise WorkError("branch operation requires a clean worktree")
    before_head = head_sha40(root)
    before_branch = current_branch(root)
    remote_before = resolve_base(root, base_ref, expected_sha40=base_sha40)
    try:
        if branch_exists(root, branch_ref):
            if before_branch != branch_ref:
                switch_branch(root, branch_ref)
        else:
            create_branch(root, branch_ref, base_sha40)
    except GitError as exc:
        raise WorkError(f"branch operation failed: {exc}") from exc
    after_branch, after_head = current_branch(root), head_sha40(root)
    after_clean = worktree_clean(root)
    remote_after = resolve_base(root, base_ref)
    if (after_branch != branch_ref or not after_clean or remote_before != remote_after
            or (after_head != base_sha40 and not is_ancestor(root, base_sha40, after_head))):
        raise WorkError("branch operation raced or produced a mismatched worktree; inspect without resetting")
    return WorkResult("READY", None, None, remote_after,
                      reasons=(f"previous_head={before_head}",))


def _has_persisted_execution_epoch(root: Path, issue_number: int) -> bool:
    """An epoch/adoption journal takes precedence over ordinary V1 binding."""
    state = Path(root) / ".p_ases" / "state" / str(issue_number)
    return any(
        (state / name).exists() or (state / name).is_symlink()
        for name in (
            "execution-epoch.json", "execution-epoch-attachment.json",
            "execution-adoption.json", "workspace-attachment.json",
        )
    )


def bind_work(repository_root: Path, *, repository: str, issue_number: int, adc_comment_id: int,
              adc_sha256: str, base_ref: str, branch_ref: str,
              expected_base_sha40: str | None = None) -> WorkResult:
    root = Path(repository_root).resolve()
    if _has_persisted_execution_epoch(root, issue_number):
        raise WorkError("existing execution epoch takes precedence; ordinary V1 binding is forbidden")
    base_ref, branch_ref = validate_ref(base_ref), validate_ref(branch_ref)
    path = execution_binding_path(root, issue_number)
    _reject_symlink_path(path, "ExecutionBinding path")
    before_clean, before_head, before_branch = worktree_clean(root), head_sha40(root), current_branch(root)
    if not before_clean:
        raise WorkError("ExecutionBinding requires a clean worktree")
    if before_branch != branch_ref:
        raise WorkError("current branch differs from the requested bound branch")
    prior = read_binding(path, legacy_branch_ref=branch_ref) if path.exists() else None
    if prior is not None and (prior.repository != repository or prior.issue_number != issue_number
                              or prior.base_ref != base_ref or prior.branch_ref != branch_ref
                              or Path(prior.work_directory) != root):
        raise WorkError("existing ExecutionBinding conflicts in repository, Issue, base, branch, or worktree")
    if prior is not None and prior.adc_comment_id != adc_comment_id:
        base_sha = prior.base_sha
        if expected_base_sha40 is not None and expected_base_sha40 != base_sha:
            raise WorkError("ADC supersession must retain the frozen ExecutionBinding base SHA")
    else:
        base_sha = resolve_base(root, base_ref, expected_sha40=expected_base_sha40)
    if before_head != base_sha and not is_ancestor(root, base_sha, before_head):
        raise WorkError("current branch is not a descendant of the selected frozen base")
    expected = ExecutionBinding(repository, issue_number, adc_comment_id, adc_sha256,
                                base_ref, base_sha, branch_ref, str(root), base_sha).validate()
    if prior == expected:
        binding = prior
        write_binding(path, binding)
    else:
        binding = expected
        write_binding(path, binding)
    remote_after = base_sha if prior is not None and prior.adc_comment_id != adc_comment_id else resolve_base(root, base_ref)
    after_head, after_branch, after_clean = head_sha40(root), current_branch(root), worktree_clean(root)
    if (((prior is None or prior.adc_comment_id == adc_comment_id) and remote_after != base_sha)
            or after_head != before_head or after_branch != before_branch
            or not after_clean):
        raise WorkError("worktree or remote base changed during binding; frozen evidence was retained")
    context = WorkContext(binding, after_head, after_branch, after_clean, binding_digest(binding)).validate()
    checkpoint_file, checkpoint = _save_checkpoint(
        root, issue_number, binding, after_head, after_clean, "bind",
        (("execution-binding", binding_digest(binding)),),
    )
    return WorkResult("BOUND", binding, context, remote_after, checkpoint_file, checkpoint.sha256)


def recover_work(repository_root: Path, *, repository: str, issue_number: int,
                 adc_comment_id: int, adc_sha256: str, expected_branch_ref: str) -> WorkResult:
    root = Path(repository_root).resolve()
    if _has_persisted_execution_epoch(root, issue_number):
        raise WorkError("existing execution epoch takes precedence; ordinary V1 recovery is forbidden")
    path = execution_binding_path(root, issue_number)
    _reject_symlink_path(path, "ExecutionBinding path")
    try:
        binding = read_binding(path)
    except ExecutionError as exc:
        raise WorkError(f"frozen ExecutionBinding cannot be recovered: {exc}") from exc
    if (binding.repository != repository or binding.issue_number != issue_number
            or binding.adc_comment_id != adc_comment_id or binding.adc_sha256 != adc_sha256
            or Path(binding.work_directory) != root):
        raise WorkError("ExecutionBinding belongs to a different repository, Issue, ADC, or worktree")
    if not worktree_clean(root):
        raise WorkError("recover requires a clean worktree; existing owner files are preserved")
    branch, current = current_branch(root), head_sha40(root)
    if branch != validate_ref(expected_branch_ref) or branch != binding.branch_ref:
        raise WorkError("current branch differs from the explicitly expected work branch")
    if current != binding.base_sha and not is_ancestor(root, binding.base_sha, current):
        raise WorkError("current HEAD diverges from the frozen base; no reset or new base is selected")
    remote_now = resolve_base(root, binding.base_ref)
    drift = remote_now != binding.base_sha
    context = WorkContext(binding, current, branch, True, binding_digest(binding)).validate()
    if drift:
        return WorkResult(
            "BLOCKED", binding, context, remote_now, reasons=(
                "remote base has advanced; the original frozen base was retained and no rebase/reset was attempted",
            ),
        )
    checkpoint_file, checkpoint = _save_checkpoint(
        root, issue_number, binding, current, True, "recover",
        (("execution-binding", binding_digest(binding)),),
    )
    return WorkResult("RECOVERED", binding, context, remote_now,
                      checkpoint_file, checkpoint.sha256)
