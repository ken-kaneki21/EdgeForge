"""Bounded HTTP streaming for the local Ollama runtime."""

import http.client
import json
import math
import time

from edgeforge.streaming import (
    MAX_LINE_BYTES,
    StreamAccumulator,
    StreamProtocolError,
    parse_stream_line,
)


MAX_STREAM_BYTES = 16 * 1024 * 1024
MAX_STREAM_EVENTS = 4096
MAX_PROMPT_BYTES = 64 * 1024


class TransportError(RuntimeError):
    pass


class TransportTimeout(TransportError):
    pass


class TransportCancelled(TransportError):
    pass


def build_payload(
    model,
    prompt,
    num_predict=64,
    num_thread=None,
    num_gpu=None,
    num_batch=None,
    think=False,
):

    if not isinstance(model, str) or not model.strip():
        raise ValueError("Model name required")

    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt required")

    if len(prompt.encode("utf-8")) > MAX_PROMPT_BYTES:
        raise ValueError("Prompt exceeds size limit")

    if type(num_predict) is not int or not 1 <= num_predict <= 1024:
        raise ValueError("Invalid generation budget")

    if type(think) is not bool:
        raise ValueError("Invalid thinking policy")

    overrides = {}

    for name, value, minimum, maximum in (
        ("num_thread", num_thread, 1, 256),
        ("num_gpu", num_gpu, 0, 256),
        ("num_batch", num_batch, 1, 2048),
    ):
        if value is not None:
            if (
                type(value) is not int
                or not minimum <= value <= maximum
            ):
                raise ValueError(f"Invalid {name}")

            overrides[name] = value

    return {
        "model": model,
        "prompt": prompt,
        "stream": True,
        "think": think,
        "keep_alive": "30m",
        "options": {
            "num_ctx": 2048,
            "num_predict": num_predict,
            "temperature": 0,
            "seed": 42,
            **overrides,
        },
    }


class StreamingTransport:

    def __init__(self, socket_timeout=30.0):

        if (
            type(socket_timeout) not in (int, float)
            or not math.isfinite(socket_timeout)
            or socket_timeout <= 0
        ):
            raise ValueError("Invalid socket timeout")

        self.socket_timeout = socket_timeout

    def generate(
        self,
        model,
        prompt,
        num_predict=64,
        on_event=None,
        should_cancel=None,
        num_thread=None,
        num_gpu=None,
        num_batch=None,
        think=False,
        endpoint="generate",
    ):
        payload = build_payload(
            model,
            prompt,
            num_predict,
            num_thread=num_thread,
            num_gpu=num_gpu,
            num_batch=num_batch,
            think=think,
        )

        if endpoint not in ("generate", "chat"):
            raise ValueError("Invalid inference endpoint")

        if endpoint == "chat":
            payload["messages"] = [
                {
                    "role": "user",
                    "content": payload.pop("prompt"),
                }
            ]

        body = json.dumps(
            payload, allow_nan=False
        ).encode("utf-8")

        connection = http.client.HTTPConnection(
            "127.0.0.1",
            port=11434,
            timeout=self.socket_timeout,
        )

        response = None

        started = time.perf_counter_ns()
        accumulator = StreamAccumulator(started)

        bytes_received = 0
        events_received = 0

        def check_cancel():
            if should_cancel and should_cancel():
                raise TransportCancelled(
                    "Cancellation requested"
                )

        try:
            check_cancel()

            connection.request(
                "POST",
                "/api/" + endpoint,
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/x-ndjson",
                    "Connection": "close",
                },
            )

            response = connection.getresponse()

            if response.status != 200:
                raise TransportError(
                    f"HTTP status {response.status}"
                )

            while True:
                check_cancel()

                raw = response.readline(
                    MAX_LINE_BYTES + 1
                )

                received_ns = time.perf_counter_ns()

                check_cancel()

                if not raw:
                    break

                bytes_received += len(raw)

                if bytes_received > MAX_STREAM_BYTES:
                    raise StreamProtocolError(
                        "Stream byte budget exceeded"
                    )

                if len(raw) > MAX_LINE_BYTES:
                    raise StreamProtocolError(
                        "Stream line exceeds limit"
                    )

                if not raw.strip():
                    continue

                events_received += 1

                if events_received > MAX_STREAM_EVENTS:
                    raise StreamProtocolError(
                        "Stream event budget exceeded"
                    )

                original_record = parse_stream_line(raw)

                record = original_record

                if endpoint == "chat":
                    message = original_record.get("message")

                    if not isinstance(message, dict):
                        raise StreamProtocolError(
                            "Invalid chat message"
                        )

                    content = message.get("content", "")
                    thinking = message.get("thinking", "")

                    if not isinstance(content, str):
                        raise StreamProtocolError(
                            "Invalid chat content"
                        )

                    if not isinstance(thinking, str):
                        raise StreamProtocolError(
                            "Invalid chat thinking"
                        )

                    record = dict(original_record)
                    record["response"] = content
                    record["thinking"] = thinking

                event = accumulator.add(
                    record,
                    received_ns=received_ns,
                )

                # Preserve content for attribution analysis.
                event["raw_record"] = record

                if endpoint == "chat":
                    event["original_chat_record"] = original_record

                if on_event is not None:
                    on_event(event)

                if record["done"]:
                    break

            summary = accumulator.summary()

            summary["bytes_received"] = bytes_received
            summary["request_started_ns"] = started

            return summary

        except TimeoutError as exc:
            raise TransportTimeout(
                "Socket operation timed out"
            ) from exc

        except (OSError, http.client.HTTPException) as exc:
            raise TransportError(
                "Local streaming communication failed"
            ) from exc

        finally:
            try:
                if response is not None:
                    response.close()
            finally:
                connection.close()
