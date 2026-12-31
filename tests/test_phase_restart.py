from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.adc import ADC, ADCPointer, VerifiedADC
from p_ases import phase_restart
from p_ases.execution import ExecutionBinding, binding_digest, write_binding
from p_ases.github import GitHubError
from p_ases.phase_evidence import PhaseDecision, PhaseEvidenceError, _find_receipt
from p_ases.phase_restart import (
    APPLIED_SCHEMA,
    AUTH_SCHEMA,
    INTENT_SCHEMA,
    _History,
    _active_generation_before,
    _read_history,
    PhaseRestartError,
    RestartAuthorization,
    RestartRecord,
    _parse_payload,
    current_phase_generation,
    parse_authorization,
    restart_issue_phase,
)
from p_ases.phases import IssueKind, Phase
from p_ases.phase_evidence import verify_historical_phase_decision
from p_ases.work import execution_binding_path


def authorization_bytes(*, target: str = "self", from_phase: str = "execution",
                        to_phase: str = "requirements", max_applications: int = 1,
                        reason: str = "Reopen requirements for the approved successor",
                        specification_impact: str = "docs/specs/workflow.md",
                        design_impact: str = "docs/design/workflow.md") -> bytes:
    payload = {
        "schema": AUTH_SCHEMA,
        "target_issue": target,
        "from_phase": from_phase,
        "to_phase": to_phase,
        "max_applications": max_applications,
        "reason": reason,
    }
    compact = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    impact = (
        "# ADC\n\n"
        "## Artifact impact\n"
        f"- Specification: {specification_impact}\n"
        f"- Design: {design_impact}\n"
        "- Testing: docs/testing/traceability.md, docs/testing/pases-lifecycle-tests.md\n\n"
    )
    return (impact + "<!-- " + AUTH_SCHEMA + "\n" + compact + "\n-->\n").encode()


def artifact_impact_section(*, specification: str = "docs/specs/workflow.md",
                            design: str = "docs/design/workflow.md") -> str:
    return (
        f"- Specification: {specification}\n"
        f"- Design: {design}\n"
        "- Testing: docs/testing/traceability.md, docs/testing/pases-lifecycle-tests.md"
    )


class FakeGitHub:
    def __init__(self, *, issue_number: int, issue_id: int, labels: list[str], branch: str, head: str,
                 root: Path,
                 repository: str = "puchinya/ai-agent-workflow", repository_id: int = 1401910271):
        self.repo = repository
        self.repository_id = repository_id
        self.root = root
        self.content_reads: list[tuple[str, str]] = []
        self.branch_name = branch
        self.head = head
        self.issue_row = {
            "number": issue_number,
            "id": issue_id,
            "state": "open",
            "pull_request": None,
            "repository_url": f"https://api.github.com/repos/{repository}",
            "body": "Issue body stays fixed",
            "sub_issues_summary": {"total": 0},
            "labels": [{"name": label} for label in labels],
        }
        self.comments: list[dict[str, object]] = []
        self.next_id = 100
        self.label_writes = 0
        self.fail_label_before_apply = False
        self.fail_label_after_apply = False
        self.fail_applied_post_after_apply = False
        self.duplicate_next_intent = False
        self.tamper_direct = False
        self.omit_second_history_snapshot = False
        self.history_reads = 0
        self.issue_reads = 0
        self.race_on_third_issue_read = False
        self.unavailable_content_paths: set[str] = set()
        self.content_responses: dict[str, list[bytes]] = {}
        self.mutate_comments_on_history_read: dict[int, dict[int, str]] = {}
        self.add_comments_on_history_read: dict[int, list[str]] = {}

    def repository_metadata(self):
        return {"id": self.repository_id, "full_name": self.repo, "default_branch": "main"}

    def issue(self, number: int):
        self.issue_reads += 1
        if self.race_on_third_issue_read and self.issue_reads == 3:
            self.issue_row["labels"] = [
                {"name": label} for label in ("enhancement", "kind:single", "phase:requirements")
            ]
        return json.loads(json.dumps(self.issue_row))

    def branch(self, branch: str):
        return {"name": branch, "commit": {"sha": self.head}}

    def regular_content_at_ref(self, path: str, ref: str):
        self.content_reads.append((path, ref))
        if path in self.unavailable_content_paths:
            raise GitHubError(f"committed path is unavailable: {path}")
        responses = self.content_responses.get(path)
        if responses:
            return responses.pop(0)
        result = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=self.root,
                                capture_output=True, check=False)
        if result.returncode:
            raise GitHubError(f"committed path is unavailable: {path}")
        return result.stdout

    def authenticated_user(self):
        return {"id": 77, "login": "owner", "type": "User"}

    def issue_comments(self, number: int):
        self.history_reads += 1
        for comment_id, body in self.mutate_comments_on_history_read.get(self.history_reads, {}).items():
            row = next(item for item in self.comments if item["id"] == comment_id)
            row["body"] = body
            row["updated_at"] = "2026-11-07T01:00:00Z"
        for body in self.add_comments_on_history_read.get(self.history_reads, []):
            self.create_issue_comment(number, body)
        rows = json.loads(json.dumps(self.comments))
        if self.omit_second_history_snapshot and self.history_reads == 3:
            return []
        return rows

    def issue_comment(self, number: int, comment_id: int):
        row = next((item for item in self.comments if item["id"] == comment_id), None)
        if row is None:
            raise GitHubError("comment is absent")
        result = json.loads(json.dumps(row))
        if self.tamper_direct:
            result["updated_at"] = "2026-11-07T00:00:01Z"
            self.tamper_direct = False
        return result

    def create_issue_comment(self, number: int, body: str):
        comment_id = self.next_id
        self.next_id += 1
        now = f"2026-11-07T00:00:{comment_id % 60:02d}Z"
        row = {
            "id": comment_id,
            "body": body,
            "created_at": now,
            "updated_at": now,
            "issue_url": f"https://api.github.com/repos/{self.repo}/issues/{number}",
            "html_url": f"https://github.com/{self.repo}/issues/{number}#issuecomment-{comment_id}",
            "url": f"https://api.github.com/repos/{self.repo}/issues/comments/{comment_id}",
            "user": {"id": 77, "login": "owner", "type": "User"},
        }
        self.comments.append(row)
        if self.duplicate_next_intent and body.startswith(f"<!-- {INTENT_SCHEMA}\n"):
            self.duplicate_next_intent = False
            duplicate = json.loads(json.dumps(row))
            duplicate["id"] = self.next_id
            duplicate["url"] = f"https://api.github.com/repos/{self.repo}/issues/comments/{self.next_id}"
            duplicate["html_url"] = f"https://github.com/{self.repo}/issues/{number}#issuecomment-{self.next_id}"
            duplicate["created_at"] = f"2026-11-07T00:00:{self.next_id % 60:02d}Z"
            duplicate["updated_at"] = duplicate["created_at"]
            self.next_id += 1
            self.comments.append(duplicate)
        if self.fail_applied_post_after_apply and body.startswith(f"<!-- {APPLIED_SCHEMA}\n"):
            self.fail_applied_post_after_apply = False
            raise GitHubError("lost Applied POST response")
        return {"id": comment_id}

    def replace_issue_labels(self, number: int, labels: list[str]):
        self.label_writes += 1
        if self.fail_label_before_apply:
            self.fail_label_before_apply = False
            raise GitHubError("lost label PUT response before server apply")
        self.issue_row["labels"] = [{"name": label} for label in labels]
        if self.fail_label_after_apply:
            self.fail_label_after_apply = False
            raise GitHubError("lost label PUT response after server apply")
        return self.issue_row["labels"]


class PhaseRestartTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        subprocess.run(["git", "init", "-b", "main"], cwd=self.root, check=True,
                       capture_output=True, text=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "Phase Test"], cwd=self.root, check=True)
        (self.root / "README.md").write_text("phase test\n", encoding="utf-8")
        files = {
            "docs/specs/workflow.md": "# REQ-F01-031\nApproved specification.\n",
            "docs/design/workflow.md": "# DES-F01-031\nApproved design.\n",
            "docs/testing/pases-lifecycle-tests.md": (
                "# ORA-F01-031\nIndependent oracle.\n\n# TST-F01-031\nTest case.\n"
            ),
            "docs/testing/traceability.md": (
                "| REQ | DES | Oracle | Test | Evidence |\n"
                "|---|---|---|---|---|\n"
                "| [REQ-F01-031](../specs/workflow.md#req-f01-031) | "
                "[DES-F01-031](../design/workflow.md#des-f01-031) | "
                "[ORA-F01-031](pases-lifecycle-tests.md#ora-f01-031) | "
                "[TST-F01-031](pases-lifecycle-tests.md#tst-f01-031) | "
                "[test source](../../tests/test_phase_restart.py) |\n"
                "| [REQ-F01-999](../specs/unrelated.md#req-f01-999) | "
                "[DES-F01-999](../design/unrelated.md#des-f01-999) | "
                "[ORA-F01-999](pases-lifecycle-tests.md#ora-f01-999) | "
                "[TST-F01-999](pases-lifecycle-tests.md#tst-f01-999) | "
                "[unrelated source](../../tests/test_unrelated_missing.py) |\n"
            ),
            "tests/test_phase_restart.py": "# committed historical test source\n",
        }
        for path, content in files.items():
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(content, encoding="utf-8")
        subprocess.run(["git", "add", "README.md", "docs", "tests"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-m", "initial"], cwd=self.root, check=True,
                       capture_output=True, text=True)
        subprocess.run(["git", "checkout", "-b", "feature/issue-40"], cwd=self.root, check=True,
                       capture_output=True, text=True)
        self.head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, check=True,
                                   capture_output=True, text=True).stdout.strip()
        self.issue_number = 40
        self.adc_content = authorization_bytes()
        self.adc_sha = hashlib.sha256(self.adc_content).hexdigest()
        self.verified = VerifiedADC(
            ADC("puchinya/ai-agent-workflow", self.issue_number, self.adc_content, self.adc_sha,
                len(self.adc_content), (("artifact_impact", artifact_impact_section()),),
                ("REQ-F01-031",)),
            ADCPointer(50, self.adc_sha, len(self.adc_content), "approved"),
        )
        self.binding = ExecutionBinding(
            "puchinya/ai-agent-workflow", self.issue_number, 50, self.adc_sha,
            "main", self.head, "feature/issue-40", str(self.root.resolve()), self.head,
        )
        write_binding(execution_binding_path(self.root, self.issue_number), self.binding)
        self.github = FakeGitHub(
            issue_number=self.issue_number, issue_id=4040,
            labels=["enhancement", "kind:single", "phase:execution"],
            branch="feature/issue-40", head=self.head, root=self.root,
        )

    def tearDown(self):
        self.temporary.cleanup()

    def run_restart(self):
        with patch("p_ases.phase_restart.verify_adc", return_value=self.verified):
            return restart_issue_phase(self.github, self.root, self.issue_number)

    def phase_decision(self, *, v2_generation: tuple[int, str] | None = None,
                       from_phase: str = "requirements", to_phase: str = "specification",
                       adc_sha256: str | None = None, verified_adc: VerifiedADC | None = None,
                       documents_override: list[dict[str, str]] | None = None,
                       skip_reasons_override: dict[str, str] | None = None) -> PhaseDecision:
        selected_adc = verified_adc or self.verified
        if to_phase == "specification":
            paths = [("specification", "docs/specs/workflow.md")]
        elif to_phase == "design":
            paths = [("design", "docs/design/workflow.md")]
            if from_phase == "specification":
                paths.append(("specification", "docs/specs/workflow.md"))
        else:
            paths = [
                ("specification", "docs/specs/workflow.md"),
                ("design", "docs/design/workflow.md"),
                ("test-oracle", "docs/testing/pases-lifecycle-tests.md"),
                ("test-oracle", "docs/testing/traceability.md"),
            ]
        documents = documents_override or [
            {"role": role, "path": path,
             "sha256": hashlib.sha256(self.github.regular_content_at_ref(path, self.head)).hexdigest()}
            for role, path in paths
        ]
        documents = sorted(documents, key=lambda row: row["path"])
        skips: dict[str, str] = {}
        impact_lines = selected_adc.contract.section("artifact_impact").splitlines()
        impacts = {}
        for line in impact_lines:
            if line.startswith("- ") and ":" in line:
                role, value = line[2:].split(":", 1)
                impacts[role.casefold()] = value.strip()

        def skip_reason(role: str) -> str | None:
            value = impacts.get(role, "")
            lowered = value.casefold()
            if lowered.startswith("unchanged:") or lowered.startswith("not applicable:"):
                return value.split(":", 1)[1].strip()
            return None

        if from_phase == "requirements" and to_phase in {"design", "ready"}:
            specification_reason = skip_reason("specification")
            if specification_reason is not None:
                skips["specification"] = specification_reason
        if from_phase == "requirements" and to_phase == "ready":
            design_reason = skip_reason("design")
            if design_reason is not None:
                skips["design"] = design_reason
        if skip_reasons_override is not None:
            skips = skip_reasons_override
        payload = {
            "schema": "PASES_PHASE_DECISION_V2" if v2_generation else "PASES_PHASE_DECISION_V1",
            "repository": self.github.repo,
            "issue_number": self.issue_number,
            "issue_kind": "single",
            "from_phase": from_phase,
            "to_phase": to_phase,
            "adc_comment_id": selected_adc.pointer.comment_id,
            "adc_sha256": adc_sha256 or selected_adc.contract.sha256,
            "branch_ref": self.binding.branch_ref,
            "commit_sha40": self.head,
            "documents": documents,
            "skip_reasons": skips,
        }
        if v2_generation:
            payload["phase_generation_comment_id"], payload["phase_generation_sha256"] = v2_generation
        return PhaseDecision(payload)

    def verified_adc_with_impacts(self, *, specification: str = "docs/specs/workflow.md",
                                  design: str = "docs/design/workflow.md") -> VerifiedADC:
        content = authorization_bytes(specification_impact=specification, design_impact=design)
        digest = hashlib.sha256(content).hexdigest()
        return VerifiedADC(
            ADC("puchinya/ai-agent-workflow", self.issue_number, content, digest,
                len(content), (("artifact_impact", artifact_impact_section(
                    specification=specification, design=design,
                )),), ("REQ-F01-031",)),
            ADCPointer(50, digest, len(content), "approved"),
        )

    def use_verified_adc(self, verified: VerifiedADC) -> None:
        self.verified = verified
        self.adc_content = verified.contract.content
        self.adc_sha = verified.contract.sha256
        self.binding = ExecutionBinding(
            self.binding.repository, self.binding.issue_number, verified.pointer.comment_id,
            verified.contract.sha256, self.binding.base_ref, self.binding.base_sha,
            self.binding.branch_ref, self.binding.work_directory, self.binding.initial_head_sha,
        )
        # Each test starts with a fresh temporary workspace. Replace its fixture
        # Binding generation explicitly so the production append-only writer is
        # still exercised for the new generation.
        binding_path = execution_binding_path(self.root, self.issue_number)
        binding_path.unlink()
        write_binding(binding_path, self.binding)

    def test_authorization_accepts_one_canonical_unfenced_marker(self):
        parsed = parse_authorization(self.adc_content, self.issue_number)
        self.assertIsInstance(parsed, RestartAuthorization)
        self.assertEqual(parsed.target_issue, "self")
        self.assertEqual(parsed.from_phase, "execution")
        self.assertEqual(parsed.to_phase, "requirements")
        self.assertEqual(parsed.max_applications, 1)
        self.assertEqual(parsed.sha256, hashlib.sha256(
            json.dumps({"schema": AUTH_SCHEMA, "target_issue": "self", "from_phase": "execution",
                        "to_phase": "requirements", "max_applications": 1,
                        "reason": "Reopen requirements for the approved successor"},
                       sort_keys=True, separators=(",", ":")).encode()).hexdigest())

    def test_authorization_rejects_missing_fenced_duplicate_noncanonical_and_bad_scope(self):
        with self.assertRaises(PhaseRestartError):
            parse_authorization(b"# ADC\nPASES_PHASE_RESTART_AUTHORIZATION_V1\n", self.issue_number)
        fenced = b"```\n" + self.adc_content + b"```\n"
        with self.assertRaises(PhaseRestartError):
            parse_authorization(fenced, self.issue_number)
        with self.assertRaises(PhaseRestartError):
            parse_authorization(self.adc_content + self.adc_content, self.issue_number)
        indented = self.adc_content.replace(b'{"from_phase"', b'{\n  "from_phase"')
        with self.assertRaises(PhaseRestartError):
            parse_authorization(indented, self.issue_number)
        with self.assertRaises(PhaseRestartError):
            parse_authorization(authorization_bytes(target="40"), self.issue_number)
        with self.assertRaises(PhaseRestartError):
            parse_authorization(authorization_bytes(max_applications=True), self.issue_number)
        with self.assertRaises(PhaseRestartError):
            parse_authorization(authorization_bytes(reason="invalid\nreason"), self.issue_number)
        with self.assertRaises(PhaseRestartError):
            parse_authorization(b"\xff", self.issue_number)

    def test_record_parser_rejects_unknown_fields_and_noncanonical_payload(self):
        with self.assertRaises(PhaseRestartError):
            _parse_payload(f"<!-- {INTENT_SCHEMA}\n{{}}\n-->", INTENT_SCHEMA)
        with self.assertRaises(PhaseRestartError):
            _parse_payload(f"<!-- {APPLIED_SCHEMA}\n{{}}\n-->", APPLIED_SCHEMA)

    def test_latest_phase_decision_supersedes_an_older_restart_applied_record(self):
        applied = RestartRecord(100, APPLIED_SCHEMA, {}, "applied", 77, "2026-11-07T00:00:00Z")
        decision_body = "PASES_PHASE_DECISION_V1\\n{}\\n"
        history = _History((applied,), ((120, object(), decision_body, 77),))
        self.assertEqual(
            _active_generation_before(history),
            (120, hashlib.sha256(decision_body.encode()).hexdigest()),
        )
        self.assertEqual(_active_generation_before(history, 115), (100, applied.body_sha256))

    def test_valid_restart_writes_one_intent_one_label_update_and_one_applied(self):
        result = self.run_restart()
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(result["label_write_count"], 1)
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual([row["body"].splitlines()[0] for row in self.github.comments], [
            f"<!-- {INTENT_SCHEMA}", f"<!-- {APPLIED_SCHEMA}",
        ])
        self.assertEqual(
            {row["name"] for row in self.github.issue_row["labels"]},
            {"enhancement", "kind:single", "phase:requirements"},
        )
        with patch("p_ases.phase_restart.verify_adc", return_value=self.verified):
            generation = current_phase_generation(self.github, self.root, self.issue_number, self.verified)
        self.assertEqual(generation.comment_id, result["applied_comment_id"])
        self.assertEqual(generation.sha256, result["phase_generation_sha256"])

    def test_valid_restart_accepts_an_issue_without_a_kind_label(self):
        self.github.issue_row["labels"] = [{"name": "enhancement"}, {"name": "phase:execution"}]
        self.assertEqual("APPLIED", self.run_restart()["status"])
        self.assertEqual({"enhancement", "phase:requirements"}, {row["name"] for row in self.github.issue_row["labels"]})
        with patch("p_ases.phase_restart.verify_adc", return_value=self.verified):
            self.assertIsNotNone(current_phase_generation(self.github, self.root, self.issue_number, self.verified))

    def test_valid_restart_accepts_kind_child(self):
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:child"}, {"name": "phase:execution"},
        ]
        self.github.issue_row["parent_issue_url"] = f"{self.github.issue_row['repository_url']}/issues/9"
        result = self.run_restart()
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(self.github.label_writes, 1)

    def test_real_phase_decision_v1_is_read_direct_list_direct_and_binds_intent_predecessor(self):
        decision = self.phase_decision()
        self.assertEqual(decision.body().splitlines()[0], "PASES_PHASE_DECISION_V1")
        created = self.github.create_issue_comment(self.issue_number, decision.body())
        history = _read_history(self.github, self.issue_number)
        self.assertEqual(len(history.decisions), 1)
        self.assertEqual(history.decisions[0][0], created["id"])
        self.assertEqual(history.decisions[0][1], decision)

        result = self.run_restart()
        intent = self.github.comments[1]
        payload = json.loads(intent["body"].splitlines()[1])
        self.assertEqual(payload["predecessor_phase_generation_comment_id"], created["id"])
        self.assertEqual(payload["predecessor_phase_generation_sha256"],
                         hashlib.sha256(decision.body().encode()).hexdigest())
        self.assertEqual(result["status"], "APPLIED")

    def test_real_v2_decision_chain_allows_only_its_exact_advanced_label_state(self):
        applied = self.run_restart()
        applied_record = self.github.comments[1]
        generation = (applied["applied_comment_id"], hashlib.sha256(applied_record["body"].encode()).hexdigest())
        decision = self.phase_decision(v2_generation=generation)
        self.assertEqual(decision.body().splitlines()[0], "PASES_PHASE_DECISION_V2")
        self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:specification"},
        ]

        replay = self.run_restart()
        self.assertEqual(replay["status"], "NOOP")
        self.assertEqual(replay["label_write_count"], 0)
        self.assertEqual(self.github.label_writes, 1)

    def test_phase_receipt_reader_requires_the_exact_v2_generation(self):
        generation = (88, "a" * 64)
        decision = self.phase_decision(v2_generation=generation)
        created = self.github.create_issue_comment(self.issue_number, decision.body())
        comment_id, receipt = _find_receipt(
            self.github, self.issue_number, source=Phase.REQUIREMENTS, target=Phase.SPECIFICATION,
            adc_comment_id=self.verified.pointer.comment_id, adc_sha256=self.verified.contract.sha256,
            phase_generation=generation,
        )
        self.assertEqual(comment_id, created["id"])
        self.assertEqual(receipt, decision)
        with self.assertRaisesRegex(PhaseEvidenceError, "missing"):
            _find_receipt(
                self.github, self.issue_number, source=Phase.REQUIREMENTS, target=Phase.SPECIFICATION,
                adc_comment_id=self.verified.pointer.comment_id, adc_sha256=self.verified.contract.sha256,
            )

    def test_execution_label_requires_same_generation_ready_chain(self):
        applied = self.run_restart()
        applied_record = self.github.comments[1]
        generation = (applied["applied_comment_id"], hashlib.sha256(applied_record["body"].encode()).hexdigest())
        for source, target in (
                ("requirements", "specification"),
                ("specification", "design"),
                ("design", "ready")):
            decision = self.phase_decision(
                v2_generation=generation, from_phase=source, to_phase=target)
            self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:execution"},
        ]
        with patch("p_ases.phase_restart._verify_ready_before_execution") as verify_ready:
            replay = self.run_restart()
        self.assertEqual(replay["status"], "NOOP")
        self.assertEqual(self.github.label_writes, 1)
        verify_ready.assert_called_once()

    def test_skipped_specification_design_ready_chain_replays_with_historical_traceability(self):
        self.use_verified_adc(self.verified_adc_with_impacts(
            specification="unchanged: approved specification remains current",
        ))
        applied = self.run_restart()
        applied_record = self.github.comments[1]
        generation = (applied["applied_comment_id"], hashlib.sha256(applied_record["body"].encode()).hexdigest())
        for source, target in (("requirements", "design"), ("design", "ready")):
            decision = self.phase_decision(v2_generation=generation, from_phase=source, to_phase=target)
            self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:ready"},
        ]
        self.github.content_reads.clear()

        replay = self.run_restart()

        self.assertEqual(replay["status"], "NOOP")
        self.assertEqual(self.github.label_writes, 1)
        self.assertNotIn("tests/test_unrelated_missing.py",
                         [path for path, _ref in self.github.content_reads])

    def test_missing_skipped_traceability_target_blocks_historical_ready_replay(self):
        self.use_verified_adc(self.verified_adc_with_impacts(
            specification="unchanged: approved specification remains current",
        ))
        applied = self.run_restart()
        applied_record = self.github.comments[1]
        generation = (applied["applied_comment_id"], hashlib.sha256(applied_record["body"].encode()).hexdigest())
        for source, target in (("requirements", "design"), ("design", "ready")):
            decision = self.phase_decision(v2_generation=generation, from_phase=source, to_phase=target)
            self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:ready"},
        ]
        self.github.unavailable_content_paths.add("docs/specs/workflow.md")

        with self.assertRaisesRegex(PhaseRestartError, "historical READY traceability target is unavailable"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 1)

    def test_tampered_skipped_traceability_target_blocks_historical_ready_replay(self):
        self.use_verified_adc(self.verified_adc_with_impacts(
            specification="unchanged: approved specification remains current",
        ))
        applied = self.run_restart()
        applied_record = self.github.comments[1]
        generation = (applied["applied_comment_id"], hashlib.sha256(applied_record["body"].encode()).hexdigest())
        for source, target in (("requirements", "design"), ("design", "ready")):
            decision = self.phase_decision(v2_generation=generation, from_phase=source, to_phase=target)
            self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:ready"},
        ]
        committed = subprocess.run(
            ["git", "show", f"{self.head}:docs/specs/workflow.md"], cwd=self.root,
            capture_output=True, check=True,
        ).stdout
        self.github.content_responses["docs/specs/workflow.md"] = [
            committed, b"# REQ-F01-031\nTampered historical specification.\n",
        ]

        with self.assertRaisesRegex(PhaseRestartError, "differs from the branch commit"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 1)

    def test_skipped_specification_and_design_direct_ready_chain_replays(self):
        self.use_verified_adc(self.verified_adc_with_impacts(
            specification="unchanged: approved specification remains current",
            design="unchanged: approved design remains current",
        ))
        applied = self.run_restart()
        applied_record = self.github.comments[1]
        generation = (applied["applied_comment_id"], hashlib.sha256(applied_record["body"].encode()).hexdigest())
        decision = self.phase_decision(
            v2_generation=generation, from_phase="requirements", to_phase="ready",
        )
        self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:ready"},
        ]
        self.github.content_reads.clear()

        replay = self.run_restart()

        self.assertEqual(replay["status"], "NOOP")
        self.assertEqual(self.github.label_writes, 1)
        self.assertIn(("docs/specs/workflow.md", self.head), self.github.content_reads)
        self.assertIn(("docs/design/workflow.md", self.head), self.github.content_reads)
        self.assertNotIn("tests/test_unrelated_missing.py",
                         [path for path, _ref in self.github.content_reads])

    def test_historical_phase_receipt_rejects_nonexistent_declared_artifact(self):
        missing_adc = self.verified_adc_with_impacts(specification="docs/specs/missing.md")
        generation = (88, "a" * 64)
        decision = self.phase_decision(
            v2_generation=generation, verified_adc=missing_adc,
            documents_override=[{"role": "specification", "path": "docs/specs/missing.md",
                                 "sha256": "f" * 64}],
        )
        with self.assertRaisesRegex(PhaseEvidenceError, "artifact is unavailable"):
            verify_historical_phase_decision(
                self.github, self.root, self.issue_number, decision, verified_adc=missing_adc,
                issue_kind=IssueKind.SINGLE, branch_ref=self.binding.branch_ref,
                current_sha40=self.head, phase_generation=generation,
            )

    def test_historical_phase_receipt_rejects_incorrect_committed_sha(self):
        generation = (88, "a" * 64)
        decision = self.phase_decision(
            v2_generation=generation,
            documents_override=[{"role": "specification", "path": "docs/specs/workflow.md",
                                 "sha256": "f" * 64}],
        )
        with self.assertRaisesRegex(PhaseEvidenceError, "committed blob SHA-256"):
            verify_historical_phase_decision(
                self.github, self.root, self.issue_number, decision, verified_adc=self.verified,
                issue_kind=IssueKind.SINGLE, branch_ref=self.binding.branch_ref,
                current_sha40=self.head, phase_generation=generation,
            )

    def test_historical_phase_receipt_rejects_skip_not_authorized_by_adc(self):
        generation = (88, "a" * 64)
        decision = self.phase_decision(
            v2_generation=generation, from_phase="requirements", to_phase="design",
            skip_reasons_override={"specification": "not applicable"},
        )
        with self.assertRaisesRegex(PhaseEvidenceError, "does not match the approved ADC"):
            verify_historical_phase_decision(
                self.github, self.root, self.issue_number, decision, verified_adc=self.verified,
                issue_kind=IssueKind.SINGLE, branch_ref=self.binding.branch_ref,
                current_sha40=self.head, phase_generation=generation,
            )

    def test_unrelated_phase_decision_author_blocks_before_restart_writes(self):
        decision = self.phase_decision()
        created = self.github.create_issue_comment(self.issue_number, decision.body())
        row = next(item for item in self.github.comments if item["id"] == created["id"])
        row["user"] = {"id": 88, "login": "other-user", "type": "User"}
        with self.assertRaisesRegex(PhaseRestartError, "author is not the authenticated"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(len(self.github.comments), 1)

    def test_edited_phase_decision_marker_is_reserved_history_and_blocks(self):
        decision = self.phase_decision()
        row = self.github.create_issue_comment(self.issue_number, decision.body())
        carrier = next(item for item in self.github.comments if item["id"] == row["id"])
        carrier["body"] = carrier["body"].replace(
            "PASES_PHASE_DECISION_V1\n", "PASES_PHASE_DECISION_V1 \n", 1)
        with self.assertRaisesRegex(PhaseRestartError, "reserved marker is malformed"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(len(self.github.comments), 1)

    def test_stale_adc_decision_cannot_explain_a_live_advanced_phase(self):
        applied = self.run_restart()
        applied_record = self.github.comments[1]
        generation = (applied["applied_comment_id"], hashlib.sha256(applied_record["body"].encode()).hexdigest())
        decision = self.phase_decision(v2_generation=generation, adc_sha256="0" * 64)
        self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:specification"},
        ]
        with self.assertRaisesRegex(PhaseRestartError, "does not match the current Applied"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 1)

    def test_stale_current_adc_pointer_cannot_use_an_existing_binding(self):
        stale = VerifiedADC(
            self.verified.contract,
            ADCPointer(51, self.verified.contract.sha256, self.verified.contract.byte_length, "approved"),
        )
        with patch("p_ases.phase_restart.verify_adc", return_value=stale):
            with self.assertRaisesRegex(PhaseRestartError, "Binding do not match"):
                restart_issue_phase(self.github, self.root, self.issue_number)
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(self.github.comments, [])

    def test_orphan_duplicate_and_edited_phase_decisions_block_before_restart_writes(self):
        orphan = self.phase_decision(v2_generation=(88, "a" * 64))
        self.github.create_issue_comment(self.issue_number, orphan.body())
        with self.assertRaisesRegex(PhaseRestartError, "does not reference one prior Applied"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.github.comments.clear()

        decision = self.phase_decision()
        self.github.create_issue_comment(self.issue_number, decision.body())
        self.github.create_issue_comment(self.issue_number, decision.body())
        with self.assertRaisesRegex(PhaseRestartError, "duplicate transition subject"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.github.comments.clear()

        edited = self.github.create_issue_comment(self.issue_number, decision.body())
        row = next(row for row in self.github.comments if row["id"] == edited["id"])
        row["updated_at"] = "2026-11-07T00:00:59Z"
        with self.assertRaisesRegex(PhaseRestartError, "immutable timestamps"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)

    def test_exact_replay_is_noop_and_does_not_repeat_label_write(self):
        self.run_restart()
        replay = self.run_restart()
        self.assertEqual(replay["status"], "NOOP")
        self.assertEqual(replay["label_write_count"], 0)
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 2)

    def test_applied_replay_blocks_phase_rollback_and_unrelated_label_edits(self):
        self.run_restart()
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:execution"},
        ]
        with self.assertRaisesRegex(PhaseRestartError, "conflicts with the live complete label set"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 1)

        self.github.issue_row["labels"] = [
            {"name": "unrelated"}, {"name": "kind:single"}, {"name": "phase:requirements"},
        ]
        with self.assertRaisesRegex(PhaseRestartError, "conflicts with the live complete label set"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 1)

    def test_edited_applied_marker_blocks_restart_replay_and_generation_read(self):
        self.run_restart()
        applied = self.github.comments[1]
        applied["body"] = applied["body"].replace(
            f"<!-- {APPLIED_SCHEMA}", f"<!- - {APPLIED_SCHEMA}", 1)
        applied["updated_at"] = "2026-11-07T01:00:00Z"

        with self.assertRaisesRegex(PhaseRestartError, "immutable timestamps"):
            self.run_restart()
        with self.assertRaisesRegex(PhaseRestartError, "immutable timestamps"):
            current_phase_generation(self.github, self.root, self.issue_number, self.verified)
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 2)

    def test_edited_intent_marker_blocks_pending_restart_and_generation_read(self):
        self.github.fail_label_before_apply = True
        with self.assertRaisesRegex(PhaseRestartError, "not repeated"):
            self.run_restart()
        intent = self.github.comments[0]
        intent["body"] = intent["body"].replace(
            f"<!-- {INTENT_SCHEMA}", f"<!- - {INTENT_SCHEMA}", 1)
        intent["updated_at"] = "2026-11-07T01:00:00Z"

        with self.assertRaisesRegex(PhaseRestartError, "immutable timestamps"):
            self.run_restart()
        with self.assertRaisesRegex(PhaseRestartError, "immutable timestamps"):
            current_phase_generation(self.github, self.root, self.issue_number, self.verified)
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 1)

    def test_restart_candidate_does_not_treat_ordinary_prose_as_a_marker(self):
        self.github.create_issue_comment(
            self.issue_number, "Ordinary prose mentions PASES_PHASE_RESTART_APPLIED_V1 in passing.\n",
        )
        result = self.run_restart()
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 3)

    def test_current_phase_generation_rejects_orphan_v2_and_malformed_v2_without_restart(self):
        canonical = self.phase_decision(v2_generation=(88, "a" * 64))
        self.github.create_issue_comment(self.issue_number, canonical.body())
        with self.assertRaisesRegex(PhaseRestartError, "without its Applied generation"):
            current_phase_generation(self.github, self.root, self.issue_number, self.verified)
        self.assertEqual(self.github.label_writes, 0)
        self.github.comments.clear()

        self.github.create_issue_comment(self.issue_number, " " + canonical.body())
        with self.assertRaisesRegex(PhaseRestartError, "reserved marker is malformed"):
            current_phase_generation(self.github, self.root, self.issue_number, self.verified)
        self.assertEqual(self.github.label_writes, 0)

    def test_current_phase_generation_preserves_valid_v1_only_history(self):
        decision = self.phase_decision()
        self.assertEqual(decision.payload["schema"], "PASES_PHASE_DECISION_V1")
        self.github.create_issue_comment(self.issue_number, decision.body())

        generation = current_phase_generation(self.github, self.root, self.issue_number, self.verified)

        self.assertIsNone(generation)
        self.assertEqual(self.github.label_writes, 0)

    def test_current_phase_generation_accepts_v3_with_nullable_restart_identity(self):
        payload = self.phase_decision().payload | {
            "schema": "PASES_PHASE_DECISION_V3",
            "phase_generation_comment_id": None,
            "phase_generation_sha256": None,
            "binding_sha256": binding_digest(self.binding),
            "scope_record_sha256": "e" * 64,
        }
        self.github.create_issue_comment(self.issue_number, PhaseDecision(payload).body())

        generation = current_phase_generation(self.github, self.root, self.issue_number, self.verified)

        self.assertIsNone(generation)
        self.assertEqual(self.github.label_writes, 0)

    def test_current_generation_blocks_restart_history_disappearing_between_snapshots(self):
        self.run_restart()
        original = list(self.github.comments)
        self.github.history_reads = 0
        self.github.mutate_comments_on_history_read[2] = {
            row["id"]: "Edited ordinary prose; marker no longer visible.\n" for row in original
        }

        with self.assertRaisesRegex(PhaseRestartError, "Phase history changed during generation read"):
            current_phase_generation(self.github, self.root, self.issue_number, self.verified)

        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 2)

    def test_current_generation_rechecks_stable_empty_history(self):
        generation = current_phase_generation(self.github, self.root, self.issue_number, self.verified)

        self.assertIsNone(generation)
        self.assertEqual(self.github.history_reads, 3)
        self.assertEqual(self.github.label_writes, 0)

    def test_current_generation_blocks_intent_published_after_empty_first_snapshot(self):
        self.run_restart()
        intent_body = self.github.comments[0]["body"]
        self.github.comments.clear()
        self.github.issue_row["labels"] = [
            {"name": "enhancement"}, {"name": "kind:single"}, {"name": "phase:execution"},
        ]
        self.github.history_reads = 0
        self.github.add_comments_on_history_read[2] = [intent_body]

        with self.assertRaisesRegex(PhaseRestartError, "Phase history changed during generation read"):
            current_phase_generation(self.github, self.root, self.issue_number, self.verified)

        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 1)

    def test_current_generation_blocks_orphan_v2_published_after_empty_first_snapshot(self):
        decision = self.phase_decision(v2_generation=(88, "a" * 64))
        self.github.add_comments_on_history_read[2] = [decision.body()]

        with self.assertRaisesRegex(PhaseRestartError, "Phase history changed during generation read"):
            current_phase_generation(self.github, self.root, self.issue_number, self.verified)

        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(len(self.github.comments), 1)

    def test_competing_intent_publication_blocks_before_label_write(self):
        self.github.duplicate_next_intent = True
        with self.assertRaisesRegex(PhaseRestartError, "unique exact readback"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(len(self.github.comments), 2)

    def test_lost_label_response_after_apply_recovers_without_second_put(self):
        self.github.fail_label_after_apply = True
        result = self.run_restart()
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 2)
        replay = self.run_restart()
        self.assertEqual(replay["status"], "NOOP")
        self.assertEqual(replay["label_write_count"], 0)
        self.assertEqual(self.github.label_writes, 1)

    def test_lost_label_response_before_apply_is_never_retried(self):
        self.github.fail_label_before_apply = True
        with self.assertRaisesRegex(PhaseRestartError, "not repeated"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 1)
        with self.assertRaisesRegex(PhaseRestartError, "will not be retried"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 1)

    def test_lost_applied_post_response_recovers_by_exact_readback(self):
        self.github.fail_applied_post_after_apply = True
        result = self.run_restart()
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 2)

    def test_pending_intent_from_superseded_adc_blocks_new_generation(self):
        self.github.fail_label_before_apply = True
        with self.assertRaisesRegex(PhaseRestartError, "not repeated"):
            self.run_restart()

        old_verified = self.verified
        content = authorization_bytes(reason="Successor authorization after interrupted attempt")
        digest = hashlib.sha256(content).hexdigest()
        successor = VerifiedADC(
            ADC("puchinya/ai-agent-workflow", self.issue_number, content, digest, len(content), (),
                ("REQ-F01-031",)),
            ADCPointer(51, digest, len(content), "approved"),
        )
        self.verified = successor
        successor_binding = ExecutionBinding(
            self.binding.repository, self.binding.issue_number, 51, digest,
            self.binding.base_ref, self.binding.base_sha, self.binding.branch_ref,
            self.binding.work_directory, self.binding.initial_head_sha,
        )
        write_binding(execution_binding_path(self.root, self.issue_number), successor_binding)
        with patch("p_ases.phase_restart.verify_adc", return_value=successor):
            with self.assertRaisesRegex(PhaseRestartError, "prior-ADC"):
                restart_issue_phase(self.github, self.root, self.issue_number)
            with self.assertRaisesRegex(PhaseRestartError, "prior-ADC"):
                current_phase_generation(self.github, self.root, self.issue_number, successor)
        self.assertEqual(self.github.label_writes, 1)
        self.assertEqual(len(self.github.comments), 1)

    def test_prior_completed_restart_does_not_require_marker_in_later_adc(self):
        self.run_restart()
        content = b"# Later approved ADC without Phase restart authorization\n"
        digest = hashlib.sha256(content).hexdigest()
        successor = VerifiedADC(
            ADC("puchinya/ai-agent-workflow", self.issue_number, content, digest, len(content), (),
                ("REQ-F01-031",)),
            ADCPointer(51, digest, len(content), "approved"),
        )
        successor_binding = ExecutionBinding(
            self.binding.repository, self.binding.issue_number, 51, digest,
            self.binding.base_ref, self.binding.base_sha, self.binding.branch_ref,
            self.binding.work_directory, self.binding.initial_head_sha,
        )
        write_binding(execution_binding_path(self.root, self.issue_number), successor_binding)
        generation = current_phase_generation(self.github, self.root, self.issue_number, successor)
        self.assertIsNone(generation)

    def test_current_adc_without_marker_cannot_restart(self):
        content = b"# ADC without Phase restart authorization\n"
        digest = hashlib.sha256(content).hexdigest()
        successor = VerifiedADC(
            ADC("puchinya/ai-agent-workflow", self.issue_number, content, digest, len(content), (),
                ("REQ-F01-031",)),
            ADCPointer(51, digest, len(content), "approved"),
        )
        successor_binding = ExecutionBinding(
            self.binding.repository, self.binding.issue_number, 51, digest,
            self.binding.base_ref, self.binding.base_sha, self.binding.branch_ref,
            self.binding.work_directory, self.binding.initial_head_sha,
        )
        write_binding(execution_binding_path(self.root, self.issue_number), successor_binding)
        with patch("p_ases.phase_restart.verify_adc", return_value=successor):
            with self.assertRaisesRegex(PhaseRestartError, "exactly one authorization marker"):
                restart_issue_phase(self.github, self.root, self.issue_number)
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(self.github.comments, [])

    def test_issue_label_race_after_intent_blocks_before_label_put(self):
        self.github.race_on_third_issue_read = True
        with self.assertRaisesRegex(PhaseRestartError, "changed immediately before"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(len(self.github.comments), 1)

    def test_comment_tampering_or_partial_history_blocks_before_label_put(self):
        self.github.tamper_direct = True
        with self.assertRaises(PhaseRestartError):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(len(self.github.comments), 1)

    def test_incomplete_pagination_blocks_before_label_put(self):
        self.github.omit_second_history_snapshot = True
        with self.assertRaisesRegex(PhaseRestartError, "changed during direct/list/direct"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.assertEqual(len(self.github.comments), 1)

    def test_wrong_phase_kind_missing_binding_and_mismatched_issue_fail_closed(self):
        self.github.issue_row["labels"] = [{"name": "kind:single"}, {"name": "phase:requirements"}]
        with self.assertRaisesRegex(PhaseRestartError, "phase:execution"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.github.issue_row["labels"] = [{"name": "kind:parent"}, {"name": "phase:execution"}]
        with self.assertRaisesRegex(PhaseRestartError, "remove the contradicting"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.github.issue_row["sub_issues_summary"] = {"total": 2}
        with self.assertRaisesRegex(PhaseRestartError, "requires a single or child Issue"):
            self.run_restart()
        self.github.issue_row["sub_issues_summary"] = None
        with self.assertRaisesRegex(PhaseRestartError, "kind is undecided"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        self.github.issue_row["sub_issues_summary"] = {"total": 0}
        self.github.issue_row["labels"] = [{"name": "kind:single"}]
        with self.assertRaisesRegex(PhaseRestartError, "exactly one phase"):
            self.run_restart()
        self.assertEqual(self.github.label_writes, 0)
        with patch("p_ases.phase_restart.verify_adc", return_value=self.verified):
            with self.assertRaisesRegex(PhaseRestartError, "exact open non-PR Issue"):
                restart_issue_phase(self.github, self.root, 63)
        self.assertEqual(self.github.label_writes, 0)

    def test_binding_digest_and_generation_are_in_both_records(self):
        result = self.run_restart()
        intent, applied = self.github.comments
        intent_payload = json.loads(intent["body"].splitlines()[1])
        applied_payload = json.loads(applied["body"].splitlines()[1])
        self.assertEqual(intent_payload["binding_generation"], 1)
        self.assertEqual(intent_payload["binding_generation_id"], 50)
        self.assertEqual(intent_payload["binding_sha256"], binding_digest(self.binding))
        self.assertEqual(applied_payload["intent_comment_id"], result["intent_comment_id"])
        self.assertEqual(applied_payload["intent_sha256"], hashlib.sha256(intent["body"].encode()).hexdigest())
        self.assertEqual(applied_payload["labels_after"], intent_payload["labels_after"])

    def test_post_restart_v3_receipt_binds_applied_generation_binding_and_comment_cutoff(self):
        from types import SimpleNamespace

        self.run_restart()
        history = _read_history(self.github, self.issue_number)
        applied = next(row for row in history.restarts if row.schema == APPLIED_SCHEMA)
        generation = (applied.comment_id, applied.body_sha256)
        payload = self.phase_decision(v2_generation=generation).payload | {
            "schema": "PASES_PHASE_DECISION_V3",
            "binding_sha256": binding_digest(self.binding),
            "scope_record_sha256": "f" * 64,
        }
        decision = PhaseDecision(payload)
        created = self.github.create_issue_comment(self.issue_number, decision.body())
        history = _read_history(self.github, self.issue_number)
        subject = SimpleNamespace(
            repository=self.github.repo, issue_number=self.issue_number,
            labels=("kind:single",), issue=self.github.issue_row, branch_ref=self.binding.branch_ref,
            head_sha40=self.head, binding_sha256=binding_digest(self.binding),
            verified_adc=self.verified,
        )

        with (patch("p_ases.phase_restart.is_ancestor", return_value=True),
              patch("p_ases.phase_restart.verify_historical_phase_decision") as verify):
            reached = phase_restart._verified_phase_after_restart(
                self.github, subject, applied, history, self.root,
            )

        self.assertIs(reached, Phase.SPECIFICATION)
        child = {**self.github.issue_row, "labels": [],
                 "parent_issue_url": f"{self.github.issue_row['repository_url']}/issues/9"}
        with patch("p_ases.phase_restart.is_ancestor", return_value=True), \
                self.assertRaisesRegex(PhaseRestartError, "does not match the current Applied"):
            phase_restart._verified_phase_after_restart(
                self.github, SimpleNamespace(**{**vars(subject), "issue": child}), applied, history, self.root)
        verify.assert_called_once()
        self.assertEqual(verify.call_args.kwargs["comment_id"], created["id"])
        self.assertEqual(verify.call_args.kwargs["phase_generation"], generation)


if __name__ == "__main__":
    unittest.main()
