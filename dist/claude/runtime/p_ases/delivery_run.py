"""Run the mechanical steps from the Verification Plan to Readiness, and continue them (REQ-RUN-002).

Each step calls the function of the separate command, so its checks and its result are the same. The
module decides only which step is next, which saved evidence still counts, and where a person or another
role must act. It records no verdict of its own, and it never approves, reviews, or merges.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import signal
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from .evidence_store import EvidenceRecord, VerificationSubject
from .process import run_process
from .test_evidence import TEST_RESULTS_TYPE, TestEvidence, judge_record, parse_test_results
from .verification_plan import PlanEntry, VerificationPlan, entry_ref

COMMAND_SECONDS = 600
OUTPUT_BYTES = 4 * 1024 * 1024
# The conditions of `delivery next` that must hold before the first step. Readiness does not need the hooks.
REQUIRED = ("issue", "adc", "binding", "phase-execution", "traceability-and-scope", "pull-request", "pr-binding", "closes")
# After the phase change, a correction of the files needs its own record before the first edit.
REWORK = ("the phase is already verification: before any edit for a correction, keep the failed result (for a failed "
          "check, `verification final` saves it) and run `issue verification-rework`; ")
FINISHED = {"DONE", "REUSED"}


class DeliveryRunError(ValueError):
    pass


@dataclass(frozen=True)
class Planned:
    """One Plan entry and one evidence type that it requires."""

    entry: PlanEntry
    evidence_type: str
    failed: bool = False  # A record of the exact subject exists, and the newest one does not pass.

    @property
    def label(self) -> str:
        return f"{entry_ref(self.entry)} / {self.evidence_type}"


def _observed(record: EvidenceRecord) -> datetime:
    return datetime.fromisoformat(record.observed_at.replace("Z", "+00:00"))


def open_evidence(plan: VerificationPlan, subject: VerificationSubject, records: Iterable[EvidenceRecord],
                  test_evidence: TestEvidence) -> tuple[list[Planned], int]:
    """Return what has no passing evidence for the exact subject, and the number of its records that do not pass.

    The newest record counts, as in Verification. A record of another HEAD, contract, or Plan has another subject.
    """
    rows = [record for record in records if record.subject == subject]
    missing, refused = [], 0

    def passes(record: EvidenceRecord, entry: PlanEntry) -> bool:
        return record.outcome == "PASS" and (
            record.evidence_type != TEST_RESULTS_TYPE or not any(judge_record(record, entry.test_id, test_evidence)))

    for entry in plan.entries:
        for evidence_type in entry.evidence_required:
            matching = [row for row in rows if (row.entry_key, row.evidence_type, row.command, row.manual_procedure,
                                                row.environment) == (entry_ref(entry), evidence_type, entry.command,
                                                                     entry.manual_procedure, entry.environment)]
            newest = [row for row in matching if _observed(row) == max(map(_observed, matching))]
            refused += sum(not passes(row, entry) for row in matching)
            if len(newest) != 1 or not passes(newest[0], entry):
                missing.append(Planned(entry, evidence_type, failed=bool(matching)))
    return missing, refused


def results_file(command: tuple[str, ...], root: Path) -> Path:
    """Return the file that the command names with ``--output``. The run reads the test results from it."""
    for index, word in enumerate(command):
        name = word.partition("=")[2] if word.startswith("--output=") else (
            command[index + 1] if word == "--output" and index + 1 < len(command) else "")
        if name:
            return root / name
    raise DeliveryRunError("a command for test_results evidence must name its result file with --output PATH")


def _file_state(path: Path | None) -> tuple[int, int, bytes] | None:
    """Return what changes when a command writes a file again, also with the same content."""
    if path is None or not path.is_file():
        return None
    status = path.stat()
    return status.st_ino, status.st_mtime_ns, path.read_bytes()


@contextlib.contextmanager
def _stoppable() -> Iterator[None]:
    """Let a termination request or a closed terminal end the running command too, so it does not continue alone."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def stop(number: int, _frame: Any) -> None:
        raise SystemExit(128 + number)

    # An ignored signal stays ignored: `nohup` uses this to let a command continue without its terminal.
    numbers = [number for name in ("SIGTERM", "SIGHUP") if (number := getattr(signal, name, None)) is not None
               and signal.getsignal(number) is not signal.SIG_IGN]
    previous = {number: signal.signal(number, stop) for number in numbers}
    try:
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


