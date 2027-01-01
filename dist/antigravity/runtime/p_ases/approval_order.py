"""Local record of the order: plan, presentation, owner approval (REQ-GRD-001).

The records prevent procedural mistakes. They are not host attestation: a
process that can write below ``.p_ases/`` can forge them. This module imports
nothing that reads GitHub, so a host can run it for every message.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

from .git import GitError, head_sha40
from .path_safety import path_has_symlink

PLAN_SCHEMA = "PASES_APPROVAL_ORDER_PLAN_V2"
SESSION_SCHEMA = "PASES_APPROVAL_ORDER_SESSION_V1"
APPROVAL_SCHEMA = "PASES_APPROVAL_ORDER_APPROVAL_V1"
APPROVAL_PHRASES = frozenset({
    "approve", "approved", "承認する", "このshaを承認する", "この計画を承認する",
    "この草案を承認する", "全文を確認して承認する", "markdown全文を確認して承認する",
})
REJECTION_PHRASES = frozenset({
    "reject", "rejected", "差し戻す", "差し戻し", "却下", "却下する", "直してほしい", "承認しない",
})
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_PLAN_FIELDS = {"schema", "repository", "issue_number", "operation", "plan_sha256",
                "approval_scope_sha256", "source_head_sha40", "number", "presentation", "merge_scope",
                "registered_at", "ended", "record_sha256"}
_SESSION_FIELDS = {"schema", "session_sha256", "presented", "waiting_plan_sha256",
                   "approved_plan_sha256", "record_sha256"}
_PRESENTED_FIELDS = {"plan_sha256", "answer_sha256", "presented_at"}
_APPROVAL_FIELDS = {"schema", "repository", "issue_number", "operation", "plan_sha256",
                    "approval_scope_sha256", "channel", "session_sha256", "presentation_sha256",
                    "presented_at", "reply_sha256", "approved_at", "record_sha256"}
_CHANNELS = {"host_events", "owner_terminal"}
_IDENTITY = ("repository", "issue_number", "operation", "plan_sha256", "approval_scope_sha256")


class ApprovalOrderError(ValueError):
    pass


def normalized_reply(value: Any) -> str:
    return value.strip().casefold() if isinstance(value, str) else ""


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", errors="surrogatepass")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _time(value: Any) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ApprovalOrderError("approval-order record has an invalid time")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ApprovalOrderError("approval-order record has an invalid time") from exc


def _folder(root: Path) -> Path:
    return Path(os.path.abspath(root)) / ".p_ases" / "state" / "approval-order"


def _path(root: Path, kind: str, digest: str) -> Path:
    if not isinstance(digest, str) or not _SHA256.match(digest):
        raise ApprovalOrderError("approval-order identity must be a SHA-256")
    return _folder(root) / f"{kind}-{digest}.json"


def _record_digest(value: dict[str, Any]) -> str:
    body = {key: item for key, item in value.items() if key != "record_sha256"}
    return _digest(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True))


def write_record(root: Path, path: Path, value: dict[str, Any]) -> None:
    if path_has_symlink(path, root=Path(os.path.abspath(root))):
        raise ApprovalOrderError("local records must not use symbolic links")
    data = json.dumps({**value, "record_sha256": _record_digest(value)}, sort_keys=True,
                      ensure_ascii=True, indent=1) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)
    except OSError as exc:
        raise ApprovalOrderError("local record could not be written") from exc


def read_record(root: Path, path: Path, schema: str, fields: set[str]) -> dict[str, Any] | None:
    """Return a verified record, or None when it does not exist."""
    if path_has_symlink(path, root=Path(os.path.abspath(root))):
        raise ApprovalOrderError("local records must not use symbolic links")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, ValueError) as exc:
        raise ApprovalOrderError(f"local record is damaged: {path.name}") from exc
    if (not isinstance(value, dict) or set(value) != fields or value.get("schema") != schema
            or value["record_sha256"] != _record_digest(value)):
        raise ApprovalOrderError(f"local record is damaged: {path.name}")
    return value


def _plan_record(root: Path, plan_sha256: str) -> dict[str, Any] | None:
    record = read_record(root, _path(root, "plan", plan_sha256), PLAN_SCHEMA, _PLAN_FIELDS)
    if record is not None and record["plan_sha256"] != plan_sha256:
        raise ApprovalOrderError("registered plan identity differs from its file name")
    return record


def _plans(root: Path) -> list[dict[str, Any]]:
    """Return every readable registered plan. A damaged one cannot be approved."""
    rows = []
    for path in sorted(_folder(root).glob("plan-*.json")):
        try:
            record = _plan_record(root, path.stem.removeprefix("plan-"))
        except ApprovalOrderError:
            continue
        if record is not None:
            rows.append(record)
    return rows


def _plain(text: str) -> str:
    """Ignore only line ends and trailing spaces, which a host can change."""
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).strip()


def merge_scope(plan: dict[str, Any]) -> dict[str, Any] | None:
    """Return the pull request state that an ordinary merge needs or that a User Review permits, or None."""
    details, digest = plan.get("details"), None
    if isinstance(details, dict):
        if plan["operation"] == "USER_REVIEW":
            digest = details.get("merge_scope_sha256")
        elif plan["operation"] == "PR_MERGE" and "schema" not in details:
            digest = merge_scope_sha256(details)
    if digest is None:
        return None
    return {"pr_number": plan["pr_number"], "pr_head_sha40": plan["pr_head_sha40"], "merge_scope_sha256": digest}


def _end_plan(root: Path, plan_sha256: str, reason: str) -> None:
    record = _plan_record(root, plan_sha256)
    if record is not None and record["ended"] is None:
        write_record(root, _path(root, "plan", plan_sha256), {**record, "ended": reason})


def _reject(root: Path, plan_sha256: str) -> None:
    """End a plan. A rejected merge also ends the User Reviews whose approval would permit it again.

    An unreadable plan can be such a merge, so its rejection ends every User Review that permits one.
    """
    try:
        record = _plan_record(root, plan_sha256)
    except ApprovalOrderError:
        _path(root, "approval", plan_sha256).unlink(missing_ok=True)
        for review in _plans(root):
            if review["operation"] == "USER_REVIEW" and review["merge_scope"] is not None:
                _end_plan(root, review["plan_sha256"], "rejected")
        raise
    _end_plan(root, plan_sha256, "rejected")
    if record is not None and record["operation"] == "PR_MERGE" and record["merge_scope"] is not None:
        scope = record["merge_scope"]
        for review in merge_reviews(root, record["issue_number"], scope["pr_number"], scope["pr_head_sha40"]):
            _end_plan(root, review["plan_sha256"], "rejected")


def _reject_all(root: Path, plans: set[str]) -> None:
    """End every plan before a failure of one of them is reported."""
    failures = []
    for plan_sha256 in sorted(plans):
        try:
            _reject(root, plan_sha256)
        except (ApprovalOrderError, OSError) as exc:
            failures.append(str(exc))
    if failures:
        raise ApprovalOrderError("the rejection is recorded, but a record was damaged: " + "; ".join(failures))


def _approved_in(root: Path, session_sha256: str) -> set[str]:
    """Return every plan that was approved in this session. Some of them may be used already."""
    rows = set()
    for path in _folder(root).glob("approval-*.json"):
        try:
            approval = read_record(root, path, APPROVAL_SCHEMA, _APPROVAL_FIELDS)
        except ApprovalOrderError:
            continue
        if approval is not None and approval["session_sha256"] == session_sha256:
            rows.add(approval["plan_sha256"])
    return rows


def _same_kind(root: Path, plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the other registered plans for the same Issue and operation."""
    return [other for other in _plans(root) if other["plan_sha256"] != plan["plan_sha256"]
            and all(other[name] == plan[name] for name in ("repository", "issue_number", "operation"))]


