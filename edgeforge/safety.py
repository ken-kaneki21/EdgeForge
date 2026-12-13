"""Conservative resource safety policy for local experiments."""

import math

from dataclasses import dataclass


@dataclass(frozen=True)
class SafetyPolicy:
    ram_warning_mib: float = 3072
    ram_stop_mib: float = 2048

    gpu_warning_c: float = 80
    gpu_stop_c: float = 85

    max_sample_age_seconds: float = 5

    min_disk_free_gib: float = 10

    def __post_init__(self):
        for value in (
            self.ram_warning_mib,
            self.ram_stop_mib,
            self.gpu_warning_c,
            self.gpu_stop_c,
            self.max_sample_age_seconds,
            self.min_disk_free_gib,
        ):
            if not valid_number(value) or value <= 0:
                raise ValueError("Invalid safety threshold")

        if self.ram_stop_mib > self.ram_warning_mib:
            raise ValueError("Invalid RAM threshold ordering")

        if self.gpu_warning_c > self.gpu_stop_c:
            raise ValueError("Invalid GPU threshold ordering")


@dataclass(frozen=True)
class SafetyDecision:
    status: str
    reasons: tuple

    @property
    def should_stop(self):
        return self.status == "stop"


def valid_number(value):
    return (
        type(value) in (int, float)
        and math.isfinite(value)
    )


def evaluate_resources(
    cpu_record,
    gpu_record,
    now_ns,
    policy=None,
):
    policy = policy or SafetyPolicy()

    warnings = []
    stops = []

    for name, record in (
        ("cpu", cpu_record),
        ("gpu", gpu_record),
    ):
        if not isinstance(record, dict):
            stops.append(f"{name}_telemetry_missing")
            continue

        if record.get("status") != "ok":
            stops.append(f"{name}_telemetry_failed")
            continue

        timestamp = record.get("monotonic_ns")

        if type(timestamp) is not int:
            stops.append(f"{name}_timestamp_invalid")
            continue

        age = (now_ns - timestamp) / 1e9

        if age < 0:
            stops.append(f"{name}_timestamp_invalid")
        elif age > policy.max_sample_age_seconds:
            stops.append(f"{name}_telemetry_stale")

    if stops:
        return SafetyDecision("stop", tuple(stops))

    cpu = cpu_record.get("data")
    devices = gpu_record.get("data")

    if not isinstance(cpu, dict):
        stops.append("cpu_data_invalid")
        cpu = {}

    ram = cpu.get("available_ram_mib")

    if not valid_number(ram) or ram < 0:
        stops.append("available_ram_invalid")

    elif ram < policy.ram_stop_mib:
        stops.append("available_ram_below_stop_limit")

    elif ram < policy.ram_warning_mib:
        warnings.append("available_ram_below_warning_limit")

    if not isinstance(devices, list) or not devices:
        stops.append("gpu_data_invalid")
        devices = []

    for device in devices:
        if not isinstance(device, dict):
            stops.append("gpu_record_invalid")
            continue

        index = device.get("device_index", "unknown")
        temperature = device.get("temperature_c")

        if not valid_number(temperature):
            stops.append(f"gpu_{index}_temperature_missing")

        elif temperature >= policy.gpu_stop_c:
            stops.append(f"gpu_{index}_temperature_stop")

        elif temperature >= policy.gpu_warning_c:
            warnings.append(f"gpu_{index}_temperature_warning")

        events = device.get("clock_events")

        if isinstance(events, dict):
            if events.get("software_thermal") is True:
                warnings.append(f"gpu_{index}_software_thermal")

            if events.get("hardware_thermal") is True:
                stops.append(f"gpu_{index}_hardware_thermal")

    if stops:
        return SafetyDecision(
            "stop", tuple(stops + warnings)
        )

    if warnings:
        return SafetyDecision("warning", tuple(warnings))

    return SafetyDecision("continue", ())


def evaluate_disk_space(free_gib, policy=None):
    policy = policy or SafetyPolicy()

    if not valid_number(free_gib) or free_gib < 0:
        return SafetyDecision(
            "stop", ("disk_space_invalid",)
        )

    if free_gib < policy.min_disk_free_gib:
        return SafetyDecision(
            "stop", ("disk_space_below_limit",)
        )

    return SafetyDecision("continue", ())
