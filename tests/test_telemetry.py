"""Tests for telemetry parsing and evidence persistence."""

import json
import tempfile
import unittest

from pathlib import Path

from edgeforge.telemetry import (
    JsonlWriter,
    numeric_value,
    event_value,
    parse_gpu_telemetry,
)


SAMPLE = (
    "0, 54, 465, 779, 8.41, 4, "
    "4096, 1283, 2658, 0x0000000000000001, "
    "Active, Not Active, Not Active, Not Active, Not Active"
)


class TestTelemetry(unittest.TestCase):

    def test_numeric_value(self):
        self.assertEqual(numeric_value("8.41"), 8.41)

    def test_missing_numeric_value(self):
        self.assertIsNone(numeric_value("N/A"))

    def test_nonfinite_value(self):
        with self.assertRaises(ValueError):
            numeric_value("NaN")

    def test_event_values(self):
        self.assertTrue(event_value("Active"))
        self.assertFalse(event_value("Not Active"))
        self.assertIsNone(event_value("N/A"))

    def test_invalid_event(self):
        with self.assertRaises(ValueError):
            event_value("unknown")

    def test_gpu_record(self):
        record = parse_gpu_telemetry(SAMPLE)[0]

        self.assertEqual(record["temperature_c"], 54)
        self.assertEqual(record["power_w"], 8.41)
        self.assertTrue(record["clock_events"]["gpu_idle"])
        self.assertFalse(record["clock_events"]["software_thermal"])

    def test_reported_free_memory_preserved(self):
        record = parse_gpu_telemetry(SAMPLE)[0]

        self.assertEqual(record["vram_free_mib"], 2658)

    def test_missing_sensor_reason(self):
        sample = SAMPLE.replace("8.41", "N/A")
        record = parse_gpu_telemetry(sample)[0]

        self.assertIsNone(record["power_w"])
        self.assertIn("power_w", record["missing_fields"])

    def test_invalid_column_count(self):
        with self.assertRaises(ValueError):
            parse_gpu_telemetry("0, 54")

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            parse_gpu_telemetry("")

    def test_duplicate_gpu_index(self):
        with self.assertRaises(ValueError):
            parse_gpu_telemetry(SAMPLE + "\n" + SAMPLE)

    def test_jsonl_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.jsonl"

            with JsonlWriter(path) as writer:
                writer.write({"sequence": 0})
                writer.write({"sequence": 1})

            records = [
                json.loads(line)
                for line in path.read_text(
                    encoding="utf-8"
                ).splitlines()
            ]

            self.assertEqual(
                records,
                [{"sequence": 0}, {"sequence": 1}],
            )

    def test_existing_evidence_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.jsonl"
            path.write_text("existing", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                JsonlWriter(path)

            self.assertEqual(
                path.read_text(encoding="utf-8"),
                "existing",
            )

    def test_invalid_json_not_written(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.jsonl"

            with JsonlWriter(path) as writer:
                with self.assertRaises(ValueError):
                    writer.write({"value": float("nan")})

            self.assertEqual(
                path.read_text(encoding="utf-8"),
                "",
            )


if __name__ == "__main__":
    unittest.main()
