"""Find the identifiers of the current delivery in its saved records (REQ-AID-001).

An agent writes the word ``auto`` in place of a pull request number, a SHA, or the path of a saved
result. This module reads the value from the record that owns it. It writes nothing, it passes no
gate, and it never chooses between two records: the command then checks the value as before.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .acceptance import read_acceptance_result
from .audits import read_independent_review, read_self_audit
from .checkpoint import read_pr_binding
from .delivery import read_readiness
from .git import head_sha40
from .github import GitHubError
from .next_action import NEW_RESULT, AmbiguousRecords, State, newest_record, newest_saved
from .user_review import (
    UserReviewSubject, feedback_snapshot_path, read_review_session, review_session_path,
)
from .verification import read_verification_result
from .verification_plan import PlanError, read_plan, verify_plan_sources

AUTO = "auto"
# An expanded argument. No command line can contain a NUL, so a file with the name `auto` stays a file.
FOUND = "\0auto"
# The options of these commands that take no value.
_SWITCHES = frozenset({"--new-scope"})
SUBJECT = ("pr", "head", "plan")
GATES = ("verification", "acceptance", "self_audit", "independent_review")
# The arguments after the Issue number that one word `auto` replaces, for each command.
RUNS: dict[tuple[str, str], tuple[tuple[str, ...], ...]] = {
    ("verification", "collect"): (SUBJECT,),
    ("verification", "validate"): (SUBJECT,),
    ("verification", "final"): (SUBJECT,),
    ("verification", "published"): (("verification",),),
    ("acceptance", "prepare"): (SUBJECT,),
    ("acceptance", "validate"): (SUBJECT, ("verification",)),
    ("acceptance", "publish"): (("acceptance",),),
    ("acceptance", "verify"): (("acceptance",),),
    ("audit", "self"): (SUBJECT,),
    ("audit", "self-form"): (SUBJECT,),
    ("audit", "independent"): (SUBJECT,),
    ("audit", "review-form"): (SUBJECT,),
    ("audit", "review-publish"): (SUBJECT,),
    ("delivery", "readiness"): ((*SUBJECT, *GATES),),
    ("delivery", "final"): ((*SUBJECT, *GATES, "readiness", "user_review_record"),),
    ("delivery", "finalize"): (("bound_pr",),),
    ("user-review", "start"): ((*SUBJECT, "readiness"),),
    ("user-review", "sync"): ((*SUBJECT, "readiness"),),
    ("user-review", "status"): ((*SUBJECT, "readiness"),),
}
_REVIEW = ("session", "readiness", "feedback_snapshot")
# The options that `--from-records` fills, for each operation of an owner authorization plan.
OPERATIONS = {
    "USER_REVIEW": _REVIEW,
    "USER_REVIEW_REWORK": _REVIEW,
    "PR_MERGE": ("pr", "head", "delivery_plan", *GATES, "readiness", "user_review_record"),
}
_RESULTS: dict[str, tuple[str, str, Callable[[Path], Any]]] = {
    "verification": ("verification", "*.json", read_verification_result),
    "acceptance": ("acceptance", "*.json", read_acceptance_result),
    "self_audit": ("audits", "self-*.json", read_self_audit),
    "independent_review": ("audits", "independent-*.json", read_independent_review),
    "readiness": ("readiness", "*.json", read_readiness),
}
_COMMANDS = {
    "verification": "verification final", "acceptance": "acceptance validate", "self_audit": "audit self",
    "independent_review": "audit independent", "readiness": "delivery readiness",
}
_DAMAGED = ("do not edit the record; restore the file, or check it, move it out of its folder, and run the command "
            "that makes it again")
_ENSURE = "run `pr ensure` for the current HEAD"
_RETRY = "run the command again when the source can be read"
_NEW_APPROVAL = "create a new plan and ask the owner again"


class RecordError(ValueError):
    """One identifier has no single current value. ``details`` names the cause for a program."""

    def __init__(self, reason: str, *, identifier: str, state: str, source: str,
                 expected: Any = None, observed: Any = None, next_step: str = "") -> None:
        super().__init__(f"{identifier}: {reason}" + (f"; {next_step}" if next_step else ""))
        self.details = {"identifier": identifier, "state": state, "source": source, "expected": expected,
                        "observed": observed, "next_step": next_step,
                        "new_approval_required": state == "CHANGED_AFTER_APPROVAL"}


def expand_auto(argv: list[str]) -> list[str]:
    """Write one ``auto`` for each argument that the word replaces, so the parser sees the usual form."""
    runs = list(RUNS.get(tuple(argv[:2]), ()))
    result: list[str] = []
    for index, word in enumerate(argv):
        previous = argv[index - 1]
        option = previous.startswith("--") and "=" not in previous and previous not in _SWITCHES
        if word == AUTO and runs and not option:
            result.extend([FOUND] * len(runs.pop(0)))
        else:
            result.append(word)
    return result


@dataclass(frozen=True)
class RecordReaders:
    """Existing read-only functions that the CLI owns."""

    approved_adc: Callable[[], Any]
    execution_identity: Callable[[Any], Any]
    pr_binding: Callable[[], Any]
    latest_snapshot: Callable[[UserReviewSubject], Any]
    review_record: Callable[[Path], tuple[Any, Any, str]]


@dataclass
class Records:
    """The identifiers of one Issue. Each value is read once and only when a command needs it."""

    github: Any
    repository: str
    root: Path
    issue_number: int
    readers: RecordReaders
    _values: dict[str, Any] = field(default_factory=dict)

    def value(self, name: str) -> Any:
        name = {"delivery_plan": "plan"}.get(name, name)
        if name not in self._values:
            self._values[name] = self._find(name)
        return self._values[name]

    def _find(self, name: str) -> Any:
        if name in {"pr", "head"}:
            return self._pull_request["number" if name == "pr" else "sha"]
        if name == "bound_pr":
            return self._bound_pr()
        if name == "plan":
            return self._plan[0]
        if name in _RESULTS:
            return self._result(name)[0]
        return {"session": self._session, "feedback_snapshot": self._snapshot,
                "user_review_record": self._review_record}[name]()

    def _read(self, identifier: str, source: str, reader: Callable[[], Any], next_step: str = "",
              damaged: str = _DAMAGED) -> Any:
        """Tell a record that does not exist from a damaged one and from one that could not be read."""
        try:
            return reader()
        except RecordError:
            raise
        except (ArithmeticError, AttributeError, LookupError, OSError, RecursionError, RuntimeError, TypeError,
                ValueError) as exc:
            state = _state(exc)
            text = {"MISSING": "no record exists", "UNREADABLE": "the record could not be read",
                    "INVALID": "the record was refused", "AMBIGUOUS": "more than one record fits"}[state]
            raise RecordError(
                f"{text}: {exc}", identifier=identifier, state=state, source=source, next_step={
                    "MISSING": next_step or _DAMAGED, "UNREADABLE": _RETRY, "INVALID": damaged,
                    "AMBIGUOUS": NEW_RESULT}[state]) from exc

    def _once(self, name: str, reader: Callable[[], Any]) -> Any:
        if name not in self._values:
            self._values[name] = reader()
        return self._values[name]

    @property
    def _adc(self) -> Any:
        return self._once("_adc", lambda: self._read(
            "contract", f"Issue {self.issue_number}", self.readers.approved_adc,
            damaged="publish an approved contract for the open Issue, or correct what the reason names"))

    @property
    def _pr_binding(self) -> Any:
        return self._once("_binding", self._find_pr_binding)

    def _find_pr_binding(self) -> Any:
        binding = self._read("pr", "PRBinding", self.readers.pr_binding, _ENSURE)
        self._compare_issue(binding, "PRBinding", "use the records of this Issue")
        return binding

    def _bound_pr(self) -> int:
        """Return the pull request of the saved PRBindings. All of one Issue must name the same one.

        After the merge nothing can prove again that the newest PRBinding is current, and only its number is
        needed. The command then checks the pull request itself.
        """
        folder = self.root / ".p_ases" / "state" / str(self.issue_number)
        source, step = folder.relative_to(self.root).as_posix(), "write the number of the merged pull request"
        numbers = set()
        for path in sorted(folder.glob("pr-binding*.json")):
            binding = self._read("pr", f"{source}/{path.name}", lambda: read_pr_binding(path), step, damaged=step)
            self._compare_issue(binding, f"{source}/{path.name}", step)
            numbers.add(binding.pr_number)
        if len(numbers) != 1:
            raise RecordError("the PRBindings name no single pull request", identifier="pr",
                              state="AMBIGUOUS" if numbers else "MISSING", source=source,
                              observed=sorted(numbers), next_step=step)
        return numbers.pop()

    def _compare_issue(self, binding: Any, source: str, next_step: str) -> None:
        _compare("pr", source, (self.repository.casefold(), self.issue_number),
                 (binding.repository.casefold(), binding.issue_number), next_step)

    def _live(self, number: int) -> dict[str, Any]:
        def read() -> dict[str, Any]:
            pr = self.github.pull_request(number)
            return {"number": pr["number"], "state": pr["state"], "head_ref": pr["head"]["ref"],
                    "sha": pr["head"]["sha"]}

        return self._once("_live", lambda: self._read("pr", "GitHub", read, damaged=_RETRY))

    def require_approved(self, approved: dict[str, Any]) -> None:
        """Compare GitHub with the approved plan first. Each difference needs a new approval."""
        number, head = approved["pr_number"], approved["pr_head_sha40"]
        contract = approved.get("details", {}).get("adc_sha256")
        for identifier, source, expected, reader in (
                ("pr", "PRBinding", number, lambda: self._pr_binding.pr_number),
                ("head", "GitHub", head, lambda: self._live(number)["sha"]),
                ("contract", f"Issue {self.issue_number}", contract, lambda: self._adc.pointer.sha256)):
            if expected is None:
                continue
            observed = reader()
            if expected != observed:
                raise RecordError(f"the value changed after the approval: approved {expected}, now {observed}",
                                  identifier=identifier, state="CHANGED_AFTER_APPROVAL", source=source,
                                  expected=expected, observed=observed, next_step=_NEW_APPROVAL)

    @property
    def _pull_request(self) -> dict[str, Any]:
        return self._once("_pr", self._find_pull_request)

    def _find_pull_request(self) -> dict[str, Any]:
        adc = self._adc
        bind = "run `work bind` for the approved contract"
        identity = self._read("binding", "ExecutionBinding",
                              lambda: self.readers.execution_identity(adc), bind)
        binding = self._pr_binding
        live = self._live(binding.pr_number)
        local = self._read("head", "Git", lambda: head_sha40(self.root), damaged="check the local repository")
        contract = adc.pointer.comment_id, adc.pointer.sha256
        for identifier, source, expected, observed, next_step in (
                ("binding", "ExecutionBinding", contract, (identity.adc_comment_id, identity.adc_sha256), bind),
                ("pr", "PRBinding", contract, (binding.adc_comment_id, binding.adc_sha256), _ENSURE),
                ("pr", "GitHub", (binding.pr_number, "open", identity.branch_ref),
                 (live["number"], live["state"], live["head_ref"]), "use the open pull request of the bound branch"),
                ("head", "Git", live["sha"], local,
                 "check out the HEAD of the pull request, or push the local commits"),
                ("head", "PRBinding", live["sha"], binding.pr_head_sha40, _ENSURE)):
            _compare(identifier, source, expected, observed, next_step)
        return live

    @property
    def _plan(self) -> tuple[Path, Any]:
        return self._once("_plan", self._find_plan)

    def _find_plan(self) -> tuple[Path, Any]:
        """Return the only Plan of the current contract whose frozen sources still have the same bytes."""
        pointer, folder = self._adc.pointer, self.root / ".p_ases" / "plans" / str(self.issue_number)
        current: list[tuple[Path, Any]] = []
        stale: list[str] = []
        source = folder.relative_to(self.root).as_posix()
        for path in sorted(folder.glob("*.json")):
            if re.fullmatch(r"[0-9a-f]{64}\.json", path.name) is None:
                continue
            plan = self._read("plan", f"{source}/{path.name}", lambda: read_plan(path.read_bytes()))
            if plan.sha256 != path.stem:
                raise RecordError("the file name differs from the digest of the Plan", identifier="plan",
                                  state="INVALID", source=f"{source}/{path.name}", expected=path.stem,
                                  observed=plan.sha256,
                                  next_step=_DAMAGED)
            if (plan.repository.casefold(), plan.issue_number, plan.adc_comment_id, plan.adc_sha256) != (
                    self.repository.casefold(), self.issue_number, pointer.comment_id, pointer.sha256):
                continue
            try:
                verify_plan_sources(self.root, plan)
            except PlanError as exc:
                if _state(exc) == "UNREADABLE":
                    raise RecordError(f"a source of the Plan could not be read: {exc}", identifier="plan",
                                      state="UNREADABLE", source=f"{source}/{path.name}", next_step=_RETRY) from exc
                stale.append(f"{path.name}: {exc}")
            else:
                current.append((path, plan))
        if len(current) == 1:
            return current[0]
        if current:
            raise RecordError("more than one Plan matches the current files", identifier="plan",
                              state="AMBIGUOUS", source=source, observed=[path.name for path, _plan in current],
                              next_step="give the exact values in place of `auto`")
        raise RecordError("no Plan matches the current contract and files" + "".join(f"; {row}" for row in stale),
                          identifier="plan", state="STALE" if stale else "MISSING", source=source,
                          next_step="run `verification plan`")

    def _result(self, name: str) -> tuple[Path, Any]:
        return self._once(f"_{name}", lambda: self._find_result(name))

    def _find_result(self, name: str) -> tuple[Path, Any]:
        """Return the newest saved result of the exact subject. Its status is a matter of the gate."""
        folder, pattern, reader = _RESULTS[name]
        source = f".p_ases/{folder}/{self.issue_number}"
        live, plan = self._pull_request, self._plan[1]
        state = State(self.github, self.root, self.issue_number, None, {  # type: ignore[arg-type]
            "pr": {"number": live["number"], "head": {"sha": live["sha"]}}, "adc": self._adc})
        found = self._read(name, source, lambda: newest_record(state, folder, pattern, reader))
        if found is None:
            raise RecordError("no result exists for the current pull request HEAD", identifier=name,
                              state="MISSING", source=source, expected=live["sha"],
                              next_step=f"run `{_COMMANDS[name]}`")
        path, value = found
        expected = (self.repository.casefold(), plan.adc_comment_id, plan.sha256)
        observed = (value.subject.repository.casefold(), value.subject.adc_comment_id, value.subject.plan_sha256)
        if expected != observed:
            raise RecordError(f"the newest result belongs to another Plan: expected {plan.sha256}, "
                              f"observed {value.subject.plan_sha256}", identifier=name, state="STALE",
                              source=path.relative_to(self.root).as_posix(), expected=expected, observed=observed,
                              next_step="make the result again for the current Plan")
        return path, value

    def _review_subject(self) -> UserReviewSubject:
        readiness = self._result("readiness")[1]
        return UserReviewSubject(readiness.subject, readiness.sha256).validate()

    def _session(self) -> Path:
        subject = self._review_subject()
        path = review_session_path(self.root, subject)
        session = self._read("session", path.relative_to(self.root).as_posix(),
                             lambda: read_review_session(path) if path.exists() else None)
        if session is None or session.subject != subject:
            raise RecordError("no User Review session exists for the newest Readiness", identifier="session",
                              state="MISSING", source="User Review", next_step="run `user-review start`")
        return path

    def _snapshot(self) -> Path:
        subject = self._review_subject()
        snapshot = self._read("feedback_snapshot", "User Review", lambda: self.readers.latest_snapshot(subject))
        if snapshot is None:
            raise RecordError("no feedback was saved for this User Review", identifier="feedback_snapshot",
                              state="MISSING", source="User Review", next_step="run `user-review start`")
        return feedback_snapshot_path(self.root, snapshot)

    def _review_record(self) -> Path:
        subject = self._review_subject()
        folder = review_session_path(self.root, subject).parent
        rows = []
        for path in folder.glob("*.result.json"):
            saved, result, _digest = self._read(
                "user_review_record", path.relative_to(self.root).as_posix(),
                lambda: self.readers.review_record(path))
            if saved == subject:
                rows.append((path, result.status, path))
        if not rows:
            raise RecordError("no User Review result exists for the newest Readiness",
                              identifier="user_review_record", state="MISSING", source="User Review",
                              next_step="run `user-review sync`")
        return self._read("user_review_record", "User Review", lambda: newest_saved(rows))


def _state(error: BaseException) -> str:
    """Name the cause behind the error of a reader. A reader wraps the first error in its own type."""
    seen: BaseException | None = error
    while seen is not None:
        if isinstance(seen, FileNotFoundError):
            return "MISSING"
        if isinstance(seen, AmbiguousRecords):
            return "AMBIGUOUS"
        if isinstance(seen, (GitHubError, OSError)):
            return "UNREADABLE"
        seen = seen.__cause__ or seen.__context__
    return "INVALID"


def _compare(identifier: str, source: str, expected: Any, observed: Any, next_step: str) -> None:
    if expected != observed:
        raise RecordError(f"{source} has another value: expected {_text(expected)}, observed {_text(observed)}",
                          identifier=identifier, state="STALE", source=source, expected=expected,
                          observed=observed, next_step=next_step)


def _text(value: Any) -> str:
    return ", ".join(map(str, value)) if isinstance(value, tuple) else str(value)


def argument(args: Any, name: str) -> str:
    """Return the name of the argument that takes this value."""
    if name == "bound_pr":
        return "pr"
    # Two commands call their only record `result`.
    return name if hasattr(args, name) else "result"


def fill_arguments(args: Any, records: Records) -> dict[str, Any]:
    """Replace each ``auto`` of a command with its value, and return the values that were filled."""
    filled: dict[str, Any] = {}
    for run in RUNS.get((args.namespace, getattr(args, "verb", "")), ()):
        for name in run:
            target = argument(args, name)
            if str(getattr(args, target)) == FOUND:
                filled[target] = records.value(name)
    if (filled and getattr(args, "rework_plan", None) is not None
            and args.session is None and args.feedback_snapshot is None):
        filled.update({name: records.value(name) for name in ("session", "feedback_snapshot")})
    for name, value in filled.items():
        setattr(args, name, value)
    return filled


def fill_options(args: Any, operation: str, records: Records, *, approved: dict[str, Any] | None = None
                 ) -> dict[str, Any]:
    """Fill the options of an owner authorization command. An approved plan is never adapted to new values."""
    names = OPERATIONS.get(operation)
    if names is None:
        raise RecordError(f"--from-records does not support {operation}", identifier="operation",
                          state="UNSUPPORTED", source="command line", expected=sorted(OPERATIONS), observed=operation)
    given = [name for name in names if getattr(args, name, None) is not None]
    if given:
        raise RecordError("--from-records cannot be mixed with explicit values: " + ", ".join(given),
                          identifier=given[0], state="UNSUPPORTED", source="command line")
    if approved is not None:
        records.require_approved(approved)
        names = tuple(name for name in names if name not in {"pr", "head"})
    try:
        records.value("pr")  # The pull request and the contract come first, so their difference is named first.
        filled = {name: records.value(name) for name in names}
    except RecordError as exc:
        # The results existed when the owner approved, so a missing one or another contract is a change.
        row = exc.details
        changed = (row["identifier"] not in {"pr", "binding"} if row["state"] == "MISSING" else
                   row["state"] == "STALE" and row["identifier"] not in {"head", "plan"} and row["source"] != "GitHub")
        if approved is None or not changed:
            raise
        raise RecordError(f"a record changed after the approval: {exc}", identifier=row["identifier"],
                          state="CHANGED_AFTER_APPROVAL", source=row["source"], expected=row["expected"],
                          observed=row["observed"], next_step=_NEW_APPROVAL) from exc
    for name, value in filled.items():
        setattr(args, name, value)
    return filled


def filled_text(filled: dict[str, Any]) -> str:
    """Return one line that names the values that a command read from the records."""
    return json.dumps({"filled_from_records": {name: value if isinstance(value, int) else str(value)
                                               for name, value in filled.items()}},
                      ensure_ascii=False, sort_keys=True)
