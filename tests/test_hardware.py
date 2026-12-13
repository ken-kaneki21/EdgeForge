"""Tests for hardware parsing and identity."""

import unittest
from unittest.mock import patch

from edgeforge.hardware import (
    fingerprint,
    parse_number,
    parse_nvidia_csv,
    inspect_hardware,
)


class TestHardware(unittest.TestCase):

    def test_fingerprint_deterministic(self):
        self.assertEqual(
            fingerprint({"a": 1, "b": 2}),
            fingerprint({"b": 2, "a": 1}),
        )

    def test_fingerprint_changes(self):
        self.assertNotEqual(
            fingerprint({"memory": 16}),
            fingerprint({"memory": 32}),
        )

    def test_numeric_value(self):
        self.assertEqual(parse_number(" 8.41 "), 8.41)

    def test_missing_value(self):
        self.assertIsNone(parse_number("N/A"))
        self.assertIsNone(parse_number("[Not Supported]"))

    def test_gpu_parsing(self):
        static, dynamic = parse_nvidia_csv(
            "NVIDIA GeForce GTX 1650, 610.91, "
            "4096, 1283, 54, 465, 779, 4, 8.41"
        )

        self.assertEqual(static[0]["vram_total_mib"], 4096)
        self.assertEqual(dynamic[0]["temperature_c"], 54)
        self.assertEqual(dynamic[0]["power_w"], 8.41)

    def test_missing_gpu_sensor(self):
        _, dynamic = parse_nvidia_csv(
            "Test GPU, 1.0, 4096, 100, "
            "N/A, 465, 779, 4, N/A"
        )

        self.assertIsNone(dynamic[0]["temperature_c"])
        self.assertIsNone(dynamic[0]["power_w"])

    def test_invalid_gpu_output(self):
        with self.assertRaises(ValueError):
            parse_nvidia_csv("malformed output")

    def test_empty_gpu_output(self):
        with self.assertRaises(ValueError):
            parse_nvidia_csv("")

    def test_dynamic_state_does_not_change_identity(self):
        static_gpu = [{
            "device_index": 0,
            "name": "Test GPU",
            "driver_version": "1.0",
            "vram_total_mib": 4096,
        }]

        with patch(
            "edgeforge.hardware.platform.system",
            return_value="Windows",
        ), patch(
            "edgeforge.hardware.collect_windows",
            return_value=(None, None, "not_found"),
        ), patch(
            "edgeforge.hardware.collect_nvidia",
            side_effect=[
                (static_gpu, [{"temperature_c": 40}], "ok"),
                (static_gpu, [{"temperature_c": 70}], "ok"),
            ],
        ):
            first = inspect_hardware()
            second = inspect_hardware()

        self.assertEqual(
            first["hardware_fingerprint"],
            second["hardware_fingerprint"],
        )

        self.assertNotEqual(
            first["dynamic"],
            second["dynamic"],
        )


if __name__ == "__main__":
    unittest.main()
