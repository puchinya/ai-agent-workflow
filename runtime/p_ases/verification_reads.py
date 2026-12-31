"""Shared reads for one read-only verification pass.

A pass shares identical GitHub GETs and identical remote branch reads, and reads
every shared mutable result again before it ends. It permits no GitHub write and
never outlives its own evidence. Between commands only the names of reads are
saved; a name is a prefetch hint and never evidence.
"""

from __future__ import annotations

import contextlib
import contextvars
import copy
import dataclasses
import functools
import inspect
import json
import os
import re
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterable, Iterator, NamedTuple

from . import git
from .git import GitError
from .github import GitHub, GitHubError, ReadOnlyGitHub
from .operation_metrics import current_metrics
from .path_safety import path_has_symlink

NAMES_SCHEMA = "PASES_READ_NAMES_V1"
PASS_WORKERS = 8
_MAX_NAMES = 512
_MAX_NAMES_BYTES = 256 * 1024
_MAX_NAME_LENGTH = 512
_ENDPOINT_TEXT = re.compile(r"[A-Za-z0-9._~/?&=%+:,-]+")
_BRANCH_TEXT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")
_SHA_TEXT = re.compile(r"[0-9a-fA-F]{40}")
_CHECK_TEXT = re.compile(r"[A-Za-z0-9_.:-]{1,160}")
_BRANCH_PREFIX = "branch:"

# Repository counters move with unrelated pushes and Issues. They never identify
# a repository, so they do not take part in the closing comparison.
_REPOSITORY_COUNTERS = frozenset({
    "pushed_at", "updated_at", "size", "open_issues", "open_issues_count", "stargazers_count",
    "watchers", "watchers_count", "forks", "forks_count", "network_count", "subscribers_count",
})
# GitHub recomputes these after a merge. A merged pull request can no longer be
# merged, so they decide nothing; its state, HEAD, base, and merge commit still do.
_MERGED_PULL_COMPUTED = frozenset({"mergeable", "mergeable_state", "rebaseable", "updated_at"})
_GIT_OBJECT_PATHS = ("/git/commits/", "/git/trees/", "/git/blobs/", "/contents/")


class VerificationReadError(GitHubError):
    """Evidence changed, or could not be read again, during one pass."""


class BranchRead(NamedTuple):
    """The name of one remote branch read; never its SHA."""

    root: str
    remote: str
    ref: str

    def __str__(self) -> str:
        return f"remote branch {self.remote}/{self.ref}"


def comparable_response(value: Any) -> Any:
    if isinstance(value, list):
        return [comparable_response(row) for row in value]
    if isinstance(value, dict):
        repository = "full_name" in value and "default_branch" in value
        merged = value.get("merged") is True and "merge_commit_sha" in value
        return {key: comparable_response(row) for key, row in value.items()
                if not (repository and key in _REPOSITORY_COUNTERS)
                and not (merged and key in _MERGED_PULL_COMPUTED)}
    return value


def _is_git_object(name: str | BranchRead) -> bool:
    return isinstance(name, str) and any(part in name for part in _GIT_OBJECT_PATHS)


def _count(name: str, amount: int = 1) -> None:
    metrics = current_metrics()
    if metrics is not None and amount:
        metrics.add(name, amount)


