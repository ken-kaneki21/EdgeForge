"""Validated streaming inference records."""

import json
import math
import time

from datetime import datetime, timezone


MAX_LINE_BYTES = 1024 * 1024


class StreamProtocolError(RuntimeError):
    pass


def parse_stream_line(raw):
    if not isinstance(raw, bytes):
        raise StreamProtocolError("Expected bytes")

    if len(raw) > MAX_LINE_BYTES:
        raise StreamProtocolError("Stream line too large")

    try:
        record = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise StreamProtocolError("Invalid stream JSON") from exc

    if not isinstance(record, dict):
        raise StreamProtocolError("Expected JSON object")

    if record.get("error"):
        raise StreamProtocolError("Runtime reported an error")

    if type(record.get("done")) is not bool:
        raise StreamProtocolError("Missing completion indicator")

    if not isinstance(record.get("response", ""), str):
        raise StreamProtocolError("Invalid response text")

    if not isinstance(record.get("thinking", ""), str):
        raise StreamProtocolError("Invalid thinking text")

    return record


def validate_final_metrics(record):
    if record.get("done") is not True:
        raise StreamProtocolError("Incomplete generation")

    metrics = {}

    fields = (
        "total_duration",
        "load_duration",
        "prompt_eval_count",
        "prompt_eval_duration",
        "eval_count",
        "eval_duration",
    )

    for field in fields:
        value = record.get(field)

        if type(value) is not int or value < 0:
            raise StreamProtocolError(
                f"Invalid final metric: {field}"
            )

        metrics[field] = value

    if metrics["eval_count"] <= 0:
        raise StreamProtocolError("No generated tokens")

    if metrics["eval_duration"] <= 0:
        raise StreamProtocolError("Invalid generation duration")

    if (
        metrics["prompt_eval_count"] > 0
        and metrics["prompt_eval_duration"] <= 0
    ):
        raise StreamProtocolError("Invalid prompt duration")

    metrics["decode_tokens_per_second"] = (
        metrics["eval_count"] * 1e9
        / metrics["eval_duration"]
    )

    metrics["prefill_tokens_per_second"] = (
        metrics["prompt_eval_count"] * 1e9
        / metrics["prompt_eval_duration"]
        if metrics["prompt_eval_duration"] > 0
        else None
    )

    return metrics


class StreamAccumulator:

    def __init__(self, request_started_ns):
        if type(request_started_ns) is not int:
            raise ValueError("Invalid request timestamp")

        self.request_started_ns = request_started_ns
        self.last_event_ns = request_started_ns
        self.first_output_ns = None

        self.chunk_count = 0
        self.output_chunk_count = 0

        self.completed = False
        self.final_metrics = None
        self.final_event_ns = None
        self.done_reason = None

    def add(self, record, received_ns=None):
        if self.completed:
            raise StreamProtocolError(
                "Data received after completion"
            )

        if received_ns is None:
            received_ns = time.perf_counter_ns()

        if (
            type(received_ns) is not int
            or received_ns < self.last_event_ns
        ):
            raise StreamProtocolError(
                "Non-monotonic event timestamp"
            )

        response = record.get("response", "")
        thinking = record.get("thinking", "")

        final_metrics = None

        if record["done"]:
            final_metrics = validate_final_metrics(record)

        sequence = self.chunk_count

        if response:
            self.output_chunk_count += 1

            if self.first_output_ns is None:
                self.first_output_ns = received_ns

        self.chunk_count += 1
        self.last_event_ns = received_ns

        if record["done"]:
            self.final_metrics = final_metrics
            self.completed = True
            self.final_event_ns = received_ns
            self.done_reason = record.get("done_reason")

        return {
            "schema_version": "1.0.0",
            "sequence": sequence,
            "monotonic_ns": received_ns,
            "collected_at_utc": (
                datetime.now(timezone.utc).isoformat()
            ),
            "response_characters": len(response),
            "thinking_characters": len(thinking),
            "done": record["done"],
        }

    def summary(self):
        if not self.completed:
            raise StreamProtocolError(
                "Stream ended without final metrics"
            )

        first_output_ms = None

        if self.first_output_ns is not None:
            first_output_ms = (
                self.first_output_ns
                - self.request_started_ns
            ) / 1e6

        return {
            "completed": True,
            "chunk_count": self.chunk_count,
            "output_chunk_count": self.output_chunk_count,
            "first_output_latency_ms": first_output_ms,
            "end_to_end_ms": (
                self.final_event_ns
                - self.request_started_ns
            ) / 1e6,
            "done_reason": self.done_reason,
            **self.final_metrics,
        }
