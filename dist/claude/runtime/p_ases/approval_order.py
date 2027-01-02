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
SESSION_SCHEMA = "PASES_APPROVAL_ORDER_SESSION_V2"
APPROVAL_SCHEMA = "PASES_APPROVAL_ORDER_APPROVAL_V1"
APPROVAL_PHRASES = frozenset({
    "approve", "approved", "承認する", "このshaを承認する", "この計画を承認する",
    "この草案を承認する", "全文を確認して承認する", "markdown全文を確認して承認する",
})
REJECTION_PHRASES = frozenset({
    "reject", "rejected", "差し戻す", "差し戻し", "却下", "却下する", "直してほしい", "承認しない",
})
# The question dialog of Claude Code. Its answer arrives as a tool result and never as a message.
QUESTION_TOOL = "AskUserQuestion"
APPROVE_LABEL, REJECT_LABEL = "この計画を承認する", "差し戻す"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_PLAN_FIELDS = {"schema", "repository", "issue_number", "operation", "plan_sha256",
                "approval_scope_sha256", "source_head_sha40", "number", "presentation", "merge_scope",
                "registered_at", "ended", "record_sha256"}
_SESSION_FIELDS = {"schema", "session_sha256", "presented", "asked", "held", "waiting_plan_sha256",
                   "approved_plan_sha256", "record_sha256"}
_PRESENTED_FIELDS = {"plan_sha256", "answer_sha256", "presented_at"}
_ASKED_FIELDS = _PRESENTED_FIELDS | {"tool_use_sha256"}
_APPROVAL_FIELDS = {"schema", "repository", "issue_number", "operation", "plan_sha256",
                    "approval_scope_sha256", "channel", "session_sha256", "presentation_sha256",
                    "presented_at", "reply_sha256", "approved_at", "record_sha256"}
_HOST_CHANNELS = {"host_events", "host_question"}
_CHANNELS = _HOST_CHANNELS | {"owner_terminal"}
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
             "presented": None, "asked": None, "held": False,
             "waiting_plan_sha256": None, "approved_plan_sha256": None}
    try:
        value = read_record(root, _path(root, "session", session_sha256), SESSION_SCHEMA, _SESSION_FIELDS)
    except ApprovalOrderError:
        return empty
    if value is None or value["session_sha256"] != session_sha256:
        return empty
    for name, fields in (("presented", _PRESENTED_FIELDS), ("asked", _ASKED_FIELDS)):
        if value[name] is not None and (not isinstance(value[name], dict) or set(value[name]) != fields):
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


def _at_source_head(root: Path, plan: dict[str, Any]) -> bool:
    try:
        return head_sha40(root) == plan["source_head_sha40"]
    except GitError:
        return False


def _still_waiting(root: Path, plan_sha256: str | None) -> dict[str, Any] | None:
    """Return the waiting plan while an approval of it could still be used."""
    if plan_sha256 is None:
        return None
    try:
        plan = _plan_record(root, plan_sha256)
        if (plan is None or plan["ended"] is not None
                or _path(root, "approval", plan_sha256).exists() or not _at_source_head(root, plan)):
            return None
    except ApprovalOrderError:
        return None
    return plan


_MOVED = ("The source HEAD is not the HEAD of this P-ASES approval plan, so its approval could not be used. Create the "
          "plan again, and ask with its new `approval_question`.")


_UNRECORDED = ("This answer is not recorded as an approval: the dialog was not the exact dialog of an active P-ASES "
               "plan, or the owner added another remark. Do not run the approved command. Answer the remark first. "
               "Then create the plan again when it ended, and ask with its `approval_question`.")


def approval_question(presentation: str) -> dict[str, Any]:
    """Return the exact input of the question dialog that shows one request with its two buttons."""
    return {"questions": [{"question": presentation, "header": "承認", "multiSelect": False, "options": [
        {"label": APPROVE_LABEL, "description": "上の内容のとおりに進めます"},
        {"label": REJECT_LABEL, "description": "進めずに、直す内容を伝えます"}]}]}


