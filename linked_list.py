"""A doubly linked list with constant-time operations on known nodes."""
from __future__ import annotations

from typing import Generic, Iterator, TypeVar

T = TypeVar("T")


class Node(Generic[T]):
    """A value and its previous and next neighbors."""

    __slots__ = ("value", "prev", "next", "_owner")

    def __init__(self, value: T) -> None:
        self.value = value
        self.prev: Node[T] | None = None
        self.next: Node[T] | None = None
        self._owner: LinkedList[T] | None = None


class LinkedList(Generic[T]):
    """Keep both endpoints so inserts and removals need no traversal."""

    def __init__(self) -> None:
        self._head: Node[T] | None = None
        self._tail: Node[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        node = self._head
        while node is not None:
            yield node.value
            node = node.next

    def __reversed__(self) -> Iterator[T]:
        node = self._tail
        while node is not None:
            yield node.value
            node = node.prev

    def append_left(self, value: T) -> Node[T]:
        """Insert at the front and return the new node."""
        node = Node(value)
        node._owner = self
        self._attach_front(node)
        self._size += 1
        return node

    def append(self, value: T) -> Node[T]:
        """Insert at the back and return the new node."""
        node = Node(value)
        node._owner = self
        if self._tail is None:
            self._head = node
        else:
            self._tail.next = node
            node.prev = self._tail
        self._tail = node
        self._size += 1
        return node

    def pop_left(self) -> T:
        """Remove and return the first value."""
        if self._head is None:
            raise IndexError("pop from an empty list")
        return self.remove(self._head)

    def pop(self) -> T:
        """Remove and return the last value."""
        if self._tail is None:
            raise IndexError("pop from an empty list")
        return self.remove(self._tail)

    def remove(self, node: Node[T]) -> T:
        """Unlink a known node and return its value."""
        self._require_member(node)
        self._unlink(node)
        node._owner = None
        self._size -= 1
        return node.value

    def move_to_front(self, node: Node[T]) -> None:
        """Relink a known node at the front while keeping its identity."""
        self._require_member(node)
        if node is not self._head:
            self._unlink(node)
            self._attach_front(node)

    def _require_member(self, node: Node[T]) -> None:
        if node._owner is not self:
            raise ValueError("the node does not belong to this list")

    def _attach_front(self, node: Node[T]) -> None:
        node.next = self._head
        if self._head is None:
            self._tail = node
        else:
            self._head.prev = node
        self._head = node

    def _unlink(self, node: Node[T]) -> None:
        previous = node.prev
        following = node.next
        if previous is None:
            self._head = following
        else:
            previous.next = following
        if following is None:
            self._tail = previous
        else:
            following.prev = previous
        node.prev = None
        node.next = None
