"""Memory accounting, recency, and expiry over the original data structures."""

from __future__ import annotations

from dataclasses import dataclass
from time import monotonic
from typing import Callable, Iterator, Literal, cast

from hash_map import HashMap
from linked_list import LinkedList, Node
from min_heap import MinHeap

NANOSECONDS = 1_000_000_000


@dataclass(slots=True)
class _Record:
    """Keep the direct list handles and expiry metadata for one key."""

    key: str
    size: int
    recent: Node[str]
    arrival: Node[str]
    deadline: int | None = None
    ticket: int = 0


class _StoredText(str):
    """Carry metadata with the text accepted by the original string-only map."""

    __slots__ = ("record",)

    def __new__(cls, text: str, record: _Record) -> _StoredText:
        stored = super().__new__(cls, text)
        stored.record = record
        return stored


class MemoryStore:
    """Store text with LRU by default and use a min-heap to expire keys."""

    def __init__(self, clock: Callable[[], float] = monotonic) -> None:
        self._clock = clock
        self._values = HashMap()
        self._recency = LinkedList[str]()
        self._arrivals = LinkedList[str]()
        self._deadlines = MinHeap[tuple[str, int]]()
        self._last_ticket = 0
        self._timed = 0
        self._policy: Literal["lru", "fifo"] = "lru"
        self.used_memory = 0
        self.maxmemory = 0
        self.evicted_keys = 0

    def __len__(self) -> int:
        return len(self._values)

    def _get(self, key: str) -> _StoredText | None:
        return cast(_StoredText | None, self._values.get(key))

    def keys(self) -> Iterator[str]:
        """Yield visible keys in the original map's bucket order."""
        return self._values.keys()

    def exists(self, key: str) -> bool:
        """Check for a key without refreshing its last-use order."""
        return self._get(key) is not None

    def get(self, key: str) -> str | None:
        """Return a stored value and move its known recency node to the front."""
        stored = self._get(key)
        if stored is not None:
            self._recency.move_to_front(stored.record.recent)
        return stored

    def put(self, key: str, text: str) -> bool:
        """Check the whole pair first so an OOM update cannot change a live entry."""
        size = len(key.encode("utf-8")) + len(text.encode("utf-8"))
        if self.maxmemory and size > self.maxmemory:
            return False

        previous = self._get(key)
        if previous is None:
            record = _Record(key, size, self._recency.append_left(key), self._arrivals.append_left(key))
        else:
            record = previous.record
            self.used_memory -= record.size
            record.size = size
            self._cancel_deadline(record)
            self._recency.move_to_front(record.recent)

        self._values.put(key, _StoredText(text, record))
        self.used_memory += size
        self._evict_to_limit()
        return True

    def delete(self, key: str) -> bool:
        """Remove a visible key without counting the removal as eviction."""
        stored = self._get(key)
        if stored is None:
            return False
        self._remove(stored.record)
        return True

    def set_limit(self, limit: int) -> None:
        """Apply a byte cap immediately. Zero disables the cap."""
        self.maxmemory = limit
        self._evict_to_limit()

    def set_policy(self, policy: Literal["lru", "fifo"]) -> None:
        """Choose which order supplies victims to the shared eviction loop."""
        self._policy = policy

    def _evict_to_limit(self) -> None:
        order = self._recency if self._policy == "lru" else self._arrivals
        while self.maxmemory and self.used_memory > self.maxmemory:
            victim = self._get(next(reversed(order)))
            assert victim is not None
            self._remove(victim.record)
            self.evicted_keys += 1

    def _remove(self, record: _Record) -> None:
        self._values.delete(record.key)
        self._recency.remove(record.recent)
        self._arrivals.remove(record.arrival)
        self._cancel_deadline(record)
        self.used_memory -= record.size

    def _cancel_deadline(self, record: _Record) -> None:
        if record.deadline is not None:
            record.deadline = None
            record.ticket = 0
            self._timed -= 1

    def expire(self, key: str, seconds: int, now: int) -> bool:
        """Replace a timer using a new ticket, or remove the key immediately."""
        stored = self._get(key)
        if stored is None:
            return False
        record = stored.record
        if seconds <= 0:
            self._remove(record)
            return True

        if record.deadline is None:
            self._timed += 1
        self._last_ticket += 1
        record.ticket = self._last_ticket
        record.deadline = now + seconds * NANOSECONDS
        self._deadlines.push(record.deadline, (key, record.ticket))
        return True

    def ttl(self, key: str, now: int) -> int:
        """Read the remaining whole seconds rounded up at the command's timestamp."""
        stored = self._get(key)
        if stored is None:
            return -2
        deadline = stored.record.deadline
        if deadline is None:
            return -1
        return (deadline - now + NANOSECONDS - 1) // NANOSECONDS

    def _current_timer(self, key: str, ticket: int) -> _Record | None:
        stored = self._get(key)
        if stored is not None and stored.record.ticket == ticket:
            return stored.record
        return None

    def begin_command(self) -> int:
        """Drain all due timers and establish one monotonic time for the command."""
        now = int(self._clock() * NANOSECONDS)
        while self._deadlines and self._deadlines.peek()[0] <= now:
            _, (key, ticket) = self._deadlines.pop()
            record = self._current_timer(key, ticket)
            if record is not None:
                self._remove(record)
        return now

    def compact_timers(self) -> None:
        """Reclaim stale heap entries when they accumulate, even before they are due."""
        pending = len(self._deadlines)
        if pending == self._timed:
            return
        if self._timed == 0:
            self._deadlines = MinHeap()
        elif pending > 2 * self._timed + 32:
            previous = self._deadlines
            self._deadlines = MinHeap()
            while previous:
                deadline, (key, ticket) = previous.pop()
                if self._current_timer(key, ticket) is not None:
                    self._deadlines.push(deadline, (key, ticket))
