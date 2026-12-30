"""Operation-scoped reads of verified, immutable Git objects."""

from __future__ import annotations

import contextlib
import contextvars
import functools
import hashlib
import re
import threading
from collections import OrderedDict
from concurrent.futures import Future

from .git import GitError, discover_repository, run_git
from .github import GitHub, GitHubError
from .operation_metrics import command_metrics

SHA = re.compile(r"[0-9a-f]{40}")
_current = contextvars.ContextVar("pases_read_operation", default=None)


def _sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _path(path):
    if (not isinstance(path, str) or not path or path.startswith("/")
            or any(part in {"", ".", ".."} for part in path.split("/"))
            or any(char in path for char in "\\\x00\r\n?#:")):
        raise GitHubError("evidence content path is invalid")
    return path.split("/")


def endpoint_kind(endpoint):
    if "/git/commits/" in endpoint:
        return "git_commit"
    if "/git/trees/" in endpoint:
        return "git_tree"
    if "/git/blobs/" in endpoint or "/contents/" in endpoint:
        return "git_blob"
    if "/comments" in endpoint or "/reviews" in endpoint:
        return "history"
    return "live"


def _object_id(kind, raw):
    return hashlib.sha1(kind.encode("ascii") + b" " + str(len(raw)).encode("ascii") + b"\x00" + raw).hexdigest()


class LocalObjects:
    """Git objects already present in a checkout, accepted only by their own hash.

    A miss, a different origin, or any mismatch returns ``None`` so the caller
    reads GitHub. Text conversion by the Git boundary can therefore cause an
    extra GitHub read, but never different bytes.
    """

    def __init__(self, root):
        self.root = root
        self._commits = {}
        self._origin = None

    def _git(self, *args):
        try:
            return run_git(self.root, *args)
        except (GitError, OSError):
            return None

    def _same_repository(self, repository):
        if self._origin is None:
            try:
                self._origin = discover_repository(self.root).casefold()
            except (GitError, OSError):
                self._origin = ""
        return self._origin == repository.casefold()

    def _raw(self, kind, sha):
        """Restore the final newline removed by the Git boundary, or return None."""
        text = self._git("cat-file", kind, sha)
        if text is None:
            return None
        return next((raw for raw in (text.encode("utf-8"), (text + "\n").encode("utf-8"))
                     if _object_id(kind, raw) == sha), None)

    def commit_tree(self, repository, commit):
        """Return the tree of a published commit whose raw bytes match its SHA."""
        if not self._same_repository(repository):
            return None
        if commit not in self._commits:
            tree = None
            if self._git("for-each-ref", "--count=1", "--contains", commit, "refs/remotes/origin"):
                raw = self._raw("commit", commit)
                first = raw.split(b"\n", 1)[0].decode("ascii", "replace") if raw is not None else ""
                if first.startswith("tree ") and _sha(first[5:]):
                    tree = first[5:]
            self._commits[commit] = tree
        return self._commits[commit]

    def tree(self, sha):
        listing = self._git("ls-tree", "-z", sha)
        if listing is None:
            return None
        entries = []
        for item in listing.split("\x00"):
            if item:
                fields, separator, path = item.partition("\t")
                parts = fields.split(" ")
                if not separator or len(parts) != 3:
                    return None
                entries.append({"path": path, "mode": parts[0], "type": parts[1], "sha": parts[2]})
        return {"sha": sha, "truncated": False, "tree": entries}

    def blob(self, sha):
        return self._raw("blob", sha)