@dataclass(frozen=True)
class CommandRun:
    """One finished command, the saved output, and the test results when the Plan needs them."""

    observations: tuple[tuple[dict[str, Any], Path | None], ...]
    log: Path
    exit_status: int


def run_command(rows: list[Planned], root: Path, folder: Path, head: str) -> CommandRun:
    """Run one command of the Plan once, and describe this run for each entry that names it."""
    entry = rows[0].entry
    needs_results = any(row.evidence_type == TEST_RESULTS_TYPE for row in rows)
    results = results_file(entry.command, root) if needs_results else None
    before = _file_state(results)
    started = datetime.now(timezone.utc).replace(microsecond=0)
    with _stoppable():
        done = run_process(entry.command, cwd=root, timeout_seconds=COMMAND_SECONDS, max_output_bytes=OUTPUT_BYTES)
    text = done.stdout + (f"\n--- error output ---\n{done.stderr}" if done.stderr else "")
    data = (text + ("\n--- the output was cut ---\n" if done.output_truncated else "")).encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / f"output-{digest}.log"
    log.write_bytes(data)
    name = log.relative_to(root).as_posix()
    if done.exit_status is None:
        raise DeliveryRunError(f"the command gave no result: {done.reason}; its output is in {name}" + (
            f"; run a command that needs more than {COMMAND_SECONDS} seconds yourself, and record it with "
            "`verification collect`" if done.status == "timed_out" else ""))
    observed_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    results_digest = results_time = None
    if results is not None:
        try:
            content = results.read_bytes()
        except FileNotFoundError as exc:
            raise DeliveryRunError(f"the command wrote no test results to its --output file "
                                   f"(exit status {done.exit_status}); its output is in {name}") from exc
        try:
            run = parse_test_results(content)
        except ValueError as exc:
            raise DeliveryRunError(f"{exc}; the output of the command is in {name}") from exc
        if before == _file_state(results) or datetime.fromisoformat(run.observed_at.replace("Z", "+00:00")) < started:
            raise DeliveryRunError(f"the test results are older than this run; the command wrote no new ones "
                                   f"(exit status {done.exit_status}); its output is in {name}")
        for label, expected, found in (
                ("commit", head, run.head_sha40), ("command", entry.command, run.command),
                ("environment", entry.environment, run.environment), ("exit status", done.exit_status, run.exit_status)):
            if expected != found:
                raise DeliveryRunError(f"the test results name another {label}: expected {expected}, found {found}; "
                                       f"the output of the command is in {name}")
        results_digest, results_time = hashlib.sha256(content).hexdigest(), run.observed_at
    observations = []
    for row in rows:
        listed = row.evidence_type == TEST_RESULTS_TYPE
        observations.append(({
            "command": list(entry.command), "entry_key": entry_ref(row.entry), "environment": entry.environment,
            "evidence_type": row.evidence_type, "exit_status": done.exit_status, "manual_procedure": "",
            "observed_at": results_time if listed else observed_at,
            "outcome": "PASS" if done.exit_status == 0 else "FAIL",
            "output_sha256": results_digest if listed else digest, "runner_source": "local",
        }, results if listed else None))
    return CommandRun(tuple(observations), log, done.exit_status)


def observation_form(row: Planned) -> dict[str, Any]:
    """Return the observation that a person completes: when it was observed, and what the outcome was."""
    entry = row.entry
    return {"command": list(entry.command), "entry_key": entry_ref(entry), "environment": entry.environment,
            "evidence_type": row.evidence_type, "exit_status": None, "manual_procedure": entry.manual_procedure,
            "observed_at": "", "outcome": "", "runner_source": "local" if entry.command else "manual"}


@dataclass(frozen=True)
class Saved:
    """The newest saved result of an audit: its path when it counts, and otherwise the reason."""

    path: Path | None
    reason: str = ""
    failed: bool = False  # It belongs to the exact subject and does not pass.
    saved_ns: int | None = None


