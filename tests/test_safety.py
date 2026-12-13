"""Tests for resource safety decisions."""

import unittest

from edgeforge.safety import (
    SafetyPolicy,
    evaluate_resources,
    evaluate_disk_space,
)


NOW = 10_000_000_000


def cpu_sample(ram=5000, timestamp=NOW):
    return {
        "status": "ok",
        "monotonic_ns": timestamp,
        "data": {
            "available_ram_mib": ram,
        },
    }


def gpu_sample(temperature=54, timestamp=NOW):
    return {
        "status": "ok",
        "monotonic_ns": timestamp,
        "data": [{
            "device_index": 0,
            "temperature_c": temperature,
            "clock_events": {
                "software_thermal": False,
                "hardware_thermal": False,
            },
        }],
    }


class TestSafety(unittest.TestCase):

    def test_normal_resources(self):
        result = evaluate_resources(
            cpu_sample(), gpu_sample(), NOW
        )
        self.assertEqual(result.status, "continue")

    def test_ram_warning(self):
        result = evaluate_resources(
            cpu_sample(2500), gpu_sample(), NOW
        )
        self.assertEqual(result.status, "warning")

    def test_ram_stop(self):
        result = evaluate_resources(
            cpu_sample(1500), gpu_sample(), NOW
        )
        self.assertTrue(result.should_stop)

    def test_gpu_warning(self):
        result = evaluate_resources(
            cpu_sample(), gpu_sample(80), NOW
        )
        self.assertEqual(result.status, "warning")

    def test_gpu_stop(self):
        result = evaluate_resources(
            cpu_sample(), gpu_sample(85), NOW
        )
        self.assertTrue(result.should_stop)

    def test_missing_cpu_sample(self):
        result = evaluate_resources(
            None, gpu_sample(), NOW
        )
        self.assertTrue(result.should_stop)

    def test_missing_gpu_sample(self):
        result = evaluate_resources(
            cpu_sample(), None, NOW
        )
        self.assertTrue(result.should_stop)

    def test_stale_telemetry(self):
        result = evaluate_resources(
            cpu_sample(timestamp=NOW - 6_000_000_000),
            gpu_sample(),
            NOW,
        )
        self.assertTrue(result.should_stop)

    def test_future_timestamp(self):
        result = evaluate_resources(
            cpu_sample(timestamp=NOW + 1),
            gpu_sample(),
            NOW,
        )
        self.assertTrue(result.should_stop)

    def test_failed_telemetry(self):
        cpu = cpu_sample()
        cpu["status"] = "read_error"

        result = evaluate_resources(
            cpu, gpu_sample(), NOW
        )
        self.assertTrue(result.should_stop)

    def test_missing_ram(self):
        result = evaluate_resources(
            cpu_sample(None), gpu_sample(), NOW
        )
        self.assertTrue(result.should_stop)

    def test_nonfinite_ram(self):
        result = evaluate_resources(
            cpu_sample(float("nan")), gpu_sample(), NOW
        )
        self.assertTrue(result.should_stop)

    def test_missing_gpu_temperature(self):
        result = evaluate_resources(
            cpu_sample(), gpu_sample(None), NOW
        )
        self.assertTrue(result.should_stop)

    def test_hardware_thermal_event(self):
        gpu = gpu_sample()
        gpu["data"][0]["clock_events"][
            "hardware_thermal"
        ] = True

        result = evaluate_resources(
            cpu_sample(), gpu, NOW
        )
        self.assertTrue(result.should_stop)

    def test_software_thermal_event(self):
        gpu = gpu_sample()
        gpu["data"][0]["clock_events"][
            "software_thermal"
        ] = True

        result = evaluate_resources(
            cpu_sample(), gpu, NOW
        )
        self.assertEqual(result.status, "warning")

    def test_disk_space_pass(self):
        self.assertEqual(
            evaluate_disk_space(39).status, "continue"
        )

    def test_disk_space_stop(self):
        self.assertTrue(
            evaluate_disk_space(8).should_stop
        )

    def test_invalid_policy(self):
        with self.assertRaises(ValueError):
            SafetyPolicy(
                ram_warning_mib=1024,
                ram_stop_mib=2048,
            )

    def test_invalid_policy_nan(self):
        with self.assertRaises(ValueError):
            SafetyPolicy(gpu_stop_c=float("nan"))


if __name__ == "__main__":
    unittest.main()
