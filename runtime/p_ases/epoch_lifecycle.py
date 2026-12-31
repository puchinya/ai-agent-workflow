"""Issue-neutral one-shot execution epoch reset bound to the current approved ADC.

New resets use a typed exact-subject authorization and append-only Intent/Applied.
Older ADC bodies and pointer chains are never consulted. An existing active epoch
is always read via the immutable current-epoch reader.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from .adc import ADCError, VerifiedADC, verify_adc
from .current_epoch import ActiveExecutionEpoch, CurrentEpochError, _carrier, epoch_paths, read_current_epoch
from .git import GitError, current_branch, head_sha40, is_ancestor, worktree_clean
from .github import GitHub, GitHubError
from .path_safety import path_has_symlink
from .phases import PhaseError, resolve_issue_kind, valid_ordinary_kind_labels
from .verification_reads import verified_reads

AUTH_SCHEMA = "PASES_EXECUTION_EPOCH_RESET_AUTH_V1"
INTENT_SCHEMA = "PASES_ISSUE_PHASE_EPOCH_REBASE_INTENT_V1"
APPLIED_SCHEMA = "PASES_ISSUE_PHASE_EPOCH_REBASE_APPLIED_V1"
ORIGIN_SCHEMA = "PASES_ISSUE_EXECUTION_EPOCH_V3"
ATTACHMENT_SCHEMA = "PASES_EXECUTION_EPOCH_ATTACHMENT_V3"
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
AUTH_FIELDS = {
    "schema", "repository", "issue_number", "issue_id", "owner_id", "base_ref",
    "base_sha40", "branch_ref", "from_phase", "to_phase", "labels_before",
    "labels_after", "historical_binding_provenance", "historical_binding_sha256",
    "predecessor_epoch_id", "predecessor_epoch_sha256", "max_applications",
}


class EpochLifecycleError(ValueError):
    """The current subject is not authorized or an operation may have been attempted."""


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise EpochLifecycleError("authorization JSON has duplicate keys")
        result[key] = value
    return result


def _json(value: Mapping[str, Any]) -> bytes:
    return json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _record(schema: str, payload: Mapping[str, Any]) -> str:
    return f"<!-- {schema}\n{_json(payload).decode('utf-8')}\n-->"


def _authorization(verified: VerifiedADC, repository: str, issue_number: int) -> tuple[dict[str, Any], str]:
    content = verified.contract.content
    if not isinstance(content, bytes):
        raise EpochLifecycleError("current approved ADC content is unavailable")
    try:
        text = content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise EpochLifecycleError("current ADC is not UTF-8") from exc
    prefix = f"<!-- {AUTH_SCHEMA}\n"
    rows = [part.split("\n-->", 1)[0] for part in text.split(prefix)[1:]]
    if len(rows) != 1 or not text.count(prefix) == 1 or "\n-->" not in text.split(prefix)[1]:
        raise EpochLifecycleError("current ADC must declare one canonical execution epoch reset")
    raw = rows[0]
    try:
        value = json.loads(raw, object_pairs_hook=_pairs)
    except (ValueError, TypeError) as exc:
        raise EpochLifecycleError("epoch reset authorization is malformed") from exc
    if (not isinstance(value, dict) or set(value) != AUTH_FIELDS
            or _json(value).decode("utf-8") != raw
            or value.get("schema") != AUTH_SCHEMA
            or value.get("repository", "").casefold() != repository.casefold()
            or value.get("issue_number") != issue_number
            or type(value.get("issue_id")) is not int or value["issue_id"] < 1
            or type(value.get("owner_id")) is not int or value["owner_id"] < 1
            or value.get("from_phase") not in {"ready", "execution", "verification"}
            or value.get("to_phase") != "requirements"
            or value.get("max_applications") != 1
            or value.get("historical_binding_provenance") != "UNVERIFIED"
            or not isinstance(value.get("base_sha40"), str)
            or SHA40.fullmatch(value["base_sha40"]) is None
            or any(x is not None and (not isinstance(x, str) or SHA256.fullmatch(x) is None)
                   for x in (value.get("historical_binding_sha256"),
                             value.get("predecessor_epoch_id"),
                             value.get("predecessor_epoch_sha256")))
            or (value.get("predecessor_epoch_id") is None)
               != (value.get("predecessor_epoch_sha256") is None)
            or not isinstance(value.get("base_ref"), str) or not value["base_ref"]
            or not isinstance(value.get("branch_ref"), str) or not value["branch_ref"]):
        raise EpochLifecycleError("epoch reset authorization does not bind the current exact subject")
    before, after = value["labels_before"], value["labels_after"]
    if (not isinstance(before, list) or not isinstance(after, list)
            or any(not isinstance(x, str) for x in before + after)
            or before != sorted(set(before)) or after != sorted(set(after))
            or not valid_ordinary_kind_labels(before)
            or any(x.startswith("attention:") for x in before + after)
            or sorted(x for x in before if not x.startswith("phase:"))
               != sorted(x for x in after if not x.startswith("phase:"))
            or [x for x in before if x.startswith("phase:")] != [f"phase:{value['from_phase']}"]
            or [x for x in after if x.startswith("phase:")] != ["phase:requirements"]):
        raise EpochLifecycleError("epoch reset authorization has invalid exact label sets")
    return value, _sha(_json(value))


@verified_reads
def _live(github: GitHub, root: Path, issue_number: int, adc: VerifiedADC,
          auth: Mapping[str, Any], labels: list[str]) -> tuple[dict[str, Any], int, int, str]:
    """Check the entire mutable subject at each write boundary."""
    try:
        current = verify_adc(github, issue_number)
        metadata = github.repository_metadata()
        actor = github.authenticated_user()
        issue = github.issue(issue_number)
        branch = current_branch(root)
        head = head_sha40(root)
        remote = github.branch(branch)
        label_rows = issue.get("labels") if isinstance(issue, dict) else None
        names = [row.get("name") for row in label_rows] if isinstance(label_rows, list) else []
        owner = metadata.get("owner") if isinstance(metadata, dict) else None
        owner_id = owner.get("id") if isinstance(owner, dict) else None
        if (current.pointer != adc.pointer or current.pointer.state != "approved"
                or current.contract.sha256 != adc.contract.sha256
                or not isinstance(metadata, dict)
                or metadata.get("full_name", "").casefold() != github.repo.casefold()
                or type(metadata.get("id")) is not int or metadata["id"] < 1
                or not isinstance(owner, dict) or owner.get("type") != "User"
                or owner_id != auth["owner_id"]
                or not isinstance(actor, dict) or actor.get("type") != "User"
                or actor.get("id") != owner_id
                or not isinstance(issue, dict) or issue.get("number") != issue_number
                or issue.get("id") != auth["issue_id"] or issue.get("state") != "open"
                or issue.get("pull_request") is not None
                or issue.get("repository_url") != f"https://api.github.com/repos/{github.repo}"
                or sorted(names) != labels or len(names) != len(set(names))
                or branch != auth["branch_ref"]
                or remote.get("commit", {}).get("sha") != head
                or not is_ancestor(root, auth["base_sha40"], head)
                or not worktree_clean(root)):
            raise EpochLifecycleError("epoch reset live ADC, owner, Issue, labels or worktree changed")
        resolve_issue_kind(issue)
        if not isinstance(issue.get("body"), str):
            raise EpochLifecycleError("epoch reset requires unchanged textual Issue body")
        return issue, metadata["id"], owner_id, head
    except (ADCError, GitHubError, GitError, PhaseError, OSError) as exc:
        raise EpochLifecycleError(f"epoch reset live readback failed: {exc}") from exc


def _attempt(root: Path, issue_number: int, name: str, digest: str, *,
             namespace: str = "epoch-reset") -> None:
    if namespace not in {"epoch-reset", "phase-rework"}:
        raise EpochLifecycleError("unsupported one-shot journal namespace")
    directory = root / ".p_ases" / "state" / str(issue_number)
    path = directory / f"{namespace}-{name}.attempt"
    if path_has_symlink(path, root=root):
        raise EpochLifecycleError("epoch reset attempt marker uses a symbolic link")
    directory.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise EpochLifecycleError(f"{namespace} operation was already attempted; read-only reconciliation required") from exc
    with os.fdopen(fd, "wb") as stream:
        stream.write((digest + "\n").encode("ascii"))
        stream.flush()
        os.fsync(stream.fileno())


def _post(github: GitHub, root: Path, issue_number: int, label: str,
          schema: str, payload: Mapping[str, Any], owner_id: int, *,
          namespace: str = "epoch-reset") -> tuple[int, str]:
    body = _record(schema, payload)
    _attempt(root, issue_number, label, _sha(body.encode("utf-8")),
             namespace=namespace)
    try:
        created = github.create_issue_comment(issue_number, body)
        comment_id = created.get("id") if isinstance(created, dict) else None
        if type(comment_id) is not int or comment_id < 1:
            raise EpochLifecycleError("epoch comment POST has no valid ID")
        record = github.issue_comment(issue_number, comment_id)
    except GitHubError as exc:
        raise EpochLifecycleError("epoch comment outcome is ambiguous; never retry POST") from exc
    if (not isinstance(record, dict) or record.get("body") != body
            or record.get("id") != comment_id
            or record.get("issue_url") != f"https://api.github.com/repos/{github.repo}/issues/{issue_number}"
            or record.get("created_at") != record.get("updated_at")
            or not isinstance(record.get("user"), dict)
            or record["user"].get("id") != owner_id):
        raise EpochLifecycleError("epoch comment direct readback differs from the posted record")
    return comment_id, _sha(body.encode("utf-8"))


def _create_once(path: Path, raw: bytes, root: Path) -> None:
    if path_has_symlink(path, root=root):
        raise EpochLifecycleError("epoch state path uses a symbolic link")
    if path.exists():
        if not path.is_file() or path.read_bytes() != raw:
            raise EpochLifecycleError("immutable execution epoch file has conflicting bytes")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise EpochLifecycleError("epoch state was concurrently created") from exc
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _no_remote_epoch_journal(github: GitHub, issue_number: int, comment_count: Any) -> None:
    """Stream all remote epoch attempts, retaining no historical ADC bodies.

    A new epoch has no trusted origin bound, unlike Phase rework. Scanning the
    entire operation-journal window remains mandatory until a durable remote
    index can prove the absence of any prior Intent/Applied.
    """
    if type(comment_count) is not int or comment_count < 1:
        raise EpochLifecycleError("epoch reset requires a valid current Issue comment count")
    for page in github.issue_comment_pages_newest(issue_number, comment_count):
        if not isinstance(page, list):
            raise EpochLifecycleError("remote epoch reset journal page is malformed")
        for row in page:
            if (not isinstance(row, dict) or type(row.get("id")) is not int
                    or row["id"] < 1 or not isinstance(row.get("body"), str)):
                raise EpochLifecycleError("remote epoch reset journal comment is malformed")
            if row["body"].startswith((
                    f"<!-- {INTENT_SCHEMA}\n", f"<!-- {APPLIED_SCHEMA}\n",
            )):
                raise EpochLifecycleError(
                    "remote epoch reset journal already exists; read-only reconciliation required"
                )


def _epoch_id(record: Mapping[str, Any]) -> str:
    return _sha(_json({
        "schema": ORIGIN_SCHEMA,
        **{key: record[key] for key in (
            "repository", "issue_number", "issue_id", "adc_comment_id", "adc_sha256",
            "authorization_sha256", "branch_ref", "base_sha40",
        )},
    }))


def _origin_record(applied: Mapping[str, Any], applied_id: int, applied_sha: str) -> dict[str, Any]:
    """Project one exact Applied record onto its immutable local origin."""
    origin = {
        "schema": ORIGIN_SCHEMA,
        **{key: applied[key] for key in (
            "repository", "issue_number", "issue_id", "adc_comment_id", "adc_sha256",
            "base_ref", "base_sha40", "branch_ref", "epoch_id",
            "intent_comment_id", "intent_body_sha256",
            "predecessor_epoch_id", "predecessor_epoch_sha256",
            "historical_binding_provenance", "historical_binding_sha256",
        )},
        "applied_comment_id": applied_id, "applied_body_sha256": applied_sha,
    }
    origin["sha256"] = _sha(_json(origin))
    return origin


def _attachment_record(origin: Mapping[str, Any], root: Path) -> dict[str, Any]:
    return {
        "schema": ATTACHMENT_SCHEMA,
        **{key: origin[key] for key in (
            "repository", "issue_number", "adc_comment_id", "adc_sha256", "base_ref",
            "base_sha40", "branch_ref", "epoch_id", "intent_comment_id",
            "intent_body_sha256", "applied_comment_id", "applied_body_sha256",
        )},
        "epoch_sha256": origin["sha256"], "work_directory": str(root),
    }


def _published_epoch_rows(github: GitHub, issue_number: int, comment_count: Any
                          ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Collect every epoch record and V3 Phase receipt from the full journal window."""
    from .phase_evidence import SENTINEL_V3
    if type(comment_count) is not int or comment_count < 1:
        raise EpochLifecycleError("epoch restoration requires a valid current Issue comment count")
    intents: list[dict[str, Any]] = []
    applied: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    seen: set[int] = set()
    for page in github.issue_comment_pages_newest(issue_number, comment_count):
        if not isinstance(page, list):
            raise EpochLifecycleError("epoch journal page is malformed")
        for row in page:
            if (not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] < 1
                    or row["id"] in seen or not isinstance(row.get("body"), str)):
                raise EpochLifecycleError("epoch journal comment is malformed or repeated")
            seen.add(row["id"])
            for prefix, rows in ((f"<!-- {INTENT_SCHEMA}\n", intents),
                                 (f"<!-- {APPLIED_SCHEMA}\n", applied),
                                 (f"{SENTINEL_V3}\n", receipts)):
                if row["body"].startswith(prefix):
                    rows.append(row)
    if len(seen) != comment_count:
        raise EpochLifecycleError("epoch journal scan is incomplete")
    return intents, applied, receipts


