"""Local scope check before a commit and a push (REQ-GRD-002).

The check reads only Git and a scope snapshot. The snapshot is written when the
runtime has verified the scope through GitHub. The check never extends the
scope and does not replace the final scope audit.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, TextIO

from .approval_order import ApprovalOrderError, read_record, write_record
from .git import GitError, current_branch, head_sha40, is_ancestor, run_git

SNAPSHOT_SCHEMA = "PASES_SCOPE_GUARD_SNAPSHOT_V1"
SNAPSHOT_FIELDS = {
    "schema", "repository", "issue_number", "branch_ref", "adc_comment_id", "adc_sha256", "adc_text",
    "binding_sha256", "initial_head_sha40", "classifications", "record_edit_paths", "record_readonly_paths",
    "identity_files", "record_sha256",
}
IDENTITY_FILES = (
    "execution-binding.json", "execution-epoch.json", "execution-epoch-attachment.json",
    "execution-adoption.json", "workspace-attachment.json",
)
HOOKS = ("pre-commit", "pre-push")
HOOK_MARKER = "# P-ASES scope guard V1"
_ZERO = re.compile(r"0{40}(?:0{24})?\Z")
_SHA40 = re.compile(r"[0-9a-f]{40}\Z")


class CommitGuardError(ValueError):
    pass


def _issue_folder(root: Path, issue_number: int) -> Path:
    return Path(os.path.abspath(root)) / ".p_ases" / "state" / str(issue_number)


def _identity_digests(folder: Path) -> dict[str, str | None]:
    result: dict[str, str | None] = {}
    for name in IDENTITY_FILES:
        path = folder / name
        if path.is_symlink():
            raise CommitGuardError(f"local work identity must not be a symbolic link: {path}")
        try:
            result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        except FileNotFoundError:
            result[name] = None
        except OSError as exc:
            raise CommitGuardError(f"local work identity cannot be read: {path}") from exc
    return result


def write_snapshot(root: Path, verified_adc: Any, binding: Any, scope: Any) -> Path:
    """Store one scope that the caller verified for this ADC and work identity."""
    from .adc_preflight import execution_start_head
    from .execution import execution_identity_digest

    root = Path(root).resolve()
    contract = verified_adc.contract
    initial_head = execution_start_head(root, verified_adc, binding)
    folder = _issue_folder(root, contract.issue_number)
    path = folder / "scope-guard.json"
    try:
        write_record(root, path, {
            "schema": SNAPSHOT_SCHEMA,
            "repository": contract.repository,
            "issue_number": contract.issue_number,
            "branch_ref": binding.branch_ref,
            "adc_comment_id": verified_adc.pointer.comment_id,
            "adc_sha256": contract.sha256,
            "adc_text": contract.content.decode("utf-8"),
            "binding_sha256": execution_identity_digest(binding),
            "initial_head_sha40": initial_head,
            "classifications": {name: dict(row) for name, row in scope.classifications.items()},
            "record_edit_paths": sorted(scope.record_edit_paths),
            "record_readonly_paths": sorted(scope.record_readonly_paths),
            "identity_files": _identity_digests(folder),
        })
    except ApprovalOrderError as exc:
        raise CommitGuardError(str(exc)) from exc
    return path


def refresh_snapshot(github: Any, root: Path, verified_adc: Any, binding: Any, history: Any | None = None) -> Path:
    """Resolve the current scope, including a planned record, and store it."""
    from .adc_preflight import _parse_implementation_boundaries, approved_scope

    root = Path(root).resolve()
    if history is None and _parse_implementation_boundaries(verified_adc.contract, required=False):
        from .implementation_scope import verify_scope_record_history
        history = verify_scope_record_history(github, root, verified_adc, binding, allow_pending=True)
    return write_snapshot(root, verified_adc, binding, approved_scope(root, verified_adc.contract, history)[0])


def _branches(value: Any) -> set[str]:
    if isinstance(value, dict):
        own = {value["branch_ref"]} if isinstance(value.get("branch_ref"), str) else set()
        return own.union(*(_branches(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(_branches(item) for item in value))
    return set()


def bound_issues(root: Path, branch: str) -> list[int]:
    """Return the Issues whose local work identity names the branch."""
    state = Path(os.path.abspath(root)) / ".p_ases" / "state"
    result = []
    folders = [item for item in state.glob("*") if re.fullmatch(r"[1-9][0-9]*", item.name)]
    for folder in sorted(folders, key=lambda item: int(item.name)):
        for name in IDENTITY_FILES:
            try:
                value = json.loads((folder / name).read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue
            except (OSError, UnicodeError, ValueError) as exc:
                raise CommitGuardError(f"local work identity is damaged: {folder / name}") from exc
            if branch in _branches(value):
                result.append(int(folder.name))
                break
    return result


def _refresh_command(root: Path, issue_number: int) -> str:
    try:
        rows = json.loads((_issue_folder(root, issue_number) / "execution-binding.json").read_text(encoding="utf-8"))
        row = rows["bindings"][-1] if "bindings" in rows else rows
        arguments = f"--base-ref {row['base_ref']} --base-sha {row['base_sha']} --branch-ref {row['branch_ref']}"
        return f"python -m p_ases work bind {issue_number} {arguments} --root ."
    except (OSError, UnicodeError, ValueError, KeyError, IndexError, TypeError):
        return f"python -m p_ases adc preflight {issue_number} --current-worktree --root ."


def read_snapshot(root: Path, issue_number: int) -> tuple[dict[str, Any], Any]:
    """Return the verified snapshot and its scope, or stop with the refresh command."""
    from .adc import ADCError, parse_adc
    from .adc_preflight import ApprovedScope

    folder = _issue_folder(root, issue_number)
    try:
        snapshot = read_record(root, folder / "scope-guard.json", SNAPSHOT_SCHEMA, SNAPSHOT_FIELDS)
        if snapshot is None:
            raise CommitGuardError("the scope snapshot is missing")
        if snapshot["issue_number"] != issue_number:
            raise CommitGuardError("the scope snapshot belongs to another Issue")
        if snapshot["identity_files"] != _identity_digests(folder):
            raise CommitGuardError("the scope snapshot is older than the work binding")
        contract = parse_adc(snapshot["adc_text"].encode("utf-8"), snapshot["repository"], issue_number)
        if contract.sha256 != snapshot["adc_sha256"]:
            raise CommitGuardError("the scope snapshot does not contain its ADC")
        scope = ApprovedScope(contract, snapshot["classifications"], frozenset(snapshot["record_edit_paths"]),
                              frozenset(snapshot["record_readonly_paths"]))
    except (ApprovalOrderError, CommitGuardError, ADCError) as exc:
        raise CommitGuardError(
            f"{exc}. With a clean worktree, run `{_refresh_command(root, issue_number)}`"
        ) from exc
    return snapshot, scope


def _require_inside(issue_number: int, snapshot: dict[str, Any], scope: Any, changed: Iterable[str]) -> None:
    from .adc_preflight import ADCPreflightError

    try:
        outside = scope.outside(sorted(set(changed)))
    except (ADCPreflightError, KeyError, TypeError) as exc:
        raise CommitGuardError(f"the approved scope of Issue #{issue_number} cannot be applied: {exc}") from exc
    if outside:
        raise CommitGuardError(
            f"paths outside the approved edit scope of Issue #{issue_number} "
            f"(ADC {snapshot['adc_sha256'][:12]}):\n" + "".join(f"  - {path}\n" for path in outside)
            + "Take these paths out. Before you edit them again, register them with "
            f"`python -m p_ases issue scope-record prepare {issue_number} --plan PLAN_PATH --root .`, "
            "or get an approved ADC that contains them."
        )


def _changed_paths(root: Path, *revisions: str) -> list[str]:
    """Return the exact changed names; a rename counts as its old and its new path."""
    # Status letters and NUL separators keep a space at the start or the end of a name.
    fields = run_git(root, "diff", "--ignore-submodules=none", "--no-renames", "--name-status", "-z",
                     *revisions, "--").split("\0")
    return fields[1::2]


def check_commit(root: Path) -> int:
    """Check every staged path. Return the number of Issues that were checked."""
    try:
        branch = current_branch(root)
    except GitError:
        return 0  # A detached HEAD has no bound branch; the push check follows.
    issues = bound_issues(root, branch)
    for issue_number in issues:
        snapshot, scope = read_snapshot(root, issue_number)
        _require_inside(issue_number, snapshot, scope, _changed_paths(root, "--cached"))
    return len(issues)


def check_push(root: Path, lines: Iterable[str]) -> int:
    """Check every pushed commit of a bound branch. ``lines`` is the pre-push input of Git."""
    checked = 0
    for line in lines:
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 4:
            raise CommitGuardError("Git sent an unknown push description")
        local_ref, local_sha, remote_ref, _remote_sha = fields
        if _ZERO.match(local_sha) or remote_ref.startswith("refs/tags/"):
            continue
        branches = {ref.removeprefix("refs/heads/") for ref in (local_ref, remote_ref)
                    if ref.startswith("refs/heads/")}
        if not local_ref.startswith("refs/heads/"):
            try:
                branches.add(current_branch(root))
            except GitError:
                pass
        for issue_number in sorted({issue for branch in branches for issue in bound_issues(root, branch)}):
            snapshot, scope = read_snapshot(root, issue_number)
            start = snapshot["initial_head_sha40"]
            if not _SHA40.match(local_sha) or not is_ancestor(root, start, local_sha):
                raise CommitGuardError(
                    f"the pushed commit does not descend from the start commit of Issue #{issue_number}")
            _require_inside(issue_number, snapshot, scope, _changed_paths(root, start, local_sha))
            checked += 1
    return checked


def hook_main(arguments: list[str] | None = None, stdin: TextIO | None = None) -> int:
    """Run one Git hook. Every failure stops the Git command."""
    arguments = sys.argv[1:] if arguments is None else arguments
    action = "push" if arguments[:1] == ["pre-push"] else "commit"
    try:
        root = Path(run_git(Path.cwd(), "rev-parse", "--show-toplevel"))
        if arguments[:1] == ["pre-commit"]:
            check_commit(root)
        elif arguments[:1] == ["pre-push"]:
            check_push(root, sys.stdin if stdin is None else stdin)
        else:
            raise CommitGuardError("the hook name is unknown")
    except (CommitGuardError, GitError, OSError, ValueError) as exc:
        print(f"P-ASES stopped this {action}: {exc}", file=sys.stderr)
        return 1
    return 0


def _hook_text(name: str, interpreter: str, runtime: str) -> str:
    code = ("import sys; sys.path.insert(0, sys.argv.pop(1)); "
            "from p_ases.commit_guard import hook_main; raise SystemExit(hook_main())")
    return f"""#!/bin/sh
{HOOK_MARKER}
interpreter={shlex.quote(interpreter)}
runtime={shlex.quote(runtime)}
if [ -x "$interpreter" ] && [ -f "$runtime/p_ases/commit_guard.py" ]; then
    exec "$interpreter" -I -c '{code}' "$runtime" {name} "$@"
