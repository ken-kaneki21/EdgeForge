"""Integration tests for hardware profile output."""

import io
import json
import tempfile
import unittest

from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from edgeforge.__main__ import main


class TestInspectCLI(unittest.TestCase):

    def setUp(self):
        self.profile = {
            "schema_version": "1.0.0",
            "hardware_fingerprint": "a" * 64,
            "fingerprint_complete": True,
            "static": {},
            "dynamic": {},
            "sources": {},
        }

    def invoke(self, args):
        stdout = io.StringIO()
        stderr = io.StringIO()

        with patch(
            "edgeforge.__main__.inspect_hardware",
            return_value=self.profile,
        ), redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(args)

        return code, stdout.getvalue(), stderr.getvalue()

    def test_json_stdout(self):
        code, stdout, _ = self.invoke(["inspect"])

        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout), self.profile)

    def test_create_output_file(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "profile.json"

            code, _, _ = self.invoke([
                "inspect", "--output", str(output)
            ])

            self.assertEqual(code, 0)
            self.assertEqual(
                json.loads(output.read_text(encoding="utf-8")),
                self.profile,
            )

    def test_existing_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "profile.json"
            output.write_text("original evidence", encoding="utf-8")

            code, _, stderr = self.invoke([
                "inspect", "--output", str(output)
            ])

            self.assertEqual(code, 1)
            self.assertIn("Output error", stderr)
            self.assertEqual(
                output.read_text(encoding="utf-8"),
                "original evidence",
            )

    def test_incomplete_profile_returns_failure(self):
        self.profile["fingerprint_complete"] = False

        code, stdout, _ = self.invoke(["inspect"])

        self.assertEqual(code, 1)
        self.assertFalse(
            json.loads(stdout)["fingerprint_complete"]
        )


if __name__ == "__main__":
    unittest.main()