def request_number(root: Path, plan: dict[str, Any]) -> int:
    """Return the number of this request among all requests for its Issue in this checkout."""
    try:
        current = _plan_record(root, plan["plan_sha256"])
    except ApprovalOrderError:
        current = None
    if current is not None:
        return current["number"]
    return max((other["number"] for other in _plans(root)
                if all(other[name] == plan[name] for name in ("repository", "issue_number"))), default=0) + 1


def save_attachment(root: Path, name: str, data: bytes) -> str:
    """Save the exact bytes that the owner must see, and return the path for the agent."""
    path = Path(os.path.abspath(root)) / ".p_ases" / "requests" / name
    if path_has_symlink(path, root=Path(os.path.abspath(root))):
        raise ApprovalOrderError("local records must not use symbolic links")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    except OSError as exc:
        raise ApprovalOrderError("the file for the request could not be written") from exc
    return str(path)


def register_plan(root: Path, plan: dict[str, Any], presentation: str) -> None:
    """Register one plan with its request text and end every older plan for the same Issue and operation.

    An active plan keeps its record. An ended plan starts again without its approval. Two plans never
    share one text, so a reply always belongs to exactly one plan.
    """
    plan_sha256, number, others = plan["plan_sha256"], request_number(root, plan), _same_kind(root, plan)
    if any(_plain(other["presentation"]) == _plain(presentation) for other in others):
        raise ApprovalOrderError("the request text is equal to the text of an earlier plan; it must differ")
    for older in others:
        if older["ended"] is None:
            _end_plan(root, older["plan_sha256"], "replaced")
    try:
        current = _plan_record(root, plan_sha256)
    except ApprovalOrderError:
        current = None
    if current is not None and current["ended"] is None and current["presentation"] == presentation:
        return
    _path(root, "approval", plan_sha256).unlink(missing_ok=True)
    write_record(root, _path(root, "plan", plan_sha256), {
        "schema": PLAN_SCHEMA, "repository": plan["repository"], "issue_number": plan["issue_number"],
        "operation": plan["operation"], "plan_sha256": plan_sha256,
        "approval_scope_sha256": plan["approval_scope_sha256"],
        "source_head_sha40": plan["source_head_sha40"], "number": number, "presentation": presentation,
        "merge_scope": merge_scope(plan), "registered_at": _now(), "ended": None,
    })