def _verify_active_receipts(github: GitHub, active: ActiveExecutionEpoch, owner_id: int,
                            receipts: list[dict[str, Any]]) -> None:
    """Require published receipts of the active generation to name this exact origin."""
    from .phase_evidence import PhaseDecision, PhaseEvidenceError
    matched = 0
    for listed in receipts:
        try:
            payload = PhaseDecision.from_body(listed["body"]).payload
        except PhaseEvidenceError as exc:
            raise EpochLifecycleError(f"published Phase receipt is invalid: {exc}") from exc
        if payload["phase_generation_comment_id"] != active.applied_comment_id:
            continue
        direct = github.issue_comment(active.issue_number, listed["id"])
        if (not isinstance(direct, dict) or direct.get("id") != listed["id"]
                or direct.get("body") != listed["body"]
                or direct.get("issue_url")
                   != f"https://api.github.com/repos/{github.repo}/issues/{active.issue_number}"
                or not isinstance(direct.get("created_at"), str)
                or direct["created_at"] != direct.get("updated_at")
                or not isinstance(direct.get("user"), dict) or direct["user"].get("id") != owner_id
                or payload["phase_generation_sha256"] != active.applied_body_sha256
                or payload["repository"] != active.repository
                or payload["issue_number"] != active.issue_number
                or payload["branch_ref"] != active.branch_ref
                or payload["binding_sha256"] != active.sha256):
            raise EpochLifecycleError("active Phase receipt does not bind the published execution epoch")
        matched += 1
    if not matched:
        raise EpochLifecycleError("epoch restoration requires a published receipt of the active Phase generation")