def _questions(value: Any) -> list[dict[str, Any]]:
    rows = value.get("questions") if isinstance(value, dict) else None
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _same_question(value: Any, presentation: str) -> bool:
    """Compare a dialog with the exact one. A host can change only line ends and leave out a false value."""
    rows = _questions(value)
    if len(rows) != 1 or len(value["questions"]) != 1 or not isinstance(rows[0].get("question"), str):
        return False
    shown = {"multiSelect": False, **rows[0], "question": _plain(rows[0]["question"])}
    return shown == {**approval_question(presentation)["questions"][0], "question": _plain(presentation)}


def _asks_for_approval(root: Path, value: Any, plans: list[dict[str, Any]]) -> bool:
    """Find a dialog that the owner could take for an approval of a plan."""
    for row in _questions(value):
        options = row.get("options")
        labels = [normalized_reply(item.get("label")) for item in options
                  if isinstance(item, dict)] if isinstance(options, list) else []
        text = _plain(row["question"]) if isinstance(row.get("question"), str) else ""
        if (any(label.startswith(APPROVE_LABEL) for label in labels)
                or any(_plain(plan["presentation"]) in text for plan in plans)
                or (any(label in APPROVAL_PHRASES for label in labels)
                    and any(_still_waiting(root, plan["plan_sha256"]) is not None for plan in plans))):
            return True
    return False


def record_question(root: Path, session_id: str, tool_use_id: Any, value: Any) -> str | None:
    """Record a dialog that shows one complete request. Return a reason when the dialog must not open."""
    plans = [plan for plan in _plans(root) if plan["ended"] is None]
    if not _asks_for_approval(root, value, plans):
        return None
    shown = [plan for plan in plans if _same_question(value, plan["presentation"])]
    if (len(shown) != 1 or set(value) != {"questions"} or not isinstance(tool_use_id, str) or not tool_use_id):
        return (f"A dialog with the button {APPROVE_LABEL} must show exactly one active P-ASES approval plan. "
                f"Call {QUESTION_TOOL} with the unchanged `approval_question` of the plan output and nothing else: "
                "no other question, no changed text or button, and no `answers`. When the approval has no plan output, "
                f"ask with other button names, for example 「release を承認する」 and 「承認しない」.")
    plan, state = shown[0], _session(root, _digest(session_id))
    if not _at_source_head(root, plan):
        return _MOVED
    waiting = _still_waiting(root, plan["plan_sha256"])
    updated = {**state, "presented": None,
               "waiting_plan_sha256": None if waiting is None else plan["plan_sha256"],
               "asked": {"plan_sha256": plan["plan_sha256"], "answer_sha256": _digest(plan["presentation"]),
                         "presented_at": _now(), "tool_use_sha256": _digest(tool_use_id)}}
    updated.pop("record_sha256", None)
    _save_session(root, updated)
    return None


def _owner_texts(value: Any, response: Any) -> tuple[list[dict[str, Any]], list[Any], list[str]]:
    """Return the answers, the other remarks, and every normalized text of the owner in one dialog event.

    A host can return the answer, and a free reply of the owner next to it, in its input and in its result.
    """
    parts = [part for part in (value, response) if isinstance(part, dict)]
    answers = [part["answers"] for part in parts if isinstance(part.get("answers"), dict)]
    remarks = [text for part in parts for name, text in part.items() if name not in ("questions", "answers") and text]
    given = [*(text for row in answers for text in row.values()), *remarks]
    return answers, remarks, [normalized_reply(text) for item in given
                              for text in (item if isinstance(item, list) else [item])]


