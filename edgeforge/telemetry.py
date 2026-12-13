"""Resource telemetry parsing and evidence persistence."""

import csv
import io
import json
import math
import time

from datetime import datetime, timezone
from pathlib import Path

from edgeforge.commands import run_command


SCHEMA_VERSION = "1.0.0"

GPU_FIELDS = (
    "index",
    "temperature.gpu",
    "clocks.sm",
    "clocks.mem",
    "power.draw",
    "utilization.gpu",
    "memory.total",
    "memory.used",
    "memory.free",
    "clocks_event_reasons.active",
    "clocks_event_reasons.gpu_idle",
    "clocks_event_reasons.sw_power_cap",
    "clocks_event_reasons.sw_thermal_slowdown",
    "clocks_event_reasons.hw_thermal_slowdown",
    "clocks_event_reasons.hw_power_brake_slowdown",
)

NUMERIC_FIELDS = {
    "temperature.gpu": "temperature_c",
    "clocks.sm": "core_clock_mhz",
    "clocks.mem": "memory_clock_mhz",
    "power.draw": "power_w",
    "utilization.gpu": "utilization_pct",
    "memory.total": "vram_total_mib",
    "memory.used": "vram_used_mib",
    "memory.free": "vram_free_mib",
}

EVENT_FIELDS = {
    "clocks_event_reasons.gpu_idle": "gpu_idle",
    "clocks_event_reasons.sw_power_cap": "software_power_cap",
    "clocks_event_reasons.sw_thermal_slowdown": "software_thermal",
    "clocks_event_reasons.hw_thermal_slowdown": "hardware_thermal",
    "clocks_event_reasons.hw_power_brake_slowdown": "hardware_power_brake",
}

MISSING_VALUES = {
    "",
    "n/a",
    "[n/a]",
    "not supported",
    "[not supported]",
    "[not available]",
}


def numeric_value(value):
    value = value.strip()

    if value.lower() in MISSING_VALUES:
        return None

    number = float(value)

    if not math.isfinite(number):
        raise ValueError("Nonfinite sensor value")

    return number


def event_value(value):
    value = value.strip().lower()

    if value in MISSING_VALUES:
        return None

    if value == "active":
        return True

    if value == "not active":
        return False

    raise ValueError("Unknown clock event status")


def parse_gpu_telemetry(text):
    records = []
    seen = set()

    for row in csv.reader(io.StringIO(text)):
        if not row:
            continue

        if len(row) != len(GPU_FIELDS):
            raise ValueError("Unexpected GPU telemetry column count")

        values = dict(zip(GPU_FIELDS, map(str.strip, row)))

        index = int(values["index"])

        if index < 0 or index in seen:
            raise ValueError("Invalid or duplicate GPU index")

        seen.add(index)

        record = {
            "device_index": index,
            "missing_fields": {},
            "clock_events": {},
        }

        for source, target in NUMERIC_FIELDS.items():
            number = numeric_value(values[source])
            record[target] = number

            if number is None:
                record["missing_fields"][target] = (
                    "unavailable_or_unsupported"
                )

        mask = values["clocks_event_reasons.active"]

        if mask.lower() in MISSING_VALUES:
            record["clock_event_mask"] = None
            record["missing_fields"]["clock_event_mask"] = (
                "unavailable_or_unsupported"
            )
        else:
            record["clock_event_mask"] = hex(int(mask, 16))

        for source, target in EVENT_FIELDS.items():
            state = event_value(values[source])
            record["clock_events"][target] = state

            if state is None:
                record["missing_fields"][target] = (
                    "unavailable_or_unsupported"
                )

        records.append(record)

    if not records:
        raise ValueError("No GPU telemetry records")

    return records


def gpu_snapshot():
    started = time.perf_counter_ns()

    result = run_command([
        "nvidia-smi",
        "--query-gpu=" + ",".join(GPU_FIELDS),
        "--format=csv,noheader,nounits",
    ], timeout=10)

    sample = {
        "schema_version": SCHEMA_VERSION,
        "source": "nvidia_smi",
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "monotonic_ns": time.perf_counter_ns(),
        "collection_duration_ns": time.perf_counter_ns() - started,
        "status": result.status,
        "devices": None,
    }

    if result.ok:
        try:
            sample["devices"] = parse_gpu_telemetry(result.stdout)
        except (ValueError, TypeError):
            sample["status"] = "invalid_output"

    return sample


class JsonlWriter:
    """Exclusive creation and incremental evidence persistence."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

        self.handle = self.path.open(
            "x", encoding="utf-8", newline="\n"
        )

    def write(self, record):
        line = json.dumps(
            record,
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        )

        self.handle.write(line + "\n")
        self.handle.flush()

    def close(self):
        self.handle.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
