"""Tests for inference worker evidence handling."""

import io
import json
import tempfile
import unittest

from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from edgeforge.inference_worker import main


class TestInferenceWorker(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)

        self.request = self.root / "request.json"
        self.events = self.root / "events.jsonl"
        self.summary = self.root / "summary.json"

        self.request.write_text(
            json.dumps({
                "model": "test:latest",
                "prompt": "Test prompt",
                "num_predict": 64,
            }),
            encoding="utf-8",
        )

    def invoke(self):
        with redirect_stdout(io.StringIO()), \
             redirect_stderr(io.StringIO()):

            return main([
                "--request", str(self.request),
                "--events", str(self.events),
                "--summary", str(self.summary),
            ])

    def test_successful_evidence(self):
        expected = {
            "completed": True,
            "eval_count": 5,
        }

        def fake_generate(**kwargs):
            kwargs["on_event"]({
                "sequence": 0,
                "done": True,
            })

            return expected

        with patch(
            "edgeforge.inference_worker.StreamingTransport"
        ) as transport:

            transport.return_value.generate.side_effect = (
                fake_generate
            )

            self.assertEqual(self.invoke(), 0)

        self.assertEqual(
            json.loads(
                self.summary.read_text(encoding="utf-8")
            ),
            expected,
        )

        event = json.loads(
            self.events.read_text(encoding="utf-8")
        )

        self.assertEqual(event["sequence"], 0)

    def test_failure_preserves_partial_evidence(self):

        def fake_generate(**kwargs):
            kwargs["on_event"]({
                "sequence": 0,
                "done": False,
            })

            raise RuntimeError("Injected failure")

        with patch(
            "edgeforge.inference_worker.StreamingTransport"
        ) as transport:

            transport.return_value.generate.side_effect = (
                fake_generate
            )

            self.assertEqual(self.invoke(), 1)

        self.assertTrue(self.events.exists())
        self.assertFalse(self.summary.exists())

    def test_invalid_request(self):
        self.request.write_text(
            "invalid JSON", encoding="utf-8"
        )

        with patch(
            "edgeforge.inference_worker.StreamingTransport"
        ) as transport:

            self.assertEqual(self.invoke(), 1)
            transport.assert_not_called()

    def test_unexpected_request_fields(self):
        self.request.write_text(
            json.dumps({"model": "test", "extra": True}),
            encoding="utf-8",
        )

        with patch(
            "edgeforge.inference_worker.StreamingTransport"
        ) as transport:

            self.assertEqual(self.invoke(), 1)
            transport.assert_not_called()

    def test_existing_summary_preserved(self):
        self.summary.write_text(
            "original", encoding="utf-8"
        )

        with patch(
            "edgeforge.inference_worker.StreamingTransport"
        ) as transport:

            self.assertEqual(self.invoke(), 1)
            transport.assert_not_called()

        self.assertEqual(
            self.summary.read_text(encoding="utf-8"),
            "original",
        )


if __name__ == "__main__":
    unittest.main()
