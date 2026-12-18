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


def _audit(event, args):
    metrics = _active.get()
    if event != "subprocess.Popen" or metrics is None:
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
    global _installed
    with _lock:
        metrics = _active.get()
        owner = metrics is None
        if owner:
            if not _installed:
                sys.addaudithook(_audit)
                _installed = True
            metrics = OperationMetrics()
            token = _active.set(metrics)
    try:
        yield metrics
    finally:
        if owner:
            _active.reset(token)
            if os.environ.get("PASES_OPERATION_DIAGNOSTICS") == "1":
                print(json.dumps({"operation_metrics": metrics.report()}), file=sys.stderr, flush=True)