def _session(root: Path, session_sha256: str) -> dict[str, Any]:
    empty = {"schema": SESSION_SCHEMA, "session_sha256": session_sha256,
             "presented": None, "waiting_plan_sha256": None, "approved_plan_sha256": None}
    try:
        value = read_record(root, _path(root, "session", session_sha256), SESSION_SCHEMA, _SESSION_FIELDS)
    except ApprovalOrderError:
        return empty
    if value is None or value["session_sha256"] != session_sha256:
        return empty
    presented = value["presented"]
    if presented is not None and (not isinstance(presented, dict) or set(presented) != _PRESENTED_FIELDS):
        return empty
    return value


def _save_session(root: Path, state: dict[str, Any]) -> None:
    write_record(root, _path(root, "session", state["session_sha256"]), state)


def _approve(root: Path, plan: dict[str, Any], *, channel: str, session_sha256: str | None,
             presentation_sha256: str, presented_at: str, reply: str) -> None:
    write_record(root, _path(root, "approval", plan["plan_sha256"]), {
        "schema": APPROVAL_SCHEMA, "repository": plan["repository"], "issue_number": plan["issue_number"],
        "operation": plan["operation"], "plan_sha256": plan["plan_sha256"],
        "approval_scope_sha256": plan["approval_scope_sha256"], "channel": channel,
        "session_sha256": session_sha256, "presentation_sha256": presentation_sha256,
        "presented_at": presented_at, "reply_sha256": _digest(normalized_reply(reply)), "approved_at": _now(),
    })


def _still_waiting(root: Path, plan_sha256: str | None) -> dict[str, Any] | None:
    """Return the waiting plan while an approval of it could still be used."""
    if plan_sha256 is None:
        return None
    try:
        plan = _plan_record(root, plan_sha256)
        if (plan is None or plan["ended"] is not None
                or _path(root, "approval", plan_sha256).exists()
                or head_sha40(root) != plan["source_head_sha40"]):
            return None
    except (ApprovalOrderError, GitError):
        return None
    return plan


def record_answer(root: Path, session_id: str, answer: Any, *, continued: bool = False) -> str | None:
    """Record a completed answer. Return a reason when the agent must continue."""
    plans = [plan for plan in _plans(root) if plan["ended"] is None]
    session_sha256 = _digest(session_id)
    state = _session(root, session_sha256)
    text = answer if isinstance(answer, str) else ""
    shown = [plan for plan in plans if _plain(plan["presentation"]) in _plain(text)]
    presented = None
    if len(shown) == 1:
        presented = {"plan_sha256": shown[0]["plan_sha256"], "answer_sha256": _digest(text),
                     "presented_at": _now()}
    waiting = (_still_waiting(root, shown[0]["plan_sha256"]) if presented is not None
               else _still_waiting(root, state["waiting_plan_sha256"]))
    updated = {**state, "presented": presented,
               "waiting_plan_sha256": None if waiting is None else waiting["plan_sha256"]}
    updated.pop("record_sha256", None)
    if updated != {key: value for key, value in state.items() if key != "record_sha256"}:
        _save_session(root, updated)
    if continued or presented is not None:
        return None
    if len(shown) > 1:
        return ("One answer presented more than one P-ASES approval plan, so no reply to it can count as an "
                "approval. Present exactly one plan with its unchanged presentation text, and end the answer.")
    if waiting is None:
        return None
    return ("A P-ASES approval plan still waits for the owner's reply, and this answer does not present it. "
            f"A reply counts only directly after the presentation. End the answer with this unchanged text for "
            f"{waiting['operation']} of Issue #{waiting['issue_number']}:\n\n{waiting['presentation']}")