def restore_execution_epoch(github: GitHub, root: Path, issue_number: int) -> dict[str, Any]:
    """Recreate two missing local epoch files from their published records.

    This never writes to GitHub, changes labels or starts another epoch. One
    missing file, or any competing record, stays blocked for manual review.
    """
    from .phase_evidence import PhaseEvidenceError, _verified_adc_history
    root = Path(root).resolve()
    if type(issue_number) is not int or issue_number < 1:
        raise EpochLifecycleError("execution epoch Issue number must be positive")
    local, attachment_path = epoch_paths(root, issue_number)
    try:
        if any(path_has_symlink(path, root=root) for path in (local, attachment_path)):
            raise EpochLifecycleError("epoch state path uses a symbolic link")
        present = [path.exists() for path in (local, attachment_path)]
        if all(present):
            active = read_current_epoch(github, root, issue_number)
            return {"status": "NOOP", "issue": issue_number, "epoch_id": active.epoch_id,
                    "epoch_sha256": active.sha256, "local_files_created": 0, "writes_performed": 0}
        if any(present):
            raise EpochLifecycleError("epoch restoration requires both local epoch files to be absent")
        binding = local.with_name("execution-binding.json")
        if binding.exists() or binding.is_symlink():
            raise EpochLifecycleError("cannot restore an epoch beside a current V1 Binding")
        verified = verify_adc(github, issue_number)
        if verified.pointer.state != "approved":
            raise EpochLifecycleError("epoch restoration requires the current approved ADC")
        metadata = github.repository_metadata()
        owner = metadata.get("owner") if isinstance(metadata, dict) else None
        owner_id = owner.get("id") if isinstance(owner, dict) else None
        if (not isinstance(metadata, dict) or metadata.get("full_name") != github.repo
                or not isinstance(owner, dict) or owner.get("type") != "User"
                or type(owner_id) is not int or owner_id < 1):
            raise EpochLifecycleError("epoch restoration repository or owner identity is invalid")
        issue = github.issue(issue_number)
        intents, applied_rows, receipts = _published_epoch_rows(
            github, issue_number, issue.get("comments") if isinstance(issue, dict) else None,
        )
        if len(intents) != 1 or len(applied_rows) != 1:
            raise EpochLifecycleError("epoch restoration requires exactly one published Intent/Applied pair")
        intent, intent_sha, intent_row = _carrier(
            github, issue_number, intents[0]["id"], INTENT_SCHEMA, None, owner_id,
        )
        applied, applied_sha, applied_row = _carrier(
            github, issue_number, applied_rows[0]["id"], APPLIED_SCHEMA, None, owner_id,
        )
        shared = AUTH_FIELDS - {"schema"} | {
            "repository_id", "adc_comment_id", "adc_sha256", "authorization_sha256",
            "epoch_id", "head_sha40", "issue_body_sha256",
        }
        if (intent_row["body"] != intents[0]["body"] or applied_row["body"] != applied_rows[0]["body"]
                or set(intent) != shared | {"schema", "created_at"}
                or set(applied) != shared | {"schema", "applied_at", "intent_comment_id", "intent_body_sha256"}
                or any(intent[key] != applied[key] for key in shared)
                or applied["intent_comment_id"] != intents[0]["id"]
                or applied["intent_body_sha256"] != intent_sha
                or intents[0]["id"] >= applied_rows[0]["id"]
                or applied["repository"] != github.repo or applied["issue_number"] != issue_number
                or applied["repository_id"] != metadata.get("id") or applied["owner_id"] != owner_id
                or applied["epoch_id"] != _epoch_id(applied)):
            raise EpochLifecycleError("published epoch Intent/Applied pair does not prove one exact origin")
        if not any(row.pointer.comment_id == applied["adc_comment_id"]
                   and row.contract.sha256 == applied["adc_sha256"] and row.pointer.state == "approved"
                   for row in _verified_adc_history(github, issue_number, verified)):
            raise EpochLifecycleError("epoch origin ADC is outside the verified current ADC chain")
        origin = _origin_record(applied, applied_rows[0]["id"], applied_sha)
        candidate = read_current_epoch(github, root, issue_number, verified, restoration_candidate=origin)
        _verify_active_receipts(github, candidate, owner_id, receipts)
        _create_once(local, _json(origin) + b"\n", root)
        _create_once(attachment_path, _json(_attachment_record(origin, root)) + b"\n", root)
        if read_current_epoch(github, root, issue_number, verified) != candidate:
            raise EpochLifecycleError("restored execution epoch failed exact readback")
        return {"status": "RESTORED", "issue": issue_number, "epoch_id": candidate.epoch_id,
                "epoch_sha256": candidate.sha256, "local_files_created": 2, "writes_performed": 0}
    except (ADCError, GitError, GitHubError, CurrentEpochError, PhaseEvidenceError, OSError) as exc:
        raise EpochLifecycleError(str(exc)) from exc


