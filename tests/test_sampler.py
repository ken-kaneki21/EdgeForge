"""Tests for CPU telemetry and persistent monitoring."""

import json
import sys
import unittest

from edgeforge.cpu_telemetry import parse_cpu_sample
from edgeforge.sampler import PersistentSampler


def cpu_fixture():
    return {
        "timestamp_utc": "2026-12-07T19:00:00Z",
        "counters": {
            "% processor performance": 109.59,
            "% processor utility": 6.84,
            "% processor time": 3.19,
            "available mbytes": 5179,
            "pages input/sec": 0,
            "pages output/sec": 0,
        },
    }


class TestCPUTelemetry(unittest.TestCase):

    def test_valid_sample(self):
        record = parse_cpu_sample(json.dumps(cpu_fixture()))

        self.assertEqual(
            record["processor_performance_pct"], 109.59
        )
        self.assertEqual(record["available_ram_mib"], 5179)

    def test_missing_cpu_temperature(self):
        record = parse_cpu_sample(json.dumps(cpu_fixture()))

        self.assertIsNone(record["cpu_temperature_c"])
        self.assertIn(
            "cpu_temperature_c", record["missing_fields"]
        )

    def test_missing_counter(self):
        raw = cpu_fixture()
        del raw["counters"]["available mbytes"]

        record = parse_cpu_sample(json.dumps(raw))

        self.assertIsNone(record["available_ram_mib"])
        self.assertIn(
            "available_ram_mib", record["missing_fields"]
        )

    def test_invalid_counter(self):
        raw = cpu_fixture()
        raw["counters"]["available mbytes"] = "invalid"

        with self.assertRaises(ValueError):
            parse_cpu_sample(json.dumps(raw))

    def test_nonfinite_counter(self):
        raw = cpu_fixture()
        raw["counters"]["available mbytes"] = float("nan")

        with self.assertRaises(ValueError):
            parse_cpu_sample(json.dumps(raw))

    def test_negative_counter(self):
        raw = cpu_fixture()
        raw["counters"]["available mbytes"] = -1

        with self.assertRaises(ValueError):
            parse_cpu_sample(json.dumps(raw))

    def test_invalid_json(self):
        with self.assertRaises(ValueError):
            parse_cpu_sample("not json")


class TestPersistentSampler(unittest.TestCase):

    def test_collect_and_cleanup(self):
        args = [
            sys.executable,
            "-u",
            "-c",
            "import time; print(123, flush=True); time.sleep(60)",
        ]

        with PersistentSampler("test", args, int) as sampler:
            record = sampler.get(timeout=5)

            self.assertIsNotNone(record)
            self.assertEqual(record["status"], "ok")
            self.assertEqual(record["data"], 123)
            self.assertEqual(record["sequence"], 0)

        self.assertIsNotNone(sampler.process.poll())
        self.assertFalse(sampler.reader.is_alive())

    def test_invalid_output(self):
        args = [
            sys.executable,
            "-u",
            "-c",
            "import time; print('bad'); time.sleep(60)",
        ]

        with PersistentSampler("test", args, int) as sampler:
            record = sampler.get(timeout=5)

            self.assertIsNotNone(record)
            self.assertEqual(
                record["status"], "invalid_output"
            )

    def test_sequence_numbers(self):
        args = [
            sys.executable,
            "-u",
            "-c",
            "print(10); print(20); print(30)",
        ]

        with PersistentSampler("test", args, int) as sampler:
            records = [
                sampler.get(timeout=5)
                for _ in range(3)
            ]

        self.assertEqual(
            [record["sequence"] for record in records],
            [0, 1, 2],
        )

    def test_unexpected_process_exit(self):
        args = [
            sys.executable,
            "-c",
            "raise SystemExit(7)",
        ]

        with PersistentSampler("test", args, int) as sampler:
            record = sampler.get(timeout=5)

            self.assertIsNotNone(record)
            self.assertEqual(
                record["status"], "process_ended"
            )


if __name__ == "__main__":
    unittest.main()
