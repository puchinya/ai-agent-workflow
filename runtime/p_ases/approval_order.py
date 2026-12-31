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

PLAN_SCHEMA = "PASES_APPROVAL_ORDER_PLAN_V1"
SESSION_SCHEMA = "PASES_APPROVAL_ORDER_SESSION_V1"
APPROVAL_SCHEMA = "PASES_APPROVAL_ORDER_APPROVAL_V1"
APPROVAL_PHRASES = frozenset({
    "approve", "approved", "承認する", "このshaを承認する", "この計画を承認する",
    "この草案を承認する", "全文を確認して承認する", "markdown全文を確認して承認する",
})
REJECTION_PHRASES = frozenset({
    "reject", "rejected", "差し戻す", "差し戻し", "却下", "却下する", "直してほしい", "承認しない",
})
EFFECTS = {
    "ADC_APPROVE": "Issue に承認記録を書き、契約（ADC）を承認済みとして公開します。",
    "ADC_SUPERSEDE": "Issue に承認記録を書き、現在の契約（ADC）をこの内容に差し替えます。",
    "ADC_POINTER_REPAIR": "Issue に承認記録を書き、契約（ADC）の参照を修復します。",
    "RULESET_PLAN_APPLY": "承認記録を書き、repository の Ruleset をこの計画のとおりに変更します。",
    "USER_REVIEW": "Issue に User Review の承認記録を書きます。merge は含みません。",
    "USER_REVIEW_REWORK": "Issue に User Review の差し戻し記録を書き、修正の工程に戻します。",
    "USER_REVIEW_REWORK_RECOVERY": "Issue に差し戻しの復旧記録を書きます。",
    "PR_MERGE": "Issue に承認記録を書き、この HEAD の PR を merge します。",
    "ISSUE_CLOSE": "Issue に承認記録を書き、Issue を close します。",
    "OWNER_RECOVERY": "Issue に承認記録を書き、復旧の計画を適用します。",
    "OWNER_EXCEPTION_CONTINUE": "Issue に例外の承認記録を書き、作業の続行を認めます。",
    "OWNER_EXCEPTION_COMPLETE": "Issue に例外の承認記録を書き、完了の扱いを認めます。",
    "EXECUTION_ADOPTION": "Issue に承認記録を書き、既存の作業を引き継ぎます。",
}
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_PLAN_FIELDS = {"schema", "repository", "issue_number", "operation", "plan_sha256",
                "approval_scope_sha256", "source_head_sha40", "registered_at", "ended", "record_sha256"}
_SESSION_FIELDS = {"schema", "session_sha256", "presented", "waiting_plan_sha256",
                   "approved_plan_sha256", "record_sha256"}
_PRESENTED_FIELDS = {"plan_sha256", "answer_sha256", "presented_at"}
_APPROVAL_FIELDS = {"schema", "repository", "issue_number", "operation", "plan_sha256",
                    "approval_scope_sha256", "channel", "session_sha256", "presentation_sha256",
                    "presented_at", "reply_sha256", "approved_at", "record_sha256"}
_CHANNELS = {"host_events", "owner_terminal"}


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


def presentation_text(plan: dict[str, Any]) -> str:
    """Return the request that the agent must include in its answer."""
    operation = plan["operation"]
    rows = [
        ("操作", f"`{operation}`"),
        ("対象", f"`{plan['repository']}` の Issue #{plan['issue_number']}"),
        ("対象の SHA-256", f"`{plan['subject_sha256']}`"),
        ("元の commit", f"`{plan['source_head_sha40']}`"),
        ("計画の SHA", f"`{plan['plan_sha256']}`"),
        ("承認範囲の SHA", f"`{plan['approval_scope_sha256']}`"),
    ]
    if plan.get("pr_number") is not None:
        rows.insert(2, ("PR", f"#{plan['pr_number']}（HEAD `{plan['pr_head_sha40']}`）"))
    return "\n".join([
        "## 承認の計画", "", "| 項目 | 内容 |", "|---|---|",
        *(f"| {name} | {value} |" for name, value in rows), "",
        "承認すると、次のことを行います。", "", f"- {EFFECTS.get(operation, 'Issue に承認記録を書きます。')}", "",
        "返答は「この計画を承認する」または「差し戻す」です。返答は、この文だけを送ってください。",
    ])


def _end_plan(root: Path, plan_sha256: str, reason: str) -> None:
    record = _plan_record(root, plan_sha256)
    if record is not None and record["ended"] is None:
        write_record(root, _path(root, "plan", plan_sha256), {**record, "ended": reason})