fi
branch=$(git symbolic-ref --quiet --short HEAD) || exit 0
for identity in .p_ases/state/*/execution-*.json .p_ases/state/*/workspace-attachment.json; do
    if [ -f "$identity" ] && grep -qF "\\"$branch\\"" "$identity"; then
        echo "P-ASES stopped this command: the runtime of the scope guard does not exist: $runtime" >&2
        echo "Run 'python -m p_ases project guard install --root .' with a current runtime." >&2
        exit 1
    fi
done
exit 0
"""


def _hooks_folder(root: Path) -> tuple[Path, str]:
    configured = run_git(root, "config", "--default", "", "--get", "core.hooksPath")
    folder = Path(run_git(root, "rev-parse", "--git-path", "hooks"))
    return folder if folder.is_absolute() else Path(root) / folder, configured


def _hook_state(path: Path, name: str) -> str:
    if path.is_symlink():
        return "FOREIGN"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return "MISSING"
    except (OSError, UnicodeError):
        return "FOREIGN"
    lines = text.splitlines()
    if lines[1:2] != [HOOK_MARKER]:
        return "FOREIGN"
    try:
        interpreter, runtime = (shlex.split(line.split("=", 1)[1])[0] for line in lines[2:4])
    except (IndexError, ValueError):
        return "CHANGED"
    if text != _hook_text(name, interpreter, runtime) or not os.access(path, os.X_OK):
        return "CHANGED"
    if not Path(interpreter).is_file() or not (Path(runtime) / "p_ases" / "commit_guard.py").is_file():
        return "RUNTIME_MISSING"
    return "INSTALLED"


def guard_status(root: Path) -> dict[str, Any]:
    """Describe the hooks and the snapshot of the current branch without a write."""
    root = Path(root).resolve()
    folder, configured = _hooks_folder(root)
    hooks = {name: _hook_state(folder / name, name) for name in HOOKS}
    try:
        branch = current_branch(root)
        issues = bound_issues(root, branch)
    except GitError:
        branch, issues = None, []
    snapshots = []
    for issue_number in issues:
        try:
            snapshot, _scope = read_snapshot(root, issue_number)
            snapshots.append({"issue": issue_number, "status": "CURRENT", "adc_sha256": snapshot["adc_sha256"]})
        except CommitGuardError as exc:
            snapshots.append({"issue": issue_number, "status": "NOT_USABLE", "reason": str(exc)})
    states = set(hooks.values())
    status = ("UNSUPPORTED_HOOKS_PATH" if configured else "INSTALLED" if states == {"INSTALLED"}
              else "NOT_INSTALLED" if states == {"MISSING"} else "INCOMPLETE")
    return {"status": status, "hooks": hooks, "hooks_path_configured": bool(configured),
            "branch_ref": branch, "snapshots": snapshots}


def _refuse_foreign(root: Path) -> Path:
    folder, configured = _hooks_folder(root)
    if configured:
        raise CommitGuardError("this repository uses core.hooksPath; P-ASES does not change it")
    foreign = [name for name in HOOKS if _hook_state(folder / name, name) == "FOREIGN"]
    if foreign:
        raise CommitGuardError("P-ASES does not replace existing hooks: " + ", ".join(foreign))
    return folder


def install_guard(root: Path) -> dict[str, Any]:
    """Write both hooks, or nothing when one belongs to someone else."""
    root = Path(root).resolve()
    head_sha40(root)
    folder = _refuse_foreign(root)
    runtime = Path(__file__).resolve().parents[1].as_posix()
    folder.mkdir(parents=True, exist_ok=True)
    for name in HOOKS:
        descriptor, temporary = tempfile.mkstemp(prefix=f".{name}.", dir=folder)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(_hook_text(name, Path(sys.executable).as_posix(), runtime))
            os.chmod(temporary, 0o755)
            os.replace(temporary, folder / name)
        finally:
            Path(temporary).unlink(missing_ok=True)
    return guard_status(root)


def uninstall_guard(root: Path) -> dict[str, Any]:
    """Remove only the hooks that carry the P-ASES marker."""
    root = Path(root).resolve()
    folder, _configured = _hooks_folder(root)
    for name in HOOKS:
        if _hook_state(folder / name, name) not in {"MISSING", "FOREIGN"}:
            (folder / name).unlink()
    return guard_status(root)