class ReadContext:
    def __init__(self, metrics, capacity=4096, byte_limit=64 * 1024 * 1024):
        if capacity < 1 or byte_limit < 1:
            raise ValueError("cache capacity must be positive")
        self.metrics = metrics
        self.capacity = capacity
        self.byte_limit = byte_limit
        self.cache_bytes = 0
        self.cache = OrderedDict()
        self.pending = {}
        self.lock = threading.Lock()
        self.read_slots = threading.BoundedSemaphore(8)
        self.clients = {}
        self.boundaries = {}
        self.restore = []
        self.local = None

    def boundary(self, github):
        with self.lock:
            entry = self.boundaries.setdefault(id(github), (github, object()))
            return entry[1], getattr(github, "_admin_config_dir", None)

    def get(self, key, load):
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                self.metrics.add("immutable_cache_hits")
                return self.cache[key][0]
            future = self.pending.get(key)
            owner = future is None
            if owner:
                future = self.pending[key] = Future()
                self.metrics.add("immutable_cache_misses")
            else:
                self.metrics.add("immutable_cache_hits")
        if not owner:
            return future.result()
        try:
            value = load()
        except BaseException as exc:
            with self.lock:
                del self.pending[key]
                future.set_exception(exc)
            raise
        with self.lock:
            # Bound retained payloads as well as the number of object IDs.
            size = (len(value[1]) + len(value[0]) if isinstance(value, tuple) else
                    len(value) if isinstance(value, bytes) else
                    sum(len(name.encode("utf-8")) + 64 for name in value)
                    if isinstance(value, dict) else len(value))
            if size <= self.byte_limit:
                self.cache[key] = (value, size)
                self.cache_bytes += size
                while len(self.cache) > self.capacity or self.cache_bytes > self.byte_limit:
                    _, (_, removed) = self.cache.popitem(last=False)
                    self.cache_bytes -= removed
                    self.metrics.add("immutable_cache_evictions")
            del self.pending[key]
            future.set_result(value)
        return value

    def client(self, github):
        if isinstance(github, ObjectReader):
            return github
        # ReadOnlyGitHub verifies its unmodified instance and exact type.
        if type(github) is not GitHub:
            return github
        key = id(github)
        if key not in self.clients:
            # GitHub methods call self.request internally. Instrument that boundary
            # so live reads and writes remain visible without changing transport.
            reader = ObjectReader(github, self)
            original = github.request

            def request(method, endpoint, payload=None):
                return self.request(original, method, endpoint, payload)

            for name, replacement in (("request", request),
                                      ("regular_content_at_ref", reader.regular_content_at_ref),
                                      ("regular_blob_sha_at_ref", reader.regular_blob_sha_at_ref)):
                self.restore.append((github, name, name in vars(github), vars(github).get(name)))
                setattr(github, name, replacement)
            self.clients[key] = github
        return self.clients[key]

    def request(self, request, method, endpoint, payload=None):
        if method.upper() != "GET":
            return request(method, endpoint, payload)
        self.metrics.add("github_gets")
        self.metrics.add("github_get_" + endpoint_kind(endpoint))
        with self.read_slots:
            return request(method, endpoint, payload)

    def close(self):
        for github, name, had_override, previous in reversed(self.restore):
            if had_override:
                setattr(github, name, previous)
            else:
                delattr(github, name)
        self.restore.clear()


