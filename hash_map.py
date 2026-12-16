"""A string key-value map with separate chaining and bucket doubling."""
from __future__ import annotations

from typing import Iterator

HASH_MASK = (1 << 64) - 1


def _key_digest(key: str) -> int:
    """Accumulate code points in order and fold the high bits into the low bits."""
    if not isinstance(key, str):
        raise TypeError("keys must be strings")
    digest = 0
    for character in key:
        digest = (digest * 131 + ord(character)) & HASH_MASK
    return digest ^ (digest >> 32)


class _Entry:
    """A bucket node whose cached digest is reused when the table grows."""

    __slots__ = ("key", "value", "digest", "next")

    def __init__(self, key: str, value: str, digest: int, following: _Entry | None) -> None:
        self.key = key
        self.value = value
        self.digest = digest
        self.next = following


class HashMap:
    """Store strings in indexed buckets that grow above a load factor of 0.75."""

    def __init__(self, bucket_count: int = 8) -> None:
        if bucket_count < 1:
            raise ValueError("bucket_count must be positive")
        self._buckets: list[_Entry | None] = [None] * bucket_count
        self._size = 0

    def __len__(self) -> int:
        return self._size

    @property
    def bucket_count(self) -> int:
        return len(self._buckets)

    @property
    def load_factor(self) -> float:
        return self._size / len(self._buckets)

    def bucket_index(self, key: str) -> int:
        """Report the bucket index for the current table size."""
        return _key_digest(key) % len(self._buckets)

    def put(self, key: str, value: str) -> None:
        """Insert a new key or update its value at the existing node."""
        if not isinstance(value, str):
            raise TypeError("values must be strings")
        digest = _key_digest(key)
        existing = self._find(key, digest)
        if existing is not None:
            existing.value = value
            return

        slot = digest % len(self._buckets)
        # The new entry points to the previous head, keeping any colliding keys reachable.
        self._buckets[slot] = _Entry(key, value, digest, self._buckets[slot])
        self._size += 1
        if self._size * 4 > len(self._buckets) * 3:
            self._grow()

    def get(self, key: str) -> str | None:
        """Return the stored string, or None when the key is absent."""
        entry = self._find(key, _key_digest(key))
        return entry.value if entry is not None else None

    def exists(self, key: str) -> bool:
        """Distinguish a missing key from a key with an empty string."""
        return self._find(key, _key_digest(key)) is not None

    def delete(self, key: str) -> bool:
        """Remove the matching entry and relink the rest of its bucket."""
        digest = _key_digest(key)
        slot = digest % len(self._buckets)
        previous = None
        entry = self._buckets[slot]
        while entry is not None:
            if entry.digest == digest and entry.key == key:
                if previous is None:
                    self._buckets[slot] = entry.next
                else:
                    previous.next = entry.next
                self._size -= 1
                return True
            previous = entry
            entry = entry.next
        return False

    def keys(self) -> Iterator[str]:
        """Yield keys in the current bucket and chain order."""
        for slot in range(len(self._buckets)):
            entry = self._buckets[slot]
            while entry is not None:
                yield entry.key
                entry = entry.next

    def _find(self, key: str, digest: int) -> _Entry | None:
        entry = self._buckets[digest % len(self._buckets)]
        while entry is not None:
            if entry.digest == digest and entry.key == key:
                return entry
            entry = entry.next
        return None

    def _grow(self) -> None:
        """Relink each entry into a fresh bucket array at twice the capacity."""
        expanded: list[_Entry | None] = [None] * (2 * len(self._buckets))
        for slot in range(len(self._buckets)):
            entry = self._buckets[slot]
            while entry is not None:
                following = entry.next
                target = entry.digest % len(expanded)
                # Relink the same entry so its key, value, and cached digest stay intact.
                entry.next = expanded[target]
                expanded[target] = entry
                entry = following
        self._buckets = expanded
