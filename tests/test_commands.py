"""Tests for bounded command execution."""

import sys
import unittest

from edgeforge.commands import run_command


class TestCommands(unittest.TestCase):

    def test_success(self):
        result = run_command([
            sys.executable, "-c", "print('hello')"
        ])

        self.assertTrue(result.ok)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "hello")

    def test_nonzero_exit(self):
        result = run_command([
            sys.executable, "-c", "raise SystemExit(7)"
        ])

        self.assertFalse(result.ok)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(result.status, "failed")

    def test_missing_executable(self):
        result = run_command([
            "edgeforge_missing_executable_94731"
        ])

        self.assertEqual(result.status, "not_found")
        self.assertIsNone(result.returncode)

    def test_timeout(self):
        result = run_command([
            sys.executable, "-c",
            "import time; time.sleep(5)"
        ], timeout=0.5)

        self.assertEqual(result.status, "timeout")
        self.assertIsNone(result.returncode)

    def test_empty_arguments(self):
        with self.assertRaises(ValueError):
            run_command([])

    def test_string_arguments(self):
        with self.assertRaises(ValueError):
            run_command("not an argument sequence")

    def test_invalid_timeout(self):
        with self.assertRaises(ValueError):
            run_command([sys.executable], timeout=0)


if __name__ == "__main__":
    unittest.main()