class VerificationReads:
    """Exact read results shared inside one read-only verification pass."""

    def __init__(self, request: Any) -> None:
        self._request = request
        self._lock = threading.Lock()
        self._responses: dict[str | BranchRead, Any] = {}
        self._uses: Counter[str | BranchRead] = Counter()
        self._hinted: set[str | BranchRead] = set()
        self._earlier: set[str | BranchRead] = set()
        self.get_only_repo: str | None = None

    def _read(self, name: str | BranchRead) -> Any:
        if isinstance(name, BranchRead):
            _count("remote_branch_reads")
            return git.remote_branch_sha(Path(name.root), name.ref, name.remote)
        return self._request("GET", name)

    def _shared(self, name: str | BranchRead) -> Any:
        with self._lock:
            known = name in self._responses
        value = None if known else self._read(name)
        with self._lock:
            if not known and name in self._responses:
                if comparable_response(self._responses[name]) != comparable_response(value):
                    raise VerificationReadError(f"GitHub evidence changed during verification: {name}")
            elif not known:
                self._responses[name] = value
            self._uses[name] += 1
            if known:
                _count("shared_reads")
            return copy.deepcopy(self._responses[name])

    def request(self, method: str, endpoint: str, payload: dict[str, Any] | None = None) -> Any:
        if not isinstance(method, str) or method.upper() != "GET" or payload is not None:
            raise GitHubError("a verification read pass does not permit GitHub writes")
        return self._shared(endpoint)

    def branch_sha(self, root: Path, ref: str, remote: str) -> str:
        return self._shared(BranchRead(str(Path(root).resolve()), remote, ref))

    def _map(self, function: Any, names: list[str | BranchRead]) -> list[Any]:
        if not names:
            return []
        # Each task needs its own copy of the command context for diagnostics.
        contexts = [contextvars.copy_context() for _name in names]
        with ThreadPoolExecutor(max_workers=min(PASS_WORKERS, len(names))) as pool:
            return list(pool.map(lambda pair: pair[0].run(function, pair[1]), zip(contexts, names)))

    def _read_all(self, names: Iterable[str | BranchRead]) -> list[tuple[str | BranchRead, Any]]:
        ordered = sorted(names, key=str)
        try:
            return list(zip(ordered, self._map(self._read, ordered)))
        except (GitHubError, GitError) as exc:
            raise VerificationReadError(f"verification evidence cannot be re-read: {exc}") from exc

    def prefetch(self, names: set[str]) -> None:
        """Read the names of an earlier pass of this command; a failure blocks."""
        self._responses.update(self._read_all(names))
        _count("prefetched_reads", len(names))

    def prefetch_hints(self, names: Iterable[str | BranchRead]) -> None:
        """Read hinted names early. A failed hint leaves the real check to read."""
        stopped = threading.Event()

        def read(name: str | BranchRead) -> tuple[bool, Any]:
            if stopped.is_set():
                return False, None
            try:
                return True, self._read(name)
            except GitHubError as exc:
                if exc.status_code != 404:
                    stopped.set()
            except (GitError, OSError, ValueError):
                pass
            return False, None

        pending = sorted((name for name in set(names) if name not in self._responses), key=str)
        found = [(name, value) for name, (ok, value) in zip(pending, self._map(read, pending)) if ok]
        self._responses.update(found)
        self._hinted.update(name for name, _value in found)
        _count("prefetched_reads", len(found))

    def close(self) -> None:
        """Read every shared mutable result again; a pass never outlives its evidence.

        A hinted result was read before its check asked for it. It is read again
        even after one use, so that an early read never hides a later change.
        """
        shared = [name for name, uses in self._uses.items()
                  if (uses > 1 or name in self._hinted) and not _is_git_object(name)]
        _count("closing_reads", len(shared))
        for name, latest in self._read_all(shared):
            if comparable_response(latest) != comparable_response(self._responses[name]):
                raise VerificationReadError(f"GitHub evidence changed during verification: {name}")

    def renew(self) -> None:
        """Start the last complete check of this pass from fresh reads.

        Every live result used so far is read again and compared. The fresh
        results serve the rest of the pass, and each one used there is read
        again at close.
        """
        live = {name for name in self._uses if not _is_git_object(name)}
        fresh = self._read_all(live)
        _count("closing_reads", len(fresh))
        for name, latest in fresh:
            if comparable_response(latest) != comparable_response(self._responses[name]):
                raise VerificationReadError(f"GitHub evidence changed during verification: {name}")
        with self._lock:
            self._earlier |= live
            self._responses = {name: value for name, value in self._responses.items() if _is_git_object(name)}
            self._responses.update(fresh)
            self._hinted = live
            self._uses.clear()

    def live_names(self) -> set[str | BranchRead]:
        return self._earlier | {name for name in self._uses if not _is_git_object(name)}


def _shareable(github: Any) -> bool:
    """Only the exact transport shares reads; its subclasses restrict theirs."""
    return type(github) is GitHub


def _get_only(github: Any) -> bool:
    """A GET-only client with replaced methods keeps its own unshared reads."""
    return (type(github) is ReadOnlyGitHub
            and set(vars(github)) <= {item.name for item in dataclasses.fields(github)})


def shared_read_client(github: Any) -> Any:
    """Return the client one read-only check uses inside a pass.

    ReadOnlyGitHub must stay unmodified, so a check that receives one gets a
    separate client. Every REST and GraphQL read of that client still goes
    through a GET-only client and its restrictions. It joins the active pass
    only when that pass also reads through a GET-only client of the repository.
    """
    if not _get_only(github):
        return github
    github.verify_read_only_scope()
    active = _ACTIVE.get()
    client = GitHub(github.repo)
    client.request = (active.request if active is not None and active.get_only_repo == github.repo
                      else github.request)
    client._graphql = github._graphql
    return client


