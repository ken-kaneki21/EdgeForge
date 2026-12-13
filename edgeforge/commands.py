"""Bounded execution of external commands."""

import subprocess
import time
from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass(frozen=True)
class CommandResult:
    args: tuple
    returncode: Optional[int]
    stdout: str
    stderr: str
    duration_seconds: float
    status: str

    @property
    def ok(self):
        return self.status == "ok"


def run_command(
    args: Sequence[str],
    timeout: float = 30.0,
) -> CommandResult:
    if isinstance(args, str) or not args:
        raise ValueError("Expected a nonempty argument sequence")

    if timeout <= 0:
        raise ValueError("Timeout must be positive")

    args = tuple(args)
    start = time.perf_counter()

    def result(code, stdout, stderr, status):
        return CommandResult(
            args=args,
            returncode=code,
            stdout=stdout,
            stderr=stderr,
            duration_seconds=time.perf_counter() - start,
            status=status,
        )

    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            check=False,
        )

        return result(
            completed.returncode,
            completed.stdout,
            completed.stderr,
            "ok" if completed.returncode == 0 else "failed",
        )

    except FileNotFoundError:
        return result(None, "", "Executable not found", "not_found")

    except subprocess.TimeoutExpired:
        return result(None, "", "Command timed out", "timeout")

    except OSError as exc:
        return result(None, "", str(exc), "os_error")