@dataclass(frozen=True)
class Tools:
    """The functions of the separate commands that the CLI owns. Each one keeps its own checks."""

    conditions: Callable[[], dict[str, Any]]
    plan: Callable[[], tuple[Path, VerificationPlan] | None]
    create_plan: Callable[..., dict[str, Any]]
    subject: Callable[[Path, VerificationPlan], VerificationSubject]
    evidence: Callable[[VerificationPlan, VerificationSubject], tuple[tuple[EvidenceRecord, ...], TestEvidence]]
    unchanged: Callable[[str], bool]
    request_problem: Callable[[], str | None]
    record: Callable[[Path, tuple[tuple[dict[str, Any], Path | None], ...]], list[str]]
    write_form: Callable[[Path, Any], None]
    verification: Callable[[Path], dict[str, Any]]
    acceptance_input: Callable[[Path, Path], tuple[Path, list[dict[str, str]]]]
    acceptance: Callable[[Path, Path, Path], dict[str, Any]]
    publish_acceptance: Callable[[Path], dict[str, Any]]
    self_form: Callable[[Path, Path], dict[str, Any]]
    self_audit: Callable[[Path, Path], dict[str, Any]]
    checklist: Callable[[], dict[str, str]]
    saved: Callable[[str], Saved]
    import_review: Callable[[Path], dict[str, Any]]
    advance: Callable[[], dict[str, Any]]
    readiness: Callable[[Path, dict[str, Path]], dict[str, Any]]


