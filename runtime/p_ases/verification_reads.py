"""Shared reads for one read-only verification pass.

A pass shares identical GitHub reads and identical remote branch reads, and reads
every shared mutable result again before it ends. It permits no GitHub write.
Inside a CLI command, a pass reads live state with combined queries, and its
closing values may start the next pass while nothing was written. Between
commands only the names of reads are saved; a name is a prefetch hint and never
evidence.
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

from . import git, immutable_object_reads
from .git import GitError
from .github import GitHub, GitHubError, ReadOnlyGitHub
from .github_snapshot import MappedRow, Unit, bound, combined_read, is_comment, is_mapped, unit_of
from .operation_metrics import current_metrics, observe_remote_access
from .path_safety import path_has_symlink

NAMES_SCHEMA = "PASES_READ_NAMES_V1"
PASS_WORKERS = 8
_MAX_NAMES = 4096
_MAX_NAMES_BYTES = 512 * 1024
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
_COMMIT_COMPARISON = re.compile(r"/compare/[0-9a-f]{40}\.\.\.[0-9a-f]{40}\Z")
_JOB_PATH = "/actions/jobs/"
_QUERY_TEXT = re.compile(r"\s*query(?:\s|\(|\{)")


class VerificationReadError(GitHubError):
    """Evidence changed, or could not be read again, during one pass."""


class BranchRead(NamedTuple):
    """The name of one remote branch read; never its SHA."""

    root: str
    remote: str
    ref: str

    def __str__(self) -> str:
        return f"remote branch {self.remote}/{self.ref}"


class GraphRead(NamedTuple):
    """One GraphQL query of a verifier, with its variables as canonical JSON."""

    query: str
    variables: str


ReadName = str | BranchRead | GraphRead


def _compared_keys(value: dict[str, Any]) -> set[str]:
    # Only the fields present in this row count; a converted row must not load more.
    keys = set(dict.keys(value))
    if {"full_name", "default_branch"} <= keys:
        keys -= _REPOSITORY_COUNTERS
    if "merge_commit_sha" in keys and dict.get(value, "merged") is True:
        keys -= _MERGED_PULL_COMPUTED
    return keys


def same_evidence(first: Any, second: Any) -> bool:
    """Compare two readings of one resource.

    A combined reading is compared with a REST reading on every converted field.
    """
    if isinstance(first, dict) and isinstance(second, dict):
        keys, others = _compared_keys(first), _compared_keys(second)
        if isinstance(first, MappedRow) != isinstance(second, MappedRow):
            mapped, full = (first, second) if isinstance(first, MappedRow) else (second, first)
            if mapped.absent & set(full):
                return False
            keys, others = (keys, others) if mapped is first else (others, keys)
            others &= keys
        return keys == others and all(
            same_evidence(_ordered(key, dict.get(first, key)), _ordered(key, dict.get(second, key)))
            for key in keys)
    if isinstance(first, list) and isinstance(second, list):
        return len(first) == len(second) and all(map(same_evidence, first, second))
    return type(first) is type(second) and first == second


def _ordered(key: str, value: Any) -> Any:
    """Labels are a set; neither API promises their order."""
    if (key == "labels" and isinstance(value, list)
            and all(isinstance(row, dict) and isinstance(dict.get(row, "name"), str) for row in value)):
        return sorted(value, key=lambda row: dict.get(row, "name"))
    return value


def _is_git_object(name: ReadName) -> bool:
    """Two full commit SHAs fix their comparison in the same way as one object SHA."""
    return isinstance(name, str) and (any(part in name for part in _GIT_OBJECT_PATHS)
                                      or _COMMIT_COMPARISON.search(name) is not None)


def _count(name: str, amount: int = 1) -> None:
    metrics = current_metrics()
    if metrics is not None and amount:
        metrics.add(name, amount)


class CommandReads:
    """Read state of one CLI command. It is never saved and never outlives the command."""

    def __init__(self, command: str) -> None:
        self.command = command
        self.carried: dict[Any, dict[ReadName, Any]] = {}
        self.units: dict[str, Unit] = {}
        self.confirmed: set[str] = set()
        self.written = False
        # Results that cannot change; every client with the same authentication shares them.
        self.jobs: dict[Any, Any] = {}
        self.objects: dict[Any, dict[ReadName, Any]] = {}
        self.rest_only = False
        self.rest_names: set[str] = set()
        self.readers: dict[tuple[str, Any], Any] = {}

    def observe(self, access: str) -> None:
        """Discard every live value before a write or a push starts, whatever its result."""
        if access != "write":
            return
        self.carried.clear()
        self.objects.clear()
        if not self.written:
            self.confirmed.update(name for name in self.units if "/issues/comments/" in name)
            self.written = True


_COMMAND: contextvars.ContextVar[CommandReads | None] = contextvars.ContextVar(
    "p_ases_command_reads", default=None)


@contextlib.contextmanager
def command_reads(command: str) -> Iterator[CommandReads]:
    """Let the passes of one CLI command use combined reads."""
    state = CommandReads(command)
    token = _COMMAND.set(state)
    try:
        with observe_remote_access(state.observe):
            yield state
    finally:
        _COMMAND.reset(token)


def command_reader(repository: str, create: Any = ReadOnlyGitHub) -> Any:
    """Return the one GET-only client of this command, so that its conditional reads can match.

    The caller still verifies the scope of the client on each use.
    """
    command = _COMMAND.get()
    if command is None:
        return create(repository)
    key = (repository, create)
    reader = command.readers.get(key)
    if reader is None or type(reader) is ReadOnlyGitHub and not _get_only(reader):
        # An operation that is still running has replaced a method of the former client.
        reader = command.readers[key] = create(repository)
    return reader


def _transport(github: Any, name: str) -> Any:
    """Return the object that performs one kind of read, or None if it is unknown."""
    if name not in vars(github):
        return github
    context = immutable_object_reads._current.get()
    for client, attribute, had_override, previous in reversed(context.restore if context is not None else ()):
        # The operation client only counts requests in front of the former method.
        if client is github and attribute == name and context.clients.get(id(github)) is github:
            return getattr(previous, "__self__", None) if had_override else github
    return getattr(vars(github)[name], "__self__", None)


class VerificationReads:
    """Exact read results shared inside one read-only verification pass."""

    def __init__(self, request: Any, *, graphql: Any = None, repository: str = "",
                 command: CommandReads | None = None, key: Any = None) -> None:
        self._request = request
        self._graphql = graphql
        self._repository = repository
        self._command = command if graphql is not None else None
        self._authentication = key
        self._lock = threading.Lock()
        self._combined_lock = threading.RLock()
        self._responses: dict[ReadName, Any] = {}
        self._uses: Counter[ReadName] = Counter()
        self._hinted: set[ReadName] = set()
        self._earlier: set[ReadName] = set()
        self._direct: set[str] = set()
        self.get_only_repo: str | None = None
        if self._command is not None:
            self._responses.update(self._command.objects.get(self._authentication, {}))
            self._responses.update(self._command.carried.pop(self._authentication, {}))
            _count("carried_reads", len(self._responses))

    @property
    def combined(self) -> bool:
        return self._command is not None

    def _read(self, name: ReadName) -> Any:
        if isinstance(name, BranchRead):
            _count("remote_branch_reads")
            return git.remote_branch_sha(Path(name.root), name.ref, name.remote)
        if isinstance(name, GraphRead):
            return self._graphql(name.query, json.loads(name.variables))
        command = self._command
        if command is None or _JOB_PATH not in name:
            return self._request("GET", name)
        # The verifier compares a job with its Check Run each time it uses the job.
        if (self._authentication, name) not in command.jobs:
            job = self._request("GET", name)
            if not isinstance(job, dict) or job.get("status") != "completed":
                return job
            command.jobs[(self._authentication, name)] = job
        return command.jobs[(self._authentication, name)]

    def _settled(self, name: ReadName) -> bool:
        return _is_git_object(name) or (
            self._command is not None and (self._authentication, name) in self._command.jobs)

    def _unit(self, name: ReadName) -> Unit | None:
        """Return the combined read for a name, or None when it is read through REST."""
        command = self._command
        if (command is None or command.rest_only or not isinstance(name, str) or name in command.rest_names
                or self._needs_direct_read(name)):
            return None
        return unit_of(self._repository, name) or command.units.get(name)

    def _needs_direct_read(self, name: ReadName) -> bool:
        """A comment that first appears after a write is also read directly."""
        command = self._command
        return (command is not None and command.written and is_comment(self._repository, name)
                and name not in command.confirmed)

    def _combined(self, units: Iterable[Unit]) -> dict[ReadName, Any]:
        """Read units together. A failure leaves every name to REST for this command."""
        command = self._command
        if command is None or command.rest_only or not (selected := set(units)):
            return {}
        try:
            found = combined_read(self._graphql, self._repository, selected)
        except GitHubError:
            command.rest_only = True
            _count("combined_read_failures")
            return {}
        _count("combined_reads", found.queries)
        _count("combined_read_cost", found.cost)
        command.units.update(found.units)
        return {name: value for name, value in found.values.items() if name not in command.rest_names}

    def _accept(self, found: dict[ReadName, Any]) -> None:
        """Hold early results. A result that a check already used must not differ."""
        with self._lock:
            for name, value in found.items():
                if name in self._responses:
                    if self._uses[name] and not self._settled(name) and not same_evidence(
                            self._responses[name], value):
                        raise VerificationReadError(f"GitHub evidence changed during verification: {name}")
                elif not self._needs_direct_read(name):
                    self._responses[name] = value

    def _load(self, name: ReadName) -> None:
        unit = self._unit(name)
        if unit is not None:
            with self._combined_lock:
                if name in self._responses:
                    return
                if self._unit(name) is not None:
                    self._accept(self._combined({unit}))
                    if name in self._responses:
                        return
                    self._command.rest_names.add(name)
        value = self._read(name)
        if self._needs_direct_read(name):
            with self._lock:
                self._compare_with_list(name, value, self._responses)
            self._direct.add(name)
        with self._lock:
            if name not in self._responses:
                self._responses[name] = value
            elif not same_evidence(self._responses[name], value):
                raise VerificationReadError(f"GitHub evidence changed during verification: {name}")

    @staticmethod
    def _compare_with_list(name: str, direct: Any, responses: dict[ReadName, Any]) -> None:
        identifier = direct.get("id") if isinstance(direct, dict) else None
        pages = [value for key, value in responses.items()
                 if isinstance(key, str) and "/comments?" in key and isinstance(value, list)]
        for row in (row for page in pages for row in page if isinstance(row, MappedRow)):
            if dict.get(row, "id") == identifier and not same_evidence(row, direct):
                raise VerificationReadError(f"GitHub evidence changed during verification: {name}")

    def _shared(self, name: ReadName) -> Any:
        with self._lock:
            known = name in self._responses
        if not known:
            self._load(name)
        with self._lock:
            self._uses[name] += 1
            if known:
                _count("shared_reads")
            value = self._responses[name]
            return bound(value, functools.partial(self.full, name)) if is_mapped(value) else copy.deepcopy(value)

    def full(self, name: str) -> Any:
        """Read a combined resource through REST, because a check needs another field."""
        with self._lock:
            if name not in self._responses:
                raise VerificationReadError(f"verification evidence was replaced by a later read: {name}")
            held = self._responses[name]
        if not is_mapped(held):
            return held
        _count("combined_read_fallbacks")
        value = self._read(name)
        if not same_evidence(held, value):
            raise VerificationReadError(f"GitHub evidence changed during verification: {name}")
        self._command.rest_names.add(name)
        with self._lock:
            self._responses[name] = value
        return value

    def request(self, method: str, endpoint: str, payload: dict[str, Any] | None = None) -> Any:
        if not isinstance(method, str) or method.upper() != "GET" or payload is not None:
            raise GitHubError("a verification read pass does not permit GitHub writes")
        return self._shared(endpoint)

    def graphql(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(query, str) or not _QUERY_TEXT.match(query) or not isinstance(variables, dict):
            raise GitHubError("a verification read pass permits GraphQL query operations only")
        return self._shared(GraphRead(query, json.dumps(variables, sort_keys=True, separators=(",", ":"))))

    def branch_sha(self, root: Path, ref: str, remote: str) -> str:
        return self._shared(BranchRead(str(Path(root).resolve()), remote, ref))

    def _map(self, function: Any, names: list[Any]) -> list[Any]:
        if not names:
            return []
        # Each task needs its own copy of the command context for diagnostics.
        contexts = [contextvars.copy_context() for _name in names]
        with ThreadPoolExecutor(max_workers=min(PASS_WORKERS, len(names))) as pool:
            return list(pool.map(lambda pair: pair[0].run(function, pair[1]), zip(contexts, names)))

    def _read_all(self, names: Iterable[ReadName]) -> dict[ReadName, Any]:
        """Read names now, with one combined read and parallel REST reads."""
        ordered = sorted(names, key=str)
        units = {name: unit for name in ordered if (unit := self._unit(name)) is not None}
        single = [name for name in ordered if name not in units]
        try:
            if not units:
                return dict(zip(single, self._map(self._read, single)))
            # None stands for the combined read, which runs beside the REST reads.
            combined, *values = self._map(
                lambda name: self._combined(units.values()) if name is None else self._read(name),
                [None, *single])
            found = {**combined, **dict(zip(single, values))}
            missing = [name for name in ordered if name not in found]
            found.update(zip(missing, self._map(self._read, missing)))
        except (GitHubError, GitError) as exc:
            raise VerificationReadError(f"verification evidence cannot be re-read: {exc}") from exc
        return found

    def _confirm(self, names: set[ReadName]) -> dict[ReadName, Any]:
        """Read used names again and require the same evidence."""
        _count("closing_reads", len(names))
        fresh = self._read_all(names)
        for name in names:
            if not same_evidence(self._responses[name], fresh[name]):
                raise VerificationReadError(f"GitHub evidence changed during verification: {name}")
        # A new comment must agree in its list and in its direct response.
        for name in names & self._direct:
            self._compare_with_list(name, fresh[name], fresh)
        return {name: value for name, value in fresh.items()
                if name in names or not self._needs_direct_read(name)}

    def prefetch(self, names: set[str]) -> None:
        """Read the names of an earlier pass of this command; a failure blocks."""
        pending = {name for name in names if name not in self._responses}
        self._accept(self._read_all(pending) if pending else {})
        self._hinted.update(pending if self.combined else ())
        _count("prefetched_reads", len(pending))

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

        hinted = {name for name in names if name not in self._responses}
        units = {name: unit for name in hinted if (unit := self._unit(name)) is not None}
        if units:
            self._accept(self._combined(units.values()))
            self._command.rest_names.update(name for name in units if name not in self._responses)
        pending = sorted((name for name in hinted if name not in self._responses
                          and not self._needs_direct_read(name)), key=str)
        found = [(name, value) for name, (ok, value) in zip(pending, self._map(read, pending)) if ok]
        self._responses.update(found)
        self._hinted.update(name for name in hinted if name in self._responses)
        _count("prefetched_reads", len(self._hinted))

    def close(self) -> None:
        """Read every shared mutable result again; a pass never outlives its evidence.

        A hinted result was read before its check asked for it. It is read again
        even after one use, so that an early read never hides a later change. A
        pass with combined reads may start from earlier values, so it reads every
        used result again. Its fresh values may start the next pass.
        """
        shared = {name for name, uses in self._uses.items()
                  if (uses > 1 or name in self._hinted or self.combined) and not self._settled(name)}
        fresh = self._confirm(shared)
        if self._command is not None:
            self._command.confirmed.update(self._direct & shared)
            self._command.objects.setdefault(self._authentication, {}).update(
                (name, value) for name, value in self._responses.items() if _is_git_object(name))
            self._command.carried[self._authentication] = fresh

    def renew(self) -> None:
        """Start the last complete check of this pass from fresh reads.

        Every live result used so far is read again and compared. The fresh
        results serve the rest of the pass, and each one used there is read
        again at close.
        """
        live = {name for name in self._uses if not self._settled(name)}
        fresh = self._confirm(live)
        with self._lock:
            self._earlier |= live
            self._responses = {name: value for name, value in self._responses.items() if self._settled(name)}
            self._responses.update(fresh)
            self._hinted = set(fresh)
            self._uses.clear()

    def live_names(self) -> set[str | BranchRead]:
        return {name for name in self._earlier | set(self._uses)
                if not isinstance(name, GraphRead) and not _is_git_object(name)}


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
    joined = active is not None and active.get_only_repo == github.repo
    client.request = active.request if joined else github.request
    client._graphql = active.graphql if joined and active.combined else github._graphql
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
    doubles and restricted clients keep their own unshared reads. Combined reads
    need the state of a CLI command and one transport for REST and GraphQL.
    """
    if not _shareable(github) or isinstance(
            getattr(github.request, "__self__", None), VerificationReads):
        yield
        return
    names = _NAMES.get() if check is not None else None
    replaced = {name: vars(github)[name] for name in ("request", "_graphql") if name in vars(github)}
    command = _COMMAND.get()
    transport = _transport(github, "request")
    if command is None or transport is None or transport is not _transport(github, "_graphql"):
        command = None
    reads = VerificationReads(
        github.request, graphql=github._graphql if command is not None else None, repository=github.repo,
        command=command,
        key=(github.repo.casefold(), github._admin_config_dir) if command is not None else None)
    reads.get_only_repo = github.repo if get_only else None
    saved_check = check if command is None or check is None else f"{command.command}:{check}"
    try:
        reads.prefetch(set(known_reads or ()))
        if names is not None:
            reads.prefetch_hints(names.hints(github.repo, issue_number, saved_check))
        github.request = reads.request
        if reads.combined:
            github._graphql = reads.graphql
        token = _ACTIVE.set(reads)
        try:
            yield
        finally:
            _ACTIVE.reset(token)
        reads.close()
    finally:
        for name in ("request", "_graphql"):
            vars(github).pop(name, None)
        vars(github).update(replaced)
    if known_reads is not None:
        known_reads.update(name for name in reads.live_names() if isinstance(name, str))
    if names is not None:
        names.record(github.repo, issue_number, saved_check, reads.live_names())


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
        self._recorded: set[str] = set()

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
        return [BranchRead(root, "origin", name.removeprefix(_BRANCH_PREFIX))
                if name.startswith(_BRANCH_PREFIX) else name
                for name in checks.get(check, ())]

    def record(self, repository: str, issue_number: int | None, check: str,
               names: set[str | BranchRead]) -> None:
        if issue_number is None:
            return
        root = str(self._root.resolve())
        texts = {f"{_BRANCH_PREFIX}{name.ref}" if isinstance(name, BranchRead) else name
                 for name in names
                 if not isinstance(name, BranchRead) or (name.root, name.remote) == (root, "origin")}
        checks = self._checks(repository, issue_number)
        self._recorded.add(check)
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
            checks = {check: rows for check, rows in checks.items() if check in self._recorded}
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
