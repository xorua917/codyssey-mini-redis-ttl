"""A binary min-heap backed by a list of priority and value pairs."""
from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class MinHeap(Generic[T]):
    """Keep the smallest priority at index zero."""

    def __init__(self) -> None:
        self._items: list[tuple[int, T]] = []

    def __len__(self) -> int:
        return len(self._items)

    def push(self, priority: int, value: T) -> None:
        """Append a pair and move it up until its parent is no larger."""
        self._items.append((priority, value))
        child = len(self._items) - 1
        while child > 0:
            parent = (child - 1) // 2
            if self._items[parent][0] <= self._items[child][0]:
                break
            self._items[parent], self._items[child] = self._items[child], self._items[parent]
            child = parent

    def peek(self) -> tuple[int, T]:
        """Return the smallest priority and its value without removing it."""
        if not self._items:
            raise IndexError("peek from an empty heap")
        return self._items[0]

    def pop(self) -> tuple[int, T]:
        """Remove the root and sift its replacement down."""
        minimum = self.peek()
        replacement = self._items.pop()
        if self._items:
            self._items[0] = replacement
            self._sift_down()
        return minimum

    def _sift_down(self) -> None:
        parent = 0
        size = len(self._items)
        while 2 * parent + 1 < size:
            child = 2 * parent + 1
            right = child + 1
            if right < size and self._items[right][0] < self._items[child][0]:
                child = right
            if self._items[parent][0] <= self._items[child][0]:
                break
            self._items[parent], self._items[child] = self._items[child], self._items[parent]
            parent = child
