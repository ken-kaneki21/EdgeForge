"""Windows CPU and memory telemetry."""

import json
import math


COUNTER_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

$Counters = @(
    '\Processor Information(_Total)\% Processor Performance',
    '\Processor Information(_Total)\% Processor Utility',
    '\Processor Information(_Total)\% Processor Time',
    '\Memory\Available MBytes',
    '\Memory\Pages Input/sec',
    '\Memory\Pages Output/sec'
)

Get-Counter -Counter $Counters -SampleInterval 1 -Continuous |
    ForEach-Object {
        $Values = [ordered]@{}

        foreach ($Sample in $_.CounterSamples) {
            $Key = ($Sample.Path.Split('\')[-1]).ToLowerInvariant()

            if ($Sample.Status -eq 0 -or $Sample.Status -eq 1) {
                $Values[$Key] = $Sample.CookedValue
            } else {
                $Values[$Key] = $null
            }
        }

        $Result = @{
            timestamp_utc = $_.Timestamp.ToUniversalTime().ToString('o')
            counters = $Values
        }

        [Console]::WriteLine(
            ($Result | ConvertTo-Json -Depth 4 -Compress)
        )
        [Console]::Out.Flush()
    }
"""

CPU_FIELDS = {
    "% processor performance": "processor_performance_pct",
    "% processor utility": "processor_utility_pct",
    "% processor time": "processor_time_pct",
    "available mbytes": "available_ram_mib",
    "pages input/sec": "pages_input_per_second",
    "pages output/sec": "pages_output_per_second",
}


def cpu_command():
    return [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        COUNTER_SCRIPT,
    ]


def parse_cpu_sample(line):
    raw = json.loads(line)

    if not isinstance(raw, dict):
        raise ValueError("Expected CPU telemetry object")

    counters = raw.get("counters")
    timestamp = raw.get("timestamp_utc")

    if not isinstance(counters, dict):
        raise ValueError("Missing CPU counters")

    if not isinstance(timestamp, str) or not timestamp:
        raise ValueError("Missing source timestamp")

    record = {
        "source_timestamp_utc": timestamp,
        "missing_fields": {},
        "cpu_temperature_c": None,
    }

    record["missing_fields"]["cpu_temperature_c"] = (
        "no_validated_sensor"
    )

    for source, target in CPU_FIELDS.items():
        value = counters.get(source)

        if value is None:
            record[target] = None
            record["missing_fields"][target] = (
                "counter_unavailable"
            )
            continue

        if type(value) not in (int, float):
            raise ValueError(f"Invalid counter: {source}")

        if not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid counter: {source}")

        record[target] = float(value)

    return record
