"""Measure retained Python allocations, successful hash probes, and expiry batches."""

import argparse
import gc
import platform
from statistics import median
import subprocess
import sys
from time import perf_counter_ns
import tracemalloc

from cache_store import MemoryStore
from hash_map import HashMap


SIZES = (1_000, 10_000)
MODES = ("hash-map", "cache", "cache-with-ttl")


def pairs(count: int):
    """Yield distinct eight-byte keys and 24-byte values for every trial."""
    for number in range(count):
        yield f"k{number:07d}", f"{number:024d}"


class Clock:
    """Hold time constant while seeding and let one sweep expire the whole batch."""

    now = 100.0

    def __call__(self) -> float:
        return self.now


def build_cache(count: int, timed: bool, clock: Clock) -> MemoryStore:
    store = MemoryStore(clock)
    now = store.begin_command()
    for key, value in pairs(count):
        store.put(key, value)
        if timed:
            store.expire(key, 1, now)
    return store


def retained_bytes(mode: str, count: int) -> int:
    """Measure allocations made by one populated store after a GC collection."""
    gc.collect()
    tracemalloc.start()
    try:
        before, _ = tracemalloc.get_traced_memory()
        if mode == "hash-map":
            store = HashMap()
            for key, value in pairs(count):
                store.put(key, value)
        else:
            store = build_cache(count, mode == "cache-with-ttl", Clock())
            assert store.used_memory == count * 32
        assert len(store) == count
        gc.collect()
        after, _ = tracemalloc.get_traced_memory()
        return after - before
    finally:
        tracemalloc.stop()


def measure_in_fresh_process(mode: str, count: int) -> int:
    """Measure each configuration in its own interpreter with the same imports."""
    args = (sys.executable, "-X", "utf8", "-B", "-m", "benchmarks.cache_cost", "--retained", mode, str(count))
    run = subprocess.run(args, capture_output=True, check=True, timeout=30)
    return int(run.stdout.strip())


def successful_probes(count: int) -> tuple[int, float, int]:
    """Count the visited nodes for uniform successful queries by chain lengths."""
    store = HashMap()
    for key, value in pairs(count):
        store.put(key, value)
    lengths = [0] * store.bucket_count
    for key in store.keys():
        lengths[store.bucket_index(key)] += 1
    probes = sum(length * (length + 1) // 2 for length in lengths)
    return store.bucket_count, probes / count, max(lengths)


def expiry_batch_ms(count: int) -> float:
    """Time a sweep of N due timers, with fixture creation outside each interval."""
    samples = []
    for _ in range(5):
        clock = Clock()
        store = build_cache(count, True, clock)
        clock.now += 1
        start = perf_counter_ns()
        store.begin_command()
        samples.append(perf_counter_ns() - start)
        assert (len(store), store.used_memory, store.evicted_keys) == (0, 0, 0)
    return median(samples) / 1_000_000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained", nargs=2, metavar=("MODE", "COUNT"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.retained:
        mode, count = args.retained
        if not any(mode == label for label in MODES) or not any(count == str(size) for size in SIZES):
            parser.error("invalid worker case")
        print(retained_bytes(mode, int(count)))
        return

    print(f"{platform.system()} {platform.release()} · {platform.python_implementation()} {platform.python_version()} · {platform.machine()}")
    print("keys|payload_B|HashMap_B|cache_B|cache_with_TTL_B|cache_minus_HashMap_B|TTL_minus_cache_B")
    for count in SIZES:
        base, cache, ttl = (measure_in_fresh_process(mode, count) for mode in MODES)
        print(f"{count}|{count * 32}|{base}|{cache}|{ttl}|{cache - base}|{ttl - cache}")
    print("keys|buckets|mean_hit_probes|max_hit_probes|due_timers|expiry_median_ms")
    for count in SIZES:
        buckets, average, longest = successful_probes(count)
        print(f"{count}|{buckets}|{average:.3f}|{longest}|{count}|{expiry_batch_ms(count):.3f}")


if __name__ == "__main__":
    main()