def record_reply(root: Path, session_id: str, reply: Any) -> bool:
    """Record the owner's message. Return whether it approved the presented plan."""
    state = _session(root, _digest(session_id))
    presented, waiting = state["presented"], state["waiting_plan_sha256"]
    earlier = state["approved_plan_sha256"]
    text = normalized_reply(reply)
    rejected = text in REJECTION_PHRASES
    # The approvals themselves name their session, so a damaged session record hides none of them.
    withdrawn = _approved_in(root, state["session_sha256"]) if rejected else set()
    if presented is None and waiting is None and earlier is None and not withdrawn:
        return False
    plan = None if presented is None or rejected else _plan_record(root, presented["plan_sha256"])
    approved = plan is not None and plan["ended"] is None and text in APPROVAL_PHRASES
    # Clear the presentation first: a failure below can lose an approval but never create one.
    updated = {
        "schema": SESSION_SCHEMA, "session_sha256": state["session_sha256"], "presented": None,
        "waiting_plan_sha256": None if rejected or approved else waiting,
        "approved_plan_sha256": plan["plan_sha256"] if approved else None if rejected else earlier,
    }
    if updated != {key: value for key, value in state.items() if key != "record_sha256"}:
        _save_session(root, updated)
    if rejected:
        # A rejection also withdraws every approval of this session. One may still wait for its merge.
        _reject_all(root, {waiting, earlier, None if presented is None else presented["plan_sha256"]} - {None}
                    | withdrawn)
    if not approved:
        return False
    _approve(root, plan, channel="host_events", session_sha256=state["session_sha256"],
             presentation_sha256=presented["answer_sha256"], presented_at=presented["presented_at"], reply=reply)
    return True


def confirm_in_terminal(root: Path, plan: dict[str, Any], *, stdin: TextIO, stdout: TextIO) -> bool:
    """Show the plan in the owner's terminal and record the typed approval."""
    record = _plan_record(root, plan["plan_sha256"])
    if record is None:
        raise ApprovalOrderError("the plan is not registered in this checkout; create it with owner-authorize-plan")
    if record["ended"] is not None:
        raise ApprovalOrderError(f"the plan was {record['ended']}; create a new plan and confirm it")
    text = record["presentation"]
    presented_at = _now()
    stdout.write(text + "\n\n> ")
    stdout.flush()
    reply = stdin.readline()
    if normalized_reply(reply) in REJECTION_PHRASES:
        # As with a host event, a rejection also withdraws an approval that was not used yet.
        _reject(root, record["plan_sha256"])
    if normalized_reply(reply) not in APPROVAL_PHRASES:
        return False
    _approve(root, record, channel="owner_terminal", session_sha256=None,
             presentation_sha256=_digest(text), presented_at=presented_at, reply=reply)
    return True


def _read_approval(root: Path, registered: dict[str, Any]) -> dict[str, Any] | None:
    """Return the verified approval of a registered plan, or None when it has none."""
    approval = read_record(root, _path(root, "approval", registered["plan_sha256"]), APPROVAL_SCHEMA, _APPROVAL_FIELDS)
    if approval is None:
        return None
    if (any(approval[name] != registered[name] for name in _IDENTITY)
            or approval["channel"] not in _CHANNELS
            or (approval["channel"] == "host_events") != isinstance(approval["session_sha256"], str)):
        raise ApprovalOrderError("APPROVAL_ORDER_INVALID: the recorded approval belongs to another plan")
    if not _time(registered["registered_at"]) <= _time(approval["presented_at"]) <= _time(approval["approved_at"]):
        raise ApprovalOrderError("APPROVAL_ORDER_INVALID: the recorded steps are not in order")
    return approval


def merge_reviews(root: Path, issue_number: int, pr_number: int, pr_head_sha40: str) -> list[dict[str, Any]]:
    """Return the approved User Reviews whose request named the merge of this pull request HEAD.

    A damaged approval counts as no approval, so the merge then asks for its own.
    """
    rows = []
    for plan in _plans(root):
        scope = plan["merge_scope"]
        if (plan["operation"] != "USER_REVIEW" or plan["ended"] is not None or scope is None
                or plan["issue_number"] != issue_number or scope["pr_number"] != pr_number
                or scope["pr_head_sha40"] != pr_head_sha40):
            continue
        try:
            if _read_approval(root, plan) is not None:
                rows.append(plan)
        except ApprovalOrderError:
            continue
    return rows