class ObjectReader:
    def __init__(self, github, context):
        self.github = github
        self.context = context

    def __getattr__(self, name):
        return getattr(self.github, name)

    def _object(self, kind, sha, load):
        # A client owns its authentication configuration. Keep a strong client
        # reference in ReadContext.clients for the lifetime of the operation.
        boundary = self.context.boundary(self.github)
        return self.context.get((self.github.repo.casefold(), boundary, kind, sha), load)

    def _fetch(self, endpoint):
        # Real clients already count requests at their transport boundary.
        if isinstance(self.github, GitHub):
            return self.github.request("GET", endpoint)
        return self.context.request(self.github.request, "GET", endpoint)

    def _local_tree_of(self, commit):
        local = self.context.local
        return local.commit_tree(self.github.repo, commit) if local is not None else None

    def _root(self, commit):
        def load():
            tree_sha = self._local_tree_of(commit)
            if tree_sha is not None:
                self.context.metrics.add("local_git_objects")
                return tree_sha
            row = self._fetch(f"{self.github.prefix}/git/commits/{commit}")
            tree = row.get("tree") if isinstance(row, dict) else None
            if (not isinstance(row, dict) or row.get("sha") != commit
                    or not isinstance(tree, dict) or not _sha(tree.get("sha"))):
                raise GitHubError("evidence commit tree readback is incomplete")
            return tree["sha"]
        return self._object("commit", commit, load)

    @staticmethod
    def _verified_entries(row, sha):
        if (not isinstance(row, dict) or row.get("sha") != sha
                or row.get("truncated") is not False or not isinstance(row.get("tree"), list)):
            raise GitHubError("evidence Git tree readback is incomplete or truncated")
        entries = {}
        modes = {"040000": "tree", "100644": "blob", "100755": "blob",
                 "120000": "blob", "160000": "commit"}
        for entry in row["tree"]:
            if not isinstance(entry, dict):
                raise GitHubError("evidence Git tree entry is malformed")
            path, mode, kind, obj = (entry.get(k) for k in ("path", "mode", "type", "sha"))
            if (not isinstance(path, str) or path in {"", ".", ".."} or "/" in path
                    or "\x00" in path or path in entries or not isinstance(mode, str)
                    or mode not in modes or modes[mode] != kind or not _sha(obj)):
                raise GitHubError("evidence Git tree entry is malformed")
            entries[path] = (mode, kind, obj)
        try:
            ordered = sorted(entries, key=lambda name: (
                name + ("/" if entries[name][1] == "tree" else "")).encode("utf-8"))
            raw = b"".join(entries[name][0].lstrip("0").encode("ascii") + b" "
                           + name.encode("utf-8") + b"\x00" + bytes.fromhex(entries[name][2])
                           for name in ordered)
        except UnicodeError as exc:
            raise GitHubError("evidence Git tree path encoding is invalid") from exc
        actual = hashlib.sha1(b"tree " + str(len(raw)).encode("ascii") + b"\x00" + raw).hexdigest()
        if actual != sha:
            raise GitHubError("evidence Git tree differs from its object ID")
        return entries

    def _tree(self, sha, commit):
        def load():
            # Objects outside a locally verified commit keep the GitHub route.
            if self._local_tree_of(commit) is not None:
                row = self.context.local.tree(sha)
                if row is not None:
                    try:
                        entries = self._verified_entries(row, sha)
                    except GitHubError:
                        pass
                    else:
                        self.context.metrics.add("local_git_objects")
                        return entries
            return self._verified_entries(self._fetch(f"{self.github.prefix}/git/trees/{sha}"), sha)
        return self._object("tree", sha, load)

    def regular_blob_sha_at_ref(self, path, ref):
        parts = _path(path)
        if not _sha(ref):
            raise GitHubError("evidence content ref must be a full commit SHA")
        tree = self._root(ref)
        for index, part in enumerate(parts):
            entry = self._tree(tree, ref).get(part)
            if entry is None:
                raise GitHubError("evidence Git tree path is missing or ambiguous")
            mode, kind, obj = entry
            if index == len(parts) - 1:
                if kind != "blob" or mode not in {"100644", "100755"}:
                    raise GitHubError("evidence path is not a regular file")
                return obj
            if kind != "tree" or mode != "040000":
                raise GitHubError("evidence path contains a non-directory component")
            tree = obj
        raise GitHubError("evidence Git tree path is incomplete")

    def regular_content_at_ref(self, path, ref):
        blob = self.regular_blob_sha_at_ref(path, ref)

        def load():
            # A locally verified commit authenticates every tree on the path by
            # hash, so its blob needs no second association proof.
            if self._local_tree_of(ref) is not None:
                local = self.context.local.blob(blob)
                if local is not None:
                    self.context.metrics.add("local_git_objects")
                    return blob, self._object("blob", blob, lambda: local)
            # The contents endpoint independently resolves the exact commit and
            # path. A valid tree digest alone cannot authenticate the commit to
            # tree association returned by the commit endpoint.
            content = self.github.content_at_ref(path, ref)
            actual = hashlib.sha1(b"blob " + str(len(content)).encode("ascii") + b"\x00" + content).hexdigest()
            if actual != blob:
                raise GitHubError("evidence content differs from its regular Git tree entry")
            verified = self._object("blob", blob, lambda: content)
            if verified != content:
                raise GitHubError("evidence content differs from its cached Git blob")
            return blob, verified
        verified_blob, verified = self._object("verified-path", (ref, path), load)
        # A path proof may outlive the commit or tree cache entries. Recheck
        # the proof against the blob resolved by this read, including hits.
        if verified_blob != blob:
            raise GitHubError("evidence content differs from its regular Git tree entry")
        return verified


@contextlib.contextmanager
def read_operation():
    existing = _current.get()
    if existing is not None:
        yield existing
        return
    with command_metrics() as metrics:
        context = ReadContext(metrics)
        token = _current.set(context)
        try:
            yield context
        finally:
            context.close()
            _current.reset(token)


def use_local_objects(root):
    """Let the current command read published Git objects from one checkout."""
    context = _current.get()
    if context is not None:
        context.local = LocalObjects(root)


def operation_client(github):
    context = _current.get()
    return context.client(github) if context is not None else github


def scoped_reads(function):
    """Share the command context through nested validation calls."""
    @functools.wraps(function)
    def wrapped(github, *args, **kwargs):
        with read_operation() as context:
            context.metrics.stage(function.__name__, 1)
            return function(context.client(github), *args, **kwargs)
    return wrapped