def record_selection(root: Path, session_id: str, tool_use_id: Any, value: Any, response: Any) -> str | None:
    """Record the answer of a dialog. Return a reason when a selected approval is not recorded."""
    state = _session(root, _digest(session_id))
    answers, remarks, texts = _owner_texts(value, response)
    rejected = next((text for text in texts if text in REJECTION_PHRASES), None)
    asked = state["asked"]
    if asked is None or not isinstance(tool_use_id, str) or asked["tool_use_sha256"] != _digest(tool_use_id):
        # A rejection in a dialog that is not the recorded one still counts, also when its plan is damaged.
        plans = _plans(root)
        shown = next((plan for plan in plans if _same_question(value, plan["presentation"])), None)
        rows = _questions(value)
        if rejected is not None and rows and _same_question(value, str(rows[0].get("question"))):
            _decide(root, state, None if shown is None else {"plan_sha256": shown["plan_sha256"]}, rejected,
                    channel="host_question")
        # A host can run the same hook twice. The second run finds the approval of the first one.
        if (shown is not None and shown["ended"] is None and not remarks
                and _approved_by(root, shown, state["session_sha256"])):
            return None
        return _UNRECORDED if (rejected is None and any(text in APPROVAL_PHRASES for text in texts)
                               and _asks_for_approval(root, value, plans)) else None
    reply = rejected
    # A rejection always counts. An approval counts only for the exact dialog and without another remark of the owner.
    if rejected is None and not remarks:
        plan = _plan_record(root, asked["plan_sha256"])
        if (plan is not None and _same_question(value, plan["presentation"]) and isinstance(response, dict)
                and isinstance(response.get("answers"), dict) and all(row == response["answers"] for row in answers)
                and [_plain(key) for key in response["answers"]] == [_plain(plan["presentation"])]):
            reply = next(iter(response["answers"].values()))
    approved = _decide(root, {**state, "asked": None}, asked, reply, channel="host_question",
                       held=state["held"] and not any(texts))
    return None if approved or rejected or not any(text in APPROVAL_PHRASES for text in texts) else _UNRECORDED


def _dialog_reason(root: Path, shown: list[dict[str, Any]], waiting: dict[str, Any] | None) -> str | None:
    """Return why an answer must not end yet on a host that can show buttons."""
    if waiting is None and len(shown) > 1:
        return (f"One answer presented more than one P-ASES approval plan. Call {QUESTION_TOOL} with the unchanged "
                "`approval_question` of one plan, and ask for the next plan after its answer.")
    if waiting is None:
        moved = len(shown) == 1 and not _path(root, "approval", shown[0]["plan_sha256"]).exists()
        return _MOVED if moved else None
    question = json.dumps(approval_question(waiting["presentation"]), ensure_ascii=False)
    return (f"The P-ASES approval plan for {waiting['operation']} of Issue #{waiting['issue_number']} waits for the "
            f"owner's reply, and the owner must get buttons. Call {QUESTION_TOOL} now with exactly this input:\n\n"
            f"{question}\n\nWhen the owner asked to wait or to stop and has sent no message since, do not open the "
            "dialog again: end the answer now, and open it after their next message. Only when this session has no "
            f"{QUESTION_TOOL} tool, end the answer with this unchanged text instead:\n\n{waiting['presentation']}")


def record_answer(root: Path, session_id: str, answer: Any, *, continued: bool = False,
                  dialog: bool = False) -> str | None:
    """Record a completed answer. Return a reason when the agent must continue.

    With ``dialog``, the host can show buttons, so a request that is only text is held back. This happens once
    until the owner answers a dialog or a message arrives, so a session without the tool can still go on.
    """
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
    reason = _dialog_reason(root, shown, waiting) if dialog and not state["held"] else None
    updated = {**state, "presented": presented, "asked": None, "held": state["held"] or reason is not None,
               "waiting_plan_sha256": None if waiting is None else waiting["plan_sha256"]}
    updated.pop("record_sha256", None)
    if updated != {key: value for key, value in state.items() if key != "record_sha256"}:
        _save_session(root, updated)
    if dialog:
        return reason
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
    return _decide(root, state, state["presented"], reply, channel="host_events")