def register_plan(root: Path, plan: dict[str, Any]) -> None:
    """Register one plan and end every older plan for the same Issue and operation.

    An active plan keeps its record. An ended plan starts again without its approval.
    """
    plan_sha256 = plan["plan_sha256"]
    for older in _plans(root):
        if (older["plan_sha256"] != plan_sha256 and older["ended"] is None
                and older["repository"] == plan["repository"]
                and older["issue_number"] == plan["issue_number"]
                and older["operation"] == plan["operation"]):
            _end_plan(root, older["plan_sha256"], "replaced")
    try:
        current = _plan_record(root, plan_sha256)
    except ApprovalOrderError:
        current = None
    if current is not None and current["ended"] is None:
        return
    _path(root, "approval", plan_sha256).unlink(missing_ok=True)
    write_record(root, _path(root, "plan", plan_sha256), {
        "schema": PLAN_SCHEMA, "repository": plan["repository"], "issue_number": plan["issue_number"],
        "operation": plan["operation"], "plan_sha256": plan_sha256,
        "approval_scope_sha256": plan["approval_scope_sha256"],
        "source_head_sha40": plan["source_head_sha40"], "registered_at": _now(), "ended": None,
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
    shown = [plan for plan in plans
             if plan["plan_sha256"] in text and plan["approval_scope_sha256"] in text]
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
                "approval. Present exactly one plan with its plan SHA and approval-scope SHA, and end the answer.")
    if waiting is None:
        return None
    return ("A P-ASES approval plan still waits for the owner's reply, and this answer does not present it. "
            "A reply counts only directly after the presentation. Present the plan again: "
            f"{waiting['operation']} for Issue #{waiting['issue_number']}, plan SHA {waiting['plan_sha256']}, "
            f"approval-scope SHA {waiting['approval_scope_sha256']}, its effects, and the accepted replies.")


def record_reply(root: Path, session_id: str, reply: Any) -> bool:
    """Record the owner's message. Return whether it approved the presented plan."""
    state = _session(root, _digest(session_id))
    presented, waiting = state["presented"], state["waiting_plan_sha256"]
    earlier = state["approved_plan_sha256"]
    if presented is None and waiting is None and earlier is None:
        return False
    text = normalized_reply(reply)
    rejected = text in REJECTION_PHRASES
    plan = None if presented is None else _plan_record(root, presented["plan_sha256"])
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
        # A rejection also withdraws an approval that was not used yet.
        for plan_sha256 in {waiting, earlier, None if presented is None else presented["plan_sha256"]} - {None}:
            _end_plan(root, plan_sha256, "rejected")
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
    text = presentation_text(plan)
    presented_at = _now()
    stdout.write(text + "\n\n> ")
    stdout.flush()
    reply = stdin.readline()
    if normalized_reply(reply) in REJECTION_PHRASES:
        # As with a host event, a rejection also withdraws an approval that was not used yet.
        _end_plan(root, record["plan_sha256"], "rejected")
    if normalized_reply(reply) not in APPROVAL_PHRASES:
        return False
    _approve(root, record, channel="owner_terminal", session_sha256=None,
             presentation_sha256=_digest(text), presented_at=presented_at, reply=reply)
    return True


def require_recorded_approval(root: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Return the approval record of this exact plan or stop with the next step."""
    plan_sha256 = plan["plan_sha256"]
    help_text = ("present this exact plan as the last answer and wait for the owner's reply; without active host "
                 "hooks the owner runs `python -m p_ases delivery owner-authorize-confirm --plan PATH`")
    registered = _plan_record(root, plan_sha256)
    if registered is None:
        raise ApprovalOrderError(f"APPROVAL_ORDER_MISSING: the plan is not registered in this checkout; {help_text}")
    if registered["ended"] is not None:
        raise ApprovalOrderError(f"APPROVAL_ORDER_ENDED: the plan was {registered['ended']}; create a new plan")
    approval = read_record(root, _path(root, "approval", plan_sha256), APPROVAL_SCHEMA, _APPROVAL_FIELDS)
    if approval is None:
        raise ApprovalOrderError("APPROVAL_ORDER_MISSING: no owner approval directly after the presentation of "
                                 f"plan {plan_sha256} is recorded; {help_text}")
    identity = ("repository", "issue_number", "operation", "plan_sha256", "approval_scope_sha256")
    if (any(approval[name] != plan[name] or registered[name] != plan[name] for name in identity)
            or approval["channel"] not in _CHANNELS
            or (approval["channel"] == "host_events") != isinstance(approval["session_sha256"], str)):
        raise ApprovalOrderError("APPROVAL_ORDER_INVALID: the recorded approval belongs to another plan")
    if not _time(registered["registered_at"]) <= _time(approval["presented_at"]) <= _time(approval["approved_at"]):
        raise ApprovalOrderError("APPROVAL_ORDER_INVALID: the recorded steps are not in order")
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
