"""Ordered list of the conditions before the merge of an ordinary Issue (REQ-GRD-004).

The list is advice. It calls existing readers, writes nothing, and replaces no
gate. A state that cannot be read is ``UNKNOWN`` and never counts as satisfied.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from .acceptance import read_acceptance_result
from .approval_order import merge_reviews
from .audits import IndependentReviewV3, read_independent_review, read_self_audit
from .commit_guard import guard_status
from .delivery import read_readiness
from .evidence_store import VerificationSubject
from .execution import execution_identity_base
from .git import head_sha40, worktree_clean
from .github import GitHubError
from .phases import IssueKind, Phase
from .user_review import COMMENT_NOTICE, UserReviewSubject, review_session_path
from .verification import read_verification_result

CLI = "python -m p_ases"
ASK = "ask with its `approval_question`, or with its `presentation` on a host without the question dialog"
WORK_PHASES = {Phase.EXECUTION, Phase.VERIFICATION, Phase.USER_REVIEW}
PHASE_ORDER = (Phase.REQUIREMENTS, Phase.SPECIFICATION, Phase.DESIGN, Phase.READY, Phase.EXECUTION)


@dataclass(frozen=True)
class Outcome:
    satisfied: bool
    reason: str
    next_step: str = ""
    owner_approval: bool = False


@dataclass(frozen=True)
class Readers:
    """Existing read-only functions that the CLI owns."""

    issue_state: Callable[[Any], tuple[IssueKind, Phase, frozenset[Any]]]
    approved_adc: Callable[[], Any]
    execution_identity: Callable[[Any], Any]
    path_scope: Callable[[Any, Any], dict[str, Any]]
    pr_binding: Callable[[], Any]
    merge_details: Callable[[int, str], dict[str, Any]]
    published: Callable[[str, dict[str, Any]], bool]
    review_record: Callable[[Path], tuple[Any, Any, str]]


@dataclass
class State:
    github: Any
    root: Path
    issue_number: int
    readers: Readers
    values: dict[str, Any] = field(default_factory=dict)

    @property
    def subject_arguments(self) -> str:
        """The command reads the pull request, the HEAD, and the Plan from the records."""
        return f"{self.issue_number} auto"


def _unreadable(error: BaseException) -> bool:
    """Tell an unreadable state from a check that was completed and refused."""
    seen: BaseException | None = error
    while seen is not None:
        if isinstance(seen, FileNotFoundError):
            return False
        if isinstance(seen, (GitHubError, OSError, UnicodeError, json.JSONDecodeError)):
            return True
        seen = seen.__cause__ or seen.__context__
    return not isinstance(error, (ValueError, RuntimeError))


def _attempt(reader: Callable[[], Any], next_step: str, *, owner_approval: bool = False) -> tuple[Any, Outcome | None]:
    try:
        return reader(), None
    except Exception as exc:
        if _unreadable(exc):
            raise
        return None, Outcome(False, str(exc), next_step, owner_approval)


def _issue(state: State) -> Outcome:
    row = state.github.issue(state.issue_number)
    if row.get("state") == "closed":
        state.values["closed"] = True
        return Outcome(True, "the Issue was closed without completion; no condition remains"
                       if row.get("state_reason") == "not_planned" else "the Issue is closed; no condition remains")
    value, refused = _attempt(lambda: state.readers.issue_state(row),
                              "correct the state, the labels, or the parent and Sub-issue links of the Issue as the reason says")
    if refused is not None:
        return refused
    kind, phase, attention = value
    state.values.update(kind=kind, phase=phase)
    if kind not in {IssueKind.SINGLE, IssueKind.CHILD}:
        return Outcome(False, f"delivery next supports only a single or child Issue, not {kind.value}",
                       "use the delivery commands of this Issue kind")
    if attention:
        return Outcome(False, "the Issue has an attention:* label", "clear it through the attention workflow")
    return Outcome(True, f"kind {kind.value}, phase {phase.value}")


def _adc(state: State) -> Outcome:
    value, refused = _attempt(
        state.readers.approved_adc,
        f"{CLI} delivery owner-authorize-plan ADC_APPROVE --target-issue {state.issue_number} "
        f"--subject-file ADC_PATH --output PLAN_PATH; {ASK}, and after the approval run "
        f"{CLI} delivery owner-authorize-commit --plan PLAN_PATH --subject-file ADC_PATH --root .", owner_approval=True)
    if refused is not None:
        return refused
    state.values["adc"] = value
    return Outcome(True, f"approved ADC {value.contract.sha256}")


def _binding(state: State) -> Outcome:
    command = (f"{CLI} work base {state.issue_number} --root ., then "
               f"{CLI} work bind {state.issue_number} --base-ref BASE --base-sha auto --branch-ref BRANCH --root .")
    value, refused = _attempt(lambda: state.readers.execution_identity(state.values["adc"]), command)
    if refused is not None:
        return refused
    if value.adc_sha256 != state.values["adc"].contract.sha256:
        return Outcome(False, "the work binding belongs to an older ADC", command)
    state.values["identity"] = value
    return Outcome(True, f"branch {value.branch_ref}")


def _execution_phase(state: State) -> Outcome:
    phase = state.values["phase"]
    if phase in WORK_PHASES:
        return Outcome(True, f"phase {phase.value}")
    if phase not in PHASE_ORDER:
        return Outcome(False, f"phase {phase.value} is not a phase of an ordinary delivery",
                       "correct the phase:* label of the Issue")
    target = PHASE_ORDER[PHASE_ORDER.index(phase) + 1]
    evidence = "" if target is Phase.EXECUTION else (
        f"{CLI} issue phase-evidence {state.issue_number} {phase.value} {target.value} --root ., then ")
    return Outcome(False, f"phase {phase.value}",
                   f"{evidence}{CLI} issue advance {state.issue_number} {target.value} "
                   + ("" if target is Phase.EXECUTION else "--phase-evidence-comment-id auto ") + "--root .")


def _hooks(state: State) -> Outcome:
    status = state.values["guard"] = guard_status(state.root)
    if status["status"] == "INSTALLED":
        return Outcome(True, "the commit and push hooks are installed")
    if status["status"] == "UNSUPPORTED_HOOKS_PATH":
        return Outcome(False, "core.hooksPath is configured, so P-ASES cannot install its hooks",
                       "call the P-ASES check from the own hooks, or accept only the final scope audit")
    return Outcome(False, f"the Git hooks are {status['status']}",
                   f"ask the user, then {CLI} project guard install --root .")


def _snapshot(state: State) -> Outcome:
    status = state.values.get("guard") or guard_status(state.root)
    rows = [row for row in status["snapshots"] if row["issue"] == state.issue_number]
    if not rows:
        return Outcome(False, "the current branch is not the bound branch of this Issue",
                       f"git switch {state.values['identity'].branch_ref}")
    if (rows[0]["status"] != "CURRENT"
            or rows[0]["adc_sha256"] != state.values["adc"].contract.sha256):
        return Outcome(False, rows[0].get("reason", "the scope snapshot belongs to an older ADC"),
                       f"{CLI} adc preflight {state.issue_number} --current-worktree --root .")
    return Outcome(True, "the scope snapshot is current")


def _scope(state: State) -> Outcome:
    report = state.readers.path_scope(state.values["adc"], state.values["identity"])
    if report["status"] == "PASS":
        return Outcome(True, "traceability and the changed paths match the ADC")
    return Outcome(False, "; ".join(report["blockers"]),
                   f"correct the listed items, then {CLI} adc preflight {state.issue_number} "
                   "--current-worktree --root .")


def _pull_request(state: State) -> Outcome:
    identity = state.values["identity"]
    base_ref = execution_identity_base(identity)[0]
    rows = state.github.pull_requests_for_refs(base_ref=base_ref, head_ref=identity.branch_ref)
    opened = [row for row in rows if row.get("state") == "open"]
    head = head_sha40(state.root)
    ensure = (f"{CLI} pr ensure {state.issue_number} --branch-ref {identity.branch_ref} --base-ref {base_ref} "
              "--title TITLE --body-file BODY_PATH --root .")
    if len(opened) > 1:
        raise ValueError("more than one open pull request uses the bound branch")
    if not opened:
        merged = [row for row in rows if row.get("merged_at") and row["head"]["sha"] == head]
        if merged:
            state.values["merged"] = merged[0]["number"]
            return Outcome(True, f"pull request {merged[0]['number']} is merged")
        return Outcome(False, "no open pull request exists for the bound branch", ensure)
    pr = state.github.pull_request(opened[0]["number"])
    if pr.get("draft") is not False:
        return Outcome(False, "the pull request is a draft", "mark the pull request as ready for review")
    if not worktree_clean(state.root):
        return Outcome(False, "the worktree has changes that are not committed", "commit or remove the changes")
    if pr["head"]["sha"] != head:
        return Outcome(False, "the pull request HEAD differs from the local HEAD",
                       f"git push origin {identity.branch_ref}")
    state.values["pr"] = pr
    return Outcome(True, f"pull request {pr['number']}, HEAD {head}")


def _pr_binding(state: State) -> Outcome:
    command = (f"{CLI} pr ensure {state.issue_number} --branch-ref {state.values['identity'].branch_ref} "
               f"--base-ref {state.values['pr']['base']['ref']} --title TITLE --body-file BODY_PATH --root .")
    value, refused = _attempt(state.readers.pr_binding, command)
    if refused is not None:
        return refused
    if (value.pr_number != state.values["pr"]["number"]
            or value.pr_head_sha40 != state.values["pr"]["head"]["sha"]
            or value.adc_sha256 != state.values["adc"].contract.sha256):
        return Outcome(False, "the PRBinding belongs to another HEAD, pull request, or ADC", command)
    return Outcome(True, "the PRBinding matches the pull request HEAD")


def _closes(state: State) -> Outcome:
    pr = state.values["pr"]
    _value, refused = _attempt(
        lambda: state.readers.merge_details(pr["number"], pr["head"]["sha"]),
        f"correct the pull request: the body needs one line `Closes #{state.issue_number}`, and no other Issue "
        "may be closed by the title, the body, or a commit message")
    return refused or Outcome(True, f"the merge closes only Issue #{state.issue_number}")


NEW_RESULT = "make a new result with a new run or a new review, or record the correct result again"


class AmbiguousRecords(ValueError):
    """Two saved records have different results, and nothing shows which one is newer."""


def newest_saved(rows: Iterable[tuple[Path, Any, Any]]) -> Any:
    """Return the value of the newest record. Each row has the file, its result, and its value.

    Equal file times do not show which record is newer. Records with one outcome can replace each other, but
    different outcomes stop here, so an older PASS never decides by its file name.
    """
    timed = [(path.stat().st_mtime_ns, str(path), outcome, value) for path, outcome, value in rows]
    newest = max(row[0] for row in timed)
    latest = [row for row in timed if row[0] == newest]
    if any(row[2] != latest[0][2] for row in latest):
        raise AmbiguousRecords("these records have different results and the same file time, so the newest one is not known: "
                               + ", ".join(sorted(row[1] for row in latest)) + "; " + NEW_RESULT)
    return max(latest, key=lambda row: row[1])[3]


def _plan_path(state: State, plan_sha256: str) -> Path:
    return state.root / ".p_ases" / "plans" / str(state.issue_number) / f"{plan_sha256}.json"


def _subject_folders(state: State) -> set[str]:
    """Name the record folders of this HEAD. A folder has the digest of its subject as its name.

    Only the Plan can differ between the subjects of one HEAD and ADC, and each Plan file has its digest as its name.
    """
    pr, adc = state.values["pr"], state.values["adc"]
    return {VerificationSubject(state.github.repo, state.issue_number, pr["number"], adc.pointer.comment_id,
                                adc.contract.sha256, path.stem, pr["head"]["sha"]).sha256
            for path in _plan_path(state, "").parent.glob("*.json") if re.fullmatch(r"[0-9a-f]{64}", path.stem)}


_RECORD_HEAD = re.compile(rb'"pr_head_sha40"\s*:\s*"[0-9a-f]{40}"')


def _folder_content(folder: Path, head: bytes) -> bool | None:
    """Tell from its files whether a folder belongs to this HEAD. ``None`` means that no file shows it."""
    contents = []
    for path in folder.glob("*.json"):
        try:
            contents.append(path.read_bytes())
        except OSError:
            continue
    if any(head in content for content in contents):
        return True
    return False if any(map(_RECORD_HEAD.search, contents)) else None


def newest_record(state: State, folder: str, pattern: str, reader: Callable[[Path], Any]) -> tuple[Path, Any] | None:
    """Return the newest saved result for the exact pull request HEAD and ADC.

    A record that lost the HEAD is also read when its folder belongs to this HEAD, so the reader refuses a cut
    record and an older record cannot decide in its place. The name of the folder or another record in it shows
    this. A cut or unreadable file of another folder has no effect. When nothing shows the HEAD of its folder, the
    found record decides only when its own Plan file exists, because the names of the folders come from these files.
    """
    pr, adc = state.values["pr"], state.values["adc"].contract.sha256
    head = pr["head"]["sha"].encode("ascii")
    rows, unknown, own = [], [], _subject_folders(state)
    current: dict[Path, bool | None] = {}
    for path in (state.root / ".p_ases" / folder / str(state.issue_number)).glob(f"*/{pattern}"):
        # The record is read only when its bytes name this HEAD, so old records cost nothing.
        try:
            named = head in path.read_bytes()
        except OSError:
            named = False
        if not named:
            if path.parent not in current:  # Each folder is read once, whatever number of records it has.
                current[path.parent] = path.parent.name in own or _folder_content(path.parent, head)
            if current[path.parent] is None:
                unknown.append(path)
            if not current[path.parent]:
                continue
        value = reader(path)
        subject = value.subject
        if (subject.issue_number, subject.pr_number, subject.pr_head_sha40, subject.adc_sha256) == (
                state.issue_number, pr["number"], pr["head"]["sha"], adc):
            result = value.verdict if hasattr(value, "verdict") else value.status
            rows.append((path, (type(value), result, subject.plan_sha256), (path, value)))
    if not rows:
        return None
    found = newest_saved(rows)
    if unknown and not _plan_path(state, found[1].subject.plan_sha256).is_file():
        raise ValueError("a damaged record can belong to this HEAD, because the Verification Plan file of the newest "
                         "result is missing; store the same Plan again, or make a new result with a new run or a new "
                         "review: "
                         + ", ".join(sorted(map(str, unknown))))
    return found


def _status_refusal(value: Any) -> str:
    """Say why a result with a status does not pass; an empty text means PASS."""
    if value.status == "PASS":
        return ""
    reasons = "; ".join(getattr(value, "reasons", ()))
    return f"the newest result is {value.status}" + (f": {reasons}" if reasons else "")


def review_refusal(review: Any) -> str:
    """Say why an Independent Review does not pass. It has a verdict and no status."""
    if not isinstance(review, IndependentReviewV3):
        return "the newest review has an older format without review units, which Readiness does not accept"
    return "" if review.verdict == "PASS" else f"the newest review has the verdict {review.verdict}"


def _saved(state: State, name: str, folder: str, pattern: str, reader: Callable[[Path], Any],
           next_step: str, refusal: Callable[[Any], str] = _status_refusal) -> Outcome:
    found = newest_record(state, folder, pattern, reader)
    if found is None:
        return Outcome(False, "no result exists for the current pull request HEAD", next_step)
    path, value = found
    if reason := refusal(value):
        return Outcome(False, reason, next_step)
    state.values[name] = path, value
    return Outcome(True, f"PASS for the current HEAD: {path.relative_to(state.root).as_posix()}")


def _verification(state: State) -> Outcome:
    result = _saved(state, "verification", "verification", "*.json", read_verification_result,
                    f"{CLI} verification final {state.subject_arguments} --root .")
    if result.satisfied:
        _path, value = state.values["verification"]
        if not state.readers.published("verification", value.as_json()):
            return Outcome(False, "the result is not published on the Issue",
                           f"{CLI} verification published {state.issue_number} auto --root .")
    return result


def _acceptance(state: State) -> Outcome:
    result = _saved(state, "acceptance", "acceptance", "*.json", read_acceptance_result,
                    f"{CLI} acceptance prepare {state.subject_arguments} TYPE OBSERVATIONS --root ., then "
                    f"{CLI} acceptance validate {state.subject_arguments} TYPE OBSERVATIONS auto --root .")
    if result.satisfied:
        _path, value = state.values["acceptance"]
        if not state.readers.published("acceptance", value.as_json()):
            return Outcome(False, "the result is not published on the Issue",
                           f"{CLI} acceptance publish {state.issue_number} auto --root .")
    return result


def _self_audit(state: State) -> Outcome:
    return _saved(state, "self_audit", "audits", "self-*.json", read_self_audit,
                  f"{CLI} audit self {state.subject_arguments} INPUT --root .")


def _independent_review(state: State) -> Outcome:
    return _saved(state, "independent_review", "audits", "independent-*.json", read_independent_review,
                  "if a review did not pass, first fix its findings in a new commit; "
                  "let the same reviewer subagent (for the first review, a new one) review the current HEAD, then "
                  f"{CLI} audit independent {state.subject_arguments} INPUT --output-sha256 DIGEST --root .", review_refusal)


def _verification_phase(state: State) -> Outcome:
    phase = state.values["phase"]
    if phase in {Phase.VERIFICATION, Phase.USER_REVIEW}:
        return Outcome(True, f"phase {phase.value}")
    return Outcome(False, f"phase {phase.value}",
                   f"{CLI} issue advance {state.issue_number} verification --root .")


def _readiness(state: State) -> Outcome:
    return _saved(state, "readiness", "readiness", "*.json", read_readiness,
                  f"{CLI} delivery readiness {state.subject_arguments} --root .")


def _review_folder(state: State) -> tuple[Path, Any]:
    readiness = state.values["readiness"][1]
    subject = UserReviewSubject(readiness.subject, readiness.sha256).validate()
    return review_session_path(state.root, subject), subject


def _user_review_session(state: State) -> Outcome:
    path, _subject = _review_folder(state)
    if path.is_file():
        return Outcome(True, "the User Review session exists for this HEAD")
    return Outcome(False, "User Review was not started for this HEAD",
                   "first finish every report on the pull request and the Issue; then "
                   f"{CLI} user-review start {state.subject_arguments} --root .; "
                   f"after the start, {COMMENT_NOTICE}")


def _user_review(state: State) -> Outcome:
    path, subject = _review_folder(state)
    rows = []
    for record in path.parent.glob("*.result.json"):
        saved_subject, result, _snapshot_sha256 = state.readers.review_record(record)
        if saved_subject == subject:
            rows.append((record, result.status, result.status))
    status = newest_saved(rows) if rows else "missing"
    if status == "APPROVED":
        return Outcome(True, "the owner approved this HEAD")
    return Outcome(
        False, f"the newest User Review result is {status}; {COMMENT_NOTICE}",
        f"{CLI} delivery owner-authorize-plan USER_REVIEW --target-issue {state.issue_number} "
        f"--from-records --output PLAN_PATH; {ASK}, and after the approval run "
        f"{CLI} delivery owner-authorize-commit --plan PLAN_PATH --from-records --root .; then "
        f"{CLI} user-review sync {state.subject_arguments} --root .", owner_approval=True)


def _merge(state: State) -> Outcome:
    pull = state.values["pr"]
    included = bool(merge_reviews(state.root, state.issue_number, pull["number"], pull["head"]["sha"]))
    commit = f"{CLI} delivery owner-authorize-commit --plan PLAN_PATH --from-records --root ."
    after = (f"when the output has `approval_required: false`, run {commit} without a new question; otherwise "
             f"{ASK}, and run the command after the approval" if included
             else f"{ASK}, and after the approval run " + commit)
    return Outcome(False, f"the pull request is open; {COMMENT_NOTICE}",
                   f"{CLI} delivery owner-authorize-plan PR_MERGE --target-issue {state.issue_number} "
                   f"--from-records --output PLAN_PATH; {after}", owner_approval=not included)


# Name, conditions that must be satisfied before this one can be read, function.
CONDITIONS: tuple[tuple[str, tuple[str, ...], Callable[[State], Outcome]], ...] = (
    ("issue", (), _issue),
    ("adc", ("issue",), _adc),
    ("binding", ("adc",), _binding),
    ("phase-execution", ("issue",), _execution_phase),
    ("git-hooks", (), _hooks),
    ("scope-snapshot", ("binding",), _snapshot),
    ("traceability-and-scope", ("binding",), _scope),
    ("pull-request", ("binding",), _pull_request),
    ("pr-binding", ("pull-request",), _pr_binding),
    ("closes", ("pull-request",), _closes),
    ("verification", ("pull-request",), _verification),
    ("acceptance", ("pull-request",), _acceptance),
    ("self-audit", ("pull-request",), _self_audit),
    ("independent-review", ("pull-request",), _independent_review),
    ("phase-verification", ("verification", "acceptance", "self-audit", "independent-review"), _verification_phase),
    ("readiness", ("phase-verification",), _readiness),
    ("user-review-session", ("readiness",), _user_review_session),
    ("user-review", ("user-review-session",), _user_review),
    ("merge", ("closes", "user-review"), _merge),
)


def next_conditions(state: State, *, until: str | None = None) -> dict[str, Any]:
    """Evaluate every condition in order, or only those up to ``until``. No condition hides a later one."""
    rows: list[dict[str, Any]] = []
    satisfied: set[str] = set()
    for name, needs, function in CONDITIONS:
        waiting = [need for need in needs if need not in satisfied]
        if waiting:
            row = {"status": "WAITING", "reason": "first satisfy: " + ", ".join(waiting),
                   "next_step": "", "owner_approval_required": name in {"user-review", "merge"}}
        else:
            try:
                outcome = function(state)
                row = {"status": "SATISFIED" if outcome.satisfied else "MISSING", "reason": outcome.reason,
                       "next_step": outcome.next_step, "owner_approval_required": outcome.owner_approval}
            except Exception as exc:  # An unreadable state must never hide the other conditions.
                row = {"status": "UNKNOWN", "reason": f"cannot be read: {exc}", "next_step": "",
                       "owner_approval_required": False}
        rows.append({"condition": name, **row})
        if row["status"] == "SATISFIED":
            satisfied.add(name)
        if {"closed", "merged"} & set(state.values) or name == until:
            break
    statuses = {row["status"] for row in rows}
    status = ("CLOSED" if "closed" in state.values else "MERGED" if "merged" in state.values else
              "UNKNOWN" if "UNKNOWN" in statuses else "INCOMPLETE")
    return {"status": status, "issue": state.issue_number, "conditions": rows,
            "next": next((row["condition"] for row in rows if row["status"] in {"MISSING", "UNKNOWN"}), None),
            "writes_performed": 0}
