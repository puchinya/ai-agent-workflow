from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "runtime"), str(ROOT / "tools")]

import build_dist  # noqa: E402
import package_release  # noqa: E402
import validate_dist  # noqa: E402
from p_ases import __version__, cli  # noqa: E402
from p_ases.document_format import format_tree  # noqa: E402
from validate_pases_traceability import validate as validate_traceability  # noqa: E402

SKILLS = (
    "request-intake", "adc-authoring", "adc-registry", "issue-decomposition",
    "product-specification", "technical-design", "test-specification", "work-execution",
    "verification-evidence", "acceptance-validation", "contract-audit", "independent-review", "self-review",
    "user-review", "integration-validation", "delivery-control", "work-checkpoint",
)


def _workflow_steps(workflow: Path, job_name: str) -> str:
    lines = workflow.read_text(encoding="utf-8").splitlines()
    start = lines.index(f"  {job_name}:")
    end = next((index for index in range(start + 1, len(lines))
                if re.fullmatch(r"  [A-Za-z0-9_-]+:", lines[index])), len(lines))
    job_lines = lines[start:end]
    steps = next(index for index, line in enumerate(job_lines) if line == "    steps:")
    return "\n".join(job_lines[steps:])


def _release_gate_fixture(root: Path) -> None:
    (root / "docs/specs").mkdir(parents=True)
    (root / "docs/design").mkdir(parents=True)
    (root / "docs/testing").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "tools").mkdir()
    (root / "tests/evidence.py").write_text("# executable evidence\n", encoding="utf-8")
    (root / "tests/evidence_cli.py").write_text("# executable CLI evidence\n", encoding="utf-8")
    (root / "docs/specs/spec.md").write_text(
        """<!-- agent-doc-type: specification -->
<!-- agent-doc-schema: 2 -->
# Demo specification

## Purpose
## Scope
## Normative requirements
<a id="req-demo-001"></a>
### REQ-DEMO-001 Stable behavior
## Observable behavior
## Error and boundary behavior
## Security and privacy
""", encoding="utf-8")
    (root / "docs/design/design.md").write_text(
        """<!-- agent-doc-type: design -->
<!-- agent-doc-schema: 2 -->
# Demo design

## Context and goals
## Requirements traceability
<a id="des-demo-001"></a>
### DES-DEMO-001 Ownership decision
## Architecture
## Data flow and ownership
## Failure handling
## Alternatives considered
""", encoding="utf-8")
    (root / "docs/testing/oracle.md").write_text(
        """<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Demo tests

## Test purpose
## Test conditions and oracles
<a id="tst-demo-001"></a>
### TST-DEMO-001 Input boundary
Exercise a documented public command.
<a id="ora-demo-001"></a>
#### ORA-DEMO-001 Independent expected result
A boundary violation returns nonzero.
""", encoding="utf-8")
    (root / "docs/testing/traceability.md").write_text(
        """<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Traceability matrix

## Test purpose
## Test conditions and oracles

| REQ | DES | Oracle | Test | Evidence |
|---|---|---|---|---|
| [REQ-DEMO-001](../specs/spec.md#req-demo-001) | [DES-DEMO-001](../design/design.md#des-demo-001) | [ORA-DEMO-001](oracle.md#ora-demo-001) | [TST-DEMO-001](oracle.md#tst-demo-001) | [phase tests](../../tests/evidence.py), [CLI tests](../../tests/evidence_cli.py) |
""", encoding="utf-8")
    shutil.copyfile(ROOT / "tools/validate_pases_traceability.py",
                    root / "tools/validate_pases_traceability.py")
    format_tree(root, write=True)


