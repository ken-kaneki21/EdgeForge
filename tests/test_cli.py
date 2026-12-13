"""Tests for the EdgeForge command-line interface."""

import io
import unittest
from contextlib import redirect_stdout, redirect_stderr

from edgeforge import __version__
from edgeforge.__main__ import main


class TestCLI(unittest.TestCase):

    def test_version(self):
        output = io.StringIO()

        with redirect_stdout(output):
            with self.assertRaises(SystemExit) as error:
                main(["--version"])

        self.assertEqual(error.exception.code, 0)
        self.assertIn(__version__, output.getvalue())

    def test_help(self):
        output = io.StringIO()

        with redirect_stdout(output):
            with self.assertRaises(SystemExit) as error:
                main(["--help"])

        self.assertEqual(error.exception.code, 0)
        self.assertIn("edgeforge", output.getvalue())

    def test_no_arguments(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = main([])

        self.assertEqual(result, 0)
        self.assertIn("usage:", output.getvalue())

    def test_invalid_argument(self):
        output = io.StringIO()

        with redirect_stderr(output):
            with self.assertRaises(SystemExit) as error:
                main(["--invalid-option"])

        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
