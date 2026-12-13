"""Internal worker for a supervised streaming request."""

import argparse
import json
import sys

from pathlib import Path

from edgeforge.telemetry import JsonlWriter
from edgeforge.transport import StreamingTransport


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Internal supervised inference worker"
    )

    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)

    args = parser.parse_args(argv)

    try:
        with args.request.open("rb") as handle:
            raw = handle.read(128 * 1024 + 1)

        if len(raw) > 128 * 1024:
            raise ValueError("Request exceeds size limit")

        request = json.loads(raw.decode("utf-8"))

        if not isinstance(request, dict):
            raise ValueError("Expected request object")

        required = {
            "model", "prompt", "num_predict"
        }

        optional = {
            "num_thread", "num_gpu", "num_batch", "think", "endpoint"
        }

        if (
            not required.issubset(request)
            or set(request) - required - optional
        ):
            raise ValueError("Unexpected request fields")

        overrides = {
            key: request[key]
            for key in optional
            if key in request
        }

        if args.events.resolve() == args.summary.resolve():
            raise ValueError("Evidence paths must be distinct")

        if args.summary.exists():
            raise FileExistsError("Summary already exists")

        transport = StreamingTransport(
            socket_timeout=120
        )

        with JsonlWriter(args.events) as writer:
            summary = transport.generate(
                model=request["model"],
                prompt=request["prompt"],
                num_predict=request["num_predict"],
                on_event=writer.write,
                **overrides,
            )

        with args.summary.open(
            "x", encoding="utf-8"
        ) as handle:
            json.dump(
                summary,
                handle,
                indent=2,
                allow_nan=False,
            )
            handle.write("\n")

        print("Inference worker completed", flush=True)

        return 0

    except Exception as exc:
        print(
            f"Worker failed: {type(exc).__name__}",
            file=sys.stderr,
            flush=True,
        )

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