class EntryDocumentTests(unittest.TestCase):
    """The entry documents describe current work and keep each shared rule in one place."""

    # The current runtime accepts only these numbers. Each Skill states this reason.
    FIXED = {"integration-validation": {"26", "27", "32"}, "delivery-control": {"57"}}
    FINISHED = {"26", "27", "28", "29", "30", "31", "32", "57", "63", "64", "71", "81", "82"}
    REASONS = {
        "integration-validation": (
            "The parent commands of the current runtime accept only the migration parent Issue #26",
            "Issue #26 is closed, so the steps below cannot pass now.",
            "The fixed numbers in this Skill stay until the runtime accepts other parents."),
        "delivery-control": (
            "Only for the repository `puchinya/ai-agent-workflow`, the runtime fixes it to #57.",
            "That number stays in this section until the runtime reads it from a setting."),
    }
    LINK = "../../standards/lifecycle.md"

    @staticmethod
    def skill_texts():
        """Yield the Skill name, its path, and its text for the sources and each package."""
        for base in (ROOT / "workflow", *(ROOT / "dist" / host for host in build_dist.HOSTS)):
            for skill in SKILLS:
                path = base / "skills" / skill / "SKILL.md"
                yield skill, path, path.read_text(encoding="utf-8")

    @staticmethod
    def adapter_texts():
        for host in build_dist.HOSTS:
            for path in (ROOT / "adapters" / host / "README.md", ROOT / "dist" / host / "README.md"):
                yield host, path, path.read_text(encoding="utf-8")

    def test_entry_documents_name_no_finished_issue(self):
        texts = [(skill, path, text) for skill, path, text in self.skill_texts()]
        texts += [("", path, text) for _, path, text in self.adapter_texts()]
        texts += [("", path, path.read_text(encoding="utf-8"))
                  for path in (ROOT / "README.md", ROOT / "README.ja.md",
                               ROOT / "workflow/standards/lifecycle.md",
                               *(ROOT / "dist" / host / "standards/lifecycle.md" for host in build_dist.HOSTS))]
        for skill, path, text in texts:
            allowed = self.FIXED.get(skill, set())
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                named = set(re.findall(r"#(\d+)\b", text))
                named |= set(re.findall(r"/(?:issues|pull)/(\d+)", text))
                named |= set(re.findall(r"(?i)\b(?:issue|pr|pull request|adc|comment)s?[ -](\d+)\b", text))
                self.assertEqual(named, allowed)
                commands = re.findall(r"python -m p_ases[^\n`]*", text)
                numbers = {number for command in commands for number in re.findall(r"(?<=\s)\d+\b", command)}
                self.assertLessEqual(numbers & self.FINISHED, allowed)
                self.assertNotRegex(text, r"(?i)migration status|移行状況")
                for reason in self.REASONS.get(skill, ()):
                    self.assertIn(reason, text)

    def test_the_record_of_retired_procedures_is_not_normative(self):
        text = (ROOT / "docs/status/retired-issue-procedures.md").read_text(encoding="utf-8")
        self.assertIn("It is not normative, and no step in it may be repeated.", text)
        # The commit that holds the full text. CI may have no history to look it up.
        self.assertIn("The full text is in commit `36c544628e5e79fe7a32a4f09c68240c835ffdae`.", text)
        for issue in ("#26", "#63", "#71", "#81"):
            self.assertIn(f"| {issue}", text)

    def test_no_long_paragraph_occurs_in_two_documents(self):
        paths = [ROOT / "workflow/skills" / skill / "SKILL.md" for skill in SKILLS]
        paths += [ROOT / "adapters" / host / "README.md" for host in build_dist.HOSTS]
        paths += sorted((ROOT / "workflow/standards").rglob("*.md"))
        seen: list[tuple[Path, str, set[tuple[str, ...]]]] = []
        for path in paths:
            for paragraph in re.split(r"\n+", path.read_text(encoding="utf-8")):
                plain = re.sub(r"^(?:[-*]|\d+\.)\s+", "", " ".join(paragraph.split()))
                if len(plain) < 200:
                    continue
                words = re.findall(r"[a-z0-9_]+", plain.lower())
                runs = {tuple(words[index:index + 4]) for index in range(len(words) - 3)}
                for other, known_plain, known in seen:
                    if other == path:
                        continue
                    with self.subTest(path=path.relative_to(ROOT).as_posix(),
                                      other=other.relative_to(ROOT).as_posix(), text=plain[:60]):
                        self.assertNotEqual(plain, known_plain)
                        # Short pointers to a source are alike. The two hook paragraphs describe different hosts.
                        hooks = "This package contains `hooks/hooks.json`"
                        if min(len(plain), len(known_plain)) >= 400 and not (
                                plain.startswith(hooks) and known_plain.startswith(hooks)):
                            share = len(runs & known) / min(len(runs), len(known))
                            self.assertLess(share, 0.7, known_plain[:60])
                seen.append((path, plain, runs))

    def test_skills_and_adapters_reach_the_lifecycle_standard(self):
        linked = {"acceptance-validation", "contract-audit", "delivery-control", "independent-review",
                  "integration-validation", "issue-decomposition", "user-review", "verification-evidence",
                  "self-review", "work-checkpoint", "work-execution"}
        source = (ROOT / "workflow/standards/lifecycle.md").read_bytes()
        for skill, path, text in self.skill_texts():
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertEqual(f"]({self.LINK})" in text, skill in linked)
                if "## Lifecycle handoff\n" in text:
                    self.assertIn(skill, linked)
                    handoff = text.split("## Lifecycle handoff\n", 1)[1].split("\n## ", 1)[0]
                    self.assertIn(f"]({self.LINK})", handoff)
                self.assertEqual((path.parent / self.LINK).resolve().read_bytes(), source)
        for host, path, text in self.adapter_texts():
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                for name in re.findall(r"`((?:standards|skills)/[^`]+\.md)`", text):
                    self.assertTrue((ROOT / "dist" / host / name).is_file(), name)
                for name in ("standards/lifecycle.md", "skills/delivery-control/SKILL.md",
                             "skills/independent-review/SKILL.md", "skills/user-review/SKILL.md"):
                    self.assertIn(f"`{name}`", text)

    def assert_rules(self, path, rules):
        text = (ROOT / path).read_text(encoding="utf-8")
        for rule in rules:
            with self.subTest(path=path, rule=rule):
                self.assertIn(rule, text)

    def test_the_lifecycle_standard_keeps_the_strict_rules(self):
        self.assert_rules("workflow/standards/lifecycle.md", (
            # Order
            "The host runs one sequence:",
            "CLI commands are one-shot mutations and readbacks. Skills and host guides own the orchestration.",
            "1. Approved ADC, with a Phase restart or rebaseline only when the ADC authorizes it.",
            "2. Exact frozen Binding.",
            "3. Specification, design, and Test Oracle artifacts with their receipts, then `ready`.",
            "4. `execution` and the implementation.",
            "5. Current Verification, Acceptance, Self-Audit, Required CI, and a current native Independent Review.",
            "6. `verification` and Review Readiness.",
            "7. `user-review start`.",
            # Corrections
            "Fix review findings while the phase is `execution`. The same child reviews every changed HEAD.",
            "Advance to `verification` only after the complete current set of evidence is PASS.",
            "It stops as `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`.",
            "the only ordinary correction that returns to `execution` is `issue verification-rework`",
            "a review with the verdict `FAIL` and an unresolved category-A finding",
            "for the exact current HEAD. It must run before any edit or push.",
            "are separate routes. Each needs its own authorization.",
            "at most three corrections for each approved ADC generation",
            "It rejects an absent or mismatched Binding, PR, ADC, or Phase generation, an earlier User Review "
            "session, an attention state, and an unchanged HEAD. It never edits earlier receipts.",
            "Supply the canonical frozen Verification Plan with `--plan`. The failing result must match the "
            "repository, approved ADC comment and digest, Issue, PR, Plan SHA, and current HEAD.",
            "A pending Intent blocks the ordinary phase advance until its Applied record is proven.",
            "needs a new descendant commit", "never inherit an earlier PASS",
            "only an authenticated `CHANGES_REQUESTED` decision may authorize edits in the approved scope",
            "`USER_REVIEW_REWORK` in `solo_owner` mode, or, in `external_reviewer` mode, a formal review or an exact "
            "`P-ASES-DECISION` comment of an eligible reviewer for the current HEAD.",
            "`issue advance` never goes back from `verification` to `execution`.",
            # Readiness and the session
            "Readiness cannot newly PASS outside `verification` or while any `attention:*` label is present.",
            "Clear attention only through the existing attention workflow.",
            "only reproduce the exact subject and Readiness SHA that the immutable session already holds",
            "checks the kind, phase, and attention before it writes a session or feedback snapshot, and reads "
            "them again before its label update",
            "confirm the complete intended label set by readback and do not repeat a confirmed write",
            "`start` may create one session. In `user-review`, only a matching existing session may resume.",
            "`sync` preserves its `started_at`", "A missing or mismatched session blocks without an overwrite.",
            "`PENDING` (exit code 2) is ordinary waiting.",
            "only after you read back the session, the complete feedback snapshot, and `phase:user-review`. "
            "This does not record approval.",
            # Execution identity
            "`context show` reports the identity of the work.",
            "An ordinary Issue has an ExecutionBinding, and a review names it as `execution-binding:<digest>`.",
            "A review names it as `execution-epoch:<digest>`.",
            "use only that active epoch, its verified attachment, and the Phase receipts of that generation",
            "Do not run `work base`, `work branch`, `work bind`, or `work recover` to create or rebuild this identity.",
            "Readiness and delivery verify it", "their evidence cannot produce PASS",
            # Live Admin commands
            "Run them only from an owner-controlled local interactive terminal",
            "Hosted, cloud, CI, SSH, remote, noninteractive, and unconfirmed contexts stop before any write.",
            "`isolated-gh-device` with a fresh private `GH_CONFIG_DIR` of mode 0700",
            "removes the ambient GitHub token variables", "Do not use another credential route.",
            "Stop before you plan, apply, create a Setup PR, or record Activation",
            "never proof that protection is absent", "not a cryptographic proof of the host",
            "Ruleset apply, Setup PR merge, Activation, and Issue close need separate authorizations.",
            "needs the approval of a User Review whose request named this merge, or its own approval.",
            # Guard
            "`python -m p_ases project guard install --root .` adds two Git hooks that stop a commit or push with a "
            "path outside the approved edit scope.",
            "`project guard status` shows the state, and `project guard uninstall` removes only P-ASES hooks.",
            "Run it only when the user agreed.", "Do not use `--no-verify`."))

    def test_the_skills_keep_the_rework_and_handoff_rules(self):
        self.assert_rules("workflow/skills/user-review/SKILL.md", (
            "In `solo_owner` mode on standard Codex and Claude Code, in-scope rework after User Review",
            "Create one read-only exact plan from the immutable session, PASS Readiness",
            "only from owner-authored feedback created or last edited after the immutable session began",
            "If no such target remains, block",
            "Only after direct approval of that exact plan in this conversation, run "
            "`delivery owner-authorize-commit` once, with `--from-records`; it records V5 `CHANGES_REQUESTED`, never an approval.",
            "Name the feedback that the rework covers in the user's language, and then ask with the unchanged "
            "`approval_question` or, without the dialog, with `presentation`.",
            "Then run `python -m p_ases user-review sync ISSUE auto --rework-plan REWORK_PLAN_PATH --repo OWNER/REPO "
            "--root .` with the same plan, or `status` in place of `sync`.",
            "Only exact evidence may return the Issue from `user-review` to `execution`.",
            "The runtime must re-read complete carrier history, feedback, unresolved threads, ADC, PR, Readiness, "
            "and Phase.",
            "`--new-scope`, changed feedback, unresolved threads, stale subjects, or incomplete reads block.",
            "Rework does not authorize merge or future approvals.",
            "Edit and push only after the `phase:execution` readback, then run every gate again at the new HEAD."))
        self.assert_rules("workflow/skills/delivery-control/SKILL.md", (
            "P-ASES does not merge an ordinary PR that uses `Refs #N`",
            "leave the Issue open and do not repeat the write",
            "An approval of an older SHA does not transfer.",
            "Use the same operation files that you used to make the plan."))
        self.assert_rules("adapters/antigravity/README.md", (
            "The owner authorization route is specified for standard Codex and Claude Code only. Make ADC approval, "
            "User Review, and PR merge decisions from one of those hosts, not from Antigravity.",
            "Use a standard Codex or Claude Code session for it."))
        for skill in ("contract-audit", "delivery-control", "independent-review", "issue-decomposition",
                      "user-review", "work-checkpoint", "work-execution"):
            self.assert_rules(f"workflow/skills/{skill}/SKILL.md", (
                "fixed while the phase is `execution`, and the same child reviews every changed HEAD.",))

    def test_both_readmes_state_the_limits_without_a_ruleset(self):
        expected = {
            "README.md": ("### GitHub Rulesets are optional\n",
                          "needs administrator permission, so P-ASES does not require one in `solo_owner` review mode",
                          "before an ordinary merge in this mode",
                          "the approved ADC scope, Verification, Acceptance, required CI, and Independent Review",
                          "the final User Review decision, whose request names the merge of that PR",
                          "The `external_reviewer` mode is the default. It needs readable branch protection",
                          "it blocks without them",
                          "An exception merge needs its own decision by the owner and does not claim that these "
                          "checks passed.",
                          "P-ASES cannot stop a push or merge that does not go through it",
                          "a merge in the GitHub web interface or a direct push to `main`",
                          "It also follows the branch rules that GitHub reports.",
                          "Only Consumer Activation sets up Rulesets."),
            "README.ja.md": ("### GitHub Rulesetは任意\n",
                             "管理者権限が必要なため、P-ASESはレビュー方式が`solo_owner`の場合にRulesetを必須としていません",
                             "通常のマージの前に、次を同じPR HEADについて確認します",
                             "承認済みADCの範囲、Verification、Acceptance、必須CI、独立レビュー",
                             "User Reviewの最終判断（承認の依頼に、そのPRのマージを明記します）",
                             "既定のレビュー方式は`external_reviewer`です。",
                             "ブランチ保護を読み取れることが必要で、なければ停止します",
                             "例外としてのマージには所有者の個別の判断が必要で、上の確認に合格したとは扱いません",
                             "P-ASESを通さないpushやマージは止められません",
                             "GitHubの画面からのマージや`main`への直接のpush",
                             "このマージは、GitHubが示すブランチの規則にも従います。",
                             "Rulesetの設定は、Consumer Activationだけが行います。"),
        }
        self.assertEqual(len({len(sentences) for sentences in expected.values()}), 1)
        for name, sentences in expected.items():
            text = (ROOT / name).read_text(encoding="utf-8")
            section = text.split(sentences[0], 1)[1].split("\n## ", 1)[0] if sentences[0] in text else ""
            for sentence in sentences[1:]:
                with self.subTest(file=name, sentence=sentence):
                    self.assertIn(sentence, section)


