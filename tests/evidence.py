"""Reproduce the submission's terminal records by running main.py."""

import argparse
from pathlib import Path
import subprocess
import sys
from time import sleep


ENTRY = Path(__file__).resolve().parents[1] / "main.py"
COMMAND = (sys.executable, "-X", "utf8", "-B", "-u", str(ENTRY))
RUN_INPUT = (
    "CONFIG SET maxmemory 20",
    "SET color red",
    "SET fruit apple",
    "INFO memory",
    "SET city seoul",
    "INFO memory",
    "GET color",
    "GET fruit",
    "GET city",
    "SET note this-value-is-longer-than-the-cap",
    "INFO memory",
    "EXPIRE fruit 5",
    "SET fruit this-update-is-longer-than-the-cap",
    "INFO memory",
    "GET fruit",
    "TTL fruit",
    "TTL city",
    "TTL color",
    "quit",
)
LIMIT_INPUT = (
    "CONFIG SET maxmemory 12",
    "INFO memory",
    *(line for key in "abcdef" for line in (f"SET {key} 12345", "INFO memory", "KEYS")),
    *(f"GET {key}" for key in "abcdef"),
    "DBSIZE",
    "quit",
)
EXPIRY_BEFORE = (
    "CONFIG SET maxmemory 40",
    "SET fruit apple",
    "SET city seoul",
    "EXPIRE fruit 1",
    "EXPIRE city 60",
    "SET city busan",
    "TTL city",
)
EXPIRY_AFTER = (
    "GET fruit",
    "TTL fruit",
    "GET city",
    "INFO memory",
    "EXPIRE city 0",
    "EXISTS city",
    "INFO memory",
    "quit",
)
POLICY_INPUT = (
    "CONFIG SET maxmemory 12", "SET a 12345", "SET b 12345", "GET a", "SET c 12345",
    "GET a", "GET b", "GET c", "INFO memory", "quit",
)
FIFO_INPUT = ("CONFIG SET eviction-policy fifo", *POLICY_INPUT)
CAP_WORKLOAD = (
    "INFO memory", "SET a 12", "SET b 12", "GET a", "SET c 12",
    "INFO memory", "EXISTS a", "EXISTS b", "EXISTS c",
    "SET d 12", "INFO memory", "EXISTS a", "EXISTS b", "EXISTS c", "EXISTS d", "KEYS",
)
CAP_FULL_INPUT = (
    "CONFIG SET maxmemory 12", *CAP_WORKLOAD,
    "CONFIG SET maxmemory 6", "INFO memory", "EXISTS a", "EXISTS b", "KEYS",
    "CONFIG SET maxmemory 12", "INFO memory", "EXISTS a", "SET e 12", "INFO memory", "quit",
)
CAP_HALF_INPUT = ("CONFIG SET maxmemory 6", *CAP_WORKLOAD, "quit")
SCENARIOS = ("run", "limit", "expiry", "lru", "fifo", "cap-full", "cap-half")


def encode(lines: tuple[str, ...]) -> bytes:
    return ("\n".join(lines) + "\n").encode("utf-8")


def input_groups(name: str) -> tuple[tuple[str, ...], ...]:
    """Return the ordered command groups, split only when a real wait is needed."""
    if name == "expiry":
        return EXPIRY_BEFORE, EXPIRY_AFTER
    cases = (("run", RUN_INPUT), ("limit", LIMIT_INPUT), ("lru", POLICY_INPUT), ("fifo", FIFO_INPUT),
             ("cap-full", CAP_FULL_INPUT), ("cap-half", CAP_HALF_INPUT))
    for label, lines in cases:
        if label == name:
            return (lines,)
    raise ValueError(f"Unknown scenario: {name}")


def _capture_expiry() -> bytes:
    """Wait after main.py acknowledges the expiry command, then read real replies."""
    with subprocess.Popen(COMMAND, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        assert process.stdin is not None and process.stdout is not None
        try:
            process.stdin.write(encode(EXPIRY_BEFORE))
            process.stdin.flush()
            acknowledged = tuple(process.stdout.readline() for _ in EXPIRY_BEFORE)
            if not all(acknowledged):
                raise RuntimeError("The program did not acknowledge the initial commands.")
            sleep(1.2)
            process.stdin.write(encode(EXPIRY_AFTER))
            process.stdin.flush()
            replies, errors = process.communicate(timeout=5)
            if process.returncode or errors:
                raise RuntimeError(errors.decode("utf-8", errors="replace"))
            return b"".join(acknowledged) + replies
        finally:
            if process.poll() is None:
                process.kill()


def capture(name: str) -> bytes:
    """Return stdout from a fresh process for the selected experiment."""
    if name == "expiry":
        return _capture_expiry()
    result = subprocess.run(COMMAND, input=encode(input_groups(name)[0]), capture_output=True, check=True, timeout=5)
    if result.stderr:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace"))
    return result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    sys.stdout.buffer.write(capture(parser.parse_args().scenario))


if __name__ == "__main__":
    main()