def reset_execution_epoch(github: GitHub, root: Path, issue_number: int) -> dict[str, Any]:
    """Append a newly authorized epoch exactly once; completed retries do no writes."""
    root = Path(root).resolve()
    if type(issue_number) is not int or issue_number < 1:
        raise EpochLifecycleError("execution epoch Issue number must be positive")
    local, attachment_path = epoch_paths(root, issue_number)
    if (local.exists() or local.is_symlink()
            or attachment_path.exists() or attachment_path.is_symlink()):
        try:
            active = read_current_epoch(github, root, issue_number)
        except (CurrentEpochError, GitHubError, ValueError, OSError) as exc:
            raise EpochLifecycleError(f"existing epoch is incomplete or invalid: {exc}") from exc
        return {"status": "NOOP", "issue": issue_number,
                "epoch_id": active.epoch_id, "applied_comment_id": active.applied_comment_id,
                "writes_performed": 0}
    binding = local.with_name("execution-binding.json")
    if binding.exists() or binding.is_symlink():
        raise EpochLifecycleError("cannot reset an Issue with a current V1 Binding")
    try:
        verified = verify_adc(github, issue_number)
        if verified.pointer.state != "approved":
            raise EpochLifecycleError("epoch reset requires the current approved ADC")
        auth, auth_sha = _authorization(verified, github.repo, issue_number)
        issue, repo_id, owner_id, head = _live(
            github, root, issue_number, verified, auth, auth["labels_before"],
        )
        issue_sha = _sha(issue["body"].encode("utf-8"))
        epoch_id = _epoch_id({
            **auth, "repository": github.repo,
            "adc_comment_id": verified.pointer.comment_id,
            "adc_sha256": verified.pointer.sha256, "authorization_sha256": auth_sha,
        })
        intent = {
            **auth, "schema": INTENT_SCHEMA, "repository": github.repo, "repository_id": repo_id,
            "adc_comment_id": verified.pointer.comment_id, "adc_sha256": verified.pointer.sha256,
            "authorization_sha256": auth_sha, "epoch_id": epoch_id,
            "head_sha40": head, "issue_body_sha256": issue_sha,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        # This is a one-shot writer. A missing local journal is never permission
        # to duplicate an already published remote Intent or Applied record.
        _no_remote_epoch_journal(github, issue_number, issue.get("comments"))
        # Place the mutable Issue readback after the journal scan, nearest the POST.
        before_intent, *_ = _live(github, root, issue_number, verified, auth, auth["labels_before"])
        if before_intent.get("body") != issue["body"]:
            raise EpochLifecycleError("epoch Issue body changed before Intent")
        if before_intent.get("comments") != issue["comments"]:
            raise EpochLifecycleError("epoch Issue comments changed during journal preflight")
        intent_id, intent_sha = _post(
            github, root, issue_number, "intent", INTENT_SCHEMA, intent, owner_id,
        )
        before_labels, *_ = _live(github, root, issue_number, verified, auth, auth["labels_before"])
        if before_labels.get("body") != issue["body"]:
            raise EpochLifecycleError("epoch Issue body changed before label update")
        _attempt(root, issue_number, "labels", _sha(_json({
            "intent_id": intent_id, "intent_sha256": intent_sha, "labels_after": auth["labels_after"],
        })))
        try:
            github.replace_issue_labels(issue_number, auth["labels_after"])
        except GitHubError as exc:
            raise EpochLifecycleError("epoch label PUT is ambiguous; no retry is permitted") from exc
        after_issue, *_ = _live(github, root, issue_number, verified, auth, auth["labels_after"])
        if after_issue.get("body") != issue["body"]:
            raise EpochLifecycleError("epoch Issue body changed after label update")
        applied = {
            **{k: v for k, v in intent.items() if k != "created_at"},
            "schema": APPLIED_SCHEMA, "intent_comment_id": intent_id,
            "intent_body_sha256": intent_sha,
            "applied_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        applied_id, applied_sha = _post(
            github, root, issue_number, "applied", APPLIED_SCHEMA, applied, owner_id,
        )
        origin = _origin_record(applied, applied_id, applied_sha)
        _create_once(local, _json(origin) + b"\n", root)
        _create_once(attachment_path, _json(_attachment_record(origin, root)) + b"\n", root)
        active = read_current_epoch(github, root, issue_number, verified)
        if active.epoch_id != epoch_id:
            raise EpochLifecycleError("new execution epoch failed exact origin readback")
        return {"status": "APPLIED", "issue": issue_number,
                "epoch_id": epoch_id, "applied_comment_id": applied_id,
                "writes_performed": 3}
    except (ADCError, GitError, GitHubError, CurrentEpochError, OSError) as exc:
        raise EpochLifecycleError(str(exc)) from exc
