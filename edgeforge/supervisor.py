"""Bounded supervision of an owned inference worker."""

import math
import subprocess
import time

from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class WorkerResult:
    status: str
    returncode: Optional[int]
    elapsed_seconds: float
    reason: Optional[str]
    process_terminated: bool


def terminate_worker(process):
    """Terminate only the process owned by this supervisor."""

    if process.poll() is not None:
        return

    try:
        process.terminate()
    except ProcessLookupError:
        pass

    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3)


def supervise_worker(
    args,
    stdout_path,
    stderr_path,
    timeout_seconds,
    stop_reason=None,
    poll_interval=0.1,
):
    """Supervise a worker with deadline and cancellation checks."""

    if isinstance(args, str) or not args:
        raise ValueError("Expected a nonempty argument sequence")

    for value in (timeout_seconds, poll_interval):
        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError("Invalid timing configuration")

    stdout_path = Path(stdout_path)
    stderr_path = Path(stderr_path)

    if stdout_path.resolve() == stderr_path.resolve():
        raise ValueError("Evidence paths must be distinct")

    stdout_path.parent.mkdir(
        parents=True, exist_ok=True
    )

    stderr_path.parent.mkdir(
        parents=True, exist_ok=True
    )

    started = time.perf_counter()
    deadline = started + timeout_seconds

    process = None
    status = "failed"
    reason = None

    with stdout_path.open("xb") as stdout, \
         stderr_path.open("xb") as stderr:

        try:
            if stop_reason is not None:
                reason = stop_reason()

                if reason:
                    return WorkerResult(
                        status="cancelled",
                        returncode=None,
                        elapsed_seconds=(
                            time.perf_counter() - started
                        ),
                        reason=str(reason),
                        process_terminated=True,
                    )

            if time.perf_counter() >= deadline:
                return WorkerResult(
                    status="timeout",
                    returncode=None,
                    elapsed_seconds=(
                        time.perf_counter() - started
                    ),
                    reason="Deadline exceeded before launch",
                    process_terminated=True,
                )

            process = subprocess.Popen(
                tuple(args),
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                shell=False,
            )

            while True:
                if time.perf_counter() >= deadline:
                    status = "timeout"
                    reason = "Execution deadline exceeded"
                    break

                if stop_reason is not None:
                    reason = stop_reason()

                    if reason:
                        status = "cancelled"
                        break

                returncode = process.poll()

                if returncode is not None:
                    if returncode == 0:
                        status = "completed"
                        reason = None
                    else:
                        status = "failed"
                        reason = "Worker returned nonzero exit"

                    break

                remaining = deadline - time.perf_counter()

                if remaining > 0:
                    time.sleep(
                        min(poll_interval, remaining)
                    )

        finally:
            if process is not None:
                terminate_worker(process)

    return WorkerResult(
        status=status,
        returncode=process.returncode,
        elapsed_seconds=time.perf_counter() - started,
        reason=str(reason) if reason else None,
        process_terminated=(
            process.poll() is not None
        ),
    )
