"""Command-line entry point for EdgeForge."""

import argparse
import json
import sys
from pathlib import Path

from edgeforge import __version__
from edgeforge.hardware import inspect_hardware


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="edgeforge",
        description="Local inference profiling and optimisation.",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"EdgeForge {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command")

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Discover hardware and available resources",
    )

    inspect_parser.add_argument(
        "--output",
        type=Path,
        help="Save the hardware profile to a JSON file",
    )

    from edgeforge.bench import placement
    bench = subparsers.add_parser("bench", help="Opt-in local benchmarks")
    benchmarks = bench.add_subparsers(dest="benchmark", required=True)
    placement.configure(benchmarks.add_parser("placement", help="Compare llama.cpp GPU placement"))

    args = parser.parse_args(argv)
    if args.command == "bench":
        try:
            return placement.main(args)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Placement error: {exc}", file=sys.stderr)
            return 1


    if args.command == "inspect":
        profile = inspect_hardware()

        payload = json.dumps(
            profile,
            indent=2,
            ensure_ascii=True,
            allow_nan=False,
        )

        try:
            if args.output:
                args.output.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                # Exclusive creation protects previous evidence.
                with args.output.open(
                    "x", encoding="utf-8"
                ) as handle:
                    handle.write(payload + "\n")

        except OSError as exc:
            print(f"Output error: {exc}", file=sys.stderr)
            return 1

        print(payload)

        return 0 if profile["fingerprint_complete"] else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
