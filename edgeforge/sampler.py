"""Persistent, bounded resource telemetry processes."""

import queue
import subprocess
import threading
import time

from datetime import datetime, timezone

from edgeforge.cpu_telemetry import (
    cpu_command,
    parse_cpu_sample,
)
from edgeforge.telemetry import (
    GPU_FIELDS,
    parse_gpu_telemetry,
)


def gpu_command(interval_ms=1000):
    if type(interval_ms) is not int or not 500 <= interval_ms <= 5000:
        raise ValueError("Invalid GPU sampling interval")
    return [
        "nvidia-smi",
        "--query-gpu=" + ",".join(GPU_FIELDS),
        "--format=csv,noheader,nounits",
        "-lms",
        str(interval_ms),
    ]


class PersistentSampler:

    def __init__(self, source, args, parser, queue_size=256):
        self.source = source
        self.args = args
        self.parser = parser

        self.samples = queue.Queue(maxsize=queue_size)
        self.stop_event = threading.Event()

        self.process = None
        self.reader = None
        self.sequence = 0
        self.dropped_samples = 0

    def start(self):
        if self.process is not None:
            raise RuntimeError("Sampler already started")

        self.process = subprocess.Popen(
            self.args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            shell=False,
        )

        self.reader = threading.Thread(
            target=self._read,
            name=f"edgeforge-{self.source}",
            daemon=True,
        )

        self.reader.start()
        return self

    def _emit(self, status, data=None, reason=None):
        record = {
            "schema_version": "1.0.0",
            "source": self.source,
            "sequence": self.sequence,
            "collected_at_utc": (
                datetime.now(timezone.utc).isoformat()
            ),
            "monotonic_ns": time.perf_counter_ns(),
            "status": status,
            "data": data,
            "reason": reason,
        }

        self.sequence += 1

        try:
            self.samples.put_nowait(record)
        except queue.Full:
            self.dropped_samples += 1

    def _read(self):
        try:
            for line in self.process.stdout:
                if self.stop_event.is_set():
                    break

                line = line.strip()

                if not line:
                    continue

                try:
                    data = self.parser(line)
                    self._emit("ok", data=data)

                except (ValueError, TypeError, KeyError):
                    self._emit(
                        "invalid_output",
                        reason="Telemetry parsing failed",
                    )

            if not self.stop_event.is_set():
                self._emit(
                    "process_ended",
                    reason="Telemetry stream ended unexpectedly",
                )

        except (OSError, ValueError):
            if not self.stop_event.is_set():
                self._emit(
                    "read_error",
                    reason="Telemetry stream read failed",
                )

    def get(self, timeout=0.1):
        try:
            return self.samples.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self):
        self.stop_event.set()

        if self.process is None:
            return

        if self.process.poll() is None:
            self.process.terminate()

            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)

        if self.reader is not None:
            self.reader.join(timeout=5)

            if self.reader.is_alive():
                raise RuntimeError(
                    "Telemetry reader did not terminate"
                )

        if self.process.stdout is not None:
            self.process.stdout.close()

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


def create_cpu_sampler():
    return PersistentSampler(
        "windows_cpu",
        cpu_command(),
        parse_cpu_sample,
    )


def create_gpu_sampler(interval_ms=1000):
    return PersistentSampler(
        "nvidia_smi",
        gpu_command(interval_ms),
        parse_gpu_telemetry,
    )
