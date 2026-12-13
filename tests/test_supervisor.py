"""Process supervision and failure injection tests."""

import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from edgeforge.supervisor import supervise_worker


class TestSupervisor(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)

    def run_worker(
        self,
        code,
        timeout=5,
        stop_reason=None,
    ):
        return supervise_worker(
            [
                sys.executable,
                "-u",
                "-c",
                code,
            ],
            self.root / "stdout.log",
            self.root / "stderr.log",
            timeout_seconds=timeout,
            stop_reason=stop_reason,
            poll_interval=0.05,
        )

    def test_successful_worker(self):
        result = self.run_worker("print('hello')")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.process_terminated)

        self.assertEqual(
            (self.root / "stdout.log").read_text().strip(),
            "hello",
        )

    def test_nonzero_worker_exit(self):
        result = self.run_worker(
            "raise SystemExit(7)"
        )

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.returncode, 7)
        self.assertTrue(result.process_terminated)

    def test_worker_deadline(self):
        result = self.run_worker(
            "import time; time.sleep(60)",
            timeout=0.5,
        )

        self.assertEqual(result.status, "timeout")
        self.assertTrue(result.process_terminated)
        self.assertLess(result.elapsed_seconds, 10)

    def test_cancel_before_launch(self):
        with patch(
            "edgeforge.supervisor.subprocess.Popen"
        ) as launch:

            result = self.run_worker(
                "print('must not execute')",
                stop_reason=lambda: "AC disconnected",
            )

        launch.assert_not_called()

        self.assertEqual(result.status, "cancelled")
        self.assertEqual(result.reason, "AC disconnected")

    def test_cancel_running_worker(self):
        calls = 0

        def reason():
            nonlocal calls
            calls += 1

            if calls >= 4:
                return "RAM below safety threshold"

            return None

        result = self.run_worker(
            "import time; time.sleep(60)",
            stop_reason=reason,
        )

        self.assertEqual(result.status, "cancelled")
        self.assertTrue(result.process_terminated)

        self.assertEqual(
            result.reason,
            "RAM below safety threshold",
        )

    def test_stderr_preserved(self):
        result = self.run_worker(
            "import sys; print('diagnostic', file=sys.stderr)"
        )

        self.assertEqual(result.status, "completed")

        self.assertIn(
            "diagnostic",
            (self.root / "stderr.log").read_text(),
        )

    def test_existing_evidence_preserved(self):
        path = self.root / "stdout.log"
        path.write_text("original evidence")

        with self.assertRaises(FileExistsError):
            self.run_worker("print('new output')")

        self.assertEqual(
            path.read_text(),
            "original evidence",
        )

    def test_invalid_deadline(self):
        with self.assertRaises(ValueError):
            self.run_worker(
                "print('hello')",
                timeout=0,
            )

    def test_nonfinite_deadline(self):
        with self.assertRaises(ValueError):
            self.run_worker(
                "print('hello')",
                timeout=float("nan"),
            )

    def test_same_evidence_path_rejected(self):
        path = self.root / "shared.log"

        with self.assertRaises(ValueError):
            supervise_worker(
                [sys.executable, "-c", "print(1)"],
                path,
                path,
                timeout_seconds=5,
            )


if __name__ == "__main__":
    unittest.main()