def covering_review(root: Path, plan: dict[str, Any]) -> dict[str, Any] | None:
    """Return the approved User Review that also permits this exact merge, or None.

    Its request named the merge. The same HEAD, base, title, text, and commits of the pull request must
    still be the subject. The saved User Review and every other merge gate are checked by the caller.
    """
    scope = merge_scope(plan) if plan["operation"] == "PR_MERGE" else None
    if scope is None:
        return None
    return next((review for review in merge_reviews(root, plan["issue_number"], scope["pr_number"],
                                                    scope["pr_head_sha40"])
                 if review["repository"] == plan["repository"] and review["merge_scope"] == scope), None)


def merge_scope_sha256(details: dict[str, Any]) -> str:
    """Digest the pull request state of a merge plan without the later Final Delivery values."""
    return _digest(json.dumps({key: value for key, value in details.items() if not key.startswith("final_delivery_")},
                              sort_keys=True, separators=(",", ":"), ensure_ascii=True))


def require_recorded_approval(root: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Return the approval record of this exact plan or stop with the next step.

    A merge plan without its own approval may use the approval of the User Review whose request named
    this merge. The merge plan itself must still be active, so a rejection of it always stops the merge.
    """
    plan_sha256 = plan["plan_sha256"]
    help_text = ("present this exact plan as the last answer and wait for the owner's reply; without active host "
                 "hooks the owner runs `python -m p_ases delivery owner-authorize-confirm --plan PATH`")
    registered = _plan_record(root, plan_sha256)
    if registered is None:
        raise ApprovalOrderError(f"APPROVAL_ORDER_MISSING: the plan is not registered in this checkout; {help_text}")
    if registered["ended"] is not None:
        raise ApprovalOrderError(f"APPROVAL_ORDER_ENDED: the plan was {registered['ended']}; create a new plan")
    if any(registered[name] != plan[name] for name in _IDENTITY):
        raise ApprovalOrderError("APPROVAL_ORDER_INVALID: the registration belongs to another plan")
    approval = _read_approval(root, registered)
    if approval is None:
        review = covering_review(root, plan)
        approval = None if review is None else _read_approval(root, review)
    if approval is None:
        raise ApprovalOrderError("APPROVAL_ORDER_MISSING: no owner approval directly after the presentation of "
                                 f"plan {plan_sha256} is recorded; {help_text}")
    return approval


def hooks_observed(root: Path) -> bool:
    """Return whether a host event was recorded in this checkout."""
    return any(_folder(root).glob("session-*.json"))


def _checkout(value: Any) -> Path | None:
    """Return the closest folder that holds registered plans."""
    if not isinstance(value, str) or not os.path.isabs(value):
        return None
    for folder in (Path(value), *Path(value).parents):
        state = _folder(folder)
        if state.is_dir() and not state.is_symlink():
            return folder if any(state.glob("plan-*.json")) else None
        if (folder / ".git").exists():
            return None
    return None


def handle_event(event: Any) -> dict[str, Any] | None:
    """Handle one Claude Code or Codex hook event and return its JSON answer."""
    if not isinstance(event, dict):
        raise ApprovalOrderError("hook input must be a JSON object")
    root = _checkout(event.get("cwd"))
    if root is None:
        return None
    session_id = event.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        raise ApprovalOrderError("hook input has no session identifier")
    name = event.get("hook_event_name")
    if name == "Stop":
        reason = record_answer(root, session_id, event.get("last_assistant_message"),
                               continued=event.get("stop_hook_active") is not False)
        return None if reason is None else {"decision": "block", "reason": reason}
    if name == "UserPromptSubmit":
        record_reply(root, session_id, event.get("prompt"))
        return None
    raise ApprovalOrderError("hook event is not supported")


def hook_main() -> int:
    """Read one hook event. A failure is shown but never blocks the conversation."""
    try:
        answer = handle_event(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except (ApprovalOrderError, OSError, UnicodeError, ValueError) as exc:
        print(f"p-ases approval order was not recorded: {exc}", file=sys.stderr)
        return 1
    if answer is not None:
        print(json.dumps(answer, ensure_ascii=True))
    return 0