@contextlib.contextmanager
def get_only_read_pass(github: Any, *, check: str, issue_number: int | None) -> Iterator[Any]:
    """Run one pass over a GET-only client and yield the client that shares its reads."""
    client = shared_read_client(github)
    with verification_read_pass(client, check=check, issue_number=issue_number,
                                get_only=client is not github):
        yield client


def renew_verification_reads() -> None:
    """Begin the last complete check of the active pass, if there is one."""
    active = _ACTIVE.get()
    if active is not None:
        active.renew()


_ACTIVE: contextvars.ContextVar[VerificationReads | None] = contextvars.ContextVar(
    "p_ases_verification_reads", default=None)


@contextlib.contextmanager
def verification_read_pass(github: GitHub, known_reads: set[str] | None = None, *,
                           check: str | None = None, issue_number: int | None = None,
                           get_only: bool = False) -> Iterator[None]:
    """Share identical reads in one read-only pass and read them again before it ends.

    ``known_reads`` carries endpoint names only, never responses, from an earlier
    pass of the same command. ``check`` and ``issue_number`` select the names saved
    for a later pass of the same check. A nested pass joins the outer one. Test
    doubles and restricted clients keep their own unshared reads.
    """
    if not _shareable(github) or isinstance(
            getattr(github.request, "__self__", None), VerificationReads):
        yield
        return
    names = _NAMES.get() if check is not None else None
    had_override = "request" in vars(github)
    previous = vars(github).get("request")
    reads = VerificationReads(github.request)
    reads.get_only_repo = github.repo if get_only else None
    try:
        reads.prefetch(set(known_reads or ()))
        if names is not None:
            reads.prefetch_hints(names.hints(github.repo, issue_number, check))
        github.request = reads.request
        token = _ACTIVE.set(reads)
        try:
            yield
        finally:
            _ACTIVE.reset(token)
        reads.close()
    finally:
        if had_override:
            github.request = previous
        else:
            vars(github).pop("request", None)
    if known_reads is not None:
        known_reads.update(name for name in reads.live_names() if isinstance(name, str))
    if names is not None:
        names.record(github.repo, issue_number, check, reads.live_names())


def shared_remote_branch_sha(root: Path, branch_ref: str, remote: str = "origin") -> str:
    """Read one remote branch, sharing it only inside the active pass."""
    active = _ACTIVE.get()
    if active is None:
        _count("remote_branch_reads")
        return git.remote_branch_sha(root, branch_ref, remote)
    return active.branch_sha(root, branch_ref, remote)


def _subject_issue(arguments: dict[str, Any]) -> int | None:
    plan, details = arguments.get("plan"), arguments.get("details")
    facts = details.get("facts") if isinstance(details, dict) else None
    for value in (arguments.get("issue_number"),
                  plan.get("target_issue_number") if isinstance(plan, dict) else None,
                  facts.get("issue_number") if isinstance(facts, dict) else None,
                  getattr(arguments.get("args"), "issue", None)):
        if type(value) is int and value > 0:
            return value
    return None


def verified_reads(function: Any) -> Any:
    """Run one read-only verifier inside a pass. Never decorate a writer."""
    signature = inspect.signature(function)

    @functools.wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        bound = signature.bind(*args, **kwargs)
        arguments = bound.arguments
        original = arguments.get("github")
        if original is not None:
            arguments["github"] = shared_read_client(original)
        with verification_read_pass(
                arguments.get("github"), check=f"{function.__module__.rpartition('.')[2]}.{function.__name__}",
                issue_number=_subject_issue(arguments),
                get_only=arguments.get("github") is not original):
            return function(*bound.args, **bound.kwargs)
    return wrapped