@dataclass
class DeliveryRun:
    issue: int
    root: Path
    tools: Tools
    environments: tuple[str, ...] = ()
    artifact_type: str | None = None
    plan_input: Path | None = None
    review_file: Path | None = None
    dry_run: bool = False
    announce: Callable[[str], None] = lambda _text: None
    requests: Callable[[], int] = lambda: 0
    written: Callable[[], int] = lambda: 0
    rows: list[dict[str, Any]] = field(default_factory=list)
    phase: str = ""
    review_started: bool = False
    _mark: tuple[float, int] = (0.0, 0)
    _step: str = "state"

    def _row(self, step: str, status: str, reason: str, next_step: str = "", **details: Any) -> bool:
        now = time.monotonic(), self.requests()
        if status == "BLOCKED" and self.phase == "verification":
            next_step = REWORK + next_step
        self.rows.append({"step": step, "status": status, "reason": reason, "next_step": next_step, **details,
                          "seconds": round(now[0] - self._mark[0], 1), "github_requests": now[1] - self._mark[1]})
        self._mark = now
        return status in FINISHED

    def _gate(self, step: str, result: dict[str, Any], next_step: str, **details: Any) -> bool:
        if result["status"] in {"PASS", "PUBLISHED", "ADVANCED"}:
            return self._row(step, "DONE", result["status"], **details)
        return self._row(step, "BLOCKED", "; ".join(result.get("reasons") or [result["status"]]), next_step, **details)

    def run(self) -> dict[str, Any]:
        self._mark = time.monotonic(), self.requests()
        try:
            self._steps()
        except (ArithmeticError, AttributeError, LookupError, OSError, RuntimeError, TypeError, ValueError) as exc:
            # A refused check names its reason here. The steps before it stay valid, and the next run reads them again.
            self._row(self._step, "BLOCKED", str(exc) or type(exc).__name__,
                      "correct what the reason names, then run the same command again")
        statuses = {row["status"] for row in self.rows}
        names = [row["step"] for row in self.rows]
        status = ("NOTHING_TO_DO" if "NOTHING_TO_DO" in statuses else
                  "PREVIEW" if self.dry_run and "BLOCKED" not in statuses else
                  "READY" if "readiness" in names and statuses <= FINISHED else "STOPPED")
        return {"status": status, "issue": self.issue, "steps": self.rows}

    def _begin(self, step: str, text: str) -> None:
        self._step = step
        if not self.dry_run:
            self.announce(f"{step}: {text}")

    def _steps(self) -> None:
        self._begin("state", "read the Issue, the contract, and the pull request")
        report = self.tools.conditions()
        rows = {row["condition"]: row for row in report["conditions"]}
        if report["status"] in {"CLOSED", "MERGED"} or self.review_started:
            self._row("state", "NOTHING_TO_DO", f"the work is {report['status'].lower()}"
                      if report["status"] in {"CLOSED", "MERGED"} else
                      "User Review was started; this command changes nothing after that")
            return
        # The list ends early when an earlier condition is open, so only a complete list can be satisfied.
        open_rows = [row for name in REQUIRED if (row := rows.get(name, {
            "condition": name, "status": "UNKNOWN", "reason": "the condition was not evaluated",
            "next_step": f"python -m p_ases delivery next {self.issue} --root ."}))["status"] != "SATISFIED"]
        for row in open_rows:
            self._row(row["condition"], "BLOCKED", row["reason"], row["next_step"])
        if open_rows:
            return
        self._row("state", "DONE", "the contract, the binding, and the pull request agree")
        self._begin("approval-request", "check the approval summary in the pull request text")
        if problem := self.tools.request_problem():
            # The correction changes no file, so BLOCKED with its rework command would be wrong here.
            self._row("approval-request", "NEEDED", problem, "correct the text on GitHub with `gh pr edit NUMBER "
                      "--body-file FILE`, then run the same command again")
            return

        self._begin("plan", "find or freeze the Verification Plan")
        found = self._plan()
        if found is None:
            return
        plan_path, plan = found
        subject = self.tools.subject(plan_path, plan)
        folder = self.root / ".p_ases" / "runs" / str(self.issue) / subject.sha256

        self._begin("evidence", "find the evidence that is missing")
        evidence = self._evidence(plan_path, plan, subject, folder)
        if evidence is None:
            return
        verification = acceptance = None
        if evidence:
            self._begin("verification", "calculate the result, and save and publish it when it is PASS")
            verification = self._verification(plan_path)
        if verification is not None:
            self._begin("acceptance", "fill the input from the evidence, and save and publish the result")
            acceptance = self._acceptance(plan_path, verification, folder)
        # The two reviews do not need the result of the required checks, so a waiting check does not hide them.
        self._begin("self-audit", "read the completed self-audit")
        audit = self._self_audit(plan_path, folder)
        review = None
        if evidence:
            self._begin("independent-review", "read the result of the reviewer")
            review = self._independent_review(plan_path, folder)
        elif self.review_file is not None:
            self._row("independent-review", "NEEDED", "the given review was not read, because evidence is missing",
                      "add the evidence first, then give the same file and digest again")
        results = {"verification": verification, "acceptance": acceptance, "self_audit": audit,
                   "independent_review": review}
        if self.dry_run:
            self._preview_end()
            return
        if None in results.values():
            return
        self._begin("phase", "advance the Issue to verification")
        if self.phase == "verification":
            self._row("phase", "REUSED", "phase verification")
        elif not self._gate("phase", self.tools.advance(), "correct what the reason names, then run the command again",
                            writes=["the phase label of the Issue"]):
            return
        self.phase = "verification"
        self._begin("readiness", "read every gate again and save the result")
        self._gate("readiness", self.tools.readiness(plan_path, results),
                   "correct what the reason names, then run the command again")

    def _plan(self) -> tuple[Path, VerificationPlan] | None:
        found = self.tools.plan()
        if found is not None:
            if self.plan_input is not None and self.tools.create_plan(check=True)["plan_sha256"] != found[1].sha256:
                self._row("plan", "BLOCKED", "the input gives another Plan than the frozen one",
                          "leave out --plan-input to use the frozen Plan; to replace it, first move its file out of "
                          f"{found[0].parent.relative_to(self.root).as_posix()}")
                return None
            self._row("plan", "REUSED", f"the frozen Plan {found[1].sha256} matches the contract and the files")
            return found
        if self.plan_input is None:
            self._row("plan", "NEEDED", "no Plan matches the current contract and files",
                      f"python -m p_ases verification plan-form {self.issue} PLAN_INPUT --environment NAME "
                      "--test-command COMMAND --root . (PLAN_INPUT is a new file that Git ignores); check the file, then "
                      "run this command with --plan-input PLAN_INPUT")
            return None
        created = self.tools.create_plan(check=self.dry_run)
        if self.dry_run:
            self._row("plan", "WOULD_RUN", f"freeze the Plan {created['plan_sha256']}; the next steps follow it")
            return None
        self._row("plan", "DONE", f"the Plan {created['plan_sha256']} is frozen")
        return self.tools.plan()

    def _evidence(self, plan_path: Path, plan: VerificationPlan, subject: VerificationSubject,
                  folder: Path) -> bool | None:
        """Return True when all evidence passes, False when a person must add some, and None when a check failed."""
        missing, refused = open_evidence(plan, subject, *self.tools.evidence(plan, subject))
        total = sum(len(entry.evidence_required) for entry in plan.entries)

        def with_count(reason: str, count: int) -> str:
            return f"{reason}; records of this HEAD that do not pass and stay saved: {count}" if count else reason

        def with_new_count(reason: str) -> str:
            return with_count(reason, open_evidence(plan, subject, *self.tools.evidence(plan, subject))[1])

        if not missing:
            return self._row("evidence", "REUSED", with_count(f"all {total} required records pass for this HEAD", refused))
        groups: dict[tuple[tuple[str, ...], str], list[Planned]] = {}
        by_hand = []
        for row in missing:
            if row.entry.command and row.entry.environment in self.environments:
                groups[(row.entry.command, row.entry.environment)] = []
            else:
                by_hand.append(row)
        # One run of a command says the same about each entry that names it, also about one that passed before.
        for entry in plan.entries:
            if (entry.command, entry.environment) in groups:
                groups[(entry.command, entry.environment)] += [Planned(entry, kind) for kind in entry.evidence_required]
        failed_by_hand = [row.label for row in by_hand if row.failed]
        status = "BLOCKED" if failed_by_hand else "NEEDED"
        known = ", ".join(sorted({row.entry.environment for row in by_hand if row.entry.command}))
        reason = with_count("the newest record does not pass: " + ", ".join(failed_by_hand) if failed_by_hand else
                            "these records need a person or another environment", refused)
        next_step = ("correct the cause in a new commit; when the cause is outside the commit, repeat the observation: "
                     if failed_by_hand else "") + (
            "observe each one, write observed_at and outcome (and exit_status for a command) in its form, then "
            f"python -m p_ases verification collect {self.issue} auto FORM --output-file OUTPUT --root .") + (
            f"; for a command, give --environment NAME when this machine is it: {known}" if known else "")
        if self.dry_run:
            if groups and not failed_by_hand:
                status, next_step = "WOULD_RUN", ""
                reason = with_count(f"{total - len(missing)} of {total} required records pass", refused)
            self._row("evidence", status, reason, next_step, commands=[
                {"command": list(command), "environment": environment, "records": len(rows)}
                for (command, environment), rows in groups.items()], by_hand=[row.label for row in by_hand])
            return not by_hand
        failed: list[str] = []
        for (command, environment), rows in groups.items():
            self.announce(f"evidence: run {json.dumps(list(command), ensure_ascii=False)} in {environment}")
            try:
                done = self._run_planned(rows, folder, subject.pr_head_sha40)
                problems = self.tools.record(plan_path, done.observations)
            except (OSError, RuntimeError, ValueError) as exc:
                raise DeliveryRunError(with_new_count("; ".join([*failed, str(exc)]))) from exc
            if problems or done.exit_status:
                failed += problems or [f"exit status {done.exit_status}"]
                failed.append(f"the output is in {done.log.relative_to(self.root).as_posix()}")
        if failed:
            self._row("evidence", "BLOCKED", with_new_count("a planned command did not pass: " + "; ".join(failed)),
                      "correct the cause in a new commit; when the cause is outside the commit, run the command again")
            return None
        if by_hand:
            forms = []
            for row in by_hand:
                name = hashlib.sha256(row.label.encode("utf-8")).hexdigest()[:16]
                path = folder / f"observation-{name}.json"
                self.tools.write_form(path, observation_form(row))
                forms.append({"entry": row.label, "environment": row.entry.environment,
                              "procedure": row.entry.manual_procedure or list(row.entry.command),
                              "form": path.relative_to(self.root).as_posix()})
            self._row("evidence", status, reason, next_step, by_hand=forms)
            return None if failed_by_hand else False
        return self._row("evidence", "DONE", with_count(f"all {total} required records pass for this HEAD", refused),
                         commands_run=len(groups), records_added=sum(map(len, groups.values())))

    def _run_planned(self, rows: list[Planned], folder: Path, head: str) -> CommandRun:
        if not self.tools.unchanged(head):
            raise DeliveryRunError("the checkout is not the clean HEAD of the pull request")
        done = run_command(rows, self.root, folder, head)
        if not self.tools.unchanged(head):
            raise DeliveryRunError("the checkout changed while the command ran, so its result was not recorded; "
                                   "Git must ignore each file that the command writes, for example below .p_ases/")
        return done

    def _new_writes(self, before: int, references: list[str]) -> dict[str, Any]:
        """Name a comment only when it was written now. An equal comment is found and not written again."""
        return {"writes": references} if self.written() > before else {}

    def _verification(self, plan_path: Path) -> Path | None:
        if self.dry_run:
            self._row("verification", "WOULD_RUN", "calculate the result again; when it is PASS, save it and publish "
                      "one comment on the Issue, unless the equal comment exists")
            return plan_path
        before = self.written()
        result = self.tools.verification(plan_path)
        done = self._gate("verification", result, "wait for the required checks, or correct what the reason names; "
                          "then run the same command again. Nothing was saved or published",
                          **(self._new_writes(before, result["evidence_refs"][-1:])))
        return Path(result["evidence_refs"][-2]) if done else None

    def _acceptance(self, plan_path: Path, verification: Path, folder: Path) -> Path | None:
        if self.artifact_type is None:
            self._row("acceptance", "NEEDED", "the type of the produced artifact is a decision of the work",
                      "run the same command with --artifact-type TYPE")
            return None
        if self.dry_run:
            self._row("acceptance", "WOULD_RUN", "fill the input from the evidence; when the result is PASS, save it and "
                      "publish one comment on the Issue, unless the equal comment exists")
            return plan_path
        observations, missing = self.tools.acceptance_input(plan_path, folder)
        if missing:
            self._row("acceptance", "NEEDED", "the evidence has no clear observation: "
                      + "; ".join(f"{row['kind']}: {row['reason']}" for row in missing),
                      "plan and record this evidence, or give the artifact type that the work has")
            return None
        result = self.tools.acceptance(plan_path, observations, verification)
        if result["status"] != "PASS":
            self._gate("acceptance", result, "correct what the reason names, then run the same command again")
            return None
        path = Path(result["evidence_refs"][0])
        before = self.written()
        published = self.tools.publish_acceptance(path)
        self._gate("acceptance", published, "", **self._new_writes(before, published["evidence_refs"][-1:]))
        return path

    def _self_audit(self, plan_path: Path, folder: Path) -> Path | None:
        form = folder / "self-audit.json"
        name = form.relative_to(self.root).as_posix()
        saved = self.tools.saved("self_audit")
        # An older form never replaces a newer result, also when that result does not pass.
        newer = form.is_file() and _complete(form) and (
            saved.saved_ns is None or form.stat().st_mtime_ns > saved.saved_ns)
        if saved.path is not None and not newer:
            self._row("self-audit", "REUSED", "the newest self-audit is PASS for this HEAD")
            return saved.path
        if newer:
            if self.dry_run:
                self._row("self-audit", "WOULD_RUN", f"check and save {name}")
                return form
            result = self.tools.self_audit(plan_path, form)
            done = self._gate("self-audit", result, f"correct the items that do not pass, then update {name}")
            return Path(result["path"]) if done else None
        if not self.dry_run and not form.is_file():
            self.tools.self_form(plan_path, form)
        self._row("self-audit", "BLOCKED" if saved.failed else "NEEDED", saved.reason,
                  f"compare each item with the final difference and the evidence, and write its status and evidence files "
                  f"into {name}; then run the same command again", checklist=self.tools.checklist())
        return None

    def _independent_review(self, plan_path: Path, folder: Path) -> Path | None:
        if self.review_file is not None:
            if self.dry_run:
                if not self.review_file.is_file():
                    raise DeliveryRunError(f"the review file does not exist: {self.review_file}")
                self._row("independent-review", "WOULD_RUN", f"compare and save {self.review_file}")
                return self.review_file
            result = self.tools.import_review(plan_path)
            done = self._gate("independent-review", result, "fix the findings in a new commit; then let the same reviewer "
                              "review the new HEAD")
            return Path(result["path"]) if done else None
        saved = self.tools.saved("independent_review")
        if saved.path is not None:
            self._row("independent-review", "REUSED", "the newest review is PASS for this HEAD")
            return saved.path
        name = (folder / "independent-review.json").relative_to(self.root).as_posix()
        self._row("independent-review", "BLOCKED" if saved.failed else "NEEDED", saved.reason,
                  "fix the findings of an earlier review first; let the same reviewer subagent (for the first review, a new "
                  f"one) start with `python -m p_ases audit review-form {self.issue} auto {name} --root .` and report the "
                  f"digest; then run the same command with --independent-review {name} --output-sha256 DIGEST")
        return None

    def _preview_end(self) -> None:
        if self.phase != "verification":
            self._row("phase", "WOULD_RUN", "when all results are PASS, set the phase label of the Issue to verification")
        self._row("readiness", "WOULD_RUN", "when all results are PASS, read every gate again and save the result")


def _complete(form: Path) -> bool:
    """Tell whether the author gave every item a status. The check of the values belongs to ``audit self``."""
    try:
        items = json.loads(form.read_text(encoding="utf-8"))["items"]
        return bool(items) and all(row["status"] for row in items)
    except (KeyError, TypeError, ValueError) as exc:
        raise DeliveryRunError(f"the self-audit form is damaged: {form.name}: {exc}") from exc