def _decide(root: Path, state: dict[str, Any], presented: dict[str, Any] | None, reply: Any, *, channel: str,
            held: bool = False) -> bool:
    """Apply one reply to the plan that was shown directly before it.

    A message can arrive while a dialog is open. The dialog then stays valid, because its answer names it.
    Only a rejection ends it.
    """
    asked = state["asked"]
    waiting = state["waiting_plan_sha256"]
    earlier = state["approved_plan_sha256"]
    text = normalized_reply(reply)
    rejected = text in REJECTION_PHRASES
    # The approvals themselves name their session, so a damaged session record hides none of them.
    withdrawn = _approved_in(root, state["session_sha256"]) if rejected else set()
    if all(value is None for value in (presented, waiting, earlier, asked)) and not withdrawn and not state["held"]:
        return False
    plan = None if presented is None or rejected else _plan_record(root, presented["plan_sha256"])
    # A plan that was registered again must also be shown again.
    approved = (plan is not None and plan["ended"] is None and text in APPROVAL_PHRASES
                and _time(plan["registered_at"]) <= _time(presented["presented_at"]))
    # Clear the presentation first: a failure below can lose an approval but never create one.
    updated = {
        "schema": SESSION_SCHEMA, "session_sha256": state["session_sha256"], "presented": None,
        "asked": None if rejected else asked, "held": held,
        "waiting_plan_sha256": None if rejected or approved else waiting,
        "approved_plan_sha256": plan["plan_sha256"] if approved else None if rejected else earlier,
    }
    _save_session(root, updated)
    if rejected:
        # A rejection also withdraws every approval of this session. One may still wait for its merge.
        _reject_all(root, {waiting, earlier, *(shown["plan_sha256"] for shown in (presented, asked) if shown)} - {None}
                    | withdrawn)
    if not approved:
        return False
    _approve(root, plan, channel=channel, session_sha256=state["session_sha256"],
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
            or (approval["channel"] in _HOST_CHANNELS) != isinstance(approval["session_sha256"], str)):
        raise ApprovalOrderError("APPROVAL_ORDER_INVALID: the recorded approval belongs to another plan")
    if not _time(registered["registered_at"]) <= _time(approval["presented_at"]) <= _time(approval["approved_at"]):
        raise ApprovalOrderError("APPROVAL_ORDER_INVALID: the recorded steps are not in order")
    return approval


def _approved_by(root: Path, plan: dict[str, Any], session_sha256: str) -> bool:
    """Return whether this session gave the valid approval of a plan."""
    try:
        approval = _read_approval(root, plan)
    except ApprovalOrderError:
        return False
    return approval is not None and approval["session_sha256"] == session_sha256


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
    help_text = ("ask with the unchanged `approval_question` of this plan, or without a question dialog present its "
                 "exact text as the last answer, and wait for the owner's reply; without active host "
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


def handle_event(event: Any, *, dialog: bool = False) -> dict[str, Any] | None:
    """Handle one Claude Code or Codex hook event and return its JSON answer.

    ``dialog`` says that the hooks of this host also report the question dialog.
    """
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
                               continued=event.get("stop_hook_active") is not False, dialog=dialog)
        return None if reason is None else {"decision": "block", "reason": reason}
    if name == "UserPromptSubmit":
        record_reply(root, session_id, event.get("prompt"))
        return None
    if name in ("PreToolUse", "PostToolUse") and event.get("tool_name") == QUESTION_TOOL:
        value, tool_use_id = event.get("tool_input"), event.get("tool_use_id")
        if name == "PostToolUse":
            response = event.get("tool_response")
            try:
                reason = record_selection(root, session_id, tool_use_id, value, response)
            except (ApprovalOrderError, OSError) as exc:
                # The agent must still learn that the selected approval has no record.
                if APPROVAL_PHRASES.isdisjoint(_owner_texts(value, response)[2]):
                    raise
                print(f"p-ases approval order was not recorded: {exc}", file=sys.stderr)
                reason = _UNRECORDED
            return None if reason is None else {"hookSpecificOutput": {
                "hookEventName": name, "additionalContext": reason}}
        reason = record_question(root, session_id, tool_use_id, value)
        return None if reason is None else {"hookSpecificOutput": {
            "hookEventName": name, "permissionDecision": "deny", "permissionDecisionReason": reason}}
    raise ApprovalOrderError("hook event is not supported")


def hook_main() -> int:
    """Read one hook event. A failure is shown but never blocks the conversation."""
    try:
        answer = handle_event(json.loads(sys.stdin.buffer.read().decode("utf-8")), dialog="dialog" in sys.argv[1:])
    except (ApprovalOrderError, OSError, UnicodeError, ValueError) as exc:
        print(f"p-ases approval order was not recorded: {exc}", file=sys.stderr)
        return 1
    if answer is not None:
        print(json.dumps(answer, ensure_ascii=True))
    return 0