class DistributionMigrationTests(unittest.TestCase):
    def test_delivery_skill_validator_accepts_admin_activation_continuations(self):
        accepted = validate_dist.validate_skill_commands(
            "`python -m p_ases delivery consumer-activation-admin-apply --plan plan.json "
            "--owner-decision-comment-id 122 --approval-comment-id 123`",
            "fixture/SKILL.md",
        )
        accepted_restart = validate_dist.validate_skill_commands(
            "`python -m p_ases issue phase-restart 72 --repo OWNER/REPO --root WORKTREE`",
            "fixture/SKILL.md",
        )
        rejected = validate_dist.validate_skill_commands(
            "`python -m p_ases delivery consumer-activation-admin-unknown`",
            "fixture/SKILL.md",
        )
        self.assertEqual(accepted, [])
        self.assertEqual(accepted_restart, [])
        self.assertEqual(len(rejected), 1)

    def test_source_and_packages_state_the_comment_and_matrix_rules(self):
        reason = "`Cannot be fixed in this work: `"
        comments = ("Finish every report on the pull request and the Issue before",
                    "After `user-review start` and until the merge, do not edit or delete an existing comment "
                    "on the pull request or the Issue.")
        rules = {
            "skills/user-review/SKILL.md": comments, "skills/delivery-control/SKILL.md": (
                *comments, "check that no fixable problem is left", reason),
            "skills/independent-review/SKILL.md": (
                "finish that comment before `user-review start`", comments[1],
                "fixes every finding that the work can fix, of any severity", reason),
            "skills/work-execution/SKILL.md": (
                "Fix every problem that you notice during the work in the same work",
                "Fix every finding that this work can fix, of any severity"),
            "skills/self-review/SKILL.md": ("Fix each one that the work can fix, of any severity, before the handoff",),
            "skills/contract-audit/SKILL.md": ("only with a reason why the work cannot fix it",),
            "skills/adc-authoring/SKILL.md": ("name `docs/testing/traceability.md` in the Testing entry",
                                              "also when the work does not edit that file"),
            "templates/adc-template.md": ("- Testing: <create/update docs/testing/<file>.md>, docs/testing/traceability.md",
                                          "also when the work does not edit that file"),
        }
        for relative, expected in rules.items():
            source = (ROOT / "workflow" / relative).read_text(encoding="utf-8")
            for text in expected:
                self.assertIn(text, source, relative)
            for host in build_dist.HOSTS:
                copies = [path for path in (ROOT / "dist" / host).rglob(Path(relative).name)
                          if path.as_posix().endswith(relative)]
                self.assertEqual(1, len(copies), (host, relative))
                packaged = copies[0].read_text(encoding="utf-8")
                for text in expected:
                    self.assertIn(text, packaged, (host, relative))

    def test_source_and_packages_state_the_test_map_rules(self):
        rules = {
            "skills/verification-evidence/SKILL.md": (
                "freeze it as the source kind `test_map`", "Do not run the tests again for each requirement",
                "Plan every test item that the matrix links to each requirement"),
            "skills/test-specification/SKILL.md": ("Do not add a new item to `migrating`",),
            "skills/independent-review/SKILL.md": ("checks that the mapped tests check the Oracle",
                                                   "each removed or replaced test name, and a deleted map",
                                                   "each changed link between a requirement and its test items"),
            "standards/test-specification.md": ("Only items that are older than the file can be `migrating`",),
        }
        for relative, expected in rules.items():
            for path in (ROOT / "workflow" / relative, *(ROOT / "dist" / host / relative for host in build_dist.HOSTS)):
                for text in expected:
                    self.assertIn(text, path.read_text(encoding="utf-8"), path.relative_to(ROOT).as_posix())

    def test_no_skill_limits_the_fixes_to_blocking_findings(self):
        old_rule = r"blocking [^.;|]{0,60}findings? (is|are) fixed|fix(es)? (for |the |all )?blocking|別issueに戻す"
        for folder in ("workflow", *(f"dist/{host}" for host in build_dist.HOSTS)):
            files = sorted((ROOT / folder).rglob("skills/*/SKILL.md"))
            self.assertEqual(len(SKILLS), len(files), folder)
            for path in files:
                with self.subTest(path=path.relative_to(ROOT).as_posix()):
                    self.assertNotRegex(path.read_text(encoding="utf-8").lower(), old_rule)
        for source, copied in (
                *((f"adapters/{name}/README.md", f"dist/{name}/README.md") for name in build_dist.HOSTS),
                *(("workflow/templates/chat-project-instructions-template.md", path.relative_to(ROOT).as_posix())
                  for path in sorted((ROOT / "dist").rglob("chat-project-instructions-template.md")))):
            for relative in (source, copied):
                text = (ROOT / relative).read_text(encoding="utf-8")
                self.assertNotRegex(text.lower(), old_rule, relative)
                self.assertRegex(text, "Fix every Independent Review finding that the work can fix"
                                       "|直せる指摘は、重大度にかかわらずUser Reviewの前に直す", relative)
        for relative in ("README.md", "README.ja.md", "docs/specs/workflow-spec.md", "docs/design/workflow-design.md",
                         "docs/testing/pases-lifecycle-tests.md"):
            self.assertNotRegex((ROOT / relative).read_text(encoding="utf-8").lower(), old_rule, relative)
        for relative, text in (
                ("README.md", "every finding that the work can fix is fixed before User Review"),
                ("README.ja.md", "この作業で直せる指摘は、重大度にかかわらずUser Reviewの前に直します")):
            self.assertIn(text, (ROOT / relative).read_text(encoding="utf-8"), relative)

    def test_no_text_asks_for_a_new_reviewer_for_each_head(self):
        old_rule = (r"fresh (host-native |native )?(child|subagent|reviewer)|(new|another|newly spawned) child( review)?[.;,)]"
                    r"|same-(agent|context) second prompt|freshな子エージェント")
        texts = [ROOT / name for name in (
            "README.md", "README.ja.md", "docs/specs/workflow-spec.md", "docs/specs/runtime-spec.md",
            "docs/design/workflow-design.md", "docs/design/runtime-design.md", "docs/testing/pases-lifecycle-tests.md")]
        for folder in ("workflow", *(f"dist/{host}" for host in build_dist.HOSTS)):
            skills = {path.parent.name: path for path in (ROOT / folder).rglob("skills/*/SKILL.md")}
            self.assertEqual(set(SKILLS), set(skills), folder)
            texts.extend(skills.values())
            for name, expected in {
                    "independent-review": (
                        "Use one reviewer for the whole Issue.", "let the same child review every later HEAD",
                        "Start a new child only when the same child cannot continue",
                        "Give the new child the earlier findings", "reads the complete source diff of the new HEAD again"),
                    "work-execution": ("push a new HEAD, then let the same child review it",),
                    "integration-validation": ("at a new HEAD that the same child reviews",),
                    **{name: ("the same child reviews every changed HEAD",) for name in (
                        "contract-audit", "delivery-control", "issue-decomposition", "user-review", "work-checkpoint")},
            }.items():
                for text in expected:
                    self.assertIn(text, skills[name].read_text(encoding="utf-8"), (folder, name))
        for folder in ("adapters", "dist"):
            for host in build_dist.HOSTS:
                texts.append(ROOT / folder / host / "README.md")
                self.assertIn("the same child reviews each changed HEAD", texts[-1].read_text(encoding="utf-8"))
        for path in texts:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                self.assertNotRegex(line, old_rule, f"{path.relative_to(ROOT)}:{number}")
        for name, text in (("README.md", "a review of that HEAD by the same native child"),
                           ("README.ja.md", "同じ子エージェントが新しいHEADを独立レビューします")):
            self.assertIn(text, (ROOT / name).read_text(encoding="utf-8"))

    def test_no_text_asks_for_a_second_approval_of_the_reviewed_merge(self):
        old = ("is separate from User Review and cannot", "User Review does not grant merge authority",
               "keeps merge permission separate", "User Review is not merge authorization",
               "the separate `PR_MERGE` authorization remain", "separately authorized merge",
               "Keep this approval separate from `PR_MERGE`")
        paths = [ROOT / "README.md", *(ROOT / "docs" / "specs").glob("*.md"), *(ROOT / "docs" / "design").glob("*.md"),
                 *(ROOT / "workflow").rglob("*.md"), *(ROOT / "adapters").rglob("*.md"), *(ROOT / "dist").rglob("*.md")]
        for path in paths:
            text = path.read_text(encoding="utf-8")
            for words in old:
                with self.subTest(path=path.relative_to(ROOT).as_posix(), words=words):
                    self.assertNotIn(words, text)
        skill = (ROOT / "workflow" / "skills" / "delivery-control" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("asks in any words to wait or to stop after an approval, do not merge", skill)

    def test_no_skill_example_asks_for_a_copied_identifier(self):
        from p_ases import record_refs

        for base in (ROOT / "workflow", *(ROOT / "dist" / host for host in build_dist.HOSTS)):
            paths = sorted(base.rglob("skills/*/SKILL.md"))
            self.assertEqual(17, len(paths))
            text = "\n".join(path.read_text(encoding="utf-8") for path in paths)
            # A command can also stand inside a paragraph.
            examples = re.findall(r"(?:^|`)python -m p_ases ([^`\n]+)", text, re.MULTILINE)
            with self.subTest(base=base):
                self.assertNotRegex("\n".join(examples), r"HEAD40|SHA40|--phase-evidence-comment-id (?!auto)")
                self.assertNotRegex(text, r"--session\b|--feedback-snapshot\b|[Ss]upply all final gate|calculate the SHA")
                # The integration of a parent Issue is the only step that still passes returned comment IDs.
                self.assertEqual(["integration-validation"], [
                    path.parent.name for path in paths if "returned comment ID" in path.read_text(encoding="utf-8")])
                seen = set()
                for words in map(str.split, examples):
                    if tuple(words[:2]) in record_refs.RUNS:
                        seen.add(tuple(words[:2]))
                        self.assertEqual(len(record_refs.RUNS[tuple(words[:2])]), words.count("auto"), words)
                    if words[1] in {"owner-authorize-plan", "owner-authorize-commit"} and "RULESET_PLAN_APPLY" not in words:
                        self.assertIn("--from-records", words)
                self.assertEqual(set(record_refs.RUNS) - {("verification", "published")}, seen)
                standard = (base / "standards/lifecycle.md").read_text(encoding="utf-8")
                self.assertIn("The digest that a reviewer reported is the exception", standard)
                self.assertIn("`new_approval_required`", standard)
                self.assertIn("by hand unless this step asks for it", standard)

    def test_the_skills_use_the_run_and_the_plan_form_in_place_of_scripts(self):
        for base in (ROOT / "workflow", *(ROOT / "dist" / host for host in build_dist.HOSTS)):
            texts = {path.parent.name: path.read_text(encoding="utf-8") for path in base.rglob("skills/*/SKILL.md")}
            with self.subTest(base=base):
                for skill in ("verification-evidence", "acceptance-validation", "contract-audit", "delivery-control",
                              "work-execution", "independent-review"):
                    self.assertIn("`delivery run`", texts[skill], skill)
                self.assertIn("python -m p_ases verification plan-form 123", texts["verification-evidence"])
                self.assertIn("python -m p_ases delivery run 123 --dry-run", texts["delivery-control"])
                self.assertIn("only after you checked that no fixable problem is left", texts["delivery-control"])
                standard = (base / "standards/lifecycle.md").read_text(encoding="utf-8")
                self.assertIn("It does not review, approve, start User Review, or merge.", standard)
                # An example must be a command line that the parser accepts.
                for text in texts.values():
                    for words in re.findall(r"^python -m p_ases ((?:delivery run|verification plan-form) .+)$", text, re.M):
                        line = words.replace("TYPE", "feature_e2e").replace("DIGEST", "0" * 64)
                        cli._parser().parse_args(shlex.split(line))

    def test_the_skills_start_the_checks_of_one_head_together(self):
        for folder in ("workflow", *(f"dist/{host}" for host in build_dist.HOSTS)):
            texts = {path.parent.name: path.read_text(encoding="utf-8") for path in (ROOT / folder).rglob("skills/*/SKILL.md")}
            standard, = (ROOT / folder).rglob("standards/lifecycle.md")
            for name, text, expected in (
                    ("lifecycle", standard.read_text(encoding="utf-8"), (
                        "## Checks of one HEAD", "do not wait for each other", "A check without a result is `not finished`.",
                        "A review that is `PASS` first opens nothing.", "correct everything in one new HEAD",
                        "No earlier result counts for it.", "Run each test once for each HEAD and environment.",
                        "Start the complete test suite once and not twice at the same time")),
                    ("independent-review", texts["independent-review"], (
                        "It does not wait for CI or the local verification", "Do not run them again. Read the record",
                        "A missing record, a record of another HEAD, or a record with a failure is no reason for a `PASS`.",
                        "Run a check only to reproduce a finding, to try a variant or an input of your own",
                        "Write the reason for a repeated test.", "Do not run the check in its place",
                        "check the HEAD of the check run", "Name a log or a note as the evidence of a variant",
                        "which checks you ran and which records you only read")),
                    ("work-execution", texts["work-execution"], (
                        "Start the local verification and `independent-review` while CI runs",
                        "Collect the results of CI and the local verification too before you correct anything, unless",
                        "Before the push, compare the final diff with the contract", "Run only the tests of the change.")),
                    ("contract-audit", texts["contract-audit"], (
                        "Do not let the Independent Review wait for this record",)),
                    ("self-review", texts["self-review"], ("The Independent Review does not wait for them",)),
                    ("verification-evidence", texts["verification-evidence"], ("name them in `--check-tests`",))):
                for part in expected:
                    self.assertIn(part, text, f"{folder}: {name}")

    def test_the_reviewer_writes_and_publishes_its_own_output(self):
        for folder in ("workflow", *(f"dist/{host}" for host in build_dist.HOSTS)):
            path, = (ROOT / folder).rglob("skills/independent-review/SKILL.md")
            text = path.read_text(encoding="utf-8")
            for expected in (
                    "writes the raw result into a file itself", "publishes it with `audit review-publish`",
                    "reports the SHA-256 digest of the file",
                    "The implementation agent does not write, copy, or correct the result.",
                    "get the unchanged file from the child; do not calculate a new digest",
                    "does not show who wrote the result", "audit review-form 123", "--output-sha256 DIGEST",
                    "The child publishes this result, but the host does not record it", "the record then says `NOT_PUBLISHED`"):
                self.assertIn(expected, text, folder)
            path, = (ROOT / folder).rglob("skills/contract-audit/SKILL.md")
            self.assertIn("with the digest that the child reported", path.read_text(encoding="utf-8"), folder)

    def test_the_documents_name_the_current_number_of_skills(self):
        self.assertEqual(17, len(SKILLS))
        for relative, text in (
                ("README.md", "It includes 17 portable Skills"), ("README.md", "The canonical [17 Skills]"),
                ("docs/specs/workflow-spec.md", "exactly 17 canonical Skills"),
                ("docs/specs/distribution-spec.md", "the exact 17 canonical directories"),
                ("docs/design/workflow-design.md", "| Seventeen host-portable Skills |")):
            self.assertIn(text, (ROOT / relative).read_text(encoding="utf-8"), relative)

    def test_canonical_and_all_three_host_skill_and_runtime_sets_are_exact(self):
        self.assertEqual(tuple(build_dist.EXPECTED_SKILLS), SKILLS)
        self.assertEqual({path.name for path in (ROOT / "workflow/skills").iterdir() if path.is_dir()}, set(SKILLS))
        expected = build_dist.expected_files()
        canonical_runtime = {path.name for path in (ROOT / "runtime/p_ases").glob("*.py")}
        for host in build_dist.HOSTS:
            with self.subTest(host=host):
                prefix = f"dist/{host}/"
                skills = {path.name for path in (ROOT / prefix / "skills").iterdir() if path.is_dir()}
                runtime = {path.removeprefix(prefix + "runtime/p_ases/")
                           for path in expected if path.startswith(prefix + "runtime/p_ases/")}
                self.assertEqual(skills, set(SKILLS))
                self.assertEqual(runtime, canonical_runtime)
                self.assertFalse(any(path.startswith(prefix + "runtime/agent_workflow/") for path in expected))
                self.assertIn(prefix + "runtime/p_ases/cli.py", expected)
        self.assertEqual(build_dist.check(expected), [])
        self.assertEqual(validate_dist.validate(), [])

    def test_generated_manifests_are_versioned_and_host_specific(self):
        files = build_dist.expected_files()
        self.assertEqual(__version__, "0.8.0")
        openai = json.loads(files["dist/openai/plugin.json"])
        claude = json.loads(files["dist/claude/.claude-plugin/plugin.json"])
        antigravity = json.loads(files["dist/antigravity/plugin.json"])
        self.assertEqual((openai["name"], claude["name"], antigravity["name"]), ("p-ases",) * 3)
        self.assertEqual((openai["version"], claude["version"]), (__version__, __version__))
        self.assertNotIn("version", antigravity)
        self.assertEqual(json.loads(files[".agents/plugins/marketplace.json"])["plugins"][0]["source"],
                         {"source": "local", "path": "./dist/openai"})
        self.assertEqual(json.loads(files[".claude-plugin/marketplace.json"])["plugins"][0]["source"],
                         "./dist/claude")
        self.assertEqual(openai, json.loads(files["dist/openai/plugin.json"]))
        self.assertNotEqual(openai, antigravity)
        self.assertEqual(json.loads(files["dist/antigravity/plugin.json"])["name"], "p-ases")

    def test_check_detects_edited_missing_and_extra_files_without_repair(self):
        target = ROOT / "dist/openai/README.md"
        original = target.read_bytes()
        extra = ROOT / "dist/openai/extra-unexpected.txt"
        try:
            edited = original + b"edited\n"
            target.write_bytes(edited)
            self.assertTrue(any("generated file drift" in item for item in build_dist.check(build_dist.expected_files())))
            self.assertEqual(target.read_bytes(), edited)
            target.write_bytes(original)

            target.unlink()
            self.assertTrue(any("missing generated file" in item for item in build_dist.check(build_dist.expected_files())))
            self.assertFalse(target.exists())
            target.write_bytes(original)

            extra.write_text("unexpected", encoding="utf-8")
            self.assertTrue(any("extra generated file" in item for item in build_dist.check(build_dist.expected_files())))
            self.assertTrue(extra.exists())
        finally:
            target.write_bytes(original)
            extra.unlink(missing_ok=True)

    def test_validator_rejects_retired_runtime_and_extra_skill_directory(self):
        extra_skill = ROOT / "dist/openai/skills/legacy-skill"
        old_runtime = ROOT / "dist/openai/runtime/agent_workflow"
        try:
            extra_skill.mkdir(parents=True)
            (extra_skill / "SKILL.md").write_text("legacy", encoding="utf-8")
            old_runtime.mkdir(parents=True)
            (old_runtime / "__init__.py").write_text("", encoding="utf-8")
            errors = validate_dist.validate()
            self.assertTrue(any("directory set must exactly match" in item for item in errors), errors)
            self.assertTrue(any("retired runtime package is forbidden" in item for item in errors), errors)
        finally:
            import shutil
            shutil.rmtree(extra_skill, ignore_errors=True)
            shutil.rmtree(old_runtime, ignore_errors=True)

    def test_the_approval_hooks_are_exact_for_each_host(self):
        files = build_dist.expected_files()
        self.assertNotIn("dist/antigravity/hooks/hooks.json", files)
        for host, variable in (("claude", "CLAUDE_PLUGIN_ROOT"), ("openai", "PLUGIN_ROOT")):
            path = ROOT / f"dist/{host}/hooks/hooks.json"
            self.assertEqual(files[f"dist/{host}/hooks/hooks.json"], path.read_bytes())
            hooks = json.loads(path.read_text(encoding="utf-8"))
            dialog = {"PreToolUse", "PostToolUse"} if host == "claude" else set()
            self.assertEqual({"Stop", "UserPromptSubmit"} | dialog, set(hooks["hooks"]))
            for name, (entry,) in hooks["hooks"].items():
                self.assertEqual("AskUserQuestion" if name in dialog else None, entry.get("matcher"))
            command = hooks["hooks"]["Stop"][0]["hooks"][0]["command"]
            self.assertTrue(command.endswith(f'"${{{variable}}}/runtime"' + (" dialog" if dialog else "")))
            # The command starts the packaged module with no other import path.
            program, *arguments = shlex.split(command)
            self.assertEqual("python3", program)
            with tempfile.TemporaryDirectory() as temporary:
                # A copy keeps the bytecode cache out of the generated tree.
                packaged = str(Path(temporary) / "runtime")
                arguments[arguments.index(f"${{{variable}}}/runtime")] = packaged
                shutil.copytree(ROOT / "dist" / host / "runtime", packaged)
                result = subprocess.run([sys.executable, *arguments], cwd=temporary, input=b"[]",
                                        capture_output=True, check=False)
            self.assertEqual((1, b""), (result.returncode, result.stdout))
            self.assertIn(b"was not recorded", result.stderr)

    def test_the_validator_rejects_every_other_hook_definition(self):
        original = (ROOT / "dist/claude/hooks/hooks.json").read_bytes()

        def changed(edit):
            value = json.loads(original)
            edit(value["hooks"])
            return json.dumps(value)

        def command(hooks, **values):
            hooks["Stop"][0]["hooks"][0].update(values)

        variants = {
            "damaged": "{",
            "additional event": changed(lambda hooks: hooks.update(SessionStart=hooks["Stop"])),
            "missing dialog": changed(lambda hooks: hooks.pop("PostToolUse")),
            "every tool": changed(lambda hooks: hooks["PreToolUse"][0].pop("matcher")),
            "no dialog argument": original.decode().replace(" dialog", ""),
            "missing event": changed(lambda hooks: hooks.pop("Stop")),
            "other command": changed(lambda hooks: command(hooks, command="python3 other.py")),
            "other type": changed(lambda hooks: command(hooks, type="prompt")),
            "additional field": changed(lambda hooks: command(hooks, **{"async": True})),
            "foreign variable": original.decode().replace("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT"),
        }
        with tempfile.TemporaryDirectory() as temporary, patch.object(validate_dist, "ROOT", Path(temporary)):
            root = Path(temporary) / "dist/claude"
            (root / "hooks").mkdir(parents=True)
            (root / "runtime/p_ases").mkdir(parents=True)
            module = root / "runtime/p_ases/approval_order.py"
            module.write_text("", encoding="utf-8")
            target = root / "hooks/hooks.json"

            def errors():
                found: list[str] = []
                validate_dist._validate_hooks("claude", found)
                return found

            target.write_bytes(original)
            self.assertEqual([], errors())
            for name, text in variants.items():
                with self.subTest(name):
                    target.write_text(text, encoding="utf-8")
                    self.assertTrue(errors())
            target.write_bytes(original)
            module.unlink()
            self.assertTrue(errors())

    def test_marketplace_source_resolution_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            try:
                (root / "linked-package").symlink_to(outside, target_is_directory=True)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(f"directory symlinks are unavailable: {exc}")
            with patch.object(validate_dist, "ROOT", root):
                resolved, reason = validate_dist._repository_source_target("./linked-package")
            self.assertIsNone(resolved)
            self.assertIn("outside", reason)

    def test_package_markdown_validation_rejects_broken_links_and_symlinked_files(self):
        from p_ases.documents import validate_markdown_file
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "package"
            root.mkdir()
            document = root / "SKILL.md"
            document.write_text("# Skill\n\n[missing](missing.md)\n", encoding="utf-8")
            self.assertTrue(any("broken local link" in item for item in
                                validate_markdown_file(document, root)))
            outside = Path(tmp) / "outside.md"
            outside.write_text("# Outside\n", encoding="utf-8")
            linked = root / "linked.md"
            try:
                linked.symlink_to(outside)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(f"file symlinks are unavailable: {exc}")
            self.assertTrue(any("symlinked Markdown path" in item for item in
                                validate_markdown_file(linked, root)))

    def test_release_names_zip_contents_checksums_and_bytes_are_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "first", Path(tmp) / "second"
            assets_a = package_release.package("v0.8.0", first)
            assets_b = package_release.package("v0.8.0", second)
            names = [path.name for path in assets_a]
            self.assertEqual(names, [
                "p-ases-openai-v0.8.0.zip", "p-ases-claude-v0.8.0.zip",
                "p-ases-antigravity-v0.8.0.zip", "SHA256SUMS",
            ])
            self.assertEqual([path.name for path in assets_b], names)
            for path_a, path_b in zip(assets_a, assets_b):
                self.assertEqual(path_a.read_bytes(), path_b.read_bytes())
            for path in assets_a[:3]:
                with ZipFile(path) as archive:
                    members = archive.namelist()
                    self.assertEqual(members, sorted(members))
                    self.assertIn("runtime/p_ases/cli.py", members)
                    self.assertFalse(any(name.startswith("runtime/agent_workflow/") for name in members))
                    self.assertEqual(len([name for name in members if name.startswith("skills/")
                                          and name.endswith("/SKILL.md")]), 17)
            expected_checksums = "".join(
                f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                for path in sorted(assets_a[:3], key=lambda item: item.name)
            )
            self.assertEqual(assets_a[3].read_text(encoding="utf-8"), expected_checksums)

    def test_release_rejects_bad_tag_and_drift_without_creating_assets_or_repairing(self):
        for tag in ("0.8.0", "v00.8.0", "v0.8.0-rc.1", "v0.8.0\n", "v9.9.9"):
            with self.subTest(tag=tag), self.assertRaises(package_release.PackageError):
                package_release.validate_tag(tag)
        target = ROOT / "dist/openai/README.md"
        original = target.read_bytes()
        try:
            target.write_bytes(original + b" ")
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "assets"
                with patch.object(build_dist, "build", side_effect=AssertionError("release must not repair")):
                    with self.assertRaises(package_release.PackageError):
                        package_release.package("v0.8.0", output)
                self.assertFalse(output.exists())
                self.assertEqual(target.read_bytes(), original + b" ")
        finally:
            target.write_bytes(original)

    def test_release_verify_matches_ci_matrix_and_complete_gate_order(self):
        ci_path = ROOT / ".github/workflows/ci.yml"
        release_path = ROOT / ".github/workflows/release.yml"
        ci_steps = _workflow_steps(ci_path, "test")
        release_steps = _workflow_steps(release_path, "verify")
        self.assertEqual(release_steps, ci_steps)

        ci_text = ci_path.read_text(encoding="utf-8")
        release_text = release_path.read_text(encoding="utf-8")
        matrix_rows = re.compile(r"(?m)^          - os: .+\n            python-version: \"[0-9.]+\"")
        self.assertEqual(matrix_rows.findall(release_text), matrix_rows.findall(ci_text))
        self.assertIn('tags: ["v*"]', release_text)
        self.assertIn("  verify:\n    needs: prepare", release_text)
        self.assertIn("  publish:\n    needs: verify", release_text)
        self.assertEqual(release_text.count("contents: write"), 1)

        for required in (
            "python -m pip install -e .",
            "python -m p_ases docs validate --root .",
            "python -m p_ases docs format --check --root .",
            "python tools/validate_pases_traceability.py specification",
            "python tools/validate_pases_traceability.py design",
            "python tools/validate_pases_traceability.py test-oracle",
            "python tools/validate_parent_acceptance.py 16-skills-package",
            "python tools/build_dist.py --check",
            "git diff --exit-code -- dist .agents/plugins/marketplace.json .claude-plugin/marketplace.json",
        ):
            self.assertIn(required, release_steps)

    def test_release_quality_gates_fail_on_documentation_or_traceability_corruption(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _release_gate_fixture(root)
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join(
                filter(None, (str(ROOT / "runtime"), env.get("PYTHONPATH", ""))))
            docs_command = [sys.executable, "-m", "p_ases", "docs", "validate", "--root", "."]
            traceability_command = [sys.executable, "tools/validate_pases_traceability.py", "specification"]
            self.assertEqual(subprocess.run(docs_command, cwd=root, env=env,
                                            capture_output=True, text=True).returncode, 0)
            self.assertEqual(subprocess.run(traceability_command, cwd=root, env=env,
                                            capture_output=True, text=True).returncode, 0)

            spec = root / "docs/specs/spec.md"
            original_spec = spec.read_text(encoding="utf-8")
            spec.write_text(original_spec + "\n[broken](missing-file.md)\n", encoding="utf-8")
            docs_result = subprocess.run(docs_command, cwd=root, env=env,
                                         capture_output=True, text=True)
            self.assertEqual(docs_result.returncode, 2, docs_result.stdout + docs_result.stderr)
            spec.write_text(original_spec, encoding="utf-8")

            matrix = root / "docs/testing/traceability.md"
            original_matrix = matrix.read_text(encoding="utf-8")
            matrix.write_text(original_matrix.replace("[REQ-DEMO-001]", "[REQ-DEMO-999]"),
                              encoding="utf-8")
            traceability_result = subprocess.run(traceability_command, cwd=root, env=env,
                                                  capture_output=True, text=True)
            self.assertEqual(traceability_result.returncode, 2,
                             traceability_result.stdout + traceability_result.stderr)
            self.assertTrue(validate_traceability(root, "specification"))

    def test_setuptools_package_discovery_excludes_the_retired_import_surface(self):
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('name = "p-ases"', pyproject)
        self.assertIn('version = {attr = "p_ases.__version__"}', pyproject)
        package_finder = pyproject.split("[tool.setuptools.packages.find]", 1)[1].split("\n[", 1)[0]
        self.assertIn('where = ["runtime"]', package_finder)
        self.assertIn('include = ["p_ases*"]', package_finder)
        self.assertNotIn("agent_workflow", package_finder)
        self.assertFalse((ROOT / "runtime/agent_workflow").exists())


if __name__ == "__main__":
    unittest.main()
