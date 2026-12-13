"""Read-only hardware discovery and fingerprinting."""

import csv
import hashlib
import io
import json
import platform
from datetime import datetime, timezone

from edgeforge.commands import run_command


SCHEMA_VERSION = "1.0.0"

WINDOWS_INVENTORY = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

$result = [ordered]@{
    cpu = @(Get-CimInstance Win32_Processor |
        Select-Object Name, NumberOfCores,
            NumberOfLogicalProcessors, L2CacheSize, L3CacheSize)

    memory_modules = @(Get-CimInstance Win32_PhysicalMemory |
        Select-Object Capacity, Speed, ConfiguredClockSpeed,
            Manufacturer, PartNumber, BankLabel)

    os = Get-CimInstance Win32_OperatingSystem |
        Select-Object Caption, Version, BuildNumber,
            OSArchitecture, TotalVisibleMemorySize,
            FreePhysicalMemory

    graphics = @(Get-CimInstance Win32_VideoController |
        Select-Object Name, DriverVersion)

    storage = @(Get-PhysicalDisk |
        Select-Object FriendlyName, MediaType,
            BusType, Size, HealthStatus)
}

$result | ConvertTo-Json -Depth 6 -Compress
"""

GPU_FIELDS = (
    "name",
    "driver_version",
    "memory.total",
    "memory.used",
    "temperature.gpu",
    "clocks.sm",
    "clocks.mem",
    "utilization.gpu",
    "power.draw",
)


def fingerprint(data):
    """Hash a canonical JSON representation."""
    canonical = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def parse_number(value):
    """Convert an available numeric sensor value, otherwise null."""
    value = value.strip()

    if value in ("", "N/A", "[N/A]", "[Not Supported]"):
        return None

    return float(value)


def parse_nvidia_csv(text):
    static = []
    dynamic = []

    for index, row in enumerate(csv.reader(io.StringIO(text))):
        if not row:
            continue

        if len(row) != len(GPU_FIELDS):
            raise ValueError("Unexpected NVIDIA-SMI column count")

        values = dict(zip(GPU_FIELDS, map(str.strip, row)))

        static.append({
            "device_index": index,
            "name": values["name"],
            "driver_version": values["driver_version"],
            "vram_total_mib": parse_number(values["memory.total"]),
        })

        dynamic.append({
            "device_index": index,
            "vram_used_mib": parse_number(values["memory.used"]),
            "temperature_c": parse_number(values["temperature.gpu"]),
            "core_clock_mhz": parse_number(values["clocks.sm"]),
            "memory_clock_mhz": parse_number(values["clocks.mem"]),
            "utilization_pct": parse_number(values["utilization.gpu"]),
            "power_w": parse_number(values["power.draw"]),
        })

    if not static:
        raise ValueError("No GPU records returned")

    return static, dynamic


def collect_windows():
    result = run_command([
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        WINDOWS_INVENTORY,
    ], timeout=60)

    if not result.ok:
        return None, None, result.status

    try:
        data = json.loads(result.stdout)
        os_data = data["os"]

        static = {
            "cpu": data["cpu"],
            "memory_modules": data["memory_modules"],
            "graphics": data["graphics"],
            "storage": [
                {
                    key: value
                    for key, value in disk.items()
                    if key != "HealthStatus"
                }
                for disk in data["storage"]
            ],
            "os": {
                key: value
                for key, value in os_data.items()
                if key != "FreePhysicalMemory"
            },
        }

        dynamic = {
            "available_ram_kib": os_data["FreePhysicalMemory"],
            "storage_health": [
                disk["HealthStatus"] for disk in data["storage"]
            ],
        }

        return static, dynamic, "ok"

    except (ValueError, KeyError, TypeError):
        return None, None, "invalid_output"


def collect_nvidia():
    result = run_command([
        "nvidia-smi",
        "--query-gpu=" + ",".join(GPU_FIELDS),
        "--format=csv,noheader,nounits",
    ], timeout=15)

    if not result.ok:
        return None, None, result.status

    try:
        static, dynamic = parse_nvidia_csv(result.stdout)
        return static, dynamic, "ok"

    except (ValueError, KeyError):
        return None, None, "invalid_output"


def inspect_hardware():
    if platform.system() == "Windows":
        windows, windows_dynamic, windows_status = collect_windows()
    else:
        windows = None
        windows_dynamic = None
        windows_status = "unsupported_platform"

    nvidia, nvidia_dynamic, nvidia_status = collect_nvidia()

    static = {
        "platform": platform.system(),
        "machine": platform.machine(),
        "windows": windows,
        "nvidia_gpus": nvidia,
    }

    # Physical hardware identity is separated from driver/OS versions.
    identity = {
        "machine": platform.machine(),
        "cpu": windows["cpu"] if windows else None,
        "memory_modules": windows["memory_modules"] if windows else None,
        "graphics": (
            sorted(device["Name"] for device in windows["graphics"])
            if windows else None
        ),
        "storage": (
            sorted(
                windows["storage"],
                key=lambda item: json.dumps(item, sort_keys=True),
            )
            if windows else None
        ),
        "nvidia_gpus": (
            sorted(
                [
                    {
                        "name": gpu["name"],
                        "vram_total_mib": gpu["vram_total_mib"],
                    }
                    for gpu in nvidia
                ],
                key=lambda item: json.dumps(item, sort_keys=True),
            )
            if nvidia else None
        ),
    }

    if identity["memory_modules"]:
        identity["memory_modules"] = sorted(
            identity["memory_modules"],
            key=lambda item: json.dumps(item, sort_keys=True),
        )

    if identity["cpu"]:
        identity["cpu"] = sorted(
            identity["cpu"],
            key=lambda item: json.dumps(item, sort_keys=True),
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "hardware_fingerprint": fingerprint(identity),
        "fingerprint_complete": (
            windows_status == "ok" and nvidia_status == "ok"
        ),
        "static": static,
        "dynamic": {
            "windows": windows_dynamic,
            "nvidia_gpus": nvidia_dynamic,
            "cpu_temperature_c": None,
        },
        "sources": {
            "windows_cim": windows_status,
            "nvidia_smi": nvidia_status,
            "cpu_temperature": "no_validated_sensor",
        },
    }
