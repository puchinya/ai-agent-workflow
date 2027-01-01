from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.process import ProcessError, run_process


class ProcessExecutionTests(unittest.TestCase):
    def test_argv_execution_classifies_exit_code_and_redacts_secrets(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = run_process(
                (sys.executable, "-c", "import sys; print('secret-value'); sys.exit(7)"),
                cwd=Path(temporary), timeout_seconds=2, secrets=("secret-value",),
            )
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.exit_status, 7)
        self.assertIn("[REDACTED]", result.stdout)
        self.assertNotIn("secret-value", result.stdout)

    def test_timeout_and_cancellation_are_distinct_from_exit_status(self):
        with tempfile.TemporaryDirectory() as temporary:
            timed_out = run_process((sys.executable, "-c", "import time; time.sleep(2)"),
                                    cwd=Path(temporary), timeout_seconds=0.1)
            self.assertEqual(timed_out.status, "timed_out")
            self.assertIsNone(timed_out.exit_status)
            cancelled_event = threading.Event()
            cancelled_event.set()
            cancelled = run_process((sys.executable, "-c", "import time; time.sleep(2)"),
                                    cwd=Path(temporary), timeout_seconds=2,
                                    cancel_event=cancelled_event)
            self.assertEqual(cancelled.status, "cancelled")
            self.assertIsNone(cancelled.exit_status)

    def test_an_interrupted_caller_leaves_no_running_command(self):
        started = []
        real = subprocess.Popen

        def start(*arguments, **options):
            started.append(real(*arguments, **options))
            return started[-1]

        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.process.subprocess.Popen", side_effect=start), \
                patch("p_ases.process.time.sleep", side_effect=[KeyboardInterrupt, *[None] * 9**4]), \
                self.assertRaises(KeyboardInterrupt):
            run_process((sys.executable, "-c", "import time; time.sleep(60)"), cwd=Path(temporary), timeout_seconds=60)
        child, = started
        self.assertIsNotNone(child.returncode)
        child.stdout.close()
        child.stderr.close()

    @unittest.skipIf(os.name == "nt", "a Windows runner may have no console that delivers the break signal")
    def test_an_interrupted_command_can_end_its_own_work_first(self):
        real_sleep, real_start = time.sleep, subprocess.Popen
        for handler, status in (("lambda *_: (pathlib.Path('ended').touch(), sys.exit(0))", 0),
                                ("signal.SIG_IGN", -signal.SIGKILL)):
            code = (f"import pathlib, signal, sys, time\nsignal.signal(signal.SIGTERM, {handler})\n"
                    "pathlib.Path('ready').touch()\ntime.sleep(60)\n")
            interrupted, started = [], []
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temporary:
                def sleep(seconds):
                    if not interrupted and (Path(temporary) / "ready").exists():
                        interrupted.append(True)
                        raise KeyboardInterrupt
                    real_sleep(seconds)

                def start(*arguments, **options):
                    started.append(real_start(*arguments, **options))
                    return started[-1]

                with patch("p_ases.process.time.sleep", side_effect=sleep), \
                        patch("p_ases.process.subprocess.Popen", side_effect=start), \
                        self.assertRaises(KeyboardInterrupt):
                    run_process((sys.executable, "-c", code), cwd=Path(temporary), timeout_seconds=60)
                child, = started
                self.assertEqual((status, status == 0), (child.returncode, (Path(temporary) / "ended").exists()))
                child.stdout.close()
                child.stderr.close()

    def test_shell_strings_and_invalid_bounds_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ProcessError):
                run_process("echo unsafe", cwd=Path(temporary), timeout_seconds=1)
            with self.assertRaises(ProcessError):
                run_process((sys.executable,), cwd=Path(temporary), timeout_seconds=601)
            result = run_process((sys.executable, "-c", "print('x' * 100)"),
                                 cwd=Path(temporary), timeout_seconds=1, max_output_bytes=10)
            self.assertTrue(result.output_truncated)
            self.assertLessEqual(len(result.stdout.encode("utf-8")), 10)


if __name__ == "__main__":
    unittest.main()
