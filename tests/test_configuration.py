"""Regression tests for configurable inference and sampling."""

import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from edgeforge.transport import build_payload
from edgeforge.sampler import (
    gpu_command,
    create_gpu_sampler,
)
from edgeforge.inference_worker import main


class TestConfiguration(unittest.TestCase):

    def test_default_payload_unchanged(self):
        options = build_payload("test", "hello")["options"]

        self.assertEqual(options, {
            "num_ctx": 2048,
            "num_predict": 64,
            "temperature": 0,
            "seed": 42,
        })

    def test_explicit_inference_settings(self):
        options = build_payload(
            "test",
            "hello",
            num_thread=6,
            num_gpu=11,
            num_batch=512,
        )["options"]

        self.assertEqual(options["num_thread"], 6)
        self.assertEqual(options["num_gpu"], 11)
        self.assertEqual(options["num_batch"], 512)

    def test_partial_override(self):
        options = build_payload(
            "test",
            "hello",
            num_thread=12,
        )["options"]

        self.assertEqual(options["num_thread"], 12)
        self.assertNotIn("num_gpu", options)

    def test_cpu_only_configuration(self):
        options = build_payload(
            "test",
            "hello",
            num_gpu=0,
        )["options"]

        self.assertEqual(options["num_gpu"], 0)

    def test_invalid_threads(self):
        for value in (0, -1, True, 1.5, 257):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    build_payload(
                        "test", "hello",
                        num_thread=value
                    )

    def test_invalid_gpu_layers(self):
        for value in (-1, True, 1.5, 257):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    build_payload(
                        "test", "hello",
                        num_gpu=value
                    )

    def test_invalid_batch(self):
        for value in (0, -1, True, 1.5, 2049):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    build_payload(
                        "test", "hello",
                        num_batch=value
                    )

    def test_default_gpu_interval(self):
        self.assertEqual(gpu_command()[-1], "1000")

    def test_compensated_gpu_interval(self):
        self.assertEqual(gpu_command(875)[-1], "875")

    def test_sampler_receives_interval(self):
        sampler = create_gpu_sampler(875)
        self.assertEqual(sampler.args[-1], "875")
        self.assertIsNone(sampler.process)

    def test_invalid_gpu_interval(self):
        for value in (0, 499, 5001, True, 875.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    gpu_command(value)

    def test_worker_forwards_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            request = root / "request.json"

            request.write_text(
                json.dumps({
                    "model": "test",
                    "prompt": "hello",
                    "num_predict": 64,
                    "num_thread": 12,
                    "num_gpu": 11,
                    "num_batch": 512,
                }),
                encoding="utf-8",
            )

            with patch(
                "edgeforge.inference_worker.StreamingTransport"
            ) as transport:

                generate = transport.return_value.generate
                generate.return_value = {"completed": True}

                status = main([
                    "--request", str(request),
                    "--events", str(root / "events.jsonl"),
                    "--summary", str(root / "summary.json"),
                ])

                self.assertEqual(status, 0)

                kwargs = generate.call_args.kwargs

                self.assertEqual(kwargs["num_thread"], 12)
                self.assertEqual(kwargs["num_gpu"], 11)
                self.assertEqual(kwargs["num_batch"], 512)


if __name__ == "__main__":
    unittest.main()
