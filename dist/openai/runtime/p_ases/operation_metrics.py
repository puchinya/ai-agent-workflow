"""Command-scoped diagnostics without recording request or comment bodies."""

from __future__ import annotations

import contextlib
import contextvars
import json
import ntpath
import os
import re
import sys
import threading
import time
from collections import Counter

_lock = threading.RLock()
_active = contextvars.ContextVar("pases_operation_metrics", default=None)
_installed = False
_observers = []


def _arguments(args):
    """Return the program name and arguments of one started process."""
    command = args[1] if len(args) > 1 else ()
    if isinstance(command, (str, bytes)):
        command = [quoted or plain for quoted, plain in
                   re.findall(r'"([^"]*)"|(\S+)', os.fsdecode(command))]
    words = [os.fsdecode(word) for word in command]
    return (ntpath.basename(words[0]).casefold() if words else ""), words[1:]


def remote_access(args):
    """Classify a started process: "rest", "graphql", "write", or None.

    Only the exact read forms of the GitHub transport are reads. Every other use
    of ``gh``, and every ``git push``, counts as a write.
    """
    program, words = _arguments(args)
    if program in {"gh", "gh.exe"}:
        if words[:3] == ["api", "--method", "GET"]:
            return "rest"
        return "graphql" if words[:2] == ["api", "graphql"] else "write"
    return "write" if program in {"git", "git.exe"} and "push" in words else None


def _install():
    global _installed
    with _lock:
        if not _installed:
            sys.addaudithook(_audit)
            _installed = True


@contextlib.contextmanager
def observe_remote_access(observer):
    """Call ``observer`` before each process that reads or writes the remote starts."""
    _install()
    _observers.append(observer)
    try:
        yield
    finally:
        _observers.remove(observer)


def _audit(event, args):
    if event != "subprocess.Popen":
        return
    metrics = _active.get()
    if metrics is None and not _observers:
        return
    access = remote_access(args)
    if access is not None:
        for observer in tuple(_observers):
            observer(access)
        if metrics is not None:
            metrics.add(f"remote_{access}")
    if metrics is None:
        return
    executable = args[0]
    # Windows may report executable=None and a quoted command line.
    if executable is None and len(args) > 1:
        command = args[1]
        if isinstance(command, (str, bytes)):
            match = re.match(r'^\s*(?:"([^"]+)"|([^\s]+))', os.fsdecode(command))
            executable = (match.group(1) or match.group(2)) if match else None
        elif isinstance(command, (list, tuple)) and command:
            executable = command[0]
    if (isinstance(executable, (str, bytes))
            and ntpath.basename(os.fsdecode(executable)).casefold() in {"git", "git.exe"}):
        metrics.add("git_subprocesses")


class OperationMetrics:
    def __init__(self):
        self.started = time.monotonic()
        self.counts = Counter()
        self.lock = threading.Lock()
        self.stage_name = None

    def add(self, name, amount=1):
        with self.lock:
            self.counts[name] += amount

    def stage(self, name, count):
        self.stage_name = name
        if os.environ.get("PASES_OPERATION_DIAGNOSTICS") == "1":
            print(json.dumps({"stage": name, "count": count}), file=sys.stderr, flush=True)

    def report(self):
        with self.lock:
            return {"wall_ms": round((time.monotonic() - self.started) * 1000, 3),
                    "counts": dict(sorted(self.counts.items()))}


def current_metrics():
    return _active.get()


@contextlib.contextmanager
def command_metrics():
    with _lock:
        metrics = _active.get()
        owner = metrics is None
        if owner:
            _install()
            metrics = OperationMetrics()
            token = _active.set(metrics)
    try:
        yield metrics
    finally:
        if owner:
            _active.reset(token)
            if os.environ.get("PASES_OPERATION_DIAGNOSTICS") == "1":
                print(json.dumps({"operation_metrics": metrics.report()}), file=sys.stderr, flush=True)