class ReadNames:
    """Names of the reads that earlier passes needed, for one checkout.

    A file holds no response, SHA, verdict, approval, comment text, or credential.
    Every invalid file is ignored. Failure to save never changes a command result.
    """

    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._rows: dict[tuple[str, int], dict[str, list[str]]] = {}
        self._changed: set[tuple[str, int]] = set()

    def _path(self, issue_number: int) -> Path:
        return self._root / ".p_ases" / "state" / "read-names" / f"issue-{issue_number}.json"

    @staticmethod
    def _valid(repository: str, name: Any) -> bool:
        if not isinstance(name, str) or len(name) > _MAX_NAME_LENGTH or _SHA_TEXT.search(name):
            return False
        if name.startswith(_BRANCH_PREFIX):
            ref = name.removeprefix(_BRANCH_PREFIX)
            return _BRANCH_TEXT.fullmatch(ref) is not None and ".." not in ref
        prefix = f"repos/{repository}"
        return (_ENDPOINT_TEXT.fullmatch(name) is not None and ".." not in name
                and (name == prefix or name.startswith(prefix + "/")) and not _is_git_object(name))

    def _load(self, repository: str, issue_number: int) -> dict[str, list[str]]:
        path = self._path(issue_number)
        try:
            if path_has_symlink(path, root=self._root) or not path.is_file():
                return {}
            with path.open("rb") as stream:
                raw = stream.read(_MAX_NAMES_BYTES + 1)
            value = json.loads(raw.decode("utf-8")) if len(raw) <= _MAX_NAMES_BYTES else None
        except (OSError, UnicodeError, ValueError, RecursionError):
            return {}
        checks = value.get("checks") if isinstance(value, dict) else None
        if (not isinstance(checks, dict) or set(value) != {"schema", "repository", "issue_number", "checks"}
                or value["schema"] != NAMES_SCHEMA or value["repository"] != repository
                or value["issue_number"] != issue_number
                or any(not _CHECK_TEXT.fullmatch(check) or not isinstance(rows, list)
                       or not all(self._valid(repository, name) for name in rows)
                       for check, rows in checks.items())
                or sum(map(len, checks.values())) > _MAX_NAMES):
            return {}
        return checks

    def _checks(self, repository: str, issue_number: int) -> dict[str, list[str]]:
        key = (repository, issue_number)
        if key not in self._rows:
            self._rows[key] = self._load(repository, issue_number)
        return self._rows[key]

    def hints(self, repository: str, issue_number: int | None, check: str) -> list[str | BranchRead]:
        if issue_number is None:
            return []
        root = str(self._root.resolve())
        checks = self._checks(repository, issue_number)
        # A check without names of its own starts from the other checks of this Issue.
        rows = checks[check] if check in checks else sorted(set().union(*checks.values()))
        return [BranchRead(root, "origin", name.removeprefix(_BRANCH_PREFIX))
                if name.startswith(_BRANCH_PREFIX) else name
                for name in rows]

    def record(self, repository: str, issue_number: int | None, check: str,
               names: set[str | BranchRead]) -> None:
        if issue_number is None:
            return
        root = str(self._root.resolve())
        texts = {f"{_BRANCH_PREFIX}{name.ref}" if isinstance(name, BranchRead) else name
                 for name in names
                 if not isinstance(name, BranchRead) or (name.root, name.remote) == (root, "origin")}
        checks = self._checks(repository, issue_number)
        rows = sorted(text for text in texts if self._valid(repository, text))
        if checks.get(check) != rows:
            checks[check] = rows
            self._changed.add((repository, issue_number))

    def save(self) -> None:
        for repository, issue_number in sorted(self._changed):
            with contextlib.suppress(OSError, ValueError):
                self._save(repository, issue_number)
        self._changed.clear()

    def _save(self, repository: str, issue_number: int) -> None:
        path = self._path(issue_number)
        state = path.parent.parent
        # Only a checkout that already keeps ignored P-ASES state receives a file.
        if not state.is_dir() or path_has_symlink(path, root=self._root):
            return
        checks = self._rows[(repository, issue_number)]
        if sum(map(len, checks.values())) > _MAX_NAMES:
            return
        raw = json.dumps({"schema": NAMES_SCHEMA, "repository": repository,
                          "issue_number": issue_number, "checks": checks},
                         sort_keys=True, separators=(",", ":")).encode("utf-8")
        if len(raw) > _MAX_NAMES_BYTES:
            return
        path.parent.mkdir(mode=0o700, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".read-names-", dir=path.parent)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw)
            os.replace(temporary, path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(temporary)
            raise


_NAMES: contextvars.ContextVar[ReadNames | None] = contextvars.ContextVar(
    "p_ases_read_names", default=None)


@contextlib.contextmanager
def saved_read_names(root: Path) -> Iterator[None]:
    """Use saved read names as prefetch hints for one CLI command."""
    names = ReadNames(root)
    token = _NAMES.set(names)
    try:
        yield
    finally:
        _NAMES.reset(token)
        names.save()
